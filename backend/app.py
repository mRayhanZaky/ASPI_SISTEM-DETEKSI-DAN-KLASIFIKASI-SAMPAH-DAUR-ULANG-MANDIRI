"""API FastAPI untuk deteksi & klasifikasi sampah daur ulang (YOLO26n).

Endpoint:
  GET  /health   -> info model yang sedang dipakai
  POST /predict  -> unggah satu gambar (field "file"), kembalikan deteksi
  /              -> frontend statis (index.html, style.css, app.js)

Jalankan dari root repo:  uvicorn backend.app:app --reload
"""
import io
import logging
import os
import threading
import time
from contextlib import asynccontextmanager

# Matikan auto-install paket oleh Ultralytics, HARUS sebelum ultralytics di-import.
# Ultralytics menambal (monkey-patch) PIL.Image.open: jika Pillow tidak mengenali
# sebuah file, ia mencoba `pip install pi-heif` di tengah request. Server tidak
# boleh meng-install paket diam-diam; file seperti itu cukup ditolak (400).
os.environ.setdefault("YOLO_AUTOINSTALL", "False")

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from PIL import Image, ImageOps, UnidentifiedImageError  # noqa: E402
from ultralytics import YOLO  # noqa: E402

from backend import config  # noqa: E402

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("pilah_sampah")

# Satu model dipakai bersama oleh semua request. Objek model Ultralytics tidak
# thread-safe, jadi inferensi dijalankan bergantian dengan lock ini.
_predict_lock = threading.Lock()

_MAX_MB = config.MAX_BYTES // (1024 * 1024)


# --- Startup: muat model SEKALI ---------------------------------------------------
def load_model():
    """Muat best.pt; jika tidak ada, pakai model dasar YOLO26n sebagai fallback."""
    if config.MODEL_PATH.is_file():
        path = config.MODEL_PATH
        shown_path = path.relative_to(config.ROOT_DIR).as_posix()
    else:
        logger.warning(
            "Model fine-tune tidak ditemukan di %s. Memakai fallback '%s' "
            "(kelas COCO, BUKAN model sampah) — hanya untuk uji coba.",
            config.MODEL_PATH, config.FALLBACK_MODEL,
        )
        path = shown_path = config.FALLBACK_MODEL

    model = YOLO(str(path))
    # Warm-up: inferensi pertama selalu lambat (inisialisasi), jadi lakukan
    # sekali di sini agar request pengguna pertama tetap cepat.
    model.predict(Image.new("RGB", (config.IMGSZ, config.IMGSZ)),
                  imgsz=config.IMGSZ, verbose=False)
    return model, shown_path


# Pola lifespan (kode sebelum `yield` dijalankan sekali saat startup) diadaptasi dari
# dokumentasi FastAPI: https://fastapi.tiangolo.com/advanced/lifespan/
@asynccontextmanager
async def lifespan(app: FastAPI):
    model, shown_path = load_model()
    app.state.model = model
    app.state.model_path = shown_path
    app.state.classes = [model.names[i] for i in sorted(model.names)]
    logger.info("Model siap: %s | kelas: %s", shown_path, app.state.classes)
    yield


app = FastAPI(title="Pilah Sampah API", lifespan=lifespan)


# --- Logika murni (mudah di-unit-test) -------------------------------------------
def bin_info(cls_name: str) -> dict:
    """Info tempat sampah untuk sebuah kelas; abu-abu jika kelas tidak dikenal."""
    info = config.BIN_INFO.get(cls_name)
    if info is None:
        return {"label": cls_name, "bin": config.DEFAULT_BIN, "color": config.DEFAULT_COLOR}
    return dict(info)


def summarize(detections: list) -> tuple:
    """Tentukan (status, message). Tidak memaksakan klasifikasi saat ragu."""
    if not detections:
        return "unknown", config.MSG_UNKNOWN
    certain = [d for d in detections if d["certain"]]
    if not certain:
        return "uncertain", config.MSG_UNCERTAIN
    top = max(certain, key=lambda d: d["confidence"])
    return "ok", f"{top['label']} → buang ke {top['bin']}"


