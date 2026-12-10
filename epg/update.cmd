@echo off
cd /d "%~dp0"
python "%~dp0auto_epg.py" update
set "rc=%errorlevel%"
pause
exit /b %rc%
