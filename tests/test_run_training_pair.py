from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "dev" / "run_training_pair.ps1"
HOME_SETUP = ROOT / "dev" / "setup-training-homes.ps1"
POWERSHELL = shutil.which("pwsh") or shutil.which("powershell")
SECRET_MARKERS = ("provider-secret-token", "x-private-provider-header")


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


@unittest.skipUnless(POWERSHELL, "PowerShell is required for the paired runner")
class TrainingPairRunnerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.repo = Path(self.temporary.name)
        (self.repo / "dev").mkdir()
        shutil.copy2(RUNNER, self.repo / "dev" / RUNNER.name)

        self.case_id = "case-one"
        self.experiment_id = "trial-one"
        self.prompt_rel = f"evals/benchmarks/{self.case_id}/prompt.md"
        self.material_rel = f"practice/{self.case_id}/input/problem.txt"
        self.manifest_rel = f"evals/benchmarks/{self.case_id}/manifest.json"
        self.freeze_rel = (
            f"evals/records/{self.case_id}/{self.experiment_id}/freeze.json"
        )
        self.prompt = self.repo / self.prompt_rel
        self.material = self.repo / self.material_rel
        self.prompt.parent.mkdir(parents=True)
        self.material.parent.mkdir(parents=True)
        self.prompt.write_text(
            "Solve the frozen training case and write the requested files here.\n",
            encoding="utf-8",
        )
        self.material.write_text("frozen input\n", encoding="utf-8")

        self.skill = self.repo / "src" / "write-cumcm-paper"
        self.skill.mkdir(parents=True)
        (self.skill / "SKILL.md").write_text(
            "---\nname: write-cumcm-paper\ndescription: fixture\n---\n",
            encoding="utf-8",
        )

        self.manifest = {
            "schema_version": 1,
            "id": self.case_id,
            "split": "train",
            "questions": [
                {
                    "id": "q1",
                    "requirement": "Answer the fixture question.",
                    "answer_form": "A short paper.",
                }
            ],
            "runner_context": {
                "prompt_path": self.prompt_rel,
                "material_paths": [f"practice/{self.case_id}/input"],
            },
            "grader_only_paths": [
                f"evals/benchmarks/{self.case_id}/rubric.json"
            ],
            "rubric_path": f"evals/benchmarks/{self.case_id}/rubric.json",
            "required_deliverables": ["paper"],
        }
        write_json(self.repo / self.manifest_rel, self.manifest)

        self.no_skill_home = self.repo / "homes" / "no-skill"
        self.with_skill_home = self.repo / "homes" / "with-skill"
        (self.no_skill_home / "skills" / ".system").mkdir(parents=True)
        installed_skill = (
            self.with_skill_home / "skills" / "write-cumcm-paper"
        )
        installed_skill.mkdir(parents=True)
        shutil.copy2(self.skill / "SKILL.md", installed_skill / "SKILL.md")
        profile_text = (
            'model_provider = "fixture-provider"\n'
            'model = "fixture-model"\n'
            'model_reasoning_effort = "medium"\n'
            'experimental_bearer_token = "provider-secret-token"\n'
            'http_headers = { x-private = "x-private-provider-header" }\n'
        )
        for home in (self.no_skill_home, self.with_skill_home):
            (home / "benchmark-provider.config.toml").write_text(
                profile_text, encoding="utf-8"
            )

        self.environment = {
            "model": "fixture-model",
            "provider": "fixture-provider",
            "reasoning": "medium",
            "sandbox": "workspace-write",
            "approval": "never",
            "internet": "disabled",
            "timeout_seconds": 120,
            "timeout_enforcement": "manual",
        }
        context_files = [
            {
                "path": self.prompt_rel,
                "sha256": sha256(self.prompt),
                "size": self.prompt.stat().st_size,
            },
            {
                "path": self.material_rel,
                "sha256": sha256(self.material),
                "size": self.material.stat().st_size,
            },
        ]
        skill_path = self.skill / "SKILL.md"
        skill_files = [
            {
                "path": "src/write-cumcm-paper/SKILL.md",
                "sha256": sha256(skill_path),
                "size": skill_path.stat().st_size,
            }
        ]
        freeze = {
            "schema_version": 1,
            "case_id": self.case_id,
            "experiment_id": self.experiment_id,
            "split": "train",
            "case_manifest": {
                "path": self.manifest_rel,
                "sha256": sha256(self.repo / self.manifest_rel),
                "size": (self.repo / self.manifest_rel).stat().st_size,
            },
            "context_snapshot": {
                "tree_sha256": "1" * 64,
                "files": context_files,
            },
            "skill_snapshot": {
                "tree_sha256": "2" * 64,
                "files": skill_files,
                "git_commit": "3" * 40,
            },
            "protocol": {
                "repetitions": 1,
                "arms": [
                    {"id": "no-skill", "intervention": "none"},
                    {"id": "with-skill", "intervention": "skill"},
                ],
                "shared_environment": self.environment,
            },
        }
        write_json(self.repo / self.freeze_rel, freeze)
        freeze_hash = sha256(self.repo / self.freeze_rel)
        for arm in ("no-skill", "with-skill"):
            record = {
                "schema_version": 1,
                "case_id": self.case_id,
                "experiment_id": self.experiment_id,
                "split": "train",
                "arm": arm,
                "repetition": 1,
                "status": "pending",
                "freeze_path": self.freeze_rel,
                "freeze_sha256": freeze_hash,
                "environment": self.environment,
                "context_paths": [self.prompt_rel, f"practice/{self.case_id}/input"],
                "context_tree_sha256": "1" * 64,
                "skill_tree_sha256": "2" * 64 if arm == "with-skill" else None,
                "output_path": (
                    f"outputs/training/{self.case_id}/{self.experiment_id}/{arm}-r1"
                ),
                "artifact_paths": [],
                "notes": ["fixture"],
            }
            write_json(self.record_path(arm), record)

        self.fake_capture = self.repo / "fake-codex-capture.jsonl"
        fake_python = self.repo / "fake_codex.py"
        fake_python.write_text(
            """\
import hashlib
import json
import os
import sys
from pathlib import Path

args = sys.argv[1:]
prompt = sys.stdin.read()
output_dir = Path(args[args.index("-C") + 1])
last_message = Path(args[args.index("-o") + 1])
capture = Path(os.environ["FAKE_CODEX_CAPTURE"])
entry = {
    "args": args,
    "codex_home": os.environ.get("CODEX_HOME"),
    "prompt_sha256": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
}
with capture.open("a", encoding="utf-8") as stream:
    stream.write(json.dumps(entry) + "\\n")
last_message.write_text("fixture final message\\n", encoding="utf-8")
if os.environ.get("FAKE_CODEX_SKIP_ARTIFACT") != "1":
    (output_dir / "paper.md").write_text("fixture paper\\n", encoding="utf-8")
print(json.dumps({"type": "fixture.completed"}))
print("Reading additional input from stdin...", file=sys.stderr)
""",
            encoding="utf-8",
        )
        self.fake_codex = self.repo / "fake-codex.cmd"
        self.fake_codex.write_text(
            '@echo off\r\npython "%~dp0fake_codex.py" %*\r\n', encoding="ascii"
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def record_path(self, arm: str) -> Path:
        return (
            self.repo
            / "evals"
            / "records"
            / self.case_id
            / self.experiment_id
            / "runs"
            / f"{arm}-r1.json"
        )

    def output_path(self, arm: str) -> Path:
        return (
            self.repo
            / "outputs"
            / "training"
            / self.case_id
            / self.experiment_id
            / f"{arm}-r1"
        )

    def read_json(self, path: Path) -> dict[str, object]:
        return json.loads(path.read_text(encoding="utf-8-sig"))

    def run_runner(
        self,
        arm: str = "both",
        *,
        what_if: bool = False,
        extra_env: dict[str, str] | None = None,
    ) -> subprocess.CompletedProcess[str]:
        command = [
            str(POWERSHELL),
            "-NoLogo",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(self.repo / "dev" / RUNNER.name),
            "-CaseId",
            self.case_id,
            "-ExperimentId",
            self.experiment_id,
            "-Arm",
            arm,
            "-NoSkillHome",
            str(self.no_skill_home),
            "-WithSkillHome",
            str(self.with_skill_home),
            "-CodexCommand",
            str(self.fake_codex),
        ]
        if what_if:
            command.append("-WhatIf")
        environment = os.environ.copy()
        environment["FAKE_CODEX_CAPTURE"] = str(self.fake_capture)
        if extra_env:
            environment.update(extra_env)
        return subprocess.run(
            command,
            cwd=self.repo,
            env=environment,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )

    def captures(self) -> list[dict[str, object]]:
        if not self.fake_capture.exists():
            return []
        return [
            json.loads(line)
            for line in self.fake_capture.read_text(encoding="utf-8").splitlines()
        ]

    def test_fake_codex_runs_sequential_symmetric_pair_and_records_hashes(self) -> None:
        completed = self.run_runner()
        self.assertEqual(
            completed.returncode,
            0,
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}",
        )
        captures = self.captures()
        self.assertEqual(len(captures), 2)
        self.assertEqual(captures[0]["codex_home"], str(self.no_skill_home))
        self.assertEqual(captures[1]["codex_home"], str(self.with_skill_home))
        self.assertEqual(captures[0]["prompt_sha256"], captures[1]["prompt_sha256"])

        normalized: list[list[str]] = []
        for arm, capture in zip(("no-skill", "with-skill"), captures):
            arguments = capture["args"]
            self.assertEqual(arguments[:3], ["-a", "never", "exec"])
            output = str(self.output_path(arm))
            normalized.append([value.replace(output, "<ARM_OUTPUT>") for value in arguments])
        self.assertEqual(normalized[0], normalized[1])

        prompt_hash = sha256(self.prompt)
        profile_hash = sha256(
            self.no_skill_home / "benchmark-provider.config.toml"
        )
        for arm in ("no-skill", "with-skill"):
            record = self.read_json(self.record_path(arm))
            self.assertEqual(record["status"], "completed")
            for field in (
                "body_chinese_characters",
                "question_character_counts",
                "completion_blockers",
                "deviations",
                "audits",
            ):
                self.assertNotIn(field, record)
            self.assertEqual(
                record["artifact_paths"],
                [
                    f"outputs/training/{self.case_id}/{self.experiment_id}/{arm}-r1/paper.md"
                ],
            )
            output = self.output_path(arm)
            metadata = self.read_json(output / "run-metadata.json")
            self.assertEqual(metadata["status"], "completed")
            self.assertEqual(metadata["prompt_sha256"], prompt_hash)
            self.assertEqual(metadata["profile_sha256"], profile_hash)
            self.assertEqual(metadata["approval"], "never")
            self.assertEqual(metadata["runner_context_root"], str(self.repo))
            self.assertEqual(
                metadata["context_paths"],
                [self.prompt_rel, f"practice/{self.case_id}/input"],
            )
            self.assertEqual(
                metadata["context_tree_sha256"],
                self.read_json(self.record_path(arm))["context_tree_sha256"],
            )
            self.assertIn(
                "Reading additional input from stdin...",
                (output / "codex.log").read_text(encoding="utf-8-sig"),
            )
            serialized = json.dumps(metadata)
            for marker in SECRET_MARKERS:
                self.assertNotIn(marker, serialized)
                self.assertNotIn(
                    marker,
                    (output / "codex.log").read_text(encoding="utf-8-sig"),
                )

    def test_existing_output_refuses_pair_before_first_arm(self) -> None:
        self.output_path("with-skill").mkdir(parents=True)
        completed = self.run_runner()
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("Refusing to overwrite output directory", completed.stderr)
        self.assertEqual(self.captures(), [])
        self.assertEqual(self.read_json(self.record_path("no-skill"))["status"], "pending")

    def test_with_skill_only_requires_completed_no_skill_artifacts(self) -> None:
        completed = self.run_runner("with-skill")
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("blocked until no-skill is completed", completed.stderr)
        self.assertEqual(self.captures(), [])
        self.assertFalse(self.output_path("with-skill").exists())

    def test_arms_can_be_run_separately_in_required_order(self) -> None:
        no_skill = self.run_runner("no-skill")
        self.assertEqual(
            no_skill.returncode,
            0,
            f"stdout:\n{no_skill.stdout}\nstderr:\n{no_skill.stderr}",
        )
        self.assertEqual(len(self.captures()), 1)
        self.assertFalse(self.output_path("with-skill").exists())

        with_skill = self.run_runner("with-skill")
        self.assertEqual(
            with_skill.returncode,
            0,
            f"stdout:\n{with_skill.stdout}\nstderr:\n{with_skill.stderr}",
        )
        self.assertEqual(len(self.captures()), 2)
        self.assertEqual(self.read_json(self.record_path("no-skill"))["status"], "completed")
        self.assertEqual(self.read_json(self.record_path("with-skill"))["status"], "completed")

    def test_missing_no_skill_model_artifact_stops_pair(self) -> None:
        completed = self.run_runner(
            extra_env={"FAKE_CODEX_SKIP_ARTIFACT": "1"}
        )
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn("without writing any model artifact", completed.stderr)
        self.assertEqual(len(self.captures()), 1)
        self.assertEqual(self.read_json(self.record_path("no-skill"))["status"], "failed")
        self.assertEqual(self.read_json(self.record_path("with-skill"))["status"], "pending")
        self.assertFalse(self.output_path("with-skill").exists())

    def test_what_if_performs_preflight_without_writes_or_invocations(self) -> None:
        completed = self.run_runner(what_if=True)
        self.assertEqual(
            completed.returncode,
            0,
            f"stdout:\n{completed.stdout}\nstderr:\n{completed.stderr}",
        )
        self.assertEqual(self.captures(), [])
        self.assertFalse(self.output_path("no-skill").exists())
        self.assertFalse(self.output_path("with-skill").exists())
        self.assertEqual(self.read_json(self.record_path("no-skill"))["status"], "pending")
        self.assertEqual(self.read_json(self.record_path("with-skill"))["status"], "pending")

    def test_home_inventory_and_profile_hash_must_be_symmetric(self) -> None:
        forbidden = self.no_skill_home / "skills" / "write-cumcm-paper"
        forbidden.mkdir()
        (forbidden / "SKILL.md").write_text("forbidden\n", encoding="utf-8")
        inventory = self.run_runner(what_if=True)
        self.assertNotEqual(inventory.returncode, 0)
        self.assertIn("contains the target Skill", inventory.stderr)
        shutil.rmtree(forbidden)

        (self.no_skill_home / "auth.json").write_text(
            '{"fixture": true}\n', encoding="utf-8"
        )
        auth = self.run_runner(what_if=True)
        self.assertNotEqual(auth.returncode, 0)
        self.assertIn("home file presence differs: auth.json", auth.stderr)
        (self.no_skill_home / "auth.json").unlink()

        (self.with_skill_home / "benchmark-provider.config.toml").write_text(
            'model_provider = "different"\n', encoding="utf-8"
        )
        profile = self.run_runner(what_if=True)
        self.assertNotEqual(profile.returncode, 0)
        self.assertIn("provider profile files differ", profile.stderr)
        self.assertEqual(self.captures(), [])

        mismatched_profile = (
            'model_provider = "wrong-provider"\n'
            'model = "fixture-model"\n'
            'model_reasoning_effort = "medium"\n'
        )
        for home in (self.no_skill_home, self.with_skill_home):
            (home / "benchmark-provider.config.toml").write_text(
                mismatched_profile, encoding="utf-8"
            )
        identity = self.run_runner(what_if=True)
        self.assertNotEqual(identity.returncode, 0)
        self.assertIn("does not match the frozen environment", identity.stderr)

    def test_runner_contains_no_process_termination_command(self) -> None:
        source = RUNNER.read_text(encoding="utf-8")
        self.assertNotRegex(source, r"(?i)\b(?:stop-process|taskkill)\b")
        self.assertIn('"training\\no-skill"', source)
        self.assertIn('"training\\with-skill"', source)
        self.assertIn("CUMCM_TEST_HOME", source)
        self.assertIn("must not contain one another", source)


