#!/usr/bin/env python3
"""Move unreferenced legacy page renders into the repository cache.

The command is a dry run unless ``--apply`` is supplied.  Eval-record paths
are treated as immutable references and are never selected for migration.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_PATH_RE = re.compile(r"outputs/[A-Za-z0-9_./-]+")
DEFAULT_TARGET = Path("var/cache/legacy-renders/files")
DEFAULT_MANIFEST = Path("var/cache/legacy-renders/manifest.json")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="perform the migration; otherwise only print the plan",
    )
    parser.add_argument(
        "--target",
        type=Path,
        default=DEFAULT_TARGET,
        help=f"repository-relative cache destination (default: {DEFAULT_TARGET})",
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help=f"repository-relative JSON manifest (default: {DEFAULT_MANIFEST})",
    )
    return parser.parse_args()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def recorded_output_paths(root: Path) -> set[str]:
    recorded: set[str] = set()
    evals = root / "evals"
    if not evals.is_dir():
        return recorded
    for path in evals.rglob("*.json"):
        text = path.read_text(encoding="utf-8", errors="replace")
        recorded.update(
            match.group(0).rstrip(".,;:\"")
            for match in OUTPUT_PATH_RE.finditer(text)
        )
    return recorded


def plan_migration(root: Path, target_root: Path) -> tuple[list[dict[str, object]], list[str]]:
    outputs = root / "outputs"
    if not outputs.is_dir():
        return [], []
    referenced = recorded_output_paths(root)
    entries: list[dict[str, object]] = []
    protected: list[str] = []
    for source in sorted(path for path in outputs.rglob("*") if path.is_file()):
        if "rendered-pages" not in {part.casefold() for part in source.parts}:
            continue
        source_relative = source.relative_to(root).as_posix()
        if source_relative in referenced:
            protected.append(source_relative)
            continue
        destination = root / target_root / source.relative_to(root)
        entries.append(
            {
                "source": source_relative,
                "destination": destination.relative_to(root).as_posix(),
                "size_bytes": source.stat().st_size,
                "sha256": sha256(source),
                "status": "planned",
            }
        )
    return entries, protected


def write_manifest(
    root: Path,
    manifest_path: Path,
    entries: list[dict[str, object]],
    protected: list[str],
) -> None:
    output = root / manifest_path
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": 1,
        "repository": str(root),
        "migration": "unreferenced legacy rendered pages",
        "files": entries,
        "protected_recorded_files": protected,
    }
    temporary = output.with_suffix(output.suffix + ".tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(output)


def apply_migration(
    root: Path,
    manifest_path: Path,
    entries: list[dict[str, object]],
    protected: list[str],
) -> None:
    collisions = [
        str(entry["destination"])
        for entry in entries
        if (root / str(entry["destination"])).exists()
    ]
    if collisions:
        raise FileExistsError(
            "migration destination already exists: " + ", ".join(collisions[:5])
        )

    write_manifest(root, manifest_path, entries, protected)
    for entry in entries:
        source = root / str(entry["source"])
        destination = root / str(entry["destination"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        source.rename(destination)
        entry["status"] = "moved"
    write_manifest(root, manifest_path, entries, protected)


def main() -> int:
    args = parse_args()
    for path in (args.target, args.manifest):
        if path.is_absolute() or ".." in path.parts:
            raise SystemExit("target and manifest must stay inside the repository")
    entries, protected = plan_migration(ROOT, args.target)
    total_bytes = sum(int(entry["size_bytes"]) for entry in entries)
    print(f"planned files: {len(entries)} / {total_bytes / 1024 / 1024:.2f} MiB")
    print(f"protected recorded files: {len(protected)}")
    if not args.apply:
        print("dry run only; pass --apply to move files and write the manifest")
        return 0
    apply_migration(ROOT, args.manifest, entries, protected)
    print(f"moved files: {len(entries)}")
    print(f"manifest: {(ROOT / args.manifest).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
