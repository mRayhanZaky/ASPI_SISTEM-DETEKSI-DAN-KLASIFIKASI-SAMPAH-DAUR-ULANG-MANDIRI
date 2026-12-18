/* Pilah Sampah — logika frontend (vanilla JS, tanpa framework/build step).
 *
 * Alur kamera: ambil frame -> kecilkan ke 640 px -> JPEG 0.8 -> POST /predict
 * -> gambar bounding box -> voting 5 frame -> tampilkan rekomendasi.
 * Alur unggah foto: sama, tetapi satu kali dan TANPA voting.
 */
"use strict";

// --- Konfigurasi ----------------------------------------------------------------
const API_URL = "/predict";          // origin sama dengan halaman (disajikan FastAPI)
const SEND_INTERVAL_MS = 400;        // jarak antar-frame yang dikirim
const REQUEST_TIMEOUT_MS = 5000;     // batas tunggu satu request
const MAX_SIDE = 640;                // sisi terpanjang frame yang dikirim (= imgsz model)
const JPEG_QUALITY = 0.8;
const VOTE_WINDOW = 5;               // jumlah frame terakhir yang ikut voting
const VOTE_MIN = 3;                  // kelas harus menang minimal 3 dari 5 frame
const UNCERTAIN_COLOR = "#9e9e9e";   // abu-abu untuk deteksi certain=false
const INK_DARK = "#17211e";
const INK_LIGHT = "#ffffff";

const MSG = {
  idle: "Tekan Mulai kamera atau Unggah foto untuk memulai.",
  starting: "Menyalakan kamera...",
  stabilizing: "Menstabilkan deteksi...",
  processing: "Memproses foto...",
  waiting: "Menunggu server...",
  insecure: "Kamera hanya bisa dipakai lewat HTTPS. Buka halaman ini dengan alamat https://, atau gunakan Unggah foto.",
  unsupported: "Browser ini tidak mendukung akses kamera. Gunakan Chrome atau Safari versi terbaru, atau gunakan Unggah foto.",
  denied: "Izin kamera ditolak. Izinkan akses kamera di pengaturan situs pada browser, lalu tekan Mulai kamera lagi.",
  notFound: "Kamera tidak ditemukan di perangkat ini. Gunakan Unggah foto sebagai gantinya.",
  busy: "Kamera sedang dipakai aplikasi lain. Tutup aplikasi tersebut, lalu tekan Mulai kamera lagi.",
  cameraFailed: "Kamera tidak bisa dinyalakan. Muat ulang halaman, atau gunakan Unggah foto.",
  cameraEnded: "Kamera terputus. Tekan Mulai kamera untuk menyalakannya lagi.",
  network: "Server tidak bisa dihubungi. Pastikan server di laptop menyala dan HP terhubung ke jaringan yang sama.",
  timeout: "Server tidak merespons dalam 5 detik. Periksa koneksi jaringan.",
  badResponse: "Respons server tidak dikenali. Pastikan alamat server sudah benar, lalu coba lagi.",
  apiFallback: "Server tidak bisa memproses gambar ini. Coba lagi dengan foto lain.",
};

// --- Elemen DOM -------------------------------------------------------------------
const $ = (id) => document.getElementById(id);
const els = {
  stage: $("stage"),
  video: $("video"),
  photo: $("photo"),
  overlay: $("overlay"),
  stageEmpty: $("stage-empty"),
  result: $("result"),
  resultTitle: $("result-title"),
  resultSub: $("result-sub"),
  error: $("error"),
  latency: $("latency"),
  btnCamera: $("btn-camera"),
  fileInput: $("file-input"),
};

// --- State ------------------------------------------------------------------------
let stream = null;        // MediaStream kamera yang aktif
let running = false;      // loop kamera sedang berjalan?
let session = 0;          // naik setiap ganti mode; respons dari sesi lama diabaikan
let loopTimer = null;
let inflight = null;      // AbortController request yang sedang berjalan
let votes = [];           // deteksi teratas (atau null) dari 5 frame terakhir
let lastResult = null;    // respons API terakhir, dipakai ulang saat ukuran layar berubah
let lastStateKey = "";
let photoUrl = null;
const frameCanvas = document.createElement("canvas"); // kanvas tersembunyi untuk encode JPEG

