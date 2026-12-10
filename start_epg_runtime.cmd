@echo off
cd /d "%~dp0"
python "%~dp0unified_runtime.py"
exit /b %errorlevel%
