@echo off
setlocal
cd /d "%~dp0"
if not exist main.py exit /b 2
if not exist config.example.json exit /b 2
if not exist playlists mkdir playlists
if errorlevel 1 exit /b 1
if not exist config.json (
    copy /y config.example.json config.json >nul
    if errorlevel 1 exit /b 1
)
echo Configuration ready. Existing config.json has been preserved.
echo Install compatible Python and FFmpeg/FFprobe if needed.
echo Edit config.json and supply your own authorized playlist.
echo Run run_proxy_vista_py36.bat on Vista, or python main.py --config config.json.
exit /b 0
