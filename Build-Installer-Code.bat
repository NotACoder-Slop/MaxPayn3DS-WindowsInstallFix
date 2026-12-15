@echo off
setlocal
rem Rebuilds installer\code\en, installer\code\ru and installer\code.json.
rem Run this after changing anything in source\native.
set "MSYS_BASH=C:\devkitPro\msys2\usr\bin\bash.exe"
if not exist "%MSYS_BASH%" (
    echo Could not find the devkitPro MSYS2 shell at C:\devkitPro\msys2.
    echo If devkitPro is installed somewhere else, edit MSYS_BASH at the top of this file.
    pause
    exit /b 1
)
cd /d "%~dp0"
echo Rebuilding the engine bundle in %CD% ...
"%MSYS_BASH%" -lc "set -o pipefail; cd \"$(cygpath -u '%CD%')\" && make installer-code 2>&1 | tee build-installer-code.log"
if errorlevel 1 (
    echo.
    echo BUILD FAILED. Send the file build-installer-code.log in this folder.
    pause
    exit /b 1
)
echo.
echo Done. Now run Install-Windows.bat again.
pause
