<#
Exercise the cooked street using Unreal Development console commands. BugItGo
places the pawn at the café and parcel approach points from the PIE route;
Walk restores normal collision after each placement. State changes use the
game's ordinary mapped keys. The separate PIE test covers walking the route.
#>
[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$exe = Join-Path $project 'Saved/Builds/Prompt14/Windows/sakuradays/Binaries/Win64/sakuradays.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw "Missing packaged Development executable at $exe" }
$out = Join-Path $project ('Saved/Prompt14/PackagedCafe/' + (Get-Date -Format 'yyyyMMdd_HHmmss_fff'))
$userDir = Join-Path $out 'GameUser'
$null = New-Item -ItemType Directory -Path $userDir -Force
$log = Join-Path $out 'runtime.log'
$reportFile = Join-Path $out 'validation.json'
$manager = 'GetAll BP_CafeInteraction_C'
$velocity = 'GetAll CharacterMovementComponent Velocity'
$cafe = 'BugItGo 212 -422 106 -8 -68 0'
$parcel = 'BugItGo 4421 637 106 -20 90 0'
$events = @(
    '110:DisableAllScreenMessages', '120:EnableCheats', "125:$cafe", '126:Walk', "144:$manager NearCafe", "146:$manager QuestState",
    '150:Input.+key E', "154:$manager ConversationOpen", "155:$manager DialogueStep", '156:Input.-key E',
    '160:Input.+key E', '162:Input.-key E', '168:Input.+key E', '170:Input.-key E',
    "174:$manager DialogueStep", '177:Shot SHOWUI filename=CafeChoices -nosuffix',
    '182:Input.+key One', '184:Input.-key One', "189:$manager QuestState",
    '192:Input.+key Q', '194:Input.-key Q', "199:$manager ConversationOpen",
    "205:$parcel", '206:Walk', "220:$manager NearParcel", '226:Input.+key E', '228:Input.-key E',
    "235:$manager QuestState", "244:$cafe", '245:Walk', "260:$manager NearCafe",
    '263:Input.+key E', '265:Input.-key E', "272:$manager QuestState", "273:$manager ConversationOpen",
    '278:Input.+key W', "285:$velocity", '287:Input.-key W',
    '291:Input.+key Q', '293:Input.-key Q', "300:$manager ConversationOpen",
    '306:Input.+key W', "317:$velocity", '319:Input.-key W', "345:$velocity"
)
$map = '/Game/SakuraDays/Maps/L_SakuraStreet'
$launch = '{0} -windowed -ResX=1920 -ResY=1080 -ForceRes -nosplash -UserDir="{1}" -abslog="{2}" -csvCaptureFrames=370 -csvNoProcessingThread -csvCompression=0 -csvExecCmds="{3}"' -f $map,$userDir,$log,($events -join ',')
$report = [ordered]@{
    passed = $false
    map = $map
    scope = 'Packaged Win64 Development. Simulated mapped keys. Approach points reached with the development teleport and then walking mode restored. Physical keyboard, on-foot route and look control are outside this test.'
    checks = [ordered]@{}
    runtime_log = $log
}
try {
    $game = Start-Process -FilePath $exe -ArgumentList $launch -WorkingDirectory (Split-Path $exe) -WindowStyle Normal -PassThru
    $report.exit_code = & (Join-Path $PSScriptRoot 'Wait-CaptureAndClose.ps1') -Game $game -UserDir $userDir
    $runtime = Get-Content -LiteralPath $log -Raw
    $report.checks.exited_cleanly = $report.exit_code -eq 0 -and $runtime.Contains('LogExit: Exiting')
    $report.checks.loaded_street = $runtime -match 'Bringing World.*L_SakuraStreet.*up for play'
    $report.checks.runtime_healthy = $runtime -notmatch '(?im)(Fatal error:|Unhandled Exception|Assertion failed:|Accessed None trying to read|TravelFailure|LogBlueprint: Error:)'
    $report.values = [ordered]@{}
    $expected = [ordered]@{
        NearCafe = @('True','True')
        NearParcel = @('True')
        QuestState = @('0','1','2','3')
        ConversationOpen = @('True','False','True','False')
        DialogueStep = @('1','3')
    }
    foreach ($prop in $expected.Keys) {
        $pattern = '(?im)L_SakuraStreet:PersistentLevel\.BP_CafeInteraction_C_\d+\.' + $prop + '\s*=\s*(\w+)'
        $values = @([regex]::Matches($runtime,$pattern) | ForEach-Object { $_.Groups[1].Value })
        $report.values[$prop] = $values
        $report.checks[$prop] = ($values -join ',') -eq ($expected[$prop] -join ',')
    }
    $vector = '(?im)L_SakuraStreet:PersistentLevel\.BP_SakuraPlayer_C_\d+\.[^.\s]+\.Velocity\s*=\s*\(X=([-\d.]+),Y=([-\d.]+),Z=([-\d.]+)\)'
    $speeds = @([regex]::Matches($runtime,$vector) | ForEach-Object {
        $x = [double]::Parse($_.Groups[1].Value,[Globalization.CultureInfo]::InvariantCulture)
        $y = [double]::Parse($_.Groups[2].Value,[Globalization.CultureInfo]::InvariantCulture)
        [Math]::Round([Math]::Sqrt($x*$x + $y*$y),2)
    })
    $report.values.player_speed_cm_s = $speeds
    $report.checks.movement_locked_then_restored = $speeds.Count -eq 3 -and $speeds[0] -lt 2 -and $speeds[1] -gt 20 -and $speeds[2] -lt 2
    $shot = Get-ChildItem -LiteralPath $userDir -Recurse -Filter 'CafeChoices.png' -File | Select-Object -First 1
    if ($shot) { $report.dialogue_capture = $shot.FullName }
    $report.passed = -not ($report.checks.Values -contains $false)
} catch {
    $report.error = $_.Exception.Message
} finally {
    $report | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $reportFile -Encoding UTF8
}
Write-Output "Packaged café test passed = $($report.passed). Report at $reportFile"
if (-not $report.passed) { throw 'The packaged café did not satisfy every check. Consult the saved report and runtime log.' }
