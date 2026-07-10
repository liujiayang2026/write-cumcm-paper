#!/usr/bin/env python3
from __future__ import annotations

import os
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
\section{{问题重述}}{"文" * restatement_size}
\section{{问题分析}}{"析" * 2000}
{questions}
\section{{模型评价}}{"评" * 1000}
\begin{{thebibliography}}{{9}}\bibitem{{x}}参考文献\end{{thebibliography}}
\appendix
支撑材料 完整源程序代码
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

    def test_full_four_question_paper_passes_length_gate(self) -> None:
        result = self.run_audit(complete_tex(question_size=2500))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("正文中文汉字数=", result.stdout)

    def test_compressed_paper_fails_length_gate(self) -> None:
        result = self.run_audit(complete_tex(question_size=300, restatement_size=300))
        self.assertEqual(result.returncode, 1)
        self.assertIn("低于完整稿门槛15000", result.stdout)
        self.assertIn("问题一正文中文汉字数", result.stdout)

    def test_explicit_short_draft_can_bypass_only_length_gate(self) -> None:
        result = self.run_audit(
            complete_tex(question_size=300, restatement_size=300),
            "--allow-short-draft",
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("已显式启用短稿模式", result.stdout)


if __name__ == "__main__":
    unittest.main()
