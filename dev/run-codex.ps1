[CmdletBinding()]
param(
    [string]$TestHome,
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CodexArguments
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$setupScript = Join-Path $PSScriptRoot "setup-test-home.ps1"

& $setupScript -TestHome $TestHome
if ([string]::IsNullOrWhiteSpace($TestHome)) {
    $TestHome = if ([string]::IsNullOrWhiteSpace($env:CUMCM_TEST_HOME)) {
        Join-Path (Join-Path (Split-Path -Parent $repoRoot) ((Split-Path -Leaf $repoRoot) + "-runtime")) "test-home"
    } else {
        $env:CUMCM_TEST_HOME
    }
}
$testHome = [System.IO.Path]::GetFullPath($TestHome)
$env:CODEX_HOME = $testHome

Write-Output "Using isolated CODEX_HOME=$testHome"
& codex @CodexArguments
exit $LASTEXITCODE
