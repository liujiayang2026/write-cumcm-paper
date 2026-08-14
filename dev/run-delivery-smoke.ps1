[CmdletBinding()]
param(
    [string]$RunRoot,
    [string]$Model = "gpt-5.5",
    [string]$Profile = "benchmark-provider",
    [ValidateSet("low", "medium", "high", "xhigh")]
    [string]$Reasoning = "medium",
    [string]$TestHome,
    [switch]$PrepareOnly,
    [switch]$AcceptOnly
)

$ErrorActionPreference = "Stop"

if ($PrepareOnly -and $AcceptOnly) {
    throw "PrepareOnly and AcceptOnly cannot be used together."
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$runner = Join-Path $PSScriptRoot "run_delivery_smoke.py"

if ([string]::IsNullOrWhiteSpace($RunRoot)) {
    if ($AcceptOnly) {
        throw "AcceptOnly requires -RunRoot."
    }
    $runsRoot = Join-Path $repoRoot "outputs\benchmarks\delivery-smoke\with-skill"
    $runNumber = 1
    do {
        $RunRoot = Join-Path $runsRoot "run-$runNumber"
        $runNumber += 1
    } while (Test-Path -LiteralPath $RunRoot)
}
if (-not [System.IO.Path]::IsPathRooted($RunRoot)) {
    $RunRoot = Join-Path $repoRoot $RunRoot
}
$RunRoot = [System.IO.Path]::GetFullPath($RunRoot)
$repoPrefix = [System.IO.Path]::GetFullPath($repoRoot).TrimEnd('\') + '\'
if (-not $RunRoot.StartsWith($repoPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
    throw "RunRoot must stay inside the repository workspace: $RunRoot"
}

if ($AcceptOnly) {
    & python $runner accept $RunRoot
    exit $LASTEXITCODE
}

& python $runner preflight
if ($LASTEXITCODE -ne 0) {
    throw "Formal-delivery smoke preflight failed."
}

& python $runner prepare $RunRoot
if ($LASTEXITCODE -ne 0) {
    throw "Formal-delivery smoke preparation failed."
}

Write-Output "Prepared formal-delivery smoke run: $RunRoot"
if ($PrepareOnly) {
    exit 0
}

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
$profilePath = Join-Path $testHome "$Profile.config.toml"
if (-not (Test-Path -LiteralPath $profilePath)) {
    throw "Missing isolated provider profile: $profilePath. Run dev/sync_benchmark_provider.py first."
}
$env:CODEX_HOME = $testHome

$invocation = [ordered]@{
    schema_version = 1
    model = $Model
    profile = $Profile
    reasoning = $Reasoning
    sandbox = "workspace-write"
    approval = "never"
    codex_home = $testHome
    run_root = $RunRoot
}
$invocationPath = Join-Path $RunRoot "benchmark\codex-invocation.json"
$invocation | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $invocationPath -Encoding utf8

$promptPath = Join-Path $RunRoot "benchmark\resolved-prompt.md"
$codexLog = Join-Path $RunRoot "codex.log"
$lastMessage = Join-Path $RunRoot "last-message.txt"
$prompt = Get-Content -LiteralPath $promptPath -Raw -Encoding utf8

Write-Output "Running Codex with isolated skill home: $testHome"
$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "Continue"
try {
    & codex -a never exec `
        -C $RunRoot `
        -p $Profile `
        -m $Model `
        -s workspace-write `
        -c "model_reasoning_effort=`"$Reasoning`"" `
        --json `
        -o $lastMessage `
        $prompt 2>&1 |
        Tee-Object -FilePath $codexLog
    $codexExitCode = $LASTEXITCODE
}
finally {
    $ErrorActionPreference = $previousErrorActionPreference
}
if ($codexExitCode -ne 0) {
    throw "Codex smoke run failed with exit code $codexExitCode. Artifacts remain at $RunRoot"
}

& python $runner accept $RunRoot
exit $LASTEXITCODE
