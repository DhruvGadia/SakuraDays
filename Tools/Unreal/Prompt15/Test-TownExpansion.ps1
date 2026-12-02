param([string]$EngineRoot = 'C:\Program Files\Epic Games\UE_5.8')
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$outputDir = Join-Path $projectRoot 'Saved/TownExpansion'
$null = New-Item -ItemType Directory -Path $outputDir -Force
$logFile = Join-Path $outputDir 'PIE.log'
$exe = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
$scriptFile = Join-Path $PSScriptRoot 'check_neighborhood.py'
$argsLine = '"{0}/sakuradays.uproject" /Game/SakuraDays/Maps/L_SakuraStreet -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -ExecutePythonScript="{1}" -nosplash -abslog="{2}"' -f $projectRoot,$scriptFile,$logFile
$since = Get-Date
$run = Start-Process -FilePath $exe -ArgumentList $argsLine -WindowStyle Normal -Wait -PassThru
$report = Get-ChildItem -LiteralPath $outputDir -Directory |
    Where-Object Name -Match '^\d{8}_\d{6}$' |
    ForEach-Object { Get-Item -LiteralPath (Join-Path $_.FullName 'validation.json') -ErrorAction SilentlyContinue } |
    Where-Object LastWriteTime -GE $since | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($run.ExitCode -ne 0 -or !$report) { throw "Unreal did not finish the test. See $logFile" }
$result = Get-Content -Raw -LiteralPath $report.FullName | ConvertFrom-Json
if (!$result.passed) { throw $result.error }
Write-Output $report.FullName
