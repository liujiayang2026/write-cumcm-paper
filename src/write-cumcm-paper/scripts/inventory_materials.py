#!/usr/bin/env python3
"""Inventory a flexible mathematical-modeling project without reading file contents."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


CATEGORIES = {
    "problem": {".pdf", ".doc", ".docx", ".txt", ".md"},
    "code": {".py", ".m", ".mlx", ".r", ".ipynb", ".jl", ".cpp", ".c", ".java"},
    "data": {".csv", ".tsv", ".xlsx", ".xls", ".xlsm", ".json", ".mat", ".npy", ".npz"},
    "figure": {".png", ".jpg", ".jpeg", ".svg", ".pdf", ".eps", ".tif", ".tiff"},
    "paper": {".tex", ".bib", ".sty", ".cls", ".docx"},
}

NAME_HINTS = {
    "problem": ("题", "problem", "question", "赛题"),
    "idea": ("思路", "idea", "方案", "说明", "readme", "note"),
    "result": ("result", "output", "结果", "答案", "summary"),
    "figure": ("fig", "plot", "chart", "图", "轨迹", "误差"),
}

SKIP_DIRS = {".git", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache", "node_modules", ".venv", "venv", "verification"}


def classify(path: Path) -> list[str]:
    lower_name = path.name.lower()
    labels: set[str] = set()
    for label, hints in NAME_HINTS.items():
        if any(hint.lower() in lower_name for hint in hints):
            labels.add(label)
    for label, extensions in CATEGORIES.items():
        if path.suffix.lower() in extensions:
            labels.add(label)
    return sorted(labels or {"other"})


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def package_zone(path: Path, root: Path) -> str:
    parts = path.relative_to(root).parts
    return parts[0].lower() if parts and parts[0].lower() in {"source", "process", "final"} else "other"


def inventory(root: Path, include_hash: bool) -> dict:
    files = []
    for path in sorted(root.rglob("*"), key=lambda p: str(p).lower()):
        if not path.is_file() or any(part in SKIP_DIRS for part in path.relative_to(root).parts[:-1]):
            continue
        stat = path.stat()
        record = {
            "path": path.relative_to(root).as_posix(),
            "zone": package_zone(path, root),
            "categories": classify(path),
            "size_bytes": stat.st_size,
            "modified": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        }
        if include_hash:
            record["sha256"] = sha256(path)
        files.append(record)
    counts: dict[str, int] = {}
    for record in files:
        for label in record["categories"]:
            counts[label] = counts.get(label, 0) + 1
    return {
        "root": str(root.resolve()),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "file_count": len(files),
        "category_counts": dict(sorted(counts.items())),
        "files": files,
    }


def to_markdown(report: dict) -> str:
    category_counts = "，".join(f"{k}={v}" for k, v in report["category_counts"].items()) or "无"
    lines = [
        "# 材料清单",
        "",
        f"- 根目录：`{report['root']}`",
        f"- 文件数：{report['file_count']}",
        f"- 分类统计：{category_counts}",
        "",
        "| 相对路径 | 区域 | 分类 | 大小（字节） | 修改时间（UTC） |",
        "|---|---|---:|---:|---|",
    ]
    for item in report["files"]:
        safe_path = item["path"].replace("|", "\\|")
        lines.append(f"| `{safe_path}` | {item['zone']} | {', '.join(item['categories'])} | {item['size_bytes']} | {item['modified']} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="Project directory")
    parser.add_argument("--format", choices=("json", "markdown"), default="json")
    parser.add_argument("--hash", action="store_true", help="Calculate SHA-256 for every file")
    parser.add_argument("--output", type=Path, help="Write output to this file instead of stdout")
    args = parser.parse_args()
    if not args.root.is_dir():
        parser.error(f"not a directory: {args.root}")
    report = inventory(args.root, args.hash)
    rendered = json.dumps(report, ensure_ascii=False, indent=2) + "\n" if args.format == "json" else to_markdown(report)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        print(rendered, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
