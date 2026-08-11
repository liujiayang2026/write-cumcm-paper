#!/usr/bin/env python3
"""Create a collision-safe CUMCM paper workspace with a lean release directory."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
TEMPLATE_ROOT = SKILL_ROOT / "assets" / "latex-template"
PROFILE_ROOT = SKILL_ROOT / "assets" / "delivery-profiles"
SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9._-]*$")
HEX_HASH = re.compile(r"^[0-9a-fA-F]{8,64}$")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_id", help="stable lowercase package identifier")
    parser.add_argument("final_hash", help="approved final-tree hash, 8-64 hex characters")
    parser.add_argument("--version", default="v1", help="version identifier, default: v1")
    parser.add_argument(
        "--profile",
        choices=("review-paper", "cumcm-2026-submission"),
        default="review-paper",
    )
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("artifacts/papers"),
        help="paper artifact root, default: artifacts/papers",
    )
    return parser.parse_args()


def validate_identifier(value: str, label: str) -> None:
    if not SAFE_ID.fullmatch(value):
        raise SystemExit(f"{label} must match {SAFE_ID.pattern}: {value!r}")


def main() -> int:
    args = parse_args()
    validate_identifier(args.package_id, "package_id")
    validate_identifier(args.version, "version")
    if not HEX_HASH.fullmatch(args.final_hash):
        raise SystemExit("final_hash must contain 8-64 hexadecimal characters")

    short_hash = args.final_hash.lower()[:8]
    case_root = args.output_root.resolve() / args.package_id / short_hash
    version_root = case_root / "versions" / args.version
    release_root = case_root / "releases"
    if version_root.exists():
        raise SystemExit(f"refusing to overwrite existing version: {version_root}")

    source_root = version_root / "source"
    for directory in (
        release_root,
        source_root,
        version_root / "figures",
        version_root / "support",
        version_root / "qa",
        version_root / "build",
    ):
        directory.mkdir(parents=True, exist_ok=True)

    for template in ("main.tex", "cumcm-paper.sty", "ai-use-details.tex"):
        shutil.copy2(TEMPLATE_ROOT / template, source_root / template)

    profile_source = PROFILE_ROOT / f"{args.profile}.json"
    profile_target = version_root / "delivery-profile.json"
    shutil.copy2(profile_source, profile_target)

    release_stem = f"{args.package_id}-{short_hash}-{args.version}"
    manifest = {
        "schema_version": 1,
        "package_id": args.package_id,
        "final_hash": args.final_hash.lower(),
        "version": args.version,
        "delivery_profile": args.profile,
        "paths": {
            "source": "source/main.tex",
            "figures": "figures",
            "support": "support",
            "qa": "qa",
            "build": "build",
            "release_pdf": f"../../releases/{release_stem}.pdf",
            "release_support": f"../../releases/{release_stem}-support.zip",
        },
    }
    (version_root / "workspace.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Created paper workspace: {version_root}")
    print(f"Release directory: {release_root}")
    print(f"Delivery profile: {args.profile}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
