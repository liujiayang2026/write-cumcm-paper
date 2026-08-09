#!/usr/bin/env python3
"""Freeze one case and create symmetric no-skill/with-skill run records."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath


SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
SECRET_NAMES = {
    ".env",
    "auth.json",
    "credentials.json",
    "id-rsa",
    "id_rsa",
    "id-ed25519",
    "id_ed25519",
}
SYMMETRY_FIELDS = [
    "model",
    "provider",
    "reasoning",
    "sandbox",
    "approval",
    "internet",
    "timeout_seconds",
    "timeout_enforcement",
    "context_paths",
    "context_tree_sha256",
    "freeze_sha256",
]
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


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def read_json(path: Path) -> dict[str, object]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path.name}")
    return data


def write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def safe_repo_path(root: Path, value: str) -> Path:
    if "\\" in value or not value or PurePosixPath(value).is_absolute():
        raise ValueError(f"Repository paths must be relative POSIX paths: {value}")
    if re.match(r"^[A-Za-z]:", value) or ".." in PurePosixPath(value).parts:
        raise ValueError(f"Unsafe repository path: {value}")
    path = root.joinpath(*PurePosixPath(value).parts)
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError(f"Path escapes repository: {value}")
    return path


def looks_secret(path: Path) -> bool:
    lowered = [part.lower() for part in path.parts]
    name = lowered[-1]
    return (
        name in SECRET_NAMES
        or name.startswith(".env.")
        or name.startswith("secret.")
        or "api-key" in name
        or "api_key" in name
        or "private-key" in name
        or "private_key" in name
    )


def file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot_files(root: Path, declared_paths: list[str]) -> dict[str, object]:
    found: dict[str, Path] = {}
    for value in declared_paths:
        path = safe_repo_path(root, value)
        if not path.exists():
            raise FileNotFoundError(f"Declared path does not exist: {value}")
        if path.is_symlink():
            raise ValueError(f"Symlinks are not allowed in a frozen snapshot: {value}")
        candidates = [path] if path.is_file() else sorted(path.rglob("*"))
        for candidate in candidates:
            if candidate.is_symlink():
                relative = candidate.relative_to(root).as_posix()
                raise ValueError(f"Symlinks are not allowed in a frozen snapshot: {relative}")
            if not candidate.is_file():
                continue
            relative_path = candidate.relative_to(root)
            if "__pycache__" in relative_path.parts or candidate.suffix == ".pyc":
                continue
            if looks_secret(relative_path):
                relative = relative_path.as_posix()
                raise ValueError(f"Credential-like file cannot be frozen: {relative}")
            found[relative_path.as_posix()] = candidate
    entries = [
        {
            "path": relative,
            "sha256": file_digest(path),
            "size": path.stat().st_size,
        }
        for relative, path in sorted(found.items())
    ]
    encoded = json.dumps(
        entries, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return {"tree_sha256": hashlib.sha256(encoded).hexdigest(), "files": entries}


def paths_overlap(left: str, right: str) -> bool:
    left_parts = PurePosixPath(left).parts
    right_parts = PurePosixPath(right).parts
    common = min(len(left_parts), len(right_parts))
    return left_parts[:common] == right_parts[:common]


def is_within(child: str, parent: str) -> bool:
    child_parts = PurePosixPath(child).parts
    parent_parts = PurePosixPath(parent).parts
    return (
        len(child_parts) >= len(parent_parts)
        and child_parts[: len(parent_parts)] == parent_parts
    )


def git_commit(root: Path) -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    value = completed.stdout.strip().lower()
    if completed.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("Cannot determine the repository git commit")
    return value


def snapshot_committed_skill(root: Path, commit: str) -> dict[str, object]:
    status = subprocess.run(
        [
            "git",
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
            "--",
            "src/write-cumcm-paper",
        ],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if status.returncode != 0:
        raise ValueError("Cannot inspect the Skill working tree")
    if status.stdout.strip():
        raise ValueError("Commit all Skill changes before freezing an experiment")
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
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if listed.returncode != 0:
        raise ValueError("Cannot inspect the committed Skill snapshot")
    committed_paths = {
        line.strip().replace("\\", "/")
        for line in listed.stdout.splitlines()
        if line.strip()
    }
    if not committed_paths:
        raise ValueError("Committed Skill snapshot is empty")
    entries: list[dict[str, object]] = []
    for value in sorted(committed_paths):
        local = safe_repo_path(root, value)
        if not local.is_file() or local.is_symlink():
            raise ValueError(f"Committed Skill runtime file is missing or symlinked: {value}")
        shown = subprocess.run(
            ["git", "show", f"{commit}:{value}"],
            cwd=root,
            check=False,
            capture_output=True,
        )
        if shown.returncode != 0:
            raise ValueError("Cannot read a committed Skill file")
        entries.append(
            {
                "path": value,
                "sha256": file_digest(local),
                "size": local.stat().st_size,
                "git_blob_sha256": hashlib.sha256(shown.stdout).hexdigest(),
                "git_blob_size": len(shown.stdout),
            }
        )
    encoded = json.dumps(
        entries, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")
    return {
        "tree_sha256": hashlib.sha256(encoded).hexdigest(),
        "files": entries,
        "git_commit": commit,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id")
    parser.add_argument("experiment_id")
    parser.add_argument("--model", required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--reasoning", default="medium")
    parser.add_argument("--sandbox", default="workspace-write")
    parser.add_argument("--approval", default="never")
    parser.add_argument("--internet", choices=("disabled", "enabled"), default="disabled")
    parser.add_argument("--timeout-seconds", type=int, default=7200)
    parser.add_argument("--repetitions", type=int, default=2)
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help=argparse.SUPPRESS,
    )
    return parser.parse_args()


def freeze(args: argparse.Namespace) -> list[str]:
    if not SLUG_RE.fullmatch(args.case_id) or not SLUG_RE.fullmatch(args.experiment_id):
        raise ValueError("case_id and experiment_id must be lowercase hyphenated identifiers")
    if args.repetitions < 1 or args.timeout_seconds < 1:
        raise ValueError("repetitions and timeout-seconds must be positive")
    root = args.repo_root.resolve()
    manifest_rel = f"evals/benchmarks/{args.case_id}/manifest.json"
    manifest_path = safe_repo_path(root, manifest_rel)
    manifest = read_json(manifest_path)
    if manifest.get("id") != args.case_id:
        raise ValueError("Case manifest id does not match its directory")
    split = manifest.get("split")
    if split not in {"train", "validation", "holdout"}:
        raise ValueError("Case manifest has an invalid split")
    source_group = manifest.get("source_group")
    if not isinstance(source_group, str) or not SLUG_RE.fullmatch(source_group):
        raise ValueError("Case manifest must define a valid source_group")
    minimum_body = manifest.get("minimum_body_chinese_characters")
    if (
        not isinstance(minimum_body, int)
        or isinstance(minimum_body, bool)
        or minimum_body < 0
    ):
        raise ValueError(
            "Case manifest must define a non-negative minimum_body_chinese_characters"
        )
    problem_types = manifest.get("problem_types")
    if (
        not isinstance(problem_types, list)
        or not problem_types
        or not all(isinstance(value, str) for value in problem_types)
        or any(value not in PROBLEM_TYPES for value in problem_types)
        or len(problem_types) != len(set(problem_types))
    ):
        raise ValueError("Case manifest must use unique controlled problem types")
    competition = manifest.get("competition")
    if not isinstance(competition, dict):
        raise ValueError("Fill competition.year and competition.problem before freezing")
    competition_year = competition.get("year")
    competition_problem = competition.get("problem")
    if (
        not isinstance(competition_year, int)
        or isinstance(competition_year, bool)
        or not 1985 <= competition_year <= 2100
        or not isinstance(competition_problem, str)
        or not competition_problem.strip()
    ):
        raise ValueError("Fill competition.year and competition.problem before freezing")
    questions = manifest.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("Case manifest must define at least one question")
    question_ids: list[str] = []
    for question in questions:
        if not isinstance(question, dict):
            raise ValueError("Each question must define id, requirement, and answer_form")
        question_id = question.get("id")
        requirement = question.get("requirement")
        answer_form = question.get("answer_form")
        if (
            not isinstance(question_id, str)
            or not SLUG_RE.fullmatch(question_id)
            or not isinstance(requirement, str)
            or not requirement.strip()
            or requirement.casefold().startswith("replace ")
            or not isinstance(answer_form, str)
            or not answer_form.strip()
            or answer_form.casefold().startswith("replace ")
        ):
            raise ValueError("Replace every question placeholder before freezing")
        question_ids.append(question_id)
    if len(question_ids) != len(set(question_ids)):
        raise ValueError("Question ids must be unique")
    distribution = manifest.get("distribution")
    if not isinstance(distribution, dict) or distribution.get(
        "copyrighted_material_committed"
    ) is not False:
        raise ValueError("copyrighted_material_committed must remain false")
    runner_context = manifest.get("runner_context")
    if not isinstance(runner_context, dict):
        raise ValueError("Case manifest is missing runner_context")
    prompt_path = runner_context.get("prompt_path")
    material_paths = runner_context.get("material_paths")
    grader_paths = manifest.get("grader_only_paths")
    rubric_path = manifest.get("rubric_path")
    if not isinstance(prompt_path, str) or not isinstance(material_paths, list):
        raise ValueError("runner_context must declare prompt_path and material_paths")
    if not material_paths or not all(isinstance(value, str) for value in material_paths):
        raise ValueError("runner_context.material_paths must contain paths")
    if not isinstance(grader_paths, list) or not all(
        isinstance(value, str) for value in grader_paths
    ):
        raise ValueError("grader_only_paths must contain paths")
    if not isinstance(rubric_path, str):
        raise ValueError("rubric_path must be a path")
    context_paths = [prompt_path, *material_paths]
    prompt_text = safe_repo_path(root, prompt_path).read_text(encoding="utf-8")
    if "TRAINING_CONTEXT_BOUNDARY_V1" not in prompt_text:
        raise ValueError("Training prompt must retain TRAINING_CONTEXT_BOUNDARY_V1")
    for value in [*context_paths, *grader_paths, rubric_path]:
        safe_repo_path(root, value)
    for context_path in context_paths:
        for grader_path in grader_paths:
            if paths_overlap(context_path, grader_path):
                raise ValueError(
                    f"Runner context overlaps grader-only material: {context_path}"
                )
    if not any(is_within(rubric_path, value) for value in grader_paths):
        raise ValueError("rubric_path must be covered by grader_only_paths")
    if split == "holdout":
        holdout_root = f"practice/{args.case_id}/grader-only"
        if not is_within(rubric_path, holdout_root) or not all(
            is_within(value, holdout_root) for value in grader_paths
        ):
            raise ValueError("Holdout grader material must stay in its ignored grader-only root")

    record_rel = f"evals/records/{args.case_id}/{args.experiment_id}"
    record_root = safe_repo_path(root, record_rel)
    if record_root.exists():
        raise FileExistsError(f"Experiment already exists: {record_rel}")

    context_snapshot = snapshot_files(root, context_paths)
    material_snapshot = snapshot_files(root, material_paths)
    if not material_snapshot["files"]:
        raise ValueError("Cannot freeze a case before input materials are present")
    grader_snapshot = snapshot_files(root, grader_paths)
    commit = git_commit(root)
    skill_snapshot = snapshot_committed_skill(root, commit)
    case_manifest = {
        "path": manifest_rel,
        "sha256": file_digest(manifest_path),
        "size": manifest_path.stat().st_size,
    }
    environment = {
        "model": args.model,
        "provider": args.provider,
        "reasoning": args.reasoning,
        "sandbox": args.sandbox,
        "approval": args.approval,
        "internet": args.internet,
        "timeout_seconds": args.timeout_seconds,
        "timeout_enforcement": "manual",
    }
    frozen = {
        "schema_version": 1,
        "case_id": args.case_id,
        "experiment_id": args.experiment_id,
        "split": split,
        "created_at": utc_now(),
        "case_manifest": case_manifest,
        "context_snapshot": context_snapshot,
        "grader_snapshot": grader_snapshot,
        "skill_snapshot": skill_snapshot,
        "protocol": {
            "repetitions": args.repetitions,
            "arms": [
                {"id": "no-skill", "intervention": "none"},
                {"id": "with-skill", "intervention": "skill"},
            ],
            "shared_environment": environment,
            "symmetry_fields": SYMMETRY_FIELDS,
        },
    }
    freeze_rel = f"{record_rel}/freeze.json"
    freeze_path = safe_repo_path(root, freeze_rel)
    write_json(freeze_path, frozen)
    freeze_sha256 = file_digest(freeze_path)

    created = [freeze_rel]
    for repetition in range(1, args.repetitions + 1):
        for arm in ("no-skill", "with-skill"):
            run_rel = f"{record_rel}/runs/{arm}-r{repetition}.json"
            output_rel = (
                f"outputs/training/{args.case_id}/{args.experiment_id}/"
                f"{arm}-r{repetition}"
            )
            run = {
                "schema_version": 1,
                "case_id": args.case_id,
                "experiment_id": args.experiment_id,
                "split": split,
                "arm": arm,
                "repetition": repetition,
                "status": "pending",
                "freeze_path": freeze_rel,
                "freeze_sha256": freeze_sha256,
                "environment": environment,
                "context_paths": context_paths,
                "context_tree_sha256": context_snapshot["tree_sha256"],
                "skill_tree_sha256": (
                    skill_snapshot["tree_sha256"] if arm == "with-skill" else None
                ),
                "output_path": output_rel,
                "artifact_paths": [],
                "notes": [
                    "After the immutable run, fill timestamps, artifacts, character counts, "
                    "blockers, deviations, and all five audits."
                ],
            }
            write_json(safe_repo_path(root, run_rel), run)
            created.append(run_rel)
    return created


def main() -> int:
    args = parse_args()
    try:
        created = freeze(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    print(f"Frozen {args.case_id}/{args.experiment_id}")
    for value in created:
        print(f"  {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
