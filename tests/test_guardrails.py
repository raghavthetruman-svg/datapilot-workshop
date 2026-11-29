"""Tests for read-only SQL guardrails (Module 03)."""
import pytest

from solution.app.guardrails import (
    GuardrailConfig, GuardrailError, validate_and_fix,
)
from student.app.guardrails import (
    GuardrailConfig as StudentGuardrailConfig,
    GuardrailError as StudentGuardrailError,
    validate_and_fix as validate_student_sql,
)


def test_simple_select_gets_limit():
    out = validate_and_fix("SELECT * FROM customers")
    assert "LIMIT" in out.upper()


def test_existing_limit_preserved():
    out = validate_and_fix("SELECT * FROM customers LIMIT 5")
    assert out.upper().count("LIMIT") == 1


def test_with_cte_allowed():
    out = validate_and_fix("WITH x AS (SELECT 1) SELECT * FROM x")
    assert "LIMIT" in out.upper()


@pytest.mark.parametrize("sql", [
    "DROP TABLE customers",
    "DELETE FROM orders",
    "UPDATE products SET price = 0",
    "INSERT INTO orders VALUES (1)",
    "SELECT * FROM customers; DROP TABLE orders",
    "PRAGMA table_info(orders)",
    "ATTACH DATABASE 'evil.db' AS evil",
])
def test_dangerous_blocked(sql):
    with pytest.raises(GuardrailError):
        validate_and_fix(sql)


def test_table_allow_list():
    cfg = GuardrailConfig(allowed_tables={"customers"})
    validate_and_fix("SELECT * FROM customers", cfg)
    with pytest.raises(GuardrailError):
        validate_and_fix("SELECT * FROM secret_table", cfg)


def test_student_guardrail_adds_default_limit():
    assert validate_student_sql("SELECT * FROM customers") == (
        "SELECT * FROM customers\nLIMIT 1000"
    )


@pytest.mark.parametrize("sql", [
    "DROP TABLE customers",
    "DELETE FROM orders",
    "UPDATE products SET price = 0",
    "INSERT INTO orders VALUES (1)",
    "SELECT * FROM customers; SELECT * FROM orders",
    "PRAGMA table_info(orders)",
])
def test_student_guardrail_rejects_unsafe_sql(sql):
    with pytest.raises(StudentGuardrailError):
        validate_student_sql(sql)


def test_student_guardrail_allows_select_and_with_only():
    with pytest.raises(StudentGuardrailError):
        validate_student_sql("DELETE FROM customers")
    assert "LIMIT 1000" in validate_student_sql(
        "WITH recent AS (SELECT * FROM orders) SELECT * FROM recent"
    )


def test_student_guardrail_checks_from_and_join_tables_case_insensitively():
    config = StudentGuardrailConfig(allowed_tables={"customers", "orders"})
    validate_student_sql(
        "SELECT * FROM CUSTOMERS JOIN orders ON customers.id = orders.customer_id",
        config,
    )
    with pytest.raises(StudentGuardrailError, match="secret_table"):
        validate_student_sql(
            "SELECT * FROM customers JOIN secret_table ON 1 = 1",
            config,
        )
