param(
    [Parameter(Mandatory)][ValidateSet('start','stop','status','wait')][string]$Action,
    [string]$ConfigPath = '',
    [string]$Tag = '',
    [int]$ReadyTimeoutSec = 420
)
$ErrorActionPreference = 'Stop'
$root = 'D:\kvmem-tuning'
$logDir = Join-Path $root 'logs'
New-Item -ItemType Directory -Force -Path $logDir | Out-Null
$base = 'http://127.0.0.1:18200'

function Get-EngineProcs {
    $out = @()
    $procs = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue
    foreach ($pr in $procs) {
        $cmd = [string]$pr.CommandLine
        if ($pr.Name -eq 'strata-poly.exe' -or $pr.Name -eq 'strata-vision.exe' -or
            ($pr.Name -eq 'python.exe' -and $cmd -match 'D:\\KVMem\\tools\\polystrata\\server\.py') -or
            ($pr.Name -eq 'powershell.exe' -and ($cmd -match 'run_engine\.ps1' -or $cmd -match 'start-backend\.ps1')) -or
            ($pr.Name -eq 'pwsh.exe' -and ($cmd -match 'run_engine\.ps1' -or $cmd -match 'start-backend\.ps1'))) {
            $out += $pr
        }
    }
    return $out
}

function Stop-Engine {
    $procs = @(Get-EngineProcs)
    foreach ($pr in $procs) {
        try { & taskkill.exe /PID $pr.ProcessId /T /F *> $null } catch {}
    }
    # kill any remaining listener on the port
    for ($i = 0; $i -lt 10; $i++) {
        $conn = Get-NetTCPConnection -LocalPort 18200 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
        if (-not $conn) { break }
        try { Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue } catch {}
        Start-Sleep -Milliseconds 500
    }
    Start-Sleep -Milliseconds 800
    $left = Get-Process strata-poly,strata-vision -ErrorAction SilentlyContinue
    if ($left) {
        foreach ($l in $left) { try { Stop-Process -Id $l.Id -Force -ErrorAction SilentlyContinue } catch {} }
        Start-Sleep -Milliseconds 800
    }
    return @(Get-EngineProcs).Count + @(Get-Process strata-poly,strata-vision -ErrorAction SilentlyContinue).Count
}

function Test-Health {
    try {
        $r = Invoke-WebRequest -Uri "$base/health" -TimeoutSec 4 -UseBasicParsing
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

if ($Action -eq 'stop') {
    $n = Stop-Engine
    "stopped remaining=$n"
    exit 0
}

if ($Action -eq 'status') {
    $health = Test-Health
    $procs = @(Get-EngineProcs)
    "health=$health engine_procs=$($procs.Count)"
    foreach ($pr in $procs) { "  pid=$($pr.ProcessId) name=$($pr.Name) cmd=$([string]$pr.CommandLine).Substring(0,[Math]::Min(180,[string]$pr.CommandLine).Length)" }
    exit 0
}

if ($Action -eq 'wait') {
    $t0 = Get-Date
    while (((Get-Date) - $t0).TotalSeconds -lt $ReadyTimeoutSec) {
        if (Test-Health) { "ready_after=$([math]::Round(((Get-Date)-$t0).TotalSeconds,1))s"; exit 0 }
        Start-Sleep -Seconds 3
    }
    'NOT READY'; exit 2
}

if ($Action -eq 'start') {
    if (-not $ConfigPath) { throw 'ConfigPath required' }
    if (-not $Tag) { $Tag = [IO.Path]::GetFileNameWithoutExtension($ConfigPath) }
    if (Test-Health) { throw 'port 18200 already has a healthy server; stop first' }
    $null = Stop-Engine
    $log = Join-Path $logDir ($Tag + '.log')
    $errLog = Join-Path $logDir ($Tag + '.err.log')
    $pidFile = Join-Path $logDir ($Tag + '.pid')
    $runner = Join-Path $root 'run_engine.ps1'
    $psArgs = @('-NoProfile','-ExecutionPolicy','Bypass','-File',$runner,'-ConfigPath',$ConfigPath)
    if ($log) { $psArgs += @('-LogPath',$log) }
    $proc = Start-Process -FilePath 'powershell.exe' -ArgumentList $psArgs -PassThru -WindowStyle Hidden -RedirectStandardError $errLog -RedirectStandardOutput (Join-Path $logDir ($Tag + '.out.log'))
    Set-Content -LiteralPath $pidFile -Value $proc.Id -Encoding ASCII
    "started pid=$($proc.Id) log=$log"
    exit 0
}
