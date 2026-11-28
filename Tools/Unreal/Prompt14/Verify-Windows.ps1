<#
Build a map-specific Development package and verify its actual executable.
Uses Unreal's native CSV frame commands for capture and closes the game window
once the profile is complete. Does not change project defaults.
Use -BuildOnly -AllowReadOnlyPIE to cook already-saved assets during a PIE test.
#>
param(
    [switch]$SkipBuild,
    [switch]$BuildOnly,
    [switch]$AllowReadOnlyPIE,
    [ValidateRange(480,3600)][int]$CaptureFrames = 900,
    [string]$EngineRoot = 'C:\Program Files\Epic Games\UE_5.8'
)
$ErrorActionPreference = 'Stop'
$p14Root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$p14Project = Join-Path $p14Root 'sakuradays.uproject'
$p14Map = '/Game/SakuraDays/Maps/L_SakuraStreet'
$p14Archive = Join-Path $p14Root 'Saved/Builds/Prompt14'
$p14Out = Join-Path $p14Root ('Saved/Prompt14/Windows/' + (Get-Date -Format 'yyyyMMdd_HHmmss'))
$p14ReportPath = Join-Path $p14Root 'Saved/Prompt14/windows_validation.json'
$p14UserDir = Join-Path $p14Out 'GameUser'
New-Item -ItemType Directory -Force -Path $p14Out,$p14UserDir | Out-Null
$p14Report = [ordered]@{
    status = 'preparing'; passed = $false; configuration = 'Development'; platform = 'Win64'
    map = $p14Map; archive = $p14Archive; output = $p14Out; errors = @(); warnings = @()
    scope = 'Build/cook and real packaged launch. Stationary gameplay screenshot and sampled engine FrameTime. Does not verify packaged quest interactions or physical keyboard input.'
    build = $null; launch = $null; screenshot = $null; performance = $null
}

function Write-P14Report {
    $json = $p14Report | ConvertTo-Json -Depth 12
    $json | Set-Content -LiteralPath $p14ReportPath -Encoding UTF8
    $json | Set-Content -LiteralPath (Join-Path $p14Out 'validation.json') -Encoding UTF8
}

function Get-P14SourceHashes {
    $p14Hashes = [ordered]@{}
    foreach ($p14Relative in @('sakuradays.uproject','Config/DefaultEngine.ini','Content/SakuraDays/Maps/L_SakuraStreet.umap','Content/SakuraDays/NPC/BP_CafeInteraction.uasset','Content/SakuraDays/UI/WBP_CafeDialogue.uasset','Content/SakuraDays/Characters/BP_SakuraPlayer.uasset')) {
        $p14File = Join-Path $p14Root $p14Relative
        if (Test-Path -LiteralPath $p14File) { $p14Hashes[$p14Relative] = (Get-FileHash -LiteralPath $p14File -Algorithm SHA256).Hash }
    }
    return $p14Hashes
}

function Wait-P14Process([Diagnostics.Process]$p14Process,[string]$p14Label,[int]$p14MaxSeconds) {
    $p14Timer = [Diagnostics.Stopwatch]::StartNew()
    while (-not $p14Process.WaitForExit(10000)) {
        Write-Host ('{0}: still running ({1:N0}s); logs in {2}' -f $p14Label,$p14Timer.Elapsed.TotalSeconds,$p14Out)
        if ($p14MaxSeconds -gt 0 -and $p14Timer.Elapsed.TotalSeconds -gt $p14MaxSeconds) {
            throw "$p14Label exceeded its wait limit. The process was left intact; PID $($p14Process.Id)."
        }
    }
    $p14Process.Refresh()
    return [int]$p14Process.ExitCode
}

function Get-P14PngSize([string]$p14File) {
    $p14Bytes = [IO.File]::ReadAllBytes($p14File)
    if ($p14Bytes.Length -lt 24 -or [BitConverter]::ToString($p14Bytes,0,8) -ne '89-50-4E-47-0D-0A-1A-0A') { return $null }
    $p14Width = [uint32]$p14Bytes[16]*16777216 + [uint32]$p14Bytes[17]*65536 + [uint32]$p14Bytes[18]*256 + $p14Bytes[19]
    $p14Height = [uint32]$p14Bytes[20]*16777216 + [uint32]$p14Bytes[21]*65536 + [uint32]$p14Bytes[22]*256 + $p14Bytes[23]
    return @($p14Width,$p14Height)
}

