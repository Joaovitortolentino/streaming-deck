@echo off
rem Libera o Streaming Deck no firewall (so redes PRIVADAS). O INSTALAR.bat ja faz isso;
rem use este se mudou de rede ou recusou o pedido de administrador na instalacao.
chcp 65001 >nul
cd /d "%~dp0.."
set "PYW="
if exist "config\pythonw.txt" set /p PYW=<"config\pythonw.txt"
powershell -NoProfile -Command "Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"%~dp0..\server\rede.ps1\"','-Python','\"%PYW%\"'"
if exist "logs\rede_admin.txt" type "logs\rede_admin.txt"
echo.
echo Se a sua rede de casa aparece como Publica, mude para Privada em:
echo   Configuracoes ^> Rede e Internet ^> (sua rede) ^> Perfil de rede: Privada
pause
