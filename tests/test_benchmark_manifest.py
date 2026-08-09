import json
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "evals" / "benchmarks" / "2022-c" / "manifest.json"


class BenchmarkManifestTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = MANIFEST.read_text(encoding="utf-8")
        cls.data = json.loads(cls.raw)

    def test_manifest_has_stable_identity_and_no_local_absolute_paths(self):
        self.assertEqual(self.data["schema_version"], 1)
        self.assertEqual(self.data["id"], "cumcm-2022-c")
        self.assertNotRegex(self.raw, r"(?i)[a-z]:\\")

    def test_sources_are_unique_and_content_addressed(self):
        sources = self.data["sources"]
        ids = [source["id"] for source in sources]
        self.assertEqual(len(ids), len(set(ids)))
        for source in sources:
            self.assertRegex(source["sha256"], r"^[0-9a-f]{64}$")
        hashes = {source["id"]: source["sha256"] for source in sources}
        self.assertEqual(hashes["liu-tao-support"], hashes["fang-zifan-support"])

    def test_all_questions_have_complete_evidence_fields(self):
        questions = self.data["questions"]
        self.assertEqual([question["id"] for question in questions], ["q1", "q2", "q3", "q4"])
        required = {
            "requirement",
            "methods_observed",
            "data_code",
            "verified_results",
            "validation",
            "conflicts",
            "verification_status",
        }
        for question in questions:
            self.assertTrue(required.issubset(question))
            self.assertTrue(question["requirement"])
            self.assertTrue(question["conflicts"])

    def test_verified_dataset_anchors_are_frozen(self):
        facts = self.data["dataset_facts"]
        self.assertEqual(facts["composition_rows"], 69)
        self.assertEqual(facts["valid_composition_rows"], 67)
        self.assertEqual(facts["invalid_sampling_points"], ["15", "17"])
        self.assertEqual(facts["valid_type_counts"], {"高钾": 18, "铅钡": 49})
        self.assertLess(
            facts["pbo_separation_on_valid_rows"]["max_high_potassium"],
            facts["pbo_separation_on_valid_rows"]["min_lead_barium"],
        )
        self.assertEqual(facts["unknown_type_anchor"]["高钾"], ["A1", "A6", "A7"])

    def test_rubric_is_deterministic_and_totals_100(self):
        rubric = self.data["rubric"]
        checks = rubric["checks"]
        ids = [check["id"] for check in checks]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sum(check["points"] for check in checks), rubric["total_points"])
        self.assertTrue(rubric["hard_failures"])
        for check in checks:
            self.assertIn("type", check)
            self.assertIn("assertion", check)


if __name__ == "__main__":
    unittest.main()
