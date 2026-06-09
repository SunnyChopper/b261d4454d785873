"""Crew manifest lookup tool."""

from __future__ import annotations

from pathlib import Path

from langchain_core.tools import tool

from neon_agent.config import get_settings

_manifest_cache: str | None = None


def load_manifest(path: Path | None = None) -> str:
    global _manifest_cache
    if _manifest_cache is not None:
        return _manifest_cache
    p = path or get_settings().crew_manifest_path
    if not p.exists():
        raise FileNotFoundError(f"Crew manifest not found: {p}")
    _manifest_cache = p.read_text(encoding="utf-8")
    return _manifest_cache


def reset_manifest_cache() -> None:
    global _manifest_cache
    _manifest_cache = None


def set_manifest_content(content: str) -> None:
    global _manifest_cache
    _manifest_cache = content


@tool
def crew_manifest_lookup(query: str) -> str:
    """Return the crew member's resume/manifest for answering manifest questions.

    The caller (LLM) should extract the relevant facts from the returned content.

    Args:
        query: What information is needed from the crew manifest
    """
    manifest = load_manifest()
    return manifest
