import json
import tempfile
import unittest
from pathlib import Path

from flowkit.config import load_pipeline_dict, load_pipeline_file, resolve_params
from flowkit.errors import ConfigError, ValidationError


class TestConfig(unittest.TestCase):
    def test_resolve_typed_and_interpolated_vars(self):
        params = {
            "limit": "${max_items}",
            "label": "env-${env:dev}",
            "nested": [{"flag": "${enabled:true}"}],
        }
        resolved = resolve_params(params, {"max_items": 42})
        self.assertEqual(resolved["limit"], 42)
        self.assertEqual(resolved["label"], "env-dev")
        self.assertIs(resolved["nested"][0]["flag"], True)

    def test_missing_variable_raises(self):
        with self.assertRaises(ConfigError):
            resolve_params({"x": "${missing_var}"}, {})

    def test_load_pipeline_dict_validation(self):
        spec = load_pipeline_dict(
            {
                "name": "demo",
                "nodes": [
                    {"node_id": "a", "handler": "const", "params": {"value": [1, 2]}},
                    {"node_id": "b", "handler": "merge_lists", "depends_on": ["a"]},
                ],
            }
        )
        self.assertEqual(spec.name, "demo")
        self.assertEqual(len(spec.nodes), 2)

    def test_unknown_dependency_raises(self):
        with self.assertRaises(ValidationError):
            load_pipeline_dict(
                {
                    "name": "bad",
                    "nodes": [{"node_id": "a", "handler": "const", "depends_on": ["ghost"]}],
                }
            )

    def test_load_pipeline_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "pipe.json"
            p.write_text(
                json.dumps({"name": "p1", "nodes": [{"node_id": "n1", "handler": "const"}]}),
                encoding="utf-8",
            )
            spec = load_pipeline_file(p)
            self.assertEqual(spec.name, "p1")
