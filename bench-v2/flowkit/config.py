"""Pipeline configuration loader and variable template resolver."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from flowkit.errors import ConfigError, ValidationError
from flowkit.models import NodeSpec, PipelineSpec

_VAR_PATTERN = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)(?::([^}]*))?\}")


def _resolve_string(template: str, variables: dict[str, Any]) -> Any:
    full_match = _VAR_PATTERN.fullmatch(template)
    if full_match:
        key, default = full_match.group(1), full_match.group(2)
        if key in variables:
            return variables[key]
        if default is not None:
            return _coerce_default(default)
        raise ConfigError(f"Missing required variable: '{key}'")

    def replacer(match: re.Match[str]) -> str:
        key, default = match.group(1), match.group(2)
        if key in variables:
            return str(variables[key])
        if default is not None:
            return default
        raise ConfigError(f"Missing required variable: '{key}'")

    return _VAR_PATTERN.sub(replacer, template)


def _coerce_default(raw: str) -> Any:
    lower = raw.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    try:
        if "." in raw:
            return float(raw)
        return int(raw)
    except ValueError:
        return raw


def resolve_params(value: Any, variables: dict[str, Any]) -> Any:
    """Recursively resolve template variables inside params."""
    if isinstance(value, str):
        return _resolve_string(value, variables)
    if isinstance(value, list):
        return [resolve_params(item, variables) for item in value]
    if isinstance(value, dict):
        return {k: resolve_params(v, variables) for k, v in value.items()}
    return value


def load_pipeline_dict(data: dict[str, Any]) -> PipelineSpec:
    """Validate and build a PipelineSpec from a dictionary."""
    if not isinstance(data, dict):
        raise ConfigError("Pipeline definition must be a JSON object")

    name = data.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValidationError("Pipeline 'name' must be a non-empty string")

    raw_nodes = data.get("nodes")
    if not isinstance(raw_nodes, list) or not raw_nodes:
        raise ValidationError("Pipeline 'nodes' must be a non-empty list")

    nodes: list[NodeSpec] = []
    seen_ids: set[str] = set()
    for idx, item in enumerate(raw_nodes):
        if not isinstance(item, dict):
            raise ValidationError(f"Node at index {idx} must be an object")
        node_id = item.get("node_id") or item.get("id")
        handler = item.get("handler")
        if not isinstance(node_id, str) or not node_id.strip():
            raise ValidationError(f"Node at index {idx} missing valid 'node_id'")
        if node_id in seen_ids:
            raise ValidationError(f"Duplicate node_id: '{node_id}'")
        if not isinstance(handler, str) or not handler.strip():
            raise ValidationError(f"Node '{node_id}' missing valid 'handler'")

        depends_on = item.get("depends_on", [])
        if not isinstance(depends_on, list) or not all(isinstance(d, str) for d in depends_on):
            raise ValidationError(f"Node '{node_id}' field 'depends_on' must be a list of strings")

        params = item.get("params", {})
        if not isinstance(params, dict):
            raise ValidationError(f"Node '{node_id}' field 'params' must be an object")

        retries = item.get("retries", 0)
        if not isinstance(retries, int) or retries < 0:
            raise ValidationError(f"Node '{node_id}' field 'retries' must be a non-negative integer")

        cacheable = bool(item.get("cacheable", True))
        tags = item.get("tags", [])
        if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
            raise ValidationError(f"Node '{node_id}' field 'tags' must be a list of strings")

        seen_ids.add(node_id)
        nodes.append(
            NodeSpec(
                node_id=node_id.strip(),
                handler=handler.strip(),
                depends_on=list(depends_on),
                params=dict(params),
                retries=retries,
                cacheable=cacheable,
                tags=list(tags),
                description=str(item.get("description", "")),
            )
        )

    for node in nodes:
        for dep in node.depends_on:
            if dep not in seen_ids:
                raise ValidationError(f"Node '{node.node_id}' depends on unknown node '{dep}'")

    default_vars = data.get("default_vars", {})
    if not isinstance(default_vars, dict):
        raise ValidationError("'default_vars' must be an object")

    metadata = data.get("metadata", {})
    if not isinstance(metadata, dict):
        raise ValidationError("'metadata' must be an object")

    return PipelineSpec(
        name=name.strip(),
        nodes=nodes,
        version=str(data.get("version", "1.0")),
        default_vars=dict(default_vars),
        metadata=dict(metadata),
    )


def load_pipeline_file(path: str | Path) -> PipelineSpec:
    """Load a pipeline definition from a JSON file."""
    file_path = Path(path)
    if not file_path.exists():
        raise ConfigError(f"Pipeline file not found: {file_path}")
    try:
        content = json.loads(file_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Invalid JSON in {file_path}: {exc}") from exc
    return load_pipeline_dict(content)
