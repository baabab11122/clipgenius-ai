@echo off
setlocal
title Python installeren voor ClipGenius AI

where winget >nul 2>nul
if errorlevel 1 goto :manual

echo Python 3.12 installeren via winget...
echo.
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto :manual

echo.
echo Python is geinstalleerd.
echo Sluit dit venster en dubbelklik daarna "Start ClipGenius.bat".
echo.
pause
exit /b 0

:manual
echo.
echo Automatisch installeren lukte niet.
echo Download Python 3.12 via https://www.python.org/downloads/
echo Vink tijdens de installatie "Add Python to PATH" aan.
echo.
start "" "https://www.python.org/downloads/"
pause
exit /b 1
