@echo off
REM Mode development (Windows / cmd): HTTP di localhost, auto-reload saat kode backend berubah.
setlocal
cd /d "%~dp0.."

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

echo Buka: http://localhost:8000   (dokumentasi API: http://localhost:8000/docs)
"%PY%" -m uvicorn backend.app:app --reload --reload-dir backend --host 127.0.0.1 --port 8000
