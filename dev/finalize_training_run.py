#!/usr/bin/env python3
"""Finalize the completion evidence for one canonical training run record."""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from pathlib import Path, PurePosixPath

from validate_training_records import AUDIT_FIELDS, AUDIT_STATUSES, TrainingValidator


SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
FINALIZATION_FIELDS = (
    "body_chinese_characters",
    "question_character_counts",
    "completion_blockers",
    "deviations",
    "audits",
    "audit_evidence",
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id")
    parser.add_argument("experiment_id")
    parser.add_argument("arm", choices=("no-skill", "with-skill"))
    parser.add_argument("repetition", type=int)
    parser.add_argument("--body-chars", type=int, required=True)
    parser.add_argument(
        "--question-chars",
        action="append",
        required=True,
        metavar="QUESTION=COUNT",
        help="repeat once for every question in the case manifest",
    )
    parser.add_argument(
        "--audit",
        action="append",
        required=True,
        metavar="FIELD=STATUS",
        help="repeat for content, format, completion, visual, and reproducibility",
    )
    parser.add_argument(
        "--audit-evidence",
        action="append",
        default=[],
        metavar="FIELD=PATH",
        help="required for every pass/fail audit; path must be inside this run output",
    )
    parser.add_argument("--blocker", action="append", default=[])
    parser.add_argument("--deviation", action="append", default=[])
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help=argparse.SUPPRESS,
    )
    return parser.parse_args()


def safe_repo_path(root: Path, value: str) -> Path:
    """Resolve a repository-relative POSIX path without following an escape."""
    if not value or "\\" in value or PurePosixPath(value).is_absolute():
        raise ValueError(f"Repository paths must be relative POSIX paths: {value!r}")
    parts = PurePosixPath(value).parts
    if re.match(r"^[A-Za-z]:", value) or ".." in parts or "\x00" in value:
        raise ValueError(f"Unsafe repository path: {value!r}")
    path = root.joinpath(*parts)
    if not path.resolve().is_relative_to(root):
        raise ValueError(f"Path escapes repository: {value!r}")
    return path


def read_json(path: Path) -> dict[str, object]:
    if path.is_symlink():
        raise ValueError(f"Refusing to read a symlinked record input: {path.name}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object: {path.name}")
    return data


