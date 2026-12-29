@echo off
cd /d "%~dp0"
call "%~dp0project_python.cmd" "%~dp0stop_runtime.py"
set "rc=%errorlevel%"
pause
exit /b %rc%
