"""Dataset manifest: discover, validate and split capture takes.

A manifest is a reproducible index of valid takes plus a train/validation/test
split. Validation enforces the data-integrity rules at the dataset boundary: a
take is only admitted if its metadata is well-formed, the speaker is confirmed silent,
the measured stillness baseline is quiet and long enough, the sensor ran in a known
mode, and both sync taps are present and in order (so clock drift can be corrected
downstream). Reference takes (bare desk, isolation checks) are left out unless asked
for. Rejected takes are listed with a reason.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..config import MEMS_PRESETS, MOUNTING_MODES, PATHS, TARGETS, MountingMode
from ..dsp.calibration import orientation_error_deg
from ..schema import MusicHapticsMode, TakeMetadata

#: Largest angle between measured and expected gravity. An uncalibrated ADXL345 may be
#: about 15° out through its zero-g offsets; a wrong axis map is out by 90° or more.
MAX_ORIENTATION_ERROR_DEG = 30.0


@dataclass(frozen=True)
class TakeRecord:
    """A validated take and its on-disk location."""

    take_id: str
    directory: str
    stimulus: str
    mounting_mode: str
    sensor_model: str
    session_id: str | None = None


@dataclass(frozen=True)
class SkippedTake:
    """A take bundle that was not admitted, and why."""

    directory: str
    reason: str


@dataclass
class DatasetSplit:
    """Train / validation / test partition of take ids."""

    train: list[str] = field(default_factory=list)
    val: list[str] = field(default_factory=list)
    test: list[str] = field(default_factory=list)


@dataclass
class DatasetManifest:
    """An indexed, split dataset of capture takes."""

    records: list[TakeRecord] = field(default_factory=list)
    split: DatasetSplit = field(default_factory=DatasetSplit)
    skipped: list[SkippedTake] = field(default_factory=list)

    def to_dict(self) -> dict:
        """Return a JSON-serialisable dictionary."""
        return {
            "records": [asdict(r) for r in self.records],
            "split": asdict(self.split),
            "skipped": [asdict(s) for s in self.skipped],
        }

    def write(self, path: str | Path) -> Path:
        """Write the manifest JSON to *path*."""
        p = Path(path)
        p.write_text(json.dumps(self.to_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return p


class TakeValidationError(ValueError):
    """Raised when a take fails dataset-admission validation."""


def _check_sensor_mode(meta: TakeMetadata) -> None:
    """Refuse any rate, resolution or scale that no preset offers."""
    preset = MEMS_PRESETS.get(meta.sensor_model)
    if preset is None:
        raise TakeValidationError(f"{meta.sensor_model.value} is not a MEMS sensor")
    if (meta.odr_hz, meta.resolution_bits) != (preset.odr_hz, preset.resolution_bits):
        raise TakeValidationError(
            f"{preset.model.value} at {meta.odr_hz:g} Hz and {meta.resolution_bits} bits is not "
            f"an approved mode; use {preset.odr_hz:g} Hz and {preset.resolution_bits} bits"
        )
    if meta.full_scale_g is None or meta.sensitivity_mg_per_lsb is None:
        return  # unknown in takes older than schema 1.1.0
    scale = dict(preset.mg_per_lsb_by_range).get(meta.full_scale_g)
    if scale is None or not math.isclose(scale, meta.sensitivity_mg_per_lsb, rel_tol=1e-3):
        raise TakeValidationError(
            f"{meta.sensitivity_mg_per_lsb} mg/LSB at ±{meta.full_scale_g} g does not match "
            f"the {preset.model.value} sensor mode"
        )


def _check_baseline(meta: TakeMetadata) -> None:
    """Rule 4: the baseline was measured, long enough, quiet, and the right way up."""
    if meta.stillness_baseline_s is None or meta.baseline_still is None:
        raise TakeValidationError("stillness baseline was never measured (rule 4)")
    if meta.stillness_baseline_s < TARGETS.stillness_baseline_s:
        raise TakeValidationError(
            f"stillness baseline is {meta.stillness_baseline_s} s, "
            f"needs at least {TARGETS.stillness_baseline_s} s (rule 4)"
        )
    if not meta.baseline_still:
        raise TakeValidationError("the phone was not still during the stillness baseline (rule 4)")
    if meta.baseline_gravity_g is None or meta.sensor_to_phone_rotation is None:
        return
    error = orientation_error_deg(
        meta.baseline_gravity_g,
        meta.sensor_to_phone_rotation,
        screen_up=MOUNTING_MODES[meta.mounting_mode].screen_up,
    )
    if error > MAX_ORIENTATION_ERROR_DEG:
        raise TakeValidationError(
            f"gravity is {error:.0f}° from where the sensor orientation puts it: "
            "check the mount and the rotation matrix"
        )


def validate_take(
    meta: TakeMetadata,
    *,
    require_sync_taps: bool = True,
    include_reference_takes: bool = False,
) -> None:
    """Validate a take's metadata for dataset admission.

    Args:
        meta: The take metadata.
        require_sync_taps: If True, both Start and End taps must be present on
            both streams (data-integrity rule 2). Taps that are present must be
            in order either way.
        include_reference_takes: Also admit bare-desk and isolation-check takes.
            They exist for comparison and must not reach training data.

    Raises:
        TakeValidationError: If the take is not admissible.
    """
    if not meta.take_id:
        raise TakeValidationError("take_id is empty")
    if not include_reference_takes:
        if meta.mounting_mode is MountingMode.DIRECT_ON_DESK:
            raise TakeValidationError("bare-desk takes are for comparison only")
        if meta.music_haptics_mode == MusicHapticsMode.ISOLATION_CHECK:
            raise TakeValidationError("isolation-check takes contain no haptics")
    _check_sensor_mode(meta)
    if meta.audio_sample_rate_hz <= 0:
        raise TakeValidationError("audio_sample_rate_hz must be positive")
    if tuple(meta.axes_preserved) != ("X", "Y", "Z"):
        raise TakeValidationError("all three axes (X, Y, Z) must be preserved")
    if require_sync_taps and not meta.sync_taps.complete:
        raise TakeValidationError("both Start and End sync taps are required on both streams")
    taps = meta.sync_taps
    for stream, start, end in (
        ("MEMS", taps.mems_start_idx, taps.mems_end_idx),
        ("audio", taps.audio_start_idx, taps.audio_end_idx),
    ):
        if any(idx is not None and idx < 0 for idx in (start, end)):
            raise TakeValidationError(f"{stream} sync tap index is negative")
        if start is not None and end is not None and end <= start:
            raise TakeValidationError(f"{stream} End tap is not after the Start tap")
    if meta.speaker_isolated is None:
        raise TakeValidationError("nobody confirmed that the speaker was isolated (rule 1)")
    if not meta.speaker_isolated:
        raise TakeValidationError("speaker was not isolated (rule 1)")
    _check_baseline(meta)


def build_manifest(
    raw_root: str | Path | None = None,
    *,
    split: DatasetSplit | None = None,
    require_sync_taps: bool = True,
    include_reference_takes: bool = False,
) -> DatasetManifest:
    """Scan *raw_root* for ``meta.json`` take bundles and build a manifest.

    Takes that cannot be read or that fail :func:`validate_take` are not admitted;
    they are listed in :attr:`DatasetManifest.skipped` with the reason.

    Args:
        raw_root: Directory of take bundles; defaults to ``data/raw``.
        split: Optional pre-computed split; otherwise an empty split is attached.
        require_sync_taps: Passed through to :func:`validate_take`.
        include_reference_takes: Passed through to :func:`validate_take`.

    Returns:
        A populated :class:`DatasetManifest`.
    """
    root = Path(raw_root) if raw_root is not None else PATHS.data_raw
    records: list[TakeRecord] = []
    skipped: list[SkippedTake] = []
    if root.exists():
        for meta_path in sorted(root.glob("*/meta.json")):
            try:
                meta = TakeMetadata.load(meta_path)
                validate_take(
                    meta,
                    require_sync_taps=require_sync_taps,
                    include_reference_takes=include_reference_takes,
                )
            except (ValueError, TypeError, OSError) as exc:  # bad JSON, enum, field or rule
                skipped.append(SkippedTake(str(meta_path.parent), str(exc)))
                continue
            records.append(
                TakeRecord(
                    take_id=meta.take_id,
                    directory=str(meta_path.parent),
                    stimulus=meta.stimulus,
                    mounting_mode=meta.mounting_mode.value,
                    sensor_model=meta.sensor_model.value,
                    session_id=meta.session_id,
                )
            )
    return DatasetManifest(records=records, split=split or DatasetSplit(), skipped=skipped)


def make_split(
    records: Iterable[TakeRecord],
    *,
    val_fraction: float = 0.15,
    test_fraction: float = 0.15,
) -> DatasetSplit:
    """Split takes into train/val/test without ever dividing a group.

    Takes from one session are near-copies of each other, so they stay together. Takes
    with no ``session_id`` are grouped by stimulus instead. A hash of the group's name
    picks its split, so the result does not depend on order and adding takes never
    moves an existing one. The fractions are therefore only met on average: with few
    groups a split can be empty.
    """
    if val_fraction < 0 or test_fraction < 0 or val_fraction + test_fraction > 1:
        raise ValueError("split fractions must be positive and sum to at most 1")
    split = DatasetSplit()
    for record in records:
        group = (
            f"session:{record.session_id}" if record.session_id else f"stimulus:{record.stimulus}"
        )
        position = int.from_bytes(hashlib.sha256(group.encode()).digest()[:8], "big") / 2**64
        if position < test_fraction:
            split.test.append(record.take_id)
        elif position < test_fraction + val_fraction:
            split.val.append(record.take_id)
        else:
            split.train.append(record.take_id)
    return split
