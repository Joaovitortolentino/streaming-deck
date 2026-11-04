@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | Where-Object { $_.CommandLine -like '*STREAMING DECK*server.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host 'Servidor parado.' }"
if exist "tools\platform-tools\adb.exe" "tools\platform-tools\adb.exe" reverse --remove-all >nul 2>&1
timeout /t 2 /nobreak >nul
