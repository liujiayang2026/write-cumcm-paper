#!/usr/bin/env python3
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from pypdf.generic import ContentStream


REPO_ROOT = Path(__file__).resolve().parents[1]
GENERATOR = REPO_ROOT / "tests" / "fixtures" / "format-stress" / "generate_fixture.py"
AUDITOR = REPO_ROOT / "src" / "write-cumcm-paper" / "scripts" / "audit_format.py"
INTEGRATION_TOOLS = ("latexmk", "xelatex", "xdvipdfmx", "pdfinfo", "pdffonts")


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=REPO_ROOT,
        check=False,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def generate(output: Path, pages: int, *, build: bool) -> subprocess.CompletedProcess[str]:
    command = [
        sys.executable,
        str(GENERATOR),
        str(output),
        "--target-main-pages",
        str(pages),
    ]
    if build:
        command.append("--build")
    return run(command)


def audit(output: Path) -> subprocess.CompletedProcess[str]:
    return run(
        [
            sys.executable,
            str(AUDITOR),
            str(output / "main.tex"),
            "--pdf",
            str(output / "main.pdf"),
            "--log",
            str(output / "main.log"),
            "--aux",
            str(output / "main.aux"),
            "--ai-details-tex",
            str(output / "ai-use-details.tex"),
            "--ai-details-pdf",
            str(output / "AI 工具使用详情.pdf"),
            "--support-archive",
            str(output / "支撑材料.zip"),
        ]
    )


def main_pages(aux_path: Path) -> int:
    text = aux_path.read_text(encoding="utf-8", errors="replace")

    def page(label: str) -> int:
        match = re.search(
            rf"\\newlabel\{{{re.escape(label)}\}}\{{\{{.*?\}}\{{(\d+)\}}",
            text,
        )
        if match is None:
            raise AssertionError(f"missing AUX label: {label}")
        return int(match.group(1))

    return page("cumcm:main-end") - page("cumcm:body-start") + 1


class FormatStressFixtureTests(unittest.TestCase):
    def test_generated_source_covers_required_format_stress_cases(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "fixture"
            completed = generate(output, 30, build=False)
            self.assertEqual(completed.returncode, 0, completed.stdout + completed.stderr)

            main_tex = (output / "main.tex").read_text(encoding="utf-8")
            for required in (
                r"\begin{cumcmabstract}",
                r"\keywords{",
                r"\begin{align}",
                r"\begin{subfigure}",
                r"\begin{longtable}",
                r"\noindent\resizebox{\textwidth}{!}",
                r"\begin{algorithm}",
                r"\url{https://example.com/",
                r"\supportfile{data/中文字段与长文件名结果表.csv}",
                r"\supportfile{code/路径与文件名测试_最终版本.py}",
                r"\lstinputlisting",
                r"\CumcmMainMatterEnd",
            ):
                self.assertIn(required, main_tex)

            self.assertTrue((output / "data" / "long-results.csv").is_file())
            self.assertTrue((output / "code" / "solver.py").is_file())
            self.assertEqual(len(list((output / "figures").glob("*.pdf"))), 9)

            with Image.open(output / "figures" / "heatmap-320dpi.png") as image:
                dpi = image.info.get("dpi", (0, 0))
                self.assertGreaterEqual(min(dpi), 300)

            vector_reader = PdfReader(output / "figures" / "vector-01.pdf")
            vector_page = vector_reader.pages[0]
            resources = vector_page["/Resources"].get_object()
            self.assertNotIn("/Font", resources)
            content = ContentStream(vector_page.get_contents(), vector_reader)
            operators = {operation[1] for operation in content.operations}
            self.assertTrue({b"BT", b"Tf", b"TL", b"ET"}.isdisjoint(operators))

    @unittest.skipUnless(
        all(shutil.which(tool) for tool in INTEGRATION_TOOLS),
        "requires XeLaTeX and Poppler command-line tools",
    )
    def test_30_page_fixture_passes_and_31_page_fixture_fails_only_limit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            results: dict[int, subprocess.CompletedProcess[str]] = {}
            for pages in (30, 31):
                output = root / f"fixture-{pages}"
                generated = generate(output, pages, build=True)
                self.assertEqual(
                    generated.returncode,
                    0,
                    generated.stdout + generated.stderr,
                )
                self.assertEqual(main_pages(output / "main.aux"), pages)
                log = (output / "main.log").read_text(encoding="utf-8", errors="replace")
                self.assertNotIn("Overfull \\hbox", log)
                self.assertNotIn("Missing character", log)
                results[pages] = audit(output)

            self.assertEqual(results[30].returncode, 0, results[30].stdout)
            self.assertNotIn("ERROR:", results[30].stdout)

            self.assertEqual(results[31].returncode, 1, results[31].stdout)
            errors = [
                line for line in results[31].stdout.splitlines() if line.startswith("ERROR:")
            ]
            self.assertEqual(len(errors), 1, results[31].stdout)
            self.assertRegex(errors[0], r"31.*30")


if __name__ == "__main__":
    unittest.main()
