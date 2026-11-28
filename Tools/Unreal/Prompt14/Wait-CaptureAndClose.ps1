# Close the test's own game window after Unreal flushes the final CSV metadata.
param(
    [Parameter(Mandatory)][Diagnostics.Process]$Game,
    [Parameter(Mandatory)][string]$UserDir,
    [int]$TimeoutSeconds = 180
)
$ErrorActionPreference = 'Stop'
$csvDirectory = Join-Path $UserDir 'Saved/Profiling/CSV'
$deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
$finished = $false
try {
    while (-not $Game.HasExited -and [DateTime]::UtcNow -lt $deadline) {
        if (Test-Path -LiteralPath $csvDirectory) {
            $csv = Get-ChildItem -LiteralPath $csvDirectory -Filter '*.csv' -File | Select-Object -First 1
            # The profiler can hold an exclusive writer handle during capture.
            if ($csv -and (Get-Content -LiteralPath $csv.FullName -Tail 1 -ErrorAction SilentlyContinue) -match '\[endtimestamp\],\d+') {
                $finished = $true
                break
            }
        }
        Start-Sleep -Milliseconds 500
    }
} finally {
    $Game.Refresh()
    if (-not $Game.HasExited) {
        $closeDeadline = [DateTime]::UtcNow.AddSeconds(60)
        # A native screenshot may temporarily expose a second Slate window.
        do {
            [void]$Game.CloseMainWindow()
            if ($Game.WaitForExit(3000)) { break }
            $Game.Refresh()
        } while (-not $Game.HasExited -and [DateTime]::UtcNow -lt $closeDeadline)
        if (-not $Game.HasExited) { throw "Test game PID $($Game.Id) is still running after the close request." }
    }
}
if (-not $finished) { throw 'Game ended or timed out before completing the CSV capture.' }
$Game.Refresh()
return $Game.ExitCode
