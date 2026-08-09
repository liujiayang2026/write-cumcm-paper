import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
DEV = ROOT / "dev"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TrainingInfrastructureTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.repo = Path(self.temporary.name)
        shutil.copytree(ROOT / "evals" / "schemas", self.repo / "evals" / "schemas")
        shutil.copytree(ROOT / "evals" / "templates", self.repo / "evals" / "templates")
        shutil.copytree(ROOT / "evals" / "rubrics", self.repo / "evals" / "rubrics")
        skill = self.repo / "src" / "write-cumcm-paper"
        skill.mkdir(parents=True)
        (skill / "SKILL.md").write_text(
            "---\nname: write-cumcm-paper\ndescription: test\n---\n",
            encoding="utf-8",
        )
        (self.repo / ".gitignore").write_text(
            "/practice/\n/outputs/\n", encoding="utf-8"
        )
        self.run_command("git", "init")
        self.run_command("git", "config", "user.email", "tests@example.invalid")
        self.run_command("git", "config", "user.name", "Training Tests")
        self.run_command("git", "add", ".")
        self.run_command("git", "-c", "commit.gpgsign=false", "commit", "-m", "fixture")

    def tearDown(self):
        self.temporary.cleanup()

    def run_command(self, *command: str, check: bool = True) -> subprocess.CompletedProcess[str]:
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

    def run_script(self, name: str, *arguments: str, check: bool = True):
        return self.run_command(
            sys.executable,
            str(DEV / name),
            *arguments,
            "--repo-root",
            str(self.repo),
            check=check,
        )

    def initialize(
        self,
        case_id: str = "case-one",
        split: str = "train",
        problem_types: tuple[str, ...] = (
            "optimization-scheduling",
            "time-series-forecasting",
        ),
    ) -> None:
        arguments = [
            case_id,
            "--title",
            f"Title for {case_id}",
            "--split",
            split,
        ]
        for problem_type in problem_types:
            arguments.extend(("--problem-type", problem_type))
        self.run_script("init_training_case.py", *arguments)
        manifest_rel = f"evals/benchmarks/{case_id}/manifest.json"
        manifest = self.load(manifest_rel)
        manifest["competition"] = {"year": 2022, "problem": "C"}
        manifest["questions"] = [
            {
                "id": "q1",
                "requirement": "Answer the first modeling question.",
                "answer_form": "A reasoned result with supporting evidence.",
            },
            {
                "id": "q2",
                "requirement": "Answer the second modeling question.",
                "answer_form": "A validated model and interpretation.",
            },
        ]
        self.dump(manifest_rel, manifest)
        material = self.repo / "practice" / case_id / "input" / "problem" / "problem.txt"
        material.write_text("complete problem\n", encoding="utf-8")

    def freeze(
        self,
        case_id: str = "case-one",
        experiment_id: str = "trial-one",
        repetitions: int = 1,
    ) -> None:
        self.run_script(
            "freeze_training_run.py",
            case_id,
            experiment_id,
            "--model",
            "test-model",
            "--provider",
            "test-provider",
            "--reasoning",
            "medium",
            "--repetitions",
            str(repetitions),
        )

    def load(self, relative: str):
        return json.loads(self.repo.joinpath(*PurePosixPath(relative).parts).read_text(encoding="utf-8"))

    def dump(self, relative: str, data: dict) -> None:
        self.repo.joinpath(*PurePosixPath(relative).parts).write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )

    def test_repository_schemas_rubric_and_ignore_contracts(self):
        schemas = sorted((ROOT / "evals" / "schemas").glob("*.schema.json"))
        self.assertEqual(len(schemas), 7)
        for path in schemas:
            schema = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")
            self.assertFalse(schema["additionalProperties"])
        case_schema = json.loads(
            (ROOT / "evals" / "schemas" / "training-case.schema.json").read_text(
                encoding="utf-8"
            )
        )
        required_types = {
            "optimization-scheduling",
            "physics-mechanism",
            "time-series-forecasting",
            "multi-criteria-decision",
            "graph-network-routing",
            "classification-clustering",
            "multi-objective-optimization",
            "data-analysis-statistics",
        }
        self.assertEqual(
            set(case_schema["$defs"]["problemType"]["enum"]), required_types
        )

        rubric = json.loads(
            (ROOT / "evals" / "rubrics" / "cross-case-v1.json").read_text(
                encoding="utf-8"
            )
        )
        ids = [item["id"] for item in rubric["hard_failures"] + rubric["checks"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(sum(item["points"] for item in rubric["checks"]), 100)
        ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
        self.assertIn("/practice/", ignored)
        self.assertIn("/outputs/", ignored)

    def test_initializes_train_case_without_absolute_paths_or_overwrite(self):
        completed = self.run_script(
            "init_training_case.py",
            "hybrid-case",
            "--title",
            "Hybrid case",
            "--problem-type",
            "optimization-scheduling",
            "--problem-type",
            "time-series-forecasting",
        )
        manifest = self.load("evals/benchmarks/hybrid-case/manifest.json")
        serialized = json.dumps(manifest, ensure_ascii=False)
        self.assertNotRegex(serialized, r"(?i)[a-z]:[\\/]")
        self.assertEqual(
            manifest["problem_types"],
            ["optimization-scheduling", "time-series-forecasting"],
        )
        self.assertEqual(manifest["source_group"], "hybrid-case")
        self.assertEqual(manifest["minimum_body_chinese_characters"], 0)
        self.assertEqual(manifest["competition"], {"year": None, "problem": None})
        self.assertEqual([item["id"] for item in manifest["questions"]], ["q1"])
        self.assertFalse(manifest["distribution"]["copyrighted_material_committed"])
        self.assertEqual(
            manifest["rubric_path"], "evals/benchmarks/hybrid-case/rubric.json"
        )
        self.assertIn(manifest["rubric_path"], manifest["grader_only_paths"])
        self.assertNotIn(str(self.repo), completed.stdout)
        for directory in ("problem", "data", "notes", "code", "results", "figures", "references"):
            self.assertTrue(
                (self.repo / "practice" / "hybrid-case" / "input" / directory).is_dir()
            )
        repeated = self.run_script(
            "init_training_case.py",
            "hybrid-case",
            "--title",
            "Hybrid case",
            "--problem-type",
            "optimization-scheduling",
            check=False,
        )
        self.assertEqual(repeated.returncode, 2)
        self.assertIn("Refusing to overwrite", repeated.stdout)
        invalid_type = self.run_script(
            "init_training_case.py",
            "bad-type",
            "--title",
            "Bad type",
            "--problem-type",
            "free-form-type",
            check=False,
        )
        self.assertEqual(invalid_type.returncode, 2)
        self.assertIn("invalid choice", invalid_type.stderr)
        validated = self.run_script("validate_training_records.py")
        self.assertIn("Training records valid", validated.stdout)

    def test_holdout_grader_material_is_created_only_under_ignored_root(self):
        self.initialize("sealed-case", "holdout")
        manifest = self.load("evals/benchmarks/sealed-case/manifest.json")
        expected = "practice/sealed-case/grader-only/rubric.json"
        self.assertEqual(manifest["rubric_path"], expected)
        self.assertTrue(self.repo.joinpath(*PurePosixPath(expected).parts).is_file())
        self.assertFalse((self.repo / "evals" / "benchmarks" / "sealed-case" / "rubric.json").exists())
        validated = self.run_script("validate_training_records.py")
        self.assertIn("Training records valid", validated.stdout)

    def test_source_group_cannot_cross_train_validation_or_holdout(self):
        self.initialize("source-train", "train")
        self.initialize("source-validation", "validation")
        validation_rel = "evals/benchmarks/source-validation/manifest.json"
        validation = self.load(validation_rel)
        validation["source_group"] = "source-train"
        self.dump(validation_rel, validation)

        completed = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn(
            "source_group 'source-train' crosses data splits", completed.stdout
        )

    def test_freeze_rejects_schema_valid_manifest_placeholders(self):
        self.run_script(
            "init_training_case.py",
            "draft-case",
            "--title",
            "Draft case",
            "--problem-type",
            "data-analysis-statistics",
        )
        material = self.repo / "practice" / "draft-case" / "input" / "problem" / "problem.txt"
        material.write_text("complete problem\n", encoding="utf-8")
        completed = self.run_script(
            "freeze_training_run.py",
            "draft-case",
            "trial-one",
            "--model",
            "test-model",
            "--provider",
            "test-provider",
            check=False,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("Fill competition.year", completed.stdout)
        self.assertFalse((self.repo / "evals" / "records").exists())

    def test_freeze_creates_content_addressed_symmetric_pair(self):
        self.initialize()
        self.freeze()
        base = "evals/records/case-one/trial-one"
        frozen = self.load(f"{base}/freeze.json")
        left = self.load(f"{base}/runs/no-skill-r1.json")
        right = self.load(f"{base}/runs/with-skill-r1.json")
        self.assertEqual(frozen["protocol"]["repetitions"], 1)
        self.assertEqual(left["environment"], right["environment"])
        self.assertEqual(left["context_paths"], right["context_paths"])
        self.assertEqual(left["freeze_sha256"], right["freeze_sha256"])
        self.assertIsNone(left["skill_tree_sha256"])
        self.assertEqual(
            right["skill_tree_sha256"], frozen["skill_snapshot"]["tree_sha256"]
        )
        self.assertEqual(left["freeze_sha256"], sha256(self.repo / base / "freeze.json"))
        validated = self.run_script("validate_training_records.py", "--check-materials")
        self.assertIn("1 experiment(s)", validated.stdout)

    def test_freeze_rejects_credential_like_material(self):
        self.initialize()
        secret = self.repo / "practice" / "case-one" / "input" / "data" / "auth.json"
        secret.write_text('{"token":"do-not-copy"}', encoding="utf-8")
        completed = self.run_script(
            "freeze_training_run.py",
            "case-one",
            "trial-one",
            "--model",
            "test-model",
            "--provider",
            "test-provider",
            check=False,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("Credential-like file cannot be frozen", completed.stdout)
        self.assertFalse((self.repo / "evals" / "records").exists())

    def test_historical_freeze_remains_valid_after_committed_skill_iteration(self):
        retired = self.repo / "src" / "write-cumcm-paper" / "references" / "retired.md"
        retired.parent.mkdir(parents=True)
        retired.write_text("Old lesson.\n", encoding="utf-8")
        self.run_command("git", "add", "src/write-cumcm-paper/references/retired.md")
        self.run_command(
            "git",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "add old lesson",
        )
        self.initialize()
        self.freeze()
        skill = self.repo / "src" / "write-cumcm-paper" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "\nNew lesson.\n", encoding="utf-8")
        retired.unlink()
        self.run_command("git", "add", "--all", "src/write-cumcm-paper")
        self.run_command(
            "git",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "iterate skill",
        )
        validated = self.run_script("validate_training_records.py", "--check-materials")
        self.assertIn("Training records valid", validated.stdout)

    def test_freeze_rejects_uncommitted_skill_iteration(self):
        self.initialize()
        skill = self.repo / "src" / "write-cumcm-paper" / "SKILL.md"
        skill.write_text(skill.read_text(encoding="utf-8") + "\nDirty lesson.\n", encoding="utf-8")
        completed = self.run_script(
            "freeze_training_run.py",
            "case-one",
            "trial-one",
            "--model",
            "test-model",
            "--provider",
            "test-provider",
            check=False,
        )
        self.assertEqual(completed.returncode, 2)
        self.assertIn("Commit all Skill changes", completed.stdout)

    def test_validator_detects_hash_drift_and_arm_asymmetry(self):
        self.initialize()
        self.freeze()
        material = self.repo / "practice" / "case-one" / "input" / "problem" / "problem.txt"
        material.write_text("changed after freeze\n", encoding="utf-8")
        drift = self.run_script("validate_training_records.py", "--check-materials", check=False)
        self.assertEqual(drift.returncode, 1)
        self.assertIn("hash or size drifted", drift.stdout)

        material.write_text("complete problem\n", encoding="utf-8")
        right_path = "evals/records/case-one/trial-one/runs/with-skill-r1.json"
        right = self.load(right_path)
        right["environment"]["reasoning"] = "high"
        self.dump(right_path, right)
        asymmetric = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(asymmetric.returncode, 1)
        self.assertIn("shared frozen environment", asymmetric.stdout)
        self.assertIn("paired arms differ in symmetry field", asymmetric.stdout)

    def test_validator_detects_grader_leakage_and_invalid_rubric(self):
        self.initialize()
        self.freeze()
        right_path = "evals/records/case-one/trial-one/runs/with-skill-r1.json"
        right = self.load(right_path)
        right["context_paths"].append("evals/benchmarks/case-one/rubric.json")
        self.dump(right_path, right)
        rubric_path = "evals/benchmarks/case-one/rubric.json"
        rubric = self.load(rubric_path)
        rubric["checks"][1]["id"] = rubric["checks"][0]["id"]
        rubric["checks"][0]["points"] += 1
        self.dump(rubric_path, rubric)
        completed = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("grader-only path leaked", completed.stdout)
        self.assertIn("rubric ids must be globally unique", completed.stdout)
        self.assertIn("do not equal total_points", completed.stdout)

    def test_completed_run_requires_counts_blockers_deviations_and_five_audits(self):
        self.initialize()
        self.freeze()
        run_rel = "evals/records/case-one/trial-one/runs/no-skill-r1.json"
        run = self.load(run_rel)
        run["status"] = "completed"
        run["started_at"] = "2026-08-03T12:00:00Z"
        run["finished_at"] = "2026-08-03T12:30:00Z"
        run["artifact_paths"] = [f"{run['output_path']}/paper.md"]
        self.dump(run_rel, run)
        completed = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("completed run is missing completion evidence", completed.stdout)
        self.assertIn("body_chinese_characters", completed.stdout)
        self.assertIn("question_character_counts", completed.stdout)

    def test_below_threshold_run_is_valid_only_when_recorded_as_a_failure(self):
        self.initialize()
        manifest_rel = "evals/benchmarks/case-one/manifest.json"
        manifest = self.load(manifest_rel)
        manifest["minimum_body_chinese_characters"] = 6000
        self.dump(manifest_rel, manifest)
        self.freeze()
        self.score_pair("case-one", "trial-one", (50, 60))
        run_rel = "evals/records/case-one/trial-one/runs/no-skill-r1.json"
        run = self.load(run_rel)
        run["body_chinese_characters"] = 5000
        run["question_character_counts"] = {"q1": 2000, "q2": 2000}
        self.dump(run_rel, run)

        invalid = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("below-threshold paper must record a completion blocker", invalid.stdout)
        self.assertIn("cannot pass content or completion audit", invalid.stdout)

        run["completion_blockers"] = ["Paper is shorter than the frozen gate."]
        run["audits"]["content"] = "fail"
        run["audits"]["completion"] = "fail"
        self.dump(run_rel, run)
        valid = self.run_script("validate_training_records.py")
        self.assertIn("Training records valid", valid.stdout)

    def test_validator_checks_question_counts_blind_comparison_and_failure_links(self):
        self.initialize()
        self.freeze()
        self.score_pair("case-one", "trial-one", (50, 60))
        no_skill_run = "evals/records/case-one/trial-one/runs/no-skill-r1.json"
        self.create_failure("F-0001", "case-one", "trial-one", [no_skill_run])
        no_skill_score = (
            "evals/records/case-one/trial-one/scorecards/no-skill-r1.json"
        )
        scorecard = self.load(no_skill_score)
        scorecard["failure_ids"] = ["F-0001"]
        self.dump(no_skill_score, scorecard)
        validated = self.run_script("validate_training_records.py")
        self.assertIn("Training records valid", validated.stdout)

        run = self.load(no_skill_run)
        run["question_character_counts"].pop("q2")
        self.dump(no_skill_run, run)
        with_skill_score = (
            "evals/records/case-one/trial-one/scorecards/with-skill-r1.json"
        )
        scorecard = self.load(with_skill_score)
        scorecard["blind_grading"] = False
        scorecard["cross_case_score"] = None
        scorecard["failure_ids"] = ["F-9999"]
        self.dump(with_skill_score, scorecard)
        completed = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("must match every manifest question exactly", completed.stdout)
        self.assertIn("must use blind grading", completed.stdout)
        self.assertIn("require cross_case_score", completed.stdout)
        self.assertIn("unknown failure", completed.stdout)

    def test_freeze_binds_runtime_bytes_and_git_blob_bytes_separately(self):
        attributes = self.repo / ".gitattributes"
        attributes.write_text("*.md text eol=lf\n", encoding="utf-8")
        self.run_command("git", "add", ".gitattributes")
        self.run_command(
            "git",
            "-c",
            "commit.gpgsign=false",
            "commit",
            "-m",
            "add text attributes",
        )
        skill_path = self.repo / "src" / "write-cumcm-paper" / "SKILL.md"
        normalized = skill_path.read_bytes().replace(b"\r\n", b"\n")
        skill_path.write_bytes(normalized.replace(b"\n", b"\r\n"))
        clean = self.run_command(
            "git", "status", "--porcelain=v1", "--", "src/write-cumcm-paper"
        )
        self.assertEqual(clean.stdout.strip(), "")

        self.initialize()
        self.freeze()
        frozen = self.load("evals/records/case-one/trial-one/freeze.json")
        entry = next(
            item
            for item in frozen["skill_snapshot"]["files"]
            if item["path"] == "src/write-cumcm-paper/SKILL.md"
        )
        blob = subprocess.run(
            ["git", "show", f"{frozen['skill_snapshot']['git_commit']}:{entry['path']}"],
            cwd=self.repo,
            check=True,
            capture_output=True,
        ).stdout
        self.assertEqual(entry["sha256"], sha256(skill_path))
        self.assertEqual(entry["size"], skill_path.stat().st_size)
        self.assertEqual(entry["git_blob_sha256"], hashlib.sha256(blob).hexdigest())
        self.assertEqual(entry["git_blob_size"], len(blob))
        self.assertNotEqual(entry["sha256"], entry["git_blob_sha256"])
        validated = self.run_script("validate_training_records.py")
        self.assertIn("Training records valid", validated.stdout)

    def test_failure_lifecycle_requires_resolution_and_retest_evidence(self):
        self.initialize()
        self.freeze()
        run_rel = "evals/records/case-one/trial-one/runs/no-skill-r1.json"
        failure_rel = self.create_failure(
            "F-0001", "case-one", "trial-one", [run_rel], status="verified"
        )
        failure = self.load(failure_rel)
        failure["skill_change_decision"] = "implemented"
        self.dump(failure_rel, failure)
        completed = self.run_script("validate_training_records.py", check=False)
        self.assertEqual(completed.returncode, 1)
        self.assertIn("verified failure must include resolution_evidence", completed.stdout)
        self.assertIn("must include at least one retest run", completed.stdout)
        self.assertIn("implemented Skill change must list fix_commits", completed.stdout)

    def score_pair(
        self,
        case_id: str,
        experiment_id: str,
        scores: tuple[int, int],
        *,
        repetition: int = 1,
        hard_arms: set[str] | None = None,
        audit_overrides: dict[str, dict[str, str]] | None = None,
        failure_ids: dict[str, list[str]] | None = None,
    ) -> None:
        manifest = self.load(f"evals/benchmarks/{case_id}/manifest.json")
        rubric_rel = manifest["rubric_path"]
        rubric = self.load(rubric_rel)
        cross_rubric_rel = "evals/rubrics/cross-case-v1.json"
        cross_rubric = self.load(cross_rubric_rel)
        hard_arms = hard_arms or set()
        audit_overrides = audit_overrides or {}
        failure_ids = failure_ids or {}
        for arm, score in zip(("no-skill", "with-skill"), scores):
            run_rel = (
                f"evals/records/{case_id}/{experiment_id}/runs/"
                f"{arm}-r{repetition}.json"
            )
            run = self.load(run_rel)
            run["status"] = "completed"
            run["started_at"] = "2026-08-03T12:00:00Z"
            run["finished_at"] = "2026-08-03T12:30:00Z"
            run["artifact_paths"] = [f"{run['output_path']}/paper.md"]
            run["body_chinese_characters"] = 16000
            run["question_character_counts"] = {
                item["id"]: 6000 for item in manifest["questions"]
            }
            run["completion_blockers"] = []
            run["deviations"] = []
            audits = {
                "content": "pass",
                "format": "pass",
                "completion": "pass",
                "visual": "pass",
                "reproducibility": "pass",
            }
            audits.update(audit_overrides.get(arm, {}))
            run["audits"] = audits
            run["audit_evidence"] = {
                field: (None if status == "na" else f"{run['output_path']}/paper.md")
                for field, status in audits.items()
            }
            self.dump(run_rel, run)

            remaining = score
            checks = []
            for item in rubric["checks"]:
                awarded = min(item["points"], remaining)
                remaining -= awarded
                checks.append(
                    {
                        "id": item["id"],
                        "awarded_points": awarded,
                        "max_points": item["points"],
                        "evidence_paths": [f"{run['output_path']}/paper.md"],
                        "rationale": "Fixture score with inspectable evidence.",
                    }
                )
            self.assertEqual(remaining, 0)
            hard = []
            for index, item in enumerate(rubric["hard_failures"]):
                triggered = arm in hard_arms and index == 0
                hard.append(
                    {
                        "id": item["id"],
                        "triggered": triggered,
                        "evidence_paths": (
                            [f"{run['output_path']}/paper.md"] if triggered else []
                        ),
                        "rationale": (
                            "Triggered in fixture."
                            if triggered
                            else "Not triggered in fixture."
                        ),
                    }
                )
            final_score = 0 if arm in hard_arms else score
            scorecard = {
                "schema_version": 1,
                "case_id": case_id,
                "experiment_id": experiment_id,
                "split": manifest["split"],
                "arm": arm,
                "repetition": repetition,
                "run_record_path": run_rel,
                "rubric_id": rubric["id"],
                "rubric_sha256": sha256(self.repo.joinpath(*PurePosixPath(rubric_rel).parts)),
                "grader": "fixture-grader",
                "graded_at": "2026-08-03T13:00:00Z",
                "checks": checks,
                "hard_failures": hard,
                "raw_total": score,
                "final_score": final_score,
                "valid_for_comparison": True,
                "blind_grading": True,
                "cross_case_rubric_id": cross_rubric["id"],
                "cross_case_rubric_sha256": sha256(
                    self.repo.joinpath(*PurePosixPath(cross_rubric_rel).parts)
                ),
                "cross_case_score": final_score,
                "cross_case_evidence_paths": [f"{run['output_path']}/paper.md"],
                "cross_case_rationale": (
                    "Blind cross-case fixture grade with inspectable evidence."
                ),
                "failure_ids": failure_ids.get(arm, []),
            }
            score_rel = (
                f"evals/records/{case_id}/{experiment_id}/scorecards/"
                f"{arm}-r{repetition}.json"
            )
            score_path = self.repo.joinpath(*PurePosixPath(score_rel).parts)
            score_path.parent.mkdir(parents=True, exist_ok=True)
            score_path.write_text(
                json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

    def create_failure(
        self,
        failure_id: str,
        case_id: str,
        experiment_id: str,
        run_record_paths: list[str],
        *,
        severity: str = "high",
        status: str = "open",
    ) -> str:
        manifest = self.load(f"evals/benchmarks/{case_id}/manifest.json")
        first_run = self.load(run_record_paths[0])
        data = {
            "schema_version": 1,
            "id": failure_id,
            "case_id": case_id,
            "experiment_id": experiment_id,
            "split": manifest["split"],
            "run_record_paths": run_record_paths,
            "category": "verification",
            "severity": severity,
            "symptom": "A repeatable verification gap was observed.",
            "evidence_paths": [f"{first_run['output_path']}/paper.md"],
            "also_observed_in": [],
            "affected_claims": ["The reported result is reproducible."],
            "root_cause_status": "hypothesis",
            "root_cause": "The verification step is incomplete.",
            "generalization_scope": "cross-case",
            "paper_specific_fix": None,
            "reusable_change": "Strengthen reusable verification guidance.",
            "skill_change_decision": "planned",
            "fix_commits": [],
            "regression_tests": [],
            "retest_runs": [],
            "resolution_evidence": [],
            "status": status,
            "discovered_at": "2026-08-03T14:00:00Z",
        }
        relative = f"evals/failures/{failure_id}.json"
        path = self.repo.joinpath(*PurePosixPath(relative).parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return relative

    def test_summary_groups_full_metrics_and_completely_excludes_holdout(self):
        self.initialize("learn-case", "train")
        self.freeze("learn-case", "trial-one", repetitions=2)
        self.score_pair(
            "learn-case",
            "trial-one",
            (40, 70),
            repetition=1,
            failure_ids={"no-skill": ["F-0001"]},
        )
        self.score_pair(
            "learn-case",
            "trial-one",
            (60, 70),
            repetition=2,
            hard_arms={"no-skill"},
            failure_ids={"no-skill": ["F-0002"]},
            audit_overrides={
                "no-skill": {"content": "fail", "visual": "na"}
            },
        )
        train_run = "evals/records/learn-case/trial-one/runs/no-skill-r1.json"
        self.create_failure("F-0001", "learn-case", "trial-one", [train_run])
        hard_run = "evals/records/learn-case/trial-one/runs/no-skill-r2.json"
        self.create_failure(
            "F-0002",
            "learn-case",
            "trial-one",
            [hard_run],
            severity="low",
            status="wont-fix",
        )

        self.initialize(
            "tune-case", "validation", ("classification-clustering",)
        )
        self.freeze("tune-case", "trial-validation")
        self.score_pair("tune-case", "trial-validation", (30, 35))
        self.initialize(
            "sealed-case", "holdout", ("multi-criteria-decision",)
        )
        self.freeze("sealed-case", "trial-two")
        self.score_pair("sealed-case", "trial-two", (99, 100))
        holdout_run = "evals/records/sealed-case/trial-two/runs/no-skill-r1.json"
        self.create_failure("F-9999", "sealed-case", "trial-two", [holdout_run])
        malformed_holdout = (
            self.repo
            / "evals"
            / "records"
            / "sealed-case"
            / "trial-two"
            / "scorecards"
            / "with-skill-r1.json"
        )
        malformed_holdout.write_text("{not valid json", encoding="utf-8")

        completed = self.run_script("summarize_training.py")
        self.assertIn("leak-safe", completed.stdout)
        summary = self.load("evals/training-summary.json")
        self.assertTrue(summary["holdout_excluded"])
        train = summary["splits"]["train"]
        self.assertEqual(train["case_count"], 1)
        self.assertEqual(train["frozen_experiments"], 1)
        self.assertEqual(train["expected_paired_repetitions"], 2)
        self.assertEqual(train["terminal_runs"], 4)
        self.assertEqual(train["failed_runs"], 0)
        self.assertEqual(train["run_failure_rate"], 0)
        self.assertEqual(train["completed_pair_rate"], 1)
        self.assertEqual(train["valid_scored_pair_rate"], 1)
        self.assertEqual(train["paired_experiments"], 1)
        self.assertEqual(train["paired_repetitions"], 2)
        self.assertEqual(train["scored_runs"], 4)
        self.assertEqual(train["mean_no_skill"], 20)
        self.assertEqual(train["median_no_skill"], 20)
        self.assertEqual(train["min_no_skill"], 0)
        self.assertEqual(train["mean_with_skill"], 70)
        self.assertEqual(train["median_with_skill"], 70)
        self.assertEqual(train["min_with_skill"], 70)
        self.assertEqual(train["mean_delta"], 50)
        self.assertEqual(train["median_delta"], 50)
        self.assertEqual(train["min_delta"], 30)
        self.assertEqual(train["hard_failure_rate"], 0.25)
        self.assertEqual(train["audit_pass_rates"]["content"], 0.75)
        self.assertEqual(train["audit_pass_rates"]["visual"], 1.0)
        self.assertEqual(train["delta_variance"], 400)
        self.assertEqual(train["unclosed_high_critical_failures"], ["F-0001"])
        validation = summary["splits"]["validation"]
        self.assertEqual(validation["paired_repetitions"], 1)
        self.assertEqual(validation["mean_no_skill"], 30)
        self.assertEqual(validation["mean_with_skill"], 35)
        self.assertEqual(validation["mean_delta"], 5)
        self.assertIsNone(validation["delta_variance"])
        by_type = summary["problem_types"]["optimization-scheduling"]
        self.assertEqual(by_type["case_count"], 1)
        self.assertEqual(by_type["paired_repetitions"], 2)
        train_by_type = summary["problem_types_by_split"]["train"][
            "optimization-scheduling"
        ]
        self.assertEqual(train_by_type["paired_repetitions"], 2)
        self.assertNotIn(
            "optimization-scheduling",
            summary["problem_types_by_split"]["validation"],
        )
        self.assertEqual(summary["open_failures"], ["F-0001"])
        self.assertEqual(summary["unclosed_high_critical_failures"], ["F-0001"])
        serialized = json.dumps(summary)
        self.assertNotIn("sealed-case", serialized)
        self.assertNotIn("multi-criteria-decision", serialized)
        self.assertNotIn("F-9999", serialized)
        self.assertNotIn("99", serialized)
        self.assertNotIn("100", serialized)

    def test_summary_reports_failed_runs_instead_of_silently_dropping_them(self):
        self.initialize("failed-case", "train", ("physics-mechanism",))
        self.freeze("failed-case", "trial-failed")
        run_rel = (
            "evals/records/failed-case/trial-failed/runs/no-skill-r1.json"
        )
        run = self.load(run_rel)
        run.update(
            {
                "status": "failed",
                "started_at": "2026-08-03T12:00:00Z",
                "finished_at": "2026-08-03T12:01:00Z",
                "artifact_paths": [],
            }
        )
        self.dump(run_rel, run)

        self.run_script("summarize_training.py")
        train = self.load("evals/training-summary.json")["splits"]["train"]
        self.assertEqual(train["expected_paired_repetitions"], 1)
        self.assertEqual(train["terminal_runs"], 1)
        self.assertEqual(train["failed_runs"], 1)
        self.assertEqual(train["run_failure_rate"], 1)
        self.assertEqual(train["completed_pair_rate"], 0)
        self.assertEqual(train["valid_scored_pair_rate"], 0)
        self.assertEqual(train["paired_repetitions"], 0)


if __name__ == "__main__":
    unittest.main()
