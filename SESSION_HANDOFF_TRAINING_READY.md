# Multi-problem training readiness handoff

Date: 2026-08-03

## Honest status

The fusion and training infrastructure are ready. The Skill itself is not yet
trained across problem types and is not release-ready.

The latest controlled 2022 C comparison used identical `gpt-5.5`,
`codex_local_access`, medium-reasoning, `workspace-write`, and approval=`never`
conditions. The no-Skill arm scored 66/100 and the with-Skill arm scored 56/100.
Both failed the 15,000-Chinese-character full-paper gate. The with-Skill arm did
preserve reproducible analysis artifacts, but that operational strength did not
compensate for its modeling and answer-consistency failures.

A separate formal-delivery smoke run passed every acceptance gate: a 10-page
XeLaTeX PDF, the AI-use-details PDF, the exact seven-member support ZIP, all
content/format/completion audits, and external acceptance. This proves the
delivery mechanism, not cross-problem modeling quality.

`evals/training-summary.json` intentionally contains zero cases. It is the clean
pre-training baseline.

## What is ready

- Eight non-overlapping controlled problem-type labels.
- `train`, `validation`, and sealed `holdout` splits.
- `source_group` enforcement so variants of one source problem cannot cross
  splits.
- Ignored `practice/` inputs and grader-only holdout material.
- Frozen prompt, context, grader material, committed Skill tree, provider
  identity, model, reasoning, sandbox, approval, internet policy, manual time
  budget, and repetitions.
- Sequential no-Skill/with-Skill execution with identical provider-profile
  hashes, separated target-Skill installation, a shared context-boundary prompt,
  no-overwrite output paths, and a zero-write `-WhatIf` preflight.
- Atomic run finalization with total and per-question character counts,
  blockers, deviations, five audit outcomes, and an in-run evidence path for
  every pass/fail audit.
- Case-specific scoring plus a hash-bound cross-case rubric, blind-grading
  declaration, rationale, evidence paths, and reusable failure IDs.
- Failure lifecycle records with root-cause status, generalization scope, Skill
  change decision, commits, regression tests, retests, and resolution evidence.
- Leak-safe summaries by split, problem type, and split×problem type. Failed
  executions, incomplete pairs, and unscored pairs remain visible instead of
  disappearing from the denominator.
- A real formal-delivery smoke benchmark that can be accepted again without
  rewriting its historical audit record.

## First lessons must come from real failures

Use the 2022 C run-5 evidence as the first curriculum, in this order:

1. Require an executable rule for the coarse-category assignment instead of a
   prose-only classification claim.
2. Require task-appropriate clustering validation and correct the silhouette
   coefficient implementation before trusting cluster conclusions.
3. Reconcile the final A5 label with the sensitivity-analysis baseline; repeated
   labels, tables, and narrative conclusions must agree.
4. Treat a paper below the frozen 15,000-character gate as an explicit failed
   completion outcome, while preserving its useful artifacts for diagnosis.
5. After those failures are fixed on a training case, test the reusable change
   on a different validation case before expanding the Skill rule.

Do not encode a one-paper answer into the Skill. Convert only failures that have
cross-case evidence into concise workflow rules, deterministic scripts, or
targeted references.

## Recommended case portfolio

| Controlled type | First train-case emphasis | Validation emphasis |
|---|---|---|
| `data-analysis-statistics` | evidence and numerical consistency | changed dataset and units |
| `classification-clustering` | label rule and cluster validation | different feature geometry |
| `optimization-scheduling` | executable constraints and feasibility | new capacity structure |
| `physics-mechanism` | derivation, units, and parameter sources | altered boundary conditions |
| `time-series-forecasting` | leakage-safe backtesting | regime shift and horizon change |
| `multi-criteria-decision` | weight provenance and sensitivity | ranking stability |
| `graph-network-routing` | graph construction and route verification | disconnected/edge cases |
| `multi-objective-optimization` | Pareto trade-offs and decision rule | changed preference weights |

Keep at least one untouched source group for validation. Open holdout only at a
predeclared checkpoint; never use its score, rubric, or failure details to tune
the same candidate Skill version.

## End-to-end workflow

The next real case must follow `EXPERIMENT_2X2_PLAN.md`. In addition to the
existing paired no-Skill/with-Skill autonomous run, preserve a second paired
writing run that receives the team's frozen human model, code, and results.
Keep the human package and all grader-only material invisible to both
autonomous arms, and report `A1-A0`, `W1-W0`, and `W1-A1` separately.

### 1. Initialize and fill a case

```powershell
python dev/init_training_case.py example-case `
  --title "Example contest problem" `
  --split train `
  --problem-type optimization-scheduling `
  --source-group example-source
```

Fill these generated artifacts before freezing:

- `evals/benchmarks/example-case/manifest.json`: year/problem, exact questions,
  expected answer forms, deliverables, and the full-paper character gate.
- `evals/benchmarks/example-case/prompt.md`: replace the task paragraph but
  retain `TRAINING_CONTEXT_BOUNDARY_V1`.
- `evals/benchmarks/example-case/rubric.json`: case-specific checks and hard
  failures; keep the total internally consistent.
- `practice/example-case/input/`: complete problem, data, notes, code, results,
  figures, and references.
- `practice/example-case/grader-only/`: answers or labels that generation must
  never see. For holdout, the rubric also lives here.

