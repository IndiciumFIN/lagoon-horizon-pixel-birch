"""Teste do observador P01–P15. Confirma apenas o registro documental."""
import json
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import observe_p01_p15


class P01P15ObservationTests(unittest.TestCase):
    def test_population_and_claims(self):
        observe_p01_p15.main()
        report = json.loads((ROOT / "audit" / "p01-p15-observation.json").read_text(encoding="utf-8"))
        self.assertEqual(report["modules_total"], 15)
        self.assertEqual(report["candidate"], 9)
        self.assertEqual(report["planned"], 6)
        self.assertFalse(report["functional_coverage_claimed"])
        self.assertFalse(report["production_authorized"])
        self.assertTrue(report["limitations"]["does_not_cover_p01_p15_functionally"])
        ids = [m["id"] for m in report["modules"]]
        self.assertEqual(ids, [f"P{i:02d}" for i in range(1, 16)])


if __name__ == "__main__":
    unittest.main()
