@echo off
cd /d "%~dp0"
python "%~dp0auto_epg.py" initialize
set "rc=%errorlevel%"
pause
exit /b %rc%
