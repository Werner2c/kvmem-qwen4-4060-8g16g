@echo off
setlocal
set "TUNE=D:\kvmem-tuning"
"D:\KVMem\runtime\python\python.exe" "%TUNE%\console_ctl.py" status
if errorlevel 1 powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%TUNE%\engine_ctl.ps1" -Action status
ping -n 6 127.0.0.1 >nul
