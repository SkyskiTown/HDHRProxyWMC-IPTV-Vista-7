@echo off
cd /d "%~dp0"
python "%~dp0auto_epg.py" prepare
set "rc=%errorlevel%"
pause
exit /b %rc%
