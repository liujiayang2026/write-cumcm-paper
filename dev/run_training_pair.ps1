[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = "Low")]
param(
    [Parameter(Mandatory = $true)]
    [ValidatePattern("^[a-z0-9]+(?:-[a-z0-9]+)*$")]
    [string]$CaseId,

    [Parameter(Mandatory = $true)]
    [ValidatePattern("^[a-z0-9]+(?:-[a-z0-9]+)*$")]
    [string]$ExperimentId,

    [ValidateRange(1, [int]::MaxValue)]
    [int]$Repetition = 1,

    [ValidateSet("both", "no-skill", "with-skill")]
    [string]$Arm = "both",

    [ValidatePattern("^[A-Za-z0-9._-]+$")]
    [string]$Profile = "benchmark-provider",

    [ValidatePattern("^[a-z0-9]+(?:-[a-z0-9]+)*$")]
    [string]$SkillName = "write-cumcm-paper",

    [string]$NoSkillHome,
    [string]$WithSkillHome,
    [string]$CodexCommand = "codex"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$script:Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
$script:RepoRoot = [System.IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$script:RepoPrefix = $script:RepoRoot.TrimEnd("\", "/") + [System.IO.Path]::DirectorySeparatorChar
$script:DefaultTestHome = if ([string]::IsNullOrWhiteSpace($env:CUMCM_TEST_HOME)) {
    $runtimeRoot = Join-Path (Split-Path -Parent $script:RepoRoot) ((Split-Path -Leaf $script:RepoRoot) + "-runtime")
    [System.IO.Path]::GetFullPath((Join-Path $runtimeRoot "test-home"))
} else {
    [System.IO.Path]::GetFullPath($env:CUMCM_TEST_HOME)
}

function Get-UtcTimestamp {
    return [DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ssZ")
}

function Get-Sha256 {
    param([Parameter(Mandatory = $true)][string]$Path)

    $algorithm = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $bytes = $algorithm.ComputeHash($stream)
        return (($bytes | ForEach-Object { $_.ToString("x2") }) -join "")
    } finally {
        $stream.Dispose()
        $algorithm.Dispose()
    }
}

function Get-ProfileIdentity {
    param([Parameter(Mandatory = $true)][string]$Path)

    $content = [System.IO.File]::ReadAllText($Path, [System.Text.Encoding]::UTF8)
    $values = [ordered]@{}
    foreach ($name in @("model_provider", "model", "model_reasoning_effort")) {
        $pattern = '(?m)^\s*' + [regex]::Escape($name) + '\s*=\s*"([^"\r\n]+)"\s*(?:#.*)?$'
        $matches = [regex]::Matches($content, $pattern)
        if ($matches.Count -ne 1) {
            throw "Provider profile must define exactly one quoted $name value."
        }
        $values[$name] = $matches[0].Groups[1].Value
    }
    $catalogMatches = [regex]::Matches(
        $content,
        '(?m)^\s*model_catalog_json\s*=\s*"([^"\r\n]+)"\s*(?:#.*)?$'
    )
    if ($catalogMatches.Count -gt 1) {
        throw "Provider profile must not define model_catalog_json more than once."
    }
    $values["model_catalog_json"] = if ($catalogMatches.Count -eq 1) {
        $catalogMatches[0].Groups[1].Value
    } else {
        $null
    }
    return [pscustomobject]$values
}

function Assert-SymmetricHomeFile {
    param(
        [Parameter(Mandatory = $true)][string]$RelativePath,
        [Parameter(Mandatory = $true)][string]$LeftHome,
        [Parameter(Mandatory = $true)][string]$RightHome
    )

    if ([System.IO.Path]::IsPathRooted($RelativePath) -or
        $RelativePath -match "^[A-Za-z]:" -or
        ($RelativePath -split "[\\/]") -contains "..") {
        throw "Unsafe provider companion path: $RelativePath"
    }
    $left = Join-Path $LeftHome $RelativePath
    $right = Join-Path $RightHome $RelativePath
    $leftExists = Test-Path -LiteralPath $left -PathType Leaf
    $rightExists = Test-Path -LiteralPath $right -PathType Leaf
    if ($leftExists -ne $rightExists) {
        throw "Paired home file presence differs: $RelativePath"
    }
    if ($leftExists -and (Get-Sha256 $left) -cne (Get-Sha256 $right)) {
        throw "Paired home file contents differ: $RelativePath"
    }
}

function Read-JsonObject {
    param([Parameter(Mandatory = $true)][string]$Path)

    if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) {
        throw "Missing JSON file: $Path"
    }
    return (Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json)
}

function Write-JsonObject {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)]$Value
    )

    $json = $Value | ConvertTo-Json -Depth 100
    [System.IO.File]::WriteAllText($Path, $json + "`n", $script:Utf8NoBom)
}