def parse_assignments(values: list[str], option: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for raw in values:
        key, separator, value = raw.partition("=")
        if not separator or not key or not value or "=" in value:
            raise ValueError(f"{option} values must use KEY=VALUE: {raw!r}")
        if key in parsed:
            raise ValueError(f"Duplicate {option} key: {key}")
        parsed[key] = value
    return parsed


def parse_question_counts(values: list[str]) -> dict[str, int]:
    assignments = parse_assignments(values, "--question-chars")
    counts: dict[str, int] = {}
    for question_id, raw_count in assignments.items():
        if not SLUG_RE.fullmatch(question_id):
            raise ValueError(f"Invalid question id in --question-chars: {question_id!r}")
        try:
            count = int(raw_count)
        except ValueError as exc:
            raise ValueError(
                f"Question character count must be an integer: {question_id}={raw_count}"
            ) from exc
        if count < 0:
            raise ValueError(f"Question character count cannot be negative: {question_id}")
        counts[question_id] = count
    return counts


def parse_audits(values: list[str]) -> dict[str, str]:
    audits = parse_assignments(values, "--audit")
    expected = set(AUDIT_FIELDS)
    actual = set(audits)
    if actual != expected:
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        details: list[str] = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if unexpected:
            details.append("unexpected " + ", ".join(unexpected))
        raise ValueError(
            "--audit keys must match all five audit fields exactly ("
            + "; ".join(details)
            + ")"
        )
    invalid = sorted(
        f"{field}={status}"
        for field, status in audits.items()
        if status not in AUDIT_STATUSES
    )
    if invalid:
        raise ValueError(
            "Audit statuses must be pass, fail, or na: " + ", ".join(invalid)
        )
    return audits


def parse_audit_evidence(
    values: list[str], audits: dict[str, str]
) -> dict[str, str | None]:
    assignments = parse_assignments(values, "--audit-evidence") if values else {}
    unexpected = sorted(set(assignments) - set(AUDIT_FIELDS))
    if unexpected:
        raise ValueError(
            "Unexpected --audit-evidence keys: " + ", ".join(unexpected)
        )
    required = {field for field, status in audits.items() if status != "na"}
    missing = sorted(required - set(assignments))
    forbidden = sorted(
        field for field, status in audits.items() if status == "na" and field in assignments
    )
    if missing or forbidden:
        details: list[str] = []
        if missing:
            details.append("missing " + ", ".join(missing))
        if forbidden:
            details.append("not allowed for na: " + ", ".join(forbidden))
        raise ValueError(
            "--audit-evidence must match every pass/fail audit exactly ("
            + "; ".join(details)
            + ")"
        )
    return {field: assignments.get(field) for field in AUDIT_FIELDS}


def normalized_unique_strings(values: list[str], option: str) -> list[str]:
    normalized = [value.strip() for value in values]
    if any(not value for value in normalized):
        raise ValueError(f"{option} values must be non-empty")
    if len(normalized) != len(set(normalized)):
        raise ValueError(f"Duplicate {option} value")
    return normalized


def manifest_question_ids(manifest: dict[str, object], case_id: str) -> list[str]:
    if manifest.get("id") != case_id:
        raise ValueError("Case manifest identity does not match its canonical path")
    questions = manifest.get("questions")
    if not isinstance(questions, list) or not questions:
        raise ValueError("Case manifest must define at least one question")
    question_ids: list[str] = []
    for question in questions:
        question_id = question.get("id") if isinstance(question, dict) else None
        if not isinstance(question_id, str) or not SLUG_RE.fullmatch(question_id):
            raise ValueError("Every case manifest question must have a valid id")
        question_ids.append(question_id)
    if len(question_ids) != len(set(question_ids)):
        raise ValueError("Case manifest question ids must be unique")
    return question_ids


def validate_question_coverage(
    question_counts: dict[str, int], question_ids: list[str]
) -> None:
    expected = set(question_ids)
    actual = set(question_counts)
    if actual == expected:
        return
    missing = sorted(expected - actual)
    unexpected = sorted(actual - expected)
    details: list[str] = []
    if missing:
        details.append("missing " + ", ".join(missing))
    if unexpected:
        details.append("unexpected " + ", ".join(unexpected))
    raise ValueError(
        "--question-chars keys must match manifest questions exactly ("
        + "; ".join(details)
        + ")"
    )


def is_within(child: str, parent: str) -> bool:
    child_parts = PurePosixPath(child).parts
    parent_parts = PurePosixPath(parent).parts
    return (
        len(child_parts) >= len(parent_parts)
        and child_parts[: len(parent_parts)] == parent_parts
    )


def assert_canonical_record(
    record: dict[str, object],
    *,
    case_id: str,
    experiment_id: str,
    arm: str,
    repetition: int,
) -> None:
    expected_identity: dict[str, object] = {
        "case_id": case_id,
        "experiment_id": experiment_id,
        "arm": arm,
        "repetition": repetition,
    }
    mismatches = [
        field
        for field, expected in expected_identity.items()
        if record.get(field) != expected
    ]
    if mismatches:
        raise ValueError(
            "Run record identity does not match its canonical path: "
            + ", ".join(mismatches)
        )
    expected_output = (
        f"outputs/training/{case_id}/{experiment_id}/{arm}-r{repetition}"
    )
    if record.get("output_path") != expected_output:
        raise ValueError("Run output path is not the canonical isolated path")
    if record.get("status") != "completed":
        raise ValueError("Only a completed run record can be finalized")
    artifacts = record.get("artifact_paths")
    if not isinstance(artifacts, list) or not artifacts or not all(
        isinstance(value, str) and value for value in artifacts
    ):
        raise ValueError("Completed run must already contain non-empty artifact_paths")
    for field in ("started_at", "finished_at"):
        value = record.get(field)
        if not isinstance(value, str) or not value:
            raise ValueError(f"Completed run must already contain a non-empty {field}")
    present = [field for field in FINALIZATION_FIELDS if field in record]
    if present:
        raise ValueError(
            "Refusing to overwrite existing finalization fields: " + ", ".join(present)
        )


def target_validation_errors(
    root: Path,
    *,
    manifest_path: Path,
    freeze_path: Path,
    record_path: Path,
    record: dict[str, object],
    case_id: str,
    experiment_id: str,
) -> list[str]:
    """Validate one target and its prerequisites, deliberately excluding pair checks."""
    validator = TrainingValidator(root)
    validator.validate_schemas()
    if validator.errors:
        return validator.errors

    manifest = validator.load_json(manifest_path)
    if manifest is None:
        return validator.errors
    validator.schema_check("case", manifest_path, manifest)
    validator.check_no_leaks(manifest_path, manifest)
    validator.cases[case_id] = (manifest_path, manifest)

    freeze = validator.load_json(freeze_path)
    if freeze is None:
        return validator.errors
    validator.validate_freeze(freeze_path, freeze)
    if (case_id, experiment_id) not in validator.freezes:
        return validator.errors

    validator.validate_run(record_path, record)
    return validator.errors


def atomic_write(path: Path, payload: bytes) -> None:
    """Replace one file atomically, leaving no partial JSON on failure."""
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{path.name}.", suffix=".tmp", dir=path.parent
    )
    temporary_path = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary_path, path)
    finally:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass


