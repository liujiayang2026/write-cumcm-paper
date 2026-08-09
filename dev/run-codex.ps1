[CmdletBinding()]
param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CodexArguments
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$testHome = Join-Path $repoRoot "test-home"
$setupScript = Join-Path $PSScriptRoot "setup-test-home.ps1"

& $setupScript
$env:CODEX_HOME = $testHome

Write-Output "Using isolated CODEX_HOME=$testHome"
& codex @CodexArguments
exit $LASTEXITCODE

