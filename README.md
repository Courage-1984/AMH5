<img src="docs/brand/amh5-logo.svg" alt="" width="112" />

# Project AMH5

**A rig that measures smartphone haptics, and later a model that recreates them.**

> **Status: hardware design. There is no recording, firmware or machine-learning code.**
> It will be written only once the whole rig is built, confirmed and approved by the owner.
> The rule is in [`CLAUDE.md`](CLAUDE.md), and the approval line in
> [`hardware/BENCH_CHECKS.md`](hardware/BENCH_CHECKS.md).

The plan: record calibrated haptic responses from a **bare iPhone 14 Plus (no case)**, then
train a model to produce equivalent haptics (Core Haptics `.ahap`, drive envelopes) from
new audio, video, typing or interactive inputs.

- **Phase 1 — Ground-Truth Capture & Dataset Pipeline:** dual-stream, calibrated,
  clock-drift-corrected capture of Apple Music Haptics, video/SFX, interactive
  typing and iOS UI events.
- **Phase 2 — Generative Haptic Synthesis Engine:** a model trained on a local
  RTX 4080, and a modular, input-agnostic inference engine.

## Live 3D Workbench Visualiser

An interactive Three.js model of the full bench rig — device, mounting modes,
sensor paths and simulated waveform HUD — is published via GitHub Pages:

**<https://courage-1984.github.io/AMH5/>**

The page is served directly from `main` → `/docs` (no build step, no CI). It cannot
be opened as a file; to view it locally, run
`uv run python -m http.server -d docs` and open <http://localhost:8000>.

A first visit starts with three choices: see it work, build it, or look around. They are also under `⋯`, **About AMH5**.

Tap a part to see what it does and follow its wires. **Rotate** on its card turns the phone, a print, a board
or a box on its own, to look at it from every side. The top bar holds the build tour,
the parts list, which can be searched, and the drawings. It opens on the printed cradle with build 1 (UMC202HD);
**Wiring** in the tool strip switches between the four builds, and the tag at the top left names the
current one.

**Build tour** shows how to put the chosen build together, from measuring the parts to signing it off: about 80 steps in
twelve chapters. In each one the camera goes to the spot and the part moves in from the side that it really comes from.
Then it waits for you. A step names the tool, the holes or pins, one check to tick, and its own drawing. **Play all** runs
the rest as a film. Your ticks and your place are kept in the browser, for each build apart.

**My build** holds the shopping list of the chosen build with boxes to tick, and a place for the size of each part: it says at
once whether the part fits its print. It also shows how far you are, and what comes next. Ticks and sizes stay in your browser;
**Other device** puts them into a link. The list is also in [`SHOPPING_LIST.md`](hardware/bom/SHOPPING_LIST.md).

**On your desk**, in the `⋯` menu, puts the chosen build on your own table at true size, through the camera of an iPhone or
iPad. A computer shows a QR code for it, which opens a small page: tap the picture there, in Safari. It is a trial until
somebody has laid a ruler beside it.

**Diagrams** holds 80 drawings, those of the chosen build first, with a search box and zoom: every print, board, lead and
bought part to scale, how each build is laid out and connected, the circuits, and A4 templates to print at true size.
They match the 3D page. Whether they match your own parts, only callipers can tell, so sizes that still have to be
measured are marked. The list is also in [`DRAWINGS.md`](hardware/reference/DRAWINGS.md).

At the right, **Views** lists thirteen views, each with a short animation that plays when you choose it. The bar at the
top left names what you see: its arrows (or `V`) go to the next one, ▶ plays the animation, **Play views** runs through
them all, and **Show rig** brings back whatever is hidden. The square pad under the orbit ball slides the scene;
tick **Hold** to slide by dragging in the scene itself. **Phone** goes round the bare phone in thirteen stops, with
every size, tolerance and keep-out zone in our tables. **Vibration** shows how the motor moves the phone, slowed down and
enlarged: the motor opened, a colour map of how much each place moves, the way to the laptop, and the cradle, the foam and
the desk side by side. That movement is calculated, not measured. **Prints** shows each print in the rig, alone, or on the
printer's bed, with a list to tick off. **Section** cuts the rig anywhere and fills the cut faces. Hover over any
button to see what it does. The eye at the bottom left hides every panel. **Copy link** shares exactly what is on the screen, and
the `⋯` menu lists the keyboard shortcuts.

