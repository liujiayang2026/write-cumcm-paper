# Session handoff: practice-lessons fusion

Date: 2026-08-03

## Objective and branch

Integrate the field-tested lessons from `HH60701/write-cumcm-paper` without replacing the current engineering and benchmark history. Work was performed on `feature/fuse-practice-lessons`.

The persistent decision record is `FUSION_PLAN.md`. The local repository remains the engineering, test, and evaluation base; the teammate snapshot is an experience source, not a merge base.

## Implemented fusion

- Preserved the per-result validation target, method, artifact, proxy-check rules, precise status labels, 15,000-character full-paper gate, and frozen 2022 C benchmark.
- Added `writing`, `analysis-and-paper`, and `verification` modes.
- Added `references/completion-contract.md` and `scripts/audit_completion.py`.
- The completion coordinator validates evidence rows, task-root-relative paths, analysis or verification entry points, exact commands, working directories, run logs, machine-readable results, random seeds, visual QA, and official code placement. It then runs the real content and format auditors instead of trusting a handwritten pass flag.
- Confirmed from the official 2026 rules that complete runnable source code must appear in both the paper appendix and the support archive. `cumcm-2026` therefore forces `code_placement: both`; another ruleset needs a local source artifact.
- Added practical abstract rules: one paragraph per question, an internal answer checklist, a direct answer in each paragraph's final sentence, no result-by-reference wording, and first-paragraph indentation.
- Added native-formula, figure-caption-position, descriptive-table-title, formal-PDF, render-cleanup, single-primary-PDF, and appendix organization guidance.
- Implemented the abstract first-line indent in `cumcm-paper.sty`.
- Added Windows MiKTeX/project-local executable discovery and a direct XeLaTeX fallback when the `latexmk`/Perl route is not reliable.
- Updated the UI prompt to describe the evidence, content, format, and visual completion gates.

## Verification

- `python -m unittest discover -s tests -v`: 75 tests passed.
- The suite includes real XeLaTeX and Poppler builds: the 30-page fixture passes, and the 31-page fixture fails only the page-limit check.
- Official `quick_validate.py`: `Skill is valid!`.
- `git diff --check`: no whitespace errors.
- A separately built first page was rendered and visually checked. The abstract is on page 1 and its first line has the intended two-character indent; the temporary page image was deleted after inspection.
- Independent forward-testing against the frozen with-skill run 2 correctly refused to declare the 6,226-character Markdown output complete. It classified the work as `analysis-and-paper` and identified the missing reusable analysis, machine results, structured evidence map, formal PDF, source-code/support bundle, AI details, visual QA, and completion manifest.

## Preserved history

- Frozen run-1 and run-2 outputs and scoring files were not edited.
- The frozen 2022 C rubric was not changed.
- The teammate repository remains only under the ignored `.tmp/hh60701-review` review clone.

## Next work

1. Review this handoff and `FUSION_PLAN.md` before further edits.
2. Regenerate isolated benchmark provider profiles if the Cockpit sidecar changed.
3. Run a fresh 2022 C run 3 in new output directories under identical arm-level conditions; do not overwrite prior runs or change the frozen rubric.
4. Score whether the new completion gate actually preserves reusable analysis, machine results, validation status, full-paper length, LaTeX/PDF delivery, and visual QA.
5. After the regression run, add real optimization, physical-mechanism, time-series, multi-objective, and network/path problems so training is no longer concentrated on one data-analysis problem.
