"""Shared pytest fixtures."""

from pathlib import Path

import pytest

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def sample_resume() -> str:
    return (FIXTURES_DIR / "crew_manifest.txt").read_text(encoding="utf-8")
