import time
import unittest

from flowkit.store import RunHistoryStore


class TestM4StorePerformance(unittest.TestCase):
    def test_scale_6000_records_under_300ms(self):
        store = RunHistoryStore()
        for i in range(6000):
            bucket = i % 1500
            store.add_record(
                {
                    "run_id": f"run_{i:05d}",
                    "pipeline_name": f"pipe_{bucket % 10}",
                    "status": "success" if bucket % 3 else "failed",
                    "variables": {"shard": bucket},
                    "execution_order": ["a", "b"],
                    "tags": ["perf"],
                    "total_duration_ms": float(i % 100),
                }
            )

        t0 = time.perf_counter()
        groups = store.find_duplicate_runs()
        t_dup = time.perf_counter() - t0

        self.assertEqual(len(groups), 1500)
        self.assertEqual(groups[0], ["run_00000", "run_01500", "run_03000", "run_04500"])
        self.assertLess(t_dup, 0.30, f"find_duplicate_runs took {t_dup:.3f}s (limit 0.30s)")

        query_ids = [f"run_{i:05d}" for i in range(5999, 3999, -1)]
        t1 = time.perf_counter()
        found = store.batch_query_by_ids(query_ids)
        t_batch = time.perf_counter() - t1

        self.assertEqual(len(found), 2000)
        self.assertEqual(found[0]["run_id"], "run_05999")
        self.assertEqual(found[-1]["run_id"], "run_04000")
        self.assertLess(t_batch, 0.20, f"batch_query_by_ids took {t_batch:.3f}s (limit 0.20s)")
