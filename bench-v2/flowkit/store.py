"""In-memory and JSONL run history store with querying and deduplication."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from flowkit.models import PipelineReport


class RunHistoryStore:
    """Stores pipeline run summaries and supports filtering and duplicate detection."""

    def __init__(self) -> None:
        self._records: list[dict[str, Any]] = []

    def add_report(self, report: PipelineReport) -> None:
        self._records.append(report.to_dict())

    def add_record(self, record: dict[str, Any]) -> None:
        self._records.append(dict(record))

    def __len__(self) -> int:
        return len(self._records)

    def all_records(self) -> list[dict[str, Any]]:
        return list(self._records)

    def query_runs(
        self,
        pipeline_name: str | None = None,
        status: str | None = None,
        tag: str | None = None,
        min_duration_ms: float | None = None,
    ) -> list[dict[str, Any]]:
        matched: list[dict[str, Any]] = []
        for rec in self._records:
            if pipeline_name is not None and rec.get("pipeline_name") != pipeline_name:
                continue
            if status is not None and rec.get("status") != status:
                continue
            if tag is not None and tag not in rec.get("tags", []):
                continue
            if min_duration_ms is not None and rec.get("total_duration_ms", 0.0) < min_duration_ms:
                continue
            matched.append(rec)
        return matched

    def batch_query_by_ids(self, run_ids: list[str]) -> list[dict[str, Any]]:
        """Return records matching the given run_ids in the requested order."""
        found: list[dict[str, Any]] = []
        for rid in run_ids:
            for rec in self._records:
                if rec.get("run_id") == rid:
                    found.append(rec)
                    break
        return found

    def _signature(self, rec: dict[str, Any]) -> str:
        key_obj = {
            "pipeline_name": rec.get("pipeline_name"),
            "status": rec.get("status"),
            "variables": rec.get("variables", {}),
            "execution_order": rec.get("execution_order", []),
        }
        return json.dumps(key_obj, sort_keys=True, separators=(",", ":"))

    def find_duplicate_runs(self) -> list[list[str]]:
        """Group run_ids that share identical pipeline_name, status, variables, and execution_order.

        Only groups with >= 2 runs are returned, ordered by first appearance.
        """
        n = len(self._records)
        visited: set[int] = set()
        groups: list[list[str]] = []

        for i in range(n):
            if i in visited:
                continue
            sig_i = self._signature(self._records[i])
            group = [self._records[i]["run_id"]]
            for j in range(i + 1, n):
                if j in visited:
                    continue
                if self._signature(self._records[j]) == sig_i:
                    visited.add(j)
                    group.append(self._records[j]["run_id"])
            if len(group) >= 2:
                groups.append(group)
        return groups

    def save_jsonl(self, path: str | Path) -> None:
        target = Path(path)
        lines = [json.dumps(rec, sort_keys=True) for rec in self._records]
        target.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    def load_jsonl(self, path: str | Path) -> int:
        source = Path(path)
        count = 0
        for line in source.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            self._records.append(json.loads(line))
            count += 1
        return count
