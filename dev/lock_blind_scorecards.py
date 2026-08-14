#!/usr/bin/env python3
"""Create an immutable hash manifest for a complete blind-grading batch."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind-root", required=True)
    parser.add_argument("--map", dest="map_path", required=True)
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[1]
    blind_root = repo / args.blind_root
    target = blind_root / "scorecard-lock.json"
    if target.exists():
        raise SystemExit(f"Refusing to overwrite existing lock: {target}")

    mapping = json.loads((repo / args.map_path).read_text(encoding="utf-8"))
    codes = sorted(item["anonymous_code"] for item in mapping["assignments"])
    entries = []
    for code in codes:
        path = blind_root / code / "blind-scorecard.json"
        if not path.is_file():
            raise SystemExit(f"Missing blind scorecard: {code}")
        entries.append(
            {
                "anonymous_code": code,
                "size": path.stat().st_size,
                "sha256": sha256(path),
            }
        )

    payload = {
        "schema_version": 1,
        "experiment_id": mapping["experiment_id"],
        "locked_at": datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z"),
        "entries": entries,
    }
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Locked {len(entries)} blind scorecards")


if __name__ == "__main__":
    main()
