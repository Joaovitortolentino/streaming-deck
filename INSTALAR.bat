@echo off
chcp 65001 >nul
title STREAMING DECK - Instalacao
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0server\instalar.ps1" %*
if errorlevel 1 (
  echo.
  echo A instalacao parou com erro. Leia a mensagem acima.
)
echo.
pause
