# Atribusi

Dokumen ini mencatat semua model, dataset, library, dan potongan kode pihak ketiga yang dipakai proyek **Pilah Sampah** (tim ASPI), beserta lisensinya.

## 1. Model: Ultralytics YOLO26

| | |
|---|---|
| Nama | Ultralytics YOLO26 (varian **YOLO26n**) |
| Pembuat | Ultralytics |
| Sumber | https://github.com/ultralytics/ultralytics |
| Dokumentasi | https://docs.ultralytics.com/models/yolo26/ |
| Lisensi | **GNU Affero General Public License v3.0 (AGPL-3.0)** |

Cara kami memakainya:

- Library `ultralytics` dipakai untuk fine-tuning (di Google Colab) dan untuk inferensi di `backend/app.py`.
- Bobot pralatih `yolo26n.pt`, yang dilatih Ultralytics pada dataset COCO, menjadi titik awal fine-tuning. Hasilnya adalah `backend/weights/best.pt` dengan 4 kelas: `aluminium_can`, `cardboard`, `glass_bottle`, `pet_bottle`.
- `yolo26n.pt` juga dipakai sebagai model cadangan jika `best.pt` tidak ditemukan.

Konsekuensi lisensi: AGPL-3.0 mewajibkan kode sumber turut tersedia ketika perangkat lunak turunannya didistribusikan atau dijalankan sebagai layanan jaringan. Karena itu seluruh kode sumber proyek ini dipublikasikan di repositori ini. `best.pt` adalah turunan dari bobot `yolo26n.pt`, sehingga kami mendistribusikannya dengan ketentuan lisensi yang sama.

## 2. Dataset

### 2.1 Roboflow Universe: "glass bottle"

| | |
|---|---|
| Judul | glass bottle |
| Pembuat | workspace **"Object Detection"** di Roboflow Universe |
| Sumber | https://universe.roboflow.com/object-detection-g0zbj/glass-bottle-0mvbi |
| Lisensi | **Creative Commons Attribution 4.0 International (CC BY 4.0)**, https://creativecommons.org/licenses/by/4.0/ |
| Perubahan oleh tim | Keempat kelasnya (`plastic_bottle`, `aluminum_can`, `glass_bottle`, `cardboard`) dipetakan ke nama kelas tim (`pet_bottle`, `aluminium_can`, `glass_bottle`, `cardboard`). Split train dan valid dipakai untuk pelatihan, split test dipakai sebagai data uji `test_public`. Digabung dengan foto milik tim. |

### 2.2 Foto milik tim

Foto botol PET, kaleng aluminium, botol kaca, dan kardus diambil sendiri oleh anggota tim ASPI, lalu dianotasi (bounding box) menggunakan **Roboflow** (https://roboflow.com). Foto-foto ini milik tim dan dipakai untuk keperluan tugas besar ini.

## 3. Library Python

Versi di bawah adalah versi yang diuji saat pengembangan. Semua terpasang lewat `requirements.txt`; library bertanda * terpasang otomatis sebagai dependency `ultralytics`.

| Library | Versi diuji | Lisensi | Dipakai untuk |
|---|---|---|---|
| [Ultralytics](https://github.com/ultralytics/ultralytics) | 8.4.245 | AGPL-3.0 | training & inferensi YOLO26 |
| [FastAPI](https://github.com/fastapi/fastapi) | 0.168.3 | MIT | web API |
| [Starlette](https://github.com/encode/starlette) (via FastAPI) | 1.10.0 | BSD-3-Clause | StaticFiles, TestClient |
| [Uvicorn](https://github.com/encode/uvicorn) | 0.58.0 | BSD-3-Clause | server ASGI (HTTP/HTTPS) |
| [Pillow](https://github.com/python-pillow/Pillow) | 13.0.0 | MIT-CMU | membaca & memvalidasi gambar, koreksi EXIF |
| [python-multipart](https://github.com/Kludex/python-multipart) | 0.0.36 | Apache-2.0 | upload file multipart |
| [pytest](https://github.com/pytest-dev/pytest) | 9.2.0 | MIT | test |
| [HTTPX](https://github.com/encode/httpx) | 0.29.0 | BSD-3-Clause | TestClient & `tools/benchmark_api.py` |
| [PyTorch](https://github.com/pytorch/pytorch)* | 2.16.0 | BSD-3-Clause (+ lisensi komponennya) | backend komputasi model |
| [OpenCV](https://github.com/opencv/opencv-python)* | 5.1.0 | Apache-2.0 | pra-pemrosesan di Ultralytics |
| [NumPy](https://github.com/numpy/numpy)* | 2.5.5 | BSD-3-Clause | operasi array |

Frontend tidak memakai library pihak ketiga (vanilla HTML/CSS/JS) dan tidak memuat font dari internet.

## 4. Kode yang diadaptasi dari sumber luar

Setiap potongan di bawah juga diberi komentar sumber langsung di kodenya.

| File | Bagian | Sumber |
|---|---|---|
| `backend/app.py` | `lifespan()`: memuat model sekali saat startup | Dokumentasi FastAPI, *Lifespan*: https://fastapi.tiangolo.com/advanced/lifespan/ |
| `backend/app.py` | `to_detections()`: membaca `boxes.xyxy`, `.conf`, `.cls` | Dokumentasi Ultralytics, *Working with Results*: https://docs.ultralytics.com/modes/predict/#working-with-results |
| `backend/app.py` | `app.mount(..., StaticFiles(html=True))` | Dokumentasi FastAPI, *Static Files*: https://fastapi.tiangolo.com/tutorial/static-files/ |
| `frontend/app.js` | `cameraErrorMessage()`: nama error `getUserMedia` | MDN Web Docs, *MediaDevices.getUserMedia() – Exceptions*: https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia#exceptions |
| `frontend/app.js` | `detect()`: timeout dengan `AbortController` + `setTimeout` | MDN Web Docs, *AbortController*: https://developer.mozilla.org/en-US/docs/Web/API/AbortController |
| `frontend/app.js` | `luminance()` / `inkFor()`: rumus relative luminance & contrast ratio | W3C, *WCAG 2.1*: https://www.w3.org/TR/WCAG21/#dfn-relative-luminance |
| `frontend/style.css` | kelas `.visually-hidden` | The A11Y Project, *How-to: Hide content*: https://www.a11yproject.com/posts/how-to-hide-content/ |
| `scripts/make_cert.sh`, `scripts/make_cert.bat` | perintah `openssl req -x509 ... -addext subjectAltName` | Dokumentasi OpenSSL, *openssl-req*: https://docs.openssl.org/3.0/man1/openssl-req/ |

Selain yang tercantum di atas dan di bagian 5, kode di repositori ini dibuat oleh tim ASPI untuk proyek ini.
