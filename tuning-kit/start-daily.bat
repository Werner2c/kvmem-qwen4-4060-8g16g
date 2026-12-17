@echo off
setlocal
set "TUNE=D:\kvmem-tuning"
echo Starting KVMem - Daily Speed (16K+2K, fastest chat) via the local console...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%TUNE%\console_launch.ps1" -Template "%TUNE%\templates\daily-speed.json" -Tag daily-speed
if errorlevel 1 (
  echo.
  echo KVMem did not start. Check %TUNE%\logs\console-daily-speed.log and D:\KVMem\build\local-console\service.log
  pause
  exit /b 1
)
echo.
echo KVMem is ready and managed by the local console.
echo   Config/Monitor:  http://127.0.0.1:18199/monitor/#config
echo   Chat:            http://127.0.0.1:18199/chat/
echo Profile: daily-speed (16K+2K, MTP3, CPU vision; 138K 3/3, not for 256K)
echo.
pause
