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
└── reference.wav      # the phone's own sound, and the sync pulse (audio setup)
```

Processed takes (gravity-removed, drift-corrected, feature-extracted) are written
to `data/processed/<take_id>/`; dataset manifests to `data/datasets/`.

### `meta.json` (TakeMetadata)

| Field | Type | Meaning |
| --- | --- | --- |
| `take_id` | string | Unique take identifier. |
| `session_id` | string? | Takes from one sitting share it; a split never separates them. |
| `device` | string | Target device (default `iPhone 14 Plus`). |
| `mounting_mode` | enum | `face_down_foam` \| `printed_cradle` \| `face_up_split_cradle` (superseded) \| `direct_on_desk`. |
| `stimulus` | string | e.g. `apple_music_haptics`, `video`, `typing`, `ui_event`. |
| `music_haptics_mode` | string | `on` \| `off` \| `isolation_check`. |
| `intensity` | float | Nominal stimulus intensity, 0–1. |
| `sensor_model` | enum | `LIS3DH` \| `ADXL345` \| `MPU-6500` \| `piezo`. |
| `odr_hz` | float | MEMS output data rate (Hz). |
| `resolution_bits` | int | MEMS sample resolution. |
| `full_scale_g` | int? | MEMS full-scale range (±g). |
| `sensitivity_mg_per_lsb` | float? | Scale of one right-justified count. |
| `sensor_mode` | string? | Sensor operating mode. |
| `bandwidth_hz` | float? | MEMS signal bandwidth. |
| `firmware_version` | string? | Streamer firmware version. |
| `path_b_buffered` | bool? | Path B has a high-impedance buffer or a 1 MΩ input. |
| `audio_setup` | enum? | `one_box` \| `small_box`. |
| `sensor_placement` | string? | Named placement, e.g. `A`. |
| `sensor_to_phone_rotation` | 3×3? | Sensor axes to phone X (right, seen from the screen), Y (towards the top), Z (out of the screen). |
| `audio_sample_rate_hz` | int | Piezo/reference audio rate (default 48000). |
| `speaker_isolated` | bool? | Rule 1 — someone confirmed the bottom speaker was silent. |
| `stillness_baseline_s` | float? | Rule 4 — measured baseline length. |
| `baseline_still` | bool? | Rule 4 — the baseline was quiet enough to trust. |
| `baseline_gravity_g` | 3 floats? | Rule 4 — gravity in the sensor frame. |
| `axes_preserved` | list | Rule 3 — must be `["X","Y","Z"]`. |
| `sync_taps` | object | Rule 2 — Start/End tap sample indices per stream. |
| `button_presses` | list? | Each press: `kind` (`sync` \| `mark`), `mems_idx`, `audio_idx`. |
| `schema_version` | string | Metadata schema version. |
| `created_utc` | string | ISO-8601 creation timestamp (UTC). |
| `notes` | string | Free-form notes. |

`sync_taps` carries `mems_start_idx`, `mems_end_idx`, `audio_start_idx`,
`audio_end_idx`. Button presses do not replace the taps yet: that waits for the bench
check in `hardware/BENCH_CHECKS.md`. A take is only admitted to a dataset once all four are present
(both the Start and End taps on both streams) and in order, the speaker was confirmed
silent, the measured baseline is still and at least 2 s long, and the sensor rate,
resolution and scale match a preset in `config.py`. If the rotation is known, gravity
must also point the right way. Bare-desk and isolation-check takes are left out unless
`include_reference_takes=True`. Rejected takes are listed in the manifest's `skipped`
with a reason.

Fields marked `?` may be `null`, meaning unknown, never "default". Older takes load with
the fields they lack set to `null`. Schema `1.2.0` also clears `speaker_isolated: true`
and `stillness_baseline_s` from older takes, because those were defaults that nobody had
checked. Unknown versions are refused.

`make_split` keeps a session together (or a stimulus, where the session is unknown) and
picks its split from a hash of the name, so adding takes never moves an existing one.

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
| **Sharpness** | 0–1 | Instantaneous frequency / spectral centroid, mapped from the 80–300 Hz Core Haptics band (a project assumption, to be calibrated). |
| **Onset** | events | Transient onset spikes (sample indices / times). |

These feed both the `.ahap` exporter (`src/amh5/exporters/ahap.py`) and model
training. The Core Haptics output uses a base `HapticContinuous` event shaped by
`HapticIntensityControl` / `HapticSharpnessControl` parameter curves, plus
`HapticTransient` events at onsets.
