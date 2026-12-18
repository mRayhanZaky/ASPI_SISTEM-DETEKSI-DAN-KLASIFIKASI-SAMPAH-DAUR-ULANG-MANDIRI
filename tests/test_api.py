"""Test API Pilah Sampah (pytest + FastAPI TestClient).

Jalankan dari root repo:  python -m pytest -v
Test memakai model sungguhan (best.pt, atau yolo26n.pt sebagai fallback),
jadi run pertama bisa sedikit lebih lama karena memuat model.
"""
import io
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

# Pastikan root repo ada di sys.path agar "import backend..." berhasil
# walaupun pytest dijalankan dari folder lain.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend import config  # noqa: E402
from backend.app import app, bin_info, summarize  # noqa: E402

DETECTION_KEYS = {"class", "label", "bin", "color", "confidence", "certain", "box"}


# --- Helper -------------------------------------------------------------------
def make_image(fmt="JPEG", size=(320, 240), mode="RGB", exif_orientation=None):
    """Buat gambar sintetis di memori dan kembalikan bytes-nya."""
    img = Image.linear_gradient("L").resize(size).convert(mode)
    buf = io.BytesIO()
    kwargs = {}
    if exif_orientation is not None:
        exif = Image.Exif()
        exif[0x0112] = exif_orientation  # tag EXIF "Orientation"
        kwargs["exif"] = exif.tobytes()
    img.save(buf, format=fmt, **kwargs)
    return buf.getvalue()


def post_file(client, data, content_type="image/jpeg", filename="foto.jpg"):
    return client.post("/predict", files={"file": (filename, data, content_type)})


@pytest.fixture(scope="module")
def client():
    # "with" memicu event startup (lifespan) sehingga model dimuat sekali.
    with TestClient(app) as c:
        yield c


# --- /health -------------------------------------------------------------------
def test_health_reports_loaded_model(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["model_path"].endswith(".pt")
    assert isinstance(body["classes"], list) and len(body["classes"]) > 0


# --- /predict: input valid --------------------------------------------------------
@pytest.mark.parametrize(
    "fmt, mode, content_type",
    [
        ("JPEG", "RGB", "image/jpeg"),
        ("PNG", "RGBA", "image/png"),  # PNG transparan harus tetap bisa diproses
        ("WEBP", "RGB", "image/webp"),
    ],
)
def test_predict_valid_image_follows_response_contract(client, fmt, mode, content_type):
    r = post_file(client, make_image(fmt=fmt, mode=mode), content_type)
    assert r.status_code == 200, r.text
    body = r.json()

    assert body["status"] in {"ok", "uncertain", "unknown"}
    assert isinstance(body["message"], str) and body["message"]
    assert body["image_size"] == [320, 240]
    assert isinstance(body["inference_ms"], (int, float)) and body["inference_ms"] >= 0
    assert isinstance(body["detections"], list)

    for d in body["detections"]:
        assert set(d) == DETECTION_KEYS
        assert d["confidence"] >= config.CONF_MIN
        assert d["certain"] == (d["confidence"] >= config.CONF_SURE)
        x1, y1, x2, y2 = d["box"]
        assert 0 <= x1 <= x2 <= 320 and 0 <= y1 <= y2 <= 240

    # Status harus konsisten dengan isi detections.
    assert body["status"] == summarize(body["detections"])[0]


def test_predict_applies_exif_orientation(client):
    # Orientation=6 berarti foto HP diputar 90°, jadi 320x240 menjadi 240x320.
    r = post_file(client, make_image(exif_orientation=6))
    assert r.status_code == 200, r.text
    assert r.json()["image_size"] == [240, 320]


# --- /predict: input tidak valid ----------------------------------------------------
def test_predict_rejects_text_file_with_415(client):
    r = post_file(client, b"ini bukan gambar", "text/plain", "catatan.txt")
    assert r.status_code == 415
    assert "didukung" in r.json()["detail"]


def test_predict_rejects_empty_file_with_400(client):
    r = post_file(client, b"")
    assert r.status_code == 400
    assert "kosong" in r.json()["detail"]


@pytest.mark.parametrize(
    "data",
    [
        b"\x00\x01bukan-jpeg-sama-sekali" * 50,      # sampah acak berlabel image/jpeg
        make_image(size=(640, 480))[:2000],          # JPEG terpotong (rusak)
    ],
    ids=["random-bytes", "truncated-jpeg"],
)
def test_predict_rejects_corrupt_image_with_400(client, data):
    r = post_file(client, data)
    assert r.status_code == 400
    assert "rusak" in r.json()["detail"]


def test_predict_rejects_too_large_file_with_413(client):
    r = post_file(client, b"\xff" * (config.MAX_BYTES + 1))
    assert r.status_code == 413
    assert "5 MB" in r.json()["detail"]


def test_predict_without_file_field_returns_400(client):
    r = client.post("/predict")
    assert r.status_code == 400
    assert "file" in r.json()["detail"]


def test_predict_unexpected_inference_error_returns_friendly_500(client, monkeypatch):
    class BrokenModel:
        def predict(self, *args, **kwargs):
            raise RuntimeError("CUDA meledak: detail internal")

    monkeypatch.setattr(client.app.state, "model", BrokenModel())
    r = post_file(client, make_image())
    assert r.status_code == 500
    detail = r.json()["detail"]
    assert "coba lagi" in detail
    assert "CUDA" not in detail  # detail internal tidak boleh bocor ke pengguna


# --- Logika status & info tempat sampah (unit test, tanpa model) -------------------
def _det(conf):
    return {"class": "cardboard", "label": "Kardus", "bin": "Kertas / Kardus",
            "color": "#1e88e5", "confidence": conf,
            "certain": conf >= config.CONF_SURE, "box": [0, 0, 1, 1]}


def test_summarize_no_detection_is_unknown():
    assert summarize([]) == ("unknown", config.MSG_UNKNOWN)


def test_summarize_only_low_confidence_is_uncertain():
    assert summarize([_det(0.30), _det(0.51)]) == ("uncertain", config.MSG_UNCERTAIN)


def test_summarize_any_certain_detection_is_ok_with_recommendation():
    status, message = summarize([_det(0.90), _det(0.30)])
    assert status == "ok"
    assert "Kardus" in message and "Kertas / Kardus" in message


def test_bin_info_known_class():
    assert bin_info("aluminium_can") == config.BIN_INFO["aluminium_can"]


def test_bin_info_unknown_class_falls_back_to_gray():
    info = bin_info("person")
    assert info["label"] == "person"
    assert info["color"] == config.DEFAULT_COLOR
    assert info["bin"] == config.DEFAULT_BIN
