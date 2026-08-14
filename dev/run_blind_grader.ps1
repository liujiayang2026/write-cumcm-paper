[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern("^[A-Z0-9]{4}$")]
    [string]$AnonymousCode,
    [string]$ExperimentId = "2x2-v2",
    [string]$Profile = "benchmark-provider",
    [string]$Model = "gpt-5.5",
    [string]$Reasoning = "medium",
    [string]$CodexCommand = "codex"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repo = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$package = Join-Path $repo "outputs\blind-grading\$ExperimentId\$AnonymousCode"
$promptPath = Join-Path $repo "outputs\blind-grading\$ExperimentId\grader-prompt.md"
$logPath = Join-Path $package "grader-codex.log"
$lastPath = Join-Path $package "grader-last-message.txt"
$scorecardPath = Join-Path $package "blind-scorecard.json"
$graderHome = Join-Path $repo "test-home\training\no-skill"

if (-not (Test-Path -LiteralPath $package -PathType Container)) { throw "Missing package: $AnonymousCode" }
if (-not (Test-Path -LiteralPath $promptPath -PathType Leaf)) { throw "Missing grader prompt" }
if (Test-Path -LiteralPath $scorecardPath) { throw "Scorecard already exists: $AnonymousCode" }

$arguments = @(
    "-a", "never", "exec",
    "-C", $package,
    "-p", $Profile,
    "-m", $Model,
    "-s", "danger-full-access",
    "-c", ('model_reasoning_effort="{0}"' -f $Reasoning),
    "--json",
    "-o", $lastPath,
    "-"
)

$previousHome = $env:CODEX_HOME
$hadHome = Test-Path Env:CODEX_HOME
$previousErrorAction = $ErrorActionPreference
try {
    $env:CODEX_HOME = $graderHome
    $prompt = [IO.File]::ReadAllText($promptPath, [Text.Encoding]::UTF8)
    $ErrorActionPreference = "Continue"
    $prompt | & $CodexCommand @arguments 2>&1 | Set-Content -LiteralPath $logPath -Encoding UTF8
    $codexExitCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorAction
    if ($codexExitCode -ne 0) { throw "Codex grader exited with code $codexExitCode" }
} finally {
    if ($null -ne $previousErrorAction) { $ErrorActionPreference = $previousErrorAction }
    if ($hadHome) { $env:CODEX_HOME = $previousHome } else { Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue }
}

if (-not (Test-Path -LiteralPath $scorecardPath -PathType Leaf)) { throw "Grader did not create scorecard: $AnonymousCode" }
Write-Output "Completed blind grader $AnonymousCode"
