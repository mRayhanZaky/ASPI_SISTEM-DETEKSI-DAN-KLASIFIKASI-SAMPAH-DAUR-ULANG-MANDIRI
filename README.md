# Pilah Sampah

**Sistem Deteksi dan Klasifikasi Sampah Daur Ulang Mandiri Berbasis Visi Komputer secara Real-Time**
Tugas besar mata kuliah Computer Vision, track Object Detection, oleh tim ASPI.

Arahkan kamera HP ke sampah. Aplikasi web mendeteksi objeknya dengan model YOLO26n yang sudah di-fine-tune, menggambar bounding box, dan memberi tahu tempat sampah yang tepat. Jika model ragu, aplikasi mengatakan ragu dan tidak memaksakan jawaban.

Kelas yang dikenali (nama kelas persis seperti di model):

| Kelas | Label di aplikasi | Tempat sampah | Warna |
|---|---|---|---|
| `pet_bottle` | Botol plastik PET | Anorganik – Plastik | kuning `#f5c400` |
| `aluminium_can` | Kaleng aluminium | Anorganik – Logam | merah `#e53935` |
| `glass_bottle` | Botol kaca | Anorganik – Kaca (hati-hati pecah) | hijau `#43a047` |
| `cardboard` | Kardus | Kertas / Kardus | biru `#1e88e5` |

## Mulai cepat

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: lihat bagian "Setup" di bawah
pip install -r requirements.txt
# taruh model di backend/weights/best.pt
./scripts/run_dev.sh               # lalu buka http://localhost:8000
```

## Fitur

- **Input nyata dari pengguna:** kamera belakang HP secara langsung, atau unggah foto sebagai cadangan.
- **Output terlihat:** bounding box berwarna per kelas, label + confidence (mis. `Kaleng aluminium 87%`), dan kartu rekomendasi tempat sampah.
- **Mendekati real-time:** frame dikecilkan ke 640 px, dikirim kira-kira setiap 400 ms, dan request baru tidak pernah dikirim sebelum request sebelumnya selesai.
- **Jujur saat ragu:** deteksi di bawah confidence 0,25 dibuang. Deteksi antara 0,25 dan 0,52 digambar abu-abu putus-putus dan memunculkan pesan "Kurang yakin". Tanpa deteksi, muncul pesan "Objek tidak dikenali".
- **Stabil:** dalam mode kamera, rekomendasi baru muncul jika kelas yang sama menang minimal 3 dari 5 frame terakhir.
- **Error handling:** setiap input tidak valid dan kegagalan jaringan menghasilkan pesan Bahasa Indonesia yang jelas (lihat [Penanganan error](#penanganan-error)).

## Arsitektur

```
  HP (browser)                                   Laptop (jaringan yang sama)
 ┌─────────────────────────────┐               ┌──────────────────────────────────┐
 │ frontend/  (HTML, CSS, JS)  │   HTTPS       │ backend/app.py  (FastAPI+Uvicorn) │
 │                             │   POST        │                                  │
 │ 1. ambil frame kamera       │   /predict    │ 4. validasi: tipe, ukuran, rusak │
 │ 2. kecilkan ke 640 px       │ ────────────▶ │ 5. koreksi rotasi EXIF -> RGB    │
 │ 3. JPEG 0.8, tiap ~400 ms   │               │ 6. YOLO26n (best.pt), conf>=0.25 │
 │                             │   JSON        │ 7. certain = conf >= 0.52        │
 │ 9. gambar bounding box      │ ◀──────────── │ 8. status ok/uncertain/unknown   │
 │10. voting 5 frame           │               │    + info tempat sampah          │
 │11. tampilkan rekomendasi    │               │                                  │
 └─────────────────────────────┘               └──────────────────────────────────┘
          frontend disajikan oleh FastAPI yang sama (StaticFiles), jadi satu origin
