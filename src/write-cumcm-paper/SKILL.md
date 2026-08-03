---
name: write-cumcm-paper
description: Write, revise, and typeset high-quality Chinese CUMCM papers from user-provided problem statements, per-question solution ideas, code, data, process notes, numerical results, and figures. Use when Codex needs to turn a mathematical-modeling project into a coherent contest paper, strengthen its reasoning and exposition without changing the supplied modeling route, create compliant LaTeX/PDF or optional DOCX output, organize appendices and supporting files, check the 2026 CUMCM format, or prepare the required AI-use details.
---

# Write CUMCM Paper

Turn the user's completed or substantially completed modeling work into a defensible CUMCM paper. Writing is the default task. Preserve the supplied solution route and make its reasoning, equations, results, and conclusions legible to judges.

## Operating Contract

- Treat requests to `write a paper`, `generate a paper`, or `show me the result/effect` as full-paper delivery. Do not silently downgrade them to an outline, sample, compressed demonstration, or paper skeleton. Use a shorter mode only when the user explicitly asks for an outline, abstract, short draft, sample, or specified word limit.
- Classify the task before work begins. Use `writing` only when all adopted model results were supplied by the user; use `analysis-and-paper` when this task computes any new result that enters the paper; use `verification` when the requested deliverable is an independent check rather than a paper. If verification also changes or supplies paper results, use `analysis-and-paper`.
- In `analysis-and-paper`, preserve a reusable entry point, exact command, working directory, successful run log, machine-readable results, and random seeds when applicable. Inline terminal code and conversation logs are not deliverable analysis artifacts.
- For a standard four-question CUMCM paper, target 15,000--18,000 Chinese characters in the body by default. Count from problem restatement through model evaluation; exclude the abstract, references, appendices, code, supporting-material lists, and AI-use details. Treat 15,000 as a completion gate, not a writing target to evade with formulas, tables, figures, or code.
- Treat the character count as a final completeness backstop, never as the controller for drafting. Before writing, allocate an evidence-based body budget and aim the first complete draft at 15,800--16,800 Chinese characters so normal revision, compression, and deletion do not turn the audit into threshold chasing.
- Never grow a short draft by repeatedly appending general framework, discussion, summary, or near-synonymous wording merely to cross the gate. If an audit is short, return to the evidence map and repair the underdeveloped question-specific reasoning. When the gap is below 500 characters, do not micro-edit prose to clear the threshold; run the coherence and evidence audit first.
- Treat the problem statement, solution ideas, code, data, outputs, and figures as source material. Do not silently replace the model or optimize a different problem.
- Do not invent data, numerical results, derivations, tests, citations, parameter sources, or claims of superiority.
- Complete harmless exposition gaps—definitions, transitions, notation, and derivation steps—when they follow uniquely from the supplied route.
- Ask only when a missing choice would change the model, result, or conclusion. Do not stop at routine approval gates.
- When materials conflict, identify the exact conflict and continue with unaffected writing. Use a clearly marked placeholder only where the conflict blocks a result.
- Keep diagnostics and internal checks out of formal prose unless they are part of the model analysis.
- Verify or rerun code only when requested, when a result cannot be interpreted, or when materials materially disagree. Never make reproduction a prerequisite for writing.
- Preserve original files. Put generated papers, optional verification work, and revised figures in separate directories.
- Treat Markdown, HTML, ReportLab, and similar quick renders as previews only. A formal paper PDF must come from the LaTeX workflow or a separately verified Word export with native equations, captions, tables, and cross-references.
- Keep output directories lean. Render PDF pages into a temporary QA directory, delete them after inspection unless a minimal defect image is needed, and identify one audited PDF as the primary deliverable instead of leaving ambiguous duplicates.

## Read References As Needed

- Before outlining or drafting, read [references/official-2026-format.md](references/official-2026-format.md) and [references/writing-rules.md](references/writing-rules.md).
- Before adding assumptions, derivations, model names, or contribution claims, read [references/assumptions-and-modeling.md](references/assumptions-and-modeling.md).
- Before creating equations, figures, tables, or captions, read [references/formulas-figures-tables.md](references/formulas-figures-tables.md).
- Before checking code or outputs, read [references/verification-and-results.md](references/verification-and-results.md).
- Before references, appendices, supporting files, or AI disclosure, read [references/citations-appendix-ai.md](references/citations-appendix-ai.md).
- Before generating LaTeX, PDF, or DOCX, read [references/latex-output.md](references/latex-output.md).
- Before creating the evidence map and before declaring a full paper or verification task complete, read [references/completion-contract.md](references/completion-contract.md).

## Workflow

### 1. Map The Evidence