Its hardware numbers come from `src/amh5/config.py`. After changing one, run
`uv run python scripts/export_shapes.py` and then `uv run python scripts/export_site_data.py`. After changing a shape or a place,
also run `uv run --extra e2e --extra ar python scripts/export_ar.py`, which makes the files for the iPhone.

## Repository map

```text
CLAUDE.md                 Rules, hardware specification, data-integrity rules
docs/                     The 3D page (GitHub Pages root)
  index.html, css/, js/   Page source
  vendor/                 Three.js 0.160.0 with a few of its add-ons, and fonts, self-hosted with their licences
  data/, diagrams/        Generated; do not edit
  brand/                  The logo (amh5-logo.svg), and the icons and share images made from it
hardware/                 Parts list, bench checks, circuit drawings, reference images
src/amh5/                 What generates the page's data and the drawings
  config.py               Every hardware constant (source of truth)
  geometry.py             Positions, clearances, the small boards, data for the page
  schematics.py           Circuit drawings from the netlist
  drawings.py             Drawings to scale, from the shapes of the 3D page
  isolation.py            How the phone moves on its foam, and how its motor moves it
  shopping.py             The shopping list, and the limits for each measured size
scripts/                  export_shapes.py (reads the 3D page), export_site_data.py, export_ar.py (files for the iPhone)
tests/                    Unit tests, and browser checks in e2e/
```

## Setup (uv)

**Python 3.12**, managed with [`uv`](https://docs.astral.sh/uv/).

```powershell
uv sync --extra dev
uv run pytest
uv run ruff check .

# Browser checks of the page (install Chromium once)
uv sync --extra dev --extra e2e
uv run playwright install chromium
uv run pytest -m e2e
```

## Hardware (summary)

- **Target:** bare iPhone 14 Plus (160.84 × 78.07 × 7.80 mm, 203 g, Lightning),
  Taptic Engine (LRA) at the lower right from the rear, ~30 mm above the bottom
  edge, assumed to oscillate laterally on the **X-axis** (~110–170 Hz resonance; 80–300 Hz
  assumed Core Haptics band).
- **Path A (digital MEMS):** ESP32-S3 over SPI2 (CS 10, MOSI 11, SCK 12, MISO 13,
  **3.3 V only**) reading an ADXL345 (3.2 kHz, 1.6 kHz
  bandwidth) or LIS3DH (1.344 kHz, 12-bit, only ~149 Hz bandwidth).
- **Path B (analogue piezo):** 27 mm piezo → 1 MΩ load + **1 µF** DC-block →
  3.5 mm TRS Tip → USB sound card at 48 kHz (build 3, onset-only unless buffered), or straight to a
  1 MΩ instrument input (builds 1 and 4).
- **Four builds:** UMC202HD, UCA222 with Path C, UCA222 with a sound card, UMC404HD. The differences and
  a shopping list for each are in the [parts list](hardware/bom/BOM.md).
- **Path C (piezo to the ESP32-S3, build 2, not recommended):** 1 MΩ/1 MΩ bias (~16–19 Hz) + 10 kΩ + dual
  Schottky clamp (part to be settled on the bench) → ESP32-S3 ADC1 (GPIO 4).

Wiring diagrams are in [`hardware/schematics/`](hardware/schematics/PINOUT.md) and the
checks to do before printing are in [`hardware/BENCH_CHECKS.md`](hardware/BENCH_CHECKS.md).
Full pinouts, mounting modes and the five data-integrity rules are in
[`CLAUDE.md`](CLAUDE.md).

## Conventions

UK English spelling, metric units, `DD/MM/YYYY` dates, and SAST (UTC+2) throughout.

## Links

- Repository: <https://github.com/Courage-1984/AMH5>
- Visualiser: <https://courage-1984.github.io/AMH5/>
