"""Execution telemetry and summary aggregation."""

from __future__ import annotations

from dataclasses import dataclass, field

from flowkit.models import NodeResult


@dataclass
class MetricsCollector:
    """Collects per-run execution metrics."""

    total_nodes: int = 0
    succeeded: int = 0
    failed: int = 0
    cache_hits: int = 0
    total_retries: int = 0
    durations_ms: dict[str, float] = field(default_factory=dict)

    def record(self, result: NodeResult) -> None:
        self.total_nodes += 1
        self.durations_ms[result.node_id] = result.duration_ms
        if result.attempts > 1:
            self.total_retries += result.attempts - 1
        if result.from_cache or result.status == "cached":
            self.cache_hits += 1
            self.succeeded += 1
        elif result.status in ("success", "dry_run"):
            self.succeeded += 1
        elif result.status == "failed":
            self.failed += 1

    def slowest_node(self) -> tuple[str, float] | None:
        if not self.durations_ms:
            return None
        nid = max(self.durations_ms, key=lambda k: self.durations_ms[k])
        return nid, self.durations_ms[nid]

    def summary(self) -> dict[str, object]:
        total_ms = sum(self.durations_ms.values())
        return {
            "total_nodes": self.total_nodes,
            "succeeded": self.succeeded,
            "failed": self.failed,
            "cache_hits": self.cache_hits,
            "total_retries": self.total_retries,
            "total_node_duration_ms": round(total_ms, 3),
        }
