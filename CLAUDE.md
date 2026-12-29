# CLAUDE.md — Project AMH5 Architecture Guide

Guidance for working in this repository. Project AMH5 is a two-phase smartphone
haptics capture and generative synthesis platform. This file is the human-readable
companion to `src/amh5/config.py`, which is the machine source of truth for every
constant below — **keep the two in step**.

## Build before code (non-negotiable)

**No code is written for the rig until the owner has built it, confirmed it and approved
coding in so many words.** Decided by the owner on 29/12/2026.

- **Not allowed yet:** firmware, capture or recording, signal processing, datasets, training,
  synthesis, `.ahap` export, and any tool or stub that prepares for them. Do not offer to
  start. If a task seems to need one, stop and ask.
- **Allowed:** the 3D page, circuit drawings, parts list, bench checks and other hardware
  documents, with the small amount of Python that generates them.
- **Approval** is the owner's signature line in `hardware/BENCH_CHECKS.md`. A finished
  checklist is not approval by itself. `tests/test_build_before_code.py` guards the rule.
- The first version of that code was removed on 29/12/2026. It never ran on hardware.
  Commit `e01bbd4` is the last one that holds it; do not restore it without approval.

## Conventions & style (non-negotiable)

- **UK English** everywhere — docs, comments, UI copy, code identifiers:
  visualiser, initialise, synchronise, behaviour, colour, centre.
- **Metric units**, `DD/MM/YYYY` dates, **SAST (UTC+2)** for local times.
- **UI:** compact, high-density dark HUD layouts, monospace readouts, zero clutter.
- **Git hygiene:** standard `git` workflows (`git mv`, `git status`); remove
  obsolete files; keep the repo root tidy.
- **Verification before finishing:** `uv sync --extra dev`, `uv run pytest`, and
  confirm `docs/index.html` has zero JS/asset errors.

## Project overview

Both phases are plans. Now: choose, buy, build and confirm the hardware.

- **Phase 1 — Ground-Truth Capture & Dataset Pipeline:** record synchronised,
  calibrated haptic responses from a bare iPhone 14 Plus across Apple Music
  Haptics, video/SFX, interactive typing and iOS UI events.
- **Phase 2 — Generative Haptic Synthesis Engine:** train a model (CUDA, local
  RTX 4080 12 GB) and build a modular inference engine that synthesises equivalent
  or target haptic outputs (`.ahap`, LRA drive envelopes) from novel inputs.

## Verified hardware & physics spec

### Target device — bare iPhone 14 Plus (no case)

- `160.8 × 78.1 × 7.80 mm`, `203 g`, **Lightning** port.
- Ceramic Shield front, flat rear glass, central MagSafe magnet ring, top-left
  dual-camera bump.
- **Actuator:** custom Apple Taptic Engine (LRA), about `15 × 16 mm`, at the
  **lower right viewing the rear glass**, beside the battery and above the bottom
  loudspeaker. Centre `~30 mm` above the bottom edge (`±2 mm`).
- Primary oscillation is assumed **lateral X-axis** (across the `78.1 mm` width),
  to be confirmed on the first real take;
  resonant sweet spot `~110–170 Hz`; Core Haptics band `80–300 Hz` (a project
  assumption, not an Apple figure; calibrate it from captures).

### Path A — Digital MEMS (calibrated 3-axis acceleration)

- **MCU:** ESP32-S3-N16R8 dev board with two USB-C sockets (use the one marked
  **USB**, not UART). **SPI2** pins: `GPIO 10` CS, `GPIO 11` MOSI,
  `GPIO 12` SCK, `GPIO 13` MISO. **Strictly `3.3 V`, NEVER `5 V`.** Native
  USB-CDC port. Avoid PSRAM pins `GPIO 35–37` and strapping pins `0, 3, 45, 46`.
- **Sensors (choose one):**
  - **ADXL345** — `3,200 Hz` ODR, Full-Resolution (`10–13 bit`), `3.9 mg/LSB`,
    `1,600 Hz` bandwidth. **Default**, preferred for ground truth. At this rate
    bit 0 is always 0, so the real step is `7.8 mg`; SPI must run at `2–5 MHz`.
  - **LIS3DH** — `1,344 Hz` ODR in **12-bit High-Resolution** mode, at
    `±4 g` and `2 mg/LSB` by default (`1`/`2`/`4`/`12` at `±2`/`4`/`8`/`16 g`).
    Bandwidth is only `ODR/9 ≈ 149 Hz`, inside the target haptic band.
    **NEVER** use the `5.376 kHz` 8-bit Low-Power mode for AMH5 ML data.
  - **MPU-6500** — `4 kHz` with `ACCEL_FCHOICE_B = 1` (DLPF bypassed).

