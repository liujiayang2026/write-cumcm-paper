from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "dev"
FINALIZER = DEV / "finalize_training_run.py"


class FinalizeTrainingRunTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.repo = Path(self.temporary.name)
        shutil.copytree(ROOT / "evals" / "schemas", self.repo / "evals" / "schemas")
        shutil.copytree(ROOT / "evals" / "templates", self.repo / "evals" / "templates")
        shutil.copytree(ROOT / "evals" / "rubrics", self.repo / "evals" / "rubrics")
        skill = self.repo / "src" / "write-cumcm-paper"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: write-cumcm-paper\ndescription: fixture\n---\n",
            encoding="utf-8",
        )
        (self.repo / ".gitignore").write_text(
            "/practice/\n/outputs/\n", encoding="utf-8"
        )
        self.run_command("git", "init")
        self.run_command("git", "config", "user.email", "tests@example.invalid")
        self.run_command("git", "config", "user.name", "Training Tests")
        self.run_command("git", "add", ".")
        self.run_command(
            "git", "-c", "commit.gpgsign=false", "commit", "-m", "fixture"
        )

        self.case_id = "case-one"
        self.experiment_id = "trial-one"
        self.run_script(
            "init_training_case.py",
            self.case_id,
            "--title",
            "Case one",
            "--problem-type",
            "optimization-scheduling",
        )
        manifest = self.load(
            f"evals/benchmarks/{self.case_id}/manifest.json"
        )
        manifest["competition"] = {"year": 2022, "problem": "C"}
        manifest["questions"] = [
            {
                "id": "q1",
                "requirement": "Answer question one.",
                "answer_form": "A supported result.",
            },
            {
                "id": "q2",
                "requirement": "Answer question two.",
                "answer_form": "A validated model.",
            },
        ]
        self.dump(f"evals/benchmarks/{self.case_id}/manifest.json", manifest)
        material = (
            self.repo
            / "practice"
            / self.case_id
            / "input"
            / "problem"
            / "problem.txt"
        )
        material.write_text("complete problem\n", encoding="utf-8")
        self.run_script(
            "freeze_training_run.py",
            self.case_id,
            self.experiment_id,
            "--model",
            "test-model",
            "--provider",
            "test-provider",
            "--repetitions",
            "1",
        )
        self.make_completed("no-skill")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def run_command(
        self, *command: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        completed = subprocess.run(
            list(command),
            cwd=self.repo,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if check and completed.returncode != 0:
            self.fail(
                f"command failed ({completed.returncode}): {' '.join(command)}\n"
                f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}"
            )
        return completed

    def run_script(
        self, name: str, *arguments: str, check: bool = True
    ) -> subprocess.CompletedProcess[str]:
        return self.run_command(
            sys.executable,
            str(DEV / name),
            *arguments,
            "--repo-root",
            str(self.repo),
            check=check,
        )

    def record_path(self, arm: str = "no-skill") -> Path:
        return (
            self.repo
            / "evals"
            / "records"
            / self.case_id
            / self.experiment_id
            / "runs"
            / f"{arm}-r1.json"
        )

    def output_rel(self, arm: str = "no-skill") -> str:
        return (
            f"outputs/training/{self.case_id}/{self.experiment_id}/{arm}-r1"
        )

    def load(self, relative: str) -> dict[str, object]:
        path = self.repo.joinpath(*PurePosixPath(relative).parts)
        return json.loads(path.read_text(encoding="utf-8-sig"))

    def dump(self, relative: str, data: dict[str, object]) -> None:
        path = self.repo.joinpath(*PurePosixPath(relative).parts)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def read_record(self, arm: str = "no-skill") -> dict[str, object]:
        return json.loads(self.record_path(arm).read_text(encoding="utf-8-sig"))

    def write_record(self, data: dict[str, object], arm: str = "no-skill") -> None:
        self.record_path(arm).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    def make_completed(self, arm: str) -> None:
        record = self.read_record(arm)
        record.update(
            {
                "status": "completed",
                "started_at": "2026-08-03T12:00:00Z",
                "finished_at": "2026-08-03T12:30:00Z",
                "artifact_paths": [f"{self.output_rel(arm)}/paper.md"],
            }
        )
        self.write_record(record, arm)
        artifact = self.repo.joinpath(
            *PurePosixPath(f"{self.output_rel(arm)}/paper.md").parts
        )
        artifact.parent.mkdir(parents=True, exist_ok=True)
        artifact.write_text("fixture paper\n", encoding="utf-8")

    def run_finalizer(
        self,
        *,
        case_id: str | None = None,
        experiment_id: str | None = None,
        arm: str = "no-skill",
        repetition: str = "1",
        question_chars: list[str] | None = None,
        audits: list[str] | None = None,
        audit_evidence: list[str] | None = None,
        blockers: list[str] | None = None,
        deviations: list[str] | None = None,
        check: bool = False,
    ) -> subprocess.CompletedProcess[str]:
        arguments = [
            case_id or self.case_id,
            experiment_id or self.experiment_id,
            arm,
            repetition,
            "--body-chars",
            "16000",
        ]
        for value in question_chars or ["q1=6100", "q2=7200"]:
            arguments.extend(("--question-chars", value))
        for value in audits or [
            "content=pass",
            "format=na",
            "completion=pass",
            "visual=na",
            "reproducibility=pass",
        ]:
            arguments.extend(("--audit", value))
        evidence_values = audit_evidence
        if evidence_values is None:
            evidence_values = [
                f"{field}={self.output_rel(arm)}/paper.md"
                for field in ("content", "completion", "reproducibility")
            ]
        for value in evidence_values:
            arguments.extend(("--audit-evidence", value))
        for value in blockers or []:
            arguments.extend(("--blocker", value))
        for value in deviations or []:
            arguments.extend(("--deviation", value))
        arguments.extend(("--repo-root", str(self.repo)))
        return self.run_command(
            sys.executable, str(FINALIZER), *arguments, check=check
        )

    def test_finalizes_one_arm_without_touching_outputs_or_unfinalized_pair(self) -> None:
        # A successful runner may already have completed the paired arm while neither
        # record has manual completion evidence. That must not block this single arm.
        self.make_completed("with-skill")
        artifact = self.repo.joinpath(
            *PurePosixPath(f"{self.output_rel()}/paper.md").parts
        )
        artifact.write_bytes(b"model artifact must remain byte-for-byte unchanged\n")
        output_files_before = {
            path.relative_to(self.repo / "outputs").as_posix(): path.read_bytes()
            for path in (self.repo / "outputs").rglob("*")
            if path.is_file()
        }
        completed = self.run_finalizer(
            audits=[
                "content=pass",
                "format=na",
                "completion=fail",
                "visual=na",
                "reproducibility=pass",
            ],
            blockers=["Formal PDF is outside this content-only exercise."],
            deviations=["Used a markdown-only deliverable contract."],
            check=True,
        )
        self.assertIn("Finalized training run", completed.stdout)
        record = self.read_record()
        self.assertEqual(record["body_chinese_characters"], 16000)
        self.assertEqual(
            record["question_character_counts"], {"q1": 6100, "q2": 7200}
        )
        self.assertEqual(
            record["completion_blockers"],
            ["Formal PDF is outside this content-only exercise."],
        )
        self.assertEqual(
            record["deviations"], ["Used a markdown-only deliverable contract."]
        )
        self.assertEqual(record["audits"]["completion"], "fail")
        self.assertEqual(record["audit_evidence"]["format"], None)
        self.assertTrue(record["audit_evidence"]["content"].endswith("/paper.md"))
        self.assertNotIn("audits", self.read_record("with-skill"))
        output_files_after = {
            path.relative_to(self.repo / "outputs").as_posix(): path.read_bytes()
            for path in (self.repo / "outputs").rglob("*")
            if path.is_file()
        }
        self.assertEqual(output_files_after, output_files_before)
        self.assertEqual(list(self.record_path().parent.glob(".*.tmp")), [])

    def test_question_keys_must_cover_manifest_exactly(self) -> None:
        original = self.record_path().read_bytes()
        missing = self.run_finalizer(question_chars=["q1=3100"])
        self.assertEqual(missing.returncode, 2)
        self.assertIn("missing q2", missing.stdout)
        self.assertEqual(self.record_path().read_bytes(), original)

        unexpected = self.run_finalizer(
            question_chars=["q1=3100", "q2=4200", "q3=1"]
        )
        self.assertEqual(unexpected.returncode, 2)
        self.assertIn("unexpected q3", unexpected.stdout)
        self.assertEqual(self.record_path().read_bytes(), original)

    def test_duplicate_question_and_audit_keys_are_rejected(self) -> None:
        duplicate_question = self.run_finalizer(
            question_chars=["q1=3100", "q1=3200", "q2=4200"]
        )
        self.assertEqual(duplicate_question.returncode, 2)
        self.assertIn("Duplicate --question-chars key: q1", duplicate_question.stdout)

        duplicate_audit = self.run_finalizer(
            audits=[
                "content=pass",
                "content=fail",
                "format=na",
                "completion=pass",
                "visual=na",
                "reproducibility=pass",
            ]
        )
        self.assertEqual(duplicate_audit.returncode, 2)
        self.assertIn("Duplicate --audit key: content", duplicate_audit.stdout)

    def test_audits_require_exact_keys_and_legal_statuses(self) -> None:
        missing = self.run_finalizer(
            audits=[
                "content=pass",
                "format=na",
                "completion=pass",
                "reproducibility=pass",
            ]
        )
        self.assertEqual(missing.returncode, 2)
        self.assertIn("missing visual", missing.stdout)

        invalid = self.run_finalizer(
            audits=[
                "content=maybe",
                "format=na",
                "completion=pass",
                "visual=na",
                "reproducibility=pass",
            ]
        )
        self.assertEqual(invalid.returncode, 2)
        self.assertIn("content=maybe", invalid.stdout)
        self.assertNotIn("audits", self.read_record())

    def test_blockers_conflict_with_passing_completion_audit(self) -> None:
        original = self.record_path().read_bytes()
        completed = self.run_finalizer(blockers=["Missing required appendix."])
        self.assertEqual(completed.returncode, 2)
        self.assertIn(
            "Completion audit cannot pass while blockers remain", completed.stdout
        )
        self.assertEqual(self.record_path().read_bytes(), original)

    def test_pass_fail_audits_require_evidence_inside_the_run_output(self) -> None:
        missing = self.run_finalizer(audit_evidence=[])
        self.assertEqual(missing.returncode, 2)
        self.assertIn("must match every pass/fail audit exactly", missing.stdout)

        outside = self.run_finalizer(
            audit_evidence=[
                "content=outputs/other/report.txt",
                f"completion={self.output_rel()}/paper.md",
                f"reproducibility={self.output_rel()}/paper.md",
            ]
        )
        self.assertEqual(outside.returncode, 2)
        self.assertIn("must stay inside the run output", outside.stdout)

    def test_existing_finalization_fields_are_never_overwritten(self) -> None:
        first = self.run_finalizer(check=True)
        self.assertEqual(first.returncode, 0)
        finalized = self.record_path().read_bytes()
        second = self.run_finalizer(question_chars=["q1=1", "q2=2"])
        self.assertEqual(second.returncode, 2)
        self.assertIn("Refusing to overwrite", second.stdout)
        self.assertEqual(self.record_path().read_bytes(), finalized)

    def test_requires_completed_status_artifacts_and_timestamps(self) -> None:
        baseline = self.read_record()
        mutations = (
            ("status", lambda item: item.update(status="running"), "Only a completed"),
            (
                "artifacts",
                lambda item: item.update(artifact_paths=[]),
                "non-empty artifact_paths",
            ),
            (
                "started",
                lambda item: item.update(started_at=""),
                "non-empty started_at",
            ),
            (
                "finished",
                lambda item: item.pop("finished_at"),
                "non-empty finished_at",
            ),
        )
        for label, mutate, expected in mutations:
            with self.subTest(label=label):
                record = json.loads(json.dumps(baseline))
                mutate(record)
                self.write_record(record)
                completed = self.run_finalizer()
                self.assertEqual(completed.returncode, 2)
                self.assertIn(expected, completed.stdout)
        self.write_record(baseline)

    def test_unsafe_identifiers_wrong_identity_and_noncanonical_output_fail(self) -> None:
        unsafe = self.run_finalizer(case_id="../case-one")
        self.assertEqual(unsafe.returncode, 2)
        self.assertIn("lowercase hyphenated identifiers", unsafe.stdout)

        original = self.read_record()
        wrong_identity = dict(original)
        wrong_identity["case_id"] = "another-case"
        self.write_record(wrong_identity)
        mismatch = self.run_finalizer()
        self.assertEqual(mismatch.returncode, 2)
        self.assertIn("identity does not match", mismatch.stdout)

        wrong_output = dict(original)
        wrong_output["output_path"] = "outputs/training/wrong/location"
        wrong_output["artifact_paths"] = ["outputs/training/wrong/location/paper.md"]
        self.write_record(wrong_output)
        noncanonical = self.run_finalizer()
        self.assertEqual(noncanonical.returncode, 2)
        self.assertIn("canonical isolated path", noncanonical.stdout)
        self.assertNotIn("audits", self.read_record())


if __name__ == "__main__":
    unittest.main()
