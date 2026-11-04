@echo off
cd /d "%~dp0.."
if not exist logs mkdir logs
set A=tools\platform-tools\adb.exe
set O=logs\diag.txt
echo ==== DEVICES > %O%
%A% devices -l >> %O% 2>&1
echo ==== INFO >> %O%
%A% shell "getprop ro.product.model; getprop ro.build.version.release; getprop ro.build.version.sdk; getprop ro.product.cpu.abi" >> %O% 2>&1
echo ==== DF >> %O%
%A% shell df -h /data /storage/emulated/0 >> %O% 2>&1
echo ==== MEM >> %O%
%A% shell "cat /proc/meminfo | head -5" >> %O% 2>&1
echo ==== TOP >> %O%
%A% shell top -b -n 1 -m 20 >> %O% 2>&1
echo ==== PKG3 >> %O%
%A% shell pm list packages -3 -i >> %O% 2>&1
echo ==== PKGDISABLED >> %O%
%A% shell pm list packages -d >> %O% 2>&1
echo ==== PKGALLCOUNT >> %O%
%A% shell "pm list packages | wc -l" >> %O% 2>&1
echo ==== ANIM >> %O%
%A% shell "settings get global window_animation_scale; settings get global transition_animation_scale; settings get global animator_duration_scale; settings get global stay_on_while_plugged_in; settings get system screen_off_timeout" >> %O% 2>&1
echo ==== ADMINS >> %O%
%A% shell "dumpsys device_policy | grep -iE 'admin|ComponentInfo' | head -30" >> %O% 2>&1
echo ==== ACCESSIBILITY >> %O%
%A% shell "settings get secure enabled_accessibility_services; settings get secure enabled_notification_listeners" >> %O% 2>&1
echo ==== INSTALL_UNKNOWN >> %O%
%A% shell "appops query-op REQUEST_INSTALL_PACKAGES allow" >> %O% 2>&1
echo ==== OVERLAY >> %O%
%A% shell "appops query-op SYSTEM_ALERT_WINDOW allow" >> %O% 2>&1
echo ==== SDCARD >> %O%
%A% shell "du -sh /storage/emulated/0/* 2>/dev/null" >> %O% 2>&1
echo ==== ANDROID_DATA >> %O%
%A% shell "du -s /storage/emulated/0/Android/data/* 2>/dev/null | sort -rn | head -25" >> %O% 2>&1
echo ==== BIGFILES >> %O%
%A% shell "find /storage/emulated/0 -type f -size +40M 2>/dev/null | head -60" >> %O% 2>&1
echo ==== BROWSERS >> %O%
%A% shell "pm list packages | grep -iE 'chrome|webapk|sbrowser|browser'" >> %O% 2>&1
echo ==== BATTERY >> %O%
%A% shell "dumpsys battery | head -15" >> %O% 2>&1
echo ==== USBDRIVERS >> %O%
powershell -NoProfile -Command "Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -match 'ADB|Android|SAMSUNG|Galaxy|MTP' } | Format-Table -AutoSize Status,Class,FriendlyName | Out-String -Width 200" >> %O% 2>&1
echo ==== END >> %O%
