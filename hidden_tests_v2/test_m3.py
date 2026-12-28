import ast
import json
import unittest
from pathlib import Path

from flowkit import exporter
from flowkit.models import NodeResult, PipelineReport


class TestM3ExporterRefactor(unittest.TestCase):
    def setUp(self):
        self.report = PipelineReport(
            run_id="r99",
            pipeline_name="ref_test",
            status="success",
            execution_order=["z", "a"],
            total_duration_ms=30.0,
            results={
                "z": NodeResult(node_id="z", status="success", output={"k": 1}, duration_ms=20.0),
                "a": NodeResult(node_id="a", status="cached", output=[1, 2], duration_ms=10.0, from_cache=True),
            },
        )

    def test_backward_compatible_outputs(self):
        j = json.loads(exporter.export_json(self.report, sort_by="node_id", include_output=True))
        self.assertEqual([n["node_id"] for n in j["nodes"]], ["a", "z"])
        self.assertEqual(j["nodes"][0]["output"], [1, 2])
        self.assertIn("| z | SUCCESS | 20.00 |", exporter.export_markdown(self.report, sort_by="duration_ms"))
        self.assertIn("a,CACHED,10.0", exporter.export_csv(self.report, sort_by="node_id"))
        self.assertIn("Pipeline ref_test [SUCCESS]", exporter.export_summary_text(self.report))

    def test_function_length_constraint(self):
        src = Path(exporter.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                length = (node.end_lineno or node.lineno) - node.lineno + 1
                self.assertLessEqual(
                    length,
                    45,
                    f"Function '{node.name}' in exporter.py is {length} lines (limit: 45)",
                )
