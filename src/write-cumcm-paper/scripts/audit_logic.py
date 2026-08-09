#!/usr/bin/env python3
"""Validate a fresh-agent CUMCM paper logic audit."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import jsonschema

NODE_IDS = {"requirement", "data", "variables", "assumptions", "model", "derivation", "solution", "result", "interpretation", "direct_answer", "validation"}
LINK_IDS = {"requirement_to_model", "data_to_variables", "variables_to_derivation", "assumptions_to_model", "model_to_solution", "solution_to_result", "result_to_interpretation", "interpretation_to_answer", "validation_to_claim"}
BOUNDED_IDS = {"validation", "validation_to_claim"}


def load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def by_id(items: list[dict[str, object]], label: str, errors: list[str]) -> dict[str, dict[str, object]]:
    result: dict[str, dict[str, object]] = {}
    for item in items:
        item_id = str(item["id"])
        if item_id in result:
            errors.append(f"{label} contains duplicate id: {item_id}")
        result[item_id] = item
    return result


def semantic_errors(report: dict[str, object], expected_questions: list[str]) -> list[str]:
    errors: list[str] = []
    questions = by_id(report["questions"], "questions", errors)
    if set(questions) != set(expected_questions):
        errors.append(f"question ids must match exactly: expected {expected_questions}, got {sorted(questions)}")

    defect_ids: set[str] = set()
    severe_global = False
    for defect in report["global_defects"]:
        defect_id = str(defect["id"])
        if defect_id in defect_ids:
            errors.append(f"duplicate defect id: {defect_id}")
        defect_ids.add(defect_id)
        severe_global |= defect["severity"] in {"blocking", "major"}

    passed: list[bool] = []
    for question_id, question in questions.items():
        nodes = by_id(question["nodes"], f"{question_id}.nodes", errors)
        links = by_id(question["links"], f"{question_id}.links", errors)
        if set(nodes) != NODE_IDS:
            errors.append(f"{question_id}.nodes must contain every required node exactly once")
        if set(links) != LINK_IDS:
            errors.append(f"{question_id}.links must contain every required link exactly once")

        failed_check = False
        for check_id, check in {**nodes, **links}.items():
            if check["status"] == "bounded" and check_id not in BOUNDED_IDS:
                errors.append(f"{question_id}.{check_id} cannot use bounded")
            failed_check |= check["status"] == "fail"

        severe_defect = False
        for defect in question["defects"]:
            defect_id = str(defect["id"])
            if defect_id in defect_ids:
                errors.append(f"duplicate defect id: {defect_id}")
            defect_ids.add(defect_id)
            if defect["question"] != question_id:
                errors.append(f"{defect_id} question must be {question_id}")
            severe_defect |= defect["severity"] in {"blocking", "major"}

        question_passed = not failed_check and not severe_defect
        passed.append(question_passed)
        expected = "pass" if question_passed else "fail"
        if question["status"] != expected:
            errors.append(f"{question_id}.status must be {expected} from checks and defects")
        if failed_check and not severe_defect:
            errors.append(f"{question_id} has a failed check but no blocking or major defect")
        if severe_defect and not failed_check:
            errors.append(f"{question_id} has a blocking or major defect but no failed check")

    expected = "pass" if all(passed) and not severe_global else "fail"
    if report["overall_status"] != expected:
        errors.append(f"overall_status must be {expected}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    parser.add_argument("--schema", type=Path, default=Path(__file__).resolve().parents[1] / "assets" / "logic-audit.schema.json")
    parser.add_argument("--questions", nargs="+", required=True)
    parser.add_argument("--require-pass", action="store_true")
    args = parser.parse_args()
    try:
        report = load(args.report)
        schema = load(args.schema)
        jsonschema.Draft202012Validator(schema).validate(report)
        errors = semantic_errors(report, args.questions)
        if args.require_pass and report["overall_status"] != "pass":
            errors.append("logic audit did not pass")
    except (OSError, UnicodeError, json.JSONDecodeError, jsonschema.ValidationError, TypeError, KeyError) as exc:
        print(f"ERROR: {exc}")
        return 1
    for error in errors:
        print(f"ERROR: {error}")
    if errors:
        print(f"Logic audit invalid: {len(errors)} error(s)")
        return 1
    print(f"Logic audit valid: status={report['overall_status']}, questions={len(args.questions)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
