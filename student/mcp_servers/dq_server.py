"""MCP tools for read-only ShopFlow data-quality checks."""

import re
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

from mcp.server.fastmcp import FastMCP

REPO_ROOT = Path(__file__).resolve().parents[2]
_database = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/shopflow.db")
DB_PATH = _database if _database.is_absolute() else REPO_ROOT / _database
DB_PATH = DB_PATH.resolve()

_ALLOWED_TABLES = frozenset({
    "customers",
    "products",
    "orders",
    "order_items",
    "returns",
    "support_tickets",
    "web_sessions",
})
_IDENTIFIER = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

mcp = FastMCP("datapilot-dq")


def _connect() -> sqlite3.Connection:
    if not DB_PATH.is_file():
        raise FileNotFoundError(
            f"ShopFlow database not found: {DB_PATH}. "
            "Run python data/build_shopflow.py first."
        )
    return sqlite3.connect(f"{DB_PATH.as_uri()}?mode=ro", uri=True)


def _quote_identifier(name: str) -> str:
    if not _IDENTIFIER.fullmatch(name):
        raise ValueError(f"Invalid SQL identifier: {name!r}")
    return f'"{name}"'


def _table_columns(connection: sqlite3.Connection, table: str) -> list[str]:
    if table not in _ALLOWED_TABLES:
        raise ValueError(f"Table is not allowed: {table!r}")
    columns = [
        row[1]
        for row in connection.execute(
            f"PRAGMA table_info({_quote_identifier(table)})"
        )
    ]
    if not columns:
        raise ValueError(f"Table does not exist in the database: {table!r}")
    return columns


def _validate_column(
    connection: sqlite3.Connection,
    table: str,
    column: str,
) -> str:
    columns = _table_columns(connection, table)
    if column not in columns:
        raise ValueError(f"Column {column!r} does not exist in table {table!r}.")
    return _quote_identifier(column)


def _detect_timestamp_column(
    connection: sqlite3.Connection,
    table: str,
) -> str | None:
    columns = _table_columns(connection, table)
    return next(
        (
            name for name in columns
            if any(part in name.lower() for part in ("date", "_at", "time", "timestamp"))
        ),
        None,
    )


@mcp.tool()
def count_rows(table: str) -> str:
    """Count rows in a ShopFlow table.

    Use this when the user asks how many records a table contains or wants a
    quick size check. The `table` must be one of the seven ShopFlow tables.
    """
    with _connect() as connection:
        _table_columns(connection, table)
        count = connection.execute(
            f"SELECT COUNT(*) FROM {_quote_identifier(table)}"
        ).fetchone()[0]
    return f"{table}: {count} rows"


@mcp.tool()
def check_freshness(table: str, ts_column: str | None = None) -> str:
    """Check how recently a ShopFlow table was updated.

    Use this when asked whether data is current or fresh. If `ts_column` is
    omitted, the tool picks a date/time-looking column from the table.
    """
    with _connect() as connection:
        column = ts_column or _detect_timestamp_column(connection, table)
        if column is None:
            return f"{table}: no timestamp column found."
        quoted_column = _validate_column(connection, table, column)
        value = connection.execute(
            f"SELECT MAX({quoted_column}) FROM {_quote_identifier(table)}"
        ).fetchone()[0]

    if value is None:
        return f"{table}.{column}: no rows."
    try:
        latest = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return f"{table}.{column}: latest value {value!r} is not a parseable timestamp."
    if latest.tzinfo is None:
        latest = latest.replace(tzinfo=timezone.utc)

    age_hours = (datetime.now(timezone.utc) - latest).total_seconds() / 3600
    badge = "OK" if 0 <= age_hours < 24 else "STALE"
    return f"[{badge}] {table}.{column}: latest {latest.date()} ({age_hours:.1f} h ago)"


@mcp.tool()
def check_nulls(table: str, column: str) -> str:
    """Count missing values in a ShopFlow table column.

    Use this when asked whether a field has missing data, for example whether
    customer emails or order customer IDs contain NULL values.
    """
    with _connect() as connection:
        quoted_column = _validate_column(connection, table, column)
        quoted_table = _quote_identifier(table)
        total, null_count = connection.execute(
            f"SELECT COUNT(*), "
            f"SUM(CASE WHEN {quoted_column} IS NULL THEN 1 ELSE 0 END) "
            f"FROM {quoted_table}"
        ).fetchone()

    null_count = null_count or 0
    percentage = null_count * 100 / total if total else 0
    badge = "OK" if percentage < 1 else ("WARN" if percentage < 5 else "FAIL")
    return (
        f"[{badge}] {table}.{column}: {null_count}/{total} NULL "
        f"({percentage:.2f}%)"
    )


@mcp.tool()
def check_duplicates(table: str, column: str) -> str:
    """Count repeated non-NULL values in a ShopFlow table column.

    Use this when asked whether a key or identifying field contains duplicate
    values, for example duplicate customer emails or order IDs.
    """
    with _connect() as connection:
        quoted_column = _validate_column(connection, table, column)
        quoted_table = _quote_identifier(table)
        duplicate_count = connection.execute(
            f"SELECT COALESCE(SUM(value_count - 1), 0) FROM ("
            f"SELECT COUNT(*) AS value_count FROM {quoted_table} "
            f"WHERE {quoted_column} IS NOT NULL "
            f"GROUP BY {quoted_column} HAVING COUNT(*) > 1)"
        ).fetchone()[0]
    return f"{table}.{column}: {duplicate_count} duplicate value(s)"


if __name__ == "__main__":
    mcp.run(transport="stdio")