@unittest.skipUnless(POWERSHELL, "PowerShell is required for training-home setup")
class TrainingHomeSetupTests(unittest.TestCase):
    def test_creates_sibling_homes_and_only_installs_the_treatment_skill(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            dev = repo / "dev"
            skill = repo / "src" / "write-cumcm-paper"
            dev.mkdir(parents=True)
            skill.mkdir(parents=True)
            shutil.copy2(HOME_SETUP, dev / HOME_SETUP.name)
            (skill / "SKILL.md").write_text("fixture skill\n", encoding="utf-8")
            command = [
                str(POWERSHELL),
                "-NoLogo",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-File",
                str(dev / HOME_SETUP.name),
                "-TestHome",
                str(repo / "test-home"),
            ]
            first = subprocess.run(
                command, cwd=repo, check=False, capture_output=True, text=True
            )
            self.assertEqual(first.returncode, 0, first.stderr)
            second = subprocess.run(
                command, cwd=repo, check=False, capture_output=True, text=True
            )
            self.assertEqual(second.returncode, 0, second.stderr)
            no_skill = (
                repo
                / "test-home"
                / "training"
                / "no-skill"
                / "skills"
                / "write-cumcm-paper"
            )
            with_skill = (
                repo
                / "test-home"
                / "training"
                / "with-skill"
                / "skills"
                / "write-cumcm-paper"
            )
            self.assertFalse(no_skill.exists())
            self.assertEqual(
                (with_skill / "SKILL.md").read_text(encoding="utf-8-sig"),
                "fixture skill\n",
            )


if __name__ == "__main__":
    unittest.main()
