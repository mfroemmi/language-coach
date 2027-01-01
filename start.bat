@echo off
setlocal
cd /d "%~dp0"

if exist backend\.venv\Scripts\python.exe goto :run
rem "python" may only be the Microsoft Store placeholder, so really run it.
set "PYTHON=py -3"
%PYTHON% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if not errorlevel 1 goto :create_venv
set "PYTHON=python"
%PYTHON% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if not errorlevel 1 goto :create_venv
echo Python 3.11+ was not found. Install it from https://www.python.org and open a new terminal.
goto :failed

:create_venv
%PYTHON% -m venv backend\.venv
if errorlevel 1 goto :failed

:run
rem Keep this on one line: an update may replace this file while it is running.
backend\.venv\Scripts\python.exe scripts\launcher.py && exit /b 0 || (echo. & echo Language Coach could not be started. & pause & exit /b 1)

:failed
echo.
echo Language Coach could not be started.
pause
exit /b 1
