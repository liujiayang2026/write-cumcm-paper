#!/usr/bin/env python3
"""Summarize comparable train/validation pairs without loading holdout records."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from statistics import median, pvariance
from typing import Any

from validate_training_records import AUDIT_FIELDS, TrainingValidator


ELIGIBLE_SPLITS = {"train", "validation"}
CLOSED_FAILURE_STATUSES = {"verified", "wont-fix"}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def rounded(value: float) -> float:
    return round(value, 4)


def mean(values: list[float]) -> float | None:
    return rounded(sum(values) / len(values)) if values else None


def middle(values: list[float]) -> float | None:
    return rounded(float(median(values))) if values else None


def minimum(values: list[float]) -> float | None:
    return rounded(min(values)) if values else None


def rate(values: list[bool]) -> float | None:
    return rounded(sum(values) / len(values)) if values else None


def new_bucket() -> dict[str, Any]:
    return {
        "case_ids": set(),
        "frozen_experiments": set(),
        "expected_pairs": set(),
        "completed_pairs": set(),
        "terminal_run_failures": [],
        "experiments": set(),
        "no_skill": [],
        "with_skill": [],
        "deltas": [],
        "hard_failures": [],
        "audits": {field: [] for field in AUDIT_FIELDS},
        "unclosed_failures": set(),
    }


def finish_bucket(bucket: dict[str, Any]) -> dict[str, object]:
    no_skill = bucket["no_skill"]
    with_skill = bucket["with_skill"]
    deltas = bucket["deltas"]
    expected_pairs = len(bucket["expected_pairs"])
    terminal_run_failures = bucket["terminal_run_failures"]
    return {
        "case_count": len(bucket["case_ids"]),
        "frozen_experiments": len(bucket["frozen_experiments"]),
        "expected_paired_repetitions": expected_pairs,
        "terminal_runs": len(terminal_run_failures),
        "failed_runs": sum(terminal_run_failures),
        "run_failure_rate": rate(terminal_run_failures),
        "completed_pair_rate": (
            rounded(len(bucket["completed_pairs"]) / expected_pairs)
            if expected_pairs
            else None
        ),
        "valid_scored_pair_rate": (
            rounded(len(deltas) / expected_pairs) if expected_pairs else None
        ),
        "paired_experiments": len(bucket["experiments"]),
        "paired_repetitions": len(deltas),
        "scored_runs": len(no_skill) + len(with_skill),
        "mean_no_skill": mean(no_skill),
        "median_no_skill": middle(no_skill),
        "min_no_skill": minimum(no_skill),
        "mean_with_skill": mean(with_skill),
        "median_with_skill": middle(with_skill),
        "min_with_skill": minimum(with_skill),
        "mean_delta": mean(deltas),
        "median_delta": middle(deltas),
        "min_delta": minimum(deltas),
        "hard_failure_rate": rate(bucket["hard_failures"]),
        "audit_pass_rates": {
            field: rate(bucket["audits"][field]) for field in AUDIT_FIELDS
        },
        "delta_variance": (
            rounded(float(pvariance(deltas))) if len(deltas) >= 2 else None
        ),
        "unclosed_high_critical_failures": sorted(bucket["unclosed_failures"]),
    }


def score_value(scorecard: dict[str, object]) -> float | None:
    value = scorecard.get("cross_case_score")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def build_summary(root: Path, validator: TrainingValidator) -> dict[str, object]:
    del root  # All inputs come from the already filtered and validated index.
    split_buckets = {split: new_bucket() for split in sorted(ELIGIBLE_SPLITS)}
    type_buckets: dict[str, dict[str, Any]] = {}
    split_type_buckets: dict[str, dict[str, dict[str, Any]]] = {
        split: {} for split in sorted(ELIGIBLE_SPLITS)
    }
    case_types: dict[str, list[str]] = {}

    def targets_for(split: str, case_id: str) -> list[dict[str, Any]]:
        targets = [split_buckets[split]]
        for problem_type in case_types.get(case_id, []):
            targets.append(type_buckets[problem_type])
            targets.append(split_type_buckets[split][problem_type])
        return targets

    for case_id, (_, case) in sorted(validator.cases.items()):
        split = case.get("split")
        problem_types = case.get("problem_types")
        if split not in ELIGIBLE_SPLITS or not isinstance(problem_types, list):
            continue
        clean_types = [value for value in problem_types if isinstance(value, str)]
        case_types[case_id] = clean_types
        split_buckets[split]["case_ids"].add(case_id)
        for problem_type in clean_types:
            bucket = type_buckets.setdefault(problem_type, new_bucket())
            bucket["case_ids"].add(case_id)
            split_bucket = split_type_buckets[split].setdefault(
                problem_type, new_bucket()
            )
            split_bucket["case_ids"].add(case_id)

    for (case_id, experiment_id), (_, frozen) in sorted(validator.freezes.items()):
        split = frozen.get("split")
        protocol = frozen.get("protocol")
        repetitions = protocol.get("repetitions") if isinstance(protocol, dict) else None
        if split not in ELIGIBLE_SPLITS or not isinstance(repetitions, int):
            continue
        for bucket in targets_for(split, case_id):
            bucket["frozen_experiments"].add((case_id, experiment_id))
            for repetition in range(1, repetitions + 1):
                bucket["expected_pairs"].add(
                    (case_id, experiment_id, repetition)
                )

    terminal_grouped: dict[
        tuple[str, str, str, int], dict[str, str]
    ] = defaultdict(dict)
    for (case_id, experiment_id, arm, repetition), (_, run) in sorted(
        validator.runs.items()
    ):
        split = run.get("split")
        status = run.get("status")
        if split not in ELIGIBLE_SPLITS:
            continue
        if status in {"completed", "failed"}:
            terminal_grouped[(split, case_id, experiment_id, repetition)][
                arm
            ] = status
            for bucket in targets_for(split, case_id):
                bucket["terminal_run_failures"].append(status == "failed")
    for (split, case_id, experiment_id, repetition), arms in sorted(
        terminal_grouped.items()
    ):
        if arms == {"no-skill": "completed", "with-skill": "completed"}:
            for bucket in targets_for(split, case_id):
                bucket["completed_pairs"].add(
                    (case_id, experiment_id, repetition)
                )

    open_failures: set[str] = set()
    unclosed_failures: set[str] = set()
    for failure_id, (_, failure) in sorted(validator.failures.items()):
        split = failure.get("split")
        case_id = failure.get("case_id")
        status = failure.get("status")
        if split not in ELIGIBLE_SPLITS or not isinstance(case_id, str):
            continue
        if status == "open":
            open_failures.add(failure_id)
        is_unclosed_severe = (
            failure.get("severity") in {"high", "critical"}
            and status not in CLOSED_FAILURE_STATUSES
        )
        if not is_unclosed_severe:
            continue
        unclosed_failures.add(failure_id)
        split_buckets[split]["unclosed_failures"].add(failure_id)
        for problem_type in case_types.get(case_id, []):
            type_buckets[problem_type]["unclosed_failures"].add(failure_id)
            split_type_buckets[split][problem_type]["unclosed_failures"].add(
                failure_id
            )

    grouped: dict[tuple[str, str, str, int], dict[str, dict[str, object]]] = defaultdict(dict)
    for key, (_, scorecard) in validator.scorecards.items():
        case_id, experiment_id, arm, repetition = key
        split = scorecard.get("split")
        if (
            split not in ELIGIBLE_SPLITS
            or scorecard.get("valid_for_comparison") is not True
            or scorecard.get("blind_grading") is not True
            or score_value(scorecard) is None
        ):
            continue
        grouped[(split, case_id, experiment_id, repetition)][arm] = scorecard

    for (split, case_id, experiment_id, repetition), arms in sorted(grouped.items()):
        if set(arms) != {"no-skill", "with-skill"}:
            continue
        no_skill = score_value(arms["no-skill"])
        with_skill = score_value(arms["with-skill"])
        if no_skill is None or with_skill is None:
            continue
        for bucket in targets_for(split, case_id):
            bucket["experiments"].add((case_id, experiment_id))
            bucket["no_skill"].append(no_skill)
            bucket["with_skill"].append(with_skill)
            bucket["deltas"].append(with_skill - no_skill)
            for arm in ("no-skill", "with-skill"):
                scorecard = arms[arm]
                hard = scorecard.get("hard_failures")
                triggered = isinstance(hard, list) and any(
                    item.get("triggered") is True
                    for item in hard
                    if isinstance(item, dict)
                )
                bucket["hard_failures"].append(triggered)
                run_item = validator.runs.get(
                    (case_id, experiment_id, arm, repetition)
                )
                audits = run_item[1].get("audits") if run_item else None
                if isinstance(audits, dict):
                    for field in AUDIT_FIELDS:
                        status = audits.get(field)
                        if status in {"pass", "fail"}:  # N/A has no denominator.
                            bucket["audits"][field].append(status == "pass")

    return {
        "schema_version": 1,
        "generated_at": utc_now(),
        "holdout_excluded": True,
        "splits": {
            split: finish_bucket(split_buckets[split])
            for split in ("train", "validation")
        },
        "problem_types": {
            problem_type: finish_bucket(type_buckets[problem_type])
            for problem_type in sorted(type_buckets)
        },
        "problem_types_by_split": {
            split: {
                problem_type: finish_bucket(bucket)
                for problem_type, bucket in sorted(split_type_buckets[split].items())
            }
            for split in ("train", "validation")
        },
        "open_failures": sorted(open_failures),
        "unclosed_high_critical_failures": sorted(unclosed_failures),
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default="evals/training-summary.json",
        help="repository-relative JSON output path",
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
    root = args.repo_root.resolve()
    output = Path(args.output)
    if output.is_absolute() or ".." in output.parts:
        print("ERROR: output must be a repository-relative path")
        return 2
    output_path = root / output
    if not output_path.resolve().is_relative_to(root):
        print("ERROR: output escapes the repository")
        return 2

    validator = TrainingValidator(
        root,
        include_splits=set(ELIGIBLE_SPLITS),
        validate_existing_summary=False,
    )
    validator.run()
    if validator.errors:
        for error in validator.errors:
            print(f"ERROR: {error}")
        print("Refusing to summarize invalid training records")
        return 1

    summary = build_summary(root, validator)
    validator.schema_check("summary", output_path, summary)
    validator.check_no_leaks(output_path, summary)
    if validator.errors:
        for error in validator.errors:
            print(f"ERROR: {error}")
        print("Refusing to write an invalid training summary")
        return 1
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"Wrote leak-safe training summary to {output.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
