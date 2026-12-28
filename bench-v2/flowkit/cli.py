"""Command-line interface for flowkit."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

from flowkit.cache import MemoryCache
from flowkit.config import load_pipeline_file
from flowkit.errors import FlowError
from flowkit.executor import PipelineExecutor
from flowkit.exporter import export_csv, export_json, export_markdown, export_summary_text
from flowkit.graph import DAG


def _parse_var_overrides(raw_vars: list[str]) -> dict[str, Any]:
    parsed: dict[str, Any] = {}
    for item in raw_vars:
        if "=" not in item:
            raise ValueError(f"Invalid --var '{item}', expected KEY=VALUE")
        key, val = item.split("=", 1)
        try:
            parsed[key] = json.loads(val)
        except json.JSONDecodeError:
            parsed[key] = val
    return parsed


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m flowkit")
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate", help="Validate a pipeline JSON file")
    p_validate.add_argument("config", help="Path to pipeline JSON file")

    p_inspect = sub.add_parser("inspect", help="Inspect DAG topological order")
    p_inspect.add_argument("config", help="Path to pipeline JSON file")

    p_run = sub.add_parser("run", help="Execute a pipeline JSON file")
    p_run.add_argument("config", help="Path to pipeline JSON file")
    p_run.add_argument("--var", action="append", default=[], help="Variable override KEY=VALUE")
    p_run.add_argument("--format", choices=("json", "markdown", "csv", "text"), default="text")
    p_run.add_argument("--dry-run", action="store_true", help="Plan execution without invoking handlers")
    p_run.add_argument("--no-cache", action="store_true", help="Disable in-memory caching")
    p_run.add_argument("--include-output", action="store_true", help="Include node outputs in report")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "validate":
            spec = load_pipeline_file(args.config)
            DAG(spec)
            print(f"OK: {spec.name} ({len(spec.nodes)} nodes)")
            return 0

        if args.command == "inspect":
            spec = load_pipeline_file(args.config)
            dag = DAG(spec)
            print(json.dumps({"pipeline": spec.name, "order": dag.topological_order()}))
            return 0

        if args.command == "run":
            spec = load_pipeline_file(args.config)
            overrides = _parse_var_overrides(args.var)
            cache = None if args.no_cache else MemoryCache()
            executor = PipelineExecutor(cache=cache)
            report = executor.run(spec, variables=overrides, dry_run=args.dry_run)
            if args.format == "json":
                print(export_json(report, include_output=args.include_output))
            elif args.format == "markdown":
                print(export_markdown(report, include_output=args.include_output))
            elif args.format == "csv":
                print(export_csv(report, include_output=args.include_output), end="")
            else:
                print(export_summary_text(report))
            return 0 if report.status != "failed" else 1
    except (FlowError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    return 0
