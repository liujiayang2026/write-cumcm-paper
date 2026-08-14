[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$PaperPath,
    [Parameter(Mandatory = $true)][string]$AuditPath,
    [Parameter(Mandatory = $true)][string[]]$ContextPath,
    [Parameter(Mandatory = $true)][string]$OutputDirectory,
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
$audit = [IO.Path]::GetFullPath($AuditPath)
$output = [IO.Path]::GetFullPath($OutputDirectory)
$promptTemplate = Join-Path $repo "dev\logic-repair-prompt.md"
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

foreach ($required in @($paper, $audit, $promptTemplate, $auditSpec, $schema, $validator)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) { throw "Missing file: $required" }
}
if (-not (Test-Path -LiteralPath $CodexHome -PathType Container)) { throw "Missing CODEX_HOME: $CodexHome" }
if (Test-Path -LiteralPath $output) { throw "Refusing to overwrite output directory: $output" }

$auditPayload = Get-Content -LiteralPath $audit -Raw -Encoding UTF8 | ConvertFrom-Json
$questions = @($auditPayload.questions | ForEach-Object { [string]$_.id })
& python $validator $audit --schema $schema --questions @questions
if ($LASTEXITCODE -ne 0) { throw "Refusing an invalid logic audit report" }
if ([string]$auditPayload.overall_status -cne "fail") { throw "Repair requires a failed logic audit" }
$severe = @(
    $auditPayload.global_defects
    $auditPayload.questions.defects
) | Where-Object { $_.severity -in @("blocking", "major") }
if ($severe.Count -eq 0) { throw "Failed audit has no blocking or major defects" }

$resolvedContext = @()
foreach ($item in $ContextPath) {
    $resolved = [IO.Path]::GetFullPath($item)
    if (-not (Test-Path -LiteralPath $resolved)) { throw "Missing context path: $resolved" }
    $resolvedContext += $resolved
}

New-Item -ItemType Directory -Path $output | Out-Null
$revisedPath = Join-Path $output "revised-paper.md"
$logPath = Join-Path $output "logic-repair-codex.log"
$lastPath = Join-Path $output "logic-repair-last-message.txt"
$promptPath = Join-Path $output "resolved-logic-repair-prompt.md"
$contextLines = ($resolvedContext | ForEach-Object { '- `' + $_ + '`' }) -join "`n"
$prompt = [IO.File]::ReadAllText($promptTemplate, [Text.Encoding]::UTF8)
$prompt = $prompt.Replace("{{PAPER_PATH}}", $paper)
$prompt = $prompt.Replace("{{AUDIT_PATH}}", $audit)
$prompt = $prompt.Replace("{{AUDIT_SPEC_PATH}}", $auditSpec)
$prompt = $prompt.Replace("{{CONTEXT_PATHS}}", $contextLines)
$prompt = $prompt.Replace("{{OUTPUT_PATH}}", $revisedPath)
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
    if ($LASTEXITCODE -ne 0) { throw "Logic repair Agent exited with code $LASTEXITCODE" }
} finally {
    if ($hadHome) { $env:CODEX_HOME = $previousHome } else { Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue }
}
if (-not (Test-Path -LiteralPath $revisedPath -PathType Leaf)) { throw "Repair Agent did not create revised paper" }
if ((Get-Item -LiteralPath $revisedPath).Length -le 0) { throw "Repair Agent created an empty paper" }
Write-Output "Completed logic repair: $revisedPath"