$p14Before = Get-P14SourceHashes
try {
    $p14ActiveEditor = Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue
    if (Get-Process -Name UnrealEditor-Cmd -ErrorAction SilentlyContinue) {
        throw 'A commandlet is active. Run after the current authoring or cooking commandlet finishes.'
    }
    if ($p14ActiveEditor -and -not ($AllowReadOnlyPIE -and $BuildOnly -and -not $SkipBuild)) {
        throw 'For a coordinated read-only PIE session, use -BuildOnly -AllowReadOnlyPIE. Profile the packaged game separately from the editor.'
    }
    $p14Uat = Join-Path $EngineRoot 'Engine/Build/BatchFiles/RunUAT.bat'
    if (-not (Test-Path -LiteralPath $p14Uat)) { throw "RunUAT not found: $p14Uat" }
    if (-not $SkipBuild) {
        $p14Report.status = 'building'
        Write-P14Report
        $p14BuildOut = Join-Path $p14Out 'build_stdout.log'
        $p14BuildErr = Join-Path $p14Out 'build_stderr.log'
        $p14BuildArgs = 'BuildCookRun -project="{0}" -noP4 -platform=Win64 -clientconfig=Development -build -skipbuildeditor -cook -iterate -map={1} -stage -pak -iostore -archive -archivedirectory="{2}" -unattended -utf8output -WaitForUATMutex' -f $p14Project,$p14Map,$p14Archive
        $p14BuildStart = Get-Date
        $p14CmdArgs = '/d /s /c ""{0}" {1}"' -f $p14Uat,$p14BuildArgs
        $p14BuildProcess = Start-Process -FilePath $env:ComSpec -ArgumentList $p14CmdArgs -WorkingDirectory $p14Root -WindowStyle Hidden -RedirectStandardOutput $p14BuildOut -RedirectStandardError $p14BuildErr -PassThru
        $p14BuildExit = @(Wait-P14Process $p14BuildProcess 'Windows Development build' 7200)[-1]
        $p14BuildText = (Get-Content -LiteralPath $p14BuildOut -Raw -ErrorAction SilentlyContinue) + (Get-Content -LiteralPath $p14BuildErr -Raw -ErrorAction SilentlyContinue)
        $p14BuildErrors = @($p14BuildText -split '\r?\n' | Where-Object { $_ -match '(^|\s)(ERROR:|Error:|BUILD FAILED|AutomationTool exiting with ExitCode=[1-9])' })
        $p14Report.build = [ordered]@{ exit_code = $p14BuildExit; seconds = ((Get-Date)-$p14BuildStart).TotalSeconds; stdout = $p14BuildOut; stderr = $p14BuildErr; errors = $p14BuildErrors; command_arguments = $p14BuildArgs }
        if ($p14BuildExit -ne 0 -or $p14BuildText -notmatch 'BUILD SUCCESSFUL') { throw 'Development build/cook did not report success. Inspect the saved UAT logs.' }
    } else {
        $p14Report.build = @{ skipped = $true; reason = 'Explicit -SkipBuild reuses an existing archive; this run does not certify a fresh cook.' }
    }
    if ($BuildOnly) {
        $p14Report.status = 'build_complete_launch_not_tested'
        $p14Report.warnings += 'Packaged launch was skipped by -BuildOnly.'
    } else {
        $p14Executables = @(Get-ChildItem -LiteralPath $p14Archive -Filter '*.exe' -Recurse -File | Where-Object { $_.FullName -match '[\\/]Binaries[\\/]Win64[\\/]' -and $_.BaseName -match '^sakuradays($|-)' })
        if ($p14Executables.Count -ne 1) { throw "Expected exactly one packaged SakuraDays Win64 executable, found $($p14Executables.Count)." }
        $p14Exe = $p14Executables[0].FullName
        $p14RuntimeLog = Join-Path $p14Out 'packaged_runtime.log'
        # Native CSV frame commands run at frame 240, after ordinary game ticks.
        # A simple basename avoids nested command-line quote ambiguity. UserDir
        # keeps screenshots and CSV output under this task's Saved directory.
        $p14LaunchArgs = '{0} -windowed -ResX=1920 -ResY=1080 -ForceRes -nosplash -UserDir="{1}" -abslog="{2}" -csvCaptureFrames={3} -csvNoProcessingThread -csvCompression=0 -csvExecCmds="180:r.DynamicRes.OperationMode 0,181:r.ScreenPercentage 100,232:r.ScreenPercentage,233:r.VSync,234:sg.ShadowQuality,235:r.DynamicRes.OperationMode,240:Shot SHOWUI filename=P14_PackagedGameplay -nosuffix,270:HighResShot 1920x1080 filename=P14_PackagedScene"' -f $p14Map,$p14UserDir,$p14RuntimeLog,$CaptureFrames
        $p14Report.status = 'launching_packaged_game'
        Write-P14Report
        $p14LaunchStart = Get-Date
        # This is the interactive game window requested for launch verification,
        # not a background helper. Keep it visible so the renderer is active.
        $p14Game = Start-Process -FilePath $p14Exe -ArgumentList $p14LaunchArgs -WorkingDirectory (Split-Path -Parent $p14Exe) -WindowStyle Normal -PassThru
        $p14LaunchExit = & (Join-Path $PSScriptRoot 'Wait-CaptureAndClose.ps1') -Game $p14Game -UserDir $p14UserDir
        $p14Runtime = Get-Content -LiteralPath $p14RuntimeLog -Raw -ErrorAction SilentlyContinue
        $p14FatalLines = @($p14Runtime -split '\r?\n' | Where-Object { $_ -match 'Fatal error:|Unhandled Exception|Assertion failed:|LogScript: Warning: Script Msg: Accessed None|Failed to load.*L_SakuraStreet|TravelFailure|LogBlueprint: Error:' })
        $p14MapLoaded = $p14Runtime -match 'Bringing World.*L_SakuraStreet.*up for play'
        $p14OwnExit = $p14Runtime -match 'LogExit: Exiting'
        $p14Report.launch = [ordered]@{ executable = $p14Exe; exit_code = $p14LaunchExit; seconds = ((Get-Date)-$p14LaunchStart).TotalSeconds; log = $p14RuntimeLog; map_load_logged = $p14MapLoaded; engine_shutdown_logged = $p14OwnExit; runtime_errors = $p14FatalLines; command_arguments = $p14LaunchArgs }
        $p14Report.launch.render_settings = @($p14Runtime -split '\r?\n' | Where-Object { $_ -match 'Chosen D3D12 Adapter|RHI Adapter Info:|RHI Adapter Name|r\.ScreenPercentage\s*=|r\.VSync\s*=|sg\.ShadowQuality\s*=|r\.DynamicRes\.OperationMode\s*=' } | Select-Object -Unique)
        if ($p14LaunchExit -ne 0 -or -not $p14MapLoaded -or -not $p14OwnExit -or $p14FatalLines.Count -gt 0) { throw "Packaged game verification failed (exit $p14LaunchExit). Inspect packaged_runtime.log." }
        $p14Shots = @(Get-ChildItem -LiteralPath $p14UserDir -Filter 'P14_PackagedGameplay.png' -Recurse -File)
        if ($p14Shots.Count -ne 1) { throw 'Packaged screenshot not found in the isolated game UserDir.' }
        $p14Size = Get-P14PngSize $p14Shots[0].FullName
        $p14CopiedShot = Join-Path $p14Out 'PackagedGameplay.png'
        Copy-Item -LiteralPath $p14Shots[0].FullName -Destination $p14CopiedShot
        $p14Report.screenshot = @{ path = $p14CopiedShot; dimensions = $p14Size; actual_1080p = ($p14Size[0] -eq 1920 -and $p14Size[1] -eq 1080); method = 'Native Unreal Shot SHOWUI at CSV frame 240, unmodified PNG; may include the game window border.' }
        if (-not $p14Report.screenshot.actual_1080p) { $p14Report.warnings += 'The genuine UI screenshot dimensions differ from 1920x1080; no resizing was performed.' }
        $p14SceneShots = @(Get-ChildItem -LiteralPath $p14UserDir -Filter 'P14_PackagedScene*.png' -Recurse -File)
        if ($p14SceneShots.Count -eq 1) {
            $p14SceneSize = Get-P14PngSize $p14SceneShots[0].FullName
            $p14SceneCopy = Join-Path $p14Out 'PackagedScene1080.png'
            Copy-Item -LiteralPath $p14SceneShots[0].FullName -Destination $p14SceneCopy
            $p14Report.scene_screenshot = @{ path = $p14SceneCopy; dimensions = $p14SceneSize; actual_1080p = ($p14SceneSize[0] -eq 1920 -and $p14SceneSize[1] -eq 1080); method = 'Native Unreal HighResShot at CSV frame 270; no UI or editor chrome, unmodified PNG.' }
        } else { $p14Report.warnings += 'Separate 1080p scene capture was not found; the genuine UI capture is retained.' }
        $p14Csv = @(Get-ChildItem -LiteralPath $p14UserDir -Filter '*.csv' -Recurse -File | Where-Object { $_.FullName -match '[\\/]Profiling[\\/]CSV[\\/]' })
        if ($p14Csv.Count -gt 0) {
            $p14Profile = $p14Csv | Sort-Object LastWriteTime -Descending | Select-Object -First 1
            # New stat columns may appear during a capture. Unreal writes the
            # complete column names again just before its final metadata row.
            $p14CsvLines = [IO.File]::ReadAllLines($p14Profile.FullName)
            $p14Header = @($p14CsvLines | Where-Object { $_ -match '^EVENTS,' } | Select-Object -Last 1)
            $p14FrameColumn = if ($p14Header.Count) { [Array]::IndexOf(($p14Header[0] -split ','),'FrameTime') } else { -1 }
            $p14FrameTimes = [Collections.Generic.List[double]]::new()
            if ($p14FrameColumn -ge 0) {
                # CSV event text may be quoted or contain commas. Parse fields
                # with the framework CSV reader instead of splitting data rows.
                if ($PSVersionTable.PSEdition -eq 'Desktop') { Add-Type -AssemblyName Microsoft.VisualBasic }
                $p14Reader = [Microsoft.VisualBasic.FileIO.TextFieldParser]::new($p14Profile.FullName)
                try {
                    $p14Reader.SetDelimiters(',')
                    $p14Reader.HasFieldsEnclosedInQuotes = $true
                    $p14RowNumber = 0
                    while (-not $p14Reader.EndOfData) {
                        $p14Fields = $p14Reader.ReadFields()
                        if ($p14Fields[0] -eq 'EVENTS') {
                            if ($p14RowNumber -gt 0) { break }
                            continue
                        }
                        $p14RowNumber++
                        if ($p14RowNumber -le 300 -or $p14Fields.Length -le $p14FrameColumn) { continue }
                        $p14Frame = 0.0
                        if ([double]::TryParse($p14Fields[$p14FrameColumn],[Globalization.NumberStyles]::Float,[Globalization.CultureInfo]::InvariantCulture,[ref]$p14Frame) -and $p14Frame -gt 0) { $p14FrameTimes.Add($p14Frame) }
                    }
                } finally { $p14Reader.Dispose() }
            }
            if ($p14FrameTimes.Count -ge 120) {
                $p14Mean = ($p14FrameTimes | Measure-Object -Average).Average
                $p14Sorted = @($p14FrameTimes | Sort-Object)
                $p14Report.performance = @{ measured = $true; csv = $p14Profile.FullName; samples = $p14FrameTimes.Count; mean_frame_ms = $p14Mean; average_fps_from_mean_frame_time = (1000.0/$p14Mean); p95_frame_ms = $p14Sorted[[Math]::Ceiling($p14Sorted.Count*.95)-1]; discarded_initial_rows = 300; scope = 'Native CSV FrameTime after frame 300, stationary spawn view. Includes the configured frame cap/VSync and any runtime hitches; not a traversal or full-quest benchmark.' }
            }
        }
        if (-not $p14Report.performance) { $p14Report.performance = @{ measured = $false; reason = 'No usable native FrameTime CSV with at least 120 post-warmup samples; no FPS claim.' } }
        $p14Launchers = @(Get-ChildItem -LiteralPath $p14Archive -Filter 'sakuradays.exe' -File -Recurse | Where-Object { $_.DirectoryName -notmatch '[\\/]Binaries[\\/]' })
        if ($p14Launchers.Count -eq 1) {
            $p14Play = Join-Path $p14Launchers[0].DirectoryName 'Play Sakura Street.cmd'
            @('@echo off','start "" "%~dp0sakuradays.exe" /Game/SakuraDays/Maps/L_SakuraStreet') | Set-Content -LiteralPath $p14Play -Encoding ASCII
            $p14Report.play_street_launcher = $p14Play
        }
        $p14Report.status = 'complete'
        $p14Report.passed = $true
    }
} catch {
    $p14Report.status = 'failed'
    $p14Report.errors += $_.Exception.Message
} finally {
    $p14After = Get-P14SourceHashes
    $p14Report.source_bytes_unchanged = (($p14Before | ConvertTo-Json -Compress) -eq ($p14After | ConvertTo-Json -Compress))
    if (-not $p14Report.source_bytes_unchanged) { $p14Report.errors += 'Map/project configuration bytes changed during verification; inspect before accepting.'; $p14Report.passed = $false; $p14Report.status = 'failed' }
    Write-P14Report
    Write-Output ('Windows verification: {0}. Report: {1}' -f $p14Report.status,$p14ReportPath)
}
if ($p14Report.status -eq 'failed') { throw ($p14Report.errors -join [Environment]::NewLine) }
