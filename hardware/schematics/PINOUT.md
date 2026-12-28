# AMH5 Pinouts & Circuit Reference

Authoritative wiring for the three sensor paths. Mirrors `src/amh5/config.py` and
`firmware/esp32s3-mems-streamer/include/amh5_pins.h`. Rendered diagrams are in
[`../reference/`](../reference/).

> **SAFETY:** 3.3 V logic ONLY for the MEMS breakout and ESP32-S3. Avoid PSRAM
> pins (GPIO 35–37) and strapping pins (0, 3, 45, 46).

## Path A — ESP32-S3 → 3-axis MEMS (SPI2)

```text
ESP32-S3            Wire       MEMS breakout (LIS3DH / ADXL345)
--------            ----       --------------------------------
3V3        ───────  red    ──► 3V3 / VIN     (3.3 V ONLY — never 5 V)
GND        ───────  black  ──► GND
GPIO 12    ───────  orange ──► SCL / SCK      (SPI clock)
GPIO 11    ───────  blue   ──► SDA / SDI      (MOSI)
GPIO 13    ───────  green  ──◄ SDO / SA0      (MISO)
GPIO 10    ───────  purple ──► CS / NCS       (chip select, LOW for SPI)
                               INT1 / INT2    (N/C — leave floating)
```

- Bus: default **SPI2**. Wires: 28–30 AWG slack silicone, ~15 cm.
- **LIS3DH:** 1.344 kHz ODR, 12-bit High-Resolution (1–2 mg/LSB). Do **not** use
  the 5.376 kHz 8-bit Low-Power mode.
- **ADXL345:** 3.2 kHz ODR, Full-Resolution (10–13 bit, 3.9 mg/LSB).
- **MPU-6500:** up to 4 kHz via SPI with `ACCEL_FCHOICE_B = 1`.
- Host link: native **USB-CDC** over USB-C to the laptop.

## Path B — passive piezo → 3.5 mm TRS (48 kHz)

```text
Piezo(+) red ─┬─[ 1 MΩ ]─┬─[ 1 µF film ]── TIP   (signal)
              │          │
Piezo(−) blk ─┴──────────┴──────────────── SLEEVE (ground)
                                           RING  (N/C — do not short)
                            │
                            └► USB sound card dongle (~2.2 kΩ mic in) ─► laptop
```

- The **1 µF non-polarised** series capacitor blocks the 2.5–4.5 V electret mic
  bias present on cheap USB sound cards.
- Role: 48 kHz transient / onset contact microphone.

## Path C — optional piezo → ESP32-S3 ADC1 (GPIO 4)

```text
          3V3                 3V3
           │                   │
         [ R2 1 MΩ ]        [ D1 1N5819 ]
           │  (node A)         │  (node B)
Piezo ─┬───┼───[ R4 10 kΩ ]────┼──────────► ESP32-S3 GPIO 4 (ADC1)
       │   │                   │
    [ R1 1 MΩ ]  [ R3 1 MΩ ] [ D2 1N5819 ]
       │   │                   │
      GND GND                 GND
```

- R2/R3 form a **1.65 V** midpoint bias (~19 Hz high-pass cutoff — **not** the
  100 kΩ variant, which raises the cutoff and loses low-frequency haptics).
- R4 (10 kΩ) is series pin protection.
- D1/D2 (dual **1N5819** Schottky) clamp spikes to −0.3…+3.6 V — preferred over a
  leaky 3.3 V Zener. Piezos can emit 20–50 V spikes if tapped/dropped.

## Audio isolation (rule 1)

Mute the phone's bottom loudspeaker with a wired **Lightning-to-3.5 mm adapter**
(or Bluetooth headphones) to prevent acoustic bleed into the contact mic. Confirm
with a Haptics-OFF isolation take.
