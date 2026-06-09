"""Tests for crew_tools."""

from neon_agent.tools.crew_tools import set_manifest_content, crew_manifest_lookup, reset_manifest_cache


def test_manifest_returns_full_resume(sample_resume):
    reset_manifest_cache()
    set_manifest_content(sample_resume)
    result = crew_manifest_lookup.invoke({"query": "education"})
    assert "MIT" in result or "Stanford" in result
    assert "TechCorp" in result or "Gravie" in result or "Take Command" in result
