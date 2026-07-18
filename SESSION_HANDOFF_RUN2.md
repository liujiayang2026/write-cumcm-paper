# Session handoff: validation gate revision and completed run 2

Date: 2026-07-18

The first evidence-validation wording revision and a fresh 2022 C comparison
have been completed. The initial attempts exposed an obsolete isolated-provider
configuration, which was corrected before both scored runs.

## Completed revision

- Skill revision commit: `7f7378b feat: require per-model validation evidence`.
- Evidence maps now require one row per result-bearing model or claim, with a
  named validation target, method, and concrete artifact or an explicit gap.
- Feasibility checks such as nonnegativity, closure, constraint satisfaction,
  and successful execution no longer establish predictive validity.
- A prediction with only feasibility checks cannot be marked `已核对` or
  resolved when a holdout, back-test, leave-entity-out, paired-proxy, or
  comparable-sample check is available.
- Internal status now includes `未验证`, and a status applies only to the
  precise claim checked by its artifact.
- Added `tests/test_skill_contract.py` with three regression checks.
- `python -m unittest discover -s tests -v` passed all 39 tests after the
  provider-profile regression test was added.
- The official skill-creator `quick_validate.py` reported `Skill is valid!`.

## Initial failed attempts

- Prompt remains frozen at commit `eb13bcb`.
- New output directories were created at:
  - `outputs/benchmarks/2022-c/no-skill/run-2`
  - `outputs/benchmarks/2022-c/with-skill/run-2`
- The no-skill run was attempted twice with the same frozen conditions as run
  1: `gpt-5.5`, local `custom` Responses provider, medium reasoning,
  `workspace-write`, and approval policy `never`.
- Both attempts failed before any model work or paper artifact was produced.
  Codex exhausted five reconnects and returned:
  `502 Bad Gateway` from `http://127.0.0.1:15721/v1/responses`.
- Failure logs are preserved as `codex-attempt-1-502.log` and
  `codex-attempt-2-502.log` in the no-skill run-2 directory.
- A read-only port check found no listener on port 15721, and a direct curl
  health check returned HTTP code `000` with connection failure. Follow-up
  diagnosis found that the active Codex/Cockpit configuration uses
  `http://localhost:56040/v1`, where `cockpit-cliproxy.exe` is listening. The
  failure was therefore a stale isolated `base_url`, not a general provider
  outage.
- The with-skill run was not started until a fresh no-skill control completed.
- Frozen run-1 `comparison.md` and `scores.json` were not changed.

## Provider recovery

- Added `dev/sync_benchmark_provider.py` to read the active TOML provider
  structurally and generate ignored `benchmark-provider.config.toml` profiles
  for both isolated homes without storing live credentials in Git.
- The generated profiles use the active `codex_local_access` transport while
  overriding the benchmark model and reasoning back to `gpt-5.5` and `medium`.
- Added a unit test with a fake token and catalog to verify profile rendering,
  header propagation, and catalog copying.
- Minimal no-skill and with-skill Codex requests both returned `OK`. Their logs
  agreed on model `gpt-5.5`, provider `codex_local_access`, reasoning `medium`,
  and approval policy `never`.

## Completed comparison

- Both scored runs used the synchronized `codex_local_access` profile,
  `gpt-5.5`, medium reasoning, `workspace-write`, approval policy `never`, the
  same prompt, and the same source materials.
- No-skill completed in about 9.6 minutes. It preserved
  `compute_analysis.py` and `analysis-results.json`; an independent rerun
  against a fresh official-workbook copy produced the same SHA-256 hash.
- With-skill completed in about 22.2 minutes and definitely loaded the revised
  `SKILL.md`, including the new validation-artifact rules.
- Neither run triggered a hard failure.
- Frozen rubric scores: no-skill `76/100`; with-skill `64/100`.
- Body Chinese-character counts: no-skill `2,714`; with-skill `6,226`. Both fail
  the skill's separate 15,000-character full-paper gate.
- New result files are:
  - `outputs/benchmarks/2022-c/comparison-run-2.md`
  - `outputs/benchmarks/2022-c/scores-run-2.json`
- Frozen run-1 `comparison.md` and `scores.json` remain unchanged.

## Observed revision failure

The new instructions were present in model context but did not become an
effective completion gate. The with-skill evidence map used per-result rows, yet
the forecast row still had no holdout, back-test, paired-proxy, or comparable
sample artifact and was marked `部分一致` instead of `未验证`. Artifacts 49 and 50
were available as proxy evidence but were not tested. The run also delivered no
reusable analysis script or machine-readable result and still declared
completion at 6,226 body characters.

This is a stronger failure than the run-1 wording gap: adding imperative prose
alone did not reliably change execution. The next revision should make the
evidence map a concrete mandatory checklist with validation target, artifact
path, and status fields; explicitly scan for proxy pairs before drafting; and
make missing reusable code/results or a failed body-length gate block completion.

## Next iteration

1. Regenerate both ignored provider profiles with
   `dev/sync_benchmark_provider.py` if the active Cockpit sidecar changes again.
2. Implement only the newly observed enforcement failure; do not change the
   frozen 2022 C rubric or edit run-2 outputs.
3. Add regression checks for the evidence-map schema, reusable verification
   artifact, and completion blockers.
4. Run a fresh run 3 in new directories under identical arm-level conditions.
