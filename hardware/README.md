# AMH5 Hardware

Notes, bill of materials, schematics and CAD placeholders for the Project AMH5
dual-sensor capture rig. The authoritative electrical/physics constants live in
`src/amh5/config.py`; the narrative spec is in [`../CLAUDE.md`](../CLAUDE.md).

## Contents

- [`bom/`](bom/) — bill of materials ([`bom/BOM.md`](bom/BOM.md)).
- [`schematics/`](schematics/) — pinouts and circuit references
  ([`schematics/PINOUT.md`](schematics/PINOUT.md)).
- [`BENCH_CHECKS.md`](BENCH_CHECKS.md) — the measurements and gates to pass, and
  the owner's approval that must come before any code.
- [`cad/`](cad/) — print files for the cradle. Empty until gates 1 and 2 pass.
- [`reference/PART_SPECS.md`](reference/PART_SPECS.md) — every part's specification, with sources, gaps and
  differences from `config.py`.
- [`reference/DRAWINGS.md`](reference/DRAWINGS.md) — all 80 drawings in one list.
- [`reference/`](reference/) — also the phone's sizes and two illustrations (see below).

## Diagrams

Wire from these. They are generated from `config.py`, and a test fails if they drift. The page's **Build tour** opens the
right one at each step.

- [Shopping list for each build](bom/SHOPPING_LIST.md), and [what exactly to buy, and why](bom/BOM.md)
- [Every drawing](reference/DRAWINGS.md): prints, boards hole by hole, leads, bought parts, layouts and A4 templates

- [Path A: ESP32-S3 to MEMS](schematics/path-a-mems-spi.svg)
- [Path B: piezo to sound card](schematics/path-b-piezo-audio.svg) (build 3)
- [Path C: piezo to ESP32-S3 ADC](schematics/path-c-piezo-adc.svg) (build 2)
- [Buttons, light and sync pulse](schematics/buttons-and-sync.svg)
- [Audio, two inputs: UMC202HD](schematics/audio-two-input.svg)
- [Audio, one box: UMC404HD](schematics/audio-one-box.svg)
- [iPhone 14 Plus sizes and keep-out zones](reference/IPHONE_14_PLUS.md), with eight drawings
- [ESP32-S3 boards: sizes, pins and trays](reference/ESP32_BOARDS.md), with six drawings
- [Audio, small box: UCA222](schematics/audio-small-box.svg)
- [The three audio boxes: sizes and panels](reference/AUDIO_BOXES.md), with seven drawings
- [Sensor placement, to scale](schematics/sensor-placement.svg)
- [Sensors: sizes, holes, axes and placement](reference/SENSORS.md), with three drawings

```mermaid
flowchart TD
  phone["iPhone 14 Plus, bare<br/>Taptic Engine"]
  phone --> mems["ADXL345<br/>3,200 Hz, 3 axes"]
  phone --> piezo["Piezo disc, 27 mm"]
  phone -->|Lightning adapter| card["Audio box<br/>48 kHz"]
  mems -->|SPI2| esp["ESP32-S3"]
  buttons["SYNC and MARK"] --> esp
  esp -->|sync pulse| card
  piezo -->|Path B| card
  piezo -.->|"Path C, instead of B"| esp
  esp -->|USB| take["Take on the laptop"]
  card -->|USB| take
  take --> clean["Clock correction,<br/>gravity and offset removal"]
  clean --> targets["Intensity, sharpness, onsets"]
  targets --> model["Phase 2 model"]
```

## Illustrations

These show the idea only. Do not take positions or wiring from them.

- `reference/bench-rig-setup-mode1-face-down.jpeg` — the bench in Mode 1.
- `reference/mechanical-mounting-modes.jpeg` — Mode 1, and the superseded Mode 2. The
  printed cradle replaces Mode 2.

Both put the Taptic Engine at the bottom edge; it is about 30 mm above it. The second
gives the haptic band as 80–230 Hz; the project assumes 80–300 Hz.

Phone sizes, keep-out zones and drawings: [`reference/IPHONE_14_PLUS.md`](reference/IPHONE_14_PLUS.md).

[Apple's iPhone 14 Plus dimensional drawing](https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-14-plus.pdf)
is linked, not stored here: its title block forbids copying or publishing it.

## Safety first

- **3.3 V logic ONLY** for the MEMS breakout and ESP32-S3. 5 V permanently
  damages the sensor.
- Never wire a bare piezo straight to an ESP32 ADC pin — piezos can produce
  20–50 V spikes. Use Path C's two clamp diodes and bias/series resistors.
- Avoid ESP32-S3 PSRAM pins (GPIO 35–37) and strapping pins (0, 3, 45, 46).
