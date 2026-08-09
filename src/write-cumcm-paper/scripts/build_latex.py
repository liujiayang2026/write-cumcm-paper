#!/usr/bin/env python3
"""Compile a Chinese LaTeX paper with latexmk or two XeLaTeX passes."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path


def run(command: list[str], cwd: Path) -> None:
    print("RUN:", " ".join(command))
    completed = subprocess.run(command, cwd=cwd, check=False)
    if completed.returncode:
        raise SystemExit(completed.returncode)


def executable_candidates(
    name: str,
    tex: Path,
    environment: Mapping[str, str] | None = None,
) -> list[Path]:
    """Return deterministic fallback locations for a TeX executable."""
    env = os.environ if environment is None else environment
    executable = f"{name}.exe" if os.name == "nt" else name
    candidates: list[Path] = []

    for key in ("CUMCM_TEX_BIN", "MIKTEX_BIN", "TEXLIVE_BIN"):
        if value := env.get(key):
            candidates.append(Path(value) / executable)

    if local_app_data := env.get("LOCALAPPDATA"):
        candidates.append(
            Path(local_app_data)
            / "Programs"
            / "MiKTeX"
            / "miktex"
            / "bin"
            / "x64"
            / executable
        )
    for key in ("ProgramFiles", "ProgramFiles(x86)"):
        if program_files := env.get(key):
            candidates.extend(
                (
                    Path(program_files)
                    / "MiKTeX"
                    / "miktex"
                    / "bin"
                    / "x64"
                    / executable,
                    Path(program_files) / "MiKTeX" / "bin" / "x64" / executable,
                )
            )

    search_roots = list(
        dict.fromkeys((*tex.parents, *Path(__file__).resolve().parents))
    )
    for parent in search_roots:
        candidates.extend(
            (
                parent
                / "paper_skill_materials"
                / "miktex"
                / "miktex"
                / "bin"
                / "x64"
                / executable,
                parent / "miktex" / "miktex" / "bin" / "x64" / executable,
                parent / "tools" / "miktex" / "bin" / "x64" / executable,
            )
        )
    return list(dict.fromkeys(candidates))


def find_executable(
    name: str,
    tex: Path,
    environment: Mapping[str, str] | None = None,
) -> str | None:
    """Find an executable on PATH or in known project-local TeX locations."""
    if found := shutil.which(name):
        return found
    for candidate in executable_candidates(name, tex, environment):
        try:
            if candidate.is_file():
                return str(candidate)
        except OSError:
            continue
    return None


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

    latexmk_on_path = shutil.which("latexmk")
    xelatex_on_path = shutil.which("xelatex")
    xelatex = find_executable("xelatex", tex)
    perl_on_path = shutil.which("perl")
    use_latexmk = bool(
        latexmk_on_path
        and xelatex_on_path
        and (os.name != "nt" or perl_on_path)
    )
    if use_latexmk:
        run(
            [
                str(latexmk_on_path),
                "-xelatex",
                "-interaction=nonstopmode",
                "-halt-on-error",
                f"-outdir={output_dir}",
                tex.name,
            ],
            tex.parent,
        )
    elif xelatex:
        command = [
            xelatex,
            "-interaction=nonstopmode",
            "-halt-on-error",
            f"-output-directory={output_dir}",
            tex.name,
        ]
        run(command, tex.parent)
        run(command, tex.parent)
    else:
        raise SystemExit(
            "Neither latexmk nor xelatex was found on PATH or in known "
            "MiKTeX/project-local locations"
        )
    pdf = output_dir / f"{tex.stem}.pdf"
    if not pdf.is_file():
        raise SystemExit(f"Compilation reported success but PDF is missing: {pdf}")
    print(f"OK: {pdf}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
