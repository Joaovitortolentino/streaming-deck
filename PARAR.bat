@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "DECK=%~dp0server\server.py"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$alvo=$env:DECK.ToLower(); Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe' OR Name='python.exe'\" | Where-Object { $_.CommandLine -and $_.CommandLine.ToLower().Contains($alvo) } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force; Write-Host 'Servidor parado.' }"
if exist "tools\platform-tools\adb.exe" "tools\platform-tools\adb.exe" reverse --remove-all >nul 2>&1
timeout /t 2 /nobreak >nul
