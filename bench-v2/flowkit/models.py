"""Core data structures for flowkit pipelines and runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class NodeSpec:
    """Declarative specification of a single pipeline node."""

    node_id: str
    handler: str
    depends_on: list[str] = field(default_factory=list)
    params: dict[str, Any] = field(default_factory=dict)
    retries: int = 0
    cacheable: bool = True
    tags: list[str] = field(default_factory=list)
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "handler": self.handler,
            "depends_on": list(self.depends_on),
            "params": dict(self.params),
            "retries": self.retries,
            "cacheable": self.cacheable,
            "tags": list(self.tags),
            "description": self.description,
        }


@dataclass
class PipelineSpec:
    """Declarative specification of a full DAG pipeline."""

    name: str
    nodes: list[NodeSpec]
    version: str = "1.0"
    default_vars: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def node_map(self) -> dict[str, NodeSpec]:
        return {node.node_id: node for node in self.nodes}


@dataclass
class RunContext:
    """Runtime context passed into step handlers."""

    pipeline_name: str
    run_id: str
    variables: dict[str, Any] = field(default_factory=dict)
    dry_run: bool = False


@dataclass
class NodeResult:
    """Execution outcome for a single node."""

    node_id: str
    status: str  # "success", "failed", "cached", "dry_run"
    output: Any = None
    duration_ms: float = 0.0
    attempts: int = 1
    from_cache: bool = False
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "node_id": self.node_id,
            "status": self.status,
            "output": self.output,
            "duration_ms": round(self.duration_ms, 3),
            "attempts": self.attempts,
            "from_cache": self.from_cache,
            "error": self.error,
        }


@dataclass
class PipelineReport:
    """Aggregated execution report for a pipeline run."""

    run_id: str
    pipeline_name: str
    status: str  # "success", "failed", "dry_run"
    results: dict[str, NodeResult] = field(default_factory=dict)
    execution_order: list[str] = field(default_factory=list)
    total_duration_ms: float = 0.0
    started_at: str = ""
    finished_at: str = ""
    variables: dict[str, Any] = field(default_factory=dict)
    tags: list[str] = field(default_factory=list)

    def get_output(self, node_id: str) -> Any:
        if node_id not in self.results:
            raise KeyError(f"Unknown node_id: {node_id}")
        return self.results[node_id].output

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "pipeline_name": self.pipeline_name,
            "status": self.status,
            "execution_order": list(self.execution_order),
            "total_duration_ms": round(self.total_duration_ms, 3),
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "variables": dict(self.variables),
            "tags": list(self.tags),
            "results": {k: v.to_dict() for k, v in self.results.items()},
        }


@dataclass
class EventRecord:
    """Lifecycle event emitted during pipeline execution."""

    event_type: str
    pipeline_name: str
    run_id: str
    node_id: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
