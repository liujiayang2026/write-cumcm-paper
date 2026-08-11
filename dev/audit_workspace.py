#!/usr/bin/env python3
"""Read-only inventory for repository layout, generated artifacts, and drift risks."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TOP_LEVEL = (
    "src",
    "tests",
    "dev",
    "evals",
    "docs",
    "practice",
    "artifacts",
    "var",
    "outputs",
    "test-home",
    ".tmp",
    "tmp",
)
BUILD_SUFFIXES = {
    ".aux",
    ".bbl",
    ".blg",
    ".fdb_latexmk",
    ".fls",
    ".out",
    ".synctex.gz",
    ".toc",
    ".xdv",
}
OUTPUT_PATH_RE = re.compile(r"outputs/[A-Za-z0-9_./-]+")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="emit machine-readable JSON")
    return parser.parse_args()


def inventory(directory: Path) -> dict[str, int | float]:
    files = [path for path in directory.rglob("*") if path.is_file()]
    total = sum(path.stat().st_size for path in files)
    return {"files": len(files), "size_mb": round(total / 1024 / 1024, 2)}


def git_status() -> list[str]:
    completed = subprocess.run(
        ["git", "-C", str(ROOT), "status", "--short"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    return [line for line in completed.stdout.splitlines() if line]


def recorded_output_paths() -> set[str]:
    recorded: set[str] = set()
    evals = ROOT / "evals"
    if not evals.is_dir():
        return recorded
    for path in evals.rglob("*.json"):
        text = path.read_text(encoding="utf-8", errors="replace")
        recorded.update(match.group(0).rstrip(".,;:\"") for match in OUTPUT_PATH_RE.finditer(text))
    return recorded


def main() -> int:
    args = parse_args()
    roots = {
        name: inventory(ROOT / name)
        for name in TOP_LEVEL
        if (ROOT / name).is_dir()
    }
    output_files = (
        [path for path in (ROOT / "outputs").rglob("*") if path.is_file()]
        if (ROOT / "outputs").is_dir()
        else []
    )
    extensions = Counter(path.suffix.lower() or "(none)" for path in output_files)
    rendered = [
        path
        for path in output_files
        if "rendered-pages" in {part.casefold() for part in path.parts}
    ]
    recorded_paths = recorded_output_paths()
    referenced_rendered = [
        path
        for path in rendered
        if path.relative_to(ROOT).as_posix() in recorded_paths
    ]
    unreferenced_rendered = [path for path in rendered if path not in referenced_rendered]
    build_products = [
        path
        for path in output_files
        if path.suffix.lower() in BUILD_SUFFIXES
        or path.name.lower().endswith(".synctex.gz")
    ]
    pycache = [
        path
        for path in (ROOT / "src").rglob("*")
        if path.is_file() and "__pycache__" in path.parts
    ]
    report = {
        "schema_version": 1,
        "repository": str(ROOT),
        "roots": roots,
        "git_status": git_status(),
        "outputs": {
            "extensions": dict(extensions.most_common()),
            "rendered_page_files": len(rendered),
            "rendered_page_mb": round(
                sum(path.stat().st_size for path in rendered) / 1024 / 1024, 2
            ),
            "recorded_rendered_page_files": len(referenced_rendered),
            "unreferenced_rendered_page_files": len(unreferenced_rendered),
            "unreferenced_rendered_page_mb": round(
                sum(path.stat().st_size for path in unreferenced_rendered)
                / 1024
                / 1024,
                2,
            ),
            "build_product_files": len(build_products),
            "build_product_mb": round(
                sum(path.stat().st_size for path in build_products) / 1024 / 1024, 2
            ),
        },
        "skill_source_cache_files": len(pycache),
        "warnings": [],
    }
    warnings = report["warnings"]
    if (ROOT / "test-home").is_dir():
        warnings.append("test-home exists inside the repository tree")
    if rendered:
        warnings.append("disposable rendered pages remain under outputs")
    if pycache:
        warnings.append("Python cache files remain inside the distributable Skill")
    if (ROOT / "outputs").is_dir():
        warnings.append("legacy outputs exists; new paper artifacts belong under artifacts/papers")

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print("Workspace inventory")
        for name, values in roots.items():
            print(f"{name:12} {values['files']:6} files {values['size_mb']:9.2f} MiB")
        print(f"git changes: {len(report['git_status'])}")
        print(
            "rendered pages: "
            f"{report['outputs']['rendered_page_files']} files / "
            f"{report['outputs']['rendered_page_mb']:.2f} MiB"
        )
        print(
            "unreferenced renders: "
            f"{report['outputs']['unreferenced_rendered_page_files']} files / "
            f"{report['outputs']['unreferenced_rendered_page_mb']:.2f} MiB"
        )
        print(
            "build products: "
            f"{report['outputs']['build_product_files']} files / "
            f"{report['outputs']['build_product_mb']:.2f} MiB"
        )
        for warning in warnings:
            print(f"WARN: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
