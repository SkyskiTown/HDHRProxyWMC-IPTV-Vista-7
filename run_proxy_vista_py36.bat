@echo off
setlocal
cd /d "%~dp0"
if not exist config.json (
    echo Missing config.json. Copy config.example.json and configure your own playlist.
    exit /b 2
)
if defined HDHR_PYTHON goto explicit
where py.exe >nul 2>&1
if errorlevel 1 goto fallback
py -3.6 -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,6) else 1)" >nul 2>&1
if errorlevel 1 goto fallback
py -3.6 main.py --config config.json
exit /b %errorlevel%
:fallback
python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,6) else 1)" >nul 2>&1
if errorlevel 1 (
    echo Python 3.6 is required for this Vista launcher. Set HDHR_PYTHON to its executable path.
    exit /b 2
)
python main.py --config config.json
exit /b %errorlevel%
:explicit
"%HDHR_PYTHON%" -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,6) else 1)" >nul 2>&1
if errorlevel 1 exit /b 2
"%HDHR_PYTHON%" main.py --config config.json
exit /b %errorlevel%
