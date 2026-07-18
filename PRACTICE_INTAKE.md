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

## Recommended directory layout

```text
practice/<problem-id>/
  input/
    problem/
    data/
    notes/
    code/
    results/
    figures/
    references/
```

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

## Next-session start message

```text
Continue F:\write-cumcm-paper and start the full practice problem.
Materials: <absolute path>
Target year/problem: <year and identifier>
Time limit: <duration or deadline>
Deliverables: <requested files>
Internet/dependency policy: <policy>
```