### Path B — Analogue piezo (48 kHz transient/onset contact mic)

- Passive 27 mm (a 35 mm disc does not fit beside the MEMS board)
  brass/ceramic piezo disc + `1 MΩ` parallel load resistor +
  **`1 µF` non-polarised DC-blocking capacitor** (blocks the `2.5–4.5 V`
  electret bias) in series with the 3.5 mm TRS **Tip** (`Sleeve` = Ground,
  `Ring` = N/C) → USB sound-card dongle (`~2.2 kΩ` mic input).
- **Unbuffered, this path is onset-only:** a `~20 nF` disc into `2.2 kΩ` is a
  high-pass near `3.7 kHz` (about `−28 dB` at `150 Hz`).
- A Hi-Z buffer is required for any `80–300 Hz` use: a single-supply,
  rail-to-rail CMOS op-amp with very low input current, not a classic TL072.

### Path C — Optional backup (piezo → ESP32-S3 ADC1 `GPIO 4`)

- `1 MΩ / 1 MΩ` `1.65 V` midpoint bias divider (`~16–19 Hz` high-pass cutoff —
  **NOT** `100 kΩ`; no extra `1 MΩ` across the piezo, which would pull the bias
  to `1.10 V`) + `10 kΩ` series resistor + dual **1N5819 / BAT54S** Schottky
  clamping diodes to `3V3` and `GND`. The bias source is `500 kΩ`, so `1 µA` of
  diode leakage moves it `0.5 V`: the part stays open until measured, with
  **BAV199** as the low-leakage alternative (`hardware/BENCH_CHECKS.md`).

### Sensor hub (`HUB`)

- All eight sensor wires land on one small board laid out as a 170-point breadboard (trial
  first, soldered copy later). JST XH plugs: 6-way (GND, SDO, SCL, SDA, CS, VIN) and 2-way piezo.
- **Safety parts:** `F1` resettable fuse (`50 mA` hold) and `C2`/`C3` on the sensor's `3.3 V`,
  `220 Ω` in each SPI wire (`R10`–`R13`), two `1N4148` across the piezo (`D3`/`D4`), `1 kΩ` in
  series with each button (`R14`/`R15`), a cap on the `5V` pin. Nets ending in `_S` are the
  sensor's side. The piezo's ground is never joined to the ESP32-S3's on the hub.

- `state.hubBuild` in the page shows either the trial breadboard (with its five jumper links) or the
  soldered board.

### Audio setups and the Sync/Mark buttons

- **Phone sound** leaves through the Lightning-to-3.5 mm adapter (`~1 V`), so it needs a
  *line* input. Two supported setups (`AUDIO_SETUPS`), and the netlist marks which nets
  belong to which:
  - **Small box** (default, with the cradle): Behringer UCA222. Phone mixed to the left
    (`R8`/`R9`, on a small boxed board with its own 3.5 mm socket), sync pulse on the right; the piezo keeps its own sound card and clock, and
    is onset-only.
  - **One box:** Behringer UMC404HD. Phone L, phone R, piezo on a `1 MΩ` `INST` input (no C1,
    no sound card, not onset-only), sync pulse. One clock. `48 V` stays off.
- **Buttons** on the electronics bay: SYNC `GPIO 5`, MARK `GPIO 6`, LED `GPIO 7`, sync
  pulse `GPIO 15` (`0.3 V` after `10 kΩ`/`1 kΩ`; `10 ms` SYNC, `2 ms` MARK). A press
  will be an event in the motion stream and a pulse in the audio. Rule 2's physical taps stay required
  until the pulse passes its bench check.

### Mechanical mounting modes (bare phone)

- **Sensors are held by thin removable double-sided tape** (`MOUNT_LAYER_MM`, `0.15 mm`), over
  insulating film. Prestik is for quick trials only: a thick soft layer can swing near `300 Hz`.

- **Mode 1 — Face-Down on Foam:** screen down on a clean microfibre cloth over
  `20–30 mm` open-cell acoustic foam; sensors on the lower rear glass beside
  the Taptic Engine, overlapping its edge (below the MagSafe ring). For Audio, Video and Apple
  Music Haptics.
