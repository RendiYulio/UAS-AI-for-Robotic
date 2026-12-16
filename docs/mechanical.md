# Konfigurasi Mekanik

## Susunan

```
                 [ Laser KY-008 ]  (ditempel di horn servo tilt)
                          │
                    ┌─────▼─────┐
                    │ Servo TILT│  (sumbu horizontal → gerak atas/bawah)
                    └─────┬─────┘
                    ┌─────▼─────┐
                    │ Servo PAN │  (sumbu vertikal → gerak kiri/kanan)
                    └─────┬─────┘
                    ┌─────▼─────┐
                    │   Base    │
                    └───────────┘

 [ Stereo camera ]  — dipasang tetap (tidak ikut pan-tilt)
```

## Prinsip

- **Pan servo** di basis, sumbu putar **vertikal** → gerak horizontal.
- **Tilt servo** dipasang di atas pan, sumbu putar **horizontal** → gerak vertikal.
- **Laser KY-008** ditempel di horn/ujung servo tilt sehingga ikut berputar
  saat tilt. Kabel sinyal (`S`) diarahkan ke **D8**, `–` ke GND, pin tengah NC
  (lihat `docs/wiring.md`). Laser ON/OFF dikontrol firmware.
- **Kamera stereo tetap di basis** agar depth stabil dan spot laser dapat
  diamati untuk feedback.

## Parameter Penting (`config/system_config.yaml`)

| Parameter | Nilai default | Keterangan |
|---|---|---|
| `pan_min_deg` / `pan_max_deg` | -80 / 80 | Batas lunak (MG995 180°) |
| `tilt_min_deg` / `tilt_max_deg` | -45 / 45 | Batas lunak |
| `pivot_offset` | `[0, -5, 3]` cm | Offset pivot pointer terhadap pusat kamera (X kanan, Y bawah, Z depan) |
| `pan_zero_offset` / `tilt_zero_offset` | 0 | Koreksi zero servo |

## Langkah Kalibrasi Offset Pivot
1. Ukur jarak fisik pusat kamera ke sumbu putar pan/tilt.
2. Isi `pivot_offset` (cm) di `system_config.yaml`.
3. Arahkan pointer ke target acuan pada beberapa posisi; bila spot sistematis
   bergeser, sesuaikan `pan_zero_offset`/`tilt_zero_offset` atau gunakan
   `src/calibration/pointer_transform.py`.
4. Aktifkan `spot_feedback` untuk mengoreksi sisa error secara otomatis.

## Catatan Keselamatan Mekanik
- Pastikan kabel tidak tertekuk/terjepit saat pan-tilt bergerak.
- Gunakan soft-limit (±80°/±45°) agar servo tidak menabrak batas mekanik.
- Slew-rate di firmware membatasi kecepatan agar gerakan halus dan aman.
- **Laser KY-008 Class 3R (5 mW):** jangan arahkan ke mata/orang; pastikan area
  gerak pan-tilt bebas dari orang saat laser aktif.
