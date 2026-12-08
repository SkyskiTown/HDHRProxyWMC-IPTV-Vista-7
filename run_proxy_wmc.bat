@echo off
setlocal
cd /d "%~dp0"
if not exist config.json (
    echo Missing config.json. Copy config.example.json and configure your own playlist.
    exit /b 2
)
if defined HDHR_PYTHON goto explicit
python main.py --config config.json --map-guide-wmc
exit /b %errorlevel%
:explicit
"%HDHR_PYTHON%" main.py --config config.json --map-guide-wmc
exit /b %errorlevel%
