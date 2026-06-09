"""Tests for memory_tools."""

from neon_agent.tools.memory_tools import (
    record_transmission,
    recall_transmission,
    clear_transmission_history,
)


def test_recall_transmission():
    clear_transmission_history()
    record_transmission(
        "Transmit crew member's recent deployment.",
        "Led the infrastructure team at TechCorp through a major cloud migration in 2025.",
    )
    word = recall_transmission.invoke({"transmission_number": 1, "word_position": 3})
    assert word == "infrastructure"
