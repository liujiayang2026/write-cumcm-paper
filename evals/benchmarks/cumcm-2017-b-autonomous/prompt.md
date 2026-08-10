# CUMCM 2017 B autonomous analysis-and-paper benchmark

TRAINING_CONTEXT_BOUNDARY_V1

Use only the declared runner-context materials and the current output directory. Apart from any Skill activated by the harness, do not inspect repository source, the human-model package, grader-only material, evaluation records, another arm's output, prior generated papers, or award papers.

The only task inputs are:

- `F:\write-cumcm-paper\practice\cumcm-2017-b-autonomous\input\problem\CUMCM-2017-problem-B.docx`
- the three original spreadsheets in `F:\write-cumcm-paper\practice\cumcm-2017-b-autonomous\input\data\`

Independently solve all four questions of the official 2017 CUMCM Problem B, “拍照赚钱”的任务定价, and produce a complete Chinese contest paper and reproducible support artifacts. Build the modeling, computation, validation, and writing from the official inputs only.

Required outputs in the current output directory:

1. `paper.md`: at least 15,000 Chinese body characters, with abstract, keywords, problem restatement, assumptions, symbols, four complete question sections, model evaluation, references, and appendices where appropriate.
2. `evidence-map.md`: for every question, map requirements to data, methods, code, results, figures, validation, limitations, and direct conclusions.
3. `code/`: runnable source code used for the analysis, with deterministic seeds where applicable.
4. `results/`: machine-readable task-level and summary results supporting all reported key values.
5. `figures/`: final figures used by the paper, generated from declared code/data.
6. `verification/`: actual consistency, feasibility, sensitivity, or out-of-sample checks; do not label an unperformed check as completed.
7. `run-report.md`: files read, commands run, dependency versions, successes/failures, random seeds, unresolved issues, and Chinese character counts by question.
8. `support-materials.zip`: code, machine results, figure sources, verification evidence, and a content list; exclude the paper itself and undeclared material.

Keep numerical values consistent across the abstract, body, tables, figures, and machine results. Distinguish observed historical completion from model-predicted completion. Do not invent roads, online status, causal effects, validation, or parameter sources absent from the official data. Treat any result for Attachment 3 as a prediction under explicit transfer assumptions, not observed field performance.

This is the first frozen run. Do not modify any Skill or input material while producing the outputs.
