@echo off
schtasks.exe /run /tn "TH67 HDHRProxy Unified Runtime" >nul 2>&1
if errorlevel 1 (
 echo Unable to start unified task. Run install.cmd as administrator.
 pause
 exit /b 1
)
exit /b 0
