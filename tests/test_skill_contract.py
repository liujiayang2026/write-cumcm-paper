import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "src" / "write-cumcm-paper"
SKILL = SKILL_ROOT / "SKILL.md"
WRITING = SKILL_ROOT / "references" / "writing-rules.md"
LATEX_OUTPUT = SKILL_ROOT / "references" / "latex-output.md"
FIGURES_TABLES = SKILL_ROOT / "references" / "formulas-figures-tables.md"
COMPLETION = SKILL_ROOT / "references" / "completion-contract.md"
WORKFLOW = SKILL_ROOT / "references" / "paper-writing-workflow.md"
DELIVERY_PROFILES = SKILL_ROOT / "references" / "delivery-profiles.md"
CITATIONS = SKILL_ROOT / "references" / "citations-appendix-ai.md"
LATEX_TEMPLATE = SKILL_ROOT / "assets" / "latex-template"


class SkillContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skill = SKILL.read_text(encoding="utf-8")
        cls.writing = WRITING.read_text(encoding="utf-8")
        cls.latex_output = LATEX_OUTPUT.read_text(encoding="utf-8")
        cls.figures_tables = FIGURES_TABLES.read_text(encoding="utf-8")
        cls.completion = COMPLETION.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.delivery_profiles = DELIVERY_PROFILES.read_text(encoding="utf-8")
        cls.citations = CITATIONS.read_text(encoding="utf-8")
        cls.template_main = (LATEX_TEMPLATE / "main.tex").read_text(encoding="utf-8")
        cls.template_style = (LATEX_TEMPLATE / "cumcm-paper.sty").read_text(
            encoding="utf-8"
        )
        cls.ai_details_template = (LATEX_TEMPLATE / "ai-use-details.tex").read_text(
            encoding="utf-8"
        )

    def test_train_is_the_only_upstream_package_owner(self):
        self.assertIn("F:\\train", self.skill)
        self.assertIn("--ready-for-writing", self.skill)
        self.assertIn("Never read `process/`", self.skill)
        self.assertIn("只读取 `human-package.json`", self.workflow)

    def test_skill_is_writing_only(self):
        self.assertIn("Do not use for modeling", self.skill)
        self.assertNotIn("`finalize-package`", self.skill)
        self.assertNotIn("`analysis-and-paper`", self.skill)
        self.assertNotIn("`verification` |", self.skill)
        self.assertNotIn("human-package-standard.md", self.skill)
        self.assertFalse((SKILL_ROOT / "scripts" / "review_human_package.py").exists())
        self.assertFalse((SKILL_ROOT / "scripts" / "create_verification_workspace.py").exists())

    def test_writing_cannot_repair_modeling_evidence(self):
        self.assertIn("Never run model code", self.skill)
        self.assertIn("Send any missing, conflicting, or", self.skill)
        self.assertIn("任何需要新增计算或改变 final", self.workflow)

    def test_evidence_map_preserves_approved_results(self):
        self.assertIn("one evidence row for each result-bearing model or claim", self.skill)
        self.assertIn("A planned check or prose", self.skill)
        self.assertIn("do not upgrade a claim while writing", self.skill)

    def test_completion_audit_is_a_real_writing_gate(self):
        self.assertIn("audit_completion.py", self.skill)
        self.assertIn('mode: "writing"', self.skill)
        self.assertIn("不相信手填的“已通过”状态", self.completion)
        self.assertIn("现场调用", self.completion)
        self.assertNotIn("analysis-and-paper", self.completion)

    def test_logic_audit_replaces_fixed_character_gate(self):
        self.assertIn("Do not use a fixed body-character minimum", self.skill)
        self.assertIn("independent fresh Agent", self.skill)
        self.assertIn("字数不参与逻辑审计判定", self.completion)

    def test_delivery_profiles_remain_explicit(self):
        self.assertIn("complete runnable source code in both", self.delivery_profiles)
        self.assertIn('code_placement: "both"', self.completion)
        self.assertIn("Default to `review-paper`", self.skill)
        self.assertIn("PDF不附可执行代码", self.delivery_profiles)

    def test_detailed_writing_steps_are_routed(self):
        self.assertIn("references/paper-writing-workflow.md", self.skill)
        self.assertIn("先写各问结果承载正文", self.workflow)
        self.assertIn("逐页视觉 QA", self.workflow)
        self.assertIn("每问使用独立段落", self.writing)
        self.assertIn("最后一句必须给出该问要求的确切答案", self.writing)
        self.assertIn("不能冒充正式论文 PDF", self.latex_output)
        self.assertIn("图名作为图片上方的页标题", self.figures_tables)

    def test_abstract_emphasis_is_selective_and_not_keyword_bound(self):
        self.assertIn("加粗内容不要求与文末关键词机械一致", self.writing)
        self.assertIn(r"\textbf{核心模型}", self.template_main)
        self.assertIn("不得整句或整段加粗", self.template_main)

    def test_problem_restatement_separates_background_and_each_question(self):
        self.assertIn("默认拆成“问题背景”和“问题重述”", self.writing)
        self.assertIn("按题面各问分别成段", self.writing)
        self.assertIn("不得把附件清单和全部任务压缩成一个并列长句", self.writing)
        self.assertIn(r"\subsection{问题背景}", self.template_main)
        self.assertIn(r"\subsection{问题重述}", self.template_main)
        self.assertIn("先写“问题背景”", self.workflow)

    def test_problem_analysis_is_per_question_and_reasoned(self):
        self.assertIn("必须按题面逐问设置“问题一的分析”", self.writing)
        self.assertIn("题目目标 → 问题本质 → 输入与可用信息", self.writing)
        self.assertIn("不得把“问题分析”写成模型名称", self.writing)
        self.assertIn("前问的哪项输出成为本问的输入", self.writing)
        self.assertIn("不得另设“问题间关系与总体路线”小节", self.writing)
        self.assertIn(r"\subsection{问题一的分析}", self.template_main)
        self.assertIn(r"\subsection{问题二的分析}", self.template_main)
        self.assertNotIn("确有必要时可增加“问题间关系与总体路线”", self.template_main)
        self.assertIn("目标、本质、输入、困难、数学化对象", self.workflow)

    def test_body_subsections_have_one_primary_responsibility(self):
        self.assertIn("一个二级小节只承担一种主要职责", self.writing)
        self.assertIn("具体方案、验证与结论", self.writing)
        self.assertIn("拆分依据是子任务或论证职责发生变化", self.writing)
        self.assertIn("结果展示与情境解释可放在同一小节", self.writing)
        self.assertIn("子任务—论证动作", self.workflow)
        self.assertIn(r"\subsection{模型检验}", self.template_main)
        self.assertIn(r"\subsection{适用边界与局限}", self.template_main)
        self.assertIn(r"\subsection{本问结论}", self.template_main)
        self.assertNotIn(r"\subsection{结果与检验}", self.template_main)

    def test_citations_and_ai_marks_use_distinct_superscripts(self):
        self.assertIn("右上角顺序编码", self.citations)
        self.assertIn("6–8 篇", self.citations)
        self.assertIn("不编号的“AI工具使用说明”", self.citations)
        self.assertIn(r"\RequirePackage{cite}", self.template_style)
        self.assertIn(r"\textsuperscript{\cumcmplaincite{#1}}", self.template_style)
        self.assertIn("〔AI-#1〕", self.template_style)
        self.assertIn(r"\item[]\textbf{AI工具使用说明：}", self.template_main)
        self.assertNotIn(r"\bibitem{ai-tool}", self.template_main)
        self.assertIn("逐项对应", self.ai_details_template)


if __name__ == "__main__":
    unittest.main()
