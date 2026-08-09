#!/usr/bin/env python3
"""Create a process-only CUMCM human modeling intake workspace."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--package-id", required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--questions", nargs="+", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", args.package_id):
        parser.error("--package-id must be a lowercase slug")
    if len(set(args.questions)) != len(args.questions) or any(
        not re.fullmatch(r"q[1-9][0-9]*", item) for item in args.questions
    ):
        parser.error("--questions must be unique identifiers such as q1 q2")

    destination = args.destination.resolve()
    if destination.exists():
        parser.error(f"refusing to overwrite existing path: {destination}")
    destination.mkdir(parents=True)
    guide = Path(__file__).resolve().parents[1] / "assets" / "human-process-guide.md"
    shutil.copyfile(guide, destination / "PROCESS_GUIDE.md")
    for role in ("problem", "attachments", "external"):
        (destination / "source" / role).mkdir(parents=True)
    for role in ("notes", "data", "code", "results", "figures"):
        (destination / "process" / "common" / role).mkdir(parents=True)
    staging = destination / "process" / "_staging"
    staging.mkdir(parents=True)
    (staging / "README.md").write_text(
        "# Process staging area\n\n"
        "Path: `process/_staging/`.\n\n"
        "Drop loose or hard-to-classify process files here when humans cannot keep up "
        "with the route-centered skeleton during live modeling.\n\n"
        "Before finalization, an intake-organizer Agent must inspect the file contents, "
        "move each item into `source/`, `process/common/`, or the relevant "
        "`process/qN/` directory, and record the original path, destination, and reason "
        "in `classification-log.md`. Do not treat a staging filename as evidence that "
        "a route was adopted.\n",
        encoding="utf-8",
    )
    for question_id in args.questions:
        for role in ("inbox", "routes", "comparisons", "decisions"):
            (destination / "process" / question_id / role).mkdir(parents=True)
        (destination / "process" / question_id / "README.md").write_text(
            f"# {question_id.upper()} process index\n\n"
            "- Question requirement:\n"
            "- Current candidate routes:\n"
            "- Known conflicts:\n"
            "- Explicit human decisions:\n\n"
            "Create one `routes/rNN-short-name/` directory per materially different route. "
            "Keep each route's model, code, runs, results, figures, validation, and logs together.\n",
            encoding="utf-8",
        )

    (destination / "README.md").write_text(
        "# Human modeling intake\n\n"
        "Humans provide only `source/` and `process/`. The finalizer Skill inventories "
        "them and generates `final/` for human review. Do not create or hand-curate "
        "`final/` in this intake stage.\n\n"
        "Read `PROCESS_GUIDE.md` before adding materials. It explains every directory "
        "and provides route, run, comparison, and decision templates.\n",
        encoding="utf-8",
    )
    (destination / "process" / "README.md").write_text(
        "# Process index\n\n"
        "This directory is noncanonical. Record the global timeline, question dependencies, "
        "competing routes, failed attempts, and unresolved conflicts here.\n\n"
        "- `common/`: materials reused by two or more questions.\n"
        "- `_staging/`: temporary loose imports awaiting Agent classification.\n"
        "- `qN/inbox/`: unsorted imports awaiting classification.\n"
        "- `qN/routes/`: one self-contained directory per materially different solution route.\n"
        "- `qN/comparisons/`: explicit cross-route comparisons.\n"
        "- `qN/decisions/`: human decisions and reasons; never infer decisions from filenames.\n\n"
        "Nothing here may be used directly by the paper-writing Agent.\n",
        encoding="utf-8",
    )
    (destination / "process" / "common" / "README.md").write_text(
        "# Common process materials\n\n"
        "Place an artifact here only when it is genuinely shared by at least two questions. "
        "Question-specific materials belong inside that question's route directory.\n",
        encoding="utf-8",
    )
    intake = {
        "schema_version": 3,
        "package_id": args.package_id,
        "title": args.title,
        "intake_status": "intake",
        "human_supplies": ["source", "process"],
        "questions": args.questions,
        "source_files": [],
        "external_input_note": "[REQUIRED: describe official inputs stored outside this package]",
    }
    (destination / "human-process.json").write_text(
        json.dumps(intake, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Created process-only human intake: {destination}")
    print("Add source/process materials, complete human-process.json, then ask the Skill to finalize the package.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
