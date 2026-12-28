"""Report exporters for PipelineReport (JSON, Markdown, CSV, plain text)."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from flowkit.models import PipelineReport


def export_json(
    report: PipelineReport,
    *,
    sort_by: str = "execution",
    include_output: bool = False,
    indent: int = 2,
) -> str:
    """Export a PipelineReport to a formatted JSON string."""
    rows: list[dict[str, Any]] = []
    ordered_ids = list(report.execution_order)
    for nid in report.results:
        if nid not in ordered_ids:
            ordered_ids.append(nid)
    for nid in ordered_ids:
        res = report.results.get(nid)
        if res is None:
            continue
        status = res.status.upper()
        duration = round(float(res.duration_ms), 2)
        item: dict[str, Any] = {
            "node_id": res.node_id,
            "status": status,
            "duration_ms": duration,
            "attempts": res.attempts,
            "from_cache": bool(res.from_cache),
            "error": res.error or "",
        }
        if include_output:
            item["output"] = res.output
        rows.append(item)

    if sort_by == "node_id":
        rows.sort(key=lambda r: r["node_id"])
    elif sort_by == "duration_ms":
        rows.sort(key=lambda r: r["duration_ms"], reverse=True)

    payload = {
        "run_id": report.run_id,
        "pipeline_name": report.pipeline_name,
        "status": report.status.upper(),
        "total_duration_ms": round(float(report.total_duration_ms), 2),
        "nodes": rows,
    }
    return json.dumps(payload, indent=indent, sort_keys=False)


def export_markdown(
    report: PipelineReport,
    *,
    sort_by: str = "execution",
    include_output: bool = False,
) -> str:
    """Export a PipelineReport as a Markdown table."""
    rows: list[dict[str, Any]] = []
    ordered_ids = list(report.execution_order)
    for nid in report.results:
        if nid not in ordered_ids:
            ordered_ids.append(nid)
    for nid in ordered_ids:
        res = report.results.get(nid)
        if res is None:
            continue
        status = res.status.upper()
        duration = round(float(res.duration_ms), 2)
        item: dict[str, Any] = {
            "node_id": res.node_id,
            "status": status,
            "duration_ms": duration,
            "attempts": res.attempts,
            "from_cache": bool(res.from_cache),
            "error": res.error or "",
        }
        if include_output:
            item["output"] = res.output
        rows.append(item)

    if sort_by == "node_id":
        rows.sort(key=lambda r: r["node_id"])
    elif sort_by == "duration_ms":
        rows.sort(key=lambda r: r["duration_ms"], reverse=True)

    lines = [
        f"# Pipeline: {report.pipeline_name} ({report.status.upper()})",
        f"Run ID: `{report.run_id}` | Total: {round(float(report.total_duration_ms), 2):.2f} ms",
        "",
    ]
    if include_output:
        lines.append("| Node | Status | Duration (ms) | Attempts | Cached | Error | Output |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in rows:
            out_str = json.dumps(r.get("output"), default=str)
            lines.append(
                f"| {r['node_id']} | {r['status']} | {r['duration_ms']:.2f} | "
                f"{r['attempts']} | {r['from_cache']} | {r['error']} | {out_str} |"
            )
    else:
        lines.append("| Node | Status | Duration (ms) | Attempts | Cached | Error |")
        lines.append("|---|---|---|---|---|---|")
        for r in rows:
            lines.append(
                f"| {r['node_id']} | {r['status']} | {r['duration_ms']:.2f} | "
                f"{r['attempts']} | {r['from_cache']} | {r['error']} |"
            )
    return "\n".join(lines)


def export_csv(
    report: PipelineReport,
    *,
    sort_by: str = "execution",
    include_output: bool = False,
) -> str:
    """Export a PipelineReport as CSV text."""
    rows: list[dict[str, Any]] = []
    ordered_ids = list(report.execution_order)
    for nid in report.results:
        if nid not in ordered_ids:
            ordered_ids.append(nid)
    for nid in ordered_ids:
        res = report.results.get(nid)
        if res is None:
            continue
        status = res.status.upper()
        duration = round(float(res.duration_ms), 2)
        item: dict[str, Any] = {
            "node_id": res.node_id,
            "status": status,
            "duration_ms": duration,
            "attempts": res.attempts,
            "from_cache": bool(res.from_cache),
            "error": res.error or "",
        }
        if include_output:
            item["output"] = json.dumps(res.output, default=str)
        rows.append(item)

    if sort_by == "node_id":
        rows.sort(key=lambda r: r["node_id"])
    elif sort_by == "duration_ms":
        rows.sort(key=lambda r: r["duration_ms"], reverse=True)

    fieldnames = ["node_id", "status", "duration_ms", "attempts", "from_cache", "error"]
    if include_output:
        fieldnames.append("output")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for r in rows:
        writer.writerow(r)
    return buf.getvalue()


def export_summary_text(
    report: PipelineReport,
    *,
    sort_by: str = "execution",
) -> str:
    """Export a compact human-readable plain-text summary."""
    rows: list[dict[str, Any]] = []
    ordered_ids = list(report.execution_order)
    for nid in report.results:
        if nid not in ordered_ids:
            ordered_ids.append(nid)
    for nid in ordered_ids:
        res = report.results.get(nid)
        if res is None:
            continue
        status = res.status.upper()
        duration = round(float(res.duration_ms), 2)
        rows.append(
            {
                "node_id": res.node_id,
                "status": status,
                "duration_ms": duration,
                "attempts": res.attempts,
                "from_cache": bool(res.from_cache),
                "error": res.error or "",
            }
        )

    if sort_by == "node_id":
        rows.sort(key=lambda r: r["node_id"])
    elif sort_by == "duration_ms":
        rows.sort(key=lambda r: r["duration_ms"], reverse=True)

    lines = [
        f"Pipeline {report.pipeline_name} [{report.status.upper()}] "
        f"(run={report.run_id}, total={round(float(report.total_duration_ms), 2):.2f}ms)"
    ]
    for r in rows:
        err_part = f" err={r['error']}" if r["error"] else ""
        lines.append(
            f"  - {r['node_id']}: {r['status']} ({r['duration_ms']:.2f}ms, attempts={r['attempts']}){err_part}"
        )
    return "\n".join(lines)
