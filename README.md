# Project AMH5

**A two-phase smartphone haptics capture and generative synthesis platform.**

AMH5 records synchronised, calibrated haptic responses from a **bare iPhone 14 Plus
(no case)** and trains a model to synthesise equivalent or target haptic outputs
(Core Haptics `.ahap`, LRA drive envelopes) from novel audio, video, typing or
interactive inputs.

- **Phase 1 — Ground-Truth Capture & Dataset Pipeline:** dual-stream, calibrated,
  clock-drift-corrected capture of Apple Music Haptics, video/SFX, interactive
  typing and iOS UI events.
- **Phase 2 — Generative Haptic Synthesis Engine:** a CUDA-trained model (local
  RTX 4080) and a modular, input-agnostic inference engine.

## Live 3D Workbench Visualiser

An interactive Three.js model of the full bench rig — device, mounting modes,
sensor paths and simulated waveform HUD — is published via GitHub Pages:

**<https://courage-1984.github.io/AMH5/>**

The page is served directly from `main` → `/docs` (no build step, no CI). It cannot
be opened as a file; to view it locally, run
`uv run python -m http.server -d docs` and open <http://localhost:8000>.

Tap a part to see what it does and follow its wires. The **⋯** menu holds a build
guide, a parts list and the keyboard shortcuts. The address keeps the current rig,
layers and selected part, so you can share a link to them.

Its hardware numbers come from `src/amh5/config.py`. After changing one, run
`uv run python scripts/export_site_data.py`.

## Repository map

```text
CLAUDE.md                 Architecture guide, hardware pinouts, data-integrity rules
docs/                     GitHub Pages root (3D visualiser + architecture docs)
  index.html, css/, js/   Interactive 3D Workbench Visualiser
  vendor/                 Three.js 0.160.0 and fonts, self-hosted with their licences
  data/                   Generated from config.py; do not edit
  architecture/           DATA_SCHEMA.md and design notes
hardware/                 BOM, schematics, CAD placeholders, reference images
firmware/                 ESP32-S3 MEMS streamer (PlatformIO)
src/amh5/                 Python package
  config.py               Verified hardware & physics constants (source of truth)
  geometry.py             Frame conversion, clearances, visualiser data export
  schema.py               Typed per-take metadata
  capture/                Phase 1 dual-stream recorder interfaces
  dsp/                     Sync-tap drift correction, stillness calibration, features
  dataset/                Take loader, validator, split builder
  training/               Phase 2 model interface + trainer skeleton (PyTorch)
  engine/                 Phase 2 synthesis engine + input adapters
  exporters/              Core Haptics .ahap exporter
data/, models/            Capture payloads & weights (git-ignored)
scripts/verify_env.py     Environment & hardware-port check
tests/                    Unit tests (sync drift, DSP features, .ahap)
```

## Setup (uv)

This project targets **Python 3.12** and is managed with
[`uv`](https://docs.astral.sh/uv/).

```powershell
# Core + development tools
uv sync --extra dev

# Add capture hardware I/O (pyserial, sounddevice) and/or the ML stack (PyTorch)
uv sync --extra dev --extra capture --extra ml

# Verify the environment and list likely ESP32-S3 serial ports
uv run python scripts/verify_env.py

# Run the test suite and linter
uv run pytest
uv run ruff check .

# Browser checks of the visualiser (opt-in; install Chromium once)
uv sync --extra dev --extra e2e
uv run playwright install chromium
uv run pytest -m e2e
```

## Hardware (summary)

- **Target:** bare iPhone 14 Plus (160.8 × 78.1 × 7.80 mm, 203 g, Lightning),
  Taptic Engine (LRA) at the lower right from the rear, ~30 mm above the bottom
  edge, assumed to oscillate laterally on the **X-axis** (~110–170 Hz resonance; 80–300 Hz
  assumed Core Haptics band).
- **Path A (digital MEMS):** ESP32-S3 over SPI2 (CS 10, MOSI 11, SCK 12, MISO 13,
  **3.3 V only**) reading an ADXL345 (3.2 kHz, 1.6 kHz
  bandwidth) or LIS3DH (1.344 kHz, 12-bit, only ~149 Hz bandwidth).
- **Path B (analogue piezo):** 27 mm piezo → 1 MΩ load + **1 µF** DC-block →
  3.5 mm TRS Tip → USB sound card at 48 kHz. Onset-only unless buffered.
- **Path C (optional ADC backup):** 1 MΩ/1 MΩ bias (~16–19 Hz) + 10 kΩ + dual
  Schottky clamp (part to be settled on the bench) → ESP32-S3 ADC1 (GPIO 4).

Wiring diagrams are in [`hardware/schematics/`](hardware/schematics/PINOUT.md) and the
checks to do before printing are in [`hardware/BENCH_CHECKS.md`](hardware/BENCH_CHECKS.md).
Full pinouts, mounting modes and the five data-integrity rules are in
[`CLAUDE.md`](CLAUDE.md); the canonical dataset layout is in
[`docs/architecture/DATA_SCHEMA.md`](docs/architecture/DATA_SCHEMA.md).

## Conventions

UK English spelling, metric units, `DD/MM/YYYY` dates, and SAST (UTC+2) throughout.

## Links

- Repository: <https://github.com/Courage-1984/AMH5>
- Visualiser: <https://courage-1984.github.io/AMH5/>
