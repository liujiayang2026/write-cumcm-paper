---
name: write-cumcm-paper
description: Finalize human CUMCM modeling materials into an approved package, or write, revise, typeset, and audit a complete Chinese mathematical-modeling paper. Use for CUMCM package finalization, full-paper writing, paper revision, LaTeX/PDF delivery, supporting-material organization, evidence and logic audits, or AI-use disclosure.
---

# Write CUMCM Paper

Route the task first, then load only the references required by that route. Keep package finalization, paper writing, and independent logic auditing in separate Agent roles.

## Non-negotiable rules

- Treat “write/generate/show a paper” as a complete-paper request unless the user explicitly asks for an outline, sample, short draft, or word limit.
- Preserve the user-selected model, data convention, numerical results, and limitations. Never invent results, validation, citations, or superiority claims.
- Do not use a fixed body-character minimum as a completion gate. Report character counts only as diagnostics.
- Use `writing` only for approved existing results. Use `analysis-and-paper` when this task computes any new result entering the paper, and preserve a reusable entry point, exact command, successful log, machine-readable results, and random seeds.
- In package workflows, a Finalizer cannot approve its own output or continue as the writing Agent. The writing Agent must require `human-package.json`, run `validate_human_package.py --require-approved`, and never read `process/`.
- Keep one canonical audited PDF. Put build products and page renders outside the release directory; remove rendered pages after visual QA.
- Require an independent fresh Agent to audit every complete paper against `references/logic-audit.md`.
- Completion requires `audit_completion.py` to exit with zero errors.

## Select the route

| Route | Use when | Read before acting |
|---|---|---|
| `finalize-package` | Human `source/` and `process/` must become a reviewable canonical `final/` | `references/human-package-standard.md` |
| `writing` | An approved package already contains every adopted result | `references/paper-writing-workflow.md` |
| `revision` | An existing paper must be corrected or expanded without changing the adopted model | `references/paper-writing-workflow.md`, then `references/logic-audit.md` |
| `analysis-and-paper` | New calculations will enter the paper | `references/paper-writing-workflow.md` and `references/verification-and-results.md` |
| `verification` | The deliverable is an independent result check | `references/verification-and-results.md` and `references/completion-contract.md` |

If materials contain competing process versions, use `finalize-package`; do not silently choose a route while writing.

## Select the delivery profile

Read `references/delivery-profiles.md` before creating a workspace.

- Default to `review-paper` for ordinary drafting and review: the PDF contains the complete argument but no executable code; code stays in the support archive.
- Use `cumcm-2026-submission` only for an official 2026 submission or when the user explicitly requests that format; complete runnable source code then appears in both the appendix and support archive.
- A newer official rule, event-specific rule, or user-supplied template may define another profile. Copy the selected profile into the task root so the audit has a local ruleset source.

Do not express a stable delivery choice as an ad hoc audit exception.

## Evidence and validation

Create one row for each result-bearing model or claim in the evidence map. Each row must identify the requirement, adopted idea, model or algorithm, code/data, result or figure, validation target, method, and validation artifact; a planned check or prose limitation is not a validation artifact.

Distinguish structural or feasibility checks from accuracy or generalization evidence. Do not label a prediction model `已核对` when it only passes nonnegativity, closure, schema, constraint, or execution checks. When supplied material permits holdout, back-test, leave-entity-out, paired-proxy, or comparable-sample validation, require that evidence before using a resolved status; otherwise mark the gap and limit the affected claim.

## Paper-writing contract

For every question, make the following chain explicit:

`requirement → data/variables → assumptions → model and derivation → parameter determination and solution → numerical result → interpretation → validation or bounded limitation → direct answer`

Use full adopted solution files as primary writing material. Present rejected routes briefly only to show the comparison and selection basis. Use information-bearing figures and tables already supported by the package; never fabricate a missing figure.

Write the result-bearing body before the abstract. Complete all questions before reacting to total character count. Repair only evidence-backed missing links; do not inflate length with repeated frameworks, summaries, or generic discussion.

## Typeset and finish

1. Initialize the standardized workspace described in `references/output-layout.md`; copy `assets/latex-template/` rather than editing it in place.
2. Read the task-relevant references listed in `references/paper-writing-workflow.md` before drafting their corresponding content.
3. Build with `scripts/build_latex.py`; use native equations, captions, tables, and cross-references.
4. Run `scripts/audit_paper.py` and `scripts/audit_format.py` using the selected delivery profile.
5. Render and inspect every page, record `qa/visual-qa.json`, and delete disposable renders.
6. Have a fresh Agent produce `qa/logic-audit.json` matching `assets/logic-audit.schema.json`.
7. Create `qa/completion.json` and run `scripts/audit_completion.py`.
8. Deliver the single release PDF first, then the editable version directory and support archive. Report body pages, body and per-question Chinese-character counts, figure/table counts, and every audit status.
