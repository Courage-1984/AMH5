# AMH5 Data Schema

Canonical on-disk layout for Phase 1 capture takes and the Phase 2 ML target
specification. Mirrors `src/amh5/schema.py` and `src/amh5/config.py`.

## Per-take bundle

Each *take* is one synchronised recording, stored as a directory under
`data/raw/<take_id>/`:

```text
data/raw/<take_id>/
├── meta.json          # TakeMetadata (see below)
├── mems.parquet       # or mems.bin — calibrated 3-axis MEMS stream (Path A)
├── piezo.wav          # 48 kHz / 16-bit piezo contact-mic stream (Path B)
└── reference.wav      # optional reference-audio stream for alignment
```

Processed takes (gravity-removed, drift-corrected, feature-extracted) are written
to `data/processed/<take_id>/`; dataset manifests to `data/datasets/`.

### `meta.json` (TakeMetadata)

| Field | Type | Meaning |
| --- | --- | --- |
| `take_id` | string | Unique take identifier. |
| `device` | string | Target device (default `iPhone 14 Plus`). |
| `mounting_mode` | enum | `face_down_foam` \| `face_up_split_cradle` \| `direct_on_desk`. |
| `stimulus` | string | e.g. `apple_music_haptics`, `video`, `typing`, `ui_event`. |
| `music_haptics_mode` | string | `on` \| `off` \| `isolation_check`. |
| `intensity` | float | Nominal stimulus intensity, 0–1. |
| `sensor_model` | enum | `LIS3DH` \| `ADXL345` \| `MPU-6500` \| `piezo`. |
| `odr_hz` | float | MEMS output data rate (Hz). |
| `resolution_bits` | int | MEMS sample resolution. |
| `audio_sample_rate_hz` | int | Piezo/reference audio rate (default 48000). |
| `speaker_isolated` | bool | Rule 1 — bottom-speaker bleed killed. |
| `stillness_baseline_s` | float | Rule 4 — static baseline length (default 2.0). |
| `axes_preserved` | list | Rule 3 — must be `["X","Y","Z"]`. |
| `sync_taps` | object | Rule 2 — Start/End tap sample indices per stream. |
| `schema_version` | string | Metadata schema version. |
| `created_utc` | string | ISO-8601 creation timestamp (UTC). |
| `notes` | string | Free-form notes. |

`sync_taps` carries `mems_start_idx`, `mems_end_idx`, `audio_start_idx`,
`audio_end_idx`. A take is only admitted to a dataset once all four are present
(both the Start and End taps on both streams).

## Signal conventions

- **Axes:** `X` = lateral (device width, primary Taptic Engine axis), `Y` =
  length, `Z` = normal to the glass (finger-strike direction).
- **Units:** MEMS acceleration in g; piezo in normalised audio amplitude.
- **Gravity/DC:** removed using the 2-second stillness baseline (rule 4).
- **Clock drift:** corrected by linearly mapping both sync taps between the ESP32
  and USB-audio clocks (rule 2).

## Phase 2 ML targets (rule 5)

Derived per take from the calibrated, drift-corrected signals:

| Target | Range | Source |
| --- | --- | --- |
| **Intensity** | 0–1 | Hilbert / RMS amplitude envelope. |
| **Sharpness** | 0–1 | Instantaneous frequency / spectral centroid, mapped from the 80–300 Hz Core Haptics band. |
| **Onset** | events | Transient onset spikes (sample indices / times). |

These feed both the `.ahap` exporter (`src/amh5/exporters/ahap.py`) and model
training. The Core Haptics output uses a base `HapticContinuous` event shaped by
`HapticIntensityControl` / `HapticSharpnessControl` parameter curves, plus
`HapticTransient` events at onsets.
