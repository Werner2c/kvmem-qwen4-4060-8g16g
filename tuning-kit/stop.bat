@echo off
setlocal
set "TUNE=D:\kvmem-tuning"
echo Stopping KVMem service...
"D:\KVMem\runtime\python\python.exe" "%TUNE%\console_ctl.py" stop >nul 2>&1
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%TUNE%\engine_ctl.ps1" -Action stop >nul 2>&1
echo Done. Refresh the console page to see the stopped state.
ping -n 3 127.0.0.1 >nul