def encode_json(data: dict[str, object]) -> bytes:
    return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def finalize(args: argparse.Namespace) -> str:
    if not SLUG_RE.fullmatch(args.case_id) or not SLUG_RE.fullmatch(args.experiment_id):
        raise ValueError(
            "case_id and experiment_id must be lowercase hyphenated identifiers"
        )
    if args.repetition < 1:
        raise ValueError("repetition must be positive")
    if args.body_chars < 0:
        raise ValueError("--body-chars cannot be negative")

    question_counts = parse_question_counts(args.question_chars)
    audits = parse_audits(args.audit)
    audit_evidence = parse_audit_evidence(args.audit_evidence, audits)
    blockers = normalized_unique_strings(args.blocker, "--blocker")
    deviations = normalized_unique_strings(args.deviation, "--deviation")
    if blockers and audits["completion"] == "pass":
        raise ValueError("Completion audit cannot pass while blockers remain")

    root = args.repo_root.resolve()
    if not root.is_dir():
        raise ValueError("Repository root does not exist or is not a directory")
    manifest_rel = f"evals/benchmarks/{args.case_id}/manifest.json"
    freeze_rel = f"evals/records/{args.case_id}/{args.experiment_id}/freeze.json"
    record_rel = (
        f"evals/records/{args.case_id}/{args.experiment_id}/runs/"
        f"{args.arm}-r{args.repetition}.json"
    )
    manifest_path = safe_repo_path(root, manifest_rel)
    freeze_path = safe_repo_path(root, freeze_rel)
    record_path = safe_repo_path(root, record_rel)
    for label, path in (
        ("case manifest", manifest_path),
        ("freeze", freeze_path),
        ("run record", record_path),
    ):
        if not path.is_file():
            raise FileNotFoundError(f"Canonical {label} does not exist")
        if path.is_symlink():
            raise ValueError(f"Refusing to use a symlinked canonical {label}")

    manifest = read_json(manifest_path)
    question_ids = manifest_question_ids(manifest, args.case_id)
    validate_question_coverage(question_counts, question_ids)

    record = read_json(record_path)
    original_bytes = record_path.read_bytes()
    assert_canonical_record(
        record,
        case_id=args.case_id,
        experiment_id=args.experiment_id,
        arm=args.arm,
        repetition=args.repetition,
    )
    output_path = record.get("output_path")
    if not isinstance(output_path, str):
        raise ValueError("Run record output_path must be a repository-relative path")
    for field, value in audit_evidence.items():
        if value is None:
            continue
        if not is_within(value, output_path):
            raise ValueError(
                f"Audit evidence for {field} must stay inside the run output"
            )
        evidence_path = safe_repo_path(root, value)
        if not evidence_path.is_file() or evidence_path.is_symlink():
            raise ValueError(
                f"Audit evidence for {field} is missing or symlinked: {value}"
            )
    record.update(
        {
            "body_chinese_characters": args.body_chars,
            "question_character_counts": question_counts,
            "completion_blockers": blockers,
            "deviations": deviations,
            "audits": audits,
            "audit_evidence": audit_evidence,
        }
    )

    errors = target_validation_errors(
        root,
        manifest_path=manifest_path,
        freeze_path=freeze_path,
        record_path=record_path,
        record=record,
        case_id=args.case_id,
        experiment_id=args.experiment_id,
    )
    if errors:
        raise ValueError("Target record failed TrainingValidator: " + " | ".join(errors))

    atomic_write(record_path, encode_json(record))
    try:
        persisted = read_json(record_path)
        errors = target_validation_errors(
            root,
            manifest_path=manifest_path,
            freeze_path=freeze_path,
            record_path=record_path,
            record=persisted,
            case_id=args.case_id,
            experiment_id=args.experiment_id,
        )
        if errors:
            raise ValueError(" | ".join(errors))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        atomic_write(record_path, original_bytes)
        raise ValueError(
            f"Post-write TrainingValidator check failed; original record restored ({exc})"
        ) from exc
    return record_rel


def main() -> int:
    args = parse_args()
    try:
        record_rel = finalize(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    print(f"Finalized training run: {record_rel}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
