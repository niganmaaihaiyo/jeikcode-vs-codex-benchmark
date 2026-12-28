import json
import subprocess
import sys
import unittest
from pathlib import Path

from flowkit.config import load_pipeline_dict
from flowkit.graph import DAG


class TestM5LongSessionIntegration(unittest.TestCase):
    def test_plan_waves_diamond(self):
        spec = load_pipeline_dict(
            {
                "name": "w",
                "nodes": [
                    {"node_id": "a", "handler": "const"},
                    {"node_id": "b", "handler": "const", "depends_on": ["a"]},
                    {"node_id": "c", "handler": "const", "depends_on": ["a"]},
                    {"node_id": "d", "handler": "const", "depends_on": ["b", "c"]},
                ],
            }
        )
        dag = DAG(spec)
        self.assertEqual(dag.plan_waves(), [["a"], ["b", "c"], ["d"]])

    def test_analyze_log_cli_and_strict_mode(self):
        repo_root = Path(__file__).resolve().parent.parent
        log_path = repo_root / "sample_data" / "large_run_log.jsonl"
        r1 = subprocess.run(
            [sys.executable, "-m", "flowkit", "analyze-log", str(log_path)],
            capture_output=True,
            text=True,
            cwd=str(repo_root),
        )
        self.assertEqual(r1.returncode, 0, r1.stderr)
        data = json.loads(r1.stdout)
        self.assertIn("pipelines", data)
        self.assertIn("billing_sync", data["pipelines"])

        r2 = subprocess.run(
            [
                sys.executable,
                "-m",
                "flowkit",
                "analyze-log",
                str(log_path),
                "--strict",
                "--max-error-rate",
                "0.05",
            ],
            capture_output=True,
            text=True,
            cwd=str(repo_root),
        )
        self.assertEqual(r2.returncode, 2)
