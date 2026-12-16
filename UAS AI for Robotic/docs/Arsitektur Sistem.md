# Arsitektur Sistem

```
┌──────────────────────────── Jetson Nano ────────────────────────────┐
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌──────────────┐   ┌───────────────┐  │
│  │  Stereo  │──►│ Rectify  │──►│  Deteksi 3   │──►│ Target        │  │
│  │  Camera  │   │ (calib)  │   │  warna (HSV) │   │ Selector      │  │
│  └──────────┘   └────┬─────┘   └──────────────┘   └──────┬────────┘  │
│                      │                                    │           │
│                      ▼                                    ▼           │
│               ┌──────────────┐                    ┌───────────────┐   │
│               │ Disparity    │                    │ Depth / 3D    │   │
│               │ (SGBM)       │───────────────────►│ (ROI target)  │   │
│               └──────────────┘                    └──────┬────────┘   │
│                                                          ▼           │
│                     ┌──────────────┐            ┌───────────────┐    │
│                     │ Spot         │◄───────────│ Transform →   │    │
│                     │ Feedback     │            │ θpan, θtilt   │    │
│                     └──────┬───────┘            └──────┬────────┘    │
│                            │                           │             │
│                     ┌──────▼───────────────────────────▼────────┐    │
│                     │        State Machine + Serial Link         │    │
│                     └──────────────────┬─────────────────────────┘    │
└────────────────────────────────────────┼──────────────────────────────┘
                                         │ USB Serial (115200)
                                         ▼
                     ┌──────────────────────────────────────┐
                     │            Arduino Uno               │
                     │  limit ±80/±45 + slew-rate + PWM     │
                     │  watchdog + laser KY-008 (D8) + ACK  │
                     └───────────────┬──────────────────────┘
                                     │
                     ┌───────────────┴──────────────┐
                     ▼                              ▼
               ┌──────────┐                   ┌──────────┐
               │ Servo PAN│                   │ Servo TILT│
               └──────────┘                   └────┬─────┘
                                                   │
                                             ┌─────▼──────┐
                                             │ Laser      │
                                             │ KY-008 (D8)│
                                             │ ON/OFF     │
                                             └────────────┘
```

## Pembagian Tanggung Jawab

| Subsistem | Lokasi | Penanggung jawab |
|---|---|---|
| Vision, depth, 3D, sudut, feedback | Jetson (Python) | Tim CV/Stereo |
| PWM servo, limit, slew, watchdog | Arduino (C++) | Tim Kontrol |
| Pemilihan target & GUI | Jetson (Python) | Tim UI |

## State Machine

```
IDLE ──(warna dipilih + target terdeteksi)──► TRACKING
TRACKING ──(depth valid)──► POINTING ──(spot dalam deadband)──► LOCK
   │                            │
   └──(target hilang/invalid)───┴──► SAFE  (servo hold + laser OFF)
SAFE ──(target kembali terdeteksi)──► TRACKING
```
