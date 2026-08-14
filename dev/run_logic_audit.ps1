[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$PaperPath,
    [Parameter(Mandatory = $true)][string[]]$ContextPath,
    [Parameter(Mandatory = $true)][string]$OutputDirectory,
    [string[]]$Questions = @("q1", "q2", "q3", "q4"),
    [string]$Profile = "benchmark-provider",
    [string]$Model = "gpt-5.5",
    [ValidateSet("low", "medium", "high", "xhigh")][string]$Reasoning = "medium",
    [string]$CodexCommand = "codex",
    [string]$CodexHome
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repo = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$paper = [IO.Path]::GetFullPath($PaperPath)
$output = [IO.Path]::GetFullPath($OutputDirectory)
$promptTemplate = Join-Path $repo "dev\logic-auditor-prompt.md"
$auditSpec = Join-Path $repo "src\write-cumcm-paper\references\logic-audit.md"
$schema = Join-Path $repo "src\write-cumcm-paper\assets\logic-audit.schema.json"
$validator = Join-Path $repo "src\write-cumcm-paper\scripts\audit_logic.py"
if ([string]::IsNullOrWhiteSpace($CodexHome)) {
    $testHome = if ([string]::IsNullOrWhiteSpace($env:CUMCM_TEST_HOME)) {
        Join-Path (Join-Path (Split-Path -Parent $repo) ((Split-Path -Leaf $repo) + "-runtime")) "test-home"
    } else {
        $env:CUMCM_TEST_HOME
    }
    $CodexHome = Join-Path $testHome "training\no-skill"
}
$CodexHome = [IO.Path]::GetFullPath($CodexHome)

foreach ($required in @($paper, $promptTemplate, $auditSpec, $schema, $validator)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Missing file: $required" }
}
if (-not (Test-Path -LiteralPath $CodexHome -PathType Container)) { throw "Missing CODEX_HOME: $CodexHome" }
if (Test-Path -LiteralPath $output) { throw "Refusing to overwrite output directory: $output" }
if ($Questions.Count -eq 0 -or ($Questions | Where-Object { $_ -notmatch '^[A-Za-z0-9][A-Za-z0-9._-]*$' })) {
    throw "Questions must be non-empty safe identifiers."
}

$resolvedContext = @()
foreach ($item in $ContextPath) {
    $resolved = [IO.Path]::GetFullPath($item)
    if (-not (Test-Path -LiteralPath $resolved)) { throw "Missing context path: $resolved" }
    $resolvedContext += $resolved
}

New-Item -ItemType Directory -Path $output | Out-Null
$reportPath = Join-Path $output "logic-audit.json"
$logPath = Join-Path $output "logic-auditor-codex.log"
$lastPath = Join-Path $output "logic-auditor-last-message.txt"
$promptPath = Join-Path $output "resolved-logic-auditor-prompt.md"
$contextLines = ($resolvedContext | ForEach-Object { '- `' + $_ + '`' }) -join "`n"
$questionLines = ($Questions | ForEach-Object { '- `' + $_ + '`' }) -join "`n"
$prompt = [IO.File]::ReadAllText($promptTemplate, [Text.Encoding]::UTF8)
$prompt = $prompt.Replace("{{PAPER_PATH}}", $paper)
$prompt = $prompt.Replace("{{CONTEXT_PATHS}}", $contextLines)
$prompt = $prompt.Replace("{{AUDIT_SPEC_PATH}}", $auditSpec)
$prompt = $prompt.Replace("{{SCHEMA_PATH}}", $schema)
$prompt = $prompt.Replace("{{QUESTIONS}}", $questionLines)
$prompt = $prompt.Replace("{{OUTPUT_PATH}}", $reportPath)
[IO.File]::WriteAllText($promptPath, $prompt, (New-Object Text.UTF8Encoding($false)))

$arguments = @(
    "-a", "never", "exec",
    "-C", $repo,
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
try {
    $env:CODEX_HOME = $CodexHome
    $prompt | & $CodexCommand @arguments 2>&1 | Set-Content -LiteralPath $logPath -Encoding UTF8
    if ($LASTEXITCODE -ne 0) { throw "Logic auditor exited with code $LASTEXITCODE" }
} finally {
    if ($hadHome) { $env:CODEX_HOME = $previousHome } else { Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue }
}

if (-not (Test-Path -LiteralPath $reportPath -PathType Leaf)) { throw "Logic auditor did not create report" }
& python $validator $reportPath --schema $schema --questions @Questions
if ($LASTEXITCODE -ne 0) { throw "Logic audit report failed validation" }
Write-Output "Completed logic audit: $reportPath"
