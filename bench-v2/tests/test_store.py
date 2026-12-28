import unittest

from flowkit.store import RunHistoryStore


class TestStore(unittest.TestCase):
    def test_query_and_duplicates(self):
        store = RunHistoryStore()
        store.add_record({"run_id": "r1", "pipeline_name": "p1", "status": "success", "variables": {"a": 1}, "execution_order": ["n1"], "tags": ["nightly"], "total_duration_ms": 12.0})
        store.add_record({"run_id": "r2", "pipeline_name": "p1", "status": "success", "variables": {"a": 1}, "execution_order": ["n1"], "tags": ["manual"], "total_duration_ms": 15.0})
        store.add_record({"run_id": "r3", "pipeline_name": "p2", "status": "failed", "variables": {}, "execution_order": ["n1"], "tags": ["nightly"], "total_duration_ms": 5.0})

        self.assertEqual(len(store.query_runs(tag="nightly")), 2)
        self.assertEqual(store.find_duplicate_runs(), [["r1", "r2"]])
        self.assertEqual([r["run_id"] for r in store.batch_query_by_ids(["r3", "r1"])], ["r3", "r1"])
