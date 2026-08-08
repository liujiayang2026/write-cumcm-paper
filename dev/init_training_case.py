#!/usr/bin/env python3
"""Initialize an isolated, paired-evaluation training case."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


CASE_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
PROBLEM_TYPES = (
    "optimization-scheduling",
    "physics-mechanism",
    "time-series-forecasting",
    "multi-criteria-decision",
    "graph-network-routing",
    "classification-clustering",
    "multi-objective-optimization",
    "data-analysis-statistics",
)
INPUT_DIRS = (
    "problem",
    "data",
    "notes",
    "code",
    "results",
    "figures",
    "references",
)
DEFAULT_DELIVERABLES = ("paper", "machine-results", "verification-evidence")


def write_json(path: Path, data: dict[str, object]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def repo_path(root: Path, value: str) -> Path:
    path = root.joinpath(*value.split("/"))
    resolved_root = root.resolve()
    resolved_path = path.resolve()
    if not resolved_path.is_relative_to(resolved_root):
        raise ValueError(f"Path escapes repository: {value}")
    return path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id", help="lowercase hyphenated case identifier")
    parser.add_argument("--title", required=True)
    parser.add_argument(
        "--source-group",
        help="shared lowercase slug for variants that must remain in one split; defaults to case_id",
    )
    parser.add_argument(
        "--split", choices=("train", "validation", "holdout"), default="train"
    )
    parser.add_argument(
        "--problem-type",
        action="append",
        dest="problem_types",
        required=True,
        choices=PROBLEM_TYPES,
        help="repeat for hybrid cases",
    )
    parser.add_argument(
        "--deliverable",
        action="append",
        dest="deliverables",
        help="repeat to override the default deliverable contract",
    )
    parser.add_argument(
        "--minimum-body-chars",
        type=int,
        default=0,
        help="optional user-specified body-character gate (default: disabled)",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help=argparse.SUPPRESS,
    )
    return parser.parse_args()


def initialize_case(args: argparse.Namespace) -> list[str]:
    if not CASE_ID_RE.fullmatch(args.case_id):
        raise ValueError("case_id must contain lowercase letters, digits, and hyphens")
    source_group = args.source_group or args.case_id
    if not CASE_ID_RE.fullmatch(source_group):
        raise ValueError("source_group must contain lowercase letters, digits, and hyphens")
    if args.minimum_body_chars < 0:
        raise ValueError("minimum-body-chars must be non-negative")
    problem_types = list(dict.fromkeys(args.problem_types))
    if any(value not in PROBLEM_TYPES for value in problem_types):
        raise ValueError("problem types must come from the controlled enumeration")
    deliverables = list(dict.fromkeys(args.deliverables or DEFAULT_DELIVERABLES))
    if any(not CASE_ID_RE.fullmatch(value) for value in deliverables):
        raise ValueError("deliverables must be lowercase hyphenated identifiers")

    root = args.repo_root.resolve()
    template_root = root / "evals" / "templates"
    manifest_template = json.loads(
        (template_root / "case-manifest.template.json").read_text(encoding="utf-8")
    )
    rubric_template = json.loads(
        (template_root / "rubric.template.json").read_text(encoding="utf-8")
    )

    benchmark_rel = f"evals/benchmarks/{args.case_id}"
    input_rel = f"practice/{args.case_id}/input"
    grader_rel = f"practice/{args.case_id}/grader-only"
    manifest_rel = f"{benchmark_rel}/manifest.json"
    prompt_rel = f"{benchmark_rel}/prompt.md"
    if args.split == "holdout":
        rubric_rel = f"{grader_rel}/rubric.json"
    else:
        rubric_rel = f"{benchmark_rel}/rubric.json"

    protected = (manifest_rel, prompt_rel, rubric_rel)
    conflicts = [value for value in protected if repo_path(root, value).exists()]
    if conflicts:
        raise FileExistsError(
            "Refusing to overwrite initialized files: " + ", ".join(conflicts)
        )

    for name in INPUT_DIRS:
        repo_path(root, f"{input_rel}/{name}").mkdir(parents=True, exist_ok=True)
    repo_path(root, grader_rel).mkdir(parents=True, exist_ok=True)

    manifest = dict(manifest_template)
    manifest.update(
        {
            "id": args.case_id,
            "title": args.title,
            "source_group": source_group,
            "split": args.split,
            "problem_types": problem_types,
            "minimum_body_chinese_characters": args.minimum_body_chars,
            "runner_context": {
                "prompt_path": prompt_rel,
                "material_paths": [input_rel],
            },
            "grader_only_paths": list(dict.fromkeys((rubric_rel, grader_rel))),
            "rubric_path": rubric_rel,
            "required_deliverables": deliverables,
            "notes": [
                "Replace the competition and question placeholders before freezing.",
                "Freeze the case before either arm runs.",
                "Never add grader-only paths to the generation context.",
            ],
        }
    )
    rubric = dict(rubric_template)
    rubric["id"] = f"{args.case_id}-rubric-v1"
    rubric["title"] = f"{args.title} case rubric v1"

    write_json(repo_path(root, manifest_rel), manifest)
    write_json(repo_path(root, rubric_rel), rubric)
    prompt_path = repo_path(root, prompt_rel)
    prompt_path.parent.mkdir(parents=True, exist_ok=True)
    prompt_path.write_text(
        "# Training prompt\n\n"
        "TRAINING_CONTEXT_BOUNDARY_V1\n\n"
        "Use only the declared runner-context materials and the current output "
        "directory. Apart from any Skill activated by the harness, do not inspect "
        "repository source, grader-only material, evaluation records, or another "
        "arm's output.\n\n"
        "Replace this paragraph with the exact task shared by both experiment arms; "
        "retain the boundary above.\n",
        encoding="utf-8",
        newline="\n",
    )
    return [manifest_rel, prompt_rel, rubric_rel, input_rel, grader_rel]


def main() -> int:
    args = parse_args()
    try:
        created = initialize_case(args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 2
    print(f"Initialized {args.case_id} ({args.split})")
    for value in created:
        print(f"  {value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
