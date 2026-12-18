"""Konfigurasi terpusat untuk backend Pilah Sampah.

Semua angka "ajaib" (threshold, batas ukuran file, dsb.) dikumpulkan di sini
agar mudah diubah tanpa menyentuh logika API.
"""
from pathlib import Path

# --- Lokasi file -------------------------------------------------------------
BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
FRONTEND_DIR = ROOT_DIR / "frontend"

# Model hasil fine-tune (4 kelas). Jika tidak ada, API memakai model dasar
# YOLO26n (kelas COCO) supaya aplikasi tetap bisa jalan untuk uji coba.
MODEL_PATH = BACKEND_DIR / "weights" / "best.pt"
FALLBACK_MODEL = "yolo26n.pt"  # diunduh otomatis oleh Ultralytics bila belum ada

# --- Threshold confidence ----------------------------------------------------
# Deteksi dengan confidence di bawah CONF_MIN dibuang sepenuhnya.
CONF_MIN = 0.25
# Deteksi dianggap "yakin" (certain) jika confidence >= CONF_SURE.
# Nilai 0.52 dipilih dari puncak kurva F1 (F1-confidence curve) pada data
# validasi hasil training model.
CONF_SURE = 0.52

# --- Inferensi & validasi input ----------------------------------------------
IMGSZ = 640                       # ukuran input model (sama dengan saat training)
MAX_BYTES = 5 * 1024 * 1024       # 5 MB
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}

# --- Informasi tempat sampah per kelas ---------------------------------------
# Kunci = nama kelas persis seperti di model.
BIN_INFO = {
    "pet_bottle": {
        "label": "Botol plastik PET",
        "bin": "Anorganik – Plastik",
        "color": "#f5c400",
    },
    "aluminium_can": {
        "label": "Kaleng aluminium",
        "bin": "Anorganik – Logam",
        "color": "#e53935",
    },
    "glass_bottle": {
        "label": "Botol kaca",
        "bin": "Anorganik – Kaca (hati-hati pecah)",
        "color": "#43a047",
    },
    "cardboard": {
        "label": "Kardus",
        "bin": "Kertas / Kardus",
        "color": "#1e88e5",
    },
}

# Dipakai untuk kelas yang tidak ada di BIN_INFO (mis. saat memakai model
# fallback COCO). Label diisi nama kelas aslinya oleh app.py.
DEFAULT_BIN = "Tidak diketahui – ikuti aturan pemilahan setempat"
DEFAULT_COLOR = "#9e9e9e"  # abu-abu

# --- Pesan untuk pengguna ----------------------------------------------------
MSG_UNKNOWN = "Objek tidak dikenali. Dekatkan kamera atau ubah posisi benda."
MSG_UNCERTAIN = "Kurang yakin. Coba ubah sudut atau pencahayaan."
