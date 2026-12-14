"""Regressão ORG-01 — autoridade de políticas e referências.
Não declara conclusão. Reutiliza o verificador canônico.
"""
import json
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from reorganization_layout import resolve
from verify_candidate_policy_register import derive, AUTHORITIES, EXPECTED


class Org01Regression(unittest.TestCase):
    def test_authority_population_exact(self):
        result = derive(ROOT)
        self.assertEqual(result["policies"], 14)
        self.assertEqual(result["rules"], 56)
        self.assertFalse(result["production_authorized"])
        self.assertFalse(result["formal_approval"])
        self.assertEqual(set(AUTHORITIES), EXPECTED)

    def test_every_policy_has_unique_physical_authority(self):
        result = derive(ROOT)
        for row in result["rows"]:
            identity = row["artifact_id"]
            expected = AUTHORITIES[identity]
            matches = list((ROOT / "policies").glob(expected + "_*.md"))
            self.assertEqual(len(matches), 1, f"authority for {identity}")
            self.assertTrue(matches[0].is_file())
            self.assertFalse(matches[0].is_symlink())

    def test_no_duplicate_authority_documents(self):
        policies = list((ROOT / "policies").glob("AGCKO-*_*.md"))
        ids = [p.name.split("_")[0] for p in policies]
        self.assertEqual(len(ids), len(set(ids)), "duplicate authority files")

    def test_manifest_and_disk_consistent(self):
        result = derive(ROOT)
        for row in result["rows"]:
            path = resolve(ROOT, row["path"])
            self.assertTrue(path.is_file(), str(path))
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            self.assertEqual(data["artifact_id"], row["artifact_id"])
            self.assertEqual(data["document_profile"], "POL")
            self.assertEqual(data["approval"], "PENDING")


if __name__ == "__main__":
    unittest.main()
