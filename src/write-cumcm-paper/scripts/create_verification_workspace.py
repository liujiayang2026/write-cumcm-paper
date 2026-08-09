#!/usr/bin/env python3
"""Create a non-overwriting copy of a project for isolated reproduction."""

from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_EXCLUDES = {
    ".git", ".svn", "__pycache__", ".pytest_cache", ".mypy_cache",
    "node_modules", ".venv", "venv", "verification", "dist", "build",
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--exclude", action="append", default=[], help="Additional directory or file name to exclude")
    args = parser.parse_args()

    source = args.source.resolve()
    destination = args.destination.resolve()
    if not source.is_dir():
        parser.error(f"source is not a directory: {source}")
    if destination.exists():
        parser.error(f"destination already exists; refusing to overwrite: {destination}")
    if destination == source or source in destination.parents:
        parser.error("destination must not be inside the source directory")

    excluded = DEFAULT_EXCLUDES | set(args.exclude)
    ignore = shutil.ignore_patterns(*sorted(excluded))
    shutil.copytree(source, destination, ignore=ignore, copy_function=shutil.copy2)
    copied_files = sum(1 for p in destination.rglob("*") if p.is_file())
    manifest = {
        "source": str(source),
        "destination": str(destination),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "copied_files": copied_files,
        "excluded_names": sorted(excluded),
        "policy": "Original project remains untouched; run and write only in this workspace.",
    }
    (destination / "verification-workspace.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
