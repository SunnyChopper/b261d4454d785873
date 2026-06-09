"""Tests for wiki_tools."""

from unittest.mock import patch, MagicMock

from neon_agent.tools.wiki_tools import fetch_summary_word, _tokenize_words


def test_tokenize_words():
    words = _tokenize_words("Saturn is the sixth planet from the Sun.")
    assert words[0] == "Saturn"
    assert words[-1] == "Sun"


@patch("neon_agent.tools.wiki_tools.httpx.Client")
def test_fetch_summary_word(mock_client_cls):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {
        "extract": "Saturn is the sixth planet from the Sun."
    }
    mock_resp.raise_for_status = MagicMock()
    mock_client = MagicMock()
    mock_client.__enter__ = MagicMock(return_value=mock_client)
    mock_client.__exit__ = MagicMock(return_value=False)
    mock_client.get.return_value = mock_resp
    mock_client_cls.return_value = mock_client

    assert fetch_summary_word("Saturn", 8) == "Sun"


def test_fetch_summary_word_live():
    """Optional live Wikipedia check (skipped on 403/network)."""
    import httpx as hx

    try:
        word = fetch_summary_word("Saturn", 1)
        assert word == "Saturn"
    except hx.HTTPStatusError:
        import pytest

        pytest.skip("Wikipedia API unavailable")
