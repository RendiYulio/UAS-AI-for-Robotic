# UAS AI for Robotics — Stereo Vision Pan-Tilt Target Pointer (Kelompok 3)

| Nama/NIM | Tugas/peran | Persentase |
|---|---|---|
| Raihan Ilham Ramadhan - 2023071075 | Ketua: integrasi, state machine, config, repo | 20% |
| Rendi Yulio Pramudita - 2023071047 | Computer Vision: deteksi warna, selector, HSV | 20% |
| Rizky Kamil Ajie - 2023071051 | Stereo: capture, kalibrasi, depth/3D | 20% |
| Ferdinan Indra Fata - 2023071059 | Kontrol: firmware Arduino, serial, transform, spot feedback | 20% |
| Fadil Muhamad Prasetya - 2023071068 | UI, logging, pengujian, dokumentasi, video | 20% |
| Total |  | 100% | 

## 1. Ringkasan & Tujuan

- Mendeteksi dan mengenali **3 target warna** (Biru, Kuning, Pink) secara real-time.
- Menghitung **disparity** dan mengestimasi posisi target dalam **koordinat 3D (X, Y, Z)**
  relatif terhadap kamera menggunakan **stereo vision**.
- Mengubah koordinat 3D menjadi **sudut pan (horizontal)** dan **tilt (vertikal)**,
  dengan memperhitungkan offset posisi kamera terhadap pivot pointer.
- Menggerakkan mekanisme **pan-tilt** otomatis menuju target dan mengoreksi
  arah dengan **closed-loop laser spot feedback**.
- Masuk kondisi **SAFE** (servo berhenti + laser OFF) bila target tidak
  terdeteksi atau depth tidak valid.

---

## 2. Spesifikasi Hardware

| Komponen | Spesifikasi |
|---|---|
| Komputer | NVIDIA Jetson Nano Developer Kit (JetPack 4.6, Ubuntu 18.04) |
| Kamera | Binocular stereo camera (USB, side-by-side) |
| Mikrokontroler | Arduino Uno |
| Aktuator | 2× servo **MG995** (metal gear) |
| Pointer | Modul laser **KY-008** (5 V, 650 nm, 5 mW, Class 3R) — dikontrol Arduino |
| Driver | Breadboard, tanpa solder |
| Daya servo | Adaptor 5–6V ≥3A terpisah + kapasitor 1000µF |

## 3. Spesifikasi Software

| Komponen | Versi |
|---|---|
| Python | 3.6+ (bawaan JetPack) |
| OpenCV | bawaan JetPack (jangan `pip install opencv-python`) |
| NumPy, PyYAML, pyserial, pandas, matplotlib | lihat `requirements.txt` |
| Arduino IDE | untuk meng-upload firmware Arduino Uno di laptop/PC |

---

## 4. Cara Kerja Sistem

```
Stereo Camera
   │
   ▼
Rectification (parameter kalibrasi stereo)
   │
   ▼
Target Detection (HSV Biru/Kuning/Pink) ──► User memilih warna (1/2/3)
   │
   ▼
Disparity (SGBM) + Depth Estimation (ROI target)
   │
   ▼
3D Localisation (X, Y, Z)
   │
   ▼
Coordinate Transform (kamera → pivot pointer) → θpan, θtilt
   │
   ▼
Arduino Uno (limit sudut + slew-rate + PWM) ──► Servo Pan/Tilt
   │
   ▼
Laser Spot Feedback (koreksi residual) → LOCK
   │
   └─ Target hilang / depth invalid / watchdog → SAFE (servo hold + laser OFF)
```

**Kontrol laser:** modul **KY-008** di pin **D8**. Laser **ON hanya saat
POINTING/LOCK**, dan **OFF saat SAFE**, saat boot, serta saat program keluar.
Tombol `L` berfungsi sebagai *master switch* untuk memaksa laser OFF/ON.

**Pemilihan warna:** semua warna dideteksi setiap frame, lalu pengguna memilih
warna tujuan dengan tombol `1` (Biru), `2` (Kuning), `3` (Pink). Target yang
dipilih dilacak dengan nearest-neighbour + hysteresis.

---

## 5. Wiring

Lihat detail di [`docs/wiring.md`](docs/wiring.md). Ringkasan:

| Sinyal | Arduino Uno |
|---|---|
| Servo PAN (signal) | Pin 9 |
| Servo TILT (signal) | Pin 10 |
| Laser KY-008 (S) | Pin 8 |
| Laser KY-008 (–) | GND |
| GND Arduino | Common GND dengan catu servo |
| USB | ke Jetson Nano |

- Servo VCC ke **catu 5–6V terpisah**, GND servo ke GND bersama.
- Laser KY-008: `S → D8`, `– → GND`, **pin tengah dibiarkan NC** (hubungkan 5 V
  hanya bila laser tidak menyala). `S = HIGH` → laser ON.
- **Jangan** memberi daya servo dari pin 5V Arduino/Jetson.
- Modul KY-008 menarik ~30–40 mA; untuk pemakaian ON lama disarankan transistor
  NPN (lihat `docs/wiring.md`).

---

## 6. Instalasi

