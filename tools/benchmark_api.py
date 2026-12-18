"""Benchmark latensi API Pilah Sampah.

Mengirim semua gambar (.jpg/.jpeg/.png/.webp) dalam satu folder ke POST /predict,
mencatat:
  - inference_ms : waktu inferensi model di server (dari respons API)
  - roundtrip_ms : waktu total dari sisi klien (kirim -> proses -> terima)
lalu mencetak mean / median / p95 dan menyimpan semua baris ke CSV.

Contoh (dari root repo, server sudah berjalan):
  python tools/benchmark_api.py dataset/test/images
  python tools/benchmark_api.py dataset/test/images https://192.168.43.10:8000 --insecure
"""
import argparse
import csv
import math
import statistics
import sys
import time
from collections import Counter
from pathlib import Path

import httpx

CONTENT_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}
CSV_FIELDS = ["file", "http_status", "status", "detections", "top_class",
              "top_confidence", "inference_ms", "roundtrip_ms", "error"]


def p95(values):
    """Persentil ke-95 dengan metode nearest-rank (selalu nilai yang benar-benar terukur)."""
    ordered = sorted(values)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def print_stats(name, values):
    if not values:
        print(f"  {name:<14} (tidak ada data)")
        return
    print(f"  {name:<14} mean {statistics.mean(values):8.1f}   "
          f"median {statistics.median(values):8.1f}   p95 {p95(values):8.1f}   (n={len(values)})")


def parse_args():
    ap = argparse.ArgumentParser(description="Benchmark latensi endpoint /predict.")
    ap.add_argument("folder", type=Path, help="folder berisi gambar uji")
    ap.add_argument("url", nargs="?", default="http://localhost:8000",
                    help="alamat server, tanpa /predict (default: http://localhost:8000)")
    ap.add_argument("--out", type=Path, default=Path("benchmark_results.csv"),
                    help="file CSV keluaran (default: benchmark_results.csv)")
    ap.add_argument("--insecure", action="store_true",
                    help="lewati verifikasi sertifikat HTTPS (untuk sertifikat self-signed)")
    return ap.parse_args()


def main():
    args = parse_args()
    if not args.folder.is_dir():
        sys.exit(f"Folder tidak ditemukan: {args.folder}")
    images = sorted(p for p in args.folder.iterdir() if p.suffix.lower() in CONTENT_TYPES)
    if not images:
        sys.exit(f"Tidak ada gambar .jpg/.jpeg/.png/.webp di {args.folder}")

    base = args.url.rstrip("/").removesuffix("/predict")
    rows = []

    # trust_env=False: abaikan proxy dari environment (HTTP(S)_PROXY) supaya yang
    # terukur benar-benar latensi langsung laptop <-> server, tanpa tambahan proxy.
    with httpx.Client(verify=not args.insecure, timeout=30.0, trust_env=False) as client:
        # Cek server dulu. Request ini juga "memanaskan" koneksi (TCP/TLS handshake),
        # jadi handshake tidak ikut terhitung di round-trip gambar pertama.
        try:
            health = client.get(f"{base}/health")
            health.raise_for_status()
        except httpx.HTTPError as e:
            sys.exit(f"Server tidak bisa dihubungi di {base}: {e}")
        info = health.json()
        print(f"Server : {base}")
        print(f"Model  : {info.get('model_path')}  kelas={info.get('classes')}")
        print(f"Gambar : {len(images)} file dari {args.folder}\n")

        for i, path in enumerate(images, 1):
            row = dict.fromkeys(CSV_FIELDS, "")
            row["file"] = path.name
            files = {"file": (path.name, path.read_bytes(), CONTENT_TYPES[path.suffix.lower()])}

            start = time.perf_counter()
            try:
                r = client.post(f"{base}/predict", files=files)
            except httpx.HTTPError as e:
                row["error"] = f"{type(e).__name__}: {e}"
                rows.append(row)
                print(f"[{i}/{len(images)}] {path.name}: GAGAL ({row['error']})")
                continue
            roundtrip_ms = (time.perf_counter() - start) * 1000

            row["http_status"] = r.status_code
            row["roundtrip_ms"] = round(roundtrip_ms, 1)
            try:
                body = r.json()
            except ValueError:
                body = {}
            if r.status_code == 200:
                dets = body.get("detections", [])
                row["status"] = body.get("status")
                row["detections"] = len(dets)
                row["inference_ms"] = body.get("inference_ms")
                if dets:  # detections sudah terurut dari confidence tertinggi
                    row["top_class"] = dets[0]["class"]
                    row["top_confidence"] = dets[0]["confidence"]
                print(f"[{i}/{len(images)}] {path.name}: {row['status']:<9} "
                      f"infer {row['inference_ms']:>6} ms | round-trip {roundtrip_ms:7.1f} ms")
            else:
                row["error"] = body.get("detail", r.text[:200])
                print(f"[{i}/{len(images)}] {path.name}: HTTP {r.status_code} ({row['error']})")
            rows.append(row)

    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    ok_rows = [r for r in rows if r["http_status"] == 200]
    print(f"\nRingkasan ({len(ok_rows)} berhasil, {len(rows) - len(ok_rows)} gagal), dalam ms:")
    print_stats("inference_ms", [r["inference_ms"] for r in ok_rows])
    print_stats("roundtrip_ms", [r["roundtrip_ms"] for r in ok_rows])
    if ok_rows:
        print(f"  status         {dict(Counter(r['status'] for r in ok_rows))}")
    print(f"\nCSV disimpan ke: {args.out}")


if __name__ == "__main__":
    main()
