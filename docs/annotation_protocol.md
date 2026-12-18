# Protokol Pengumpulan dan Anotasi Dataset

Dokumen ini menjelaskan cara tim ASPI mengumpulkan dan menganotasi foto untuk model YOLO26n.

## 1. Kelas

| Kelas | Contoh benda |
|---|---|
| `pet_bottle` | botol air mineral, botol minuman plastik PET |
| `aluminium_can` | kaleng minuman aluminium, termasuk yang penyok |
| `glass_bottle` | botol kecap, saus, sirup, minuman kaca |
| `cardboard` | kotak kardus, kardus dilipat, potongan kardus |

Nama kelas ditetapkan di Roboflow sebelum anotasi dimulai, agar tidak muncul kelas baru karena salah ketik.

## 2. Pengambilan foto

- Kamera ponsel, 14–18 Desember 2026.
- Variasi sudut, jarak, orientasi, latar, dan pencahayaan; sebagian benda dipegang tangan.
- Semua foto satu benda diambil berurutan dalam satu sesi sebelum pindah ke benda lain.

## 3. Aturan bounding box

1. Kotak dibuat rapat mengelilingi seluruh bagian benda yang terlihat, termasuk tutup dan label.
2. Benda yang terpotong tetap dilabeli jika kira-kira 30% atau lebih bagiannya terlihat.
3. Benda yang penyok atau rusak tetap memakai kelasnya.
4. Kardus lembaran maupun kotak sama-sama `cardboard`.
5. Setiap benda target di dalam foto wajib diberi kotak, termasuk jika ada dua benda dalam satu foto.

## 4. Export dari Roboflow

- Preprocessing: Auto-Orient, Resize "Fit within" 640×640.
- Tanpa augmentasi offline (augmentasi dilakukan Ultralytics saat training).
- Format export: YOLO26.

## 5. Pembagian data

- Dataset publik "glass bottle" (Roboflow Universe, CC BY 4.0) memakai split aslinya: 1.294 / 366 / 175 gambar.
- Foto milik tim dibagi per sesi pemotretan, bukan per foto. Sesi baru dimulai jika kelas berganti atau jeda antarfoto lebih dari 90 detik (berdasarkan timestamp pada nama file). Hasilnya 21 sesi; separuh sesi tiap kelas masuk data latih dan sisanya menjadi data uji `test_own`.
- Kode pembagian data ada di `notebooks/train_eval.ipynb`.

## 6. Jumlah anotasi (foto milik tim)

| Kelas | Jumlah kotak |
|---|---|
| `pet_bottle` | 133 |
| `cardboard` | 104 |
| `glass_bottle` | 96 |
| `aluminium_can` | 38 |
| **Total** | **371** |

## 7. Keterbatasan

- Foto background (benda non-target) tidak ikut terekspor karena tidak ditandai sebagai null.
- Kelas kaleng aluminium memiliki data paling sedikit.
- Sebagian foto dikirim lewat WhatsApp sehingga terkompresi.