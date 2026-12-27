@echo off
rem Libera o Streaming Deck no firewall do Windows para redes PRIVADAS (sua casa). Pede administrador.
cd /d "%~dp0.."
net session >nul 2>&1
if %errorlevel% neq 0 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
if not exist logs mkdir logs
set O=logs\wifi.txt
echo ==== %date% %time% > %O%
netsh advfirewall firewall delete rule name="Streaming Deck (Wi-Fi)" >nul 2>&1
netsh advfirewall firewall add rule name="Streaming Deck (Wi-Fi)" dir=in action=allow protocol=TCP localport=8765 profile=private >> %O% 2>&1
echo ==== perfil da rede >> %O%
powershell -NoProfile -Command "Get-NetConnectionProfile | Select-Object Name,InterfaceAlias,NetworkCategory | Format-Table -AutoSize | Out-String -Width 200" >> %O% 2>&1
echo ==== ip >> %O%
powershell -NoProfile -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | Select-Object InterfaceAlias,IPAddress,PrefixOrigin | Format-Table -AutoSize | Out-String -Width 200" >> %O% 2>&1
echo ==== fim >> %O%
