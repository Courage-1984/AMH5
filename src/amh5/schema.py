"""Typed metadata schema for a single AMH5 capture take.

A *take* is one synchronised recording bundle: the MEMS stream, the 48 kHz piezo
WAV, an optional reference-audio WAV, and this metadata. The metadata is written
to ``meta.json`` alongside the signal files (see ``docs/architecture/DATA_SCHEMA.md``).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from .config import (
    DEFAULT_MEMS,
    MountingMode,
    SensorModel,
)

#: AMH5 metadata schema version (bump on breaking changes to this structure).
SCHEMA_VERSION = "1.0.0"

#: SAST is UTC+2; timestamps are stored in ISO-8601 with explicit offset.
SAST = UTC  # stored in UTC; see ``local_sast_timestamp`` for display.


class MusicHapticsMode(str):
    """Apple Music Haptics capture mode (free-form but documented here)."""

    OFF = "off"
    ON = "on"
    ISOLATION_CHECK = "isolation_check"  # Haptics-OFF bleed check


@dataclass
class SyncTaps:
    """Sample indices of the mandatory Start and End sync taps per stream.

    Both taps are required on every take to linearly resample/correct the
    ESP32-vs-USB-audio clock drift (~20–100 ppm).
    """

    mems_start_idx: int | None = None
    mems_end_idx: int | None = None
    audio_start_idx: int | None = None
    audio_end_idx: int | None = None

    @property
    def complete(self) -> bool:
        """True once all four tap indices have been located."""
        return all(
            v is not None
            for v in (
                self.mems_start_idx,
                self.mems_end_idx,
                self.audio_start_idx,
                self.audio_end_idx,
            )
        )


@dataclass
class TakeMetadata:
    """Canonical per-take metadata record.

    Attributes mirror the five data-integrity rules: isolation, dual sync taps,
    three-axis preservation, stillness baseline, and the ML target derivation.
    """

    take_id: str
    device: str = "iPhone 14 Plus"
    mounting_mode: MountingMode = MountingMode.FACE_DOWN_FOAM
    stimulus: str = "apple_music_haptics"
    music_haptics_mode: str = MusicHapticsMode.ON
    intensity: float = 1.0  # nominal stimulus intensity 0–1

    # Sensor configuration (Path A defaults to the LIS3DH preset).
    sensor_model: SensorModel = DEFAULT_MEMS.model
    odr_hz: float = DEFAULT_MEMS.odr_hz
    resolution_bits: int = DEFAULT_MEMS.resolution_bits
    audio_sample_rate_hz: int = 48_000

    # Data-integrity bookkeeping.
    speaker_isolated: bool = True  # Lightning→3.5 mm adapter or Bluetooth
    stillness_baseline_s: float = 2.0
    axes_preserved: tuple[str, ...] = ("X", "Y", "Z")
    sync_taps: SyncTaps = field(default_factory=SyncTaps)

    # Provenance.
    schema_version: str = SCHEMA_VERSION
    created_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    notes: str = ""

    # ------------------------------------------------------------------ #
    # Serialisation helpers
    # ------------------------------------------------------------------ #

    def to_dict(self) -> dict:
        """Return a JSON-serialisable dictionary of this record."""
        data = asdict(self)
        # Enums -> their string values for stable JSON.
        data["mounting_mode"] = self.mounting_mode.value
        data["sensor_model"] = self.sensor_model.value
        data["axes_preserved"] = list(self.axes_preserved)
        return data

    def to_json(self, *, indent: int = 2) -> str:
        """Serialise to a pretty JSON string."""
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)

    def write(self, path: str | Path) -> Path:
        """Write ``meta.json`` to *path* (file or directory) and return its path."""
        p = Path(path)
        if p.is_dir():
            p = p / "meta.json"
        p.write_text(self.to_json(), encoding="utf-8")
        return p

    @classmethod
    def from_dict(cls, data: dict) -> TakeMetadata:
        """Reconstruct a :class:`TakeMetadata` from a plain dictionary."""
        data = dict(data)
        data.pop("schema_version", None)
        data["mounting_mode"] = MountingMode(data.get("mounting_mode", MountingMode.FACE_DOWN_FOAM))
        data["sensor_model"] = SensorModel(data.get("sensor_model", DEFAULT_MEMS.model))
        if "axes_preserved" in data:
            data["axes_preserved"] = tuple(data["axes_preserved"])
        taps = data.get("sync_taps")
        if isinstance(taps, dict):
            data["sync_taps"] = SyncTaps(**taps)
        return cls(**data)

    @classmethod
    def load(cls, path: str | Path) -> TakeMetadata:
        """Load a :class:`TakeMetadata` from a ``meta.json`` file."""
        p = Path(path)
        if p.is_dir():
            p = p / "meta.json"
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))
