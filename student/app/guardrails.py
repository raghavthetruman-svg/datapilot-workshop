"""Read-only SQL checks for queries sent through the SQLite MCP tool."""

import re
from dataclasses import dataclass


_FORBIDDEN = re.compile(
    r"\b(insert|update|delete|drop|alter|truncate|create|replace|"
    r"grant|revoke|attach|detach|pragma|copy|vacuum|reindex)\b",
    re.IGNORECASE,
)
_MULTI_STATEMENT = re.compile(r";\s*\S")
_TABLE_REFERENCE = re.compile(
    r"\b(?:from|join)\s+([A-Za-z_][\w]*)",
    re.IGNORECASE,
)


class GuardrailError(ValueError):
    """Raised when a SQL query fails a safety check."""


@dataclass
class GuardrailConfig:
    max_rows: int = 1000
    allowed_tables: set[str] | None = None


def validate_and_fix(sql: str, cfg: GuardrailConfig | None = None) -> str:
    """Allow a single read-only SELECT/WITH query and add a row limit if needed."""
    config = cfg or GuardrailConfig()
    query = sql.strip()
    if not query:
        raise GuardrailError("Empty query.")
    if config.max_rows < 1:
        raise GuardrailError("max_rows must be at least 1.")
    if _MULTI_STATEMENT.search(query):
        raise GuardrailError("Multiple statements are not allowed.")

    query = query.rstrip(";").strip()
    if _FORBIDDEN.search(query):
        raise GuardrailError("Write, DDL, and administrative SQL is not allowed.")
    if not re.match(r"^(select|with)\b", query, re.IGNORECASE):
        raise GuardrailError("Query must start with SELECT or WITH.")

    if config.allowed_tables is not None:
        allowed = {table.casefold() for table in config.allowed_tables}
        used = {
            table.casefold()
            for table in _TABLE_REFERENCE.findall(query)
        }
        disallowed = used - allowed
        if disallowed:
            raise GuardrailError(
                f"Tables not in allow-list: {', '.join(sorted(disallowed))}"
            )

    if not re.search(r"\blimit\b", query, re.IGNORECASE):
        query = f"{query}\nLIMIT {config.max_rows}"
    return query
