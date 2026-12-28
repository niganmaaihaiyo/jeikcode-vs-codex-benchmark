import unittest

from flowkit.cache import MemoryCache
from flowkit.config import load_pipeline_dict
from flowkit.executor import PipelineExecutor


class TestM1CacheAndMutation(unittest.TestCase):
    def test_cache_respects_resolved_variables(self):
        spec = load_pipeline_dict(
            {
                "name": "m1_var_pipe",
                "nodes": [
                    {
                        "node_id": "load",
                        "handler": "const",
                        "params": {"value": [{"id": 1, "val": 10}, {"id": 2, "val": 40}, {"id": 3, "val": 80}]},
                    },
                    {
                        "node_id": "thresh",
                        "handler": "filter_threshold",
                        "depends_on": ["load"],
                        "params": {"field": "val", "min_value": "${min_val}"},
                    },
                ],
            }
        )
        cache = MemoryCache()
        executor = PipelineExecutor(cache=cache)

        r1 = executor.run(spec, variables={"min_val": 20})
        self.assertEqual(len(r1.get_output("thresh")), 2)

        r2 = executor.run(spec, variables={"min_val": 60})
        self.assertEqual(len(r2.get_output("thresh")), 1)
        self.assertFalse(r2.results["thresh"].from_cache)

        r3 = executor.run(spec, variables={"min_val": 20})
        self.assertEqual(len(r3.get_output("thresh")), 2)
        self.assertTrue(r3.results["thresh"].from_cache)

    def test_cache_isolation_against_downstream_and_caller_mutation(self):
        spec = load_pipeline_dict(
            {
                "name": "m1_mut_pipe",
                "nodes": [
                    {
                        "node_id": "load",
                        "handler": "const",
                        "params": {"value": [{"id": 1, "val": 10}, {"id": 2, "val": 40}]},
                    },
                    {
                        "node_id": "tagger",
                        "handler": "annotate_inplace",
                        "depends_on": ["load"],
                        "params": {"key": "batch", "value": "${batch_tag}"},
                    },
                ],
            }
        )
        cache = MemoryCache()
        executor = PipelineExecutor(cache=cache)

        r1 = executor.run(spec, variables={"batch_tag": "A"})
        r1.get_output("load")[0]["val"] = 9999

        r2 = executor.run(spec, variables={"batch_tag": "B"})
        self.assertTrue(r2.results["load"].from_cache)
        self.assertEqual(r2.get_output("load")[0]["val"], 10)
        self.assertTrue(all(row["batch"] == "B" for row in r2.get_output("tagger")))
