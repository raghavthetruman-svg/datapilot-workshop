"""Read-only ShopFlow queries and interactive MCP App charts for Claude."""

import json
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from pydantic import BaseModel

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from student.app.guardrails import GuardrailConfig, validate_and_fix
from student.mcp_servers.chart_server import bar_chart, line_chart, pie_chart

_database = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/shopflow.db")
DB_PATH = (_database if _database.is_absolute() else REPO_ROOT / _database).resolve()
ALLOWED_TABLES = frozenset({
    "customers",
    "products",
    "orders",
    "order_items",
    "returns",
    "support_tickets",
    "web_sessions",
})
MAX_ROWS = 1000
QUERY_TIMEOUT_SECONDS = 5
CHART_RESOURCE_URI = "ui://datapilot-chart-app/interactive-chart.html"
CHART_RESOURCE_PATH = Path(__file__).with_name("chart_app.html")

mcp = FastMCP("datapilot-chart-app")
_READ_ONLY = ToolAnnotations(readOnlyHint=True, destructiveHint=False)


class InteractiveChartResult(BaseModel):
    summary: str
    figure: dict[str, Any]


def _connect() -> sqlite3.Connection:
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            f"ShopFlow database not found: {DB_PATH}. "
            "Run python data/build_shopflow.py first."
        )
    return sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)


def _authorize_read(action: int, arg1: str | None, arg2: str | None,
                    database: str | None, trigger: str | None) -> int:
    if action == sqlite3.SQLITE_READ:
        return (
            sqlite3.SQLITE_OK
            if (arg1 or "").casefold() in ALLOWED_TABLES
            else sqlite3.SQLITE_DENY
        )
    if action == sqlite3.SQLITE_FUNCTION:
        function_name = (arg2 or arg1 or "").casefold()
        if function_name in {"load_extension", "readfile", "writefile"}:
            return sqlite3.SQLITE_DENY
    if action in {
        sqlite3.SQLITE_SELECT,
        sqlite3.SQLITE_READ,
        sqlite3.SQLITE_FUNCTION,
        sqlite3.SQLITE_RECURSIVE,
    }:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _query_rows(query: str) -> list[dict[str, Any]]:
    safe_query = validate_and_fix(
        query,
        GuardrailConfig(max_rows=MAX_ROWS, allowed_tables=set(ALLOWED_TABLES)),
    )
    bounded_query = (
        f"SELECT * FROM ({safe_query}) AS _datapilot_result LIMIT {MAX_ROWS + 1}"
    )
    deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
    with closing(_connect()) as connection:
        connection.set_authorizer(_authorize_read)
        connection.set_progress_handler(
            lambda: int(time.monotonic() > deadline),
            1000,
        )
        cursor = connection.execute(bounded_query)
        columns = [column[0] for column in cursor.description or ()]
        rows = [
            dict(zip(columns, row))
            for row in cursor.fetchmany(MAX_ROWS + 1)
        ]
    if len(rows) > MAX_ROWS:
        raise ValueError(
            f"Query returned more than {MAX_ROWS} rows. "
            "Aggregate or limit the result before charting."
        )
    return rows


@mcp.tool(
    description="List the seven tables available for safe ShopFlow queries.",
    annotations=_READ_ONLY,
)
def list_tables() -> str:
    """List the ShopFlow tables available to this read-only server."""
    return ", ".join(sorted(ALLOWED_TABLES))


@mcp.tool(
    description="Show column names and types for an allowed ShopFlow table.",
    annotations=_READ_ONLY,
)
def describe_table(table: str) -> str:
    """Describe a ShopFlow table without returning its rows."""
    if table not in ALLOWED_TABLES:
        raise ValueError(f"Table is not allowed: {table!r}")
    with closing(_connect()) as connection:
        columns = connection.execute(
            f'PRAGMA table_info("{table}")'
        ).fetchall()
    if not columns:
        raise ValueError(f"Table does not exist: {table!r}")
    return json.dumps(
        [{"name": column[1], "type": column[2]} for column in columns],
        ensure_ascii=True,
    )


@mcp.tool(
    description=(
        "Run one read-only SELECT/WITH query against ShopFlow and return at most "
        "1000 rows as JSON. Use this for data questions that do not need a chart. "
        "Only the seven ShopFlow tables are allowed; write queries are blocked."
    ),
    annotations=_READ_ONLY,
)
def read_query(query: str) -> str:
    """Run a guarded, read-only ShopFlow query."""
    return json.dumps(_query_rows(query), ensure_ascii=True, default=str)


@mcp.tool(
    description=(
        "Run a guarded read-only ShopFlow query and render its results as an "
        "interactive chart inside Claude. Use after selecting a suitable chart "
        "type and result columns: bar for category comparisons, line for dates "
        "over time, and pie for a small set of non-negative shares. The query "
        "must return the chosen x and y columns and no more than 1000 rows. "
        "Check table schemas first; the database has no customer birth-date "
        "field, so it cannot produce actual age groups."
    ),
    annotations=_READ_ONLY,
    meta={"ui": {"resourceUri": CHART_RESOURCE_URI}},
    structured_output=True,
)
def query_and_chart(
    query: str,
    chart_type: Literal["bar", "line", "pie"],
    x: str,
    y: str,
    title: str = "",
) -> InteractiveChartResult:
    """Query ShopFlow safely and return a Plotly figure for the MCP App UI."""
    rows = _query_rows(query)
    if not rows:
        raise ValueError("The query returned no rows to chart.")

    chart_functions = {
        "bar": lambda: bar_chart(rows, x=x, y=y, title=title),
        "line": lambda: line_chart(rows, x=x, y=y, title=title),
        "pie": lambda: pie_chart(rows, names=x, values=y, title=title),
    }
    figure = json.loads(chart_functions[chart_type]())
    summary = (
        f"Interactive {chart_type} chart created with {len(rows)} rows "
        f"using {x!r} and {y!r}."
    )
    return InteractiveChartResult(summary=summary, figure=figure)


@mcp.resource(
    CHART_RESOURCE_URI,
    name="DataPilot Interactive Chart",
    description="Interactive Plotly chart view for query_and_chart results.",
    mime_type="text/html;profile=mcp-app",
    meta={
        "ui": {
            "csp": {"resourceDomains": ["https://cdn.plot.ly"]},
            "prefersBorder": True,
        }
    },
)
def chart_app() -> str:
    """Return the sandboxed HTML app used to display interactive charts."""
    return CHART_RESOURCE_PATH.read_text(encoding="utf-8")


if __name__ == "__main__":
    mcp.run(transport="stdio")
