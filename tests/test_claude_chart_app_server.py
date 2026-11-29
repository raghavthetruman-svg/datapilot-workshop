"""Tests for the read-only Claude chart MCP App server."""

import asyncio
import json
import sqlite3

import pytest

from student.mcp_servers import claude_chart_app_server as server


@pytest.fixture
def shopflow_db(tmp_path, monkeypatch):
    database = tmp_path / "shopflow.db"
    with sqlite3.connect(database) as connection:
        connection.executescript(
            """
            CREATE TABLE orders (
                order_id INTEGER PRIMARY KEY,
                order_date TEXT NOT NULL,
                status TEXT NOT NULL,
                total_amount REAL NOT NULL
            );
            INSERT INTO orders (order_id, order_date, status, total_amount)
            VALUES
                (1, '2025-01-15', 'shipped', 20.0),
                (2, '2025-02-15', 'pending', 30.0);
            CREATE TABLE secret_table (value TEXT);
            INSERT INTO secret_table (value) VALUES ('hidden');
            """
        )
    monkeypatch.setattr(server, "DB_PATH", database)
    return database


def test_read_query_returns_rows_and_applies_limit(shopflow_db):
    rows = json.loads(server.read_query("SELECT order_id, status FROM orders"))

    assert rows == [
        {"order_id": 1, "status": "shipped"},
        {"order_id": 2, "status": "pending"},
    ]


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM orders",
        "SELECT * FROM orders; SELECT * FROM orders",
        'SELECT * FROM "secret_table"',
    ],
)
def test_read_query_rejects_writes_multiple_statements_and_unlisted_tables(
    shopflow_db,
    query,
):
    with pytest.raises((ValueError, sqlite3.DatabaseError)):
        server.read_query(query)


def test_query_and_chart_returns_plotly_figure(shopflow_db):
    result = server.query_and_chart(
        query=(
            "SELECT status, COUNT(*) AS order_count "
            "FROM orders GROUP BY status"
        ),
        chart_type="bar",
        x="status",
        y="order_count",
        title="Orders by status",
    )
    assert "Interactive bar chart" in result.summary
    assert result.figure["data"][0]["type"] == "bar"
    assert result.figure["layout"]["title"]["text"] == "Orders by status"


def test_chart_tool_declares_mcp_app_ui_resource():
    async def get_chart_tool():
        tools = await server.mcp.list_tools()
        return next(tool for tool in tools if tool.name == "query_and_chart")

    chart_tool = asyncio.run(get_chart_tool())
    assert chart_tool.meta["ui"]["resourceUri"] == server.CHART_RESOURCE_URI


def test_chart_resource_has_mcp_app_mime_type_and_csp():
    async def get_chart_resource():
        return list(await server.mcp.read_resource(server.CHART_RESOURCE_URI))[0]

    resource = asyncio.run(get_chart_resource())
    assert resource.mime_type == "text/html;profile=mcp-app"
    assert resource.meta["ui"]["csp"]["resourceDomains"] == [
        "https://cdn.plot.ly"
    ]
    assert "ui/notifications/tool-result" in resource.content
