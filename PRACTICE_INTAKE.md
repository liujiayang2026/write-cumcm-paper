# CUMCM practice intake checklist

Use this checklist for the next full contest simulation. The first run freezes
the current skill and supplied materials; do not revise the skill while the
paper is being generated.

## Required materials

1. Complete original problem statement
   - Official PDF, Word file, or complete images.
   - Include every question, data note, unit, constraint, and submission rule.
2. Official attachments
   - Original spreadsheets, CSV files, images, documents, or other data.
   - Preserve original filenames and do not preprocess them in place.
3. Per-question solution route
   - Proposed model or algorithm for each question.
   - Why the route matches the question.
   - How later questions depend on earlier results.
4. Derivation and solving process
   - Variable definitions, assumptions, formulas, constraints, objectives, and
     algorithm steps.
   - Parameter sources, stopping rules, and unresolved choices.
5. Code and environment
   - Runnable source code and its entry command.
   - Dependency versions, random seeds, input paths, and expected outputs.
   - Record which scripts are final and which are exploratory.
6. Numerical results
   - Direct answer to every question.
   - Full-precision machine-readable results, not screenshots alone.
   - Units, precision rules, classifications, rankings, or schedules.
7. Figures and tables
   - Final figures and tables plus the code or data used to generate them.
   - Explain which conclusion each artifact supports.

## Useful additional context

- Existing draft, notes, references, or links.
- Modeling choices that must not be changed.
- Known conflicts, failed approaches, and uncertain conclusions.
- Team terminology, symbol conventions, and division of work.
- Target competition year and any supplied official template.
- Whether AI tools may be used and what disclosure is required.

## Simulation settings

Provide these before starting:

- Target year and problem identifier.
- Material directory path.
- Simulated time limit or deadline.
- Allowed internet and dependency-installation policy.
- Required deliverables: Markdown, LaTeX, PDF, DOCX, support archive, or all.
- Whether missing modeling work should be solved collaboratively or reported as
  unresolved.
- Dataset split (`train`, `validation`, or sealed `holdout`) and a shared
  `source_group` for every derivative of the same source problem.
- One or more controlled problem types: `optimization-scheduling`,
  `physics-mechanism`, `time-series-forecasting`, `multi-criteria-decision`,
  `graph-network-routing`, `classification-clustering`,
  `multi-objective-optimization`, or `data-analysis-statistics`.

## Recommended directory layout

```text
practice/<problem-id>/
  input/
    problem/
    data/
    human-model-package/
      human-process.json
      PROCESS_GUIDE.md
      source/
      process/
    references/
```

For a new human solution, initialize the V3 process-only structure described in
`src/write-cumcm-paper/references/human-package-standard.md`. Humans supply only
`source/` and route-centered `process/` materials. A Finalizer Agent generates
`final/` and `human-package.json`; a human reviews the generated package and
creates a hash-bound approval before a fresh paper-writing Agent may consume it.
Legacy packages must be normalized in a new directory rather than edited in
place. Do not add generated `final/` or approval files to a frozen legacy input
unless the benchmark is explicitly being replaced with a separately frozen V3
case.

Only `input/` is supplied initially. Generated evidence maps, verification
workspaces, papers, and review findings must go into separate output
directories so the source materials remain unchanged.

## First-run rules

- Freeze the current skill and input set before analysis.
- Inventory materials and build the evidence map before drafting.
- Do not invent missing data, results, validation, citations, or parameter
  sources.
- Preserve commands, seeds, logs, machine-readable results, and code entry
  points.
- Produce the complete paper and submission bundle before reviewing failures.
- Treat the first bundle as the simulated submission; do not silently edit it
  during scoring.
- Separate paper-specific corrections from reusable skill improvements.
- Never place variants from one `source_group` in different dataset splits.
- Keep `TRAINING_CONTEXT_BOUNDARY_V1` in the paired prompt. Neither arm may read
  grader-only files, evaluation records, another arm's output, or repository
  source; the with-Skill arm receives the intervention only through its isolated
  `CODEX_HOME`.
- Treat that context boundary as an evaluation protocol, not an operating-system
  read ACL. If a log shows either arm reading undeclared repository material,
  invalidate the comparison and record the deviation.
- Treat `timeout_seconds` as a recorded manual cutoff. The foreground runner
  deliberately does not terminate a process by PID.

## Initialize the case

```powershell
python dev/init_training_case.py <case-id> `
  --title "<problem title>" `
  --split train `
  --problem-type optimization-scheduling `
  --source-group <source-group>
```

Then fill the competition fields and every question in the generated manifest,
replace only the task paragraph in the generated prompt, add the real ignored
materials, and tailor the case rubric. Run
`python dev/validate_training_records.py --check-materials` before freezing.

The complete freeze, paired-run, finalization, blind-grading, failure, and
summary sequence is in `SESSION_HANDOFF_TRAINING_READY.md`.

## Next-session start message

```text
Continue F:\write-cumcm-paper and start the full practice problem.
Materials: <absolute path>
Target year/problem: <year and identifier>
Case id/source group/split/problem types: <values>
Time limit: <duration or deadline>
Deliverables: <requested files>
Internet/dependency policy: <policy>
```
