@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title ClipGenius AI

set "PYEXE="

for %%V in (314 313 312 311 310) do (
  if not defined PYEXE if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
  if not defined PYEXE if exist "%ProgramFiles%\Python%%V\python.exe" set "PYEXE=%ProgramFiles%\Python%%V\python.exe"
)

if not defined PYEXE (
  where py >nul 2>nul
  if not errorlevel 1 (
    for /f "delims=" %%P in ('py -3 -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
  )
)

if not defined PYEXE (
  where python >nul 2>nul
  if not errorlevel 1 (
    for /f "delims=" %%P in ('python -c "import sys; print(sys.executable)" 2^>nul') do set "PYEXE=%%P"
  )
)

if not defined PYEXE goto :nopython

"%PYEXE%" -c "import sys; raise SystemExit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto :oldpython

echo ClipGenius AI starten...
echo.
"%PYEXE%" launcher.py %*
if errorlevel 1 (
  echo.
  echo Er ging iets mis. Lees de melding hierboven.
  pause
)
exit /b 0

:nopython
echo.
echo Python 3.10 of nieuwer is nodig om ClipGenius te starten.
echo Dubbelklik "Installeer Python.bat" en start daarna opnieuw.
echo.
pause
exit /b 1

:oldpython
echo.
echo Je Python-versie is te oud. Installeer Python 3.12 of nieuwer.
echo Dubbelklik "Installeer Python.bat" en start daarna opnieuw.
echo.
pause
exit /b 1
