"""DAG pipeline executor with retry, caching, telemetry, and event hooks."""

from __future__ import annotations

import time
import uuid
from datetime import datetime, timezone
from typing import Any

from flowkit.cache import MemoryCache, compute_cache_key
from flowkit.config import resolve_params
from flowkit.errors import ExecutionError
from flowkit.events import EventBus
from flowkit.graph import DAG
from flowkit.metrics import MetricsCollector
from flowkit.models import (
    EventRecord,
    NodeResult,
    NodeSpec,
    PipelineReport,
    PipelineSpec,
    RunContext,
)
from flowkit.registry import HandlerRegistry, create_default_registry


class PipelineExecutor:
    """Executes a PipelineSpec in topological order."""

    def __init__(
        self,
        registry: HandlerRegistry | None = None,
        cache: MemoryCache | None = None,
        event_bus: EventBus | None = None,
    ) -> None:
        self.registry = registry or create_default_registry()
        self.cache = cache
        self.event_bus = event_bus or EventBus()

    def run(
        self,
        spec: PipelineSpec,
        variables: dict[str, Any] | None = None,
        targets: list[str] | None = None,
        dry_run: bool = False,
        run_id: str | None = None,
        tags: list[str] | None = None,
    ) -> PipelineReport:
        dag = DAG(spec)
        order = dag.subgraph_for_targets(targets) if targets else dag.topological_order()
        merged_vars = dict(spec.default_vars)
        if variables:
            merged_vars.update(variables)

        rid = run_id or uuid.uuid4().hex[:12]
        ctx = RunContext(pipeline_name=spec.name, run_id=rid, variables=merged_vars, dry_run=dry_run)
        collector = MetricsCollector()
        started_at = datetime.now(timezone.utc).isoformat()
        t0 = time.perf_counter()

        results: dict[str, NodeResult] = {}
        overall_status = "dry_run" if dry_run else "success"

        for node_id in order:
            node = dag.nodes[node_id]
            node_inputs = {dep: results[dep].output for dep in node.depends_on}
            node_result = self._execute_node(node, node_inputs, ctx)
            results[node_id] = node_result
            collector.record(node_result)
            if node_result.status == "failed":
                overall_status = "failed"
                break

        total_ms = (time.perf_counter() - t0) * 1000.0
        finished_at = datetime.now(timezone.utc).isoformat()
        report = PipelineReport(
            run_id=rid,
            pipeline_name=spec.name,
            status=overall_status,
            results=results,
            execution_order=list(order),
            total_duration_ms=total_ms,
            started_at=started_at,
            finished_at=finished_at,
            variables=merged_vars,
            tags=list(tags or []),
        )
        self.event_bus.emit(
            EventRecord(
                event_type="pipeline_end",
                pipeline_name=spec.name,
                run_id=rid,
                payload={"status": overall_status, "metrics": collector.summary()},
            )
        )
        return report

    def _execute_node(
        self,
        node: NodeSpec,
        node_inputs: dict[str, Any],
        ctx: RunContext,
    ) -> NodeResult:
        self.event_bus.emit(
            EventRecord(
                event_type="node_start",
                pipeline_name=ctx.pipeline_name,
                run_id=ctx.run_id,
                node_id=node.node_id,
            )
        )
        if ctx.dry_run:
            res = NodeResult(node_id=node.node_id, status="dry_run", output=None)
            self.event_bus.emit(
                EventRecord(
                    event_type="node_end",
                    pipeline_name=ctx.pipeline_name,
                    run_id=ctx.run_id,
                    node_id=node.node_id,
                    payload={"status": "dry_run"},
                )
            )
            return res

        resolved_params = resolve_params(node.params, ctx.variables)
        cache_key: str | None = None
        if self.cache is not None and node.cacheable:
            cache_key = compute_cache_key(
                handler=node.handler,
                params=node.params,
                inputs=node_inputs,
                namespace=ctx.pipeline_name,
            )
            hit, cached_value = self.cache.get(cache_key)
            if hit:
                self.event_bus.emit(
                    EventRecord(
                        event_type="cache_hit",
                        pipeline_name=ctx.pipeline_name,
                        run_id=ctx.run_id,
                        node_id=node.node_id,
                    )
                )
                return NodeResult(
                    node_id=node.node_id,
                    status="cached",
                    output=cached_value,
                    duration_ms=0.0,
                    attempts=0,
                    from_cache=True,
                )

        handler_fn = self.registry.get(node.handler)
        attempts = 0
        last_exc: Exception | None = None
        start = time.perf_counter()

        while attempts <= node.retries:
            attempts += 1
            try:
                output = handler_fn(resolved_params, node_inputs, ctx)
                elapsed = (time.perf_counter() - start) * 1000.0
                if self.cache is not None and node.cacheable and cache_key is not None:
                    self.cache.set(cache_key, output)
                self.event_bus.emit(
                    EventRecord(
                        event_type="node_end",
                        pipeline_name=ctx.pipeline_name,
                        run_id=ctx.run_id,
                        node_id=node.node_id,
                        payload={"status": "success", "attempts": attempts},
                    )
                )
                return NodeResult(
                    node_id=node.node_id,
                    status="success",
                    output=output,
                    duration_ms=elapsed,
                    attempts=attempts,
                    from_cache=False,
                )
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempts > node.retries:
                    elapsed = (time.perf_counter() - start) * 1000.0
                    self.event_bus.emit(
                        EventRecord(
                            event_type="node_error",
                            pipeline_name=ctx.pipeline_name,
                            run_id=ctx.run_id,
                            node_id=node.node_id,
                            payload={"error": str(exc), "attempts": attempts},
                        )
                    )
                    return NodeResult(
                        node_id=node.node_id,
                        status="failed",
                        output=None,
                        duration_ms=elapsed,
                        attempts=attempts,
                        from_cache=False,
                        error=str(ExecutionError(node.node_id, str(last_exc), last_exc)),
                    )

        raise ExecutionError(node.node_id, "Unexpected retry loop termination")
