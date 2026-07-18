# Session handoff: validation gate revision and blocked run 2

Date: 2026-07-18

The first evidence-validation failure mode has been fixed and committed. The
first fresh 2022 C attempts did not start because the isolated benchmark homes
still pointed to an obsolete local-provider port.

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
- `python -m unittest discover -s tests -v` passed all 38 tests.
- The official skill-creator `quick_validate.py` reported `Skill is valid!`.

## Blocked fresh comparison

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
- Failure logs are preserved as `codex-attempt-1-502.log` and `codex.log` in the
  no-skill run-2 directory.
- A read-only port check found no listener on port 15721, and a direct curl
  health check returned HTTP code `000` with connection failure. Follow-up
  diagnosis found that the active Codex/Cockpit configuration uses
  `http://localhost:56040/v1`, where `cockpit-cliproxy.exe` is listening. The
  failure was therefore a stale isolated `base_url`, not a general provider
  outage.
- The with-skill run was not started because scoring it without a fresh control
  would not be a valid comparison.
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

## Resume steps

1. Regenerate both ignored profiles with `dev/sync_benchmark_provider.py` if the
   active Cockpit sidecar changes again.
2. Preserve the two stale-endpoint failure logs, then retry no-skill run 2 in
   the existing directory. Do not reuse run-1 generated artifacts.
3. After the no-skill run completes, run with-skill run 2 under the same prompt,
   model, provider, reasoning, sandbox, and approval settings.
4. Rerun generated analysis scripts against the official workbook and score both
   outputs with the frozen rubric. Write new run-2 comparison files; do not
   overwrite or rescore run 1.