- **Printed cradle — planned main rig** (`printed_cradle`): four separate prints (`modules_mm`),
  each within the Bambu Lab A1's bed: phone cradle, sensor hub, electronics bay, audio dock (small
  box only). Dovetails lock them, thin foam tape fills the `1.5 mm` joints, and each stands on four
  rubber feet. PETG first, PLA+ second. Module 1 is a shell
  holding the phone screen-up on soft pads and corner bumpers with no hard contact;
  a keyed connector lets the phone lift out with its sensors on. Starting
  parameters are `CradleSpec` in `config.py`; no print files yet. Its foam must be very soft
  (`17–38 kPa`), so that all six swings of the phone fall in `10–25 Hz` (`isolation.py`). It is the
  visualiser's default rig.
- **Mode 2 — Face-Up on Split-Foam Cradle** (superseded, kept for old takes): phone face-up across two `25–30 mm`
  open-cell foam blocks (top and bottom edges) leaving an open air-gap recess
  under the lower rear glass so rear-mounted sensors hang freely while the
  6.7-inch screen stays unobstructed. For interactive typing and UI captures.
- **Comparison only — Direct on Desk (bad):** desk chatter and damping.

## Five non-negotiable data-integrity rules

1. **Kill bottom-speaker bleed** via a Lightning-to-3.5 mm adapter or Bluetooth
   headphones (plus a Haptics-OFF isolation check).
2. **Start AND End sync taps** on every take, to linearly resample/correct
   ESP32-vs-USB-audio clock drift (`~20–100 ppm`).
3. **Preserve all 3 MEMS axes** to cleanly separate lateral **X-axis** Taptic
   pulses from downward **Z-axis** finger typing strikes.
4. **Repeatable sensor placement + 2-second static stillness baseline** before
   every take (locks the `1g` gravity vector and DC offset).
5. **Phase 2 ML targets** derived as **Hilbert/RMS amplitude envelopes**
   (Intensity `0–1`), **instantaneous frequency / spectral centroid**
   (Sharpness `0–1`), and **transient onset spikes**.

## Codebase layout

- `src/amh5/config.py` — constants above, as typed dataclasses/enums (SoT).
- `src/amh5/geometry.py` — frame conversion, clearances, export to `docs/data/`.
- `src/amh5/isolation.py` — how the phone swings on its foam pads.
- `src/amh5/schematics.py` — draws `hardware/schematics/*.svg` from the netlist and
  refuses a drawing that joins anything the netlist does not (never edit by hand).
- `docs/` — GitHub Pages: `index.html` + `css/` + `js/` modules (visualiser), with
  Three.js and the fonts self-hosted in `vendor/` (no CDN), and generated
  `data/*.json` (never edit by hand). Parts are built in millimetres; every wire
  is drawn from the netlist, so change `NETLIST` in `config.py`, not the page; its path is
  in `js/routes.js` (wires bend at 4 mm or more, cables at 10 mm, clear of no-metal zones). Controls change `js/state.js`,
  then `refresh()` redraws them; frames are drawn only on `invalidate()`.
  Every visible mesh needs `registerComp()` and a full entry in `components.js` or `small-parts.js`
  (purpose, size, what to buy, one check); a browser test fails otherwise. Small items name their
  bigger part in `PARENT` (`state.js`). `One box` / `Small box` is `state.audio`. The orb's axes
  (`js/orb.js`) and the ruler's (`js/measure.js`) are the phone's, so they match the sensor data.
  Flat view is the same camera with a 2° lens far away, so picking and labels need no second path.
  The build guide (`js/guide.js`) stays on the cradle: each step lists the parts it adds, and until
  the phone is in, the sensors' plugs and wires are hidden (`sensorsAway()`). The hub is `js/hub.js`.
  `docs/diagrams/*.svg` are generated copies of `hardware/schematics/`. Card text
  limits: 3-word labels, 12-word lines, 3 facts, warnings only for real risk.

## Common commands

```powershell
uv sync --extra dev                 # install the tools
uv run pytest                       # run the test suite
uv run python scripts/export_site_data.py  # after changing config.py
uv run python -m http.server -d docs       # view at http://localhost:8000
uv sync --extra dev --extra e2e     # add the browser checks, then once:
uv run playwright install chromium
uv run pytest -m e2e                # browser checks of docs/index.html
uv run ruff check . ; uv run ruff format .
```

## Working agreements

- Treat `config.py` as the source of truth; if a constant here changes, change it
  there (and vice versa) in the same commit, and re-export the visualiser data.
