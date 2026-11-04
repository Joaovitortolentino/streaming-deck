@echo off
chcp 65001 >nul
title STREAMING DECK - Instalacao
cd /d "%~dp0"
for %%D in (config config\icons logs tools) do if not exist "%%D" mkdir "%%D"
echo ============================================
echo   STREAMING DECK - instalacao
echo ============================================
echo.
echo [1/3] Procurando o Python...
set "PYW="
for /f "delims=" %%P in ('python -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))" 2^>nul') do set "PYW=%%P"
if not defined PYW for /f "delims=" %%P in ('py -3 -c "import sys,os;print(os.path.join(os.path.dirname(sys.executable),'pythonw.exe'))" 2^>nul') do set "PYW=%%P"
if not defined PYW (
  echo ERRO: Python nao encontrado. Instale em python.org marcando "Add Python to PATH".
  pause & exit /b 1
)
if not exist "%PYW%" (
  echo ERRO: pythonw.exe nao encontrado em "%PYW%".
  pause & exit /b 1
)
> "config\pythonw.txt" echo %PYW%
echo       OK: %PYW%
echo.
echo [2/3] Baixando o ADB (Android Platform Tools, Google)...
if exist "tools\platform-tools\adb.exe" (
  echo       ADB ja instalado.
) else (
  powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile 'tools\pt.zip'; Expand-Archive 'tools\pt.zip' 'tools' -Force; Remove-Item 'tools\pt.zip'"
  if not exist "tools\platform-tools\adb.exe" (
    echo ERRO: nao foi possivel baixar o ADB. Verifique a internet e rode de novo.
    pause & exit /b 1
  )
  echo       OK.
)
echo.
echo [3/3] Criando atalho na Area de Trabalho...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop')+'\STREAMING DECK.lnk'); $s.TargetPath='%~dp0INICIAR.bat'; $s.WorkingDirectory='%~dp0'; $s.IconLocation='%SystemRoot%\System32\shell32.dll,15'; $s.Save()"
echo       OK.
echo.
echo Instalacao concluida. Agora rode INICIAR.bat
echo.
pause
