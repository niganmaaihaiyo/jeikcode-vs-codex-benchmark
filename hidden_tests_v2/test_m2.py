import unittest

from flowkit.config import load_pipeline_dict
from flowkit.errors import ValidationError
from flowkit.events import EventBus
from flowkit.executor import PipelineExecutor
from flowkit.registry import create_default_registry


class TestM2ConditionalExecution(unittest.TestCase):
    def test_when_skip_and_propagation_and_override(self):
        calls = []
        reg = create_default_registry()
        reg.register("record_call", lambda p, i, c: (calls.append(p["name"]), p["name"])[1])

        spec = load_pipeline_dict(
            {
                "name": "cond_pipe",
                "nodes": [
                    {"node_id": "a", "handler": "const", "params": {"value": 90}},
                    {
                        "node_id": "b",
                        "handler": "record_call",
                        "depends_on": ["a"],
                        "params": {"name": "b"},
                        "when": "env == 'prod' and a >= 80",
                    },
                    {
                        "node_id": "c",
                        "handler": "record_call",
                        "depends_on": ["b"],
                        "params": {"name": "c"},
                    },
                    {
                        "node_id": "d",
                        "handler": "record_call",
                        "depends_on": ["b"],
                        "params": {"name": "d"},
                        "allow_skipped_deps": True,
                    },
                ],
            }
        )
        bus = EventBus()
        executor = PipelineExecutor(registry=reg, event_bus=bus)

        r1 = executor.run(spec, variables={"env": "dev"})
        self.assertEqual(r1.status, "success")
        self.assertEqual(r1.results["b"].status, "skipped")
        self.assertEqual(r1.results["c"].status, "skipped")
        self.assertEqual(r1.results["d"].status, "success")
        self.assertEqual(calls, ["d"])
        self.assertGreaterEqual(len(bus.events_of_type("node_skipped")), 2)

        calls.clear()
        r2 = executor.run(spec, variables={"env": "prod"})
        self.assertEqual(r2.results["b"].status, "success")
        self.assertEqual(r2.results["c"].status, "success")
        self.assertEqual(calls, ["b", "c", "d"])

    def test_invalid_when_expression_raises(self):
        with self.assertRaises(ValidationError):
            load_pipeline_dict(
                {
                    "name": "bad_when",
                    "nodes": [
                        {"node_id": "a", "handler": "const", "when": "__import__('os').system('x')"}
                    ],
                }
            )
