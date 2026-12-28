# flowkit

A pure-Python standard-library workflow & DAG pipeline execution engine.

## Modules

- `flowkit/errors.py` — Exception hierarchy
- `flowkit/models.py` — Core dataclasses (`NodeSpec`, `PipelineSpec`, `NodeResult`, `PipelineReport`)
- `flowkit/config.py` — JSON/dict pipeline loader and `${var}` template resolution
- `flowkit/graph.py` — DAG construction, cycle detection, topological sort, subgraph slicing
- `flowkit/cache.py` — In-memory and JSON-file result cache with TTL
- `flowkit/filters.py` — Predicate expression parser and evaluator
- `flowkit/registry.py` — Step handler registry and built-in data transforms
- `flowkit/events.py` — Lifecycle `EventBus`
- `flowkit/metrics.py` — Execution telemetry collector
- `flowkit/executor.py` — DAG `PipelineExecutor` with retries, caching, and dry-run
- `flowkit/store.py` — Run history storage, deduplication, and querying
- `flowkit/exporter.py` — Report exporters (JSON, Markdown, CSV, text summary)
- `flowkit/cli.py` & `flowkit/__main__.py` — CLI entry point (`python -m flowkit`)

## Running Tests

Zero third-party dependencies. Run with Python's built-in `unittest`:

```bash
python -m unittest discover -s tests -q
```
