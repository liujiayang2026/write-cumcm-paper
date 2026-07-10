# write-cumcm-paper development repository

The distributable skill lives in `src/write-cumcm-paper`. Evaluation cases,
fixtures, generated papers, and test infrastructure stay outside that folder.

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

