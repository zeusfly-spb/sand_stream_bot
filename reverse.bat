@echo off
setlocal

set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"

if not exist "%ADB%" (
    echo [ERROR] adb.exe not found: "%ADB%"
    exit /b 1
)

"%ADB%" reverse tcp:8000 tcp:8000
if errorlevel 1 exit /b 1

echo [OK] ADB reverse configured:
"%ADB%" reverse --list

exit /b 0
