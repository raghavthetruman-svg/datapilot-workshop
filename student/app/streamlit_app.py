"""DataPilot workshop app: chat, charts, data quality, and documentation search."""

import ast
import asyncio
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st
from plotly.io import from_json

from app.chat_agent import ChatAgent
from app.mcp_clients import load_mcp_tools

st.set_page_config(page_title="DataPilot (student)", page_icon="🛠️", layout="wide")
st.title("🛠️ DataPilot — let's build it")
st.caption("Workshop app: safe SQL, charts, data quality, and documentation search.")


@st.cache_resource(show_spinner="Spawning MCP servers...")
def get_tools_and_agent():
    _, cfg = load_mcp_tools()
    agent = ChatAgent()
    return agent.tools, cfg, agent


tools, cfg, agent = get_tools_and_agent()


def _flatten(output: Any) -> str:
    """Convert MCP text content blocks or plain results into display text."""
    if isinstance(output, list):
        return "\n".join(
            item.get("text", "") if isinstance(item, dict) else str(item)
            for item in output
        )
    return str(output)


with st.sidebar:
    st.header("MCP servers")
    for name in cfg:
        st.success(f"● {name}")
    with st.expander(f"Tools ({len(tools)})"):
        for tool in tools:
            st.caption(f"`{tool.name}` — {tool.description[:60]}")

    st.divider()
    st.subheader("Health snapshot")
    if "health" not in st.session_state:
        st.session_state.health = {}

    if st.button("Run quick checks", width="stretch"):
        tmap = {tool.name: tool for tool in tools}
        checks = (
            ("rows orders", "count_rows", {"table": "orders"}),
            ("rows customers", "count_rows", {"table": "customers"}),
            ("rows products", "count_rows", {"table": "products"}),
            ("freshness orders", "check_freshness", {"table": "orders"}),
        )

        async def run_checks() -> dict[str, str]:
            results = {}
            for label, tool_name, arguments in checks:
                tool = tmap.get(tool_name)
                if tool is None:
                    results[label] = f"ERROR: required tool {tool_name!r} is unavailable"
                    continue
                try:
                    results[label] = _flatten(await tool.ainvoke(arguments))
                except Exception as error:
                    results[label] = f"ERROR: {type(error).__name__}: {error}"
            return results

        st.session_state.health = asyncio.run(run_checks())

    for label, result in st.session_state.health.items():
        if "STALE" in result or result.startswith("ERROR:"):
            st.error(f"{label}: {result}")
        else:
            st.success(f"{label}: {result}")


def _rows_from_output(output: Any) -> list[dict[str, Any]] | None:
    if isinstance(output, str):
        try:
            output = ast.literal_eval(output)
        except (SyntaxError, ValueError):
            return None
        if not isinstance(output, (list, dict)):
            return None

    if isinstance(output, list):
        if output and all(
            isinstance(item, dict)
            and item.get("type") == "text"
            and isinstance(item.get("text"), str)
            for item in output
        ):
            for item in output:
                rows = _rows_from_output(item["text"])
                if rows is not None:
                    return rows
            return None
        if output and all(isinstance(row, dict) for row in output):
            return output

    return None


def maybe_table(tool_calls: list[dict[str, Any]]) -> pd.DataFrame | None:
    """Extract the latest read_query rows, supporting MCP lists and text output."""
    for call in reversed(tool_calls):
        if call.get("tool") != "read_query":
            continue
        rows = _rows_from_output(call.get("output"))
        if rows:
            return pd.DataFrame(rows)
    return None


def maybe_chart_json(tool_calls: list[dict[str, Any]]) -> str | None:
    chart_tools = {"bar_chart", "line_chart", "pie_chart"}
    for call in reversed(tool_calls):
        if call.get("tool") not in chart_tools:
            continue
        output = call.get("output")
        if isinstance(output, list):
            output = "\n".join(
                item["text"]
                for item in output
                if isinstance(item, dict) and isinstance(item.get("text"), str)
            )
        if not isinstance(output, str):
            raise TypeError("Chart MCP tools must return Plotly JSON text.")
        return output
    return None


def _show_chart(chart_json: str) -> None:
    try:
        figure = from_json(chart_json)
    except (TypeError, ValueError) as error:
        st.error(f"Could not render the chart returned by MCP: {error}")
        return
    st.plotly_chart(figure, width="stretch")


if "history" not in st.session_state:
    st.session_state.history = []

for message in st.session_state.history:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("rows"):
            st.dataframe(pd.DataFrame(message["rows"]), width="stretch", hide_index=True)
        if message.get("chart_json"):
            _show_chart(message["chart_json"])

if question := st.chat_input("Ask about the data..."):
    st.session_state.history.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = agent.ask(question)

        answer = result.error or result.answer or "(no answer)"
        st.markdown(answer)
        df = maybe_table(result.tool_calls)
        if df is not None:
            st.dataframe(df, width="stretch", hide_index=True)
        chart_json = maybe_chart_json(result.tool_calls)
        if chart_json is not None:
            _show_chart(chart_json)

        with st.expander(
            f"steps · {len(result.tool_calls)} tool calls · {result.latency_ms} ms"
        ):
            for call in result.tool_calls:
                st.code(f"{call['tool']}({call['input']})", language="python")
                if call["output"]:
                    st.code(str(call["output"])[:600], language="text")

    st.session_state.history.append({
        "role": "assistant",
        "content": answer,
        "rows": df.to_dict(orient="records") if df is not None else None,
        "chart_json": chart_json,
    })
