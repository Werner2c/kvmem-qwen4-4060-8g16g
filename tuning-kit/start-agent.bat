@echo off
setlocal
set "TUNE=D:\kvmem-tuning"
echo Starting KVMem - Agent Balanced (recommended default) via the local console...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%TUNE%\console_launch.ps1" -Template "%TUNE%\templates\agent-balanced.json" -Tag agent-balanced
if errorlevel 1 (
  echo.
  echo KVMem did not start. Check %TUNE%\logs\console-agent-balanced.log and D:\KVMem\build\local-console\service.log
  pause
  exit /b 1
)
echo.
echo KVMem is ready and managed by the local console; the monitor now receives data.
echo   Config/Monitor:  http://127.0.0.1:18199/monitor/#config
echo   Chat:            http://127.0.0.1:18199/chat/
echo   OpenAI API:      http://127.0.0.1:18200/v1/chat/completions
echo Profile: agent-balanced (24K+3K, auto 1K/1K, CacheMin 2048, 3 total sessions, CPU vision, MTP3, --ple-direct)
echo.
pause
