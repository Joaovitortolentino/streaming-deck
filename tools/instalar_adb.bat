@echo off
rem So para o modo com cabo USB: baixa o ADB oficial do Google (Android Platform Tools).
chcp 65001 >nul
cd /d "%~dp0.."
if exist "tools\platform-tools\adb.exe" (
  echo ADB ja instalado.
  pause & exit /b 0
)
echo Baixando o ADB (dl.google.com, ~7 MB)...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ProgressPreference='SilentlyContinue'; [Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' -OutFile 'tools\pt.zip'; Expand-Archive 'tools\pt.zip' 'tools' -Force; Remove-Item 'tools\pt.zip'"
if not exist "tools\platform-tools\adb.exe" (
  echo ERRO: nao foi possivel baixar o ADB. Verifique a internet e rode de novo.
  pause & exit /b 1
)
echo OK. Agora marque "Usar tambem o cabo USB" no editor e reinicie o servidor (PARAR + INICIAR).
pause
