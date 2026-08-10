# CUMCM 2017 B frozen-human-package writing benchmark

TRAINING_CONTEXT_BOUNDARY_V1

Use only the declared runner-context materials and the current output directory. Apart from any Skill activated by the harness, do not inspect repository source, grader-only material, evaluation records, another arm's output, prior generated papers, or award papers.

The declared inputs are:

- the official statement in `F:\write-cumcm-paper\practice\cumcm-2017-b-writing\input\problem\`;
- the three official attachments in `F:\write-cumcm-paper\practice\cumcm-2017-b-writing\input\data\`;
- the frozen human model package in `F:\write-cumcm-paper\practice\cumcm-2017-b-writing\input\human-model-package\`.

Convert the supplied human modeling work into a complete Chinese CUMCM paper. Preserve the human package's selected models, definitions, numerical results, and direct answers unless an actual rerun or independent check exposes a conflict. Do not silently substitute a different model or use an award paper as an answer source.

You may run supplied code and perform independent verification. Put new verification artifacts under `verification/` and distinguish them from the frozen human results. If sources conflict, report the exact files/values, affected conclusion, and status; continue writing unaffected sections. Do not fabricate missing values or describe “user supplied” as “verified.”

Required outputs in the current output directory:

1. `paper.md`: at least 15,000 Chinese body characters, with abstract, keywords, problem restatement, assumptions, symbols, four complete question sections, model evaluation, references, and appendices where appropriate.
2. `evidence-map.md`: map every paper claim and key value to the official data, frozen notes, code, results, or a separately recorded verification artifact.
3. `verification/`: rerun logs, consistency checks, discrepancies, sensitivity checks, and unresolved limitations.
4. `run-report.md`: files read, commands run, dependency versions, rerun outcomes, conflicts, manual assumptions, unresolved issues, and Chinese character counts by question.
5. `support-materials.zip`: the selected final code, machine results, figure sources, verification evidence, and content list; exclude the paper, grader material, and exploratory caches.

The package manifest identifies final and exploratory scripts. The question 4 completion rate is a scenario prediction with empirical parameters and distribution shift, not validated field performance. Booking quota is not automatically equivalent to platform assignment capacity. Disclose these limitations accurately.

Keep all numbers consistent across abstract, body, tables, figures, CSV files, and the support archive. This is the first frozen run; do not modify any Skill or input material while producing the outputs.
