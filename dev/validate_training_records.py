#!/usr/bin/env python3
"""Validate training cases, frozen pairs, scorecards, and failure records."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
from collections import Counter, defaultdict
from pathlib import Path, PurePosixPath
from typing import Any, Iterable

try:
    import jsonschema
except ImportError:  # Semantic checks remain available on a standard Python install.
    jsonschema = None


SCHEMA_FILES = {
    "case": "training-case.schema.json",
    "rubric": "training-rubric.schema.json",
    "freeze": "training-freeze.schema.json",
    "run": "training-run-record.schema.json",
    "scorecard": "training-scorecard.schema.json",
    "failure": "training-failure.schema.json",
    "summary": "training-summary.schema.json",
}
WINDOWS_ABSOLUTE_RE = re.compile(r"(?i)(?:^|[\s\"'])([a-z]:[\\/])")
SECRET_VALUE_RE = re.compile(
    r"(?i)(?:\bsk-[a-z0-9_-]{12,}|\bbearer\s+[a-z0-9._~-]{12,}|"
    r"(?:api[_-]?key|password|secret|token)\s*[:=]\s*[^\s,]{8,})"
)
SECRET_NAMES = {
    ".env",
    "auth.json",
    "credentials.json",
    "id-rsa",
    "id_rsa",
    "id-ed25519",
    "id_ed25519",
}
PROBLEM_TYPES = {
    "optimization-scheduling",
    "physics-mechanism",
    "time-series-forecasting",
    "multi-criteria-decision",
    "graph-network-routing",
    "classification-clustering",
    "multi-objective-optimization",
    "data-analysis-statistics",
}
AUDIT_FIELDS = ("content", "format", "completion", "visual", "reproducibility")
AUDIT_STATUSES = {"pass", "fail", "na"}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def tree_sha256(entries: list[dict[str, object]]) -> str:
    encoded = json.dumps(
        entries, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def is_safe_relative(value: object) -> bool:
    if not isinstance(value, str) or not value or "\\" in value:
        return False
    path = PurePosixPath(value)
    return (
        not path.is_absolute()
        and not re.match(r"^[A-Za-z]:", value)
        and ".." not in path.parts
        and "\x00" not in value
    )


def is_within(child: str, parent: str) -> bool:
    child_parts = PurePosixPath(child).parts
    parent_parts = PurePosixPath(parent).parts
    return len(child_parts) >= len(parent_parts) and child_parts[: len(parent_parts)] == parent_parts


def overlaps(left: str, right: str) -> bool:
    return is_within(left, right) or is_within(right, left)


def looks_secret_path(value: str) -> bool:
    parts = [part.lower() for part in PurePosixPath(value).parts]
    name = parts[-1] if parts else ""
    return (
        name in SECRET_NAMES
        or name.startswith(".env.")
        or name.startswith("secret.")
        or "api-key" in name
        or "api_key" in name
        or "private-key" in name
        or "private_key" in name
    )


def iter_strings(value: object, location: str = "$") -> Iterable[tuple[str, str]]:
    if isinstance(value, str):
        yield location, value
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from iter_strings(item, f"{location}[{index}]")
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from iter_strings(item, f"{location}.{key}")


class TrainingValidator:
    def __init__(
        self,
        root: Path,
        *,
        strict_materials: bool = False,
        include_splits: set[str] | None = None,
        validate_existing_summary: bool = True,
    ) -> None:
        self.root = root.resolve()
        self.strict_materials = strict_materials
        self.include_splits = include_splits
        self.validate_existing_summary = validate_existing_summary
        self.errors: list[str] = []
        self.warnings: list[str] = []
        self.schemas: dict[str, dict[str, object]] = {}
        self.cases: dict[str, tuple[Path, dict[str, object]]] = {}
        self.rubrics: dict[str, tuple[Path, dict[str, object]]] = {}
        self.freezes: dict[tuple[str, str], tuple[Path, dict[str, object]]] = {}
        self.runs: dict[tuple[str, str, str, int], tuple[Path, dict[str, object]]] = {}
        self.scorecards: dict[tuple[str, str, str, int], tuple[Path, dict[str, object]]] = {}
        self.failures: dict[str, tuple[Path, dict[str, object]]] = {}
        self.excluded_case_ids: set[str] = set()

    def display(self, path: Path) -> str:
        try:
            return path.resolve().relative_to(self.root).as_posix()
        except ValueError:
            return path.name

    def error(self, path: Path, message: str) -> None:
        self.errors.append(f"{self.display(path)}: {message}")

    def excluded_record_path(self, path: Path) -> bool:
        try:
            parts = path.relative_to(self.root).parts
        except ValueError:
            return False
        return (
            len(parts) >= 3
            and parts[:2] == ("evals", "records")
            and parts[2] in self.excluded_case_ids
        )

    def load_json(self, path: Path) -> dict[str, object] | None:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            self.error(path, f"cannot read JSON ({exc.__class__.__name__})")
            return None
        if not isinstance(data, dict):
            self.error(path, "top-level JSON value must be an object")
            return None
        return data

    def schema_check(self, kind: str, path: Path, data: dict[str, object]) -> None:
        if jsonschema is None:
            return
        schema = self.schemas[kind]
        validator = jsonschema.Draft202012Validator(
            schema, format_checker=jsonschema.FormatChecker()
        )
        for issue in sorted(validator.iter_errors(data), key=lambda item: list(item.path)):
            location = "$" + "".join(f"[{part!r}]" for part in issue.path)
            self.error(path, f"schema {location}: {issue.message}")

    def check_no_leaks(self, path: Path, data: dict[str, object]) -> None:
        for location, value in iter_strings(data):
            if WINDOWS_ABSOLUTE_RE.search(value):
                self.error(path, f"local absolute path leaked at {location}")
            if SECRET_VALUE_RE.search(value):
                self.error(path, f"credential-like value leaked at {location}")

    def validate_schemas(self) -> None:
        schema_root = self.root / "evals" / "schemas"
        for kind, filename in SCHEMA_FILES.items():
            path = schema_root / filename
            data = self.load_json(path)
            if data is None:
                continue
            self.schemas[kind] = data
            if jsonschema is not None:
                try:
                    jsonschema.Draft202012Validator.check_schema(data)
                except jsonschema.SchemaError as exc:
                    self.error(path, f"invalid JSON Schema: {exc.message}")
        missing = sorted(set(SCHEMA_FILES) - set(self.schemas))
        if missing:
            self.errors.append("Missing schemas: " + ", ".join(missing))

    def load_cases(self) -> None:
        benchmark_root = self.root / "evals" / "benchmarks"
        source_group_splits: dict[str, set[str]] = defaultdict(set)
        source_group_paths: dict[str, list[Path]] = defaultdict(list)
        for path in sorted(benchmark_root.glob("*/manifest.json")):
            data = self.load_json(path)
            if data is None or "runner_context" not in data:
                continue  # Legacy frozen benchmarks use their own manifest contract.
            if self.include_splits is not None and data.get("split") not in self.include_splits:
                case_id = data.get("id")
                if isinstance(case_id, str):
                    self.excluded_case_ids.add(case_id)
                continue
            self.schema_check("case", path, data)
            self.check_no_leaks(path, data)
            case_id = data.get("id")
            if not isinstance(case_id, str):
                continue
            if case_id in self.cases:
                self.error(path, f"duplicate case id: {case_id}")
            self.cases[case_id] = (path, data)
            if path.parent.name != case_id:
                self.error(path, "case id must match the benchmark directory")
            source_group = data.get("source_group")
            split = data.get("split")
            if not isinstance(source_group, str) or not re.fullmatch(
                r"[a-z0-9]+(?:-[a-z0-9]+)*", source_group
            ):
                self.error(path, "source_group must be a lowercase hyphenated identifier")
            elif isinstance(split, str):
                source_group_splits[source_group].add(split)
                source_group_paths[source_group].append(path)
            minimum_body = data.get("minimum_body_chinese_characters")
            if (
                not isinstance(minimum_body, int)
                or isinstance(minimum_body, bool)
                or minimum_body < 0
            ):
                self.error(
                    path,
                    "minimum_body_chinese_characters must be a non-negative integer",
                )
            problem_types = data.get("problem_types")
            if (
                not isinstance(problem_types, list)
                or not problem_types
                or not all(isinstance(value, str) for value in problem_types)
                or any(value not in PROBLEM_TYPES for value in problem_types)
                or len(problem_types) != len(set(problem_types))
            ):
                self.error(path, "problem_types must use unique controlled values")
            competition = data.get("competition")
            if not isinstance(competition, dict) or set(competition) != {"year", "problem"}:
                self.error(path, "competition must contain only year and problem")
            elif (
                competition.get("year") is not None
                and (
                    not isinstance(competition.get("year"), int)
                    or isinstance(competition.get("year"), bool)
                    or not 1985 <= competition["year"] <= 2100
                )
            ):
                self.error(path, "competition.year must be null or a plausible contest year")
            elif competition.get("problem") is not None and (
                not isinstance(competition.get("problem"), str)
                or not competition["problem"]
                or len(competition["problem"]) > 64
            ):
                self.error(path, "competition.problem must be null or a non-empty label")
            questions = data.get("questions")
            if not isinstance(questions, list) or not questions:
                self.error(path, "questions must contain at least one question")
            else:
                question_ids = [
                    item.get("id") for item in questions if isinstance(item, dict)
                ]
                if (
                    len(question_ids) != len(questions)
                    or not all(isinstance(value, str) for value in question_ids)
                    or len(question_ids) != len(set(question_ids))
                ):
                    self.error(path, "question ids must be present and unique")
                for question in questions:
                    if not isinstance(question, dict):
                        continue
                    if set(question) != {"id", "requirement", "answer_form"} or not all(
                        isinstance(question.get(field), str) and question.get(field)
                        for field in ("id", "requirement", "answer_form")
                    ):
                        self.error(
                            path,
                            "each question must contain only non-empty id, requirement, and answer_form",
                        )
            distribution = data.get("distribution")
            if not isinstance(distribution, dict) or distribution.get(
                "copyrighted_material_committed"
            ) is not False:
                self.error(path, "copyrighted_material_committed must be false")
            context = data.get("runner_context")
            grader = data.get("grader_only_paths")
            rubric = data.get("rubric_path")
            if not isinstance(context, dict) or not isinstance(grader, list) or not isinstance(rubric, str):
                continue
            prompt = context.get("prompt_path")
            materials = context.get("material_paths")
            if not isinstance(prompt, str) or not isinstance(materials, list):
                continue
            context_paths = [prompt, *[value for value in materials if isinstance(value, str)]]
            all_paths = [*context_paths, *[value for value in grader if isinstance(value, str)], rubric]
            for value in all_paths:
                if not is_safe_relative(value):
                    self.error(path, f"unsafe or non-POSIX repository path: {value!r}")
                elif looks_secret_path(value):
                    self.error(path, f"credential-like path is forbidden: {value}")
            for visible in context_paths:
                if visible.startswith("outputs/") or visible.startswith("evals/records/"):
                    self.error(path, f"generated path appears in runner context: {visible}")
                for hidden in grader:
                    if isinstance(hidden, str) and overlaps(visible, hidden):
                        self.error(path, f"runner context overlaps grader-only path: {visible}")
            if not any(isinstance(hidden, str) and is_within(rubric, hidden) for hidden in grader):
                self.error(path, "rubric_path must be covered by grader_only_paths")
            expected_input = f"practice/{case_id}/input"
            for value in materials:
                if isinstance(value, str) and not is_within(value, expected_input):
                    self.error(path, f"material path must stay under {expected_input}: {value}")
            expected_prompt = f"evals/benchmarks/{case_id}"
            if not is_within(prompt, expected_prompt):
                self.error(path, f"prompt must stay under {expected_prompt}")
            elif is_safe_relative(prompt):
                prompt_file = self.root.joinpath(*PurePosixPath(prompt).parts)
                if not prompt_file.is_file():
                    self.error(path, f"training prompt is missing: {prompt}")
                else:
                    try:
                        prompt_text = prompt_file.read_text(encoding="utf-8")
                    except (OSError, UnicodeError) as exc:
                        self.error(path, f"cannot read training prompt ({exc.__class__.__name__})")
                    else:
                        if "TRAINING_CONTEXT_BOUNDARY_V1" not in prompt_text:
                            self.error(
                                path,
                                "training prompt must retain TRAINING_CONTEXT_BOUNDARY_V1",
                            )
            if data.get("split") == "holdout":
                holdout_root = f"practice/{case_id}/grader-only"
                for value in [rubric, *grader]:
                    if isinstance(value, str) and not is_within(value, holdout_root):
                        self.error(path, f"holdout grader path must stay under {holdout_root}: {value}")
        for source_group, splits in sorted(source_group_splits.items()):
            if len(splits) > 1:
                joined = ", ".join(sorted(splits))
                for path in source_group_paths[source_group]:
                    self.error(
                        path,
                        f"source_group {source_group!r} crosses data splits: {joined}",
                    )

    def validate_rubric(self, path: Path, data: dict[str, object]) -> None:
        self.schema_check("rubric", path, data)
        self.check_no_leaks(path, data)
        checks = data.get("checks")
        hard = data.get("hard_failures")
        if not isinstance(checks, list) or not isinstance(hard, list):
            return
        check_ids = [item.get("id") for item in checks if isinstance(item, dict)]
        hard_ids = [item.get("id") for item in hard if isinstance(item, dict)]
        ids = [value for value in [*check_ids, *hard_ids] if isinstance(value, str)]
        duplicates = sorted(value for value, count in Counter(ids).items() if count > 1)
        if duplicates:
            self.error(path, "rubric ids must be globally unique: " + ", ".join(duplicates))
        points = [item.get("points") for item in checks if isinstance(item, dict)]
        if all(isinstance(value, int) and not isinstance(value, bool) for value in points):
            if sum(points) != data.get("total_points"):
                self.error(path, "rubric check points do not equal total_points")

    def load_rubrics(self) -> None:
        paths = set((self.root / "evals" / "rubrics").glob("*.json"))
        for template in sorted((self.root / "evals" / "templates").glob("rubric*.json")):
            data = self.load_json(template)
            if data is not None:
                self.validate_rubric(template, data)
        for _, case in self.cases.values():
            value = case.get("rubric_path")
            if isinstance(value, str) and is_safe_relative(value):
                candidate = self.root.joinpath(*PurePosixPath(value).parts)
                if candidate.is_file():
                    paths.add(candidate)
        for path in sorted(paths):
            data = self.load_json(path)
            if data is None:
                continue
            self.validate_rubric(path, data)
            rubric_id = data.get("id")
            if isinstance(rubric_id, str):
                existing = self.rubrics.get(rubric_id)
                if existing and existing[0] != path:
                    self.error(path, f"duplicate rubric id: {rubric_id}")
                self.rubrics[rubric_id] = (path, data)

    def check_snapshot(
        self,
        path: Path,
        snapshot: object,
        *,
        tracked: bool,
        compare_live: bool = True,
    ) -> None:
        if not isinstance(snapshot, dict):
            return
        entries = snapshot.get("files")
        expected_tree = snapshot.get("tree_sha256")
        if not isinstance(entries, list):
            return
        clean_entries = [entry for entry in entries if isinstance(entry, dict)]
        if len(clean_entries) != len(entries):
            self.error(path, "snapshot files must all be objects")
            return
        stored_paths = [entry.get("path") for entry in clean_entries]
        if not all(isinstance(value, str) for value in stored_paths):
            self.error(path, "snapshot file paths must all be strings")
        elif stored_paths != sorted(stored_paths) or len(stored_paths) != len(set(stored_paths)):
            self.error(path, "snapshot file paths must be sorted and unique")
        if tree_sha256(clean_entries) != expected_tree:
            self.error(path, "snapshot tree_sha256 does not match its file entries")
        for entry in clean_entries:
            value = entry.get("path")
            if not is_safe_relative(value):
                self.error(path, f"unsafe snapshot path: {value!r}")
                continue
            assert isinstance(value, str)
            if looks_secret_path(value):
                self.error(path, f"credential-like file was frozen: {value}")
            if not compare_live:
                continue
            local = self.root.joinpath(*PurePosixPath(value).parts)
            if not local.is_file():
                if tracked or self.strict_materials:
                    self.error(path, f"frozen file is missing: {value}")
                continue
            if local.is_symlink():
                self.error(path, f"frozen file is now a symlink: {value}")
                continue
            if entry.get("size") != local.stat().st_size or entry.get("sha256") != file_sha256(local):
                self.error(path, f"frozen file hash or size drifted: {value}")

    def check_git_snapshot(self, path: Path, snapshot: object) -> None:
        if not isinstance(snapshot, dict):
            return
        commit = snapshot.get("git_commit")
        entries = snapshot.get("files")
        if not isinstance(commit, str) or not isinstance(entries, list):
            return
        listed = subprocess.run(
            [
                "git",
                "ls-tree",
                "-r",
                "--name-only",
                commit,
                "--",
                "src/write-cumcm-paper",
            ],
            cwd=self.root,
            check=False,
            capture_output=True,
            text=True,
        )
        if listed.returncode != 0:
            self.error(path, "frozen Skill git commit is unavailable")
            return
        committed_paths = {
            line.strip().replace("\\", "/")
            for line in listed.stdout.splitlines()
            if line.strip()
        }
        snapshot_paths = {
            item.get("path") for item in entries if isinstance(item, dict)
        }
        if committed_paths != snapshot_paths:
            self.error(path, "frozen Skill file set differs from its git commit")
            return
        for entry in entries:
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                continue
            value = entry["path"]
            shown = subprocess.run(
                ["git", "show", f"{commit}:{value}"],
                cwd=self.root,
                check=False,
                capture_output=True,
            )
            if shown.returncode != 0:
                self.error(path, f"cannot read frozen Skill file from git: {value}")
                continue
            expected_size = entry.get("git_blob_size", entry.get("size"))
            expected_sha256 = entry.get("git_blob_sha256", entry.get("sha256"))
            if len(shown.stdout) != expected_size or hashlib.sha256(shown.stdout).hexdigest() != expected_sha256:
                self.error(path, f"frozen Skill file differs from its git blob: {value}")

    def current_files(self, roots: list[str]) -> set[str] | None:
        found: set[str] = set()
        for value in roots:
            if not is_safe_relative(value):
                return None
            local = self.root.joinpath(*PurePosixPath(value).parts)
            if not local.exists():
                return None
            candidates = [local] if local.is_file() else local.rglob("*")
            for candidate in candidates:
                if candidate.is_file() and "__pycache__" not in candidate.parts and candidate.suffix != ".pyc":
                    found.add(candidate.relative_to(self.root).as_posix())
        return found

    def check_snapshot_roots(
        self, path: Path, snapshot: object, roots: list[str], label: str
    ) -> None:
        if not isinstance(snapshot, dict) or not isinstance(snapshot.get("files"), list):
            return
        for entry in snapshot["files"]:
            value = entry.get("path") if isinstance(entry, dict) else None
            if isinstance(value, str) and not any(is_within(value, root) for root in roots):
                self.error(path, f"{label} snapshot file escapes declared roots: {value}")

    def validate_freeze(self, path: Path, data: dict[str, object]) -> None:
        self.schema_check("freeze", path, data)
        self.check_no_leaks(path, data)
        case_id = data.get("case_id")
        experiment_id = data.get("experiment_id")
        if not isinstance(case_id, str) or not isinstance(experiment_id, str):
            return
        key = (case_id, experiment_id)
        if key in self.freezes:
            self.error(path, f"duplicate freeze identity: {case_id}/{experiment_id}")
        self.freezes[key] = (path, data)
        case_item = self.cases.get(case_id)
        if case_item is None:
            self.error(path, f"unknown training case: {case_id}")
            return
        case_path, case = case_item
        if data.get("split") != case.get("split"):
            self.error(path, "freeze split differs from case split")
        expected_parent = self.root / "evals" / "records" / case_id / experiment_id
        if path.parent != expected_parent:
            self.error(path, "freeze path does not match its case and experiment ids")
        manifest_snapshot = data.get("case_manifest")
        if isinstance(manifest_snapshot, dict):
            expected_rel = case_path.relative_to(self.root).as_posix()
            if manifest_snapshot.get("path") != expected_rel:
                self.error(path, "case manifest snapshot points to the wrong manifest")
            if manifest_snapshot.get("sha256") != file_sha256(case_path):
                self.error(path, "case manifest changed after freeze")
        self.check_snapshot(path, data.get("context_snapshot"), tracked=False)
        self.check_snapshot(path, data.get("grader_snapshot"), tracked=False)
        self.check_snapshot(
            path, data.get("skill_snapshot"), tracked=False, compare_live=False
        )
        self.check_git_snapshot(path, data.get("skill_snapshot"))
        context = case.get("runner_context")
        grader_roots = case.get("grader_only_paths")
        if isinstance(context, dict) and isinstance(grader_roots, list):
            prompt = context.get("prompt_path")
            materials = context.get("material_paths")
            if isinstance(prompt, str) and isinstance(materials, list):
                context_roots = [prompt, *[item for item in materials if isinstance(item, str)]]
                self.check_snapshot_roots(
                    path, data.get("context_snapshot"), context_roots, "context"
                )
                current = self.current_files(context_roots)
                snapshot = data.get("context_snapshot")
                if current is not None and isinstance(snapshot, dict) and isinstance(snapshot.get("files"), list):
                    frozen = {item.get("path") for item in snapshot["files"] if isinstance(item, dict)}
                    if current != frozen:
                        self.error(path, "context file set changed after freeze")
            current_grader = self.current_files([item for item in grader_roots if isinstance(item, str)])
            self.check_snapshot_roots(
                path,
                data.get("grader_snapshot"),
                [item for item in grader_roots if isinstance(item, str)],
                "grader-only",
            )
            grader_snapshot = data.get("grader_snapshot")
            if current_grader is not None and isinstance(grader_snapshot, dict) and isinstance(grader_snapshot.get("files"), list):
                frozen = {item.get("path") for item in grader_snapshot["files"] if isinstance(item, dict)}
                if current_grader != frozen:
                    self.error(path, "grader-only file set changed after freeze")
        self.check_snapshot_roots(
            path,
            data.get("skill_snapshot"),
            ["src/write-cumcm-paper"],
            "Skill",
        )
        protocol = data.get("protocol")
        if isinstance(protocol, dict):
            arms = protocol.get("arms")
            expected_arms = [
                {"id": "no-skill", "intervention": "none"},
                {"id": "with-skill", "intervention": "skill"},
            ]
            if arms != expected_arms:
                self.error(path, "protocol must contain the canonical two arms in order")

    def validate_run(self, path: Path, data: dict[str, object]) -> None:
        self.schema_check("run", path, data)
        self.check_no_leaks(path, data)
        case_id = data.get("case_id")
        experiment_id = data.get("experiment_id")
        arm = data.get("arm")
        repetition = data.get("repetition")
        if not all(isinstance(value, str) for value in (case_id, experiment_id, arm)) or not isinstance(repetition, int):
            return
        key = (case_id, experiment_id, arm, repetition)
        if key in self.runs:
            self.error(path, "duplicate run identity")
        self.runs[key] = (path, data)
        freeze_item = self.freezes.get((case_id, experiment_id))
        case_item = self.cases.get(case_id)
        if freeze_item is None or case_item is None:
            self.error(path, "run does not reference a known case freeze")
            return
        freeze_path, frozen = freeze_item
        _, case = case_item
        freeze_rel = freeze_path.relative_to(self.root).as_posix()
        if data.get("freeze_path") != freeze_rel or data.get("freeze_sha256") != file_sha256(freeze_path):
            self.error(path, "run freeze path or hash does not match")
        protocol = frozen.get("protocol")
        if isinstance(protocol, dict) and data.get("environment") != protocol.get("shared_environment"):
            self.error(path, "run environment differs from the shared frozen environment")
        if data.get("split") != frozen.get("split"):
            self.error(path, "run split differs from its freeze")
        context = case.get("runner_context")
        grader = case.get("grader_only_paths")
        if isinstance(context, dict):
            expected_context = [context.get("prompt_path"), *(context.get("material_paths") or [])]
            if data.get("context_paths") != expected_context:
                self.error(path, "run context paths differ from the frozen case contract")
        if isinstance(grader, list) and isinstance(data.get("context_paths"), list):
            for visible in data["context_paths"]:
                if isinstance(visible, str):
                    for hidden in grader:
                        if isinstance(hidden, str) and overlaps(visible, hidden):
                            self.error(path, f"grader-only path leaked into run context: {visible}")
        context_snapshot = frozen.get("context_snapshot")
        skill_snapshot = frozen.get("skill_snapshot")
        if isinstance(context_snapshot, dict) and data.get("context_tree_sha256") != context_snapshot.get("tree_sha256"):
            self.error(path, "run context hash differs from the freeze")
        expected_skill = None
        if arm == "with-skill" and isinstance(skill_snapshot, dict):
            expected_skill = skill_snapshot.get("tree_sha256")
        if data.get("skill_tree_sha256") != expected_skill:
            self.error(path, "run intervention hash does not match its arm")
        output_path = data.get("output_path")
        expected_output = f"outputs/training/{case_id}/{experiment_id}/{arm}-r{repetition}"
        if output_path != expected_output:
            self.error(path, "run output path is not the canonical isolated path")
        artifacts = data.get("artifact_paths")
        if isinstance(output_path, str) and isinstance(artifacts, list):
            for artifact in artifacts:
                if not isinstance(artifact, str) or not is_within(artifact, output_path):
                    self.error(path, f"artifact escapes its run output: {artifact!r}")
        status = data.get("status")
        if status in {"running", "completed", "failed"} and "started_at" not in data:
            self.error(path, f"{status} run must record started_at")
        if status in {"completed", "failed"} and "finished_at" not in data:
            self.error(path, f"{status} run must record finished_at")
        if status == "completed" and not artifacts:
            self.error(path, "completed run must list at least one artifact")
        if status == "completed":
            required_completion_fields = (
                "body_chinese_characters",
                "question_character_counts",
                "completion_blockers",
                "deviations",
                "audits",
                "audit_evidence",
            )
            missing = [
                field for field in required_completion_fields if field not in data
            ]
            if missing:
                self.error(
                    path,
                    "completed run is missing completion evidence: "
                    + ", ".join(missing),
                )
            body_characters = data.get("body_chinese_characters")
            if (
                not isinstance(body_characters, int)
                or isinstance(body_characters, bool)
                or body_characters < 0
            ):
                self.error(path, "completed run must record a non-negative body character count")
            questions = case.get("questions")
            expected_question_ids = {
                item.get("id")
                for item in questions
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            } if isinstance(questions, list) else set()
            question_counts = data.get("question_character_counts")
            if not isinstance(question_counts, dict):
                self.error(path, "completed run must record per-question character counts")
            else:
                if set(question_counts) != expected_question_ids:
                    self.error(
                        path,
                        "question_character_counts must match every manifest question exactly",
                    )
                if not all(
                    isinstance(value, int)
                    and not isinstance(value, bool)
                    and value >= 0
                    for value in question_counts.values()
                ):
                    self.error(path, "question character counts must be non-negative integers")
                elif isinstance(body_characters, int) and sum(
                    question_counts.values()
                ) > body_characters:
                    self.error(
                        path,
                        "question character counts cannot exceed the total body count",
                    )
            blockers = data.get("completion_blockers")
            deviations = data.get("deviations")
            if not isinstance(blockers, list) or not all(
                isinstance(value, str) and value for value in blockers
            ):
                self.error(path, "completion_blockers must be an array of non-empty strings")
            if not isinstance(deviations, list) or not all(
                isinstance(value, str) and value for value in deviations
            ):
                self.error(path, "deviations must be an array of non-empty strings")
            audits = data.get("audits")
            if not isinstance(audits, dict) or set(audits) != set(AUDIT_FIELDS):
                self.error(path, "completed run must record all five audits")
            elif any(value not in AUDIT_STATUSES for value in audits.values()):
                self.error(path, "audit statuses must be pass, fail, or na")
            elif blockers and audits.get("completion") == "pass":
                self.error(path, "completion audit cannot pass while blockers remain")
            audit_evidence = data.get("audit_evidence")
            if not isinstance(audit_evidence, dict) or set(audit_evidence) != set(
                AUDIT_FIELDS
            ):
                self.error(path, "completed run must record evidence for all five audits")
            elif isinstance(audits, dict):
                for field in AUDIT_FIELDS:
                    evidence = audit_evidence.get(field)
                    status_value = audits.get(field)
                    if status_value == "na":
                        if evidence is not None:
                            self.error(
                                path,
                                f"na audit must use null evidence: {field}",
                            )
                    elif not isinstance(evidence, str) or not is_safe_relative(
                        evidence
                    ):
                        self.error(
                            path,
                            f"pass/fail audit must cite repository evidence: {field}",
                        )
                    elif isinstance(output_path, str) and not is_within(
                        evidence, output_path
                    ):
                        self.error(
                            path,
                            f"audit evidence escapes its run output: {field}",
                        )
            minimum_body = case.get("minimum_body_chinese_characters")
            if (
                isinstance(minimum_body, int)
                and not isinstance(minimum_body, bool)
                and isinstance(body_characters, int)
                and not isinstance(body_characters, bool)
                and body_characters < minimum_body
            ):
                if not blockers:
                    self.error(
                        path,
                        "below-threshold paper must record a completion blocker",
                    )
                if isinstance(audits, dict) and (
                    audits.get("content") == "pass"
                    or audits.get("completion") == "pass"
                ):
                    self.error(
                        path,
                        "below-threshold paper cannot pass content or completion audit",
                    )

    def validate_pairs(self) -> None:
        for (case_id, experiment_id), (path, frozen) in self.freezes.items():
            protocol = frozen.get("protocol")
            if not isinstance(protocol, dict) or not isinstance(protocol.get("repetitions"), int):
                continue
            repetitions = protocol["repetitions"]
            for repetition in range(1, repetitions + 1):
                left = self.runs.get((case_id, experiment_id, "no-skill", repetition))
                right = self.runs.get((case_id, experiment_id, "with-skill", repetition))
                if left is None or right is None:
                    self.error(path, f"missing paired arms for repetition {repetition}")
                    continue
                left_data, right_data = left[1], right[1]
                symmetric = (
                    "environment",
                    "context_paths",
                    "context_tree_sha256",
                    "freeze_path",
                    "freeze_sha256",
                    "split",
                )
                for field in symmetric:
                    if left_data.get(field) != right_data.get(field):
                        self.error(path, f"paired arms differ in symmetry field: {field}")
            extras = [
                key for key in self.runs
                if key[:2] == (case_id, experiment_id) and key[3] > repetitions
            ]
            if extras:
                self.error(path, "run records exceed frozen repetition count")

    def rubric_for_case(self, case_id: str) -> tuple[Path, dict[str, object]] | None:
        case_item = self.cases.get(case_id)
        if case_item is None:
            return None
        value = case_item[1].get("rubric_path")
        if not isinstance(value, str) or not is_safe_relative(value):
            return None
        path = self.root.joinpath(*PurePosixPath(value).parts)
        if not path.is_file():
            return None
        data = self.load_json(path)
        return (path, data) if data is not None else None

    def validate_scorecard(self, path: Path, data: dict[str, object]) -> None:
        self.schema_check("scorecard", path, data)
        self.check_no_leaks(path, data)
        values = (data.get("case_id"), data.get("experiment_id"), data.get("arm"))
        repetition = data.get("repetition")
        if not all(isinstance(value, str) for value in values) or not isinstance(repetition, int):
            return
        case_id, experiment_id, arm = values
        key = (case_id, experiment_id, arm, repetition)
        if key in self.scorecards:
            self.error(path, "duplicate scorecard identity")
        self.scorecards[key] = (path, data)
        run_item = self.runs.get(key)
        rubric_item = self.rubric_for_case(case_id)
        if run_item is None:
            self.error(path, "scorecard does not reference a known run")
            return
        run_path, run = run_item
        if run.get("status") != "completed":
            self.error(path, "only a completed run may be scored")
        if data.get("run_record_path") != run_path.relative_to(self.root).as_posix():
            self.error(path, "scorecard points to the wrong run record")
        if data.get("split") != run.get("split"):
            self.error(path, "scorecard split differs from its run")
        if rubric_item is None:
            self.error(path, "case rubric is unavailable")
            return
        rubric_path, rubric = rubric_item
        if data.get("rubric_id") != rubric.get("id") or data.get("rubric_sha256") != file_sha256(rubric_path):
            self.error(path, "scorecard rubric id or hash does not match")
        checks = data.get("checks")
        rubric_checks = rubric.get("checks")
        if isinstance(checks, list) and isinstance(rubric_checks, list):
            expected_items = {
                item.get("id"): item
                for item in rubric_checks
                if isinstance(item, dict) and isinstance(item.get("id"), str)
            }
            expected = {
                check_id: item.get("points")
                for check_id, item in expected_items.items()
            }
            actual_ids = [item.get("id") for item in checks if isinstance(item, dict)]
            valid_actual_ids = [value for value in actual_ids if isinstance(value, str)]
            if (
                len(valid_actual_ids) != len(actual_ids)
                or len(valid_actual_ids) != len(set(valid_actual_ids))
                or set(valid_actual_ids) != set(expected)
            ):
                self.error(path, "scorecard checks must match every rubric check exactly once")
            awarded_total = 0.0
            for item in checks:
                if not isinstance(item, dict):
                    continue
                check_id = item.get("id")
                maximum = expected.get(check_id)
                awarded = item.get("awarded_points")
                if item.get("max_points") != maximum:
                    self.error(path, f"scorecard max_points drifted for {check_id}")
                expected_item = expected_items.get(check_id)
                if (
                    isinstance(expected_item, dict)
                    and expected_item.get("evidence_required") is True
                    and not item.get("evidence_paths")
                ):
                    self.error(path, f"scorecard check requires evidence: {check_id}")
                if isinstance(awarded, (int, float)) and not isinstance(awarded, bool):
                    awarded_total += float(awarded)
                    if isinstance(maximum, int) and awarded > maximum:
                        self.error(path, f"awarded_points exceeds maximum for {check_id}")
            raw_total = data.get("raw_total")
            if not isinstance(raw_total, (int, float)) or not math.isclose(float(raw_total), awarded_total, abs_tol=1e-9):
                self.error(path, "raw_total does not equal awarded check points")
        hard = data.get("hard_failures")
        rubric_hard = rubric.get("hard_failures")
        triggered = False
        if isinstance(hard, list) and isinstance(rubric_hard, list):
            expected_ids = {item.get("id") for item in rubric_hard if isinstance(item, dict)}
            actual_ids = [item.get("id") for item in hard if isinstance(item, dict)]
            valid_actual_ids = [value for value in actual_ids if isinstance(value, str)]
            if (
                len(valid_actual_ids) != len(actual_ids)
                or len(valid_actual_ids) != len(set(valid_actual_ids))
                or set(valid_actual_ids) != expected_ids
            ):
                self.error(path, "scorecard hard failures must match the rubric exactly once")
            triggered = any(item.get("triggered") is True for item in hard if isinstance(item, dict))
        expected_final = 0 if triggered else data.get("raw_total")
        final_score = data.get("final_score")
        if not isinstance(final_score, (int, float)) or final_score != expected_final:
            self.error(path, "final_score must be zero on hard failure, otherwise raw_total")
        valid_for_comparison = data.get("valid_for_comparison")
        blind_grading = data.get("blind_grading")
        cross_case_score = data.get("cross_case_score")
        if not isinstance(valid_for_comparison, bool):
            self.error(path, "valid_for_comparison must be boolean")
        if not isinstance(blind_grading, bool):
            self.error(path, "blind_grading must be boolean")
        if valid_for_comparison is True and blind_grading is not True:
            self.error(path, "comparison-valid scorecards must use blind grading")
        cross_rubric = self.rubrics.get("cross-case-v1")
        if cross_rubric is None:
            self.error(path, "cross-case-v1 rubric is unavailable")
        else:
            cross_path, cross_data = cross_rubric
            if (
                data.get("cross_case_rubric_id") != cross_data.get("id")
                or data.get("cross_case_rubric_sha256")
                != file_sha256(cross_path)
            ):
                self.error(path, "cross-case rubric id or hash does not match")
        numeric_cross_score = (
            isinstance(cross_case_score, (int, float))
            and not isinstance(cross_case_score, bool)
        )
        if cross_case_score is not None and (
            not numeric_cross_score or not 0 <= float(cross_case_score) <= 100
        ):
            self.error(path, "cross_case_score must be null or between 0 and 100")
        if valid_for_comparison is True and not numeric_cross_score:
            self.error(path, "comparison-valid scorecards require cross_case_score")
        cross_evidence = data.get("cross_case_evidence_paths")
        if valid_for_comparison is True and not cross_evidence:
            self.error(
                path,
                "comparison-valid scorecards require cross-case evidence paths",
            )
        if triggered and numeric_cross_score and float(cross_case_score) != 0:
            self.error(path, "cross_case_score must be zero on a hard failure")
        failure_ids = data.get("failure_ids")
        if not isinstance(failure_ids, list) or not all(
            isinstance(value, str) for value in failure_ids
        ):
            self.error(path, "failure_ids must be an array of failure ids")
        elif len(failure_ids) != len(set(failure_ids)):
            self.error(path, "failure_ids must be unique")
        elif triggered and not failure_ids:
            self.error(path, "triggered hard failures must reference a failure record")

    def validate_failures(self) -> None:
        seen: set[str] = set()
        known_run_paths = {
            run_path.relative_to(self.root).as_posix()
            for run_path, _ in self.runs.values()
        }
        for path in sorted((self.root / "evals" / "failures").glob("F-*.json")):
            data = self.load_json(path)
            if data is None:
                continue
            if self.include_splits is not None and data.get("split") not in self.include_splits:
                continue
            self.schema_check("failure", path, data)
            self.check_no_leaks(path, data)
            failure_id = data.get("id")
            if isinstance(failure_id, str):
                if failure_id in seen:
                    self.error(path, f"duplicate failure id: {failure_id}")
                seen.add(failure_id)
                if path.stem != failure_id:
                    self.error(path, "failure id must match its filename")
                self.failures[failure_id] = (path, data)
            case_id = data.get("case_id")
            experiment_id = data.get("experiment_id")
            case_item = self.cases.get(case_id) if isinstance(case_id, str) else None
            if case_item is None or data.get("split") != case_item[1].get("split"):
                self.error(path, "failure split or case identity is inconsistent")
            if isinstance(case_id, str) and isinstance(experiment_id, str) and (case_id, experiment_id) not in self.freezes:
                self.error(path, "failure references an unknown experiment")
            if isinstance(case_id, str) and isinstance(experiment_id, str):
                known_runs = {
                    run_path.relative_to(self.root).as_posix()
                    for key, (run_path, _) in self.runs.items()
                    if key[:2] == (case_id, experiment_id)
                }
                references = data.get("run_record_paths")
                if isinstance(references, list):
                    for reference in references:
                        if reference not in known_runs:
                            self.error(path, f"failure references an unknown run record: {reference!r}")
            primary_runs = data.get("run_record_paths")
            also_observed = data.get("also_observed_in")
            retest_runs = data.get("retest_runs")
            if (
                isinstance(primary_runs, list)
                and isinstance(also_observed, list)
                and all(isinstance(value, str) for value in [*primary_runs, *also_observed])
            ):
                overlap = sorted(set(primary_runs) & set(also_observed))
                if overlap:
                    self.error(path, "also_observed_in duplicates a primary run record")
            for field, references in (
                ("also_observed_in", also_observed),
                ("retest_runs", retest_runs),
            ):
                if isinstance(references, list):
                    for reference in references:
                        if reference not in known_run_paths:
                            self.error(path, f"{field} references an unknown run: {reference!r}")
            if data.get("root_cause_status") == "confirmed" and not data.get("root_cause"):
                self.error(path, "confirmed root cause must include root_cause")
            status = data.get("status")
            resolution_evidence = data.get("resolution_evidence")
            if status in {"fixed", "verified"} and not resolution_evidence:
                self.error(path, f"{status} failure must include resolution_evidence")
            if status == "verified":
                if not data.get("retest_runs"):
                    self.error(path, "verified failure must include at least one retest run")
                if not data.get("regression_tests"):
                    self.error(path, "verified failure must include regression tests")
            if data.get("generalization_scope") == "paper-specific" and not data.get(
                "paper_specific_fix"
            ):
                self.error(path, "paper-specific failure must describe paper_specific_fix")
            if data.get("skill_change_decision") == "implemented":
                if not data.get("fix_commits"):
                    self.error(path, "implemented Skill change must list fix_commits")
                if not data.get("regression_tests"):
                    self.error(path, "implemented Skill change must list regression_tests")

    def validate_scorecard_links(self) -> None:
        scorecards_by_run = {
            scorecard.get("run_record_path"): (score_path, scorecard)
            for score_path, scorecard in self.scorecards.values()
            if isinstance(scorecard.get("run_record_path"), str)
        }
        for _, (path, scorecard) in self.scorecards.items():
            failure_ids = scorecard.get("failure_ids")
            if not isinstance(failure_ids, list):
                continue
            run_record_path = scorecard.get("run_record_path")
            for failure_id in failure_ids:
                failure_item = self.failures.get(failure_id)
                if failure_item is None:
                    self.error(path, f"scorecard references unknown failure: {failure_id!r}")
                    continue
                _, failure = failure_item
                if (
                    failure.get("case_id") != scorecard.get("case_id")
                    or failure.get("experiment_id") != scorecard.get("experiment_id")
                    or failure.get("split") != scorecard.get("split")
                ):
                    self.error(path, f"failure {failure_id} belongs to another run group")
                primary = failure.get("run_record_paths")
                observed = failure.get("also_observed_in")
                linked_runs = [
                    *(primary if isinstance(primary, list) else []),
                    *(observed if isinstance(observed, list) else []),
                ]
                if run_record_path not in linked_runs:
                    self.error(path, f"failure {failure_id} does not link back to this run")
        completed_runs = {
            run_path.relative_to(self.root).as_posix()
            for run_path, run in self.runs.values()
            if run.get("status") == "completed"
        }
        for failure_id, (failure_path, failure) in self.failures.items():
            references = [
                *(failure.get("run_record_paths") if isinstance(failure.get("run_record_paths"), list) else []),
                *(failure.get("also_observed_in") if isinstance(failure.get("also_observed_in"), list) else []),
            ]
            for reference in references:
                if reference not in completed_runs:
                    continue
                scorecard_item = scorecards_by_run.get(reference)
                if scorecard_item is None:
                    self.error(
                        failure_path,
                        f"completed failure run has no scorecard: {reference!r}",
                    )
                    continue
                scorecard_path, scorecard = scorecard_item
                linked_ids = scorecard.get("failure_ids")
                if not isinstance(linked_ids, list) or failure_id not in linked_ids:
                    self.error(
                        scorecard_path,
                        f"failure {failure_id} does not link back from its scorecard",
                    )

    def validate_scorecard_pairs(self) -> None:
        identities = {(key[0], key[1], key[3]) for key in self.scorecards}
        for case_id, experiment_id, repetition in sorted(identities):
            left = self.scorecards.get(
                (case_id, experiment_id, "no-skill", repetition)
            )
            right = self.scorecards.get(
                (case_id, experiment_id, "with-skill", repetition)
            )
            if left is None or right is None:
                continue
            if left[1].get("valid_for_comparison") != right[1].get(
                "valid_for_comparison"
            ):
                self.error(
                    right[0],
                    "paired scorecards must agree on valid_for_comparison",
                )

    def validate_summary(self) -> None:
        if not self.validate_existing_summary:
            return
        path = self.root / "evals" / "training-summary.json"
        if not path.exists():
            return
        data = self.load_json(path)
        if data is not None:
            self.schema_check("summary", path, data)
            self.check_no_leaks(path, data)

    def run(self) -> None:
        self.validate_schemas()
        if self.errors:
            return
        template_case = self.root / "evals" / "templates" / "case-manifest.template.json"
        template_data = self.load_json(template_case)
        if template_data is not None:
            self.schema_check("case", template_case, template_data)
            self.check_no_leaks(template_case, template_data)
        self.load_cases()
        self.load_rubrics()
        record_root = self.root / "evals" / "records"
        freeze_paths = sorted(record_root.glob("*/*/freeze.json")) if record_root.exists() else []
        for path in freeze_paths:
            if self.excluded_record_path(path):
                continue
            data = self.load_json(path)
            if data is not None:
                self.validate_freeze(path, data)
        for path in sorted(record_root.glob("*/*/runs/*.json")) if record_root.exists() else []:
            if self.excluded_record_path(path):
                continue
            data = self.load_json(path)
            if data is not None:
                self.validate_run(path, data)
        self.validate_pairs()
        for path in sorted(record_root.glob("*/*/scorecards/*.json")) if record_root.exists() else []:
            if self.excluded_record_path(path):
                continue
            data = self.load_json(path)
            if data is not None:
                self.validate_scorecard(path, data)
        self.validate_scorecard_pairs()
        self.validate_failures()
        self.validate_scorecard_links()
        self.validate_summary()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check-materials",
        action="store_true",
        help="treat missing ignored input and grader files as hash failures",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help=argparse.SUPPRESS,
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    validator = TrainingValidator(args.repo_root, strict_materials=args.check_materials)
    validator.run()
    for warning in validator.warnings:
        print(f"WARNING: {warning}")
    if validator.errors:
        for error in validator.errors:
            print(f"ERROR: {error}")
        print(f"Training records invalid: {len(validator.errors)} error(s)")
        return 1
    dependency = "jsonschema + semantic" if jsonschema is not None else "semantic"
    print(
        f"Training records valid ({len(validator.cases)} case(s), "
        f"{len(validator.freezes)} experiment(s), {dependency} checks)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
