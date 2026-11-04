@echo off
rem Tira um print da tela do celular e salva em logs\tela.png
cd /d "%~dp0.."
if not exist logs mkdir logs
tools\platform-tools\adb.exe exec-out screencap -p > logs\tela.png
echo Salvo em logs\tela.png
