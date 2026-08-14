"""Build label-free grading packages for a frozen factorial experiment."""

from __future__ import annotations

import argparse
import json
import shutil
import zipfile
from pathlib import Path


TEXT_SUFFIXES = {
    ".csv",
    ".json",
    ".log",
    ".md",
    ".py",
    ".tex",
    ".txt",
    ".yaml",
    ".yml",
}
EXCLUDED_NAMES = {
    "codex.log",
    "last-message.txt",
    "run-metadata.json",
    "support-materials.zip",
}


def scrub_text(text: str, source: Path, repo: Path) -> str:
    source_variants = {
        str(source),
        source.as_posix(),
        str(source.resolve()),
        source.resolve().as_posix(),
    }
    replacements: list[tuple[str, str]] = []
    for value in sorted(source_variants, key=len, reverse=True):
        replacements.append((value, "submission"))
    replacements.extend(
        [
            (str(repo.resolve()), "repository"),
            (repo.resolve().as_posix(), "repository"),
            ("with-skill", "arm-hidden"),
            ("no-skill", "arm-hidden"),
            ("write-cumcm-paper", "paper-workflow"),
            ("Without Skill", "Hidden workflow"),
            ("With Skill", "Hidden workflow"),
            ("without Skill", "hidden workflow"),
            ("with Skill", "hidden workflow"),
            ("SKILL.md", "workflow-guide.md"),
            ("Skill", "workflow"),
            ("skill", "workflow"),
        ]
    )
    for old, new in replacements:
        text = text.replace(old, new)
    return text


def copy_submission(source: Path, destination: Path, repo: Path) -> None:
    for path in source.rglob("*"):
        lower_name = path.name.casefold()
        if (
            not path.is_file()
            or path.name in EXCLUDED_NAMES
            or path.suffix.casefold() == ".zip"
            or "ai-use-details" in lower_name
            or lower_name.startswith("ai ")
        ):
            continue
        relative = path.relative_to(source)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() in TEXT_SUFFIXES:
            raw = path.read_bytes()
            encoding = "utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in raw[:200] else "utf-8-sig"
            try:
                text = raw.decode(encoding)
            except UnicodeDecodeError:
                shutil.copy2(path, target)
            else:
                target.write_text(scrub_text(text, source, repo), encoding="utf-8")
        else:
            shutil.copy2(path, target)


def rebuild_support_archive(submission: Path) -> None:
    archive = submission / "support-materials.zip"
    allowed = [
        "code",
        "results",
        "figures",
        "verification",
        "evidence-map.md",
        "run-report.md",
        "support-content-list.md",
        "support-contents.md",
    ]
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as handle:
        for name in allowed:
            path = submission / name
            if path.is_file():
                handle.write(path, path.relative_to(submission).as_posix())
            elif path.is_dir():
                for child in sorted(path.rglob("*")):
                    if child.is_file():
                        handle.write(child, child.relative_to(submission).as_posix())


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--experiment", default="2x2-v2")
    parser.add_argument(
        "--map",
        dest="map_path",
        default="practice/cumcm-2017-b/experiment-admin/blind-map-2x2-v2.json",
    )
    parser.add_argument("--output", default="outputs/blind-grading/2x2-v2")
    args = parser.parse_args()

    repo = Path(__file__).resolve().parents[1]
    mapping = json.loads((repo / args.map_path).read_text(encoding="utf-8"))
    output_root = repo / args.output
    output_root.mkdir(parents=True, exist_ok=True)

    public_index = []
    for assignment in mapping["assignments"]:
        code = assignment["anonymous_code"]
        case_id = assignment["case_id"]
        repetition = int(assignment["repetition"])
        runner_arm = assignment["runner_arm"]
        source = (
            repo
            / "outputs"
            / "training"
            / case_id
            / args.experiment
            / f"{runner_arm}-r{repetition}"
        )
        package = output_root / code
        if package.exists():
            shutil.rmtree(package)
        submission = package / "submission"
        submission.mkdir(parents=True)
        copy_submission(source, submission, repo)
        rebuild_support_archive(submission)

        context = package / "grader-context"
        shutil.copytree(repo / "practice" / case_id / "input", context / "input")
        shutil.copy2(repo / "evals" / "benchmarks" / case_id / "rubric.json", context / "rubric.json")
        shutil.copy2(repo / "evals" / "rubrics" / "cross-case-v1.json", context / "cross-case-rubric.json")
        (context / "grading-instructions.md").write_text(
            "Grade only the anonymous submission against rubric.json and cross-case-rubric.json. "
            "Do not infer or mention the hidden experimental arm. Use only paths inside this package as evidence.\n",
            encoding="utf-8",
        )
        public_index.append({"anonymous_code": code, "package_path": package.relative_to(repo).as_posix()})

    (output_root / "public-index.json").write_text(
        json.dumps({"schema_version": 1, "experiment_id": args.experiment, "packages": public_index}, indent=2),
        encoding="utf-8",
    )
    print(f"Prepared {len(public_index)} anonymous grading packages")


if __name__ == "__main__":
    main()
