# Protokol Serial Jetson ↔ Arduino Uno

## Parameter
- Baud rate: **115200**
- Framing: ASCII per baris, diakhiri `\n`
- Checksum: **XOR** dari seluruh karakter sebelum field checksum, ditulis 2 digit hex

## Jetson → Arduino (Command)

```
$CMD,<seq>,<pan_deg>,<tilt_deg>[,<laser>],<CHECKSUM>\n
```

| Field | Tipe | Keterangan |
|---|---|---|
| `seq` | uint | Nomor urut (untuk deteksi paket hilang & latency) |
| `pan_deg` | float | Sudut pan yang diinginkan (derajat) |
| `tilt_deg` | float | Sudut tilt yang diinginkan (derajat) |
| `laser` | int | **Opsional**: `1` = ON, `0` = OFF (KY-008). Bila dihilangkan, state laser dipertahankan |
| `CHECKSUM` | hex | XOR dari `$CMD,<seq>,<pan>,<tilt>[,<laser>]` |

Contoh:
```
$CMD,1,30.00,20.00,1,XX      # laser ON
$CMD,2,30.00,20.00,0,XX      # laser OFF
$CMD,3,30.00,20.00,XX        # format lama, laser tidak diubah
```

## Arduino → Jetson (ACK)

```
$ACK,<seq>,<pan_act>,<tilt_act>,<laser>,<state>,<CHECKSUM>\n
```

| Field | Tipe | Keterangan |
|---|---|---|
| `seq` | uint | Sama dengan command |
| `pan_act` | float | Sudut pan aktual |
| `tilt_act` | float | Sudut tilt aktual |
| `laser` | int | Status laser: `1` = ON, `0` = OFF |
| `state` | int | 0 = normal, 1 = safe/watchdog |
| `CHECKSUM` | hex | XOR dari `$ACK,<seq>,<pan>,<tilt>,<laser>,<state>` |

Contoh:
```
$ACK,1,30.0,20.0,1,0,XX
```

> **Kompatibilitas:** host tetap menerima ACK format lama 6 field
> (`$ACK,<seq>,<pan>,<tilt>,<state>,<CHECKSUM>`) dan menganggap status laser
> tidak diketahui (`None`).

## Perilaku Firmware
- Sudut di-clamp ke batas lunak (`pan` ±80°, `tilt` ±45°).
- Gerakan dibatasi **slew-rate** (maks ±2°/20 ms).
- **Laser KY-008** di pin **D8**: `HIGH` = ON, `LOW` = OFF.
- **Boot**: laser **OFF** (safety).
- **SAFE**: jika tidak ada command valid > **500 ms** (watchdog), servo
  **berhenti di posisi terakhir** dan laser **dimatikan**.
- Perintah valid berikutnya menyalakan kembali laser sesuai field `laser`.
- Checksum pada command tidak divalidasi ketat oleh firmware (untuk
  kesederhanaan), namun tetap dihitung oleh Jetson untuk konsistensi.

## Catatan
- Arduino Uno melakukan **reset otomatis** saat port serial dibuka; Jetson
  menunggu ~2 detik sebelum mengirim command.
- Port default Jetson: `/dev/ttyACM0` (Uno) atau `/dev/ttyUSB0` (CH340).
- Uji cepat: `python3 tools/test_serial.py --pan 0 --tilt 0 --laser on`
  lalu `--laser off`.
