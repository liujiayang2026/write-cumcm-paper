import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = (
    ROOT
    / "src"
    / "write-cumcm-paper"
    / "scripts"
    / "init_paper_workspace.py"
)


class PaperWorkspaceTests(unittest.TestCase):
    def run_init(self, output_root: Path, *extra: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "training-05-yellow-river",
                "2f485a12c3434bf3",
                "--output-root",
                str(output_root),
                *extra,
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )

    def test_creates_review_workspace_with_lean_release_directory(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "artifacts" / "papers"
            completed = self.run_init(root)
            self.assertEqual(completed.returncode, 0, completed.stderr)
            case = root / "training-05-yellow-river" / "2f485a12"
            version = case / "versions" / "v1"
            self.assertEqual(list((case / "releases").iterdir()), [])
            self.assertTrue((version / "source" / "main.tex").is_file())
            self.assertTrue((version / "qa").is_dir())
            self.assertTrue((version / "build").is_dir())
            profile = json.loads(
                (version / "delivery-profile.json").read_text(encoding="utf-8")
            )
            self.assertEqual(profile["profile_id"], "review-paper")
            self.assertEqual(profile["code_placement"], "support")
            manifest = json.loads(
                (version / "workspace.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["final_hash"], "2f485a12c3434bf3")
            self.assertTrue(manifest["paths"]["release_pdf"].startswith("../../releases/"))

    def test_refuses_to_overwrite_an_existing_version(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "papers"
            self.assertEqual(self.run_init(root).returncode, 0)
            second = self.run_init(root)
            self.assertNotEqual(second.returncode, 0)
            self.assertIn("refusing to overwrite", second.stderr + second.stdout)

    def test_official_profile_requires_code_in_both_locations(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "papers"
            completed = self.run_init(
                root, "--profile", "cumcm-2026-submission", "--version", "v2"
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            profile_path = (
                root
                / "training-05-yellow-river"
                / "2f485a12"
                / "versions"
                / "v2"
                / "delivery-profile.json"
            )
            profile = json.loads(profile_path.read_text(encoding="utf-8"))
            self.assertEqual(profile["ruleset"], "cumcm-2026")
            self.assertEqual(profile["code_placement"], "both")


if __name__ == "__main__":
    unittest.main()
