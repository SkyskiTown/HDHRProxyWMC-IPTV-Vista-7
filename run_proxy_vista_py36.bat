@echo off
setlocal
cd /d "%~dp0"
rem Vista/WMC target: Python 3.6.x. Supply your own config.json.
py -3.6 main.py --config config.json
if errorlevel 1 (
    echo If the Python launcher is unavailable, run python main.py --config config.json
    pause
)