function ConvertTo-StableJson {
    param([Parameter(Mandatory = $true)]$Value)

    return ($Value | ConvertTo-Json -Depth 100 -Compress)
}

function Resolve-RepoPath {
    param(
        [Parameter(Mandatory = $true)][string]$RelativePath,
        [switch]$AllowRepoRoot
    )

    if ([string]::IsNullOrWhiteSpace($RelativePath) -or
        $RelativePath.Contains("\") -or
        $RelativePath.StartsWith("/") -or
        $RelativePath -match "^[A-Za-z]:" -or
        ($RelativePath -split "/") -contains "..") {
        throw "Unsafe repository-relative path: $RelativePath"
    }
    $nativeRelative = $RelativePath.Replace("/", [System.IO.Path]::DirectorySeparatorChar)
    $resolved = [System.IO.Path]::GetFullPath((Join-Path $script:RepoRoot $nativeRelative))
    if (-not $resolved.StartsWith($script:RepoPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        if (-not ($AllowRepoRoot -and $resolved.Equals($script:RepoRoot, [StringComparison]::OrdinalIgnoreCase))) {
            throw "Path escapes repository: $RelativePath"
        }
    }
    return $resolved
}

function ConvertTo-RepoRelativePath {
    param([Parameter(Mandatory = $true)][string]$Path)

    $resolved = [System.IO.Path]::GetFullPath($Path)
    if (-not $resolved.StartsWith($script:RepoPrefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Artifact path escapes repository: $Path"
    }
    return $resolved.Substring($script:RepoPrefix.Length).Replace("\", "/")
}

function Resolve-HomePath {
    param(
        [string]$Value,
        [Parameter(Mandatory = $true)][string]$DefaultRelative
    )

    if ([string]::IsNullOrWhiteSpace($Value)) {
        $Value = Join-Path $script:DefaultTestHome $DefaultRelative
    } elseif (-not [System.IO.Path]::IsPathRooted($Value)) {
        $Value = Join-Path $script:RepoRoot $Value
    }
    return [System.IO.Path]::GetFullPath($Value)
}

function Assert-EqualJson {
    param(
        [Parameter(Mandatory = $true)]$Left,
        [Parameter(Mandatory = $true)]$Right,
        [Parameter(Mandatory = $true)][string]$Label
    )

    if ((ConvertTo-StableJson $Left) -cne (ConvertTo-StableJson $Right)) {
        throw "Paired run mismatch: $Label"
    }
}

function Assert-SnapshotFiles {
    param(
        [Parameter(Mandatory = $true)]$Snapshot,
        [Parameter(Mandatory = $true)][string]$Label
    )

    foreach ($entry in @($Snapshot.files)) {
        $path = Resolve-RepoPath ([string]$entry.path)
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
            throw "$Label snapshot file is missing: $($entry.path)"
        }
        $item = Get-Item -LiteralPath $path
        if ([int64]$item.Length -ne [int64]$entry.size -or
            (Get-Sha256 $path) -cne ([string]$entry.sha256).ToLowerInvariant()) {
            throw "$Label snapshot drifted after freeze: $($entry.path)"
        }
    }
}

function Assert-InstalledSkillSnapshot {
    param(
        [Parameter(Mandatory = $true)]$Snapshot,
        [Parameter(Mandatory = $true)][string]$InstalledRoot
    )

    $sourcePrefix = "src/$SkillName/"
    $expected = @{}
    foreach ($entry in @($Snapshot.files)) {
        $sourcePath = [string]$entry.path
        if (-not $sourcePath.StartsWith($sourcePrefix, [StringComparison]::Ordinal)) {
            throw "Frozen Skill snapshot contains an unexpected path: $sourcePath"
        }
        $relative = $sourcePath.Substring($sourcePrefix.Length)
        $expected[$relative] = $entry
    }
    $actual = @(
        Get-ChildItem -LiteralPath $InstalledRoot -Recurse -File -Force |
            Where-Object {
                $_.Extension -cne ".pyc" -and
                $_.FullName -notmatch "[\\/]__pycache__[\\/]"
            }
    )
    if ($actual.Count -ne $expected.Count) {
        throw "With-skill CODEX_HOME does not match the frozen target Skill file set."
    }
    foreach ($file in $actual) {
        $relative = $file.FullName.Substring($InstalledRoot.TrimEnd("\", "/").Length + 1).Replace("\", "/")
        if (-not $expected.ContainsKey($relative)) {
            throw "With-skill CODEX_HOME contains an unfrozen target Skill file: $relative"
        }
        $entry = $expected[$relative]
        if ([int64]$file.Length -ne [int64]$entry.size -or
            (Get-Sha256 $file.FullName) -cne ([string]$entry.sha256).ToLowerInvariant()) {
            throw "With-skill CODEX_HOME target Skill drifted after freeze: $relative"
        }
    }
}

function Assert-RunIdentity {
    param(
        [Parameter(Mandatory = $true)]$Record,
        [Parameter(Mandatory = $true)][string]$ExpectedArm
    )

    if ($Record.case_id -cne $CaseId -or
        $Record.experiment_id -cne $ExperimentId -or
        $Record.arm -cne $ExpectedArm -or
        [int]$Record.repetition -ne $Repetition) {
        throw "Run record identity does not match $ExpectedArm repetition $Repetition."
    }
}

function Get-RunRecordPath {
    param([Parameter(Mandatory = $true)][string]$RunArm)

    return Resolve-RepoPath "evals/records/$CaseId/$ExperimentId/runs/$RunArm-r$Repetition.json"
}

function Add-RecordNote {
    param(
        [Parameter(Mandatory = $true)]$Record,
        [Parameter(Mandatory = $true)][string]$Note
    )

    $notes = @()
    if ($null -ne $Record.PSObject.Properties["notes"]) {
        $notes = @($Record.notes)
    }
    if ($notes -notcontains $Note) {
        $notes += $Note
    }
    $Record | Add-Member -NotePropertyName notes -NotePropertyValue $notes -Force
}

function Set-RecordProperty {
    param(
        [Parameter(Mandatory = $true)]$Record,
        [Parameter(Mandatory = $true)][string]$Name,
        [Parameter(Mandatory = $true)]$Value
    )

    $Record | Add-Member -NotePropertyName $Name -NotePropertyValue $Value -Force
}

function Get-ModelArtifacts {
    param([Parameter(Mandatory = $true)][string]$OutputDirectory)

    $runnerFiles = @("codex.log", "last-message.txt", "run-metadata.json")
    return @(
        Get-ChildItem -LiteralPath $OutputDirectory -Recurse -File -Force |
            Where-Object {
                $relative = $_.FullName.Substring($OutputDirectory.TrimEnd("\", "/").Length + 1).Replace("\", "/")
                $runnerFiles -notcontains $relative
            } |
            Sort-Object FullName
    )
}

function Assert-CompletedNoSkill {
    param(
        [Parameter(Mandatory = $true)][string]$ExpectedPromptHash,
        [Parameter(Mandatory = $true)][string]$ExpectedProfileHash
    )

    $recordPath = Get-RunRecordPath "no-skill"
    $record = Read-JsonObject $recordPath
    Assert-RunIdentity $record "no-skill"
    if ($record.status -cne "completed") {
        throw "with-skill is blocked until no-skill is completed."
    }
    $outputDirectory = Resolve-RepoPath ([string]$record.output_path)
    if (-not (Test-Path -LiteralPath $outputDirectory -PathType Container)) {
        throw "Completed no-skill output directory is missing: $($record.output_path)"
    }
    foreach ($name in @("codex.log", "last-message.txt", "run-metadata.json")) {
        $path = Join-Path $outputDirectory $name
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            (Get-Item -LiteralPath $path).Length -le 0) {
            throw "Completed no-skill run is missing required artifact: $name"
        }
    }
    if (@($record.artifact_paths).Count -eq 0) {
        throw "Completed no-skill run has no recorded model artifacts."
    }
    foreach ($relative in @($record.artifact_paths)) {
        $artifact = Resolve-RepoPath ([string]$relative)
        if (-not (Test-Path -LiteralPath $artifact -PathType Leaf)) {
            throw "Completed no-skill artifact is missing: $relative"
        }
        if (-not $artifact.StartsWith($outputDirectory.TrimEnd("\", "/") + [System.IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
            throw "Completed no-skill artifact is outside its output directory: $relative"
        }
    }
    $metadata = Read-JsonObject (Join-Path $outputDirectory "run-metadata.json")
    if ($metadata.status -cne "completed" -or
        $metadata.prompt_sha256 -cne $ExpectedPromptHash -or
        $metadata.profile_sha256 -cne $ExpectedProfileHash) {
        throw "Completed no-skill metadata does not match the frozen paired run."
    }
}

function Invoke-TrainingArm {
    param(
        [Parameter(Mandatory = $true)][ValidateSet("no-skill", "with-skill")][string]$RunArm,
        [Parameter(Mandatory = $true)][string]$CodexHome,
        [Parameter(Mandatory = $true)][string]$PromptPath,
        [Parameter(Mandatory = $true)][string]$PromptHash,
        [Parameter(Mandatory = $true)][string]$ProfileHash,
        [Parameter(Mandatory = $true)]$SharedEnvironment
    )

    $recordPath = Get-RunRecordPath $RunArm
    $record = Read-JsonObject $recordPath
    Assert-RunIdentity $record $RunArm
    if ($record.status -cne "pending") {
        throw "Refusing to run $RunArm because its record status is '$($record.status)', not 'pending'."
    }
    $outputDirectory = Resolve-RepoPath ([string]$record.output_path)
    if (Test-Path -LiteralPath $outputDirectory) {
        throw "Refusing to overwrite output directory: $($record.output_path)"
    }
    if ((Get-Sha256 $PromptPath) -cne $PromptHash) {
        throw "Frozen prompt drifted before the $RunArm invocation."
    }
    $activeProfilePath = Join-Path $CodexHome "$Profile.config.toml"
    if ((Get-Sha256 $activeProfilePath) -cne $ProfileHash) {
        throw "Provider profile drifted before the $RunArm invocation."
    }

    if (-not $PSCmdlet.ShouldProcess($record.output_path, "run $RunArm repetition $Repetition")) {
        return
    }

    New-Item -ItemType Directory -Path $outputDirectory | Out-Null
    $startedAt = Get-UtcTimestamp
    Set-RecordProperty $record "status" "running"
    Set-RecordProperty $record "started_at" $startedAt
    Add-RecordNote $record "Executed by dev/run_training_pair.ps1 with a frozen prompt and symmetric provider profile."
    Write-JsonObject $recordPath $record

    $logPath = Join-Path $outputDirectory "codex.log"
    $lastMessagePath = Join-Path $outputDirectory "last-message.txt"
    $metadataPath = Join-Path $outputDirectory "run-metadata.json"
    $metadata = [ordered]@{
        schema_version = 1
        status = "running"
        case_id = $CaseId
        experiment_id = $ExperimentId
        arm = $RunArm
        repetition = $Repetition
        prompt_path = (ConvertTo-RepoRelativePath $PromptPath)
        prompt_sha256 = $PromptHash
        profile = $Profile
        profile_sha256 = $ProfileHash
        model = [string]$SharedEnvironment.model
        provider = [string]$SharedEnvironment.provider
        reasoning = [string]$SharedEnvironment.reasoning
        sandbox = [string]$SharedEnvironment.sandbox
        approval = "never"
        internet = [string]$SharedEnvironment.internet
        timeout_seconds = [int]$SharedEnvironment.timeout_seconds
        timeout_enforcement = [string]$SharedEnvironment.timeout_enforcement
        codex_home_role = $RunArm
        output_path = [string]$record.output_path
        runner_context_root = $script:RepoRoot
        context_paths = @($record.context_paths)
        context_tree_sha256 = [string]$record.context_tree_sha256
        started_at = $startedAt
    }
    Write-JsonObject $metadataPath $metadata

    $arguments = @()
    if ([string]$SharedEnvironment.internet -ceq "enabled") {
        $arguments += "--search"
    }
    $arguments += @(
        "-a", "never", "exec",
        "-C", $outputDirectory,
        "-p", $Profile,
        "-m", [string]$SharedEnvironment.model,
        "-s", [string]$SharedEnvironment.sandbox,
        "-c", ('model_reasoning_effort="{0}"' -f [string]$SharedEnvironment.reasoning),
        "--json",
        "-o", $lastMessagePath,
        "-"
    )

    $hadCodexHome = Test-Path Env:CODEX_HOME
    $previousCodexHome = $env:CODEX_HOME
    $codexExitCode = $null
    $failure = $null
    try {
        $env:CODEX_HOME = $CodexHome
        $prompt = [System.IO.File]::ReadAllText($PromptPath, [System.Text.Encoding]::UTF8)

        # codex.ps1 emits a harmless startup message on stderr. Keep it in the log,
        # but do not let ErrorActionPreference=Stop convert it into a launch failure.
        $previousErrorActionPreference = $ErrorActionPreference
        try {
            $ErrorActionPreference = "Continue"
            [System.IO.File]::WriteAllText($logPath, "", $script:Utf8NoBom)
            $prompt | & $CodexCommand @arguments 2>&1 | ForEach-Object {
                $line = [string]$_
                [System.IO.File]::AppendAllText($logPath, $line + "`n", $script:Utf8NoBom)
                Write-Output $_
            }
            $codexExitCode = $LASTEXITCODE
        } finally {
            $ErrorActionPreference = $previousErrorActionPreference
        }

        if ($null -eq $codexExitCode -or [int]$codexExitCode -ne 0) {
            throw "Codex exited with code $codexExitCode."
        }
        foreach ($requiredPath in @($logPath, $lastMessagePath)) {
            if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf) -or
                (Get-Item -LiteralPath $requiredPath).Length -le 0) {
                throw "Codex did not produce required artifact: $([System.IO.Path]::GetFileName($requiredPath))"
            }
        }
        $modelArtifacts = @(Get-ModelArtifacts $outputDirectory)
        if ($modelArtifacts.Count -eq 0) {
            throw "Codex completed without writing any model artifact to the arm output directory."
        }

        $finishedAt = Get-UtcTimestamp
        $artifactPaths = @($modelArtifacts | ForEach-Object { ConvertTo-RepoRelativePath $_.FullName })
        $metadata.status = "completed"
        $metadata.finished_at = $finishedAt
        $metadata.exit_code = 0
        $metadata.artifact_paths = $artifactPaths
        Write-JsonObject $metadataPath $metadata

        Set-RecordProperty $record "status" "completed"
        Set-RecordProperty $record "finished_at" $finishedAt
        Set-RecordProperty $record "artifact_paths" $artifactPaths
        Write-JsonObject $recordPath $record
        Write-Output "Completed $RunArm repetition ${Repetition}: $($record.output_path)"
    } catch {
        $failure = $_
        $finishedAt = Get-UtcTimestamp
        $metadata.status = "failed"
        $metadata.finished_at = $finishedAt
        if ($null -ne $codexExitCode) {
            $metadata.exit_code = [int]$codexExitCode
        }
        $metadata.failure = [string]$failure.Exception.Message
        Write-JsonObject $metadataPath $metadata

        Set-RecordProperty $record "status" "failed"
        Set-RecordProperty $record "finished_at" $finishedAt
        Set-RecordProperty $record "artifact_paths" @()
        Add-RecordNote $record ("Runner failure: " + [string]$failure.Exception.Message)
        Write-JsonObject $recordPath $record
    } finally {
        if ($hadCodexHome) {
            $env:CODEX_HOME = $previousCodexHome
        } else {
            Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue
        }
    }
    if ($null -ne $failure) {
        throw $failure
    }
}

$NoSkillHome = Resolve-HomePath $NoSkillHome "training\no-skill"
$WithSkillHome = Resolve-HomePath $WithSkillHome "training\with-skill"
if ($NoSkillHome.Equals($WithSkillHome, [StringComparison]::OrdinalIgnoreCase)) {
    throw "No-skill and with-skill CODEX_HOME paths must be different."
}
$noSkillPrefix = $NoSkillHome.TrimEnd("\", "/") + [System.IO.Path]::DirectorySeparatorChar
$withSkillPrefix = $WithSkillHome.TrimEnd("\", "/") + [System.IO.Path]::DirectorySeparatorChar
if ($NoSkillHome.StartsWith($withSkillPrefix, [StringComparison]::OrdinalIgnoreCase) -or
    $WithSkillHome.StartsWith($noSkillPrefix, [StringComparison]::OrdinalIgnoreCase)) {
    throw "No-skill and with-skill CODEX_HOME paths must not contain one another."
}
foreach ($isolatedHome in @($NoSkillHome, $WithSkillHome)) {
    if (-not (Test-Path -LiteralPath $isolatedHome -PathType Container)) {
        throw "Missing isolated CODEX_HOME: $isolatedHome"
    }
}

$noSkillPath = Join-Path (Join-Path $NoSkillHome "skills") $SkillName
$withSkillPath = Join-Path (Join-Path $WithSkillHome "skills") $SkillName
if (Test-Path -LiteralPath $noSkillPath) {
    throw "No-skill CODEX_HOME contains the target Skill: $noSkillPath"
}
if (-not (Test-Path -LiteralPath (Join-Path $withSkillPath "SKILL.md") -PathType Leaf)) {
    throw "With-skill CODEX_HOME does not contain $SkillName/SKILL.md."
}

$noSkillProfile = Join-Path $NoSkillHome "$Profile.config.toml"
$withSkillProfile = Join-Path $WithSkillHome "$Profile.config.toml"
foreach ($profilePath in @($noSkillProfile, $withSkillProfile)) {
    if (-not (Test-Path -LiteralPath $profilePath -PathType Leaf)) {
        throw "Missing isolated provider profile: $profilePath"
    }
}
$noSkillProfileHash = Get-Sha256 $noSkillProfile
$withSkillProfileHash = Get-Sha256 $withSkillProfile
if ($noSkillProfileHash -cne $withSkillProfileHash) {
    throw "Paired provider profile files differ; refusing an asymmetric run."
}

if ($null -eq (Get-Command $CodexCommand -ErrorAction SilentlyContinue)) {
    throw "Codex command was not found: $CodexCommand"
}

$noSkillRecordPath = Get-RunRecordPath "no-skill"
$withSkillRecordPath = Get-RunRecordPath "with-skill"
$noSkillRecord = Read-JsonObject $noSkillRecordPath
$withSkillRecord = Read-JsonObject $withSkillRecordPath
Assert-RunIdentity $noSkillRecord "no-skill"
Assert-RunIdentity $withSkillRecord "with-skill"
Assert-EqualJson $noSkillRecord.environment $withSkillRecord.environment "environment"
Assert-EqualJson $noSkillRecord.context_paths $withSkillRecord.context_paths "context_paths"
foreach ($field in @("freeze_sha256", "context_tree_sha256")) {
    if ([string]$noSkillRecord.$field -cne [string]$withSkillRecord.$field) {
        throw "Paired run mismatch: $field"
    }
}
if ([string]$noSkillRecord.environment.approval -cne "never") {
    throw "Training runner requires the frozen approval policy to be 'never'."
}
if ([string]$noSkillRecord.environment.timeout_enforcement -cne "manual") {
    throw "Training runner supports only the explicit manual timeout policy."
}
$profileIdentity = Get-ProfileIdentity $noSkillProfile
$profileExpectations = [ordered]@{
    model_provider = [string]$noSkillRecord.environment.provider
    model = [string]$noSkillRecord.environment.model
    model_reasoning_effort = [string]$noSkillRecord.environment.reasoning
}
foreach ($field in $profileExpectations.Keys) {
    if ([string]$profileIdentity.$field -cne [string]$profileExpectations[$field]) {
        throw "Provider profile $field does not match the frozen environment."
    }
}
Assert-SymmetricHomeFile "auth.json" $NoSkillHome $WithSkillHome
if (-not [string]::IsNullOrWhiteSpace($profileIdentity.model_catalog_json)) {
    Assert-SymmetricHomeFile (
        [string]$profileIdentity.model_catalog_json
    ) $NoSkillHome $WithSkillHome
}

$expectedNoSkillOutput = "outputs/training/$CaseId/$ExperimentId/no-skill-r$Repetition"
$expectedWithSkillOutput = "outputs/training/$CaseId/$ExperimentId/with-skill-r$Repetition"
if ([string]$noSkillRecord.output_path -cne $expectedNoSkillOutput -or
    [string]$withSkillRecord.output_path -cne $expectedWithSkillOutput) {
    throw "Run output paths do not match the frozen training layout."
}

$freezeRelative = [string]$noSkillRecord.freeze_path
if ($freezeRelative -cne [string]$withSkillRecord.freeze_path) {
    throw "Paired run mismatch: freeze_path"
}
$freezePath = Resolve-RepoPath $freezeRelative
$freezeHash = Get-Sha256 $freezePath
if ($freezeHash -cne ([string]$noSkillRecord.freeze_sha256).ToLowerInvariant()) {
    throw "Freeze file hash does not match the paired run records."
}
$freeze = Read-JsonObject $freezePath
if ($freeze.case_id -cne $CaseId -or $freeze.experiment_id -cne $ExperimentId) {
    throw "Freeze identity does not match the requested experiment."
}
Assert-EqualJson $freeze.protocol.shared_environment $noSkillRecord.environment "frozen shared_environment"
Assert-SnapshotFiles $freeze.context_snapshot "Runner context"
Assert-SnapshotFiles $freeze.skill_snapshot "Skill"
Assert-InstalledSkillSnapshot $freeze.skill_snapshot $withSkillPath

$manifestPath = Resolve-RepoPath ([string]$freeze.case_manifest.path)
if ((Get-Sha256 $manifestPath) -cne ([string]$freeze.case_manifest.sha256).ToLowerInvariant()) {
    throw "Case manifest drifted after freeze."
}
$manifest = Read-JsonObject $manifestPath
$promptRelative = [string]$manifest.runner_context.prompt_path
$promptPath = Resolve-RepoPath $promptRelative
$promptEntry = @($freeze.context_snapshot.files | Where-Object { [string]$_.path -ceq $promptRelative })
if ($promptEntry.Count -ne 1) {
    throw "Frozen runner context must contain exactly one prompt entry: $promptRelative"
}
$promptHash = Get-Sha256 $promptPath
if ($promptHash -cne ([string]$promptEntry[0].sha256).ToLowerInvariant()) {
    throw "Prompt hash does not match the frozen runner context."
}
if ((Get-Item -LiteralPath $promptPath).Length -le 0) {
    throw "Frozen prompt is empty."
}

$selectedArms = switch ($Arm) {
    "both" { @("no-skill", "with-skill") }
    "no-skill" { @("no-skill") }
    "with-skill" { @("with-skill") }
}
foreach ($selectedArm in $selectedArms) {
    $record = if ($selectedArm -ceq "no-skill") { $noSkillRecord } else { $withSkillRecord }
    if ($record.status -cne "pending") {
        throw "Refusing to run $selectedArm because its record status is '$($record.status)', not 'pending'."
    }
    $selectedOutput = Resolve-RepoPath ([string]$record.output_path)
    if (Test-Path -LiteralPath $selectedOutput) {
        throw "Refusing to overwrite output directory: $($record.output_path)"
    }
}

Write-Output "Paired preflight passed: prompt=$promptHash profile=$noSkillProfileHash"
if ($selectedArms -contains "no-skill") {
    Invoke-TrainingArm "no-skill" $NoSkillHome $promptPath $promptHash $noSkillProfileHash $noSkillRecord.environment
}
if ($selectedArms -contains "with-skill") {
    if (-not ($WhatIfPreference -and $Arm -ceq "both")) {
        Assert-CompletedNoSkill $promptHash $noSkillProfileHash
    }
    Invoke-TrainingArm "with-skill" $WithSkillHome $promptPath $promptHash $withSkillProfileHash $withSkillRecord.environment
}
