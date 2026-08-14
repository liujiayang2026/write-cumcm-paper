from __future__ import annotations

import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "dev" / "migrate_legacy_renders.py"
SPEC = importlib.util.spec_from_file_location("migrate_legacy_renders", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class MigrateLegacyRendersTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.render_dir = self.root / "outputs/run/qa/rendered-pages"
        self.render_dir.mkdir(parents=True)
        (self.render_dir / "move.png").write_bytes(b"move")
        (self.render_dir / "keep.png").write_bytes(b"keep")
        records = self.root / "evals/records"
        records.mkdir(parents=True)
        (records / "run.json").write_text(
            json.dumps(
                {"artifact": "outputs/run/qa/rendered-pages/keep.png"}
            ),
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_plan_excludes_render_referenced_by_eval_record(self) -> None:
        entries, protected = MODULE.plan_migration(
            self.root, Path("var/cache/legacy-renders/files")
        )
        self.assertEqual([entry["source"] for entry in entries], [
            "outputs/run/qa/rendered-pages/move.png"
        ])
        self.assertEqual(protected, [
            "outputs/run/qa/rendered-pages/keep.png"
        ])

    def test_apply_moves_file_and_writes_recovery_manifest(self) -> None:
        target = Path("var/cache/legacy-renders/files")
        manifest = Path("var/cache/legacy-renders/manifest.json")
        entries, protected = MODULE.plan_migration(self.root, target)
        MODULE.apply_migration(self.root, manifest, entries, protected)

        self.assertFalse((self.render_dir / "move.png").exists())
        moved = self.root / target / "outputs/run/qa/rendered-pages/move.png"
        self.assertEqual(moved.read_bytes(), b"move")
        self.assertTrue((self.render_dir / "keep.png").exists())
        payload = json.loads((self.root / manifest).read_text(encoding="utf-8"))
        self.assertEqual(payload["files"][0]["status"], "moved")
        self.assertEqual(payload["files"][0]["sha256"], MODULE.sha256(moved))


if __name__ == "__main__":
    unittest.main()
