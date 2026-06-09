"""Tests for math_tools."""

from neon_agent.tools.math_tools import _safe_eval, evaluate_expression


def test_briefing_example():
    assert _safe_eval("Math.floor((7 * 3 + 2) / 5)") == 4


def test_modulo():
    assert _safe_eval("10 % 3") == 1


def test_nested_parens():
    assert _safe_eval("(2 + 3) * 4") == 20


def test_math_floor():
    assert _safe_eval("Math.floor(3.7)") == 3


def test_tool_invoke():
    result = evaluate_expression.invoke({"expression": "Math.floor((7 * 3 + 2) / 5)"})
    assert result == "4"
