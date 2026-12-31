# ESP32-S3 boards: sizes and pins

Made by `src/amh5/schematics.py` from `ESP32_BOARDS` and `ESP32_TRAY` in `config.py`. Do not edit by hand. The 3D page builds each board and its tray from the same values.

Sizes are in millimetres, with the antenna at the top. A plain figure is printed by the maker. “Read off” means taken from the geometry of the maker's drawing. “Assumed” means that the maker does not say.
**None of these boards has been measured here: measure yours before you print its tray.**

## Which board

- **Default: YD-ESP32-S3** (VCC-GND Studio). Two USB-C sockets, as the plan asked for.
- **ESP32-S3-DevKitC-1** (Espressif). The original, and the best documented. Its sockets are Micro-B.
- **ESP32-S3-DEV-KIT-N16R8** (Waveshare). One USB-C socket, so the cable cannot go into the wrong one. A hub chip on the board splits it, and Windows shows two COM ports.
- Many shops sell boards named “DevKitC-1” with two USB-C sockets. They are clones, and their sizes differ. Compare the rows and the length with this table first.

## Compared

| | YD-ESP32-S3 | ESP32-S3-DevKitC-1 | ESP32-S3-DEV-KIT |
| --- | --- | --- | --- |
| Maker | VCC-GND Studio | Espressif | Waveshare |
| Board, long × wide | 57.15 × 27.94 | 62.74 × 25.40 | 63.30 × 25.40 |
| Board, thick | 1.6 (assumed) | 1.6 (assumed) | 1.6 |
| Corner radius | 0 (assumed) | 0.5 (read off) | 1 |
| Antenna past the board's end | 6.24 | 6.30 (read off) | none: level with it |
| Overall, socket to antenna | 63.4 | 69.9 | 63.8 |
| Between the header rows | 25.40 | 22.86 | 22.86 |
| Pin 1 to the antenna end | 1.91 | 1.40 | 4.91 |
| Pin 22 to the USB end | 1.91 | 8.00 | 5.05 |
| Sockets | 2 × USB-C | 2 × Micro-B | 1 × USB-C |
| Socket for the laptop | USB, left, 5.97 from the middle (read off) | USB, right, 6.70 from the middle (read off) | USB, middle |
| Socket, wide × deep × high | 8.7 × 8.1 × 3.2 (read off), height assumed | 7.4 × 6.7 × 2.8 (read off), height assumed | 9.2 × 7.7 × 3.1 (read off) |
| Socket past the board's end | 0 | 0.9 (read off) | 0.5 (read off) |
| Mounting holes | none | none | four, Ø 2, 1.8 from both edges |
| Light | GPIO 48 | GPIO 38 | GPIO 38 |
| Regulator | CJ6107A33GW | SGM2212-3.3 | SGM2212-3.3 or AMS1117 |
| USB-to-UART chip | CH343P | CP2102N | CH343P, behind a CH334F hub |
| 5V pin | Takes 5 V in only. Bridging the IN-OUT pads on the board lets 5 V out as well. | Joined to the board's 5 V rail, so it feeds 5 V out whenever USB is plugged in. | Joined to the board's 5 V rail, so it feeds 5 V out whenever USB is plugged in. |
| Free breadboard hole | beside J1 only | beside every pin | beside every pin |
| Its tray, long × wide | 93.95 × 34 | 99.54 × 34 | 100.10 × 34 |

## Pins

All three makers use the same order on both headers, so the wiring never changes. Pin 1 is at the antenna.

| Pin | Name | Used for |
| --- | --- | --- |
| J1-1 | 3V3 | 3V3, hub |
| J1-2 | 3V3 | 3V3, Path C |
| J1-4 | GPIO 4 | Piezo, Path C |
| J1-5 | GPIO 5 | SYNC button |
| J1-6 | GPIO 6 | MARK button |
| J1-7 | GPIO 7 | Light |
| J1-8 | GPIO 15 | Sync pulse |
| J1-16 | GPIO 10 | CS |
| J1-17 | GPIO 11 | MOSI |
| J1-18 | GPIO 12 | SCK |
| J1-19 | GPIO 13 | MISO |
| J1-22 | GND | GND, hub |
| J3-1 | GND | GND, Path C |
| J3-21 | GND | GND, sync |
| J3-22 | GND | GND, pod |

- **J1-21 is 5 V on every board, right beside GND.** Cap it before you wire anything. On the DevKitC-1 and the Waveshare it carries 5 V whenever USB is plugged in. On the YD-ESP32-S3 it is an input behind a diode, unless its IN-OUT pads are bridged. Treat it as live on all of them.
- The YD board also has pads marked USB-OTG on its back. Leave them open: bridged, they send 5 V back to the laptop.
- GPIO 35 to 37 are on the headers, but the module's own memory uses them. Leave them open.
- **The socket for the laptop is on the left of the YD board and on the right of the DevKitC-1.** Read the print.

## On a breadboard

The outer columns of a breadboard are 27.94 apart. Rows 22.86 apart leave a free column on both sides. Rows 25.40 apart (YD-ESP32-S3) leave one on one side only.

- Put J1 in column i. Column j beside it stays free, and most wires go there.
- J3 then stands in column a. Only its three ground pins are used. Before the board goes in, lay flat jumpers under it: from J3-21 to four rows past it, from J3-22 to two rows past it (both towards the USB end), and from J3-1 to two rows past it (towards the antenna, for Path C only). The wires go into those rows.

## The antenna

Espressif asks for 15 mm of free space round it. The rig sends everything over USB and needs no radio, so this is good practice here, not a condition. The tray has only plastic near it: two corner stops that end below the antenna, and no hook. The wires to pins 1 and 2 cannot keep that distance on any board.

## YD-ESP32-S3

![YD-ESP32-S3: sizes and pins](../schematics/esp32-yd.svg)

![The tray for the YD-ESP32-S3](../schematics/esp32-tray-yd.svg)

Maker's files: https://github.com/vcc-gnd/YD-ESP32-S3

## ESP32-S3-DevKitC-1

![ESP32-S3-DevKitC-1: sizes and pins](../schematics/esp32-devkitc.svg)

![The tray for the ESP32-S3-DevKitC-1](../schematics/esp32-tray-devkitc.svg)

Maker's files: https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide_v1.1.html

## ESP32-S3-DEV-KIT

![ESP32-S3-DEV-KIT: sizes and pins](../schematics/esp32-waveshare.svg)

![The tray for the ESP32-S3-DEV-KIT](../schematics/esp32-tray-waveshare.svg)

Maker's files: https://www.waveshare.com/wiki/ESP32-S3-DEV-KIT-N8R8-M
