@echo off
setlocal
cd /d "%~dp0"

if not exist .env copy .env.example .env >nul

where npm >nul 2>nul
if errorlevel 1 (
    echo Node.js 20+ was not found. Install it from https://nodejs.org and open a new terminal.
    goto :failed
)

if exist backend\.venv\Scripts\python.exe goto :install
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

:install
backend\.venv\Scripts\python.exe -m pip install --disable-pip-version-check -q -r backend\requirements.txt
if errorlevel 1 goto :failed
if exist frontend\node_modules goto :run
rem npm is a batch file: without "call" this script would end after npm.
pushd frontend
call npm install
if errorlevel 1 goto :failed
popd

:run
start "Language Coach API" /d "%~dp0backend" cmd /k .venv\Scripts\python.exe -m uvicorn app.main:app --reload --reload-dir app --host 127.0.0.1 --port 8000
cd frontend
call npm run dev
exit /b

:failed
echo.
echo Language Coach could not be started.
pause
exit /b 1
