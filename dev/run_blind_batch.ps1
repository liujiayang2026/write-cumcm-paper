[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string[]]$AnonymousCodes,
    [Parameter(Mandatory = $true)]
    [string]$BlindBatchId,
    [ValidateRange(1, 16)]
    [int]$ThrottleLimit = 4,
    [string]$Profile = "benchmark-provider",
    [string]$Model = "gpt-5.5",
    [string]$Reasoning = "medium"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$repo = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$grader = Join-Path $PSScriptRoot "run_blind_grader.ps1"
$batchRoot = Join-Path $repo "outputs\blind-grading\$BlindBatchId"
$trackerPath = Join-Path $batchRoot "grader-processes.json"

if (-not (Test-Path -LiteralPath $batchRoot -PathType Container)) {
    throw "Missing blind batch: $BlindBatchId"
}
if (Test-Path -LiteralPath $trackerPath) {
    throw "Refusing to overwrite process tracker: $trackerPath"
}

$queue = [Collections.Queue]::new()
foreach ($code in $AnonymousCodes) { $queue.Enqueue($code) }
$active = @{}
$records = [Collections.Generic.List[object]]::new()
$failures = [Collections.Generic.List[string]]::new()

function Save-Tracker {
    $payload = [ordered]@{
        schema_version = 1
        blind_batch_id = $BlindBatchId
        updated_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        processes = @($records)
    }
    $payload | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $trackerPath -Encoding UTF8
}

while ($queue.Count -gt 0 -or $active.Count -gt 0) {
    while ($queue.Count -gt 0 -and $active.Count -lt $ThrottleLimit) {
        $code = [string]$queue.Dequeue()
        $stdout = Join-Path $batchRoot "$code\batch-stdout.txt"
        $stderr = Join-Path $batchRoot "$code\batch-stderr.txt"
        $arguments = @(
            "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $grader,
            "-AnonymousCode", $code,
            "-ExperimentId", $BlindBatchId,
            "-Profile", $Profile,
            "-Model", $Model,
            "-Reasoning", $Reasoning
        )
        $process = Start-Process -FilePath "powershell.exe" -ArgumentList $arguments `
            -WorkingDirectory $repo -WindowStyle Hidden -PassThru `
            -RedirectStandardOutput $stdout -RedirectStandardError $stderr
        $record = [ordered]@{
            anonymous_code = $code
            process_id = $process.Id
            command = "powershell.exe " + ($arguments -join " ")
            working_directory = $repo
            purpose = "Anonymous blind grader for $code"
            started_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
            status = "running"
            exit_code = $null
            finished_at = $null
        }
        $records.Add($record)
        $active[$code] = [pscustomobject]@{ Process = $process; Record = $record }
        Write-Output "Started blind grader $code (PID $($process.Id))"
        Save-Tracker
    }

    Start-Sleep -Seconds 2
    foreach ($code in @($active.Keys)) {
        $entry = $active[$code]
        $entry.Process.Refresh()
        if (-not $entry.Process.HasExited) { continue }
        $entry.Process.WaitForExit()
        $scorecard = Join-Path $batchRoot "$code\blind-scorecard.json"
        $effectiveExitCode = if (Test-Path -LiteralPath $scorecard -PathType Leaf) { 0 } else { 1 }
        $entry.Record.exit_code = $effectiveExitCode
        $entry.Record.finished_at = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        $entry.Record.status = if ($effectiveExitCode -eq 0) { "completed" } else { "failed" }
        if ($effectiveExitCode -ne 0) { $failures.Add($code) }
        Write-Output "Finished blind grader $code (effective exit $effectiveExitCode)"
        $active.Remove($code)
        Save-Tracker
    }
}

if ($failures.Count -gt 0) {
    throw "Blind graders failed: $($failures -join ', ')"
}
Write-Output "Completed $($AnonymousCodes.Count) blind graders"
