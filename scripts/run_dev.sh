#!/usr/bin/env bash
# Mode development: HTTP di localhost saja, auto-reload saat kode backend berubah.
# Kamera tetap bisa dipakai di http://localhost:8000 (localhost dianggap aman oleh browser).
set -euo pipefail
cd "$(dirname "$0")/.."

PY=python3
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; elif [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe; fi

echo "Buka: http://localhost:8000   (dokumentasi API: http://localhost:8000/docs)"
# --reload-dir backend: hanya pantau folder backend (bukan .venv yang berisi ribuan file)
exec "$PY" -m uvicorn backend.app:app --reload --reload-dir backend --host 127.0.0.1 --port 8000
