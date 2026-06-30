#!/usr/bin/env python3
"""Compile a Chinese LaTeX paper with latexmk or two XeLaTeX passes."""

from __future__ import annotations

import argparse
import shutil
import subprocess
from pathlib import Path


def run(command: list[str], cwd: Path) -> None:
    print("RUN:", " ".join(command))
    completed = subprocess.run(command, cwd=cwd, check=False)
    if completed.returncode:
        raise SystemExit(completed.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tex", type=Path)
    parser.add_argument("--output-dir", type=Path, help="Build directory; defaults to the TeX directory")
    args = parser.parse_args()
    tex = args.tex.resolve()
    if not tex.is_file():
        parser.error(f"not a file: {tex}")
    output_dir = (args.output_dir or tex.parent).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    if shutil.which("latexmk"):
        run(["latexmk", "-xelatex", "-interaction=nonstopmode", "-halt-on-error", f"-outdir={output_dir}", tex.name], tex.parent)
    elif shutil.which("xelatex"):
        command = ["xelatex", "-interaction=nonstopmode", "-halt-on-error", f"-output-directory={output_dir}", tex.name]
        run(command, tex.parent)
        run(command, tex.parent)
    else:
        raise SystemExit("Neither latexmk nor xelatex was found on PATH")
    pdf = output_dir / f"{tex.stem}.pdf"
    if not pdf.is_file():
        raise SystemExit(f"Compilation reported success but PDF is missing: {pdf}")
    print(f"OK: {pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