// --- Error terstruktur ---------------------------------------------------------------
class AppError extends Error {
  constructor(kind, detail = "") {
    super(kind);
    this.kind = kind;     // "network" | "timeout" | "aborted" | "api" | "badResponse"
    this.detail = detail; // isi field "detail" dari API (untuk kind "api")
  }
}

function explainError(err, mode) {
  switch (err.kind) {
    case "network": return MSG.network;
    case "timeout":
      return MSG.timeout + (mode === "camera" ? " Deteksi dicoba lagi otomatis." : " Lalu unggah ulang fotonya.");
    case "api": return err.detail || MSG.apiFallback;
    default: return MSG.badResponse;
  }
}

// Nama error getUserMedia mengikuti dokumentasi MDN:
// https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia#exceptions
function cameraErrorMessage(err) {
  switch (err && err.name) {
    case "NotAllowedError":
    case "SecurityError":
      return MSG.denied;
    case "NotFoundError":
    case "OverconstrainedError":
      return MSG.notFound;
    case "NotReadableError":
    case "AbortError":
      return MSG.busy;
    default:
      return MSG.cameraFailed;
  }
}

// --- Komunikasi dengan API ------------------------------------------------------------
// Pola timeout dengan AbortController + setTimeout diadaptasi dari dokumentasi MDN:
// https://developer.mozilla.org/en-US/docs/Web/API/AbortController
async function detect(blob, filename) {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, REQUEST_TIMEOUT_MS);
  inflight = controller;

  const form = new FormData();
  form.append("file", blob, filename);
  const started = performance.now();

  try {
    let res;
    try {
      res = await fetch(API_URL, { method: "POST", body: form, signal: controller.signal });
    } catch (e) {
      if (e.name === "AbortError") throw new AppError(timedOut ? "timeout" : "aborted");
      throw new AppError("network"); // server mati / beda jaringan / sertifikat ditolak
    }

    let data = null;
    try {
      data = await res.json();
    } catch (e) {
      if (e.name === "AbortError") throw new AppError(timedOut ? "timeout" : "aborted");
      // body bukan JSON: ditangani di bawah
    }
    const rttMs = performance.now() - started;

    if (!res.ok) {
      const detail = data && typeof data.detail === "string" ? data.detail : "";
      throw new AppError("api", detail);
    }
    if (!data || !Array.isArray(data.detections) || !Array.isArray(data.image_size)) {
      throw new AppError("badResponse");
    }
    return { data, rttMs };
  } finally {
    clearTimeout(timer);
    if (inflight === controller) inflight = null;
  }
}

function abortInflight() {
  if (inflight) inflight.abort();
  inflight = null;
}

// --- Encode gambar ----------------------------------------------------------------------
// Kecilkan sisi terpanjang ke MAX_SIDE (tidak pernah diperbesar), lalu encode JPEG.
function toJpegBlob(source, srcW, srcH) {
  const scale = Math.min(1, MAX_SIDE / Math.max(srcW, srcH));
  frameCanvas.width = Math.round(srcW * scale);
  frameCanvas.height = Math.round(srcH * scale);
  frameCanvas.getContext("2d").drawImage(source, 0, 0, frameCanvas.width, frameCanvas.height);
  return new Promise((resolve) => frameCanvas.toBlob(resolve, "image/jpeg", JPEG_QUALITY));
}

// --- Tampilan area kamera/foto -------------------------------------------------------------
function setStageAspect(w, h) {
  if (w > 0 && h > 0) els.stage.style.setProperty("--ar", (w / h).toFixed(4));
}

function showMedia(which) {
  els.video.hidden = which !== "video";
  els.photo.hidden = which !== "photo";
  els.stageEmpty.hidden = which !== "none";
}

