@echo off
schtasks.exe /query /tn "TH67 HDHRProxy Unified Runtime" >nul 2>&1
if errorlevel 1 (
 echo Run the full installer first. No separate EPG task will be created.
 pause
 exit /b 1
)
echo Unified runtime already registered. No separate EPG task is needed.
pause
