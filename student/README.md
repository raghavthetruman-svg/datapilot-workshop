# DataPilot — Student Workshop Map

You're building a **production-feel SQL + Data-Quality chat agent** powered by
[MCP](https://modelcontextprotocol.io). One chat tab, one agent, real tools
served by real MCP servers.

The student app currently connects to four MCP servers: SQLite for guarded
read queries, `datapilot-chart` for bar/line/pie charts, `datapilot-dq` for
row-count, freshness, NULL, and duplicate checks, and `datapilot-rag` for
documentation search.

## Architecture (what you ship)

```
Streamlit UI → ChatAgent (LangGraph + SQL guardrails) → MCP servers:
  SQLite  → guarded read queries against data/shopflow.db
  Chart   → bar, line, and pie charts
  DQ      → counts, freshness, NULLs, and duplicates
  RAG     → semantic search over docs/ using data/rag.chroma/
```

## How to build it

Open and follow each MODULE card **in order**.

### Phase 1 — Foundation (90 min)
| # | Card | Time | What you'll build |
|---|---|---|---|
| 00 | [MODULE_00_SETUP.md](MODULE_00_SETUP.md) | 10 | venv, deps, Groq key, `uvx` check |
| 01 | [MODULE_01_MCP.md](MODULE_01_MCP.md) | 15 | `mcp_clients.py` — spawn sqlite-mcp, list 6 tools |
| 02 | [MODULE_02_CHAT.md](MODULE_02_CHAT.md) | 25 | `chat_agent.py` — LangGraph ReAct + memory |
| 03 | [MODULE_03_GUARDRAILS.md](MODULE_03_GUARDRAILS.md) | 15 | `guardrails.py` — block DROP/UPDATE, force LIMIT |
| 04 | [MODULE_04_CHARTS.md](MODULE_04_CHARTS.md) | 10 | `charts.py` — auto line/bar picker |
| 05 | [MODULE_05_CONFIG.md](MODULE_05_CONFIG.md) | 15 | `config/mcp.json` tour — swap to any DB |

### Phase 2 — Platform (90 min)
| # | Card | Time | What you'll build |
|---|---|---|---|
| 06 | [MODULE_06_RECAP.md](MODULE_06_RECAP.md) | 10 | reconnect, smoke test |
| 07 | [MODULE_07_DQ_SERVER.md](MODULE_07_DQ_SERVER.md) | 25 | **your own MCP server** with 4 DQ tools |
| 08 | [MODULE_08_HEALTH.md](MODULE_08_HEALTH.md) | 15 | sidebar health snapshot |
| 09 | [MODULE_09_RAG.md](MODULE_09_RAG.md) | 25 | **a second MCP server** with semantic search over `docs/` |
| 10 | [MODULE_10_CLAUDE.md](MODULE_10_CLAUDE.md) | 20 | connect DQ, RAG, and interactive charts to **Claude Desktop** |

### Homework after Module 04 — chart MCP server

The chart picker has been moved from the student app into
`student/mcp_servers/chart_server.py`. It exposes `bar_chart`, `line_chart`,
and `pie_chart`; each tool's docstring tells the agent when to use it.
The Streamlit app renders the Plotly JSON returned by the selected tool.

For Claude Desktop, `student/mcp_servers/claude_chart_app_server.py` adds
read-only SQL tools and an MCP App that renders interactive Plotly charts.
It is a separate server because Claude needs the MCP App UI resource to show
the chart inline.

## Stuck?

Each MODULE card ends with a **CHECK** section. If yours doesn't pass, copy
`solution/app/<file>.py` over your `student/app/<file>.py` and keep going.

## Files you will write (cumulative)

```
student/
├── app/
│   ├── streamlit_app.py    # grows every module
│   ├── mcp_clients.py      # Module 01
│   ├── chat_agent.py       # Module 02 (+ guardrail in Module 03)
│   ├── guardrails.py       # Module 03
│   ├── llm.py              # Module 02
│   └── config/mcp.json     # Module 01 (+ updated in 05, 07, 09)
└── mcp_servers/
    ├── chart_server.py     # Homework after Module 04
    ├── dq_server.py        # Module 07  ← your own MCP server!
    ├── rag_server.py       # Module 09  ← semantic search
    ├── build_rag_index.py  # Module 09
    ├── claude_chart_app_server.py # Claude read-only queries + chart UI
    └── chart_app.html      # MCP App interactive Plotly view
```
