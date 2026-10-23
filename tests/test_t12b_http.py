"""M5 — HTTP recording smoke."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class T12bHttpSmokeTests(unittest.TestCase):
    def test_http_smoke_script(self):
        p = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "t12b_http_smoke.py")],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        out = json.loads(p.stdout)
        self.assertTrue(out["ok"])
        self.assertEqual(out["sent"]["outcome"], "Sent")
        self.assertEqual(out["not_sent"]["outcome"], "NotSent")
        self.assertTrue(out["agent_cannot_allow"])
        self.assertTrue(out.get("agent_cannot_pointer"))
        self.assertEqual(out["sent"]["pointer"]["source"], "payZ")
        self.assertEqual(list(out["sent"]["pointer"].keys()), [
            "attempt_id", "outcome", "source", "being_id", "machine_id", "to", "cents", "note",
        ])


if __name__ == "__main__":
    unittest.main()
