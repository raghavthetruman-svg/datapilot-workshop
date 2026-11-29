"""Build a persistent Chroma index from the workshop documentation."""

from __future__ import annotations

import sys
from pathlib import Path

import chromadb

ROOT = Path(__file__).resolve().parents[2]
DOCS_DIR = ROOT / "docs"
INDEX_DIR = ROOT / "data" / "rag.chroma"
COLLECTION = "shopflow_docs"


def main() -> int:
    if not DOCS_DIR.is_dir():
        print(f"ERROR: docs/ not found at {DOCS_DIR}", file=sys.stderr)
        return 1

    markdown_files = sorted(DOCS_DIR.glob("*.md"))
    if not markdown_files:
        print(f"ERROR: no .md files in {DOCS_DIR}", file=sys.stderr)
        return 1

    documents: list[str] = []
    ids: list[str] = []
    metadatas: list[dict[str, str]] = []
    for markdown_file in markdown_files:
        text = markdown_file.read_text(encoding="utf-8").strip()
        if not text:
            print(f"ERROR: {markdown_file.name} is empty", file=sys.stderr)
            return 1
        title = next(
            (
                line.lstrip("# ").strip()
                for line in text.splitlines()
                if line.startswith("#")
            ),
            markdown_file.stem,
        )
        ids.append(markdown_file.stem)
        documents.append(text)
        metadatas.append({"title": title, "file": markdown_file.name})

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/3] Opening Chroma at {INDEX_DIR}", flush=True)
    client = chromadb.PersistentClient(path=str(INDEX_DIR))

    existing_collections = {
        collection.name for collection in client.list_collections()
    }
    if COLLECTION in existing_collections:
        client.delete_collection(COLLECTION)
    collection = client.create_collection(name=COLLECTION)

    print(
        f"[2/3] Embedding {len(ids)} documents (the first run may download a model)...",
        flush=True,
    )
    collection.add(ids=ids, documents=documents, metadatas=metadatas)

    print(f"[3/3] Indexed {len(ids)} documents into {INDEX_DIR}")
    for metadata in metadatas:
        print(f"  - {metadata['file']:30s}  {metadata['title']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
