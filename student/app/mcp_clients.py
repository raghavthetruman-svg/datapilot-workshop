"""Load configured MCP servers and discover their LangChain tools."""

import asyncio
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG = Path(__file__).parent / "config" / "mcp.json"
ENV_VAR = re.compile(r"\$\{([^}]+)\}")

load_dotenv(REPO_ROOT / ".env")


def _load_config() -> dict[str, dict[str, Any]]:
    """Read the MCP config and expand its environment-variable placeholders."""
    raw = CONFIG.read_text(encoding="utf-8")

    def replace_env_var(match: re.Match[str]) -> str:
        name = match.group(1)
        value = os.environ.get(name)
        if value is None:
            raise RuntimeError(f"Missing environment variable {name!r} used by {CONFIG}")
        if name == "SHOPFLOW_DB":
            db_path = Path(value)
            if not db_path.is_absolute():
                db_path = REPO_ROOT / db_path
            value = str(db_path.resolve())
        return value.replace("\\", "\\\\")

    config = json.loads(ENV_VAR.sub(replace_env_var, raw))
    return config["mcpServers"]


def load_mcp_tools() -> tuple[list[BaseTool], dict[str, dict[str, Any]]]:
    """Start configured servers and return their tools and server config."""
    config = _load_config()
    for server in config.values():
        if server.get("command") != "python":
            continue
        server["command"] = sys.executable
        args = server.get("args", [])
        if args and Path(args[0]).suffix == ".py":
            script = Path(args[0])
            if not script.is_absolute():
                args[0] = str((REPO_ROOT / script).resolve())

    client = MultiServerMCPClient(config)
    tools = asyncio.run(client.get_tools())
    return tools, config
