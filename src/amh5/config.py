"""Typed configuration for Project AMH5.

This module is the single source of truth for the verified hardware and physics
constants of the capture rig: the bare iPhone 14 Plus target device, the Taptic
Engine (LRA) behaviour, the three sensor paths (A/B/C), the two mechanical
mounting modes, and the canonical project paths.

All values use metric units and UK-English spelling, matching ``CLAUDE.md``.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

# --------------------------------------------------------------------------- #
# Project paths
# --------------------------------------------------------------------------- #

#: Repository root (…/AMH5), resolved from this file's location.
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class ProjectPaths:
    """Canonical on-disk locations for AMH5 artefacts."""

    root: Path = PROJECT_ROOT
    data_raw: Path = PROJECT_ROOT / "data" / "raw"
    data_processed: Path = PROJECT_ROOT / "data" / "processed"
    datasets: Path = PROJECT_ROOT / "data" / "datasets"
    models: Path = PROJECT_ROOT / "models"

    def ensure(self) -> None:
        """Create every data/model directory if it does not yet exist."""
        for p in (self.data_raw, self.data_processed, self.datasets, self.models):
            p.mkdir(parents=True, exist_ok=True)


PATHS = ProjectPaths()


# --------------------------------------------------------------------------- #
# Target device — bare iPhone 14 Plus (no case)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class DeviceSpec:
    """Physical specification of the target device.

    The device is captured bare (no case) so there is zero mechanical damping
    between the Taptic Engine and the rear glass where the sensors are mounted.
    """

    name: str = "iPhone 14 Plus"
    #: Outer dimensions in millimetres: length (Y) x width (X) x depth (Z).
    length_mm: float = 160.8
    width_mm: float = 78.1
    depth_mm: float = 7.80
    mass_g: float = 203.0
    port: str = "Lightning"
    front: str = "Ceramic Shield"
    rear: str = "flat rear glass"
    magsafe: bool = True  # central MagSafe magnet ring on the rear glass
    camera_bump: str = "top-left dual camera bump"


@dataclass(frozen=True)
class TapticEngineSpec:
    """Custom Apple Taptic Engine (Linear Resonant Actuator) behaviour.

    The actuator is a roughly 15 x 16 mm module at the lower right when viewing
    the rear glass, beside the battery and above the bottom loudspeaker. Its
    centre is about 30 mm above the bottom edge (scaled from Apple's repair
    photo, ±2 mm). Its primary oscillation is assumed to be lateral along the
    X-axis (across the 78.1 mm width); confirm this on the first real take.
    """

    actuator_type: str = "LRA (Linear Resonant Actuator)"
    location: str = "lower right viewed from the rear, centre ~30 mm above the bottom edge"
    primary_axis: str = "X"  # lateral, across the device width (assumed, unconfirmed)
    #: Mechanical resonant sweet-spot of the LRA, in hertz.
    resonance_min_hz: float = 110.0
    resonance_max_hz: float = 170.0
    #: Core Haptics usable playback band, in hertz.
    core_haptics_min_hz: float = 80.0
    core_haptics_max_hz: float = 300.0


DEVICE = DeviceSpec()
TAPTIC = TapticEngineSpec()


# --------------------------------------------------------------------------- #
# Sensor paths
# --------------------------------------------------------------------------- #


class SensorModel(StrEnum):
    """Supported acceleration / contact sensors across the three paths."""

    ADXL345 = "ADXL345"
    LIS3DH = "LIS3DH"
    MPU6500 = "MPU-6500"
    PIEZO = "piezo"


@dataclass(frozen=True)
class MemsSensorSpec:
    """Digital MEMS accelerometer configuration (Path A).

    ``odr_hz`` is the output data rate used for ML-grade data. For the LIS3DH
    this is the 1.344 kHz 12-bit High-Resolution mode — the 5.376 kHz 8-bit
    Low-Power mode is deliberately *not* offered because its resolution is too
    coarse for AMH5 ground-truth.

    ``bandwidth_hz`` is the usable signal bandwidth, which can be far below half
    the data rate. ``None`` means it has not been confirmed from a datasheet.
    """

    model: SensorModel
    odr_hz: float
    resolution_bits: int
    sensitivity_mg_per_lsb: float
    mode: str
    notes: str = ""
    bandwidth_hz: float | None = None


#: Canonical MEMS presets. LIS3DH is the default for AMH5.
MEMS_PRESETS: dict[SensorModel, MemsSensorSpec] = {
    SensorModel.LIS3DH: MemsSensorSpec(
        model=SensorModel.LIS3DH,
        odr_hz=1344.0,
        resolution_bits=12,
        sensitivity_mg_per_lsb=1.5,  # 1–2 mg/LSB in 12-bit High-Resolution mode
        mode="12-bit High-Resolution",
        notes=(
            "NEVER use 5.376 kHz 8-bit Low-Power mode for AMH5 ML data. High-Resolution "
            "bandwidth is ODR/9, which rolls off inside the 80–300 Hz haptic band."
        ),
        bandwidth_hz=1344.0 / 9.0,
    ),
    SensorModel.ADXL345: MemsSensorSpec(
        model=SensorModel.ADXL345,
        odr_hz=3200.0,
        resolution_bits=13,
        sensitivity_mg_per_lsb=3.9,
        mode="Full-Resolution (10–13 bit)",
        bandwidth_hz=1600.0,
    ),
    SensorModel.MPU6500: MemsSensorSpec(
        model=SensorModel.MPU6500,
        odr_hz=4000.0,
        resolution_bits=16,
        sensitivity_mg_per_lsb=0.0,  # scale depends on configured full-scale range
        mode="ACCEL_FCHOICE_B = 1 (DLPF bypassed)",
    ),
}


@dataclass(frozen=True)
class Esp32SpiPins:
    """Verified ESP32-S3 SPI2 pin map for the MEMS breakout (Path A).

    Strictly 3.3 V logic — NEVER 5 V. Uses the native USB-CDC port for
    streaming. PSRAM pins (GPIO 35–37) and strapping pins (0, 3, 45, 46) are
    avoided.
    """

    cs: int = 10  # chip select
    mosi: int = 11  # master out, slave in (SDA/SDI)
    sck: int = 12  # serial clock (SCL/SCK)
    miso: int = 13  # master in, slave out (SDO/SA0)
    logic_voltage: float = 3.3
    bus: str = "SPI2"
    #: Pins that must never be repurposed for this wiring.
    reserved_psram: tuple[int, ...] = (35, 36, 37)
    reserved_strapping: tuple[int, ...] = (0, 3, 45, 46)


@dataclass(frozen=True)
class PiezoAudioSpec:
    """Analogue piezo contact-mic front end (Path B).

    A passive 27/35 mm brass/ceramic piezo disc with a 1 MΩ parallel load and a
    1 µF non-polarised DC-blocking capacitor in series with the 3.5 mm TRS Tip
    (Sleeve = Ground, Ring = N/C), feeding a USB sound-card dongle. The capacitor
    blocks the dongle's 2.5–4.5 V electret bias.

    A 27 mm disc is about 20 nF, so the ~2.2 kΩ mic input forms a high-pass near
    3.7 kHz (about −28 dB at 150 Hz). Unbuffered, this path is onset-only; any use
    of its 80–300 Hz content needs a high-impedance buffer.
    """

    disc_diameter_mm: tuple[int, ...] = (27, 35)
    parallel_load_ohms: float = 1_000_000.0
    dc_block_uf: float = 1.0
    tip: str = "signal (via 1 µF cap)"
    ring: str = "N/C"
    sleeve: str = "ground"
    sound_card_input_ohms: float = 2200.0
    sample_rate_hz: int = 48_000
    bit_depth: int = 16
    role: str = "48 kHz transient / onset contact microphone"


@dataclass(frozen=True)
class PiezoAdcSpec:
    """Optional backup piezo-to-ESP32-S3 ADC front end (Path C).

    A 1 MΩ / 1 MΩ divider sets a 1.65 V midpoint bias (~16–19 Hz high-pass cutoff
    depending on the disc — NOT 100 kΩ). The divider also discharges the piezo:
    a further 1 MΩ load across it would pull the bias to 1.10 V. It is followed by a 10 kΩ series resistor and dual Schottky clamping
    diodes (1N5819 / BAT54S) to 3V3 and GND, feeding ADC1 on GPIO 4. Schottky
    diodes are preferred over leaky 3.3 V Zeners.
    """

    adc_gpio: int = 4
    bias_resistor_ohms: float = 1_000_000.0  # both halves of the divider
    bias_voltage: float = 1.65
    highpass_cutoff_hz: float = 19.0
    series_resistor_ohms: float = 10_000.0
    clamp_diodes: tuple[str, ...] = ("1N5819", "BAT54S")
    clamp_rails: tuple[str, ...] = ("3V3", "GND")


ESP32_PINS = Esp32SpiPins()
PIEZO_AUDIO = PiezoAudioSpec()
PIEZO_ADC = PiezoAdcSpec()


# --------------------------------------------------------------------------- #
# Mechanical mounting modes
# --------------------------------------------------------------------------- #


class MountingMode(StrEnum):
    """The two validated mechanical mounting modes for the bare phone."""

    #: Screen-down on microfibre over 20–30 mm open-cell foam. Audio/Video/Music.
    FACE_DOWN_FOAM = "face_down_foam"
    #: Face-up across two split-foam blocks with an open air-gap recess. Typing/UI.
    FACE_UP_SPLIT_CRADLE = "face_up_split_cradle"
    #: Comparison only — phone directly on the hard desk (bad, for reference).
    DIRECT_ON_DESK = "direct_on_desk"


@dataclass(frozen=True)
class MountingModeSpec:
    """Description of a mounting mode and its intended capture stimuli."""

    mode: MountingMode
    summary: str
    foam_thickness_mm: tuple[int, int]
    used_for: tuple[str, ...]


MOUNTING_MODES: dict[MountingMode, MountingModeSpec] = {
    MountingMode.FACE_DOWN_FOAM: MountingModeSpec(
        mode=MountingMode.FACE_DOWN_FOAM,
        summary=(
            "Screen down on a clean microfibre cloth over 20–30 mm open-cell "
            "acoustic foam; sensors on lower rear glass directly over the Taptic "
            "Engine (below the MagSafe ring)."
        ),
        foam_thickness_mm=(20, 30),
        used_for=("audio", "video", "apple_music_haptics"),
    ),
    MountingMode.FACE_UP_SPLIT_CRADLE: MountingModeSpec(
        mode=MountingMode.FACE_UP_SPLIT_CRADLE,
        summary=(
            "Face-up across two 25–30 mm open-cell foam support blocks (top and "
            "bottom edges) leaving an open air-gap recess under the lower rear "
            "glass so rear-mounted sensors hang freely while the screen stays "
            "unobstructed."
        ),
        foam_thickness_mm=(25, 30),
        used_for=("interactive_typing", "ios_ui_events"),
    ),
    MountingMode.DIRECT_ON_DESK: MountingModeSpec(
        mode=MountingMode.DIRECT_ON_DESK,
        summary="Phone directly on a hard desk — BAD; desk chatter and damping. Comparison only.",
        foam_thickness_mm=(0, 0),
        used_for=("comparison_only",),
    ),
}


# --------------------------------------------------------------------------- #
# Phase 2 ML target bands
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class TargetBands:
    """Normalisation bands for the Phase 2 ML targets.

    Intensity and Sharpness are mapped to the 0–1 Core Haptics ranges.
    """

    intensity_range: tuple[float, float] = (0.0, 1.0)
    sharpness_range: tuple[float, float] = (0.0, 1.0)
    #: Frequency band used to normalise spectral centroid into Sharpness.
    sharpness_freq_min_hz: float = TAPTIC.core_haptics_min_hz
    sharpness_freq_max_hz: float = TAPTIC.core_haptics_max_hz
    stillness_baseline_s: float = 2.0


TARGETS = TargetBands()
DEFAULT_MEMS: MemsSensorSpec = MEMS_PRESETS[SensorModel.LIS3DH]