```bash
# 1. Clone repositori
git clone <URL_REPO_ANDA>
cd UAS_Robot_New

# 2. (Opsional) virtualenv
python3 -m venv venv
source venv/bin/activate

# 3. Dependensi Python
# CATATAN: JANGAN pip install opencv-python di Jetson (sudah ada dari JetPack)
pip install -r requirements.txt
```

### Izin akses port serial (wajib)

Arduino Uno (chip CH340) muncul sebagai `/dev/ttyUSB0`, yang dimiliki grup
`dialout`. Tambahkan user ke grup tersebut lalu login ulang:

```bash
sudo usermod -aG dialout $USER
# logout / login (atau reboot) agar berlaku
```

Cek port: `ls -l /dev/ttyUSB*` (atau `/dev/ttyACM*` untuk board asli).
Program juga melakukan auto-deteksi port bila port di config tidak ditemukan.

### Upload firmware Arduino

1. Buka `firmware/arduino_pan_tilt/arduino_pan_tilt.ino` di Arduino IDE (di laptop/PC).
2. Board: **Arduino Uno**, Port sesuai perangkat.
3. Upload. Uji lewat Serial Monitor (115200 baud):
   ```
   $CMD,1,30,20,0
   ```

### Kalibrasi stereo camera

```bash
# 1. Ambil gambar papan catur (SPACE simpan, Q keluar)
#    --full-res menyimpan di resolusi sensor (lebih akurat)
python3 tools/capture_calib_images.py --out data/calibration_images --full-res

# 2. Hitung parameter kalibrasi
python3 -m src.calibration.stereo_calibrate \
    --images-dir data/calibration_images \
    --cols 9 --rows 6 --square-size 2.5 \
    --output config/stereo_calibration.yaml
```

### Menjalankan program utama

```bash
# Dengan hardware Arduino
python3 -m src.main

# Tanpa hardware (uji vision di laptop)
python3 -m src.main --no-serial

# Simpan log pengukuran ke CSV
python3 -m src.main --log data/test_results/run.csv
```

**Tombol:** `1`=Biru `2`=Kuning `3`=Pink `C`=bersihkan pilihan `L`=laser ON/OFF `Q`=keluar.

### Catatan Jetson (sudah otomatis di kode)
- **OpenBLAS**: kode menyetel `OPENBLAS_CORETYPE=ARMV8` agar numpy tidak
  crash `Illegal instruction`. Tidak perlu set manual.
- **Kamera CSI IMX219**: `cv2` di Jetson tidak punya GStreamer, sehingga
  `StereoCamera` memakai backend `nvarguscamerasrc` (mode `dual`, `backend: gst`).
  Sensor di-capture 1920×1080 lalu di-*downscale* ke 640×360 untuk processing.

---

## 7. Struktur Repositori

```
UAS_Robot_New/
├── firmware/arduino_pan_tilt/   # firmware Arduino Uno
├── config/                      # konfigurasi sistem, target, kalibrasi
├── src/
│   ├── main.py                  # entry point + state machine
│   ├── camera/                  # capture + rectification
│   ├── calibration/             # kalibrasi stereo & pointer
│   ├── detection/               # deteksi warna, selector, monocular
│   ├── depth/                   # disparity + depth + 3D
│   ├── geometry/                # transform 3D → pan/tilt
│   ├── control/                 # serial link, pan/tilt, spot feedback
│   ├── ui/                      # display + logger
│   └── utils/                   # config loader
├── tools/                       # capture kalibrasi, protokol uji, analisis
├── tests/                       # unit test
├── docs/                        # arsitektur, wiring, mekanik, protokol
├── data/                        # gambar kalibrasi & hasil uji
└── media/                       # screenshot & video demo
```

---

## 8. Pengujian

Mengikuti instruksi UAS:

- 3 target × jarak **30/60/100 cm** × posisi **kiri/tengah/kanan** × **2 ketinggian**
  × **5 percobaan**.
- Ukur **error jarak**, **pointing error (cm)**, **waktu respons**, dan **success rate**.
- Uji perpindahan target dan kondisi target hilang (masuk SAFE).
- Bandingkan **monocular vs stereo**.

Alat bantu:

```bash
# Panduan pengukuran manual -> CSV
python3 tools/run_test_protocol.py --out data/test_results/manual_test.csv

# Analisis + grafik
python3 tools/analyze_results.py --input data/test_results/manual_test.csv \
    --out data/test_results/analysis
```

---

## 9. Catatan & Batasan (Known Limitation)

- **Laser KY-008 dikontrol software** (pin D8). Laser **OFF saat SAFE**, boot,
  dan saat program keluar; sehingga kriteria "menonaktifkan pointer" terpenuhi.
  Wiring sederhana membuat arus laser (~30–40 mA) melewati pin Arduino; untuk
  pemakaian ON sangat lama, gunakan transistor NPN seperti di `docs/wiring.md`.
- **Keselamatan:** KY-008 adalah **Class 3R** (5 mW, 650 nm). Jangan arahkan ke
  mata/orang; gunakan kacamata pelindung bila perlu dan batasi area gerak.
- Warna **Pink** memiliki saturasi rendah sehingga rentang HSV perlu
  dikalibrasi ulang di lokasi pengujian.
- Jarak 30 cm harus berada dalam rentang valid stereo; sesuaikan
  `depth.min_depth_cm` / baseline kamera bila perlu.

---
