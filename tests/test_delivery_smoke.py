from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
BENCHMARK = ROOT / "evals" / "benchmarks" / "delivery-smoke"
RUNNER_PATH = ROOT / "dev" / "run_delivery_smoke.py"
SPEC = importlib.util.spec_from_file_location("run_delivery_smoke", RUNNER_PATH)
assert SPEC and SPEC.loader
RUNNER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNNER)


class DeliverySmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest_text = (BENCHMARK / "manifest.json").read_text(
            encoding="utf-8"
        )
        cls.manifest = json.loads(cls.manifest_text)

    def prepare_run(self, run_root: Path) -> Path:
        """Isolate prepare tests from intentional edits in the live checkout."""
        with mock.patch.object(RUNNER, "skill_worktree_changes", return_value=[]):
            return RUNNER.prepare_run(run_root)

    def test_bundle_is_self_contained_and_content_addressed(self) -> None:
        self.assertEqual(self.manifest["schema_version"], 1)
        self.assertEqual(self.manifest["id"], "cumcm-formal-delivery-smoke-v1")
        self.assertNotRegex(self.manifest_text, r"(?i)[a-z]:\\")
        ids: set[str] = set()
        paths: set[str] = set()
        for source in self.manifest["sources"]:
            self.assertNotIn(source["id"], ids)
            self.assertNotIn(source["path"], paths)
            ids.add(source["id"])
            paths.add(source["path"])
            path = BENCHMARK / source["path"]
            self.assertTrue(path.is_file(), path)
            self.assertEqual(RUNNER.sha256_file(path), source["sha256"])
        self.assertEqual(
            paths,
            {
                "prompt.md",
                "materials/problem.md",
                "materials/demand.csv",
                "materials/candidates.csv",
                "materials/analyze.py",
                "materials/results.json",
                "materials/validation.json",
                "materials/approved-run.txt",
            },
        )

    def test_fixture_analysis_matches_frozen_results(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary)
            completed = RUNNER.run_fixture_analysis(
                BENCHMARK / "materials", destination
            )
            self.assertEqual(
                completed.returncode, 0, completed.stdout + completed.stderr
            )
            self.assertIn("DELIVERY_SMOKE_ANALYSIS_OK", completed.stdout)
            self.assertEqual(
                json.loads((destination / "results.json").read_text(encoding="utf-8")),
                self.manifest["expected_machine_results"],
            )
            self.assertEqual(
                json.loads(
                    (destination / "validation.json").read_text(encoding="utf-8")
                ),
                self.manifest["expected_validation_results"],
            )

    def test_preflight_without_external_tools_passes(self) -> None:
        errors, warnings, tools = RUNNER.run_preflight(check_tools=False)
        self.assertEqual(errors, [])
        self.assertEqual(warnings, [])
        self.assertEqual(tools, {})

    def test_prepare_freezes_inputs_prompt_and_skill_snapshot(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_root = Path(temporary) / "run-1"
            resolved_prompt = self.prepare_run(run_root)
            prompt = resolved_prompt.read_text(encoding="utf-8")
            self.assertNotIn("{{RUN_ROOT}}", prompt)
            self.assertNotIn("{{BENCHMARK_MATERIALS}}", prompt)
            self.assertIn(run_root.resolve().as_posix(), prompt)
            config = json.loads(
                (run_root / "benchmark" / "run-config.json").read_text(
                    encoding="utf-8"
                )
            )
            self.assertEqual(config["benchmark_id"], self.manifest["id"])
            self.assertEqual(config["schema_version"], 2)
            self.assertTrue(config["skill_snapshot"])
            self.assertEqual(
                config["skill_snapshot"],
                RUNNER.committed_skill_snapshot(config["git_revision"]),
            )
            config_hash = (
                run_root / "benchmark" / RUNNER.RUN_CONFIG_HASH_NAME
            ).read_text(encoding="ascii").strip()
            self.assertEqual(
                config_hash,
                RUNNER.sha256_file(run_root / "benchmark" / "run-config.json"),
            )
            errors: list[str] = []
            RUNNER.verify_frozen_run(run_root, errors)
            self.assertEqual(errors, [])

            (run_root / "benchmark" / "materials" / "demand.csv").write_text(
                "tampered\n", encoding="utf-8"
            )
            errors = []
            RUNNER.verify_frozen_run(run_root, errors)
            self.assertTrue(any("hash mismatch" in error for error in errors))

    def test_resolved_prompt_and_run_config_cannot_drift(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_root = Path(temporary) / "run-1"
            self.prepare_run(run_root)
            prompt = run_root / "benchmark" / "resolved-prompt.md"
            config_path = run_root / "benchmark" / "run-config.json"
            prompt.write_text(
                prompt.read_text(encoding="utf-8") + "\nchanged\n", encoding="utf-8"
            )
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["resolved_prompt_sha256"] = RUNNER.sha256_file(prompt)
            config_path.write_text(json.dumps(config), encoding="utf-8")
            errors: list[str] = []
            RUNNER.verify_frozen_run(run_root, errors)
            self.assertTrue(any("run-config changed" in error for error in errors))
            self.assertTrue(any("frozen template" in error for error in errors))

    def test_run_config_field_tampering_is_detected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_root = Path(temporary) / "run-1"
            self.prepare_run(run_root)
            config_path = run_root / "benchmark" / "run-config.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["benchmark_id"] = "tampered"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            errors: list[str] = []
            RUNNER.verify_frozen_run(run_root, errors)
            self.assertTrue(any("run-config changed" in error for error in errors))
            self.assertTrue(any("benchmark id mismatch" in error for error in errors))

    def test_legacy_snapshot_does_not_depend_on_current_benchmark_or_live_skill(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_root = Path(temporary) / "run-1"
            self.prepare_run(run_root)
            frozen_root = run_root / "benchmark"
            config_path = frozen_root / "run-config.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            config["schema_version"] = 1
            config.pop("prompt_template_sha256")
            RUNNER.write_json(config_path, config)
            (frozen_root / RUNNER.RUN_CONFIG_HASH_NAME).unlink()

            unavailable = Path(temporary) / "new-current-benchmark" / "manifest.json"
            with mock.patch.object(RUNNER, "SOURCE_MANIFEST", unavailable), mock.patch.object(
                RUNNER,
                "skill_worktree_changes",
                side_effect=AssertionError("verify must not inspect the live Skill"),
            ):
                errors: list[str] = []
                RUNNER.verify_frozen_run(run_root, errors)
            self.assertEqual(errors, [])

    def test_prepare_rejects_uncommitted_skill_changes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary, mock.patch.object(
            RUNNER,
            "skill_worktree_changes",
            return_value=[" M src/write-cumcm-paper/SKILL.md"],
        ):
            run_root = Path(temporary) / "run-1"
            with self.assertRaisesRegex(ValueError, "commit all Skill changes"):
                RUNNER.prepare_run(run_root)
            self.assertFalse(run_root.exists())

    def test_acceptance_compares_audit_record_without_rewriting_it(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_root = Path(temporary) / "run-1"
            self.prepare_run(run_root)
            qa_root = run_root / "qa"
            qa_root.mkdir()
            (qa_root / "completion.json").write_text("{}\n", encoding="utf-8")
            audit_path = qa_root / "completion-audit.txt"
            audit_path.write_text("recorded\n", encoding="utf-8")
            completed = SimpleNamespace(
                stdout=(
                    "--- 内容审计 ---\n--- 格式审计 ---\n"
                    "CUMCM completion audit\nSummary: 0 error(s), 0 warning(s)\n"
                ),
                stderr="",
                returncode=0,
            )
            with mock.patch.object(
                RUNNER, "run_committed_completion_audit", return_value=completed
            ):
                errors, _ = RUNNER.validate_delivery(run_root)
            self.assertEqual(audit_path.read_text(encoding="utf-8"), "recorded\n")
            self.assertTrue(
                any("audit record differs" in error for error in errors), errors
            )

    def test_powershell_runner_uses_safe_cli_order_and_run_workspace(self) -> None:
        script = (ROOT / "dev" / "run-delivery-smoke.ps1").read_text(encoding="utf-8")
        self.assertIn("& codex -a never exec", script)
        self.assertIn("-C $RunRoot", script)
        self.assertNotIn("& codex exec", script)
        self.assertNotIn("Stop-Process", script)
        self.assertNotIn("taskkill", script.lower())

    def test_missing_delivery_cannot_pass_acceptance(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            run_root = Path(temporary) / "run-1"
            self.prepare_run(run_root)
            errors, audit_output = RUNNER.validate_delivery(run_root)
            self.assertEqual(audit_output, "")
            self.assertTrue(any("missing primary PDF" in error for error in errors))
            self.assertTrue(
                any("cannot read qa/completion.json" in error for error in errors)
            )

    def test_contract_covers_all_formal_delivery_surfaces(self) -> None:
        self.assertEqual(self.manifest["scope"], "delivery-only-short-draft")
        expected = self.manifest["completion_expectations"]
        self.assertEqual(expected["mode"], "writing")
        self.assertEqual(expected["questions"], ["q1", "q2"])
        self.assertTrue(expected["short_draft"])
        self.assertEqual(expected["code_placement"], "both")
        output = self.manifest["output_contract"]
        self.assertEqual(
            output["ai_details_tex"], "delivery-smoke-paper/ai-use-details.tex"
        )
        self.assertEqual(
            output["ai_details_pdf"], "delivery-smoke-paper/AI 工具使用详情.pdf"
        )
        prompt = (BENCHMARK / "prompt.md").read_text(encoding="utf-8")
        self.assertIn("不得运行模型代码", prompt)
        self.assertNotIn("analysis-and-paper", prompt)
        self.assertIn("`ai-use-details.tex`", prompt)
        self.assertNotIn("生成并编译 `AI 工具使用详情.tex`", prompt)
        self.assertEqual(
            set(self.manifest["gates"]),
            {
                "frozen-input-hashes",
                "deterministic-machine-results",
                "latex-and-readable-pdf",
                "content-audit",
                "format-audit",
                "completion-audit",
                "visual-report-bound-to-pdf-hash",
                "exact-support-archive",
                "single-primary-deliverable",
            },
        )
        self.assertEqual(
            set(self.manifest["output_contract"]["exact_support_members"]),
            {
                "input/demand.csv",
                "input/candidates.csv",
                "support/code/analyze.py",
                "support/results/results.json",
                "support/results/validation.json",
                "support/logs/analysis.log",
                "AI 工具使用详情.pdf",
            },
        )


if __name__ == "__main__":
    unittest.main()
