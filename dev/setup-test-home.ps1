[CmdletBinding()]
param([string]$TestHome)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$skillSource = Join-Path $repoRoot "src\write-cumcm-paper"
if ([string]::IsNullOrWhiteSpace($TestHome)) {
    $TestHome = if ([string]::IsNullOrWhiteSpace($env:CUMCM_TEST_HOME)) {
        Join-Path (Join-Path (Split-Path -Parent $repoRoot) ((Split-Path -Leaf $repoRoot) + "-runtime")) "test-home"
    } else {
        $env:CUMCM_TEST_HOME
    }
}
$testHome = [System.IO.Path]::GetFullPath($TestHome)
$skillsDirectory = Join-Path $testHome "skills"
$skillLink = Join-Path $skillsDirectory "write-cumcm-paper"

if (-not (Test-Path -LiteralPath (Join-Path $skillSource "SKILL.md"))) {
    throw "Skill source not found: $skillSource"
}

New-Item -ItemType Directory -Path $skillsDirectory -Force | Out-Null

if (Test-Path -LiteralPath $skillLink) {
    $existing = Get-Item -LiteralPath $skillLink -Force
    if ($existing.LinkType -eq "Junction" -and $existing.Target -contains $skillSource) {
        Write-Output "Test skill junction already configured: $skillLink"
        exit 0
    }

    throw "Refusing to replace existing test skill path: $skillLink"
}

New-Item -ItemType Junction -Path $skillLink -Target $skillSource | Out-Null
Write-Output "Created isolated test skill junction: $skillLink -> $skillSource"
