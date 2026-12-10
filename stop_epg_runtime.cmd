@echo off
cd /d "%~dp0"
python "%~dp0stop_runtime.py"
exit /b %errorlevel%