1. Accept individual files or a flexible project directory; do not require fixed names.
2. When a directory is supplied, run `scripts/inventory_materials.py <project-dir> --format markdown`.
3. Create the JSON evidence map defined in `references/completion-contract.md`. Within each question, create one row for each result-bearing model or claim: requirement → idea → model/algorithm → code/data → result/figure → validation.
4. Before drafting, make every result-bearing row name the validation target, method, and validation artifact paths, plus the precise status, gap reason when applicable, and affected conclusion. If no artifact exists, use `未验证` with the reason and affected claim; a planned check or prose limitation is not a validation artifact.
5. Distinguish structural or feasibility checks—such as nonnegativity, closure, constraint satisfaction, schema checks, and successful execution—from evidence that a prediction, classification, or association model is accurate or generalizes.
6. Do not label a prediction model `已核对`, fully resolved, or validated when it has only feasibility checks. When supplied data make a holdout, back-test, leave-entity-out, paired-proxy, or comparable-sample check possible, require that evidence before using a resolved status; otherwise mark the validation gap and limit the claim.
7. Separate writing gaps from modeling gaps. Resolve writing gaps directly; report only modeling gaps affecting correctness or a requested answer.
8. Infer a paper plan and proceed unless competing interpretations would materially change it.
9. Keep the evidence map until final audit. Every requested question must map to a body section, a direct answer, at least one result-bearing artifact, and an appropriate validation artifact or explicit validation gap. A gap blocks only the affected validation claim, not unaffected writing.

### 2. Design The Argument

1. Default to the original contest title. Propose another title only when it is more precise and the user wants one.
2. Build the body around the questions, not around a catalogue of algorithms.
3. For each question specify its direct answer, evidence, necessary equations, solving steps, result display, and suitable check.
4. Reuse shared definitions and models; explain how later questions extend earlier ones.
5. Plan figures and tables for information value. Do not add decorative or repeated displays.
6. Set a section-level body budget before drafting. For a standard four-question paper, target 15,800--16,800 Chinese characters in the first complete draft, reserve most space for the four result-bearing questions, and justify every allocation by available evidence. Record the planned budget in the evidence map; do not expose it in the paper.
7. If an existing paper is below the full-paper gate, do not use its current length or heading count as the expansion plan. Audit it first, classify each missing passage as analysis, derivation, solution, result interpretation, validation, or limitation, and rebuild the argument around those gaps.

### 3. Draft The Result-Bearing Body

Write the body before the abstract. Use only the subsections the question needs:

`问题分析 → 数据或变量准备 → 模型建立 → 求解方法 → 结果表示与分析 → 检验或讨论 → 本问结论`

- Explain why the mathematical representation matches the question.
- Define important symbols and connect each constraint to a real condition.
- Describe standard algorithms through their role, inputs, key parameters, modifications, stopping rule, and outputs in this problem; avoid textbook surveys.
- Put decisive results in the body and explain their meaning, comparison, feasibility, or limitation.
- Adjust depth by question; do not force identical subsection counts or equal lengths.
- Add concise pseudocode or a problem-specific flowchart only when it improves reproducibility or explains a nontrivial process.
- For every question, include the problem-specific analysis, data or variable preparation, model construction, solving procedure, numerical results, interpretation, validation or limitation, and a visible conclusion. Tables, figures, formulas, and code do not replace prose that explains the reasoning chain.
- After drafting each question, compare it with the evidence map and record its Chinese-character count as a diagnostic. Expand only missing reasoning supported by supplied evidence; never append a generic section merely because a counter is low.
- Complete all questions before reacting to the total count. A low interim count is evidence of an incomplete argument plan, not a request for extra adjectives, repeated conclusions, or duplicated global discussion.

### 4. Complete The Paper

1. Write concise restatement, overall analysis, necessary assumptions, and a unified symbol table after the argument is stable.
2. Evaluate the model from demonstrated properties: strengths, scope, weaknesses, and actionable improvements.
3. Write the abstract last. Give every question its method, principal result, and conclusion.
4. Keep the Chinese abstract and 3–5 Chinese keywords on the first page. Do not use cross-references in place of answers.
5. Add authentic references, the supporting-material list, complete runnable source code in the appendix, and, when AI was used, the AI-use details that must be listed and packaged with the support materials.
6. Run a compression and coherence pass before typesetting: remove repeated statements across problem analysis, overall framework, per-question conclusions, overall conclusions, and model evaluation; merge sections that perform the same argumentative role; verify that each paragraph advances a distinct claim.

### 5. Typeset And Audit

