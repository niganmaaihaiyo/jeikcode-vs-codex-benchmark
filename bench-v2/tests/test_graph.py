import unittest

from flowkit.config import load_pipeline_dict
from flowkit.errors import CycleError
from flowkit.graph import DAG


class TestGraph(unittest.TestCase):
    def test_topological_order_and_subgraph(self):
        spec = load_pipeline_dict(
            {
                "name": "diamond",
                "nodes": [
                    {"node_id": "start", "handler": "const"},
                    {"node_id": "left", "handler": "const", "depends_on": ["start"]},
                    {"node_id": "right", "handler": "const", "depends_on": ["start"]},
                    {"node_id": "end", "handler": "const", "depends_on": ["left", "right"]},
                    {"node_id": "other", "handler": "const"},
                ],
            }
        )
        dag = DAG(spec)
        order = dag.topological_order()
        self.assertLess(order.index("start"), order.index("left"))
        self.assertLess(order.index("start"), order.index("right"))
        self.assertLess(order.index("left"), order.index("end"))
        self.assertEqual(dag.subgraph_for_targets(["left"]), ["start", "left"])

    def test_cycle_detection(self):
        spec = load_pipeline_dict(
            {
                "name": "cyclic",
                "nodes": [
                    {"node_id": "a", "handler": "const", "depends_on": ["b"]},
                    {"node_id": "b", "handler": "const", "depends_on": ["a"]},
                ],
            }
        )
        with self.assertRaises(CycleError):
            DAG(spec)
