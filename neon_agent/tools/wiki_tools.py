"""Wikipedia knowledge archive tool."""

from __future__ import annotations

from urllib.parse import quote

import httpx
from langchain_core.tools import tool

WIKI_SUMMARY_URL = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
WIKI_HEADERS = {
    "User-Agent": (
        "NEONChallengeAgent/1.0 "
        "(neon-challenge; contact: ishy.singh@gmail.com) httpx"
    ),
    "Accept": "application/json",
}


def _tokenize_words(text: str) -> list[str]:
    """Split text into words, stripping common edge punctuation."""
    words: list[str] = []
    for raw in text.split():
        w = raw.strip(".,;:!?\"'()[]{}")
        if w:
            words.append(w)
    return words


def _encode_title(title: str) -> str:
    normalized = title.strip().replace(" ", "_")
    return quote(normalized, safe="_()")


def fetch_summary_word(title: str, word_index: int) -> str:
    """Fetch Wikipedia summary and return the Nth word (1-based)."""
    encoded = _encode_title(title)
    url = WIKI_SUMMARY_URL.format(title=encoded)
    with httpx.Client(timeout=15.0, headers=WIKI_HEADERS) as client:
        resp = client.get(url)
        resp.raise_for_status()
        data = resp.json()
    extract = data.get("extract", data.get("description", ""))
    words = _tokenize_words(extract)
    if word_index < 1 or word_index > len(words):
        raise IndexError(
            f"Word index {word_index} out of range (1-{len(words)})"
        )
    return words[word_index - 1]


@tool
def knowledge_archive_word(title: str, word_position: int) -> str:
    """Fetch the Nth word from a Wikipedia knowledge archive entry.

    Args:
        title: Wikipedia article title, e.g. 'Saturn' or 'Europa (moon)'
        word_position: 1-based word position, e.g. 8 for the 8th word
    """
    return fetch_summary_word(title, word_position)
