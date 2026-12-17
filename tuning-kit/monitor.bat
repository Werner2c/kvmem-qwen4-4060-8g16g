@echo off
setlocal
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "try { Invoke-WebRequest -Uri 'http://127.0.0.1:18199/api/launcher/info' -UseBasicParsing -TimeoutSec 2 | Out-Null } catch { Start-Process powershell.exe -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','D:\KVMem\scripts\windows\start-ui.ps1','-NoBrowser','-Language','zh-CN' -WindowStyle Hidden; Start-Sleep -Seconds 5 }"
start "" "http://127.0.0.1:18199/monitor/#config"
