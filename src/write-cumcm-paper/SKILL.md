---
name: write-cumcm-paper
description: Write, revise, typeset, audit, and deliver a complete Chinese CUMCM mathematical-modeling paper from an already approved human modeling package produced by F:\train. Use for full-paper drafting, evidence-preserving revision, LaTeX/PDF delivery, supporting-material organization, logic and format audits, or AI-use disclosure. Do not use for modeling, route selection, package finalization, new calculations, result generation, or verification-only work.
---

# Write CUMCM Paper

Consume one approved `F:\train` package and turn it into a paper. Do not perform
upstream modeling or package finalization.

## Upstream gate

1. Identify the package under `F:\train`.
2. Run `python F:\train\scripts\validate_process_intake.py <package> --ready-for-writing`.
3. Stop and return the package to `train` if the command is nonzero.
4. After it passes, read only `human-package.json`, `approval.json`, manifest-declared
   `final/` files, and official `source/` inputs needed to understand the problem.
   Never read `process/`.

The approved package owns every model choice, data convention, formula, numerical
result, figure, validation claim, limitation, and rejected route. Preserve them.
Never run model code, calculate a new result, choose between process routes, alter
`final/`, or generate/approve package manifests. Send any missing, conflicting, or
suspect modeling evidence back to `F:\train`.

## Writing routes

| Route | Use when | Read before acting |
|---|---|---|
| `writing` | Turn one approved package into a complete paper | `references/paper-writing-workflow.md` |
| `revision` | Revise an existing paper without changing the approved package | `references/paper-writing-workflow.md`, then `references/logic-audit.md` |
| `delivery` | Typeset, audit, or package an already written paper | `references/delivery-profiles.md`, `references/latex-output.md`, `references/completion-contract.md` |

## Non-negotiable writing rules

- Treat “write/generate/show a paper” as a complete-paper request unless the user
  explicitly requests an outline, sample, short draft, or word limit.
- Do not invent results, validation, citations, model advantages, or superiority claims.
- Do not use a fixed body-character minimum as a completion gate. Report counts only
  as diagnostics.
- Build one evidence row for each result-bearing model or claim from the approved
  manifest and final artifacts. Record the requirement, adopted model, result,
  validation target, method, and validation artifact. A planned check or prose
  limitation is not a validation artifact.
- Distinguish structural or feasibility checks from accuracy evidence. Preserve the
  package's validation status and bounded limitations; do not upgrade a claim while writing.
- Keep one canonical audited PDF. Store build products and page renders outside the
  release directory and remove disposable renders after visual QA.
- Require an independent fresh Agent to audit every complete paper against
  `references/logic-audit.md`.
- Completion requires `scripts/audit_completion.py` in `writing` mode to exit with zero errors.

## Paper-writing contract

For every question, make this approved chain explicit:

`requirement → data/variables → assumptions → model and derivation → parameter determination and solution → numerical result → interpretation → supplied validation or bounded limitation → direct answer`

Enumerate and read every manifest-declared narrative artifact for each question,
including `full-solution` or other preserved reasoning files; do not stop after
`solution.md`. Use those full adopted materials as primary content. Mention rejected
routes only as brief comparison context supported by the package. Use supplied
information-bearing figures and tables; never fabricate a missing result or figure.

Write result-bearing body sections before the abstract. Complete all questions before
reacting to character counts. Repair writing links only; do not repair modeling evidence
inside the writing repository.

## Delivery profile

Read `references/delivery-profiles.md` before creating a workspace.

- Default to `review-paper`: complete argument, executable code only in support files.
- Use `cumcm-2026-submission` only for an official 2026 submission or an explicit request;
  complete runnable source code then appears in both appendix and support archive.
- Use a newer official rule or user template when supplied, and freeze it in the task root.

## Typeset and finish

1. Initialize the workspace from `references/output-layout.md` and copy
   `assets/latex-template/` rather than editing it in place.
2. Follow `references/paper-writing-workflow.md` and load only its routed references.
3. Build with `scripts/build_latex.py` using native equations, captions, tables, and references.
4. Run `scripts/audit_paper.py` and `scripts/audit_format.py` with the selected profile.
5. Render and inspect every page; record `qa/visual-qa.json` and remove disposable renders.
6. Have a fresh Agent write `qa/logic-audit.json` matching `assets/logic-audit.schema.json`.
7. Create `qa/completion.json` with `mode: "writing"` and run `scripts/audit_completion.py`.
8. Deliver the release PDF first, then editable sources and the support archive. Report
   page/count diagnostics and every audit status.
