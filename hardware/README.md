# AMH5 Hardware

Notes, bill of materials, schematics and CAD placeholders for the Project AMH5
dual-sensor capture rig. The authoritative electrical/physics constants live in
`src/amh5/config.py`; the narrative spec is in [`../CLAUDE.md`](../CLAUDE.md).

## Contents

- [`bom/`](bom/) — bill of materials ([`bom/BOM.md`](bom/BOM.md)).
- [`schematics/`](schematics/) — pinouts and circuit references
  ([`schematics/PINOUT.md`](schematics/PINOUT.md)).
- [`cad/`](cad/) — placeholder for the 3D-printable split-foam jig / iPhone 14
  Plus alignment frame.
- [`reference/`](reference/) — rendered reference diagrams (see below).

## Reference diagrams

- `reference/system-overview-dataflow.jpeg` — end-to-end Phase 1 → Phase 2 flow.
- `reference/bench-rig-setup-mode1-face-down.jpeg` — physical bench rig (Mode 1).
- `reference/mechanical-mounting-modes.jpeg` — Mode 1 and Mode 2 mounting.
- `reference/circuit-a-esp32s3-mems-spi.jpeg` — Path A (SPI MEMS).
- `reference/circuit-b-piezo-trs-audio.jpeg` — Path B (piezo → 3.5 mm TRS).
- `reference/circuit-c-piezo-esp32s3-adc.jpeg` — Path C (piezo → ESP32-S3 ADC).
- [Apple's iPhone 14 Plus dimensional drawing](https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-14-plus.pdf)
  — linked, not stored here: its title block forbids copying or publishing it.

> **Do not wire from these images.** They contain known errors and will be
> redrawn. Use [`schematics/PINOUT.md`](schematics/PINOUT.md) instead.
>
> - Circuit A: header pin labels are garbled and duplicated.
> - Circuit B: the inset joins piezo (+) to Ring and draws the 1 MΩ in series.
> - Circuit C: shows an extra 1 MΩ (R1) that pulls the bias to 1.10 V.
> - Circuits B and C: resistor colour bands do not show 1 MΩ (brown-black-green).
> - All: the Taptic Engine is not at the bottom edge, and the LIS3DH bandwidth
>   (~149 Hz) is not stated.

## Safety first

- **3.3 V logic ONLY** for the MEMS breakout and ESP32-S3. 5 V permanently
  damages the sensor.
- Never wire a bare piezo straight to an ESP32 ADC pin — piezos can produce
  20–50 V spikes. Use Path C's dual 1N5819 Schottky clamp and bias/series
  resistors.
- Avoid ESP32-S3 PSRAM pins (GPIO 35–37) and strapping pins (0, 3, 45, 46).
