@echo off
cd /d "%~dp0"
call "%~dp0..\project_python.cmd" "%~dp0auto_epg.py" update
set "rc=%errorlevel%"
pause
exit /b %rc%
