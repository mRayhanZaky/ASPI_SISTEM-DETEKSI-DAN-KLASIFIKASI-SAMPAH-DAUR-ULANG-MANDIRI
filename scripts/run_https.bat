@echo off
REM Jalankan server HTTPS untuk demo dari HP (Windows / cmd).
REM Sertifikat dibuat dulu dengan: scripts\make_cert.bat
setlocal
cd /d "%~dp0.."

if not exist "certs\cert.pem" goto nocert
if not exist "certs\key.pem" goto nocert

set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

echo Buka salah satu alamat ini dari browser HP (HP dan laptop di jaringan yang sama):
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 -PrefixOrigin Dhcp -ErrorAction SilentlyContinue).IPAddress"`) do echo   https://%%i:8000
echo Browser akan memperingatkan sertifikat self-signed: pilih Lanjutkan / Advanced - Proceed.
echo Jika HP tidak bisa membuka halaman, izinkan Python di Windows Defender Firewall.
echo.
"%PY%" -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --ssl-keyfile certs\key.pem --ssl-certfile certs\cert.pem
exit /b %errorlevel%

:nocert
echo Sertifikat belum ada. Jalankan dulu: scripts\make_cert.bat
exit /b 1