1. Copy `assets/latex-template/` into the output directory; never draft inside the installed skill.
2. Use a supplied current-year official template when available; otherwise use the built-in 2026 baseline. Keep `\CumcmBodyStart` after the keywords and `\CumcmMainMatterEnd` immediately before the appendix so the body-page limit can be audited.
3. Build the paper with `scripts/build_latex.py`. When AI was used, also build `ai-use-details.tex`, rename the output to `AI 工具使用详情.pdf`, list it in the appendix, and place it inside the ZIP or RAR support archive. When AI was not used, omit the AI file and place the official no-AI declaration after the references.
4. For the `cumcm-2026` ruleset, place complete runnable source code in both the paper appendix and the support archive. Only a newer or more specific official rule may select another placement.
5. Run the deterministic format gate:

   `python scripts/audit_format.py <main.tex> --pdf <main.pdf> --log <main.log> --aux <main.aux> --code-placement both --ai-details-tex <ai-use-details.tex> --ai-details-pdf <AI 工具使用详情.pdf> --support-archive <支撑材料.zip>`

   Omit the AI arguments only when the paper contains the official no-AI declaration. Omit the support archive only when the appendix declares that there is no support material. For an official custom template without the built-in page labels, pass `--main-pages <正文页数>`.

6. Run `scripts/audit_paper.py <main.tex> --log <main.log> --code-placement both` for content-structure diagnostics. Format-gate errors and content-audit errors are separate and both block delivery.
7. Treat a near-threshold or high-similarity content warning as a request for manual coherence review, not as a request to add words.
8. Render every PDF page into a disposable QA directory and inspect the one-page abstract and first-paragraph indent, margins, headings, native equations, caption positions, floats, appendix, code, page numbers, blank pages, and identity leakage. Record the checks in `visual-qa.json`, then delete page renders. PDF text extraction is not a substitute for visual review because Chinese fonts may lack reliable Unicode maps.
9. Create `qa/completion.json` using `references/completion-contract.md` and run `scripts/audit_completion.py qa/completion.json`. This coordinator reruns applicable audits and blocks completion when evidence, analysis artifacts, formal output, or visual QA are incomplete.
10. Before declaring completion, report the body Chinese-character count, body page count, per-question character counts, figure/table counts, format-gate status, content-audit status, and completion-audit status.
11. Deliver one clearly named audited PDF first, followed by the editable source/version folder and support archive. If using a `projectN_vM/` version directory, place `projectN_vM.pdf` beside that folder in their common parent and keep previews, page renders, build files, and support archives out of that parent level. `AI 工具使用详情.pdf` belongs inside the support archive and is not a separate third submission file. Export DOCX only when requested and verify it separately.

## Optional Verification Mode

Use only under the conditions in the operating contract:

1. Create an isolated copy with `scripts/create_verification_workspace.py`; never patch originals.
2. Record commands, environment, inputs, outputs, errors, and tolerances.
3. Label the precise checked claim as `已核对`, `部分一致`, `无法核对`, `未验证`, or `材料冲突`; never let a checked output constraint promote the whole model to `已核对`.
4. Ask before installing dependencies or changing the environment.
5. Keep diagnostics separate; change formal prose only after evidence or user direction resolves the issue.
6. For a standalone verification deliverable, create a `verification` completion manifest. Its workspace manifest, entry point, run log, and machine-readable results must remain inside the isolated verification workspace; `未验证` cannot be the terminal status of a completed verification task.

## Quality Bar

- Full-paper requests produce a full paper, never a compressed demonstration inferred from casual wording.
- A standard four-question body contains 15,000--18,000 Chinese characters by default, excluding abstract, references, appendices, code, and AI-use details. A body below 15,000 is incomplete unless the user explicitly requested a short draft.
- Passing 15,000 characters does not establish quality. The final paper must survive a deletion-oriented coherence pass without relying on repeated framework, discussion, summary, or conclusion sections to remain complete.
- Every question has a direct, visible answer in both body and abstract.
- The chain from assumptions and variables to model, solution, result, and conclusion is traceable.
- Every result-bearing model has a named validation artifact or a visible validation gap, and status labels apply only to the exact claim the artifact checks.
- Every result computed during the task is preserved through a reusable entry point and machine-readable output linked from the evidence map.
- Important values, units, precision, and conclusions agree across prose, equations, tables, figures, and abstract.
- Model building and solving are explained; neither code listings nor result dumps replace mathematical exposition.
- Innovation claims are concrete and conservative; citations and validations are real.
- No generic AI filler, fabricated evidence, unresolved placeholders, identity information, or rule violations remain.
- The 2026 electronic-paper baseline is met: A4, margins at least 2.5 cm, summary first page, no contents page, body at most 30 pages, and complete code in the appendix.
- Full-paper and standalone verification work is not complete until `audit_completion.py` exits with zero errors.
