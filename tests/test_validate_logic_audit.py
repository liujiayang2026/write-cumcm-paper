from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "src" / "write-cumcm-paper" / "scripts" / "audit_logic.py"
SCHEMA = ROOT / "src" / "write-cumcm-paper" / "assets" / "logic-audit.schema.json"
NODES = [
    "requirement", "data", "variables", "assumptions", "model", "derivation",
    "solution", "result", "interpretation", "direct_answer", "validation",
]
LINKS = [
    "requirement_to_model", "data_to_variables", "variables_to_derivation",
    "assumptions_to_model", "model_to_solution", "solution_to_result",
    "result_to_interpretation", "interpretation_to_answer", "validation_to_claim",
]


def check(item_id: str, status: str = "pass") -> dict[str, object]:
    return {"id": item_id, "status": status, "locations": ["第5节"], "rationale": "内容明确且可定位"}


def report() -> dict[str, object]:
    return {
        "schema_version": 1,
        "overall_status": "pass",
        "questions": [{
            "id": "q1", "status": "pass",
            "nodes": [check(item) for item in NODES],
            "links": [check(item) for item in LINKS],
            "defects": [], "summary": "逻辑链闭合"
        }],
        "global_defects": [],
        "summary": "通过"
    }


class LogicAuditValidationTests(unittest.TestCase):
    def run_validator(self, payload: dict[str, object]) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "audit.json"
            path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            return subprocess.run(
                [sys.executable, str(SCRIPT), str(path), "--schema", str(SCHEMA), "--questions", "q1"],
                check=False, capture_output=True, text=True, encoding="utf-8", errors="replace"
            )

    def test_complete_pass_report_is_valid(self) -> None:
        result = self.run_validator(report())
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_missing_node_is_rejected(self) -> None:
        payload = report()
        payload["questions"][0]["nodes"].pop()
        result = self.run_validator(payload)
        self.assertEqual(result.returncode, 1)

    def test_bounded_is_limited_to_validation(self) -> None:
        payload = report()
        payload["questions"][0]["nodes"][0]["status"] = "bounded"
        result = self.run_validator(payload)
        self.assertEqual(result.returncode, 1)
        self.assertIn("cannot use bounded", result.stdout)

    def test_failed_link_requires_severe_defect_and_failed_status(self) -> None:
        payload = report()
        payload["questions"][0]["links"][4]["status"] = "fail"
        payload["questions"][0]["status"] = "fail"
        payload["overall_status"] = "fail"
        result = self.run_validator(payload)
        self.assertEqual(result.returncode, 1)
        self.assertIn("no blocking or major defect", result.stdout)

    def test_consistent_failure_is_valid(self) -> None:
        payload = report()
        question = payload["questions"][0]
        question["links"][4]["status"] = "fail"
        question["status"] = "fail"
        question["defects"] = [{
            "id": "L-001", "severity": "major", "question": "q1",
            "location": "5.3节与5.4节之间", "broken_link": "model_to_solution",
            "problem": "模型直接跳到结果", "required_repair": "补充求解步骤",
            "evidence_needed": ["最终脚本"]
        }]
        payload["overall_status"] = "fail"
        result = self.run_validator(payload)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