Validate the intake:

```powershell
python dev/validate_training_records.py --check-materials
```

### 2. Prepare symmetric isolated homes

Refresh both profiles from the same authenticated source configuration. The
exact provider name, model, and reasoning must match the later freeze command.

```powershell
powershell -ExecutionPolicy Bypass -File dev/setup-training-homes.ps1
python dev/sync_benchmark_provider.py <source-config.toml> `
  test-home/training/with-skill test-home/training/no-skill `
  --provider <provider> --model gpt-5.5 --reasoning medium --sync-auth
```

`test-home/training/with-skill/skills/write-cumcm-paper` must exist; the
corresponding path under `test-home/training/no-skill/skills` must not exist.
The paired runner checks both facts, rejects nested home directories, and checks
the two profile hashes plus the profile's provider/model/reasoning identity.
The prompt boundary is procedural rather than an OS-level read ACL. Inspect run
logs; any undeclared repository read makes that comparison invalid.

### 3. Commit the candidate Skill and freeze the experiment

The freezer rejects any uncommitted file under `src/write-cumcm-paper`.

```powershell
python dev/freeze_training_run.py example-case candidate-v1 `
  --model gpt-5.5 `
  --provider <provider> `
  --reasoning medium `
  --sandbox workspace-write `
  --approval never `
  --internet disabled `
  --timeout-seconds 7200 `
  --repetitions 2
```

`timeout_seconds` is a frozen operator cutoff. Runs stay in the foreground so
they can be monitored; the harness does not issue PID-based termination.

Never edit `freeze.json`, reuse an experiment ID, overwrite an output directory,
or modify frozen input/rubric/prompt files after this point.

### 4. Preflight and run each repetition

```powershell
powershell -ExecutionPolicy Bypass -File dev/run_training_pair.ps1 `
  -CaseId example-case -ExperimentId candidate-v1 -Repetition 1 -WhatIf

powershell -ExecutionPolicy Bypass -File dev/run_training_pair.ps1 `
  -CaseId example-case -ExperimentId candidate-v1 -Repetition 1
```

The no-Skill arm runs first. A failed no-Skill execution blocks the second arm
for that repetition and remains visible in summary coverage/failure metrics.
Use a new experiment ID for any retry whose conditions differ.

### 5. Audit and finalize each completed arm

Run the applicable content, format, completion, visual, and reproducibility
checks inside the arm output. Then record their real reports, not a remembered
pass flag:

```powershell
python dev/finalize_training_run.py example-case candidate-v1 no-skill 1 `
  --body-chars 16240 `
  --question-chars q1=3500 --question-chars q2=4200 `
  --audit content=pass --audit format=pass --audit completion=pass `
  --audit visual=pass --audit reproducibility=pass `
  --audit-evidence content=outputs/training/example-case/candidate-v1/no-skill-r1/qa/content.txt `
  --audit-evidence format=outputs/training/example-case/candidate-v1/no-skill-r1/qa/format.txt `
  --audit-evidence completion=outputs/training/example-case/candidate-v1/no-skill-r1/qa/completion.txt `
  --audit-evidence visual=outputs/training/example-case/candidate-v1/no-skill-r1/qa/visual.json `
  --audit-evidence reproducibility=outputs/training/example-case/candidate-v1/no-skill-r1/qa/reproduction.txt
```

Repeat for the with-Skill arm and every repetition. Use `--blocker` and
`--deviation` as often as needed. An `na` audit takes no evidence argument. A
paper below its manifest gate must have a blocker and cannot pass content or
completion.

### 6. Grade blind and record failures

Have the grader inspect anonymized deliverables before seeing the arm mapping.
Create one canonical scorecard per completed arm under:

```text
evals/records/<case>/<experiment>/scorecards/<arm>-r<repetition>.json
```

Follow `evals/schemas/training-scorecard.schema.json`. Every case-rubric check
whose `evidence_required` flag is true needs evidence. Bind the cross-case score
to `evals/rubrics/cross-case-v1.json` by ID and SHA-256, and record a rationale
and evidence paths. Set `valid_for_comparison` only after blind grading is
complete for both arms.

Every triggered hard failure must reference an `F-NNNN` record under
`evals/failures/`, following `training-failure.schema.json`. A failure observed
in a completed run must link in both directions: failure→run and
scorecard→failure.

### 7. Validate and summarize

```powershell
python dev/validate_training_records.py --check-materials
python dev/summarize_training.py
```

Before using a comparison, require:

- `run_failure_rate == 0` for the intended completed batch;
- `completed_pair_rate == 1`;
- `valid_scored_pair_rate == 1`;
- no unclosed high/critical failures;
- both split-level and split×problem-type results, not only a pooled mean.

### 8. Iterate without contaminating validation

Choose one evidenced reusable failure family, change the Skill, add a regression
test, commit it, freeze a new experiment, and rerun. Never revise a frozen
rubric after seeing arm outputs. Never overwrite old runs. A fix is `verified`
only after its failure record contains a retest run, regression tests, and
resolution evidence.

## Release remains gated

Keep the existing release bar: at least 12 independent real full-paper runs,
zero hard failures, median at least 85/100, minimum at least 75/100, 100% numeric
consistency/build/delivery pass rates, and review by at least two humans. In
addition, require complete pair and scoring coverage so failed or missing runs
cannot be selected out of the reported result.
