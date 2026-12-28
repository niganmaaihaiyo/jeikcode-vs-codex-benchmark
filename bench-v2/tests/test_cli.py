import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class TestCLI(unittest.TestCase):
    def test_validate_and_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "p.json"
            cfg.write_text(
                json.dumps(
                    {
                        "name": "cli_demo",
                        "nodes": [
                            {"node_id": "n1", "handler": "const", "params": {"value": [{"x": 5}]}},
                            {"node_id": "n2", "handler": "aggregate", "depends_on": ["n1"], "params": {"field": "x"}},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            r1 = subprocess.run([sys.executable, "-m", "flowkit", "validate", str(cfg)], capture_output=True, text=True)
            self.assertEqual(r1.returncode, 0)
            r2 = subprocess.run([sys.executable, "-m", "flowkit", "run", str(cfg), "--format", "json"], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 0)
            out = json.loads(r2.stdout)
            self.assertEqual(out["status"], "SUCCESS")
