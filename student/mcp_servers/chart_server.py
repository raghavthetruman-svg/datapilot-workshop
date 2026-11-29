"""MCP tools that turn SQL result rows into Plotly charts."""

from typing import Any

import pandas as pd
import plotly.express as px
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("datapilot-chart")
_MAX_ROWS = 1000


def _dataframe(
    data: list[dict[str, Any]],
    x: str,
    y: str,
) -> pd.DataFrame:
    if not data:
        raise ValueError("Chart data must contain at least one row.")
    if len(data) > _MAX_ROWS:
        raise ValueError(f"Chart data cannot exceed {_MAX_ROWS} rows.")

    frame = pd.DataFrame(data)
    missing = {x, y} - set(frame.columns)
    if missing:
        raise ValueError(f"Chart data is missing columns: {sorted(missing)}")
    try:
        frame[y] = pd.to_numeric(frame[y], errors="raise")
    except (TypeError, ValueError) as error:
        raise ValueError(f"Chart measure {y!r} must be numeric.") from error
    return frame


@mcp.tool()
def bar_chart(
    data: list[dict[str, Any]],
    x: str,
    y: str,
    title: str = "",
) -> str:
    """Create a bar chart for comparing numeric values across categories.

    Use this for ranked or grouped results such as top product categories by
    revenue. Pass the SQL result rows as `data`, the category column as `x`,
    and the numeric measure as `y`. Do not use it for time trends or shares
    of a whole.
    """
    frame = _dataframe(data, x, y)
    figure = px.bar(frame, x=x, y=y, title=title or f"{y} by {x}")
    return figure.to_json()


@mcp.tool()
def line_chart(
    data: list[dict[str, Any]],
    x: str,
    y: str,
    title: str = "",
) -> str:
    """Create a line chart for a numeric measure over time.

    Use this when `x` is a date or time column and `y` is a numeric measure,
    such as orders per month. Pass the SQL result rows as `data`; rows are
    sorted chronologically before rendering. Do not use it for categories
    that have no natural order.
    """
    frame = _dataframe(data, x, y)
    try:
        frame[x] = pd.to_datetime(frame[x], format="mixed", errors="raise")
    except (TypeError, ValueError) as error:
        raise ValueError(f"Line-chart x column {x!r} must contain dates.") from error
    frame = frame.sort_values(x)
    figure = px.line(
        frame,
        x=x,
        y=y,
        markers=True,
        title=title or f"{y} over {x}",
    )
    return figure.to_json()


@mcp.tool()
def pie_chart(
    data: list[dict[str, Any]],
    names: str,
    values: str,
    title: str = "",
) -> str:
    """Create a pie chart showing category shares of a whole.

    Use this for a small set of non-negative values that add up to a meaningful
    total, such as orders by channel. Pass SQL result rows as `data`, the
    category column as `names`, and the numeric measure as `values`. Do not use
    it for time series or when categories are too numerous to read clearly.
    """
    frame = _dataframe(data, names, values)
    if len(frame) < 2:
        raise ValueError("Pie charts require at least two categories.")
    if (frame[values] < 0).any():
        raise ValueError("Pie-chart values must be non-negative.")
    figure = px.pie(
        frame,
        names=names,
        values=values,
        title=title or f"{values} by {names}",
    )
    return figure.to_json()


if __name__ == "__main__":
    mcp.run()
