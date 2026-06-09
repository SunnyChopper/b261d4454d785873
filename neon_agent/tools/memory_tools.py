"""Session memory for transmission verification."""

from __future__ import annotations

from langchain_core.tools import tool

_transmission_history: list[dict[str, str]] = []


def record_transmission(prompt: str, text: str) -> None:
    """Record a speak_text response for later recall."""
    _transmission_history.append({"prompt": prompt, "text": text})


def get_transmission_history() -> list[dict[str, str]]:
    return list(_transmission_history)


def clear_transmission_history() -> None:
    _transmission_history.clear()


def _find_word_in_transmission(transmission_index: int, word_position: int) -> str:
    if transmission_index < 1 or transmission_index > len(_transmission_history):
        raise IndexError(
            f"Transmission index {transmission_index} out of range "
            f"(1-{len(_transmission_history)})"
        )
    text = _transmission_history[transmission_index - 1]["text"]
    words = text.split()
    if word_position < 1 or word_position > len(words):
        raise IndexError(
            f"Word position {word_position} out of range (1-{len(words)})"
        )
    return words[word_position - 1].strip(".,;:!?")


@tool
def recall_transmission(transmission_number: int, word_position: int) -> str:
    """Recall a specific word from a prior speak_text transmission.

    Args:
        transmission_number: 1-based index of the earlier transmission
        word_position: 1-based word position within that transmission
    """
    return _find_word_in_transmission(transmission_number, word_position)