def to_detections(result) -> list:
    """Ubah hasil Ultralytics menjadi list dict sesuai kontrak API.

    Cara membaca boxes.xyxy / .conf / .cls mengikuti dokumentasi Ultralytics
    (Working with Results): https://docs.ultralytics.com/modes/predict/#working-with-results
    """
    detections = []
    boxes = result.boxes
    for xyxy, conf, cls_id in zip(boxes.xyxy.tolist(), boxes.conf.tolist(), boxes.cls.tolist()):
        cls_name = result.names[int(cls_id)]
        conf = round(conf, 4)  # bulatkan DULU agar "certain" konsisten dengan angka yang dikirim
        detections.append({
            "class": cls_name,
            **bin_info(cls_name),
            "confidence": conf,
            "certain": conf >= config.CONF_SURE,
            # Koordinat piksel pada gambar input (setelah koreksi rotasi EXIF)
            "box": [round(v, 1) for v in xyxy],
        })
    detections.sort(key=lambda d: d["confidence"], reverse=True)
    return detections


# --- Validasi input (semua error di sini adalah kesalahan input pengguna, 4xx) -----
def read_image(file: UploadFile | None) -> Image.Image:
    if file is None:
        raise HTTPException(400, "Tidak ada file yang dikirim. Kirim gambar pada field 'file'.")

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type not in config.ALLOWED_TYPES:
        raise HTTPException(415, "Tipe file tidak didukung. Gunakan gambar JPEG, PNG, atau WebP.")

    # Baca maksimal MAX_BYTES + 1 byte: cukup untuk tahu file kebesaran
    # tanpa memuat seluruh file raksasa ke memori.
    data = file.file.read(config.MAX_BYTES + 1)
    if not data:
        raise HTTPException(400, "File kosong. Silakan pilih atau ambil foto lagi.")
    if len(data) > config.MAX_BYTES:
        raise HTTPException(413, f"Ukuran file melebihi batas {_MAX_MB} MB. Kecilkan foto lalu coba lagi.")

    try:
        img = Image.open(io.BytesIO(data))
        img.load()  # paksa decode penuh agar file terpotong/rusak ketahuan di sini
        img = ImageOps.exif_transpose(img)  # foto HP sering menyimpan rotasi di EXIF
        return img.convert("RGB")           # buang alpha / mode palet, model butuh RGB
    except Image.DecompressionBombError as e:
        raise HTTPException(413, "Resolusi gambar terlalu besar. Gunakan foto yang lebih kecil.") from e
    # ImportError: tambalan Ultralytics pada Image.open (lihat atas) melemparnya
    # untuk file yang tidak dikenali karena plugin pi-heif tidak terpasang.
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, ImportError) as e:
        raise HTTPException(400, "File bukan gambar yang valid atau rusak. Coba foto lain.") from e


# --- Endpoint -------------------------------------------------------------------------
@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_path": app.state.model_path,
        "classes": app.state.classes,
    }


# Sengaja "def" (bukan "async def"): FastAPI menjalankannya di threadpool sehingga
# inferensi yang berat tidak memblokir event loop (mis. /health tetap responsif).
@app.post("/predict")
def predict(file: UploadFile | None = File(None)):
    img = read_image(file)

    try:
        with _predict_lock:
            start = time.perf_counter()
            results = app.state.model.predict(
                img, conf=config.CONF_MIN, imgsz=config.IMGSZ, verbose=False
            )
            inference_ms = (time.perf_counter() - start) * 1000
        detections = to_detections(results[0])
    except Exception:
        # Sengaja menangkap semua Exception: input sudah tervalidasi, jadi error
        # apa pun di sini adalah kesalahan server. Detail lengkap (stack trace)
        # hanya dicatat di log; pengguna menerima pesan ramah tanpa detail internal.
        logger.exception("Inferensi gagal (file=%r)", file.filename)
        raise HTTPException(500, "Terjadi kesalahan di server saat memproses gambar. Silakan coba lagi.") from None

    status, message = summarize(detections)
    return {
        "status": status,
        "message": message,
        "image_size": [img.width, img.height],
        "inference_ms": round(inference_ms, 1),
        "detections": detections,
    }


# Frontend statis didaftarkan PALING AKHIR: mount di "/" menangkap semua path,
# jadi route API di atas harus terdaftar lebih dulu agar tidak tertutup.
# StaticFiles(html=True) diadaptasi dari dokumentasi FastAPI/Starlette:
# https://fastapi.tiangolo.com/tutorial/static-files/
app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
