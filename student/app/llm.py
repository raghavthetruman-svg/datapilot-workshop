"""Groq chat-model configuration for the student app."""

import os
from pathlib import Path

from dotenv import load_dotenv
from langchain_groq import ChatGroq

REPO_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(REPO_ROOT / ".env")


def get_llm() -> ChatGroq:
    """Create the configured Groq model, failing clearly when no API key is set."""
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Set GROQ_API_KEY in the project .env file.")

    return ChatGroq(
        model=os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        temperature=0,
        api_key=api_key,
    )
