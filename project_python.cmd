@echo off
setlocal
rem Windows 7 uses the exact interpreter required by the compatibility installer.
ver | findstr.exe /r /c:"6\.1\." >nul
if not errorlevel 1 (
    if not exist "C:\Program Files\Python38\python.exe" (
        echo Install Python 3.8.10 x64 to C:\Program Files\Python38 first. 1>&2
        exit /b 1
    )
    "C:\Program Files\Python38\python.exe" %*
) else (
    python %*
)
exit /b %errorlevel%
