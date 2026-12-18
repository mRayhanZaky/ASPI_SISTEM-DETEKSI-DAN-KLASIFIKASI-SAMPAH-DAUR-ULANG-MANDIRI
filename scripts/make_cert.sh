#!/usr/bin/env bash
# Buat sertifikat HTTPS self-signed untuk demo di jaringan lokal (kamera browser HP butuh HTTPS).
#
# Pemakaian:  ./scripts/make_cert.sh                  (IP lokal dideteksi otomatis)
#             ./scripts/make_cert.sh 192.168.43.10    (tentukan IP laptop secara manual)
#
# Perintah openssl di bawah diadaptasi dari dokumentasi resmi OpenSSL `req`
# (opsi -x509, -nodes, -addext subjectAltName): https://docs.openssl.org/3.0/man1/openssl-req/
set -euo pipefail
cd "$(dirname "$0")/.."
export MSYS_NO_PATHCONV=1   # Git Bash (Windows): cegah "/CN=..." diubah menjadi path

if ! command -v openssl >/dev/null 2>&1; then
  echo "openssl tidak ditemukan. Linux: sudo apt install openssl | macOS: sudah tersedia | Windows: gunakan Git Bash atau scripts\\make_cert.bat"
  exit 1
fi

if [ "$#" -gt 0 ]; then
  IPS="$*"
else
  # Linux: hostname -I, macOS: ipconfig getifaddr. Ambil alamat IPv4 saja.
  IPS="$( { hostname -I 2>/dev/null || true; ipconfig getifaddr en0 2>/dev/null || true; ipconfig getifaddr en1 2>/dev/null || true; } \
          | tr ' ' '\n' | grep -E '^[0-9]+(\.[0-9]+){3}$' | grep -v '^127\.' | sort -u | tr '\n' ' ' || true)"
fi

# Browser modern membaca nama/IP dari subjectAltName (bukan CN), jadi IP laptop dimasukkan ke sini.
SAN="DNS:localhost,IP:127.0.0.1"
for ip in $IPS; do SAN="$SAN,IP:$ip"; done

mkdir -p certs
openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 365 \
  -keyout certs/key.pem -out certs/cert.pem \
  -subj "/CN=pilah-sampah-lokal" \
  -addext "subjectAltName=$SAN"

echo "Sertifikat dibuat: certs/cert.pem + certs/key.pem (berlaku 365 hari)"
echo "Berlaku untuk: $SAN"
echo "Jika IP laptop berubah (mis. pindah jaringan), jalankan script ini lagi."
