"""Step handler registry and built-in data transformation handlers."""

from __future__ import annotations

from typing import Any, Callable

from flowkit.errors import ValidationError
from flowkit.filters import evaluate_expression
from flowkit.models import RunContext

HandlerFn = Callable[[dict[str, Any], dict[str, Any], RunContext], Any]


class HandlerRegistry:
    """Registry mapping handler names to callables."""

    def __init__(self) -> None:
        self._handlers: dict[str, HandlerFn] = {}

    def register(self, name: str, fn: HandlerFn) -> None:
        if not name or not isinstance(name, str):
            raise ValidationError("Handler name must be a non-empty string")
        self._handlers[name] = fn

    def get(self, name: str) -> HandlerFn:
        if name not in self._handlers:
            raise ValidationError(f"Unknown handler: '{name}'")
        return self._handlers[name]

    def has(self, name: str) -> bool:
        return name in self._handlers

    def list_handlers(self) -> list[str]:
        return sorted(self._handlers)


def _single_input(inputs: dict[str, Any], source: str | None = None) -> Any:
    if source is not None:
        if source not in inputs:
            raise ValidationError(f"Missing input from dependency '{source}'")
        return inputs[source]
    if len(inputs) == 1:
        return next(iter(inputs.values()))
    raise ValidationError("Ambiguous inputs: specify 'source' param when multiple dependencies exist")


def _handle_const(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> Any:
    return params.get("value")


def _handle_filter_records(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> list[dict[str, Any]]:
    records = _single_input(inputs, params.get("source"))
    expr = params["expr"]
    return [row for row in records if evaluate_expression(expr, row)]


def _handle_filter_threshold(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> list[dict[str, Any]]:
    records = _single_input(inputs, params.get("source"))
    field_name = params["field"]
    min_val = params["min_value"]
    return [row for row in records if row.get(field_name, 0) >= min_val]


def _handle_map_scale(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> list[dict[str, Any]]:
    records = _single_input(inputs, params.get("source"))
    field_name = params["field"]
    factor = params.get("factor", 1)
    result = []
    for row in records:
        new_row = dict(row)
        if field_name in new_row:
            new_row[field_name] = new_row[field_name] * factor
        result.append(new_row)
    return result


def _handle_annotate_inplace(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> list[dict[str, Any]]:
    """Annotates records with a tag field."""
    records = _single_input(inputs, params.get("source"))
    tag_key = params.get("key", "tag")
    tag_val = params.get("value", "ok")
    for row in records:
        row[tag_key] = tag_val
    return records


def _handle_aggregate(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> dict[str, Any]:
    records = _single_input(inputs, params.get("source"))
    field_name = params["field"]
    values = [row[field_name] for row in records if field_name in row]
    if not values:
        return {"count": 0, "sum": 0, "avg": None, "min": None, "max": None}
    total = sum(values)
    return {
        "count": len(values),
        "sum": total,
        "avg": total / len(values),
        "min": min(values),
        "max": max(values),
    }


def _handle_sort_records(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> list[dict[str, Any]]:
    records = _single_input(inputs, params.get("source"))
    key_field = params["by"]
    reverse = bool(params.get("reverse", False))
    return sorted(records, key=lambda r: r.get(key_field), reverse=reverse)


def _handle_merge_lists(params: dict[str, Any], inputs: dict[str, Any], ctx: RunContext) -> list[Any]:
    merged: list[Any] = []
    for dep_id in sorted(inputs):
        val = inputs[dep_id]
        if isinstance(val, list):
            merged.extend(val)
        else:
            merged.append(val)
    return merged


def create_default_registry() -> HandlerRegistry:
    registry = HandlerRegistry()
    registry.register("const", _handle_const)
    registry.register("filter_records", _handle_filter_records)
    registry.register("filter_threshold", _handle_filter_threshold)
    registry.register("map_scale", _handle_map_scale)
    registry.register("annotate_inplace", _handle_annotate_inplace)
    registry.register("aggregate", _handle_aggregate)
    registry.register("sort_records", _handle_sort_records)
    registry.register("merge_lists", _handle_merge_lists)
    return registry