```

Model dimuat **sekali** saat server start. Jika `backend/weights/best.pt` tidak ada, server memakai `yolo26n.pt` (kelas COCO, bukan model sampah) dan mencatat WARNING di log. Ini hanya untuk uji coba.

## Setup

Prasyarat: Python 3.10 atau lebih baru, dan Git.

**Linux / macOS**

```bash
git clone <url-repo-ini> pilah-sampah
cd pilah-sampah
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
git clone <url-repo-ini> pilah-sampah
cd pilah-sampah
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Jika `Activate.ps1` ditolak karena *execution policy*, jalankan dulu `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`, lalu aktifkan lagi.

> **Tip (Linux tanpa GPU):** `pip install ultralytics` di Linux mengunduh PyTorch versi CUDA yang berukuran beberapa GB. Untuk CPU saja, pasang PyTorch CPU lebih dulu, baru `requirements.txt`:
> `pip install torch torchvision --index-url https://download.pytorch.org/whl/cpu`

### Menaruh model

Salin model hasil fine-tune ke:

```
backend/weights/best.pt
```

Cek apakah model yang benar sudah dipakai: jalankan server, buka `http://localhost:8000/health`, lalu pastikan `classes` berisi 4 kelas di atas (bukan 80 kelas COCO).

## Menjalankan (development)

```bash
./scripts/run_dev.sh
```

Windows: `.\scripts\run_dev.bat`, atau langsung dengan PowerShell:

```powershell
python -m uvicorn backend.app:app --reload --reload-dir backend --host 127.0.0.1 --port 8000
```

Lalu buka:

- `http://localhost:8000`: aplikasi. Kamera laptop langsung bisa dipakai, karena browser menganggap localhost aman.
- `http://localhost:8000/docs`: dokumentasi API interaktif (Swagger), bisa untuk mencoba `/predict`.

## Demo di HP

Browser HP hanya mengizinkan kamera di halaman **HTTPS**. Karena itu server dijalankan dengan sertifikat self-signed.

1. Nyalakan **hotspot HP**, lalu sambungkan laptop ke hotspot itu. HP dan laptop sekarang ada di jaringan yang sama.
2. Buat sertifikat (cukup sekali; ulangi jika IP laptop berubah):
   ```bash
   ./scripts/make_cert.sh
   ```
   Windows: `.\scripts\make_cert.bat`. Script ini butuh `openssl`, yang sudah ikut terpasang bersama Git for Windows.
   IP dideteksi otomatis. Bisa juga ditentukan manual, mis. `./scripts/make_cert.sh 192.168.43.10`.
3. Jalankan server HTTPS:
   ```bash
   ./scripts/run_https.sh
   ```
   Windows: `.\scripts\run_https.bat`. Script menampilkan alamat yang perlu dibuka, mis. `https://192.168.43.10:8000`.
   Perintah PowerShell setaranya:
   ```powershell
   python -m uvicorn backend.app:app --host 0.0.0.0 --port 8000 --ssl-keyfile certs\key.pem --ssl-certfile certs\cert.pem
   ```
4. Di HP, buka `https://<IP-laptop>:8000`. Browser akan memperingatkan sertifikatnya:
   - **Chrome Android:** *Lanjutan* → *Lanjutkan ke … (tidak aman)*
   - **Safari iOS:** *Tampilkan Detail* → *kunjungi situs web ini*
5. Tekan **Mulai kamera**, lalu izinkan akses kamera.

Cara mengetahui IP laptop: `ipconfig` (Windows), `ipconfig getifaddr en0` (macOS), atau `hostname -I` (Linux). Hotspot iPhone biasanya memberi IP `172.20.10.x`; Android sering `192.168.43.x`.

> **Windows Firewall:** saat server pertama kali dijalankan, izinkan Python di Windows Defender Firewall. Jika HP tetap tidak bisa membuka halaman, ubah profil jaringan hotspot menjadi *Private*, atau izinkan Python juga untuk jaringan *Public*.

**Alternatif dengan ngrok** (jika jaringan lokal memblokir koneksi antar-perangkat, mis. Wi-Fi kampus):

```bash
./scripts/run_dev.sh          # server HTTP biasa di laptop
ngrok http 8000               # di terminal lain
```

