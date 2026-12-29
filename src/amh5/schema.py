"""Typed metadata schema for a single AMH5 capture take.

A *take* is one synchronised recording bundle: the MEMS stream, the 48 kHz piezo
WAV, an optional reference-audio WAV, and this metadata. The metadata is written
to ``meta.json`` alongside the signal files (see ``docs/architecture/DATA_SCHEMA.md``).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta, timezone
from enum import StrEnum
from pathlib import Path

from .config import (
    DEFAULT_MEMS,
    AudioSetupName,
    MemsSensorSpec,
    MountingMode,
    SensorModel,
)
from .dsp.calibration import StillnessResult

#: AMH5 metadata schema version (bump on breaking changes to this structure).
#: 1.1.0 added the sensor-interpretation fields (range, mode, bandwidth, rotation …).
#: 1.2.0 made isolation and stillness explicit answers, and added ``session_id``.
#: 1.3.0 added the audio setup and the button presses.
SCHEMA_VERSION = "1.3.0"

#: Local time for display. Timestamps are stored in UTC with an explicit offset.
SAST = timezone(timedelta(hours=2), "SAST")

#: A 3x3 rotation matrix as nested tuples.
Rotation = tuple[tuple[float, float, float], ...]


class SchemaVersionError(ValueError):
    """Raised when ``meta.json`` was written by a schema this code cannot read."""


def _migrate(data: dict) -> dict:
    """Bring a stored record up to :data:`SCHEMA_VERSION`.

    Fields the old schema never recorded become ``None`` (unknown). They must not
    fall back to today's defaults, which would invent facts about an old capture.
    """
    version = data.pop("schema_version", "1.0.0")
    if version == "1.0.0":
        for name in _ADDED_IN_1_1_0:
            data.setdefault(name, None)
        version = "1.1.0"
    if version == "1.1.0":
        # These were filled in by default, never confirmed. Only a recorded "no" is a fact.
        if data.get("speaker_isolated") is not False:
            data["speaker_isolated"] = None
        data["stillness_baseline_s"] = None  # held the requested length, not a measured one
        for name in _ADDED_IN_1_2_0:
            data.setdefault(name, None)
        version = "1.2.0"
    if version == "1.2.0":
        for name in _ADDED_IN_1_3_0:
            data.setdefault(name, None)
        version = "1.3.0"
    if version != SCHEMA_VERSION:
        raise SchemaVersionError(f"unsupported schema_version {version!r}")
    return data


_ADDED_IN_1_1_0 = (
    "full_scale_g",
    "sensitivity_mg_per_lsb",
    "sensor_mode",
    "bandwidth_hz",
    "firmware_version",
    "path_b_buffered",
    "sensor_placement",
    "sensor_to_phone_rotation",
)

_ADDED_IN_1_2_0 = ("session_id", "baseline_still", "baseline_gravity_g")

_ADDED_IN_1_3_0 = ("audio_setup", "button_presses")


class ButtonKind(StrEnum):
    """The buttons on the cradle."""

    SYNC = "sync"  # start or end of a take
    MARK = "mark"  # a moment of interest


@dataclass(frozen=True)
class ButtonPress:
    """One press, placed in both streams. ``audio_idx`` is None if no pulse was found."""

    kind: ButtonKind
    mems_idx: int
    audio_idx: int | None = None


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
    #: Takes recorded in one sitting share this, so that a split never separates them.
    session_id: str | None = None
    device: str = "iPhone 14 Plus"
    mounting_mode: MountingMode = MountingMode.FACE_DOWN_FOAM
    stimulus: str = "apple_music_haptics"
    music_haptics_mode: str = MusicHapticsMode.ON
    intensity: float = 1.0  # nominal stimulus intensity 0–1

    # Sensor configuration (Path A defaults to the ADXL345 preset).
    sensor_model: SensorModel = DEFAULT_MEMS.model
    odr_hz: float = DEFAULT_MEMS.odr_hz
    resolution_bits: int = DEFAULT_MEMS.resolution_bits
    audio_sample_rate_hz: int = 48_000

    # Needed to interpret the samples. ``None`` means unknown, never "default".
    full_scale_g: int | None = DEFAULT_MEMS.full_scale_g
    sensitivity_mg_per_lsb: float | None = DEFAULT_MEMS.sensitivity_mg_per_lsb
    sensor_mode: str | None = DEFAULT_MEMS.mode
    bandwidth_hz: float | None = DEFAULT_MEMS.bandwidth_hz
    firmware_version: str | None = None
    path_b_buffered: bool | None = None  # high-impedance buffer or 1 MΩ input?
    audio_setup: AudioSetupName | None = None
    sensor_placement: str | None = None  # e.g. "A"
    #: Rows map sensor axes onto phone X (width), Y (length), Z (out of the screen).
    sensor_to_phone_rotation: Rotation | None = None

    # Data-integrity bookkeeping. ``None`` means nobody has answered or measured it yet.
    speaker_isolated: bool | None = None  # Lightning→3.5 mm adapter or Bluetooth
    stillness_baseline_s: float | None = None  # measured length, from record_baseline()
    baseline_still: bool | None = None  # was it quiet enough to trust?
    baseline_gravity_g: tuple[float, float, float] | None = None  # sensor frame
    axes_preserved: tuple[str, ...] = ("X", "Y", "Z")
    sync_taps: SyncTaps = field(default_factory=SyncTaps)
    #: Presses of the Sync and Mark buttons. Empty: none. ``None``: not recorded.
    button_presses: tuple[ButtonPress, ...] | None = None

    # Provenance.
    schema_version: str = SCHEMA_VERSION
    created_utc: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    notes: str = ""

    @classmethod
    def for_sensor(cls, take_id: str, sensor: MemsSensorSpec, **fields: object) -> TakeMetadata:
        """Create a record whose sensor fields all come from one *sensor* preset."""
        return cls(
            take_id=take_id,
            sensor_model=sensor.model,
            odr_hz=sensor.odr_hz,
            resolution_bits=sensor.resolution_bits,
            full_scale_g=sensor.full_scale_g,
            sensitivity_mg_per_lsb=sensor.sensitivity_mg_per_lsb,
            sensor_mode=sensor.mode,
            bandwidth_hz=sensor.bandwidth_hz,
            **fields,
        )

    def record_baseline(self, result: StillnessResult, fs: float) -> None:
        """Store what a stillness calibration of this take's own samples found.

        Args:
            result: Outcome of :func:`amh5.dsp.calibration.calibrate_stillness` on
                three-axis samples in g.
            fs: Sample rate of those samples, in hertz.
        """
        x, y, z = (float(v) for v in result.gravity)
        self.stillness_baseline_s = result.baseline_samples / fs
        self.baseline_still = result.is_still
        self.baseline_gravity_g = (x, y, z)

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
        """Reconstruct a :class:`TakeMetadata`, migrating older schema versions.

        Raises:
            SchemaVersionError: If the record's schema version is not supported.
            ValueError: If an enum field holds an unknown value.
            TypeError: If fields are missing, unexpected or of the wrong shape.
        """
        if not isinstance(data, dict):
            raise TypeError(f"take metadata must be a JSON object, got {type(data).__name__}")
        data = _migrate(dict(data))
        data["mounting_mode"] = MountingMode(data.get("mounting_mode", MountingMode.FACE_DOWN_FOAM))
        data["sensor_model"] = SensorModel(data.get("sensor_model", DEFAULT_MEMS.model))
        if "axes_preserved" in data:
            data["axes_preserved"] = tuple(data["axes_preserved"])
        if data.get("sensor_to_phone_rotation") is not None:
            data["sensor_to_phone_rotation"] = tuple(
                tuple(row) for row in data["sensor_to_phone_rotation"]
            )
        if data.get("baseline_gravity_g") is not None:
            data["baseline_gravity_g"] = tuple(data["baseline_gravity_g"])
        if data.get("audio_setup") is not None:
            data["audio_setup"] = AudioSetupName(data["audio_setup"])
        if data.get("button_presses") is not None:
            data["button_presses"] = tuple(
                ButtonPress(**{**press, "kind": ButtonKind(press["kind"])})
                for press in data["button_presses"]
            )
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
