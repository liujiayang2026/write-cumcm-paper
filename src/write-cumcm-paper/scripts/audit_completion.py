#!/usr/bin/env python3
"""Audit the structured completion contract for CUMCM work."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any


MODES = {"writing", "analysis-and-paper", "verification"}
CODE_PLACEMENTS = {"appendix", "support", "both"}
EVIDENCE_STATUSES = {"已核对", "部分一致", "无法核对", "未验证", "材料冲突"}
QA_CHECKS = (
    "abstract_first_page",
    "abstract_first_paragraph_indent",
    "no_material_overflow",
    "equations_rendered",
    "figures_and_captions",
    "tables_and_captions",
    "appendix_readable",
    "page_numbers_continuous",
    "no_unintended_blank_pages",
    "no_identity_leakage",
)
MACHINE_RESULT_SUFFIXES = {".json", ".csv", ".tsv", ".xlsx", ".parquet"}
ROOT_KEYS = {
    "schema_version",
    "mode",
    "questions",
    "paper",
    "analysis",
    "verification",
    "evidence_map",
}
PAPER_KEYS = {
    "ruleset",
    "ruleset_source",
    "short_draft",
    "short_draft_reason",
    "tex",
    "pdf",
    "log",
    "aux",
    "main_pages",
    "code_placement",
    "ai_details_tex",
    "ai_details_pdf",
    "support_archive",
    "visual_qa",
    "logic_audit",
}
RUN_KEYS = {
    "entrypoint",
    "command",
    "working_directory",
    "exit_code",
    "run_log",
    "machine_results",
    "randomness",
    "random_seeds",
}
VERIFICATION_KEYS = RUN_KEYS | {"workspace_manifest"}
EVIDENCE_ROW_KEYS = {
    "id",
    "question",
    "claim",
    "source_artifacts",
    "validation_target",
    "validation_method",
    "validation_artifacts",
    "status",
    "gap_reason",
    "affected_conclusion",
}


def load_json(path: Path, label: str, errors: list[str]) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        errors.append(f"缺少{label}: {path}")
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"{label}无法读取: {exc}")
    return None


def reject_unknown_keys(
    mapping: dict[str, Any], allowed: set[str], label: str, errors: list[str]
) -> None:
    for key in sorted(set(mapping) - allowed):
        errors.append(f"{label}包含未知字段: {key}")


def nonempty_string(mapping: dict[str, Any], key: str, label: str, errors: list[str]) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label}缺少非空字段: {key}")
        return ""
    return value.strip()


def relative_file(
    base: Path,
    value: Any,
    label: str,
    errors: list[str],
    *,
    nonempty: bool = False,
) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label}必须是非空相对路径")
        return None
    relative = Path(value)
    if relative.is_absolute():
        errors.append(f"{label}不得使用绝对路径: {value}")
        return None
    path = (base / relative).resolve()
    task_root = base.parent.resolve()
    if not path.is_relative_to(task_root):
        errors.append(f"{label}越出任务根目录: {value}")
        return None
    if not path.is_file():
        errors.append(f"{label}不存在: {value}")
        return None
    if nonempty and path.stat().st_size == 0:
        errors.append(f"{label}为空文件: {value}")
        return None
    return path


def optional_relative_file(
    base: Path,
    value: Any,
    label: str,
    errors: list[str],
) -> Path | None:
    if value in (None, ""):
        return None
    return relative_file(base, value, label, errors)


def relative_directory(
    base: Path,
    value: Any,
    label: str,
    errors: list[str],
) -> Path | None:
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{label}必须是非空相对路径")
        return None
    relative = Path(value)
    if relative.is_absolute():
        errors.append(f"{label}不得使用绝对路径: {value}")
        return None
    path = (base / relative).resolve()
    if not path.is_relative_to(base.parent.resolve()):
        errors.append(f"{label}越出任务根目录: {value}")
        return None
    if not path.is_dir():
        errors.append(f"{label}不存在: {value}")
        return None
    return path


def string_list(value: Any, label: str, errors: list[str]) -> list[str]:
    if not isinstance(value, list) or not value or not all(
        isinstance(item, str) and item.strip() for item in value
    ):
        errors.append(f"{label}必须是非空字符串数组")
        return []
    return [item.strip() for item in value]


def audit_machine_result(path: Path, label: str, errors: list[str]) -> None:
    suffix = path.suffix.lower()
    if suffix not in MACHINE_RESULT_SUFFIXES:
        errors.append(f"{label}必须使用JSON、CSV、TSV、XLSX或Parquet")
        return
    try:
        if suffix == ".json":
            json.loads(path.read_text(encoding="utf-8"))
        elif suffix in {".csv", ".tsv"}:
            delimiter = "," if suffix == ".csv" else "\t"
            with path.open(encoding="utf-8-sig", newline="") as stream:
                rows = list(csv.reader(stream, delimiter=delimiter))
            if len(rows) < 2 or not any(cell.strip() for cell in rows[0]):
                errors.append(f"{label}必须包含表头和至少一行数据")
        elif suffix == ".xlsx" and not zipfile.is_zipfile(path):
            errors.append(f"{label}不是可读取的XLSX容器")
        elif path.stat().st_size == 0:
            errors.append(f"{label}为空文件")
    except (OSError, UnicodeError, json.JSONDecodeError, csv.Error) as exc:
        errors.append(f"{label}无法读取: {exc}")


def audit_evidence_map(
    path: Path,
    base: Path,
    questions: list[str],
    mode: str,
    errors: list[str],
) -> tuple[int, set[Path]]:
    payload = load_json(path, "证据映射", errors)
    if not isinstance(payload, dict):
        if payload is not None:
            errors.append("证据映射根节点必须是对象")
        return 0, set()
    reject_unknown_keys(payload, {"schema_version", "rows"}, "证据映射", errors)
    if payload.get("schema_version") != 1:
        errors.append("证据映射schema_version必须为1")
    rows = payload.get("rows")
    if not isinstance(rows, list) or not rows:
        errors.append("证据映射必须包含非空rows数组")
        return 0, set()

    seen_ids: set[str] = set()
    covered_questions: set[str] = set()
    source_paths: set[Path] = set()
    for index, value in enumerate(rows, start=1):
        label = f"证据映射第{index}行"
        if not isinstance(value, dict):
            errors.append(f"{label}必须是对象")
            continue
        reject_unknown_keys(value, EVIDENCE_ROW_KEYS, label, errors)
        row_id = nonempty_string(value, "id", label, errors)
        if row_id in seen_ids:
            errors.append(f"证据映射id重复: {row_id}")
        seen_ids.add(row_id)

        question = nonempty_string(value, "question", label, errors)
        if question not in questions and question != "global":
            errors.append(f"{label}引用了未声明的问题: {question}")
        elif question != "global":
            covered_questions.add(question)
        for key in (
            "claim",
            "validation_target",
            "validation_method",
            "affected_conclusion",
        ):
            nonempty_string(value, key, label, errors)

        for source in string_list(
            value.get("source_artifacts"), f"{label}.source_artifacts", errors
        ):
            if path_value := relative_file(base, source, f"{label}来源产物", errors):
                source_paths.add(path_value)

        artifacts_value = value.get("validation_artifacts", [])
        if not isinstance(artifacts_value, list) or not all(
            isinstance(item, str) and item.strip() for item in artifacts_value
        ):
            errors.append(f"{label}.validation_artifacts必须是字符串数组")
            artifacts: list[str] = []
        else:
            artifacts = [item.strip() for item in artifacts_value]
        for artifact in artifacts:
            relative_file(base, artifact, f"{label}验证产物", errors, nonempty=True)

        status = value.get("status")
        if status not in EVIDENCE_STATUSES:
            errors.append(f"{label}的status无效: {status}")
            continue
        gap_reason = value.get("gap_reason")
        has_gap = isinstance(gap_reason, str) and bool(gap_reason.strip())
        if status == "已核对" and not artifacts:
            errors.append(f"{label}标为已核对但没有验证产物")
        if status in {"部分一致", "无法核对", "材料冲突"}:
            if not artifacts:
                errors.append(f"{label}状态为{status}但没有定位产物")
            if not has_gap:
                errors.append(f"{label}状态为{status}但没有gap_reason")
        if status == "未验证" and not has_gap:
            errors.append(f"{label}标为未验证但没有gap_reason")
        if mode == "verification" and status == "未验证":
            errors.append(f"核验模式不允许未验证状态: {row_id}")

    for question in questions:
        if question not in covered_questions:
            errors.append(f"证据映射没有覆盖问题: {question}")
    return len(rows), source_paths


def audit_visual_qa(path: Path, errors: list[str]) -> None:
    payload = load_json(path, "视觉检查报告", errors)
    if not isinstance(payload, dict):
        if payload is not None:
            errors.append("视觉检查报告根节点必须是对象")
        return
    reject_unknown_keys(payload, {"checks", "notes"}, "视觉检查报告", errors)
    checks = payload.get("checks")
    if not isinstance(checks, dict):
        errors.append("视觉检查报告缺少checks对象")
        return
    for check in QA_CHECKS:
        if checks.get(check) is not True:
            errors.append(f"视觉检查未通过: {check}")
    for key in set(checks) - set(QA_CHECKS):
        errors.append(f"视觉检查报告包含未知检查项: {key}")


def audit_run_block(
    block: Any,
    allowed_keys: set[str],
    label: str,
    base: Path,
    source_paths: set[Path],
    errors: list[str],
) -> tuple[Path | None, list[Path], Path | None, Path | None]:
    if not isinstance(block, dict):
        errors.append(f"完成清单缺少{label}对象")
        return None, [], None, None
    reject_unknown_keys(block, allowed_keys, label, errors)
    entrypoint = relative_file(
        base, block.get("entrypoint"), f"{label}入口", errors, nonempty=True
    )
    if entrypoint and entrypoint.suffix.lower() in {".md", ".txt", ".log"}:
        errors.append(f"{label}入口不能只是文档或聊天日志")
    nonempty_string(block, "command", label, errors)
    working_directory = relative_directory(
        base,
        block.get("working_directory"),
        f"{label}工作目录",
        errors,
    )
    if block.get("exit_code") != 0:
        errors.append(f"{label}.exit_code必须为0")
    run_log = relative_file(
        base,
        block.get("run_log"),
        f"{label}运行日志",
        errors,
        nonempty=True,
    )

    result_values = string_list(
        block.get("machine_results"), f"{label}.machine_results", errors
    )
    results: list[Path] = []
    for index, value in enumerate(result_values, start=1):
        result = relative_file(
            base, value, f"{label}机器结果{index}", errors, nonempty=True
        )
        if result:
            results.append(result)
            audit_machine_result(result, f"{label}机器结果{index}", errors)

    randomness = block.get("randomness")
    seeds = block.get("random_seeds")
    if randomness not in {"deterministic", "stochastic"}:
        errors.append(f"{label}.randomness必须为deterministic或stochastic")
    if not isinstance(seeds, list) or not all(isinstance(seed, int) for seed in seeds):
        errors.append(f"{label}.random_seeds必须是整数数组")
    elif randomness == "stochastic" and not seeds:
        errors.append(f"{label}使用随机过程但没有记录随机种子")

    for artifact_label, artifact in (("入口", entrypoint), *(("机器结果", item) for item in results)):
        if artifact and artifact not in source_paths:
            errors.append(f"{label}{artifact_label}未被证据映射引用: {artifact.name}")
    return entrypoint, results, working_directory, run_log


def run_child_audit(command: list[str], label: str, errors: list[str]) -> None:
    completed = subprocess.run(
        command,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    print(f"--- {label} ---")
    if completed.stdout:
        print(completed.stdout.rstrip())
    if completed.stderr:
        print(completed.stderr.rstrip())
    if completed.returncode:
        errors.append(f"{label}未通过，退出码{completed.returncode}")


def audit_paper_delivery(
    paper: Any,
    base: Path,
    script_dir: Path,
    questions: list[str],
    errors: list[str],
) -> None:
    if not isinstance(paper, dict):
        errors.append("完成清单缺少paper对象")
        return
    reject_unknown_keys(paper, PAPER_KEYS, "paper", errors)
    ruleset = nonempty_string(paper, "ruleset", "paper", errors)
    code_placement = paper.get("code_placement")
    if code_placement not in CODE_PLACEMENTS:
        errors.append(f"paper.code_placement无效: {code_placement}")
        code_placement = "both"
    if ruleset == "cumcm-2026" and code_placement != "both":
        errors.append("cumcm-2026要求完整源码同时进入论文附录和支撑材料")
    if ruleset and ruleset != "cumcm-2026":
        ruleset_source = optional_relative_file(
            base,
            paper.get("ruleset_source"),
            "自定义规则依据",
            errors,
        )
        if ruleset_source is None:
            errors.append("非cumcm-2026规则必须提供ruleset_source")

    short_draft = paper.get("short_draft")
    if not isinstance(short_draft, bool):
        errors.append("paper.short_draft必须是布尔值")
        short_draft = False
    if short_draft:
        nonempty_string(paper, "short_draft_reason", "paper", errors)

    logic_audit = optional_relative_file(
        base, paper.get("logic_audit"), "独立逻辑审计报告", errors
    )
    if not short_draft and logic_audit is None:
        errors.append("完整论文必须提供通过的独立逻辑审计报告")
    if logic_audit:
        logic_command = [
            sys.executable,
            str(script_dir / "audit_logic.py"),
            str(logic_audit),
            "--questions",
            *questions,
            "--require-pass",
        ]
        run_child_audit(logic_command, "逻辑审计", errors)

    tex = relative_file(base, paper.get("tex"), "论文TeX源文件", errors)
    pdf = relative_file(base, paper.get("pdf"), "正式论文PDF", errors, nonempty=True)
    log = relative_file(base, paper.get("log"), "LaTeX日志", errors, nonempty=True)
    aux = optional_relative_file(base, paper.get("aux"), "LaTeX AUX", errors)
    main_pages = paper.get("main_pages")
    if main_pages is not None and (not isinstance(main_pages, int) or main_pages < 1):
        errors.append("paper.main_pages必须为正整数或null")
        main_pages = None
    if aux is None and main_pages is None:
        errors.append("完整论文必须提供AUX页码证据或main_pages")

    visual = paper.get("visual_qa")
    if not isinstance(visual, dict):
        errors.append("paper.visual_qa必须是对象")
    else:
        reject_unknown_keys(visual, {"status", "report"}, "paper.visual_qa", errors)
        if visual.get("status") != "passed":
            errors.append("paper.visual_qa.status必须为passed")
        report = relative_file(
            base, visual.get("report"), "视觉检查报告", errors, nonempty=True
        )
        if report:
            audit_visual_qa(report, errors)

    ai_tex = optional_relative_file(
        base, paper.get("ai_details_tex"), "AI详情TeX", errors
    )
    ai_pdf = optional_relative_file(
        base, paper.get("ai_details_pdf"), "AI详情PDF", errors
    )
    support_archive = optional_relative_file(
        base, paper.get("support_archive"), "支撑材料压缩包", errors
    )
    if not (tex and pdf and log):
        return

    content_command = [
        sys.executable,
        str(script_dir / "audit_paper.py"),
        str(tex),
        "--log",
        str(log),
        "--code-placement",
        str(code_placement),
    ]
    if short_draft:
        content_command.append("--allow-short-draft")
    run_child_audit(content_command, "内容审计", errors)

    format_command = [
        sys.executable,
        str(script_dir / "audit_format.py"),
        str(tex),
        "--pdf",
        str(pdf),
        "--log",
        str(log),
        "--code-placement",
        str(code_placement),
    ]
    if aux:
        format_command.extend(("--aux", str(aux)))
    if main_pages is not None:
        format_command.extend(("--main-pages", str(main_pages)))
    for option, path in (
        ("--ai-details-tex", ai_tex),
        ("--ai-details-pdf", ai_pdf),
        ("--support-archive", support_archive),
    ):
        if path:
            format_command.extend((option, str(path)))
    run_child_audit(format_command, "格式审计", errors)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()

    manifest_path = args.manifest.resolve()
    errors: list[str] = []
    warnings: list[str] = []
    metrics: list[str] = []
    manifest = load_json(manifest_path, "完成清单", errors)
    if not isinstance(manifest, dict):
        if manifest is not None:
            errors.append("完成清单根节点必须是对象")
        manifest = {}
    reject_unknown_keys(manifest, ROOT_KEYS, "完成清单", errors)
    base = manifest_path.parent
    if base.name.lower() != "qa":
        errors.append("完成清单必须放在任务根目录的qa文件夹中")
    script_dir = Path(__file__).resolve().parent

    if manifest.get("schema_version") != 1:
        errors.append("完成清单schema_version必须为1")
    mode = manifest.get("mode")
    if mode not in MODES:
        errors.append(f"完成清单mode无效: {mode}")
        mode = "writing"
    metrics.append(f"任务模式={mode}")

    questions = string_list(manifest.get("questions"), "questions", errors)
    if len(set(questions)) != len(questions):
        errors.append("questions不得重复")

    evidence_path = relative_file(
        base, manifest.get("evidence_map"), "证据映射", errors, nonempty=True
    )
    if evidence_path:
        evidence_rows, source_paths = audit_evidence_map(
            evidence_path, base, questions, mode, errors
        )
    else:
        evidence_rows, source_paths = 0, set()
    metrics.append(f"证据映射行数={evidence_rows}")

    if mode == "writing":
        if "analysis" in manifest or "verification" in manifest:
            errors.append("writing模式不得包含analysis或verification对象")
        audit_paper_delivery(
            manifest.get("paper"), base, script_dir, questions, errors
        )
    elif mode == "analysis-and-paper":
        if "verification" in manifest:
            errors.append("analysis-and-paper模式不得包含verification对象")
        audit_run_block(
            manifest.get("analysis"),
            RUN_KEYS,
            "analysis",
            base,
            source_paths,
            errors,
        )
        audit_paper_delivery(
            manifest.get("paper"), base, script_dir, questions, errors
        )
    elif mode == "verification":
        if "paper" in manifest or "analysis" in manifest:
            errors.append("verification模式不得包含paper或analysis对象")
        verification = manifest.get("verification")
        entrypoint, results, working_directory, run_log = audit_run_block(
            verification,
            VERIFICATION_KEYS,
            "verification",
            base,
            source_paths,
            errors,
        )
        if isinstance(verification, dict):
            workspace_manifest = relative_file(
                base,
                verification.get("workspace_manifest"),
                "核验工作区清单",
                errors,
                nonempty=True,
            )
            if workspace_manifest:
                workspace_payload = load_json(
                    workspace_manifest, "核验工作区清单", errors
                )
                if not isinstance(workspace_payload, dict):
                    errors.append("核验工作区清单根节点必须是对象")
                else:
                    for key in (
                        "source",
                        "destination",
                        "created_at",
                        "copied_files",
                        "excluded_names",
                        "policy",
                    ):
                        if key not in workspace_payload:
                            errors.append(f"核验工作区清单缺少字段: {key}")
                if workspace_manifest.name != "verification-workspace.json":
                    errors.append("核验工作区清单文件名必须为verification-workspace.json")
                workspace = workspace_manifest.parent.resolve()
                for label, path in (
                    ("入口", entrypoint),
                    ("工作目录", working_directory),
                    ("运行日志", run_log),
                    *(("机器结果", item) for item in results),
                ):
                    if path and not path.is_relative_to(workspace):
                        errors.append(f"核验{label}必须位于隔离核验工作区内: {path}")

    print("CUMCM completion audit")
    for item in metrics:
        print(f"METRIC: {item}")
    for item in errors:
        print(f"ERROR: {item}")
    for item in warnings:
        print(f"WARN: {item}")
    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
