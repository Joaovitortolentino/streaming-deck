@echo off
rem Otimizacao SEGURA e reversivel do celular (nao apaga fotos, videos nem arquivos pessoais).
rem Para desfazer: tools\reverter_otimizacao.bat
cd /d "%~dp0.."
set A=tools\platform-tools\adb.exe
set O=logs\otimizar.txt
if not exist logs mkdir logs
echo Otimizacao iniciada %date% %time% > %O%
set ST=
for /f %%S in ('%A% get-state 2^>nul') do set ST=%%S
if not "%ST%"=="device" (
  echo Celular nao encontrado ou nao autorizado. Ative a Depuracao USB e aceite o aviso no celular.
  echo SEM_CELULAR_AUTORIZADO >> %O%
  pause & exit /b 1
)
echo [1/6] Memoria e armazenamento antes...
%A% shell "df -h /data; grep MemAvailable /proc/meminfo" >> %O% 2>&1
echo [2/6] Limpando cache dos apps e arquivos temporarios...
%A% shell pm trim-caches 999G >> %O% 2>&1
%A% shell "for d in /storage/emulated/0/Android/data/*/cache; do rm -rf $d/* 2>/dev/null; done; rm -rf /storage/emulated/0/DCIM/.thumbnails/* 2>/dev/null; echo ok" >> %O% 2>&1
echo [3/6] Animacoes 2x mais rapidas...
%A% shell "settings put global window_animation_scale 0.5; settings put global transition_animation_scale 0.5; settings put global animator_duration_scale 0.5" >> %O% 2>&1
echo [4/6] Mantendo o Chrome e o app do painel ativos (fora da economia de bateria)...
%A% shell "dumpsys deviceidle whitelist +com.android.chrome; am set-standby-bucket com.android.chrome active; cmd appops set com.android.chrome RUN_ANY_IN_BACKGROUND allow" >> %O% 2>&1
for /f "tokens=2 delims=:" %%P in ('%A% shell pm list packages webapk') do (
  %A% shell "dumpsys deviceidle whitelist +%%P; am set-standby-bucket %%P active; cmd appops set %%P RUN_ANY_IN_BACKGROUND allow" >> %O% 2>&1
)
echo [5/6] Fechando apps em segundo plano...
%A% shell am kill-all >> %O% 2>&1
%A% shell "df -h /data; grep MemAvailable /proc/meminfo" >> %O% 2>&1
echo [6/6] Compilando os apps (pode levar alguns minutos, nao desconecte)...
%A% shell cmd package compile -m speed -f com.android.chrome >> %O% 2>&1
%A% shell cmd package bg-dexopt-job >> %O% 2>&1
echo Fim %time% >> %O%
echo.
echo Pronto. Detalhes em logs\otimizar.txt
pause
