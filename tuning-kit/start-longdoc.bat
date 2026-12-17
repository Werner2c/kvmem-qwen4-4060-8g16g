@echo off
setlocal
set "TUNE=D:\kvmem-tuning"
echo Starting KVMem - LongDoc Quality (32K+4K, P=2048, up to 256K) via the local console...
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%TUNE%\console_launch.ps1" -Template "%TUNE%\templates\longdoc-quality.json" -Tag longdoc-quality
if errorlevel 1 (
  echo.
  echo KVMem did not start. Check %TUNE%\logs\console-longdoc-quality.log and D:\KVMem\build\local-console\service.log
  pause
  exit /b 1
)
echo.
echo KVMem is ready and managed by the local console.
echo   Config/Monitor:  http://127.0.0.1:18199/monitor/#config
echo   Chat:            http://127.0.0.1:18199/chat/
echo Profile: longdoc-quality (32K+4K, P=2048, MTP3, CPU vision; 252K 3/3)
echo.
pause
