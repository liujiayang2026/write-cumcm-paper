# write-cumcm-paper development repository

The distributable skill lives in `src/write-cumcm-paper`. Evaluation cases,
fixtures, generated papers, and test infrastructure stay outside that folder.

The active integration of field-tested writing lessons with the existing
evidence and regression framework is recorded in `FUSION_PLAN.md`.

The repository is now ready to start controlled multi-problem-type training.
This means the experiment environment is ready; it does **not** mean the Skill
has completed training or met its release thresholds. See
`SESSION_HANDOFF_TRAINING_READY.md` for the exact workflow, current evidence,
and first training targets.

The next real case will use the frozen human-modeling versus autonomous-modeling
2x2 design in `EXPERIMENT_2X2_PLAN.md`: official-input no-Skill/with-Skill arms
and human-model-package no-Skill/with-Skill arms.

## Isolated test environment

Run the setup script once:

```powershell
.\dev\setup-test-home.ps1
```

Start a new Codex CLI session using only the isolated home:

```powershell
.\dev\run-codex.ps1
```

Generated papers and evaluation results should go under `outputs` or
`tests/results`; both are ignored by Git.

## Training controls

The training harness keeps copyrighted practice inputs and generated papers out
of Git while committing the manifests, frozen hashes, run records, scorecards,
failure lifecycle, and leak-safe aggregate summary.

```powershell
python dev/validate_training_records.py
python dev/summarize_training.py
powershell -ExecutionPolicy Bypass -File dev/run-delivery-smoke.ps1 `
  -RunRoot outputs/benchmarks/delivery-smoke/with-skill/run-1 -AcceptOnly
```

The current empty baseline is `evals/training-summary.json`. A zero-case summary
is the expected pre-training state.
