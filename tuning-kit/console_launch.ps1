param(
    [Parameter(Mandatory)][string]$Template,
    [string]$Tag = 'agent-balanced',
    [int]$TimeoutSec = 420
)
$ErrorActionPreference = 'Stop'
$root = 'D:\kvmem-tuning'
$base = 'http://127.0.0.1:18199'
$py = 'D:\KVMem\runtime\python\python.exe'
$ctl = Join-Path $root 'engine_ctl.ps1'
$consoleCtl = Join-Path $root 'console_ctl.py'

function Test-Console {
    try {
        $r = Invoke-WebRequest -Uri "$base/api/launcher/info" -UseBasicParsing -TimeoutSec 3
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

# Stop any managed service first (so the new launch starts from a clean state).
if (Test-Console) {
    & $py $consoleCtl stop *> $null 2>&1
}
# Stop any manually-started engine on 18200 (does not touch the console process).
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $ctl -Action stop *> $null 2>&1

# Ensure the local console (18199) is running so the monitor can read data.
if (-not (Test-Console)) {
    Write-Host 'Starting KVMem local console (18199)...'
    Start-Process -FilePath 'powershell.exe' -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File','D:\KVMem\scripts\windows\start-ui.ps1','-NoBrowser','-Language','zh-CN') -WindowStyle Hidden
    for ($i = 0; $i -lt 40; $i++) {
        Start-Sleep -Seconds 2
        if (Test-Console) { break }
    }
}
if (-not (Test-Console)) { Write-Host 'ERROR: local console did not become ready on 18199'; exit 1 }

# Start the template as a console-managed service; this is what makes the monitor work.
& $py -u $consoleCtl start --template $Template --tag $Tag --timeout $TimeoutSec
if ($LASTEXITCODE -ne 0) {
    Write-Host ''
    Write-Host "START FAILED: $Template"
    Write-Host "Check logs: $root\logs\console-$Tag.log and D:\KVMem\build\local-console\service.log"
    exit 1
}
Write-Host ''
Write-Host 'Monitor: http://127.0.0.1:18199/monitor/#config'
Write-Host 'Chat:    http://127.0.0.1:18199/chat/'
exit 0
