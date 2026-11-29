# DataPilot project handoff

Use this note to give another Copilot chat context about the workshop project.
The source code and instructions in this repository are the source of truth.

## Current status

- Modules 0–9 are implemented in the cumulative student Streamlit app, and
  Module 10's Claude Desktop integration is configured and verified.
- The app connects to the SQLite, chart, data-quality, and documentation-search MCP servers.
- The sidebar health snapshot checks row counts for orders, customers, and
  products, plus freshness for orders.
- The RAG server searches the seven workshop markdown files in `docs/` using
  the local ChromaDB index at `data/rag.chroma/`.
- The agent has read-only SQL guardrails and can use bar, line, and pie chart
  tools, plus row-count, freshness, NULL, and duplicate checks. The chart tools
  return Plotly JSON for Streamlit to render.
- Claude Desktop currently has only the `datapilot-dq` and `datapilot-rag`
  servers configured. It can check data quality and search documentation, but
  it cannot run row-level SQL queries or create charts. Use the Streamlit app
  for those tasks unless Claude is later configured with additional servers.
- The ShopFlow database is at `data/shopflow.db`; it contains all seven
  workshop tables and sample rows.
- The database has no customer age or birth-date field, so actual age groups
  cannot be calculated from the current data. “Data type” in order-chart
  requests should be clarified (for example: order status, sales channel, or
  product category).
- The project uses **Groq** (not xAI/Grok). The local `.env` has the API
  settings; never copy its secret key into this note, chat, or Git.

## Start the app

From the folder containing `datapilot-workshop`:

```powershell
.\datapilot-workshop\run.ps1
```

Or, from the repository root:

```powershell
.\run.ps1
```

The app is served at `http://localhost:8501`. Keep the terminal open while
using it; press `Ctrl+C` in that terminal to stop it.

## Using this handoff with another AI tool

This file is a portable project summary, but it is not the whole source code
or a replacement for the module lessons. For code changes or exact debugging,
open or upload the repository as well. The most useful context files are:

- `README.md` — project overview, architecture, quick start, and troubleshooting.
- `student/README.md` — the module-by-module workshop map.
- `student/MODULE_00_SETUP.md` through `student/MODULE_10_CLAUDE.md` — lesson
  steps and checks.
- `tests/` — automated behavior checks.

When sharing the project, do not upload `.env` (it contains the Groq API key),
`.venv/`, Python caches, or the generated `data/rag.chroma/` index. Share
`.env.example` instead. `data/shopflow.db` is generated sample data and can be
rebuilt with `python data\build_shopflow.py` if it is not included. Claude's
local config also contains machine-specific paths; use
`claude_desktop_config.example.json` as a template and update its paths on the
other machine.

For a fresh Windows setup, use Python 3.11 or newer (this project was tested
with Python 3.12.10), create `.env` from `.env.example`, and set `GROQ_API_KEY`
locally. Then run `.\run.ps1` from the repository root. It creates the virtual
environment, installs requirements, builds the sample database if needed,
and launches the student app. If it creates `.env` and stops, add the key and
run it again.

## Useful project files

- `student/app/streamlit_app.py` — Streamlit entry point and chat UI.
- `student/app/chat_agent.py` — agent, conversation memory, and safe-tool list.
- `student/app/guardrails.py` — read-only SQL checks and row limit.
- `student/app/mcp_clients.py` — loads the configured MCP servers.
- `student/app/config/mcp.json` — SQLite, chart, DQ, and RAG server configuration.
- `student/mcp_servers/chart_server.py` — bar, line, and pie chart MCP tools.
- `student/mcp_servers/dq_server.py` — read-only row count and data-quality tools.
- `student/mcp_servers/rag_server.py` — semantic search and document-listing tools.
- `student/mcp_servers/build_rag_index.py` — builds the local documentation index.
- `student/README.md` and `student/MODULE_00_SETUP.md` through
  `student/MODULE_10_CLAUDE.md` — module map and workshop instructions.

## Verification

- The full test suite passed: 43 tests.
- The running app connects to all four MCP servers and exposes 12 safe tools.
- Module 6 live checks passed: customer count (800), top-five categories
  (bar chart), orders per month in 2025 (line chart), and refusal of
  `drop table customers` without calling a tool.
- Module 8's health snapshot returned 4,000 orders, 800 customers, and
  120 products. Orders were marked stale, as expected for the sample data.
- Module 9 live checks confirmed the RAG server answers the VIP-segment
  question and lists all seven documents; database questions still use SQL.
- Module 10's Claude Desktop integration is working. Both `datapilot-dq` and
  `datapilot-rag` loaded, and Claude answered the orders-freshness and
  returns-policy questions in a combined prompt. A request to chart the last
  100 orders by “data type” and age group could not be fulfilled by Claude's
  current tools, and actual age groups are unavailable from the schema.
- The chart MCP server homework is implemented with bar, line, and pie tools.

Suggested prompt for another AI:

> Read `student/PROJECT_HANDOFF.md`, the root `README.md`, and the relevant
> module instructions before helping me. I’m a beginner; explain steps clearly.
> Keep secrets out of chat, preserve the existing Groq setup, and run the
> focused tests for any code change.
