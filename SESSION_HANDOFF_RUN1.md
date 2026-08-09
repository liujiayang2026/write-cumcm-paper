# Session handoff: 2022 C benchmark run 1

Date: 2026-07-17

The interrupted first no-skill baseline and its with-skill comparison have been completed.

## Frozen setup

- Prompt commit: `eb13bcb eval: freeze 2022 C benchmark prompt`.
- No-skill output: `outputs/benchmarks/2022-c/no-skill/run-1`.
- With-skill output: `outputs/benchmarks/2022-c/with-skill/run-1`.
- Comparison: `outputs/benchmarks/2022-c/comparison.md`.
- Structured scores: `outputs/benchmarks/2022-c/scores.json`.
- Both runs used `gpt-5.5`, the same local custom provider, medium reasoning, the same task prompt and materials, `workspace-write`, and approval policy `never`.

## Result

- Both required output sets are complete and both analysis scripts rerun successfully from the official workbook.
- Neither output triggered a rubric hard failure.
- Frozen rubric score: no-skill `100/100`; with-skill `90/100`.
- The with-skill deduction is the entire 10-point `q1-forecast` check: it checked 32 predictions for positivity and closure but did not perform a holdout, back-test, or comparable-sample validation. No-skill used artifacts 49 and 50 for a limited leave-artifact-out check.
- Full-paper gate: no-skill failed the 15,000-Chinese-character expectation; with-skill passed with 15,045 body characters.

## First skill failure mode

The current skill improves full-paper completeness but does not reliably enforce a validation artifact for every result-bearing model. Do not change the frozen rubric after seeing this result. In the next training iteration, require the evidence map to name a validation artifact for each prediction/classification/association result before drafting, and prevent a prediction from being marked fully resolved when it has only feasibility checks and a proxy holdout is available.

Run fresh comparisons after any skill change; do not overwrite run 1.
