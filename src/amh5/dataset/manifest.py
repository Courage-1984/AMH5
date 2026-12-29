"""Dataset manifest: discover, validate and split capture takes.

A manifest is a reproducible index of valid takes plus a train/validation/test
split. Validation enforces the data-integrity rules at the dataset boundary: a
take is only admitted if its metadata is well-formed, the speaker was isolated, the
stillness baseline is long enough, and both sync taps are present and in order (so
clock drift can be corrected downstream). Rejected takes are listed with a reason.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..config import PATHS, TARGETS
from ..schema import TakeMetadata


@dataclass(frozen=True)
class TakeRecord:
    """A validated take and its on-disk location."""

    take_id: str
    directory: str
    stimulus: str
    mounting_mode: str
    sensor_model: str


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


def validate_take(meta: TakeMetadata, *, require_sync_taps: bool = True) -> None:
    """Validate a take's metadata for dataset admission.

    Args:
        meta: The take metadata.
        require_sync_taps: If True, both Start and End taps must be present on
            both streams (data-integrity rule 2). Taps that are present must be
            in order either way.

    Raises:
        TakeValidationError: If the take is not admissible.
    """
    if not meta.take_id:
        raise TakeValidationError("take_id is empty")
    if meta.odr_hz <= 0:
        raise TakeValidationError(f"odr_hz must be positive, got {meta.odr_hz}")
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
    if not meta.speaker_isolated:
        raise TakeValidationError("speaker was not isolated (rule 1)")
    if meta.stillness_baseline_s < TARGETS.stillness_baseline_s:
        raise TakeValidationError(
            f"stillness baseline is {meta.stillness_baseline_s} s, "
            f"needs at least {TARGETS.stillness_baseline_s} s (rule 4)"
        )


def build_manifest(
    raw_root: str | Path | None = None,
    *,
    split: DatasetSplit | None = None,
    require_sync_taps: bool = True,
) -> DatasetManifest:
    """Scan *raw_root* for ``meta.json`` take bundles and build a manifest.

    Takes that cannot be read or that fail :func:`validate_take` are not admitted;
    they are listed in :attr:`DatasetManifest.skipped` with the reason.

    Args:
        raw_root: Directory of take bundles; defaults to ``data/raw``.
        split: Optional pre-computed split; otherwise an empty split is attached.
        require_sync_taps: Passed through to :func:`validate_take`.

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
                validate_take(meta, require_sync_taps=require_sync_taps)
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
                )
            )
    return DatasetManifest(records=records, split=split or DatasetSplit(), skipped=skipped)


def make_split(
    take_ids: Sequence[str] | Iterable[str],
    *,
    val_fraction: float = 0.15,
    test_fraction: float = 0.15,
) -> DatasetSplit:
    """Deterministically split take ids into train/val/test by order.

    Deterministic (order-based, no RNG) so manifests are reproducible.
    """
    ids = list(take_ids)
    n = len(ids)
    n_test = int(round(n * test_fraction))
    n_val = int(round(n * val_fraction))
    test = ids[:n_test]
    val = ids[n_test : n_test + n_val]
    train = ids[n_test + n_val :]
    return DatasetSplit(train=train, val=val, test=test)
