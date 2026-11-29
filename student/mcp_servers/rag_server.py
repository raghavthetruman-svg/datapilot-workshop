"""MCP tools for semantic search over the ShopFlow documentation."""

from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path
from typing import Any

os.environ.setdefault("ANONYMIZED_TELEMETRY", "False")
os.environ.setdefault("CHROMA_TELEMETRY_IMPL", "none")

with contextlib.redirect_stdout(sys.stderr):
    import chromadb

from mcp.server.fastmcp import FastMCP

ROOT = Path(__file__).resolve().parents[2]
INDEX_DIR = ROOT / "data" / "rag.chroma"
COLLECTION = "shopflow_docs"

mcp = FastMCP("datapilot-rag")
_collection: Any | None = None


def _get_collection() -> Any:
    global _collection
    if _collection is None:
        if not INDEX_DIR.is_dir():
            raise FileNotFoundError(
                f"RAG index not found at {INDEX_DIR}. "
                "Run python student/mcp_servers/build_rag_index.py first."
            )
        with contextlib.redirect_stdout(sys.stderr):
            client = chromadb.PersistentClient(path=str(INDEX_DIR))
            _collection = client.get_collection(name=COLLECTION)
    return _collection


@mcp.tool()
def search_docs(query: str, k: int = 3) -> str:
    """Search ShopFlow documentation for concepts, policies, and definitions.

    Use for questions such as what a customer segment means or what the
    returns policy says. Use SQL tools instead for facts stored in the database.
    """
    result_count = max(1, min(int(k), 5))
    with contextlib.redirect_stdout(sys.stderr):
        result = _get_collection().query(
            query_texts=[query],
            n_results=result_count,
            include=["documents", "metadatas"],
        )

    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    if not documents:
        return "No matching documents found."

    excerpts = []
    for index, document in enumerate(documents):
        metadata = metadatas[index] if index < len(metadatas) else None
        title = (metadata or {}).get("title", "(untitled)")
        excerpts.append(f"--- {title} ---\n{document.strip()}")
    return "\n\n".join(excerpts)


@mcp.tool()
def list_docs() -> str:
    """List the titles of documents available for semantic search.

    Use when the user asks what documentation is available.
    """
    with contextlib.redirect_stdout(sys.stderr):
        result = _get_collection().get(include=["metadatas"])
    metadatas = result.get("metadatas") or []
    if not metadatas:
        return "No documents are available."

    metadatas.sort(key=lambda metadata: (metadata or {}).get("title", ""))
    lines = [
        f"- {metadata.get('title', '?')} ({metadata.get('file', '?')})"
        for metadata in metadatas
    ]
    return "Available documents:\n" + "\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