// Kontras WCAG 2.1 (relative luminance & contrast ratio), rumus dari:
// https://www.w3.org/TR/WCAG21/#dfn-relative-luminance
function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

// Pilih teks gelap/terang yang kontrasnya paling tinggi di atas warna latar.
function inkFor(hex) {
  const l = luminance(hex);
  const onLight = 1.05 / (l + 0.05);
  const onDark = (l + 0.05) / (luminance(INK_DARK) + 0.05);
  return onDark >= onLight ? INK_DARK : INK_LIGHT;
}

// --- Gambar bounding box ---------------------------------------------------------------------
function drawOverlay() {
  const canvas = els.overlay;
  const w = els.stage.clientWidth;
  const h = els.stage.clientHeight;
  const dpr = window.devicePixelRatio || 1;
  // Resolusi kanvas mengikuti piksel layar agar garis & teks tajam
  if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) {
    canvas.width = Math.round(w * dpr);
    canvas.height = Math.round(h * dpr);
  }
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, w, h);
  if (!lastResult || !lastResult.detections.length) return;

  // Box dari API dalam piksel gambar yang dikirim -> skalakan ke ukuran tampilan
  const [imgW, imgH] = lastResult.image_size;
  const sx = w / imgW;
  const sy = h / imgH;
  // Gambar dari confidence terendah supaya label deteksi terkuat ada di paling atas
  [...lastResult.detections].reverse().forEach((d) => drawBox(ctx, d, sx, sy, w));
}

function drawBox(ctx, d, sx, sy, canvasW) {
  const color = d.certain ? d.color : UNCERTAIN_COLOR;
  const [x1, y1, x2, y2] = d.box;
  const x = x1 * sx;
  const y = y1 * sy;

  ctx.lineWidth = 3;
  ctx.strokeStyle = color;
  ctx.setLineDash(d.certain ? [] : [8, 6]); // garis putus-putus = belum yakin
  ctx.strokeRect(x, y, (x2 - x1) * sx, (y2 - y1) * sy);
  ctx.setLineDash([]);

  const text = `${d.label} ${Math.round(d.confidence * 100)}%`;
  ctx.font = "600 14px system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif";
  const padX = 6;
  const labelH = 22;
  const labelW = ctx.measureText(text).width + padX * 2;
  const lx = Math.max(0, Math.min(x, canvasW - labelW));
  const ly = y - labelH >= 0 ? y - labelH : y; // mepet atas -> label masuk ke dalam box

  ctx.fillStyle = color;
  ctx.fillRect(lx, ly, labelW, labelH);
  ctx.fillStyle = inkFor(color);
  ctx.textBaseline = "middle";
  ctx.fillText(text, lx + padX, ly + labelH / 2);
}

// --- Panel status -------------------------------------------------------------------------------
// state: { kind: "idle"|"info"|"pending"|"ok"|"uncertain"|"unknown", text?, det? }
function renderState(state) {
  // Jangan sentuh DOM jika isinya sama (hemat & tidak membuat pembaca layar "cerewet")
  const key = state.kind + "|" + (state.det ? state.det.class : state.text);
  if (key === lastStateKey) return;
  lastStateKey = key;

  els.result.className = `result result--${state.kind}`;
  if (state.kind === "ok") {
    const { label, bin, color } = state.det;
    els.result.style.setProperty("--bin", color);
    els.result.style.setProperty("--bin-ink", inkFor(color));
    els.resultTitle.textContent = `✅ ${label}`;
    els.resultSub.textContent = `→ buang ke ${bin}`;
    els.resultSub.hidden = false;
  } else {
    const icon = { uncertain: "🤔 ", unknown: "🔍 " }[state.kind] || "";
    els.resultTitle.textContent = icon + state.text;
    els.resultSub.textContent = "";
    els.resultSub.hidden = true;
  }
}

function showError(text) {
  if (els.error.textContent !== text) els.error.textContent = text;
  els.error.hidden = false;
}

