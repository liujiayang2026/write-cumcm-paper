import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "src" / "write-cumcm-paper" / "SKILL.md"
VERIFICATION = (
    ROOT
    / "src"
    / "write-cumcm-paper"
    / "references"
    / "verification-and-results.md"
)


class SkillContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.verification = VERIFICATION.read_text(encoding="utf-8")

    def test_evidence_map_requires_a_validation_artifact_per_result_model(self):
        self.assertIn("one row for each result-bearing model or claim", self.skill)
        self.assertIn("validation target, method, and validation artifact", self.skill)
        self.assertIn("a planned check or prose limitation is not", self.skill)

    def test_feasibility_checks_do_not_validate_predictions(self):
        self.assertIn("Distinguish structural or feasibility checks", self.skill)
        self.assertIn("Do not label a prediction model `已核对`", self.skill)
        self.assertIn("只能证明输出可行", self.verification)
        self.assertIn("不能单独证明预测准确或可泛化", self.verification)

    def test_available_proxy_validation_blocks_resolved_status(self):
        self.assertIn("holdout, back-test, leave-entity-out, paired-proxy", self.skill)
        self.assertIn("代理留出方案", self.verification)
        self.assertIn("完成该代理检验前不得将对应结果视为已解决", self.verification)


if __name__ == "__main__":
    unittest.main()
