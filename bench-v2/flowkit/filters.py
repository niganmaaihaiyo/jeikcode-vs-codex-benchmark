"""Safe predicate expression parser and evaluator for record filtering."""

from __future__ import annotations

import ast
from typing import Any

from flowkit.errors import ValidationError

_ALLOWED_CMP = {
    ast.Eq: lambda a, b: a == b,
    ast.NotEq: lambda a, b: a != b,
    ast.Lt: lambda a, b: a < b,
    ast.LtE: lambda a, b: a <= b,
    ast.Gt: lambda a, b: a > b,
    ast.GtE: lambda a, b: a >= b,
    ast.In: lambda a, b: a in b,
    ast.NotIn: lambda a, b: a not in b,
}


def _resolve_dotted(node: ast.AST, context: dict[str, Any]) -> Any:
    if isinstance(node, ast.Name):
        if node.id in context:
            return context[node.id]
        return None
    if isinstance(node, ast.Attribute):
        base = _resolve_dotted(node.value, context)
        if isinstance(base, dict):
            return base.get(node.attr)
        return getattr(base, node.attr, None)
    raise ValidationError(f"Unsupported attribute access in expression: {ast.dump(node)}")


def _eval_node(node: ast.AST, context: dict[str, Any]) -> Any:
    if isinstance(node, ast.Expression):
        return _eval_node(node.body, context)
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Name, ast.Attribute)):
        return _resolve_dotted(node, context)
    if isinstance(node, (ast.List, ast.Tuple, ast.Set)):
        return [_eval_node(el, context) for el in node.elts]
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not bool(_eval_node(node.operand, context))
    if isinstance(node, ast.BoolOp):
        if isinstance(node.op, ast.And):
            return all(bool(_eval_node(v, context)) for v in node.values)
        if isinstance(node.op, ast.Or):
            return any(bool(_eval_node(v, context)) for v in node.values)
    if isinstance(node, ast.Compare):
        left = _eval_node(node.left, context)
        for op, comparator in zip(node.ops, node.comparators):
            fn = _ALLOWED_CMP.get(type(op))
            if fn is None:
                raise ValidationError(f"Unsupported comparison operator: {type(op).__name__}")
            right = _eval_node(comparator, context)
            try:
                if not fn(left, right):
                    return False
            except TypeError:
                return False
            left = right
        return True
    raise ValidationError(f"Unsupported syntax in filter expression: {type(node).__name__}")


def validate_expression(expr: str) -> ast.Expression:
    """Parse and statically validate a predicate expression."""
    if not isinstance(expr, str) or not expr.strip():
        raise ValidationError("Filter expression must be a non-empty string")
    try:
        tree = ast.parse(expr, mode="eval")
    except SyntaxError as exc:
        raise ValidationError(f"Invalid filter expression '{expr}': {exc}") from exc
    _check_ast_safety(tree)
    return tree


def _check_ast_safety(node: ast.AST) -> None:
    allowed = (
        ast.Expression,
        ast.Constant,
        ast.Name,
        ast.Attribute,
        ast.Load,
        ast.List,
        ast.Tuple,
        ast.Set,
        ast.UnaryOp,
        ast.Not,
        ast.BoolOp,
        ast.And,
        ast.Or,
        ast.Compare,
        ast.Eq,
        ast.NotEq,
        ast.Lt,
        ast.LtE,
        ast.Gt,
        ast.GtE,
        ast.In,
        ast.NotIn,
    )
    for child in ast.walk(node):
        if not isinstance(child, allowed):
            raise ValidationError(f"Disallowed expression construct: {type(child).__name__}")


def evaluate_expression(expr: str, context: dict[str, Any]) -> bool:
    """Evaluate a boolean predicate expression against a context dict."""
    tree = validate_expression(expr)
    return bool(_eval_node(tree, context))
