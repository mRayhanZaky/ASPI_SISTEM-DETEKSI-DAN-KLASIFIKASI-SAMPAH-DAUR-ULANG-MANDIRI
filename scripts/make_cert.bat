@echo off
REM Buat sertifikat HTTPS self-signed (Windows / cmd).
REM Pemakaian:  scripts\make_cert.bat                 (IP dideteksi otomatis)
REM             scripts\make_cert.bat 192.168.43.10   (tentukan IP laptop manual)
REM Perintah openssl diadaptasi dari dokumentasi OpenSSL req:
REM https://docs.openssl.org/3.0/man1/openssl-req/
setlocal EnableDelayedExpansion
cd /d "%~dp0.."

REM openssl biasanya ikut terpasang bersama Git for Windows
set "OPENSSL=openssl"
where openssl >nul 2>nul
if errorlevel 1 set "OPENSSL=%ProgramFiles%\Git\usr\bin\openssl.exe"
if not "%OPENSSL%"=="openssl" if not exist "%OPENSSL%" (
  echo openssl tidak ditemukan. Install Git for Windows, lalu jalankan script ini lagi.
  exit /b 1
)

set "SAN=DNS:localhost,IP:127.0.0.1"
if "%~1"=="" goto autodetect

:args
if "%~1"=="" goto generate
set "SAN=!SAN!,IP:%~1"
shift
goto args

:autodetect
REM Ambil IPv4 yang didapat dari DHCP (mis. dari hotspot HP)
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 -PrefixOrigin Dhcp -ErrorAction SilentlyContinue).IPAddress"`) do set "SAN=!SAN!,IP:%%i"

:generate
if not exist certs mkdir certs
"%OPENSSL%" req -x509 -newkey rsa:2048 -nodes -sha256 -days 365 -keyout certs\key.pem -out certs\cert.pem -subj "/CN=pilah-sampah-lokal" -addext "subjectAltName=!SAN!"
if errorlevel 1 (
  echo Gagal membuat sertifikat.
  exit /b 1
)
echo.
echo Sertifikat dibuat: certs\cert.pem + certs\key.pem (berlaku 365 hari)
echo Berlaku untuk: !SAN!
echo Jika IP laptop berubah, jalankan script ini lagi.
