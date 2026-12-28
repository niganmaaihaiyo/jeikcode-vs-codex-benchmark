import unittest

from flowkit.errors import ValidationError
from flowkit.filters import evaluate_expression


class TestFilters(unittest.TestCase):
    def test_boolean_and_comparisons(self):
        ctx = {"score": 85, "env": "prod", "meta": {"tier": "gold"}}
        self.assertTrue(evaluate_expression("score >= 80 and env == 'prod'", ctx))
        self.assertTrue(evaluate_expression("meta.tier in ['gold', 'platinum']", ctx))
        self.assertFalse(evaluate_expression("not (score > 50)", ctx))

    def test_disallows_function_calls(self):
        with self.assertRaises(ValidationError):
            evaluate_expression("__import__('os').system('echo hi')", {})
