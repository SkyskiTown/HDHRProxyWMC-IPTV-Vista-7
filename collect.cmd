@echo off
cd /d "%~dp0"
call "%~dp0project_python.cmd" "%~dp0collect.py"
set "rc=%errorlevel%"
pause
exit /b %rc%
