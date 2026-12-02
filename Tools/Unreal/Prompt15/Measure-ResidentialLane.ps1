# Run after cooking L_SakuraStreet. Places the player once, then uses the
# regular movement bindings to walk into the lane and back under the same view.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$archive = Join-Path $root 'Saved/Builds/Prompt14/Windows/sakuradays'
$exe = Join-Path $archive 'Binaries/Win64/sakuradays.exe'
$map = '/Game/SakuraDays/Maps/L_SakuraStreet'
$package = Get-ChildItem (Join-Path $archive 'Content/Paks') -Filter '*Windows.ucas' -File |
    Sort-Object Length -Descending | Select-Object -First 1
if (!$package -or $package.LastWriteTimeUtc -lt (Get-Item (Join-Path $root 'Content/SakuraDays/Maps/L_SakuraStreet.umap')).LastWriteTimeUtc) {
    throw 'Cook the current Sakura Street map before measuring it.'
}
$out = Join-Path $root ('Saved/TownExpansion/Profile/' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
$userDir = Join-Path $out 'GameUser'
$null = New-Item -ItemType Directory -Path $userDir -Force
$log = Join-Path $out 'runtime.log'
$position = 'GetAll CapsuleComponent RelativeLocation'
$events = @(
    '90:r.DynamicRes.OperationMode 0','91:r.ScreenPercentage 100','92:r.VSync 0',
    '110:EnableCheats','120:BugItGo -1240 150 111 -5 180 0','122:Walk',
    '240:r.ScreenPercentage','241:r.DynamicRes.OperationMode','242:r.VSync','243:sg.ShadowQuality',
    "290:$position",'300:Input.+key W',"570:$position","855:$position",'860:Input.-key W',
    '890:Input.+key S',"1160:$position","1445:$position",'1450:Input.-key S',"1470:$position"
)
$launch = '{0} -d3d12 -RenderOffscreen -unattended -windowed -ResX=1920 -ResY=1080 -ForceRes -nosplash -UserDir="{1}" -abslog="{2}" -csvCaptureFrames=1490 -ExitAfterCsvProfiling -csvNoProcessingThread -csvCompression=0 -csvExecCmds="{3}"' -f $map,$userDir,$log,($events -join ',')
$report = [ordered]@{ map=$map; archive=$package.FullName; passed=$false
    scope='Offscreen D3D12 Development build, single camera heading. On-foot walk and return from one development start placement.'
    runtime_log=$log; frame_windows=@(@(315,850),@(905,1440)); positions_cm=@()
}
try {
    $game = Start-Process -FilePath $exe -ArgumentList $launch -WorkingDirectory (Split-Path $exe) -WindowStyle Hidden -PassThru
    if (!$game.WaitForExit(180000)) { throw "Timed out waiting for CSV flush and exit (PID $($game.Id))." }
    $exitCode = $game.ExitCode
    $runtime = Get-Content -LiteralPath $log -Raw
    if ($exitCode -ne 0 -or $runtime -notmatch 'Bringing World.*L_SakuraStreet.*up for play' -or
        $runtime -match 'Fatal error:|Unhandled Exception|Assertion failed:|TravelFailure|LogBlueprint: Error:') {
        throw 'Packaged game did not complete the street benchmark cleanly.'
    }
    $pattern = 'L_SakuraStreet:PersistentLevel\.BP_SakuraPlayer_C_\d+\.[^.\s]+\.RelativeLocation\s*=\s*\(X=([-\d.]+),Y=([-\d.]+),Z=([-\d.]+)\)'
    $report.positions_cm = @([regex]::Matches($runtime,$pattern) | ForEach-Object {
        [pscustomobject]@{ x=[double]$_.Groups[1].Value; y=[double]$_.Groups[2].Value; z=[double]$_.Groups[3].Value }
    })
    $pts = $report.positions_cm
    if ($pts.Count -ne 6) { throw "Expected six player capsule positions, found $($pts.Count)." }
    $report.outbound_m = [Math]::Round(($pts[0].x-$pts[2].x)/100,2)
    $report.return_m = [Math]::Round(($pts[5].x-$pts[2].x)/100,2)
    if ($report.outbound_m -lt 3 -or $report.return_m -lt 3 -or
        @($pts | Where-Object { $_.z -lt 80 -or $_.z -gt 160 -or [Math]::Abs($_.y-150) -gt 75 }).Count) {
        throw 'The position samples do not establish a grounded walk in both directions.'
    }
    $csv = Get-ChildItem (Join-Path $userDir 'Saved/Profiling/CSV') -Filter '*.csv' -File | Select-Object -First 1
    $report.csv = $csv.FullName
    $metadata = Get-Content -LiteralPath $csv.FullName -Tail 1
    if ($metadata -notmatch '\[systemresolution.resx\],1920,\[systemresolution.resy\],1080' -or
        $runtime -notmatch 'r\.ScreenPercentage\s*=\s*"100' -or $runtime -notmatch 'r\.DynamicRes\.OperationMode\s*=\s*"0') {
        throw 'Could not verify the native 1080p render settings.'
    }
    $report.gpu = [regex]::Match($metadata,'\[gpu\],([^,]+)').Groups[1].Value
    $report.texture_pool_mb = [regex]::Match($metadata,'\[streamingpoolsizemb\],([0-9]+)').Groups[1].Value
    $report.pool_over_budget_logged = $runtime -match 'texture streaming pool over'
    $report.shadows = [regex]::Match($runtime,'sg\.ShadowQuality\s*=\s*"([0-9]+)').Groups[1].Value
    $report.vsync = [regex]::Match($metadata,'\[vsyncenabled\],([0-9]+)').Groups[1].Value
    # Stats can be added while loading. The final header maps the whole capture.
    $header = ([IO.File]::ReadLines($csv.FullName) | Where-Object { $_.StartsWith('EVENTS,') } | Select-Object -Last 1) -split ','
    $column = [array]::IndexOf($header,'FrameTime')
    if ($column -lt 0) { throw 'Missing Unreal FrameTime counter.' }
    if ($PSVersionTable.PSEdition -eq 'Desktop') { Add-Type -AssemblyName Microsoft.VisualBasic }
    $reader = [Microsoft.VisualBasic.FileIO.TextFieldParser]::new($csv.FullName)
    $frames = [Collections.Generic.List[double]]::new()
    try {
        $reader.SetDelimiters(',')
        $reader.HasFieldsEnclosedInQuotes = $true
        $index = 0
        while (!$reader.EndOfData) {
            $row = $reader.ReadFields()
            if ($row[0] -eq 'EVENTS') { if ($index -gt 0) { break }; continue }
            $index++
            if (($index -ge 315 -and $index -le 850) -or ($index -ge 905 -and $index -le 1440)) {
                $frames.Add([double]::Parse($row[$column],[Globalization.CultureInfo]::InvariantCulture))
            }
        }
    } finally { $reader.Dispose() }
    if ($frames.Count -ne 1072) { throw "Incomplete timed movement samples: $($frames.Count)." }
    $times = @($frames | Sort-Object)
    $mean = ($frames | Measure-Object -Average).Average
    $report.samples = $frames.Count
    $report.mean_ms = [Math]::Round($mean,2)
    $report.mean_fps = [Math]::Round(1000/$mean,1)
    $report.p95_ms = [Math]::Round($times[[Math]::Ceiling(.95*$times.Count)-1],2)
    $report.max_ms = [Math]::Round($times[-1],2)
    $report.within_16_7_ms_p95 = $report.p95_ms -le 16.7
    $report.passed = $true
} catch {
    $report.error = $_.Exception.Message
    throw
} finally {
    $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath (Join-Path $out 'profile.json') -Encoding utf8
    Write-Output (Join-Path $out 'profile.json')
}
