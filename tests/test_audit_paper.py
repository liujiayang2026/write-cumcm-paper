#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = (
    REPO_ROOT / "src" / "write-cumcm-paper" / "scripts" / "audit_paper.py"
)


def complete_tex(question_size: int, restatement_size: int = 3000) -> str:
    questions = "\n".join(
        rf"\section{{问题{label}模型}}" + char * question_size
        for label, char in zip("一二三四", "甲乙丙丁", strict=True)
    )
    return rf"""
\begin{{cumcmabstract}}摘要包含结果123。\aimark{{1}}\end{{cumcmabstract}}
\keywords{{建模；检验；结果}}
\section{{问题重述}}
\subsection{{问题背景}}{"背" * (restatement_size // 2)}
\subsection{{问题重述}}{"文" * (restatement_size - restatement_size // 2)}
\section{{问题分析}}
\subsection{{问题一的分析}}{"析" * 500}
\subsection{{问题二的分析}}{"析" * 500}
\subsection{{问题三的分析}}{"析" * 500}
\subsection{{问题四的分析}}{"析" * 500}
{questions}
\section{{模型评价}}{"评" * 1000}
\begin{{thebibliography}}{{9}}\bibitem{{x}}参考文献\end{{thebibliography}}
\appendix
支撑材料 \supportfile{{code.py}}{{全部问题}}{{完整源程序}}
完整源程序代码
\lstinputlisting{{code.py}}
"""


class ContentAuditTests(unittest.TestCase):
    def run_audit(self, tex: str, *extra: str) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "main.tex"
            path.write_text(tex, encoding="utf-8")
            environment = os.environ.copy()
            environment["PYTHONUTF8"] = "1"
            return subprocess.run(
                [sys.executable, str(AUDIT_SCRIPT), str(path), *extra],
                check=False,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=environment,
            )

    def test_full_four_question_paper_reports_length_metric(self) -> None:
        result = self.run_audit(complete_tex(question_size=2500))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("正文中文汉字数=", result.stdout)

    def test_compressed_paper_is_not_rejected_by_default_length(self) -> None:
        result = self.run_audit(complete_tex(question_size=300, restatement_size=300))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("正文中文汉字数=", result.stdout)

    def test_full_paper_requires_background_and_per_question_restatement_structure(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\subsection{问题背景}",
            r"\subsection{背景概述}",
        ).replace(
            r"\subsection{问题重述}",
            r"\subsection{任务概述}",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须包含二级小节：问题背景", result.stdout)
        self.assertIn("必须包含二级小节：问题重述", result.stdout)

    def test_explicit_short_draft_can_merge_restatement_subsections(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\subsection{问题背景}",
            "",
        ).replace(
            r"\subsection{问题重述}",
            "",
        )
        result = self.run_audit(tex, "--allow-short-draft")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_full_paper_requires_analysis_subsection_for_every_question(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\subsection{问题三的分析}",
            r"\subsection{第三问思路}",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("问题分析缺少对应二级小节：问题三的分析", result.stdout)

    def test_explicit_short_draft_can_merge_analysis_subsections(self) -> None:
        tex = re.sub(
            r"\\subsection\{问题[一二三四]的分析\}",
            "",
            complete_tex(question_size=300, restatement_size=300),
        )
        result = self.run_audit(tex, "--allow-short-draft")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_problem_analysis_rejects_cross_question_route_summary_subsection(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\subsection{问题四的分析}",
            r"\subsection{问题四的分析}分析。\subsection{问题间关系与总体路线}汇总。",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("问题分析不得另设“问题间关系与总体路线”小节", result.stdout)

    def test_full_paper_rejects_overloaded_subsection_title(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\section{问题一模型}",
            r"\section{问题一模型}\subsection{验证、局限与本问结论}",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("捆绑多个独立职责", result.stdout)
        self.assertIn("模型验证、适用边界、本问结论", result.stdout)

    def test_result_display_and_interpretation_can_share_one_subsection(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\section{问题一模型}",
            r"\section{问题一模型}\subsection{结果展示与解释}",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_explicit_short_draft_can_merge_body_responsibilities(self) -> None:
        tex = complete_tex(question_size=300, restatement_size=300).replace(
            r"\section{问题一模型}",
            r"\section{问题一模型}\subsection{方案、验证与结论}",
        )
        result = self.run_audit(tex, "--allow-short-draft")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_explicit_user_length_gate_can_still_reject_a_short_paper(self) -> None:
        result = self.run_audit(
            complete_tex(question_size=300, restatement_size=300),
            "--min-body-chinese", "15000",
            "--min-question-chinese", "2000",
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("低于完整稿门槛15000", result.stdout)
        self.assertIn("问题一正文中文汉字数", result.stdout)

    def test_explicit_short_draft_can_bypass_user_length_gate(self) -> None:
        result = self.run_audit(
            complete_tex(question_size=300, restatement_size=300),
            "--allow-short-draft",
            "--min-body-chinese", "15000",
            "--min-question-chinese", "2000",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("已显式启用短稿模式", result.stdout)

    def test_both_code_placement_requires_listing_in_support_materials(self) -> None:
        tex = complete_tex(question_size=2500).replace(
            r"\supportfile{code.py}{全部问题}{完整源程序}",
            "",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("支撑材料清单未检测到源程序文件", result.stdout)

    def test_support_only_policy_does_not_require_appendix_listing(self) -> None:
        tex = complete_tex(question_size=2500).replace(
            r"\lstinputlisting{code.py}",
            "",
        )
        result = self.run_audit(tex, "--code-placement", "support")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_abstract_must_not_refer_to_files(self) -> None:
        tex = complete_tex(question_size=2500).replace(
            "摘要包含结果123。",
            "摘要结果见results.csv。",
        )
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("摘要不得出现交付文件名", result.stdout)

    def test_placeholder_table_caption_is_rejected(self) -> None:
        tex = complete_tex(question_size=2500) + r"""
\begin{table}\caption{结果表1}\label{tab:x}\begin{tabular}{c}1\end{tabular}\end{table}
"""
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("仍使用占位标题", result.stdout)

    def test_figure_caption_must_follow_image(self) -> None:
        tex = complete_tex(question_size=2500) + r"""
\begin{figure}\caption{问题一误差分布结果}\includegraphics{x.pdf}\label{fig:x}\end{figure}
"""
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 1)
        self.assertIn("主图题必须位于图片之后", result.stdout)

    def test_no_ai_declaration_can_replace_ai_markers(self) -> None:
        tex = complete_tex(question_size=2500).replace(r"\aimark{1}", "")
        tex += "\n本参赛队未使用任何 AI 工具。\n"
        result = self.run_audit(tex)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
