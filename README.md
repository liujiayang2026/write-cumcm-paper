# write-cumcm-paper development repository

The distributable Skill is `src/write-cumcm-paper/`. Repository development, evaluation metadata, local inputs, generated papers, and disposable runtime state have separate ownership and lifecycles.

## Repository boundary

`F:\train` is the sole producer and owner of human modeling packages, including
`source/`, `process/`, `final/`, `human-package.json`, and `approval.json`.
This repository is writing-only: it consumes a package only after
`python F:\train\scripts\validate_process_intake.py <package> --ready-for-writing`
passes, never reads `process/`, and never chooses models, runs calculations, or
finalizes/approves packages.

## Repository map

```text
src/write-cumcm-paper/   distributable Skill, scripts, references, and assets
tests/                   deterministic unit and integration tests
dev/                     repository-only training and evaluation tooling
evals/                   schemas, manifests, frozen hashes, run records, scorecards
docs/archive/            historical plans and session handoffs
practice/                local immutable case inputs; ignored by Git
artifacts/papers/        new audited paper releases and editable versions; ignored
var/runs/                training, blind-grading, and verification runs; ignored
outputs/papers/training-05-yellow-river/  preserved legacy Yellow River paper only
```

`test-home/`, `.tmp/`, and `tmp/` are legacy local runtime locations. New tooling must use a repository-external test home and `var/` or the system temporary directory. A compatibility junction may remain at `test-home/`, but its real target must be outside the repository (normally `../write-cumcm-paper-runtime/test-home`). Never package credential-bearing test-home state with papers or evaluation artifacts.

## Paper workspace

Initialize a new paper with an explicit delivery profile:

```powershell
python src/write-cumcm-paper/scripts/init_paper_workspace.py `
  <package-id> <approved-final-hash> `
  --version v1 `
  --profile review-paper
```

`review-paper` is the normal drafting and review profile and keeps executable code out of the PDF. Use `cumcm-2026-submission` only for an official 2026 submission.

## Validation

```powershell
$env:PYTHONUTF8='1'
python -m unittest discover -s tests -v
python dev/validate_training_records.py
python dev/audit_workspace.py
```

Legacy page renders can be inventoried and moved out of `outputs/` with a
content-addressed recovery manifest:

```powershell
python dev/migrate_legacy_renders.py
python dev/migrate_legacy_renders.py --apply
```

The first command is a dry run. The second preserves each original relative
path under `var/cache/legacy-renders/files/outputs/` and records SHA-256 hashes
in `var/cache/legacy-renders/manifest.json`. Renders named by frozen eval JSON
records are always retained in place.

All three checks should pass before freezing a new experiment or declaring repository cleanup complete. A frozen practice input is immutable: create a new case/hash directory and new freeze record instead of overwriting it.

## Artifact policy

- `artifacts/papers/**/releases/` contains only final submission files.
- Editable sources, support material, and QA belong to the matching version directory.
- Build products and page renders are disposable and never belong in a release directory.
- `outputs/papers/training-05-yellow-river/` is the sole user-approved legacy
  exception; do not add other files under `outputs/`.
- Training and blind-grading outputs are retained only until their frozen records, scorecards, and summaries validate.
- Cleanup starts with a read-only inventory and an explicit path list; never delete by broad age, name, or wildcard alone.
