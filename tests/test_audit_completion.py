#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pypdf import PdfWriter


REPO_ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = (
    REPO_ROOT / "src" / "write-cumcm-paper" / "scripts" / "audit_completion.py"
)
QA_CHECKS = (
    "abstract_first_page",
    "abstract_first_paragraph_indent",
    "no_material_overflow",
    "equations_rendered",
    "figures_and_captions",
    "tables_and_captions",
    "appendix_readable",
    "page_numbers_continuous",
    "no_unintended_blank_pages",
    "no_identity_leakage",
)
LOGIC_NODES = (
    "requirement", "data", "variables", "assumptions", "model", "derivation",
    "solution", "result", "interpretation", "direct_answer", "validation",
)
LOGIC_LINKS = (
    "requirement_to_model", "data_to_variables", "variables_to_derivation",
    "assumptions_to_model", "model_to_solution", "solution_to_result",
    "result_to_interpretation", "interpretation_to_answer", "validation_to_claim",
)


def passing_logic_audit() -> dict[str, object]:
    def check(item_id: str) -> dict[str, object]:
        return {
            "id": item_id,
            "status": "pass",
            "locations": ["问题一模型"],
            "rationale": "测试论文中对应内容明确",
        }

    return {
        "schema_version": 1,
        "overall_status": "pass",
        "questions": [{
            "id": "q1",
            "status": "pass",
            "nodes": [check(item) for item in LOGIC_NODES],
            "links": [check(item) for item in LOGIC_LINKS],
            "defects": [],
            "summary": "问题一逻辑链闭合",
        }],
        "global_defects": [],
        "summary": "独立逻辑审计通过",
    }


