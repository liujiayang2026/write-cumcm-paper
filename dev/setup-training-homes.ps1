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
$TestHome = [System.IO.Path]::GetFullPath($TestHome)
$trainingRoot = Join-Path $TestHome "training"
$noSkillHome = Join-Path $trainingRoot "no-skill"
$withSkillHome = Join-Path $trainingRoot "with-skill"
$noSkillTarget = Join-Path $noSkillHome "skills\write-cumcm-paper"
$withSkillDirectory = Join-Path $withSkillHome "skills"
$withSkillTarget = Join-Path $withSkillDirectory "write-cumcm-paper"

if (-not (Test-Path -LiteralPath (Join-Path $skillSource "SKILL.md") -PathType Leaf)) {
    throw "Skill source not found: $skillSource"
}

New-Item -ItemType Directory -Force -Path (Join-Path $noSkillHome "skills") | Out-Null
New-Item -ItemType Directory -Force -Path $withSkillDirectory | Out-Null

if (Test-Path -LiteralPath $noSkillTarget) {
    throw "No-skill training home already contains the target Skill: $noSkillTarget"
}

if (Test-Path -LiteralPath $withSkillTarget) {
    $existing = Get-Item -LiteralPath $withSkillTarget -Force
    if ($existing.LinkType -eq "Junction" -and $existing.Target -contains $skillSource) {
        Write-Output "Training Skill junction already configured: $withSkillTarget"
    } else {
        throw "Refusing to replace existing with-Skill training path: $withSkillTarget"
    }
} else {
    New-Item -ItemType Junction -Path $withSkillTarget -Target $skillSource | Out-Null
    Write-Output "Created training Skill junction: $withSkillTarget -> $skillSource"
}

Write-Output "No-skill CODEX_HOME: $noSkillHome"
Write-Output "With-skill CODEX_HOME: $withSkillHome"
