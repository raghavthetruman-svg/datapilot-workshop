"""Tests for the student chart MCP tools."""

import plotly.io as pio
import pytest

from student.mcp_servers.chart_server import bar_chart, line_chart, pie_chart


def test_bar_chart_returns_plotly_json():
    chart = pio.from_json(bar_chart(
        [{"category": "A", "revenue": 10}, {"category": "B", "revenue": 20}],
        x="category",
        y="revenue",
    ))
    assert chart.data[0].type == "bar"


def test_line_chart_parses_dates_and_returns_plotly_json():
    chart = pio.from_json(line_chart(
        [{"month": "2025-02", "orders": 20}, {"month": "2025-01", "orders": 10}],
        x="month",
        y="orders",
    ))
    assert chart.data[0].type == "scatter"
    assert chart.data[0].mode == "lines+markers"
    assert chart.data[0].x[0] < chart.data[0].x[1]


def test_pie_chart_returns_plotly_json():
    chart = pio.from_json(pie_chart(
        [{"channel": "web", "orders": 7}, {"channel": "store", "orders": 3}],
        names="channel",
        values="orders",
    ))
    assert chart.data[0].type == "pie"


def test_pie_chart_rejects_negative_values():
    with pytest.raises(ValueError, match="non-negative"):
        pie_chart(
            [{"channel": "web", "orders": -1}, {"channel": "store", "orders": 3}],
            names="channel",
            values="orders",
        )
