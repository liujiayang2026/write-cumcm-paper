---
name: write-cumcm-paper
description: Stage, verify, write, and typeset Chinese papers for the China Undergraduate Mathematical Contest in Modeling (CUMCM/国赛) from user-provided problem statements, per-question solution ideas, source code, data, numerical outputs, and result figures. Use whenever Codex needs to inventory a mathematical-modeling project, reproduce results without modifying originals, audit assumptions, draft or revise a CUMCM paper section by section, rebuild publication-quality figures from verified data, create LaTeX/PDF output, optionally export DOCX, organize supporting materials, or generate the required AI-use statement.
---

# Write CUMCM Paper

Produce an evidence-backed Chinese CUMCM paper through explicit approval gates. Treat the user's model, code, data, and outputs as authoritative source artifacts, not material to silently repair.

## Non-Negotiable Rules

- Keep the original project read-only. Copy it to an isolated verification workspace before running code.
- Never modify the user's model, algorithm, parameters, source code, or supplied results without explicit authorization. Put diagnoses and suggestions in a separate report.
- Never invent data, results, derivations, assumptions, citations, validation outcomes, or references.
- Distinguish `已复现`, `部分复现`, `无法复现`, `存在冲突`, and `用户确认但未复现`.
- When reproduction fails, state the exact file, command, environment, failure location, expected result, actual result, likely causes, and affected paper content.
- Continue independent sections when one question is blocked; pause only the affected result-dependent content.
- Use an unverified supplied result only after the user explicitly confirms it. Do not imply in the paper that it was reproduced.
- Ask before installing dependencies or changing the execution environment.
- Create independent validation scripts only inside the verification workspace. Do not patch the original solution.
- Require user approval at every gate below. Do not skip a gate unless the user explicitly requests it.

## Load References Selectively

- Read [references/writing-rules.md](references/writing-rules.md) before outlining or drafting prose.
- Read [references/assumptions-and-modeling.md](references/assumptions-and-modeling.md) before proposing assumptions, model names, derivations, pseudocode, or innovation claims.
- Read [references/formulas-figures-tables.md](references/formulas-figures-tables.md) before writing equations, tables, captions, plots, or redrawing figures.
- Read [references/verification-and-results.md](references/verification-and-results.md) before running code, comparing outputs, validating models, or reporting numerical results.
- Read [references/citations-appendix-ai.md](references/citations-appendix-ai.md) before researching sources, building supporting materials, writing appendices, or producing the AI-use statement.
- Read [references/latex-output.md](references/latex-output.md) before creating LaTeX, PDF, or DOCX deliverables.

## Stage 1: Inventory Materials

1. Accept a flexible project directory; do not require fixed names or subdirectories.
2. Run `scripts/inventory_materials.py <project-dir> --format markdown` when a directory is provided.
3. Map every problem part to its idea notes, code, input data, outputs, and figures.
4. Report missing, ambiguous, duplicate, stale, or apparently unrelated files.
5. Produce a material manifest and wait for approval.

## Stage 2: Reproduce In Isolation

1. Run `scripts/create_verification_workspace.py <project-dir> <verification-dir>` to make a clean copy.
2. Detect languages, entry points, dependencies, expected commands, inputs, and outputs.
3. Ask before installing any missing dependency.
4. Run the unchanged code in the copied workspace and retain commands, logs, environment details, exit codes, outputs, and timing.
5. Compare generated values and figures with supplied results using suitable numerical tolerances and visual checks.
6. Produce a reproduction report with one status per claim or output and wait for approval.

## Stage 3: Design The Paper

1. Use the original contest problem title unchanged.
2. Build this default order: `题目 -> 摘要与关键词 -> 问题重述 -> 问题分析 -> 模型假设 -> 符号说明 -> 各问的模型建立、求解、结果与检验 -> 模型评价与改进 -> 参考文献 -> 附录 -> AI工具使用说明`.
3. Build a per-question reasoning chain, model relationship map, unified symbol table, figure/table plan, and citation plan.
4. Wait for approval of the detailed outline.

## Stage 4: Audit Assumptions

1. Create an internal table with `候选假设 | 是否题设已知 | 必要性 | 使用位置 | 依据 | 失效影响 | 处理`.
2. Delete restated givens, empty assurances, irrelevant conveniences, unsupported distributions, and duplicated assumptions.
3. Validate data-dependent assumptions before stating them as facts.
4. Submit the assumption audit to the user and wait for approval.

## Stage 5: Draft Each Problem Part

1. Draft one problem part at a time using `问题分析 -> 变量与准备 -> 模型建立 -> 求解方法 -> 参数依据 -> 结果表示 -> 结果分析 -> 模型检验 -> 本问结论` as applicable.
2. Explain why the selected model fits the actual problem. Do not reproduce textbook descriptions of standard algorithms.
3. Add concise pseudocode or a flowchart when the algorithm is complex or is a genuine contribution. Never paste complete runnable source code into the paper or appendix.
4. Complete definitions, necessary derivations, and transitions only when they preserve the user's model meaning. Ask before adding a new assumption or material modeling choice.
5. Wait for approval after each problem part.

## Stage 6: Complete Front And Back Matter

1. Finalize the abstract after the result-bearing body is stable, but place it at the front.
2. Keep the Chinese abstract and 3-5 Chinese keywords on one page. Do not add an English abstract unless the current official rules require it.
3. Ensure every requested problem has a direct result in the abstract. Never use `详见正文`, `见图`, `见表`, or `见附件` instead of a result.
4. Complete model evaluation, improvements, references, supporting-material index, appendix previews, and AI-use statement.

## Stage 7: Typeset And Audit

1. Copy `assets/latex-template/` into the paper output directory and adapt it to the current official template when one is supplied.
2. Treat LaTeX and compiled PDF as the formal outputs. Export DOCX only when requested.
3. Run `scripts/build_latex.py <main.tex>` and then `scripts/audit_paper.py <main.tex> --log <main.log>`.
4. Inspect every page visually for overflow, broken formulas, detached captions, unreadable plots, bad page breaks, and abstract/keyword spillover.
5. Check symbols, units, numbering, cross-references, significant digits, cited results, reference authenticity, and AI-use markers.
6. Deliver the LaTeX source, PDF, supporting-material folder, reproduction report, and audit report.

## Output Boundaries

- Use objective phrasing such as `本文`, `本研究`, and `本模型`; use `我们` sparingly.
- Report body and abstract values with 3-4 significant digits unless domain accuracy requires otherwise. Retain full precision in supporting files.
- Redraw or improve figures only from verified data, in new files, with separate plotting code and user approval. Preserve original figures and code.
- Put complete large tables in CSV/XLSX supporting files. Show only representative and conclusion-bearing rows in the body; describe fields and files in the appendix.
- Cite only sources actually used for modeling, algorithms, validation, or parameter justification. Do not pad references with policy or generic background material.
- Describe contributions conservatively. Do not call a standard method original; claim innovation only when the evidence identifies a concrete new structure, substantive modification, or problem-specific combination.
