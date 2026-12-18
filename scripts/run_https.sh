#!/usr/bin/env bash
# Jalankan server HTTPS di semua antarmuka jaringan, untuk demo dari HP.
# Sertifikat dibuat dulu dengan: ./scripts/make_cert.sh
set -euo pipefail
cd "$(dirname "$0")/.."

if [ ! -f certs/cert.pem ] || [ ! -f certs/key.pem ]; then
  echo "Sertifikat belum ada. Jalankan dulu: ./scripts/make_cert.sh"
  exit 1
fi

# Pakai Python dari .venv bila ada, supaya tidak lupa mengaktifkan venv.
PY=python3
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; elif [ -x .venv/Scripts/python.exe ]; then PY=.venv/Scripts/python.exe; fi

echo "Buka salah satu alamat ini dari browser HP (HP dan laptop di jaringan yang sama):"
IPS="$( { hostname -I 2>/dev/null || true; ipconfig getifaddr en0 2>/dev/null || true; ipconfig getifaddr en1 2>/dev/null || true; } \
        | tr ' ' '\n' | grep -E '^[0-9]+(\.[0-9]+){3}$' | grep -v '^127\.' | sort -u || true)"
if [ -n "$IPS" ]; then
  for ip in $IPS; do echo "  https://$ip:8000"; done
else
  echo "  https://IP-LAPTOP:8000   (cek IP laptop dengan: ipconfig / ip addr)"
fi
echo "Browser akan memperingatkan sertifikat self-signed: pilih Lanjutkan/Advanced -> Proceed."
echo

exec "$PY" -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 \
  --ssl-keyfile certs/key.pem --ssl-certfile certs/cert.pem
