# Wiring & Diagram Rangkaian Sistem

## Komponen
- NVIDIA Jetson Nano
- Arduino Uno
- 2× Servo MG995 (Pan & Tilt)
- Modul Laser KY-008 (5V, 650nm, 5mW)
- Kabel Jumper

---

## Diagram Rangkaian & Sambungan Fisik

```
                   ┌────────────────────────────────────────┐
                   │              NVIDIA Jetson Nano        │
                   │                                        │
                   │   5V Pin ────────┐                     │
                   │   GND Pin ───────┼──────┐              │
                   └──────────────────┼──────┼──────────────┘
                                      │      │
                                      │      │  (Daya Laser)
                                      ▼      ▼
                              ┌──────────────┴──────────────┐
                              │      Modul Laser KY-008     │
                              │        (+) ──► Jetson 5V    │
                              │        (-) ──► Jetson GND   │
                              │        (S) ──► Arduino D8   │
                              └─────────────────────────────┘

                   ┌────────────────────────────────────────┐
                   │               Arduino Uno              │
                   │                                        │
                   │   5V  ──────────────────────┐          │
                   │   GND ──────────────────────┼─────┐    │
                   │   Pin 8  ◄── Laser Signal (S)       │    │
                   │   Pin 9  ◄── Servo PAN (PWM)        │    │
                   │   Pin 10 ◄── Servo TILT (PWM)       │    │
                   │   USB ──────► Jetson Nano USB       │    │
                   └────────────────────────────────────────┘
                                      │      │
                                      │      │  (Daya Servo)
                                      ▼      ▼
                              ┌──────────────┴──────────────┐
                              │    2× Servo MG995           │
                              │    (Pan & Tilt)             │
                              │    VCC(+) ──► Arduino 5V    │
                              │    GND(-) ──► Arduino GND   │
                              └─────────────────────────────┘
```

---

## Detail Pinout / Sambungan Rangkaian

| Komponen | Pin / Kabel | Terhubung ke | Keterangan |
|---|---|---|---|
| **Modul Laser (KY-008)** | Plus (`+` / VCC) | **Jetson Nano (Pin 5V)** | Sumber daya laser |
| | Ground (`-` / GND) | **Jetson Nano (Pin GND)** | Ground laser |
| | Signal (`S`) | **Arduino Uno (Pin D8)** | Kontrol ON/OFF laser |
| **Servo Pan (MG995)** | VCC (Merah) | **Arduino Uno (Pin 5V)** | Sumber daya servo pan |
| | GND (Coklat/Hitam) | **Arduino Uno (Pin GND)** | Ground servo pan |
| | PWM (Oranye) | **Arduino Uno (Pin D9)** | Sinyal PWM pan |
| **Servo Tilt (MG995)** | VCC (Merah) | **Arduino Uno (Pin 5V)** | Sumber daya servo tilt |
| | GND (Coklat/Hitam) | **Arduino Uno (Pin GND)** | Ground servo tilt |
| | PWM (Oranye) | **Arduino Uno (Pin D10)** | Sinyal PWM tilt |
| **Arduino Uno** | Port USB | **Jetson Nano (Port USB)** | Komunikasi Serial (Data & Perintah) |

---

## Catatan Perangkat Keras
1. **Daya Servo**: Servo MG995 mendapatkan suplai daya 5V langsung dari pin 5V Arduino Uno sesuai konfigurasi demo.
2. **Daya Laser**: Modul laser KY-008 disuplai daya 5V langsung dari pin 5V Jetson Nano dengan ground ke pin GND Jetson Nano.
3. **Kontrol Sinyal**: Arduino Uno bertugas menerima perintah dari Jetson Nano via Serial USB, lalu mengontrol posisi PWM servo (Pin 9 & 10) serta status sakelar laser (Pin 8).