Buka alamat `https://….ngrok-free.app` yang diberikan ngrok di HP, lalu tekan *Visit Site* jika muncul halaman peringatan ngrok. ngrok sudah menyediakan HTTPS, jadi sertifikat sendiri tidak diperlukan. Latensinya lebih tinggi karena lalu lintas lewat internet. ngrok membutuhkan akun dan `ngrok config add-authtoken <token>` sekali.

## Menjalankan test

```bash
python -m pytest -v
```

`tests/test_api.py` menguji `/health`, gambar valid (JPEG/PNG transparan/WebP), koreksi rotasi EXIF, file teks (415), file kosong (400), file rusak/terpotong (400), file terlalu besar (413), request tanpa file (400), error inferensi (500 tanpa membocorkan detail internal), serta logika status `ok`/`uncertain`/`unknown`.

Test memakai model sungguhan: `best.pt`, atau `yolo26n.pt` jika `best.pt` tidak ada (diunduh otomatis saat pertama kali, butuh internet).

## Benchmark latensi

Jalankan server, lalu dari terminal lain:

```bash
python tools/benchmark_api.py <folder-gambar> [url-server] [--out hasil.csv] [--insecure]

# contoh
python tools/benchmark_api.py dataset/test/images
python tools/benchmark_api.py dataset/test/images https://192.168.43.10:8000 --insecure
```

Script mengirim semua `.jpg/.jpeg/.png/.webp` di folder itu ke `/predict` dan mencatat:

- `inference_ms`: waktu inferensi model di server.
- `roundtrip_ms`: waktu total dari sisi klien.

Hasilnya dicetak sebagai mean, median, dan p95, dan setiap gambar disimpan sebagai satu baris di CSV (default `benchmark_results.csv`). Pakai `--insecure` untuk server HTTPS dengan sertifikat self-signed. Benchmark selalu terhubung langsung ke server (proxy sistem diabaikan) supaya angkanya tidak bias.

Saat pengembangan (CPU 4 core, tanpa GPU), inferensi YOLO26n pada 640 px memakan kira-kira 40–75 ms per gambar. Untuk laporan, jalankan benchmark di laptop yang dipakai saat demo.

## Threshold dan penanganan ketidakpastian

Semua nilai ada di `backend/config.py`:

| Nilai | Arti |
|---|---|
| `CONF_MIN = 0.25` | Deteksi dengan confidence di bawah ini dibuang. |
| `CONF_SURE = 0.52` | Deteksi dianggap yakin (`certain`) mulai nilai ini. Dipilih dari puncak kurva F1–confidence pada data validasi. |
| `IMGSZ = 640` | Ukuran input model, sama dengan saat training. |
| `MAX_BYTES = 5 MB` | Batas ukuran file unggahan. |

Status respons API:

| Status | Kondisi | Pesan |
|---|---|---|
| `ok` | ada minimal satu deteksi `certain` | rekomendasi tempat sampah |
| `uncertain` | ada deteksi, tetapi tidak ada yang `certain` | "Kurang yakin. Coba ubah sudut atau pencahayaan." |
| `unknown` | tidak ada deteksi | "Objek tidak dikenali. Dekatkan kamera atau ubah posisi benda." |

Di mode kamera, frontend juga menerapkan **voting 5 frame**: rekomendasi baru tampil jika kelas yang sama menang minimal 3 dari 5 frame terakhir (sebelumnya tampil "Menstabilkan deteksi..."). Mode unggah foto tidak memakai voting.

## API

### `GET /health`

```json
{ "status": "ok", "model_path": "backend/weights/best.pt",
  "classes": ["aluminium_can", "cardboard", "glass_bottle", "pet_bottle"] }
```

### `POST /predict`

Kirim `multipart/form-data` dengan field `file` (JPEG, PNG, atau WebP, maks. 5 MB).

```bash
curl -F "file=@kaleng.jpg" http://localhost:8000/predict
```

```json
{
  "status": "ok",
  "message": "Kaleng aluminium → buang ke Anorganik – Logam",
  "image_size": [640, 480],
  "inference_ms": 48.2,
  "detections": [
    { "class": "aluminium_can", "label": "Kaleng aluminium", "bin": "Anorganik – Logam",
      "color": "#e53935", "confidence": 0.87, "certain": true, "box": [212.4, 98.0, 391.7, 402.5] }
  ]
}
```