def paper_tex(body_chinese: int) -> str:
    restatement = min(4000, max(1, body_chinese // 4))
    question = max(1, body_chinese - restatement)
    return rf"""
\usepackage[a4paper,margin=25mm]{{geometry}}
\author{{}}
\begin{{cumcmabstract}}摘要直接给出问题一结果123。\end{{cumcmabstract}}
\keywords{{建模；结果；检验}}
\CumcmBodyStart
\section{{问题重述}}{"文" * restatement}
\section{{问题一模型}}{"甲" * question}
\begin{{thebibliography}}{{9}}\bibitem{{x}}参考文献\end{{thebibliography}}
本参赛队未使用任何 AI 工具。
\CumcmMainMatterEnd
\appendix
支撑材料清单：本论文没有支撑材料。
完整源程序代码：本论文没有用到程序。
"""


class CompletionAuditTests(unittest.TestCase):
    def prepare_paper(
        self,
        root: Path,
        *,
        mode: str = "writing",
        body_chinese: int = 16000,
        evidence_status: str = "已核对",
        validation_artifacts: list[str] | None = None,
        gap_reason: str | None = None,
        short_draft: bool = False,
    ) -> Path:
        qa = root / "qa"
        paper = root / "paper"
        input_dir = root / "input"
        support_code = root / "support" / "code"
        support_results = root / "support" / "results"
        support_logs = root / "support" / "logs"
        for directory in (qa, paper, input_dir, support_code, support_results, support_logs):
            directory.mkdir(parents=True, exist_ok=True)

        (paper / "main.tex").write_text(
            paper_tex(body_chinese), encoding="utf-8"
        )
        (paper / "main.log").write_text("clean build log\n", encoding="utf-8")
        writer = PdfWriter()
        writer.add_blank_page(width=595.28, height=841.89)
        with (root / "paper.pdf").open("wb") as stream:
            writer.write(stream)
        (input_dir / "data.xlsx").write_bytes(b"source fixture")
        (qa / "q1-validation.json").write_text(
            '{"metric": 0.1}', encoding="utf-8"
        )
        (qa / "visual-qa.json").write_text(
            json.dumps(
                {"checks": {name: True for name in QA_CHECKS}},
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (qa / "logic-audit.json").write_text(
            json.dumps(passing_logic_audit(), ensure_ascii=False),
            encoding="utf-8",
        )
        (support_code / "main.py").write_text("print('ok')\n", encoding="utf-8")
        (support_results / "results.json").write_text(
            '{"answer": 1}', encoding="utf-8"
        )
        (support_logs / "analysis.log").write_text("exit 0\n", encoding="utf-8")

        if validation_artifacts is None:
            validation_artifacts = ["q1-validation.json"]
        sources = ["../input/data.xlsx"]
        if mode == "analysis-and-paper":
            sources.extend(
                (
                    "../support/code/main.py",
                    "../support/results/results.json",
                )
            )
        evidence_row = {
            "id": "q1-model",
            "question": "q1",
            "claim": "问题一产生的主要结果",
            "source_artifacts": sources,
            "validation_target": "检验结果误差",
            "validation_method": "留出检验",
            "validation_artifacts": validation_artifacts,
            "status": evidence_status,
            "affected_conclusion": "问题一直接答案",
        }
        if gap_reason is not None:
            evidence_row["gap_reason"] = gap_reason
        evidence = {"schema_version": 1, "rows": [evidence_row]}
        (qa / "evidence-map.json").write_text(
            json.dumps(evidence, ensure_ascii=False), encoding="utf-8"
        )

        paper_block = {
            "ruleset": "cumcm-2026",
            "short_draft": short_draft,
            "tex": "../paper/main.tex",
            "pdf": "../paper.pdf",
            "log": "../paper/main.log",
            "aux": None,
            "main_pages": 1,
            "code_placement": "both",
            "ai_details_tex": None,
            "ai_details_pdf": None,
            "support_archive": None,
            "logic_audit": "logic-audit.json",
            "visual_qa": {"status": "passed", "report": "visual-qa.json"},
        }
        if short_draft:
            paper_block["short_draft_reason"] = "用户明确要求短稿"

        manifest: dict[str, object] = {
            "schema_version": 1,
            "mode": mode,
            "questions": ["q1"],
            "paper": paper_block,
            "evidence_map": "evidence-map.json",
        }
        if mode == "analysis-and-paper":
            manifest["analysis"] = {
                "entrypoint": "../support/code/main.py",
                "command": "python support/code/main.py",
                "working_directory": "../support",
                "exit_code": 0,
                "run_log": "../support/logs/analysis.log",
                "machine_results": ["../support/results/results.json"],
                "randomness": "deterministic",
                "random_seeds": [],
            }
        manifest_path = qa / "completion.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        return manifest_path

    def prepare_verification(
        self,
        root: Path,
        *,
        evidence_status: str = "已核对",
        gap_reason: str | None = None,
    ) -> Path:
        qa = root / "qa"
        workspace = root / "verification"
        qa.mkdir()
        workspace.mkdir()
        (workspace / "verification-workspace.json").write_text(
            json.dumps(
                {
                    "source": "fixture-source",
                    "destination": str(workspace),
                    "created_at": "2026-08-03T00:00:00+00:00",
                    "copied_files": 1,
                    "excluded_names": [".git"],
                    "policy": "Original project remains untouched",
                }
            ),
            encoding="utf-8",
        )
        (workspace / "verify.py").write_text("print('ok')\n", encoding="utf-8")
        (workspace / "run.log").write_text("exit 0\n", encoding="utf-8")
        (workspace / "results.json").write_text('{"verified": true}', encoding="utf-8")
        row = {
            "id": "q1-check",
            "question": "q1",
            "claim": "核验问题一结果",
            "source_artifacts": [
                "../verification/verify.py",
                "../verification/results.json",
            ],
            "validation_target": "复算主要结果",
            "validation_method": "独立脚本复算",
            "validation_artifacts": ["../verification/results.json"],
            "status": evidence_status,
            "affected_conclusion": "问题一结果",
        }
        if gap_reason is not None:
            row["gap_reason"] = gap_reason
        (qa / "evidence-map.json").write_text(
            json.dumps({"schema_version": 1, "rows": [row]}, ensure_ascii=False),
            encoding="utf-8",
        )
        manifest = {
            "schema_version": 1,
            "mode": "verification",
            "questions": ["q1"],
            "evidence_map": "evidence-map.json",
            "verification": {
                "workspace_manifest": "../verification/verification-workspace.json",
                "entrypoint": "../verification/verify.py",
                "command": "python verify.py",
                "working_directory": "../verification",
                "exit_code": 0,
                "run_log": "../verification/run.log",
                "machine_results": ["../verification/results.json"],
                "randomness": "deterministic",
                "random_seeds": [],
            },
        }
        manifest_path = qa / "completion.json"
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
        return manifest_path

    def run_audit(self, manifest: Path) -> subprocess.CompletedProcess[str]:
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        return subprocess.run(
            [sys.executable, str(AUDIT_SCRIPT), str(manifest)],
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
        )

    def test_writing_mode_runs_real_content_and_format_audits(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(self.prepare_paper(Path(temporary)))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("--- 内容审计 ---", result.stdout)
        self.assertIn("--- 格式审计 ---", result.stdout)

    def test_cumcm_2026_requires_both_code_locations(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self.prepare_paper(Path(temporary))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["paper"]["code_placement"] = "support"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = self.run_audit(manifest_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("cumcm-2026要求完整源码同时进入", result.stdout)

    def test_custom_ruleset_requires_a_source_artifact(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self.prepare_paper(Path(temporary))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["paper"]["ruleset"] = "other-contest-2026"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = self.run_audit(manifest_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("必须提供ruleset_source", result.stdout)

    def test_missing_formal_pdf_blocks_completion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = self.prepare_paper(root)
            (root / "paper.pdf").unlink()
            result = self.run_audit(manifest)
        self.assertEqual(result.returncode, 1)
        self.assertIn("正式论文PDF不存在", result.stdout)

    def test_low_body_count_does_not_block_a_passed_logic_audit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(
                self.prepare_paper(Path(temporary), body_chinese=6226)
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("--- 逻辑审计 ---", result.stdout)
        self.assertIn("正文中文汉字数=", result.stdout)

    def test_explicit_short_draft_remains_supported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(
                self.prepare_paper(
                    Path(temporary), body_chinese=6226, short_draft=True
                )
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_failed_logic_report_blocks_completion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = self.prepare_paper(root)
            audit_path = root / "qa" / "logic-audit.json"
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
            audit["questions"][0]["links"][4]["status"] = "fail"
            audit["questions"][0]["status"] = "fail"
            audit["questions"][0]["defects"] = [{
                "id": "L-001",
                "severity": "major",
                "question": "q1",
                "location": "模型与结果之间",
                "broken_link": "model_to_solution",
                "problem": "模型直接跳到结果",
                "required_repair": "补充求解过程",
                "evidence_needed": ["最终脚本"],
            }]
            audit["overall_status"] = "fail"
            audit_path.write_text(
                json.dumps(audit, ensure_ascii=False), encoding="utf-8"
            )
            result = self.run_audit(manifest)
        self.assertEqual(result.returncode, 1)
        self.assertIn("logic audit did not pass", result.stdout)
        self.assertIn("逻辑审计未通过", result.stdout)

    def test_partial_status_requires_artifact_and_gap(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(
                self.prepare_paper(
                    Path(temporary),
                    evidence_status="部分一致",
                    validation_artifacts=[],
                )
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("状态为部分一致但没有定位产物", result.stdout)
        self.assertIn("没有gap_reason", result.stdout)

    def test_writing_mode_allows_explicit_unverified_gap(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(
                self.prepare_paper(
                    Path(temporary),
                    evidence_status="未验证",
                    validation_artifacts=[],
                    gap_reason="没有可比标签",
                )
            )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_analysis_mode_requires_reusable_entrypoint(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self.prepare_paper(
                Path(temporary), mode="analysis-and-paper"
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["analysis"].pop("entrypoint")
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = self.run_audit(manifest_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("analysis入口", result.stdout)

    def test_analysis_entrypoint_cannot_be_a_chat_log(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self.prepare_paper(
                Path(temporary), mode="analysis-and-paper"
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["analysis"]["entrypoint"] = "../support/logs/analysis.log"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            evidence_path = Path(temporary) / "qa" / "evidence-map.json"
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            evidence["rows"][0]["source_artifacts"].append(
                "../support/logs/analysis.log"
            )
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            result = self.run_audit(manifest_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("入口不能只是文档或聊天日志", result.stdout)

    def test_analysis_artifacts_must_be_referenced_by_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = self.prepare_paper(root, mode="analysis-and-paper")
            evidence_path = root / "qa" / "evidence-map.json"
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            evidence["rows"][0]["source_artifacts"] = ["../input/data.xlsx"]
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            result = self.run_audit(manifest)
        self.assertEqual(result.returncode, 1)
        self.assertIn("未被证据映射引用", result.stdout)

    def test_stochastic_analysis_requires_seed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self.prepare_paper(
                Path(temporary), mode="analysis-and-paper"
            )
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["analysis"]["randomness"] = "stochastic"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = self.run_audit(manifest_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("没有记录随机种子", result.stdout)

    def test_verification_mode_does_not_require_a_paper(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(self.prepare_verification(Path(temporary)))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("--- 内容审计 ---", result.stdout)

    def test_verification_mode_rejects_unverified_status(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            result = self.run_audit(
                self.prepare_verification(
                    Path(temporary),
                    evidence_status="未验证",
                    gap_reason="尚未运行",
                )
            )
        self.assertEqual(result.returncode, 1)
        self.assertIn("核验模式不允许未验证状态", result.stdout)

    def test_visual_qa_requires_every_check(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = self.prepare_paper(root)
            visual_path = root / "qa" / "visual-qa.json"
            visual = json.loads(visual_path.read_text(encoding="utf-8"))
            visual["checks"]["equations_rendered"] = False
            visual_path.write_text(json.dumps(visual), encoding="utf-8")
            result = self.run_audit(manifest)
        self.assertEqual(result.returncode, 1)
        self.assertIn("视觉检查未通过: equations_rendered", result.stdout)

    def test_unknown_manifest_field_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            manifest_path = self.prepare_paper(Path(temporary))
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["body_characters"] = 99999
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            result = self.run_audit(manifest_path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("包含未知字段: body_characters", result.stdout)

    def test_artifact_path_cannot_escape_task_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            outer = Path(temporary)
            root = outer / "task"
            root.mkdir()
            manifest = self.prepare_paper(root)
            (outer / "outside.xlsx").write_bytes(b"outside")
            evidence_path = root / "qa" / "evidence-map.json"
            evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
            evidence["rows"][0]["source_artifacts"] = ["../../outside.xlsx"]
            evidence_path.write_text(json.dumps(evidence), encoding="utf-8")
            result = self.run_audit(manifest)
        self.assertEqual(result.returncode, 1)
        self.assertIn("越出任务根目录", result.stdout)


if __name__ == "__main__":
    unittest.main()
