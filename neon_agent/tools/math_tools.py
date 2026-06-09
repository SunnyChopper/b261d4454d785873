"""Safe JavaScript-style arithmetic evaluator."""

from __future__ import annotations

import ast
import math
import re

from langchain_core.tools import tool


class _MathFloorTransformer(ast.NodeTransformer):
    """Rewrite Math.floor(x) calls to a supported function name."""

    def visit_Call(self, node: ast.Call) -> ast.AST:
        self.generic_visit(node)
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "Math"
            and node.func.attr == "floor"
        ):
            return ast.Call(
                func=ast.Name(id="_floor", ctx=ast.Load()),
                args=node.args,
                keywords=node.keywords,
            )
        return node


def _safe_eval(expr: str) -> int:
    """Evaluate a JS-style math expression and return integer result."""
    cleaned = expr.strip()
    cleaned = re.sub(r"\bMath\.floor\b", "_floor", cleaned)

    tree = ast.parse(cleaned, mode="eval")

    allowed_nodes = (
        ast.Expression,
        ast.BinOp,
        ast.UnaryOp,
        ast.Constant,
        ast.Call,
        ast.Name,
        ast.Load,
        ast.Add,
        ast.Sub,
        ast.Mult,
        ast.Div,
        ast.Mod,
        ast.FloorDiv,
        ast.Pow,
        ast.USub,
        ast.UAdd,
    )

    for node in ast.walk(tree):
        if not isinstance(node, allowed_nodes):
            raise ValueError(f"Disallowed syntax: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in ("_floor",):
            raise ValueError(f"Disallowed name: {node.id}")

    result = eval(  # noqa: S307 — AST-validated sandbox
        compile(tree, "<expr>", "eval"),
        {"__builtins__": {}},
        {"_floor": math.floor},
    )
    return int(result)


@tool
def evaluate_expression(expression: str) -> str:
    """Evaluate a JavaScript-style arithmetic expression.

    Supports +, -, *, /, %, parentheses, and Math.floor().
    Returns the integer result as a string.

    Args:
        expression: The math expression to evaluate, e.g. 'Math.floor((7 * 3 + 2) / 5)'
    """
    return str(_safe_eval(expression))
