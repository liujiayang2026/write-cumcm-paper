"""Verify the blind lock, then materialize canonical experiment scorecards."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default="2x2-v2")
    parser.add_argument(
        "--blind-root", default="outputs/blind-grading/2x2-v2"
    )
    parser.add_argument(
        "--map",
        dest="map_path",
        default="practice/cumcm-2017-b/experiment-admin/blind-map-2x2-v2.json",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    repo = Path(__file__).resolve().parents[1]
    experiment = args.experiment
    blind_root_relative = Path(args.blind_root)
    blind_root = repo / blind_root_relative
    lock = json.loads((blind_root / "scorecard-lock.json").read_text(encoding="utf-8"))

    locked_codes = set()
    for entry in lock["entries"]:
        code = entry["anonymous_code"]
        path = blind_root / code / "blind-scorecard.json"
        if path.stat().st_size != entry["size"] or sha256(path) != entry["sha256"]:
            raise SystemExit(f"Blind scorecard changed after lock: {code}")
        locked_codes.add(code)

    mapping = json.loads((repo / args.map_path).read_text(encoding="utf-8"))
    if mapping.get("experiment_id") != experiment:
        raise SystemExit("Blind map experiment id does not match --experiment")
    assignments = {item["anonymous_code"]: item for item in mapping["assignments"]}
    if set(assignments) != locked_codes:
        raise SystemExit("Blind map and locked scorecards do not contain the same anonymous codes")

    cross_rubric_path = repo / "evals" / "rubrics" / "cross-case-v1.json"
    cross_rubric = json.loads(cross_rubric_path.read_text(encoding="utf-8"))

    for code in sorted(locked_codes):
        assignment = assignments[code]
        case_id = assignment["case_id"]
        arm = assignment["runner_arm"]
        repetition = int(assignment["repetition"])
        output_relative = Path("outputs") / "training" / case_id / experiment / f"{arm}-r{repetition}"
        package_relative = blind_root_relative / code

        def evidence_path(value: str) -> str:
            path = Path(value)
            parts = path.parts
            if parts and parts[0] == "submission":
                return (output_relative / Path(*parts[1:])).as_posix()
            if len(parts) >= 2 and parts[0] == "grader-context" and parts[1] == "input":
                return (Path("practice") / case_id / "input" / Path(*parts[2:])).as_posix()
            if value == "grader-context/rubric.json":
                return (Path("evals") / "benchmarks" / case_id / "rubric.json").as_posix()
            if value == "grader-context/cross-case-rubric.json":
                return Path("evals/rubrics/cross-case-v1.json").as_posix()
            return (package_relative / path).as_posix()

        blind = json.loads((blind_root / code / "blind-scorecard.json").read_text(encoding="utf-8"))
        rubric_path = repo / "evals" / "benchmarks" / case_id / "rubric.json"
        checks = []
        for item in blind["checks"]:
            copied = dict(item)
            copied["evidence_paths"] = [evidence_path(path) for path in item["evidence_paths"]]
            checks.append(copied)
        hard_failures = []
        for item in blind["hard_failures"]:
            copied = dict(item)
            copied["evidence_paths"] = [evidence_path(path) for path in item["evidence_paths"]]
            hard_failures.append(copied)
        cross_paths = []
        for item in blind["cross_case_checks"]:
            for value in item["evidence_paths"]:
                transformed = evidence_path(value)
                if transformed not in cross_paths:
                    cross_paths.append(transformed)

        record_relative = (
            Path("evals")
            / "records"
            / case_id
            / experiment
            / "runs"
            / f"{arm}-r{repetition}.json"
        )
        run_record = json.loads((repo / record_relative).read_text(encoding="utf-8"))
        scorecard = {
            "schema_version": 1,
            "case_id": case_id,
            "experiment_id": experiment,
            "split": run_record["split"],
            "arm": arm,
            "repetition": repetition,
            "run_record_path": record_relative.as_posix(),
            "rubric_id": blind["rubric_id"],
            "rubric_sha256": sha256(rubric_path),
            "grader": blind["grader"],
            "graded_at": blind["graded_at"],
            "checks": checks,
            "hard_failures": hard_failures,
            "raw_total": blind["raw_total"],
            "final_score": blind["final_score"],
            "valid_for_comparison": blind["valid_for_comparison"],
            "blind_grading": True,
            "cross_case_rubric_id": cross_rubric["id"],
            "cross_case_rubric_sha256": sha256(cross_rubric_path),
            "cross_case_score": blind["cross_case_score"],
            "cross_case_evidence_paths": cross_paths,
            "cross_case_rationale": blind["cross_case_rationale"],
            "failure_ids": [],
        }
        target = repo / "evals" / "records" / case_id / experiment / "scorecards" / f"{arm}-r{repetition}.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(scorecard, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(f"Unblinded and materialized {len(locked_codes)} locked scorecards")


if __name__ == "__main__":
    main()
