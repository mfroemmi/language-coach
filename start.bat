@echo off
cd /d "%~dp0"
if not exist backend\.venv py -3 -m venv backend\.venv
call backend\.venv\Scripts\activate
pip install -r backend\requirements.txt
if not exist frontend\node_modules (cd frontend && npm install && cd ..)
start "Language Coach API" cmd /k "cd /d %~dp0backend && .venv\Scripts\activate && uvicorn app.main:app --reload --host 127.0.0.1 --port 8000"
cd frontend
npm run dev
