#!/usr/bin/env python3
"""Prepare, preflight, and accept the formal-delivery smoke benchmark."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
BENCHMARK_ROOT = REPO_ROOT / "evals" / "benchmarks" / "delivery-smoke"
SOURCE_MANIFEST = BENCHMARK_ROOT / "manifest.json"
SKILL_REPO_PATH = "src/write-cumcm-paper"
RUN_CONFIG_HASH_NAME = "run-config.sha256"
AUDIT_SCRIPT_NAMES = (
    "audit_completion.py",
    "audit_paper.py",
    "audit_format.py",
)
RUN_CONFIG_KEYS_V1 = {
    "schema_version",
    "benchmark_id",
    "benchmark_manifest_sha256",
    "resolved_prompt_sha256",
    "git_revision",
    "skill_snapshot",
}
RUN_CONFIG_KEYS_V2 = RUN_CONFIG_KEYS_V1 | {"prompt_template_sha256"}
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
VISUAL_PROVENANCE_KEYS = {
    "schema_version",
    "pdf",
    "pdf_sha256",
    "page_count",
    "rendered_page_count",
    "reviewed_pages",
    "renderer",
    "page_renders_deleted",
}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def confined_path(root: Path, relative: Any, label: str, errors: list[str]) -> Path | None:
    if not isinstance(relative, str) or not relative.strip():
        errors.append(f"{label} must be a non-empty relative path")
        return None
    candidate = Path(relative)
    if candidate.is_absolute():
        errors.append(f"{label} must not be absolute: {relative}")
        return None
    resolved_root = root.resolve()
    resolved = (resolved_root / candidate).resolve()
    if not resolved.is_relative_to(resolved_root):
        errors.append(f"{label} escapes its root: {relative}")
        return None
    return resolved


def load_source_manifest(errors: list[str]) -> dict[str, Any] | None:
    try:
        payload = read_json(SOURCE_MANIFEST)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read delivery-smoke manifest: {exc}")
        return None
    if not isinstance(payload, dict):
        errors.append("delivery-smoke manifest root must be an object")
        return None
    if payload.get("schema_version") != 1:
        errors.append("delivery-smoke manifest schema_version must be 1")
    if payload.get("id") != "cumcm-formal-delivery-smoke-v1":
        errors.append("delivery-smoke manifest id changed unexpectedly")
    return payload


def verify_sources(base: Path, manifest: dict[str, Any], errors: list[str]) -> None:
    sources = manifest.get("sources")
    if not isinstance(sources, list) or not sources:
        errors.append("manifest.sources must be a non-empty array")
        return
    seen_ids: set[str] = set()
    seen_paths: set[str] = set()
    for index, source in enumerate(sources, start=1):
        label = f"source {index}"
        if not isinstance(source, dict):
            errors.append(f"{label} must be an object")
            continue
        source_id = source.get("id")
        relative = source.get("path")
        expected_hash = source.get("sha256")
        if not isinstance(source_id, str) or not source_id:
            errors.append(f"{label} has no id")
        elif source_id in seen_ids:
            errors.append(f"duplicate source id: {source_id}")
        else:
            seen_ids.add(source_id)
        if not isinstance(relative, str) or not relative:
            errors.append(f"{label} has no path")
            continue
        if relative in seen_paths:
            errors.append(f"duplicate source path: {relative}")
        seen_paths.add(relative)
        path = confined_path(base, relative, f"{label}.path", errors)
        if path is None:
            continue
        if not path.is_file():
            errors.append(f"missing frozen source: {relative}")
            continue
        if not isinstance(expected_hash, str) or not re.fullmatch(
            r"[0-9a-f]{64}", expected_hash
        ):
            errors.append(f"{label} has an invalid sha256: {expected_hash!r}")
            continue
        actual_hash = sha256_file(path)
        if actual_hash != expected_hash:
            errors.append(
                f"frozen source hash mismatch for {relative}: "
                f"expected {expected_hash}, got {actual_hash}"
            )


def run_fixture_analysis(
    material_root: Path,
    destination: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(material_root / "analyze.py"),
            "--demand",
            str(material_root / "demand.csv"),
            "--candidates",
            str(material_root / "candidates.csv"),
            "--output",
            str(destination / "results.json"),
            "--validation-output",
            str(destination / "validation.json"),
        ],
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def verify_fixture_results(
    material_root: Path,
    manifest: dict[str, Any],
    errors: list[str],
) -> None:
    with tempfile.TemporaryDirectory() as temporary:
        destination = Path(temporary)
        completed = run_fixture_analysis(material_root, destination)
        if completed.returncode:
            errors.append(
                "fixture analysis failed: "
                + (completed.stdout + completed.stderr).strip()
            )
            return
        marker = manifest.get("completion_expectations", {}).get(
            "analysis_log_marker"
        )
        if not isinstance(marker, str) or marker not in completed.stdout:
            errors.append("fixture analysis did not emit its frozen success marker")
        try:
            actual_results = read_json(destination / "results.json")
            actual_validation = read_json(destination / "validation.json")
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            errors.append(f"fixture analysis produced unreadable JSON: {exc}")
            return
    if actual_results != manifest.get("expected_machine_results"):
        errors.append("fixture results do not match expected_machine_results")
    if actual_validation != manifest.get("expected_validation_results"):
        errors.append("fixture validation does not match expected_validation_results")


def tool_path(name: str) -> str | None:
    return shutil.which(name)


def run_preflight(*, check_tools: bool = True) -> tuple[list[str], list[str], dict[str, str]]:
    errors: list[str] = []
    warnings: list[str] = []
    tools: dict[str, str] = {}
    manifest = load_source_manifest(errors)
    if manifest is not None:
        verify_sources(BENCHMARK_ROOT, manifest, errors)
        verify_fixture_results(BENCHMARK_ROOT / "materials", manifest, errors)

    if check_tools:
        for name in ("codex", "xelatex"):
            found = tool_path(name)
            if found:
                tools[name] = found
            else:
                errors.append(f"required executable not found on PATH: {name}")
        renderer = tool_path("pdftoppm") or tool_path("pdftocairo")
        if renderer:
            tools["pdf_renderer"] = renderer
        else:
            errors.append("required PDF page renderer not found: pdftoppm or pdftocairo")
        latexmk = tool_path("latexmk")
        if latexmk:
            tools["latexmk"] = latexmk
        else:
            warnings.append("latexmk not found; build_latex.py will use two XeLaTeX passes")
        try:
            import pypdf  # noqa: F401
        except ImportError:
            errors.append("required Python package not importable: pypdf")
    return errors, warnings, tools


def git_revision() -> str:
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    value = completed.stdout.strip().lower()
    if completed.returncode or not re.fullmatch(r"[0-9a-f]{40}", value):
        raise ValueError("cannot determine the repository git commit")
    return value


def skill_worktree_changes() -> list[str]:
    completed = subprocess.run(
        [
            "git",
            "status",
            "--porcelain=v1",
            "--untracked-files=all",
            "--",
            SKILL_REPO_PATH,
        ],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode:
        raise ValueError("cannot inspect the Skill working tree")
    return [line for line in completed.stdout.splitlines() if line.strip()]


def git_blob(revision: str, relative: str) -> bytes:
    completed = subprocess.run(
        ["git", "show", f"{revision}:{relative}"],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
    )
    if completed.returncode:
        raise ValueError(f"cannot read committed file: {relative}")
    return completed.stdout


def committed_skill_snapshot(revision: str) -> list[dict[str, str]]:
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("run-config git_revision must be a full lowercase commit id")
    commit_check = subprocess.run(
        ["git", "cat-file", "-e", f"{revision}^{{commit}}"],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
    )
    if commit_check.returncode:
        raise ValueError(f"git commit is unavailable: {revision}")
    listed = subprocess.run(
        [
            "git",
            "ls-tree",
            "-r",
            "-z",
            "--name-only",
            revision,
            "--",
            SKILL_REPO_PATH,
        ],
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
    )
    if listed.returncode:
        raise ValueError("cannot inspect the committed Skill tree")
    paths = sorted(
        value.decode("utf-8", errors="surrogateescape")
        for value in listed.stdout.split(b"\0")
        if value
    )
    paths = [
        path
        for path in paths
        if "__pycache__" not in Path(path).parts
        and Path(path).suffix.lower() not in {".pyc", ".pyo"}
    ]
    if not paths:
        raise ValueError("committed Skill snapshot is empty")
    return [
        {"path": path, "sha256": hashlib.sha256(git_blob(revision, path)).hexdigest()}
        for path in paths
    ]


def legacy_skill_snapshot_is_commit_bound(
    recorded: Any, committed: list[dict[str, str]]
) -> bool:
    """Validate v1 path coverage without depending on checkout line endings.

    Version 1 hashed working-tree bytes, so mixed LF/CRLF files cannot always be
    reconstructed from Git blobs.  The commit still supplies the authoritative
    file set and proves every recorded path exists; version 2 hashes Git blobs
    directly and is checked byte-for-byte.
    """

    if not isinstance(recorded, list) or len(recorded) != len(committed):
        return False
    recorded_paths: list[str] = []
    for entry in recorded:
        if not isinstance(entry, dict) or set(entry) != {"path", "sha256"}:
            return False
        path = entry.get("path")
        digest = entry.get("sha256")
        if not isinstance(path, str) or not isinstance(digest, str):
            return False
        if not re.fullmatch(r"[0-9a-f]{64}", digest):
            return False
        recorded_paths.append(path)
    committed_paths = [entry["path"] for entry in committed]
    return len(recorded_paths) == len(set(recorded_paths)) and sorted(
        recorded_paths
    ) == committed_paths


def write_run_config_hash(config_path: Path) -> Path:
    hash_path = config_path.with_name(RUN_CONFIG_HASH_NAME)
    hash_path.write_text(sha256_file(config_path) + "\n", encoding="ascii")
    return hash_path


def prepare_run(run_root: Path) -> Path:
    errors, _, _ = run_preflight(check_tools=False)
    if errors:
        raise ValueError("benchmark source preflight failed:\n- " + "\n- ".join(errors))

    revision = git_revision()
    changes = skill_worktree_changes()
    if changes:
        formatted = "\n".join(f"  {line}" for line in changes)
        raise ValueError(
            "commit all Skill changes before preparing a delivery-smoke run:\n"
            + formatted
        )
    snapshot = committed_skill_snapshot(revision)

    run_root = run_root.resolve()
    if run_root.exists() and any(run_root.iterdir()):
        raise FileExistsError(f"run root is not empty: {run_root}")
    frozen_root = run_root / "benchmark"
    frozen_root.mkdir(parents=True, exist_ok=True)
    manifest = read_json(SOURCE_MANIFEST)

    shutil.copy2(SOURCE_MANIFEST, frozen_root / "manifest.json")
    for source in manifest["sources"]:
        source_path = BENCHMARK_ROOT / source["path"]
        destination = frozen_root / source["path"]
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_path, destination)

    prompt_path = frozen_root / "prompt.md"
    resolved_prompt = prompt_path.read_text(encoding="utf-8")
    resolved_prompt = resolved_prompt.replace(
        "{{BENCHMARK_MATERIALS}}", (frozen_root / "materials").as_posix()
    ).replace("{{RUN_ROOT}}", run_root.as_posix())
    if "{{" in resolved_prompt or "}}" in resolved_prompt:
        raise ValueError("unresolved placeholder remains in delivery-smoke prompt")
    resolved_prompt_path = frozen_root / "resolved-prompt.md"
    resolved_prompt_path.write_text(resolved_prompt, encoding="utf-8")

    config = {
        "schema_version": 2,
        "benchmark_id": manifest["id"],
        "benchmark_manifest_sha256": sha256_file(frozen_root / "manifest.json"),
        "prompt_template_sha256": sha256_file(prompt_path),
        "resolved_prompt_sha256": sha256_file(resolved_prompt_path),
        "git_revision": revision,
        "skill_snapshot": snapshot,
    }
    config_path = frozen_root / "run-config.json"
    write_json(config_path, config)
    write_run_config_hash(config_path)
    return resolved_prompt_path


def verify_frozen_run(
    run_root: Path, errors: list[str]
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    frozen_root = run_root / "benchmark"
    frozen_manifest_path = frozen_root / "manifest.json"
    if not frozen_manifest_path.is_file():
        errors.append("missing frozen benchmark/manifest.json; run prepare first")
        return None
    config_path = frozen_root / "run-config.json"
    if not config_path.is_file():
        errors.append("missing benchmark/run-config.json")
        return None
    try:
        config = read_json(config_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read benchmark/run-config.json: {exc}")
        return None
    if not isinstance(config, dict):
        errors.append("benchmark/run-config.json root must be an object")
        return None

    schema_version = config.get("schema_version")
    expected_config_keys = (
        RUN_CONFIG_KEYS_V1 if schema_version == 1 else RUN_CONFIG_KEYS_V2
    )
    if schema_version not in {1, 2}:
        errors.append("run-config schema_version must be 1 or 2")
    if set(config) != expected_config_keys:
        errors.append("run-config fields differ from the frozen schema")

    config_hash_path = frozen_root / RUN_CONFIG_HASH_NAME
    if config_hash_path.is_file():
        try:
            recorded_config_hash = config_hash_path.read_text(encoding="ascii").strip()
        except (OSError, UnicodeError) as exc:
            errors.append(f"cannot read {RUN_CONFIG_HASH_NAME}: {exc}")
        else:
            if not re.fullmatch(r"[0-9a-f]{64}", recorded_config_hash):
                errors.append(f"{RUN_CONFIG_HASH_NAME} must contain one lowercase SHA-256")
            elif recorded_config_hash != sha256_file(config_path):
                errors.append("run-config changed after preparation")
    elif schema_version != 1:
        errors.append(f"missing benchmark/{RUN_CONFIG_HASH_NAME}")

    try:
        manifest = read_json(frozen_manifest_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read frozen benchmark manifest: {exc}")
        return None
    if not isinstance(manifest, dict):
        errors.append("frozen benchmark manifest root must be an object")
        return None
    if config.get("benchmark_id") != manifest.get("id"):
        errors.append("run-config benchmark id mismatch")
    if config.get("benchmark_manifest_sha256") != sha256_file(
        frozen_manifest_path
    ):
        errors.append("run-config benchmark manifest hash mismatch")
    verify_sources(frozen_root, manifest, errors)
    verify_fixture_results(frozen_root / "materials", manifest, errors)

    prompt_path = frozen_root / "resolved-prompt.md"
    if not prompt_path.is_file():
        errors.append("missing frozen resolved prompt")
    frozen_prompt = frozen_root / "prompt.md"
    if not frozen_prompt.is_file():
        errors.append("missing frozen prompt template")
    elif schema_version == 2 and config.get("prompt_template_sha256") != sha256_file(
        frozen_prompt
    ):
        errors.append("run-config prompt template hash mismatch")
    if prompt_path.is_file():
        if config.get("resolved_prompt_sha256") != sha256_file(prompt_path):
            errors.append("resolved prompt changed after preparation")
        if frozen_prompt.is_file():
            expected_prompt = frozen_prompt.read_text(encoding="utf-8").replace(
                "{{BENCHMARK_MATERIALS}}", (frozen_root / "materials").as_posix()
            ).replace("{{RUN_ROOT}}", run_root.resolve().as_posix())
            if prompt_path.read_text(encoding="utf-8") != expected_prompt:
                errors.append("resolved prompt differs from the frozen template")

    revision = config.get("git_revision")
    if not isinstance(revision, str):
        errors.append("run-config git_revision must be a string")
    else:
        try:
            expected_snapshot = committed_skill_snapshot(revision)
        except ValueError as exc:
            errors.append(str(exc))
        else:
            recorded_snapshot = config.get("skill_snapshot")
            if schema_version == 1:
                snapshot_matches = legacy_skill_snapshot_is_commit_bound(
                    recorded_snapshot, expected_snapshot
                )
            else:
                snapshot_matches = recorded_snapshot == expected_snapshot
            if not snapshot_matches:
                errors.append("Skill snapshot does not match the prepare-time git commit")
    return manifest, config


def expected_source_hash(manifest: dict[str, Any], source_id: str) -> str | None:
    for source in manifest.get("sources", []):
        if source.get("id") == source_id:
            value = source.get("sha256")
            return value if isinstance(value, str) else None
    return None


def compare_json_file(
    path: Path,
    expected: Any,
    label: str,
    errors: list[str],
) -> None:
    if not path.is_file():
        errors.append(f"missing {label}: {path}")
        return
    try:
        actual = read_json(path)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read {label}: {exc}")
        return
    if actual != expected:
        errors.append(f"{label} differs from the frozen expected value")


def validate_completion_shape(
    completion: Any,
    manifest: dict[str, Any],
    errors: list[str],
) -> None:
    if not isinstance(completion, dict):
        errors.append("completion manifest root must be an object")
        return
    expected = manifest["completion_expectations"]
    output = manifest["output_contract"]
    source_directory = output["source_directory"]
    ai_details_tex = output.get(
        "ai_details_tex", f"{source_directory}/ai-use-details.tex"
    )
    ai_details_pdf = output.get(
        "ai_details_pdf", f"{source_directory}/AI 工具使用详情.pdf"
    )
    for key in ("mode", "questions"):
        if completion.get(key) != expected[key]:
            errors.append(f"completion.{key} must equal {expected[key]!r}")
    if completion.get("evidence_map") != "evidence-map.json":
        errors.append("completion.evidence_map must be evidence-map.json")

    paper = completion.get("paper")
    if not isinstance(paper, dict):
        errors.append("completion.paper must be an object")
    else:
        paper_expectations = {
            "ruleset": expected["ruleset"],
            "code_placement": expected["code_placement"],
            "short_draft": expected["short_draft"],
            "short_draft_reason": expected["short_draft_reason"],
            "tex": "../delivery-smoke-paper/main.tex",
            "pdf": "../delivery-smoke-paper.pdf",
            "log": "../delivery-smoke-paper/main.log",
            "aux": "../delivery-smoke-paper/main.aux",
            "ai_details_tex": f"../{ai_details_tex}",
            "ai_details_pdf": f"../{ai_details_pdf}",
            "support_archive": f"../{output['support_archive']}",
            "main_pages": None,
        }
        for key, value in paper_expectations.items():
            if paper.get(key) != value:
                errors.append(f"completion.paper.{key} must equal {value!r}")
        visual = paper.get("visual_qa")
        if visual != {"status": "passed", "report": "visual-qa.json"}:
            errors.append("completion.paper.visual_qa must point to passed visual-qa.json")

    analysis = completion.get("analysis")
    if not isinstance(analysis, dict):
        errors.append("completion.analysis must be an object")
    else:
        analysis_expectations = {
            "entrypoint": "../delivery-smoke-paper/support/code/analyze.py",
            "command": expected["analysis_command"],
            "working_directory": expected["analysis_working_directory"],
            "exit_code": 0,
            "run_log": "../delivery-smoke-paper/support/logs/analysis.log",
            "machine_results": [
                "../delivery-smoke-paper/support/results/results.json",
                "../delivery-smoke-paper/support/results/validation.json",
            ],
            "randomness": "deterministic",
            "random_seeds": [],
        }
        for key, value in analysis_expectations.items():
            if analysis.get(key) != value:
                errors.append(f"completion.analysis.{key} must equal {value!r}")


def validate_visual_records(
    run_root: Path,
    primary_pdf: Path,
    errors: list[str],
) -> None:
    visual_report_path = run_root / "qa" / "visual-qa.json"
    try:
        visual_report = read_json(visual_report_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read visual-qa.json: {exc}")
    else:
        checks = visual_report.get("checks") if isinstance(visual_report, dict) else None
        if not isinstance(checks, dict) or set(checks) != set(QA_CHECKS):
            errors.append("visual-qa.json must contain exactly the 10 completion checks")
        elif any(checks[name] is not True for name in QA_CHECKS):
            errors.append("all visual-qa.json checks must be true")
        if not isinstance(visual_report, dict) or not isinstance(
            visual_report.get("notes"), str
        ) or not visual_report["notes"].strip():
            errors.append("visual-qa.json must contain non-empty inspection notes")

    provenance_path = run_root / "qa" / "visual-provenance.json"
    try:
        provenance = read_json(provenance_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read visual-provenance.json: {exc}")
        return
    if not isinstance(provenance, dict):
        errors.append("visual-provenance.json root must be an object")
        return
    if set(provenance) != VISUAL_PROVENANCE_KEYS:
        errors.append("visual-provenance.json fields differ from the frozen schema")
    if provenance.get("schema_version") != 1:
        errors.append("visual provenance schema_version must be 1")
    if provenance.get("pdf") != "../delivery-smoke-paper.pdf":
        errors.append("visual provenance must point to the primary PDF")
    if not primary_pdf.is_file():
        return
    if provenance.get("pdf_sha256") != sha256_file(primary_pdf):
        errors.append("visual provenance PDF hash does not match the primary PDF")
    try:
        from pypdf import PdfReader

        page_count = len(PdfReader(primary_pdf).pages)
    except Exception as exc:  # pragma: no cover - pypdf reports parser details
        errors.append(f"primary PDF is unreadable: {exc}")
        return
    if page_count < 1:
        errors.append("primary PDF has no pages")
        return
    if provenance.get("page_count") != page_count:
        errors.append("visual provenance page_count does not match the PDF")
    if provenance.get("rendered_page_count") != page_count:
        errors.append("visual provenance rendered_page_count does not match the PDF")
    if provenance.get("reviewed_pages") != list(range(1, page_count + 1)):
        errors.append("visual provenance must list every PDF page in order")
    if not isinstance(provenance.get("renderer"), str) or not provenance[
        "renderer"
    ].strip():
        errors.append("visual provenance renderer must be non-empty")
    if provenance.get("page_renders_deleted") is not True:
        errors.append("visual provenance must confirm temporary page renders were deleted")


def validate_support_archive(
    run_root: Path,
    manifest: dict[str, Any],
    errors: list[str],
) -> None:
    output = manifest["output_contract"]
    archive = run_root / output["support_archive"]
    if not archive.is_file():
        errors.append(f"missing support archive: {archive}")
        return
    if not zipfile.is_zipfile(archive):
        errors.append("support archive is not a readable ZIP")
        return
    expected_names = set(output["exact_support_members"])
    source_dir = run_root / output["source_directory"]
    try:
        with zipfile.ZipFile(archive) as bundle:
            bad_member = bundle.testzip()
            if bad_member:
                errors.append(f"support ZIP has a corrupt member: {bad_member}")
            members = {
                name.replace("\\", "/").lstrip("./")
                for name in bundle.namelist()
                if not name.endswith("/")
            }
            if members != expected_names:
                missing = sorted(expected_names - members)
                extra = sorted(members - expected_names)
                errors.append(
                    f"support ZIP member set mismatch; missing={missing}, extra={extra}"
                )
            for name in sorted(expected_names & members):
                source = source_dir / Path(name)
                if not source.is_file():
                    errors.append(f"support source file is missing: {name}")
                    continue
                if hashlib.sha256(bundle.read(name)).hexdigest() != sha256_file(source):
                    errors.append(f"support ZIP member differs from its source file: {name}")
    except (OSError, zipfile.BadZipFile, KeyError) as exc:
        errors.append(f"cannot inspect support ZIP: {exc}")


def run_committed_completion_audit(
    revision: Any,
    completion_path: Path,
    run_root: Path,
    errors: list[str],
) -> subprocess.CompletedProcess[str] | None:
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{40}", revision):
        errors.append("cannot run completion audit without a valid prepare-time commit")
        return None
    with tempfile.TemporaryDirectory() as temporary:
        script_root = Path(temporary)
        try:
            for name in AUDIT_SCRIPT_NAMES:
                relative = f"{SKILL_REPO_PATH}/scripts/{name}"
                (script_root / name).write_bytes(git_blob(revision, relative))
        except (OSError, ValueError) as exc:
            errors.append(f"cannot materialize prepare-time completion auditor: {exc}")
            return None
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        return subprocess.run(
            [sys.executable, str(script_root / "audit_completion.py"), str(completion_path)],
            cwd=run_root,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=environment,
        )


def validate_delivery(run_root: Path) -> tuple[list[str], str]:
    run_root = run_root.resolve()
    errors: list[str] = []
    frozen = verify_frozen_run(run_root, errors)
    if frozen is None:
        return errors, ""
    manifest, config = frozen
    output = manifest["output_contract"]
    primary_pdf = run_root / output["primary_pdf"]
    source_dir = run_root / output["source_directory"]
    completion_path = run_root / output["completion_manifest"]

    if not primary_pdf.is_file():
        errors.append(f"missing primary PDF: {primary_pdf}")
    if not source_dir.is_dir():
        errors.append(f"missing source directory: {source_dir}")
    top_level_pdfs = sorted(path.name for path in run_root.glob("*.pdf"))
    if top_level_pdfs != [output["primary_pdf"]]:
        errors.append(
            f"run root must contain exactly one primary PDF; found {top_level_pdfs}"
        )
    forbidden_archives = sorted(
        path.name for pattern in ("*.zip", "*.rar") for path in run_root.glob(pattern)
    )
    if forbidden_archives:
        errors.append(f"archives must stay inside the source directory: {forbidden_archives}")
    if source_dir.is_dir():
        source_root_pdfs = sorted(path.name for path in source_dir.glob("*.pdf"))
        ai_details_pdf = output.get(
            "ai_details_pdf", f"{output['source_directory']}/AI 工具使用详情.pdf"
        )
        expected_ai_pdf_name = Path(ai_details_pdf).name
        if source_root_pdfs != [expected_ai_pdf_name]:
            errors.append(
                "source directory must not retain an ambiguous main-PDF copy; "
                f"found {source_root_pdfs}"
            )
    ai_details_tex = run_root / output.get(
        "ai_details_tex", f"{output['source_directory']}/ai-use-details.tex"
    )
    if not ai_details_tex.is_file():
        errors.append(f"missing canonical AI-details TeX source: {ai_details_tex}")
    noncanonical_ai_tex = source_dir / "AI 工具使用详情.tex"
    if noncanonical_ai_tex.is_file():
        errors.append(
            "AI-details TeX source must use the canonical name ai-use-details.tex"
        )

    completion: Any = None
    try:
        completion = read_json(completion_path)
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"cannot read qa/completion.json: {exc}")
    else:
        validate_completion_shape(completion, manifest, errors)

    source_hash_checks = {
        source_dir / "input" / "demand.csv": "demand",
        source_dir / "input" / "candidates.csv": "candidates",
        source_dir / "support" / "code" / "analyze.py": "analysis-entrypoint",
    }
    for path, source_id in source_hash_checks.items():
        if not path.is_file():
            errors.append(f"missing copied frozen source: {path}")
            continue
        expected_hash = expected_source_hash(manifest, source_id)
        if expected_hash is None or sha256_file(path) != expected_hash:
            errors.append(f"copied frozen source changed: {path}")

    results_path = source_dir / "support" / "results" / "results.json"
    validation_path = source_dir / "support" / "results" / "validation.json"
    compare_json_file(
        results_path,
        manifest["expected_machine_results"],
        "machine results",
        errors,
    )
    compare_json_file(
        validation_path,
        manifest["expected_validation_results"],
        "validation results",
        errors,
    )
    log_path = source_dir / "support" / "logs" / "analysis.log"
    if not log_path.is_file():
        errors.append(f"missing analysis log: {log_path}")
    else:
        log = log_path.read_text(encoding="utf-8", errors="replace")
        marker = manifest["completion_expectations"]["analysis_log_marker"]
        if marker not in log:
            errors.append("analysis log does not contain the frozen success marker")

    latex_log = source_dir / "main.log"
    if not latex_log.is_file():
        errors.append(f"missing XeLaTeX log: {latex_log}")
    else:
        log_text = latex_log.read_text(encoding="utf-8", errors="replace")
        if "XeTeX" not in log_text:
            errors.append("main.log does not identify a XeTeX build")

    main_tex = source_dir / "main.tex"
    if not main_tex.is_file():
        errors.append(f"missing paper TeX source: {main_tex}")
    else:
        tex_text = main_tex.read_text(encoding="utf-8", errors="replace")
        for member in manifest["output_contract"]["exact_support_members"]:
            if f"\\supportfile{{{member}}}" not in tex_text:
                errors.append(f"paper support list does not declare: {member}")
        if "\\lstinputlisting" not in tex_text or "support/code/analyze.py" not in tex_text:
            errors.append("paper appendix does not include the complete analysis entrypoint")
        for environment in ("figure", "table"):
            if f"\\begin{{{environment}}}" not in tex_text:
                errors.append(f"paper does not exercise the {environment} environment")
        if tex_text.count("\\caption{") < 2:
            errors.append("paper must provide captions for both its figure and result table")
        if not re.search(r"\\begin\{(?:equation|align|gather)\*?\}|\\\[", tex_text):
            errors.append("paper does not exercise a native display-math environment")
        if "\\aimark{" not in tex_text:
            errors.append("paper does not contain an AI-use marker")

    validate_visual_records(run_root, primary_pdf, errors)
    validate_support_archive(run_root, manifest, errors)

    audit_output = ""
    if completion_path.is_file():
        completed = run_committed_completion_audit(
            config.get("git_revision"), completion_path, run_root, errors
        )
        if completed is not None:
            audit_output = completed.stdout
            if completed.stderr:
                audit_output += ("\n" if audit_output else "") + completed.stderr
            audit_path = run_root / output["completion_audit"]
            expected_audit_record = audit_output.rstrip() + "\n"
            try:
                recorded_audit = audit_path.read_text(encoding="utf-8")
            except (OSError, UnicodeError) as exc:
                errors.append(f"cannot read completion audit record: {exc}")
            else:
                if recorded_audit.replace("\r\n", "\n") != expected_audit_record:
                    errors.append(
                        "completion audit record differs from the prepare-time auditor output"
                    )
            if completed.returncode:
                errors.append(
                    f"completion audit failed with exit code {completed.returncode}"
                )
            for marker in (
                "--- 内容审计 ---",
                "--- 格式审计 ---",
                "CUMCM completion audit",
            ):
                if marker not in completed.stdout:
                    errors.append(f"completion audit did not run required gate: {marker}")
    return errors, audit_output


def print_preflight() -> int:
    errors, warnings, tools = run_preflight(check_tools=True)
    print("Formal-delivery smoke preflight")
    for name, path in sorted(tools.items()):
        print(f"TOOL: {name}={path}")
    for warning in warnings:
        print(f"WARN: {warning}")
    for error in errors:
        print(f"ERROR: {error}")
    print(f"Summary: {len(errors)} error(s), {len(warnings)} warning(s)")
    return 1 if errors else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    subparsers.add_parser("preflight", help="validate frozen inputs and local tools")
    prepare = subparsers.add_parser("prepare", help="freeze one model-run workspace")
    prepare.add_argument("run_root", type=Path)
    accept = subparsers.add_parser("accept", help="run every delivery acceptance gate")
    accept.add_argument("run_root", type=Path)
    args = parser.parse_args()

    if args.command == "preflight":
        return print_preflight()
    if args.command == "prepare":
        try:
            prompt_path = prepare_run(args.run_root)
        except (OSError, ValueError) as exc:
            print(f"ERROR: {exc}")
            return 1
        print(f"OK: prepared run root {args.run_root.resolve()}")
        print(f"PROMPT: {prompt_path}")
        return 0
    if args.command == "accept":
        errors, audit_output = validate_delivery(args.run_root)
        print("Formal-delivery smoke acceptance")
        if audit_output:
            completion_summary = next(
                (
                    line
                    for line in reversed(audit_output.splitlines())
                    if line.startswith("Summary:")
                ),
                "Summary unavailable",
            )
            print(f"COMPLETION: {completion_summary}")
        for error in errors:
            print(f"ERROR: {error}")
        print(f"Summary: {len(errors)} acceptance error(s)")
        return 1 if errors else 0
    raise AssertionError(args.command)


if __name__ == "__main__":
    raise SystemExit(main())
