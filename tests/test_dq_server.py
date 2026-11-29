"""Tests for the read-only ShopFlow data-quality MCP tools."""

import sqlite3
from datetime import datetime, timezone

import pytest

from student.mcp_servers import dq_server


@pytest.fixture
def shopflow_db(tmp_path, monkeypatch):
    database = tmp_path / "shopflow.db"
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(database) as connection:
        connection.execute(
            "CREATE TABLE customers (customer_id INTEGER, email TEXT)"
        )
        connection.executemany(
            "INSERT INTO customers VALUES (?, ?)",
            [(1, "same@example.com"), (2, "same@example.com"), (3, None)],
        )
        connection.execute(
            "CREATE TABLE orders (order_id INTEGER, order_date TEXT)"
        )
        connection.execute(
            "INSERT INTO orders VALUES (?, ?)",
            (1, now),
        )
    monkeypatch.setattr(dq_server, "DB_PATH", database)
    return database


def test_count_rows(shopflow_db):
    assert dq_server.count_rows("customers") == "customers: 3 rows"


def test_check_freshness_detects_latest_timestamp(shopflow_db):
    result = dq_server.check_freshness("orders")
    assert result.startswith("[OK] orders.order_date: latest ")


def test_check_nulls_reports_missing_values(shopflow_db):
    result = dq_server.check_nulls("customers", "email")
    assert result == "[FAIL] customers.email: 1/3 NULL (33.33%)"


def test_check_duplicates_counts_repeated_values(shopflow_db):
    result = dq_server.check_duplicates("customers", "email")
    assert result == "customers.email: 1 duplicate value(s)"


@pytest.mark.parametrize(
    ("tool", "arguments"),
    [
        (dq_server.count_rows, {"table": "customers; DROP TABLE orders"}),
        (dq_server.check_nulls, {"table": "customers", "column": "email; DROP TABLE orders"}),
        (dq_server.check_duplicates, {"table": "customers", "column": "missing"}),
        (dq_server.check_freshness, {"table": "orders", "ts_column": "missing"}),
    ],
)
def test_tools_reject_invalid_identifiers(shopflow_db, tool, arguments):
    with pytest.raises(ValueError):
        tool(**arguments)


def test_database_connection_is_read_only(shopflow_db):
    with dq_server._connect() as connection:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("DELETE FROM customers")
