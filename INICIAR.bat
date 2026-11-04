@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "config\pythonw.txt" (
  echo Rode o INSTALAR.bat primeiro.
  pause & exit /b 1
)
set /p PYW=<"config\pythonw.txt"
start "" "%PYW%" "%~dp0server\server.py"
timeout /t 2 /nobreak >nul
start "" "http://localhost:8765/editor"
