#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock


REPO_ROOT = Path(__file__).resolve().parents[1]
BUILD_SCRIPT = (
    REPO_ROOT / "src" / "write-cumcm-paper" / "scripts" / "build_latex.py"
)
STYLE = (
    REPO_ROOT
    / "src"
    / "write-cumcm-paper"
    / "assets"
    / "latex-template"
    / "cumcm-paper.sty"
)


def load_build_module():
    spec = importlib.util.spec_from_file_location("cumcm_build_latex", BUILD_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError("unable to load build_latex.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BuildLatexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.module = load_build_module()

    def test_path_executable_takes_precedence(self) -> None:
        with mock.patch.object(
            self.module.shutil,
            "which",
            return_value="C:/tex/bin/xelatex.exe",
        ):
            found = self.module.find_executable("xelatex", Path("main.tex"), {})
        self.assertEqual(found, "C:/tex/bin/xelatex.exe")

    def test_finds_miktex_under_local_app_data(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            executable = "xelatex.exe" if os.name == "nt" else "xelatex"
            expected = (
                root
                / "Programs"
                / "MiKTeX"
                / "miktex"
                / "bin"
                / "x64"
                / executable
            )
            expected.parent.mkdir(parents=True)
            expected.write_bytes(b"")
            with mock.patch.object(self.module.shutil, "which", return_value=None):
                found = self.module.find_executable(
                    "xelatex",
                    root / "paper" / "main.tex",
                    {"LOCALAPPDATA": str(root)},
                )
        self.assertEqual(found, str(expected))

    def test_finds_project_local_miktex(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            tex = root / "paper" / "main.tex"
            tex.parent.mkdir()
            tex.write_text("", encoding="utf-8")
            executable = "latexmk.exe" if os.name == "nt" else "latexmk"
            expected = (
                tex.parent
                / "miktex"
                / "miktex"
                / "bin"
                / "x64"
                / executable
            )
            expected.parent.mkdir(parents=True)
            expected.write_bytes(b"")
            with mock.patch.object(self.module.shutil, "which", return_value=None):
                found = self.module.find_executable("latexmk", tex, {})
        self.assertEqual(found, str(expected))

    def test_abstract_environment_forces_first_paragraph_indent(self) -> None:
        style = STYLE.read_text(encoding="utf-8")
        self.assertIn(r"\noindent\hspace*{2em}\ignorespaces", style)


if __name__ == "__main__":
    unittest.main()
