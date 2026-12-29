@echo off
cd /d "%~dp0"
call "%~dp0project_python.cmd" "%~dp0view_logs.py"
exit /b %errorlevel%
