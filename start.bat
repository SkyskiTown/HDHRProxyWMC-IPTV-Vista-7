@echo off
setlocal
cd /d "%~dp0"
if not exist config.json (
    echo Missing config.json. Run install.cmd and configure your own playlist first.
    exit /b 2
)
if defined HDHR_PYTHON goto explicit
python main.py --config config.json
exit /b %errorlevel%
:explicit
"%HDHR_PYTHON%" main.py --config config.json
exit /b %errorlevel%
