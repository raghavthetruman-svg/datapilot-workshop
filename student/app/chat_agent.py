"""Chat agent with conversation memory for the student app."""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any

import nest_asyncio
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, StructuredTool
from langgraph.prebuilt import create_react_agent

from app.guardrails import GuardrailError, validate_and_fix
from app.llm import get_llm
from app.mcp_clients import load_mcp_tools

nest_asyncio.apply()

SYSTEM = """You are DataPilot, a careful data analyst.
- Use list_tables and describe_table to discover schema before querying.
- Use only read_query for SQL; it accepts read-only SELECT/WITH queries.
- For row counts, freshness, missing values, or duplicate values, prefer
  count_rows, check_freshness, check_nulls, and check_duplicates.
- For policies, definitions, and concepts documented outside the database,
  use search_docs. Use list_docs when asked what documentation is available.
- When a result is chart-worthy, choose one chart tool that fits its shape:
  use line_chart for time trends, bar_chart for category comparisons, and
  pie_chart for a small part-to-whole breakdown. Pass the query result rows
  plus the matching column names to the chart tool.
- Answer concisely and include a short table when relevant.
- Never invent columns or results. If a tool errors, fix and retry once.
"""
SAFE = frozenset({
    "read_query",
    "list_tables",
    "describe_table",
    "bar_chart",
    "line_chart",
    "pie_chart",
    "count_rows",
    "check_freshness",
    "check_nulls",
    "check_duplicates",
    "search_docs",
    "list_docs",
})


@dataclass
class TurnResult:
    answer: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    latency_ms: int = 0
    error: str | None = None


def _wrap_read_query(tool: BaseTool) -> BaseTool:
    """Validate SQL before forwarding it to the original MCP tool."""
    if not isinstance(tool, StructuredTool) or tool.coroutine is None:
        raise TypeError("The MCP read_query tool must provide an async coroutine.")

    original = tool.coroutine

    async def guarded(query: str, **kwargs: Any) -> Any:
        try:
            safe_query = validate_and_fix(query)
        except GuardrailError as error:
            return f"GUARDRAIL BLOCK: {error}", None
        return await original(query=safe_query, **kwargs)

    tool.coroutine = guarded
    return tool


class ChatAgent:
    """One agent instance per Streamlit session, with memory across turns."""

    def __init__(self) -> None:
        all_tools, _ = load_mcp_tools()
        available = {tool.name for tool in all_tools}
        missing = SAFE - available
        if missing:
            raise RuntimeError(
                f"Configured MCP servers are missing required safe tools: {sorted(missing)}"
            )

        self.tools = [tool for tool in all_tools if tool.name in SAFE]
        for tool in self.tools:
            if tool.name == "read_query":
                _wrap_read_query(tool)

        self.llm = get_llm()
        self.history: list[HumanMessage | AIMessage] = []
        self.graph = create_react_agent(
            self.llm,
            self.tools,
            prompt=SystemMessage(content=SYSTEM),
        )

    def ask(self, question: str) -> TurnResult:
        """Run one agent turn and capture its answer and tool trace."""
        started = time.perf_counter()
        result = TurnResult()

        try:
            input_messages = [
                *self.history,
                HumanMessage(content=question),
            ]
            state = asyncio.run(
                self.graph.ainvoke(
                    {"messages": input_messages},
                    config={"recursion_limit": 25},
                )
            )
            messages = state["messages"]
            turn_messages = messages[len(input_messages):]

            calls_by_id: dict[str, dict[str, Any]] = {}
            for message in turn_messages:
                if isinstance(message, AIMessage):
                    for tool_call in message.tool_calls:
                        call = {
                            "tool": tool_call["name"],
                            "input": tool_call["args"],
                            "output": "",
                        }
                        calls_by_id[tool_call["id"]] = call
                        result.tool_calls.append(call)
                elif isinstance(message, ToolMessage):
                    call = calls_by_id.get(message.tool_call_id)
                    if call is not None:
                        call["output"] = message.content

            final_message = next(
                (message for message in reversed(turn_messages)
                 if isinstance(message, AIMessage)),
                None,
            )
            if final_message is not None:
                content = final_message.content
                if isinstance(content, str):
                    result.answer = content
                else:
                    result.answer = "".join(
                        block.get("text", "")
                        for block in content
                        if isinstance(block, dict)
                    )
            if final_message is not None:
                self.history = [
                    *input_messages,
                    AIMessage(content=result.answer),
                ]
        except Exception as error:
            result.error = f"{type(error).__name__}: {error}"
        finally:
            result.latency_ms = int((time.perf_counter() - started) * 1000)

        return result
