import json
import unittest

from flowkit.exporter import export_csv, export_json, export_markdown, export_summary_text
from flowkit.models import NodeResult, PipelineReport


class TestExporter(unittest.TestCase):
    def setUp(self):
        self.report = PipelineReport(
            run_id="run001",
            pipeline_name="demo",
            status="success",
            execution_order=["a", "b"],
            total_duration_ms=15.5,
            results={
                "a": NodeResult(node_id="a", status="success", output=1, duration_ms=5.25),
                "b": NodeResult(node_id="b", status="cached", output=2, duration_ms=10.25, from_cache=True),
            },
        )

    def test_all_exporters(self):
        data = json.loads(export_json(self.report, include_output=True))
        self.assertEqual(data["status"], "SUCCESS")
        self.assertEqual(len(data["nodes"]), 2)
        self.assertIn("| a | SUCCESS |", export_markdown(self.report))
        self.assertIn("node_id,status,duration_ms", export_csv(self.report))
        self.assertIn("Pipeline demo [SUCCESS]", export_summary_text(self.report))