function clearError() {
  els.error.hidden = true;
  els.error.textContent = "";
}

function showLatency(rttMs, inferenceMs) {
  els.latency.textContent =
    `Latensi: ${Math.round(rttMs)} ms (inferensi server ${Math.round(inferenceMs)} ms)`;
  els.latency.hidden = false;
}

// Mode kamera: voting dari 5 frame terakhir sebelum menampilkan rekomendasi.
function votedState(data) {
  // detections sudah terurut dari confidence tertinggi; ambil yang "certain" teratas
  votes.push(data.detections.find((d) => d.certain) || null);
  if (votes.length > VOTE_WINDOW) votes.shift();

  const counts = new Map();
  for (const v of votes) if (v) counts.set(v.class, (counts.get(v.class) || 0) + 1);
  let winner = null;
  let best = 0;
  for (const [cls, n] of counts) if (n > best) { best = n; winner = cls; }

  if (best >= VOTE_MIN) {
    // pakai info (label, bin, warna) dari vote terbaru kelas pemenang
    const det = [...votes].reverse().find((v) => v && v.class === winner);
    return { kind: "ok", det };
  }
  if (data.status !== "ok") return { kind: data.status, text: data.message };
  return { kind: "pending", text: MSG.stabilizing };
}

// Mode unggah foto: langsung dari satu respons, TANPA voting.
function directState(data) {
  const det = data.detections.find((d) => d.certain);
  if (data.status === "ok" && det) return { kind: "ok", det };
  return { kind: data.status === "uncertain" ? "uncertain" : "unknown", text: data.message };
}

function showResult(data, rttMs, useVoting) {
  lastResult = data;
  drawOverlay();
  showLatency(rttMs, data.inference_ms);
  renderState(useVoting ? votedState(data) : directState(data));
}

// --- Kamera -------------------------------------------------------------------------------------
async function startCamera() {
  clearError();
  // getUserMedia hanya ada di "secure context" (HTTPS atau localhost)
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showError(window.isSecureContext ? MSG.unsupported : MSG.insecure);
    return;
  }

  const mySession = ++session;
  abortInflight();
  els.btnCamera.disabled = true;
  renderState({ kind: "info", text: MSG.starting });

  let newStream;
  try {
    newStream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      // "ideal" = pakai kamera belakang bila ada; laptop tanpa kamera belakang tetap jalan
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
    });
  } catch (err) {
    els.btnCamera.disabled = false;
    if (mySession === session) {
      showError(cameraErrorMessage(err));
      renderState({ kind: "idle", text: MSG.idle });
    }
    return;
  }

  if (mySession !== session) { // pengguna beralih ke unggah foto saat menunggu izin
    newStream.getTracks().forEach((t) => t.stop());
    els.btnCamera.disabled = false;
    return;
  }

  stream = newStream;
  els.video.srcObject = stream;
  await els.video.play().catch(() => {});
  if (!els.video.videoWidth) {
    await new Promise((resolve) => els.video.addEventListener("loadedmetadata", resolve, { once: true }));
  }
  setStageAspect(els.video.videoWidth, els.video.videoHeight);
  showMedia("video");
  stream.getVideoTracks()[0].addEventListener("ended", onCameraEnded);

  running = true;
  votes = [];
  lastResult = null;
  drawOverlay();
  els.btnCamera.disabled = false;
  els.btnCamera.textContent = "Berhenti";
  els.btnCamera.classList.add("is-running");
  renderState({ kind: "pending", text: MSG.stabilizing });
  cameraLoop(mySession);
}

