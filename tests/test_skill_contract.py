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
WRITING = (
    ROOT / "src" / "write-cumcm-paper" / "references" / "writing-rules.md"
)
LATEX_OUTPUT = (
    ROOT / "src" / "write-cumcm-paper" / "references" / "latex-output.md"
)
FIGURES_TABLES = (
    ROOT
    / "src"
    / "write-cumcm-paper"
    / "references"
    / "formulas-figures-tables.md"
)
COMPLETION = (
    ROOT
    / "src"
    / "write-cumcm-paper"
    / "references"
    / "completion-contract.md"
)
WORKFLOW = (
    ROOT
    / "src"
    / "write-cumcm-paper"
    / "references"
    / "paper-writing-workflow.md"
)
DELIVERY_PROFILES = (
    ROOT
    / "src"
    / "write-cumcm-paper"
    / "references"
    / "delivery-profiles.md"
)


class SkillContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.verification = VERIFICATION.read_text(encoding="utf-8")
        cls.writing = WRITING.read_text(encoding="utf-8")
        cls.latex_output = LATEX_OUTPUT.read_text(encoding="utf-8")
        cls.figures_tables = FIGURES_TABLES.read_text(encoding="utf-8")
        cls.completion = COMPLETION.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.delivery_profiles = DELIVERY_PROFILES.read_text(encoding="utf-8")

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

    def test_task_modes_preserve_new_analysis_artifacts(self):
        self.assertIn("`writing`", self.skill)
        self.assertIn("`analysis-and-paper`", self.skill)
        self.assertIn("`verification`", self.skill)
        self.assertIn("reusable entry point", self.skill)
        self.assertIn("machine-readable results", self.skill)

    def test_completion_audit_is_a_real_delivery_gate(self):
        self.assertIn("audit_completion.py", self.skill)
        self.assertIn("不相信手填的“已通过”状态", self.completion)
        self.assertIn("现场调用 `audit_logic.py`、`audit_paper.py` 和 `audit_format.py`", self.completion)

    def test_logic_audit_replaces_fixed_character_gate(self):
        self.assertIn("Do not use a fixed body-character minimum", self.skill)
        self.assertIn("independent fresh Agent", self.skill)
        self.assertIn("字数不参与逻辑审计判定", self.completion)

    def test_human_package_has_finalizer_review_and_writer_isolation(self):
        self.assertIn("human-package.json", self.skill)
        self.assertIn("`finalize-package`", self.skill)
        self.assertIn("--require-approved", self.skill)
        self.assertIn("never read `process/`", self.skill)
        self.assertIn("cannot approve its own output", self.skill)

    def test_cumcm_2026_keeps_complete_code_in_both_locations(self):
        self.assertIn("complete runnable source code in both", self.delivery_profiles)
        self.assertIn("`code_placement: \"both\"`", self.completion)

    def test_review_profile_keeps_executable_code_out_of_pdf(self):
        self.assertIn("Default to `review-paper`", self.skill)
        self.assertIn("PDF不附可执行代码", self.delivery_profiles)
        self.assertIn("--code-placement support", self.delivery_profiles)

    def test_skill_routes_detailed_writing_steps_to_one_workflow(self):
        self.assertIn("references/paper-writing-workflow.md", self.skill)
        self.assertIn("先写各问结果承载正文", self.workflow)
        self.assertIn("逐页视觉 QA", self.workflow)

    def test_practice_lessons_are_routed_to_references(self):
        self.assertIn("每问使用独立段落", self.writing)
        self.assertIn("最后一句必须给出该问要求的确切答案", self.writing)
        self.assertIn("不能冒充正式论文 PDF", self.latex_output)
        self.assertIn("图名作为图片上方的页标题", self.figures_tables)
        self.assertIn("正文关键结果表1", self.figures_tables)


if __name__ == "__main__":
    unittest.main()
