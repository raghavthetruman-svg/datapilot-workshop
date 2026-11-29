"""Tests for student chat-agent conversation history."""

import sys
from pathlib import Path

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

STUDENT_ROOT = Path(__file__).resolve().parents[1] / "student"
if str(STUDENT_ROOT) not in sys.path:
    sys.path.insert(0, str(STUDENT_ROOT))

from app.chat_agent import ChatAgent


class FakeGraph:
    def __init__(self):
        self.inputs = []

    async def ainvoke(self, payload, config):
        self.inputs.append(payload["messages"])
        messages = list(payload["messages"])
        if len(self.inputs) == 1:
            messages.extend([
                AIMessage(
                    content="",
                    tool_calls=[{
                        "name": "line_chart",
                        "args": {"x": "month", "y": "orders"},
                        "id": "chart-call",
                    }],
                ),
                ToolMessage(
                    content='{"data":"' + ("large-plotly-payload," * 5000) + '"}',
                    tool_call_id="chart-call",
                ),
                AIMessage(content="The chart shows orders by month."),
            ])
        else:
            messages.append(AIMessage(content="The follow-up answer."))
        return {"messages": messages}


def test_followup_history_keeps_answers_but_not_large_tool_payloads():
    agent = ChatAgent.__new__(ChatAgent)
    agent.history = []
    agent.graph = FakeGraph()

    first = agent.ask("Show orders by month.")
    second = agent.ask("Which month is highest?")

    assert first.answer == "The chart shows orders by month."
    assert len(first.tool_calls) == 1
    assert first.tool_calls[0]["tool"] == "line_chart"
    assert second.answer == "The follow-up answer."

    followup_input = agent.graph.inputs[1]
    assert len(followup_input) == 3
    assert isinstance(followup_input[0], HumanMessage)
    assert isinstance(followup_input[1], AIMessage)
    assert followup_input[1].content == "The chart shows orders by month."
    assert isinstance(followup_input[2], HumanMessage)
    assert not any(isinstance(message, ToolMessage) for message in followup_input)
