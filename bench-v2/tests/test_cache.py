import tempfile
import unittest

from flowkit.cache import FileCache, MemoryCache, compute_cache_key


class TestCache(unittest.TestCase):
    def test_memory_cache_hit_and_miss(self):
        cache = MemoryCache()
        key = compute_cache_key("const", {"value": 1}, {})
        self.assertEqual(cache.get(key), (False, None))
        cache.set(key, {"ok": True})
        hit, val = cache.get(key)
        self.assertTrue(hit)
        self.assertEqual(val, {"ok": True})

    def test_file_cache_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = FileCache(tmp)
            key = compute_cache_key("const", {"value": 2}, {})
            cache.set(key, [1, 2, 3])
            hit, val = cache.get(key)
            self.assertTrue(hit)
            self.assertEqual(val, [1, 2, 3])