`box` berformat `[x1, y1, x2, y2]` dalam piksel gambar input, setelah koreksi rotasi EXIF.

### Penanganan error

Setiap error mengembalikan JSON `{"detail": "<pesan Bahasa Indonesia>"}`:

| Kode | Kapan |
|---|---|
| 400 | file kosong, file bukan gambar/rusak, atau tidak ada field `file` |
| 413 | file lebih dari 5 MB, atau resolusi gambar terlalu besar |
| 415 | tipe file bukan JPEG/PNG/WebP |
| 500 | kesalahan tak terduga saat inferensi (detail lengkap hanya dicatat di log server) |

Frontend juga menampilkan pesan yang jelas untuk: browser tidak mendukung kamera atau halaman bukan HTTPS, izin kamera ditolak, kamera tidak ditemukan atau sedang dipakai aplikasi lain, server tidak bisa dihubungi, dan timeout (5 detik).

## Troubleshooting

| Gejala | Solusi |
|---|---|
| "Kamera hanya bisa dipakai lewat HTTPS" | Buka alamat `https://…`, bukan `http://…` (lihat [Demo di HP](#demo-di-hp)). |
| HP tidak bisa membuka halaman | Pastikan HP dan laptop di jaringan yang sama, IP-nya benar, dan Firewall mengizinkan Python. Wi-Fi kampus sering memblokir koneksi antar-perangkat: pakai hotspot HP atau ngrok. |
| Peringatan sertifikat muncul terus / alamat berubah | IP laptop berubah. Jalankan `make_cert` lagi, lalu restart `run_https`. |
| `/health` menampilkan 80 kelas | `best.pt` tidak ditemukan, jadi server memakai model fallback. Periksa path `backend/weights/best.pt`. |
| "Izin kamera ditolak" | Buka pengaturan situs di browser HP, izinkan Kamera, lalu tekan Mulai kamera lagi. |

## Struktur repo

```
pilah-sampah/
├── README.md              ← dokumen ini
├── ATTRIBUTION.md         ← atribusi lisensi model, dataset, library, dan kode pihak ketiga
├── requirements.txt       ← dependency Python
├── .gitignore / .gitattributes
├── backend/
│   ├── app.py             ← API FastAPI: /health, /predict, + menyajikan frontend
│   ├── config.py          ← path model, threshold, batas file, info tempat sampah
│   └── weights/best.pt    ← model YOLO26n hasil fine-tune (4 kelas)
├── frontend/
│   ├── index.html         ← halaman aplikasi
│   ├── style.css          ← tampilan mobile-first
│   └── app.js             ← kamera, kirim frame, gambar box, voting, pesan error
├── scripts/
│   ├── make_cert.sh / .bat   ← buat sertifikat HTTPS self-signed ke certs/
│   ├── run_dev.sh / .bat     ← server HTTP localhost + auto-reload
│   └── run_https.sh / .bat   ← server HTTPS 0.0.0.0:8000 untuk demo HP
├── notebooks/
│   └── train_eval.ipynb   ← training & evaluasi YOLO26n di Google Colab
├── docs/
│   └── annotation_protocol.md ← protokol pengumpulan & anotasi dataset
├── tools/
│   └── benchmark_api.py   ← benchmark latensi /predict, simpan CSV
└── tests/
    └── test_api.py        ← test API (pytest + TestClient)
```

## Tim ASPI

- Tengku Muhammad Gaffan
- Muhammad Rayhan Zaky
- Faizal Musyarof

## Lisensi dan atribusi

Proyek ini memakai Ultralytics YOLO26 (AGPL-3.0) dan dataset publik Roboflow Universe (CC BY 4.0). Rincian lengkap, termasuk daftar kode yang diadaptasi dari sumber luar, ada di [ATTRIBUTION.md](ATTRIBUTION.md).

Rekomendasi aplikasi bersifat edukatif. Ikuti aturan pemilahan sampah setempat.
