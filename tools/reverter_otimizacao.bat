@echo off
rem Desfaz a parte reversivel do otimizar_celular.bat
cd /d "%~dp0.."
set A=tools\platform-tools\adb.exe
%A% shell "settings put global window_animation_scale 1; settings put global transition_animation_scale 1; settings put global animator_duration_scale 1"
%A% shell "dumpsys deviceidle whitelist -com.android.chrome"
for /f "tokens=2 delims=:" %%P in ('%A% shell pm list packages webapk') do %A% shell "dumpsys deviceidle whitelist -%%P"
echo Animacoes restauradas e Chrome devolvido a economia de bateria padrao.
pause
