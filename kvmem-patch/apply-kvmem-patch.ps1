param(
    [string]$InstallDir = 'D:\KVMem',
    [switch]$Revert
)
$ErrorActionPreference = 'Stop'
$patchRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallDir = [IO.Path]::GetFullPath($InstallDir)
if (-not (Test-Path -LiteralPath (Join-Path $InstallDir 'scripts\local-console.py') -PathType Leaf)) {
    throw "Not a KVMem install (missing scripts\local-console.py): $InstallDir"
}
$files = @(
    @{ rel = 'ui\monitor\launcher.js';          patch = 'files\ui\monitor\launcher.js';          orig = 'upstream-orig\launcher.js' },
    @{ rel = 'ui\dist\monitor\launcher.js';     patch = 'files\ui\dist\monitor\launcher.js';     orig = 'upstream-orig\launcher.js' },
    @{ rel = 'scripts\launcher\config.py';      patch = 'files\scripts\launcher\config.py';      orig = 'upstream-orig\config.py' }
)
$sourceKey = if ($Revert) { 'orig' } else { 'patch' }
foreach ($f in $files) {
    $src = Join-Path $patchRoot $f[$sourceKey]
    if (-not (Test-Path -LiteralPath $src -PathType Leaf)) { throw "Missing patch source: $src" }
    $dst = Join-Path $InstallDir $f.rel
    if (-not (Test-Path -LiteralPath (Split-Path -Parent $dst) -PathType Container)) { throw "Missing target directory: $(Split-Path -Parent $dst)" }
}
if (-not $Revert) {
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    $backup = Join-Path $InstallDir ("backup-kvmem-tuning-" + $stamp)
    New-Item -ItemType Directory -Force -Path $backup | Out-Null
    foreach ($f in $files) {
        $dst = Join-Path $InstallDir $f.rel
        $b = Join-Path $backup ($f.rel -replace '\\', '_')
        if (Test-Path -LiteralPath $dst -PathType Leaf) { Copy-Item -LiteralPath $dst -Destination $b -Force }
    }
    foreach ($f in $files) {
        Copy-Item -LiteralPath (Join-Path $patchRoot $f.patch) -Destination (Join-Path $InstallDir $f.rel) -Force
    }
    $tplSrc = Join-Path $patchRoot 'launch-templates'
    $tplDst = Join-Path $InstallDir 'launch-templates'
    New-Item -ItemType Directory -Force -Path $tplDst | Out-Null
    Copy-Item -Path (Join-Path $tplSrc '*.json') -Destination $tplDst -Force
    Write-Host "Applied KVMem tuning patch to: $InstallDir"
    Write-Host "Backup of previous files: $backup"
    Write-Host "Launch templates copied to: $tplDst"
    Write-Host "Next: close the local console, run START-HERE-CN.bat, then Ctrl+F5 in the browser."
} else {
    foreach ($f in $files) {
        Copy-Item -LiteralPath (Join-Path $patchRoot $f.orig) -Destination (Join-Path $InstallDir $f.rel) -Force
    }
    Write-Host "Reverted KVMem files to upstream v0.20.poly2 originals in: $InstallDir"
    Write-Host "The launch-templates folder (if present) was not deleted."
    Write-Host "Next: restart the local console and Ctrl+F5 in the browser."
}
