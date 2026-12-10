@echo off
cd /d "%~dp0"
python "%~dp0auto_epg.py" disable
set "rc=%errorlevel%"
pause
exit /b %rc%
