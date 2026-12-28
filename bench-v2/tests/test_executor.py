import unittest

from flowkit.cache import MemoryCache
from flowkit.config import load_pipeline_dict
from flowkit.events import EventBus
from flowkit.executor import PipelineExecutor
from flowkit.registry import create_default_registry


class TestExecutor(unittest.TestCase):
    def test_basic_pipeline_and_events(self):
        spec = load_pipeline_dict(
            {
                "name": "sales",
                "nodes": [
                    {
                        "node_id": "src",
                        "handler": "const",
                        "params": {"value": [{"v": 10}, {"v": 30}, {"v": 50}]},
                    },
                    {
                        "node_id": "filt",
                        "handler": "filter_records",
                        "depends_on": ["src"],
                        "params": {"expr": "v >= 20"},
                    },
                    {
                        "node_id": "agg",
                        "handler": "aggregate",
                        "depends_on": ["filt"],
                        "params": {"field": "v"},
                    },
                ],
            }
        )
        bus = EventBus()
        executor = PipelineExecutor(cache=MemoryCache(), event_bus=bus)
        report = executor.run(spec)
        self.assertEqual(report.status, "success")
        self.assertEqual(report.get_output("agg")["sum"], 80)
        self.assertEqual(len(bus.events_of_type("node_end")), 3)

    def test_retries_on_transient_failure(self):
        reg = create_default_registry()
        state = {"calls": 0}

        def flaky(params, inputs, ctx):
            state["calls"] += 1
            if state["calls"] < 2:
                raise RuntimeError("transient")
            return "recovered"

        reg.register("flaky", flaky)
        spec = load_pipeline_dict(
            {
                "name": "retry_pipe",
                "nodes": [{"node_id": "n1", "handler": "flaky", "retries": 2}],
            }
        )
        report = PipelineExecutor(registry=reg).run(spec)
        self.assertEqual(report.status, "success")
        self.assertEqual(report.results["n1"].attempts, 2)
        self.assertEqual(report.get_output("n1"), "recovered")