function stopCamera() {
  session++;
  running = false;
  clearTimeout(loopTimer);
  abortInflight();
  if (stream) {
    stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
  els.video.srcObject = null;
  votes = [];
  lastResult = null;
  drawOverlay();
  showMedia("none");
  els.latency.hidden = true;
  els.btnCamera.textContent = "Mulai kamera";
  els.btnCamera.classList.remove("is-running");
  renderState({ kind: "idle", text: MSG.idle });
}

function onCameraEnded() {
  if (!running) return;
  stopCamera();
  showError(MSG.cameraEnded);
}

async function captureFrame() {
  const v = els.video;
  if (v.readyState < 2 || !v.videoWidth) return null; // frame belum siap
  return toJpegBlob(v, v.videoWidth, v.videoHeight);
}

// Loop berurutan: frame berikutnya baru dikirim SETELAH respons sebelumnya selesai,
// lalu menunggu sisa waktu agar jaraknya ~400 ms. Jadi tidak pernah ada request bertumpuk.
async function cameraLoop(mySession) {
  if (mySession !== session) return;
  const started = performance.now();

  try {
    const blob = await captureFrame();
    if (blob) {
      const { data, rttMs } = await detect(blob, "frame.jpg");
      if (mySession !== session) return;
      clearError();
      showResult(data, rttMs, true);
    }
  } catch (err) {
    if (mySession !== session || err.kind === "aborted") return;
    // Hasil lama tidak lagi valid: hapus box & riwayat voting, tampilkan error
    votes = [];
    lastResult = null;
    drawOverlay();
    renderState({ kind: "pending", text: MSG.waiting });
    showError(explainError(err, "camera"));
  }

  if (mySession !== session) return;
  const wait = Math.max(0, SEND_INTERVAL_MS - (performance.now() - started));
  loopTimer = setTimeout(() => cameraLoop(mySession), wait);
}

// Rotasi HP mengubah ukuran video -> sesuaikan rasio area tampilan
els.video.addEventListener("resize", () => {
  setStageAspect(els.video.videoWidth, els.video.videoHeight);
});

// --- Unggah foto -----------------------------------------------------------------------------------
async function showPhoto(file) {
  if (photoUrl) URL.revokeObjectURL(photoUrl);
  photoUrl = URL.createObjectURL(file);
  els.photo.src = photoUrl;
  try {
    await els.photo.decode(); // gagal jika browser tidak bisa membaca file sebagai gambar
    setStageAspect(els.photo.naturalWidth, els.photo.naturalHeight);
    showMedia("photo");
    return true;
  } catch {
    showMedia("none");
    return false;
  }
}

async function handleUpload(file) {
  if (!file) return;
  if (running) stopCamera();
  const mySession = ++session;
  abortInflight();
  clearError();
  lastResult = null;
  drawOverlay();
  els.latency.hidden = true;
  renderState({ kind: "info", text: MSG.processing });

  const decoded = await showPhoto(file);
  if (mySession !== session) return;

  // Jika browser bisa membaca fotonya, kecilkan dulu ke 640 px (lebih cepat dikirim,
  // dan foto HP > 5 MB tetap bisa dipakai). Jika tidak bisa, kirim file asli
  // apa adanya agar server yang memvalidasi dan memberi pesan error yang jelas.
  let body = file;
  let name = file.name || "foto";
  if (decoded) {
    const blob = await toJpegBlob(els.photo, els.photo.naturalWidth, els.photo.naturalHeight);
    if (blob) { body = blob; name = "foto.jpg"; }
  }

  try {
    const { data, rttMs } = await detect(body, name);
    if (mySession !== session) return;
    showResult(data, rttMs, false);
  } catch (err) {
    if (mySession !== session || err.kind === "aborted") return;
    showError(explainError(err, "upload"));
    renderState({ kind: "idle", text: MSG.idle });
  }
}

// --- Event ---------------------------------------------------------------------------------------
els.btnCamera.addEventListener("click", () => (running ? stopCamera() : startCamera()));

els.fileInput.addEventListener("change", (e) => {
  const file = e.target.files && e.target.files[0];
  e.target.value = ""; // reset agar memilih file yang sama lagi tetap memicu "change"
  handleUpload(file);
});

// Gambar ulang box saat ukuran area berubah (rotasi layar, resize jendela)
new ResizeObserver(() => drawOverlay()).observe(els.stage);
