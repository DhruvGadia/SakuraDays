param(
    [Parameter(Mandatory=$true)][string]$Script,
    [switch]$Render,
    [string]$EngineRoot = 'C:\Program Files\Epic Games\UE_5.8'
)
$ErrorActionPreference = 'Stop'
$p14Root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$p14Script = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot $Script)).Path
if (-not $p14Script.StartsWith($PSScriptRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Script must be inside Tools/Unreal/Prompt14.'
}
$p14Script = $p14Script.Replace('\', '/')
if (Get-Process -Name UnrealEditor,UnrealEditor-Cmd -ErrorAction SilentlyContinue) {
    throw 'An Unreal Editor is already running. Preserve its session and close it normally before a separate run.'
}
$p14Out = Join-Path $p14Root 'Saved/Prompt14'
New-Item -ItemType Directory -Force -Path $p14Out | Out-Null
$p14Name = [IO.Path]::GetFileNameWithoutExtension($Script)
$p14Log = Join-Path $p14Out ($p14Name + '.log')
if ($Render) {
    $p14Exe = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
    $p14Args = '"{0}/sakuradays.uproject" /Game/SakuraDays/Maps/L_SakuraStreet -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -ExecutePythonScript="{1}" -nosplash -abslog="{2}"' -f $p14Root,$p14Script,$p14Log
    $p14Process = Start-Process -FilePath $p14Exe -ArgumentList $p14Args -WindowStyle Normal -Wait -PassThru
} else {
    $p14Exe = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    $p14Args = '"{0}/sakuradays.uproject" -EnablePlugins=PythonScriptPlugin,EditorScriptingUtilities -run=pythonscript -script="{1}" -unattended -NullRHI -nosplash -abslog="{2}"' -f $p14Root,$p14Script,$p14Log
    $p14Process = Start-Process -FilePath $p14Exe -ArgumentList $p14Args -WindowStyle Hidden -RedirectStandardOutput (Join-Path $p14Out ($p14Name + '_stdout.log')) -RedirectStandardError (Join-Path $p14Out ($p14Name + '_stderr.log')) -Wait -PassThru
}
Write-Output "$Script : Unreal exit $($p14Process.ExitCode)"
$p14Errors = Select-String -LiteralPath $p14Log -Pattern 'LogPython: Error:|LogBlueprint: Error:|LogMaterial: Error:'
if ($p14Errors) { $p14Errors | ForEach-Object { $_.Line } }
if ($p14Process.ExitCode -ne 0 -or $p14Errors) { throw 'Unreal reported an error; inspect the corresponding Saved/Prompt14 log.' }
