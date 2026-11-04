@echo off
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Startup')+'\STREAMING DECK.lnk'); $s.TargetPath='wscript.exe'; $s.Arguments='\"%~dp0server\iniciar_oculto.vbs\"'; $s.WorkingDirectory='%~dp0'; $s.Save()"
echo O STREAMING DECK vai iniciar sozinho quando o Windows ligar.
pause
