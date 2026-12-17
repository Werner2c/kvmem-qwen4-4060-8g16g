param(
    [Parameter(Mandatory)][string]$ConfigPath,
    [string]$LogPath = "",
    [switch]$DryRun
)
$ErrorActionPreference = 'Stop'
$cfg = Get-Content -LiteralPath $ConfigPath -Raw -Encoding UTF8 | ConvertFrom-Json
if ($cfg.PSObject.Properties.Name -contains 'parameters' -and $cfg.parameters) { $cfg = $cfg.parameters }
$root = 'D:\KVMem'
$script = Join-Path $root 'scripts\windows\start-backend.ps1'
$p = @{}
$known = @('Backend','Model','Worker','Gpu','Port','ListenHost','Context','Budget','Reserve','HostMiB','Prefill','MaxTokens','KvType','BlockTokens','VramReserveMiB','SpeculativeMode','DraftTokens','DraftPolicy','DraftModel','DmtpDir','DmtpWeights','DraftScreen','Leviathan','Concurrency','RetainedSessions','CacheMinTokens','SinkTokens','RecentTokens','ThinkingMode','ThinkingBudget','ReasoningEffort','PreserveThinking','QueryScorer','ScoreAggregation','GraphAlpha','Lrfu','NoLrfu','LrfuLambda','LrfuTopFraction','QueryMaxTokens','QueryReplayMaxTokens','Vision','VisionResidency','VisionTokens','CpuVisionIdleSeconds','Mmproj','DiskPath','DiskMiB','WorkerArgs','ModelAlias','ChatTemplateFile','LogLevel','ApiKey','DeviceProfile','RecallStrategy','NgramDrafts','MtpDrafts','AdaptiveMtp','FastPrefill','NgramMinMatch')
foreach ($prop in $cfg.PSObject.Properties) {
    $name = $prop.Name; $val = $prop.Value
    if ($name -notin $known) { continue }
    if ($null -eq $val) { continue }
    switch ($name) {
        'Lrfu' { if ([bool]$val) { $p['Lrfu'] = $true } else { $p['NoLrfu'] = $true } }
        'Vision' { if ([bool]$val) { $p['Vision'] = $true } }
        'PreserveThinking' { if ([bool]$val) { $p['PreserveThinking'] = $true } }
        'WorkerArgs' { $p['WorkerArgs'] = [string[]]@($val) }
        'SinkTokens' { if ([int]$val -gt 0) { $p['SinkTokens'] = [int]$val } }
        'RecentTokens' { if ([int]$val -gt 0) { $p['RecentTokens'] = [int]$val } }
        'CacheMinTokens' { if ([int]$val -gt 0) { $p['CacheMinTokens'] = [int]$val } }
        default { $p[$name] = $val }
    }
}
if ($DryRun) { $p['DryRun'] = $true }
if ($LogPath) {
    & $script @p *> $LogPath
} elseif ($DryRun) {
    & $script @p
} else {
    & $script @p
}
exit $LASTEXITCODE
