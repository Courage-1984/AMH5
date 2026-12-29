"""Typed configuration for Project AMH5.

This module is the single source of truth for the verified hardware and physics
constants of the capture rig: the bare iPhone 14 Plus target device, the Taptic
Engine (LRA) behaviour, the three sensor paths (A/B/C), the mechanical
mounting modes, and the canonical project paths.

All values use metric units and UK-English spelling, matching ``CLAUDE.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from pathlib import Path

# --------------------------------------------------------------------------- #
# Project paths
# --------------------------------------------------------------------------- #

#: Repository root (…/AMH5), resolved from this file's location.
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]


# --------------------------------------------------------------------------- #
# Target device — bare iPhone 14 Plus (no case)
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class DeviceSpec:
    """Physical specification of the target device. Every size is in :class:`PhoneGeometry`.

    The device is captured bare (no case) so there is zero mechanical damping
    between the Taptic Engine and the rear glass where the sensors are mounted.
    """

    name: str = "iPhone 14 Plus"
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
    X-axis (across the 78.07 mm width); confirm this on the first real take.
    """

    actuator_type: str = "LRA (Linear Resonant Actuator)"
    location: str = "lower right viewed from the rear, centre ~30 mm above the bottom edge"
    primary_axis: str = "X"  # lateral, across the device width (assumed, unconfirmed)
    #: Mechanical resonant sweet-spot of the LRA, in hertz.
    resonance_min_hz: float = 110.0
    resonance_max_hz: float = 170.0
    #: Core Haptics playback band, in hertz. A project assumption: Apple publishes no
    #: figure. Sharpness maps onto it, so calibrate it from real captures.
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
class SpiBusSpec:
    """How to talk to a sensor over SPI."""

    mode: int  # clock polarity and phase, 0 to 3
    clock_hz: int
    clock_range_hz: tuple[int, int]  # allowed at the configured data rate
    device_id: int  # expected answer of the identity register
    data_format: int  # value written to the data-format register

    def __post_init__(self) -> None:
        low, high = self.clock_range_hz
        if not low <= self.clock_hz <= high:
            raise ValueError(f"SPI clock {self.clock_hz} Hz is outside {low}–{high} Hz")


@dataclass(frozen=True)
class MemsSensorSpec:
    """Digital MEMS accelerometer configuration (Path A).

    ``odr_hz`` is the output data rate used for ML-grade data. For the LIS3DH
    this is the 1.344 kHz 12-bit High-Resolution mode — the 5.376 kHz 8-bit
    Low-Power mode is deliberately *not* offered because its resolution is too
    coarse for AMH5 ground-truth.

    ``bandwidth_hz`` is the usable signal bandwidth, which can be far below half
    the data rate. ``None`` means it has not been confirmed from a datasheet.

    The scale factor follows from the full-scale range, so it is never typed in
    twice: ``mg_per_lsb_by_range`` lists the datasheet value for each selectable
    range and ``sensitivity_mg_per_lsb`` looks up the configured one. Use
    :meth:`at_range` to pick another range.

    ``left_shift_bits`` is how far the sensor's registers left-justify a sample in
    its 16-bit word. Later firmware must remove it: streamed frames should always carry
    right-justified counts.
    """

    model: SensorModel
    odr_hz: float
    resolution_bits: int
    full_scale_g: int
    mg_per_lsb_by_range: tuple[tuple[int, float], ...]
    mode: str
    notes: str = ""
    bandwidth_hz: float | None = None
    left_shift_bits: int = 0
    step_counts: int = 1  # smallest change the sensor can report, in counts
    spi: SpiBusSpec | None = None  # None: settings not worked out yet

    def __post_init__(self) -> None:
        ranges = dict(self.mg_per_lsb_by_range)
        if ranges.get(self.full_scale_g, 0.0) <= 0.0:
            raise ValueError(
                f"{self.model}: no sensitivity for ±{self.full_scale_g} g; "
                f"choose one of {sorted(ranges)}"
            )

    @property
    def sensitivity_mg_per_lsb(self) -> float:
        """Scale factor of the configured full-scale range, in mg per count."""
        return dict(self.mg_per_lsb_by_range)[self.full_scale_g]

    @property
    def step_mg(self) -> float:
        """Smallest real change the sensor can report, in mg."""
        return self.sensitivity_mg_per_lsb * self.step_counts

    def at_range(self, full_scale_g: int) -> MemsSensorSpec:
        """Return this preset at another full-scale range."""
        return replace(self, full_scale_g=full_scale_g)


#: Canonical MEMS presets. The ADXL345 is the default for AMH5. The LIS3DH runs at ±4 g so
#: that gravity plus a tap does not clip; ±2 g would halve the step to 1 mg.
MEMS_PRESETS: dict[SensorModel, MemsSensorSpec] = {
    SensorModel.LIS3DH: MemsSensorSpec(
        model=SensorModel.LIS3DH,
        odr_hz=1344.0,
        resolution_bits=12,
        full_scale_g=4,
        mg_per_lsb_by_range=((2, 1.0), (4, 2.0), (8, 4.0), (16, 12.0)),
        mode="12-bit High-Resolution",
        notes=(
            "NEVER use 5.376 kHz 8-bit Low-Power mode for AMH5 ML data. High-Resolution "
            "bandwidth is ODR/9, which rolls off inside the 80–300 Hz haptic band."
        ),
        bandwidth_hz=1344.0 / 9.0,
        left_shift_bits=4,  # 12-bit sample in the top of a 16-bit word
    ),
    SensorModel.ADXL345: MemsSensorSpec(
        model=SensorModel.ADXL345,
        odr_hz=3200.0,
        resolution_bits=13,
        full_scale_g=16,  # Full-Resolution keeps 3.9 mg/LSB at every range
        mg_per_lsb_by_range=((2, 3.9), (4, 3.9), (8, 3.9), (16, 3.9)),
        mode="Full-Resolution (10–13 bit)",
        bandwidth_hz=1600.0,
        notes=(
            "At 3,200 Hz bit 0 of every Full-Resolution sample is always 0 (datasheet, "
            "Data Formatting of Upper Data Rates), and SPI must run at 2 MHz or faster."
        ),
        step_counts=2,
        # Datasheet: mode 3, 5 MHz at most, 2 MHz at least for 3,200 Hz.
        # Data format 0x0B: 4-wire, Full-Resolution, right-justified, ±16 g.
        spi=SpiBusSpec(3, 5_000_000, (2_000_000, 5_000_000), device_id=0xE5, data_format=0x0B),
    ),
    SensorModel.MPU6500: MemsSensorSpec(
        model=SensorModel.MPU6500,
        odr_hz=4000.0,
        resolution_bits=16,
        full_scale_g=4,
        mg_per_lsb_by_range=tuple((g, g * 1000.0 / 32768.0) for g in (2, 4, 8, 16)),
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

    A passive 27 mm brass/ceramic piezo disc with a 1 MΩ parallel load and a
    1 µF non-polarised DC-blocking capacitor in series with the 3.5 mm TRS Tip
    (Sleeve = Ground, Ring = N/C), feeding a USB sound-card dongle. The capacitor
    blocks the dongle's 2.5–4.5 V electret bias.

    A 27 mm disc is about 20 nF, so the ~2.2 kΩ mic input forms a high-pass near
    3.7 kHz (about −28 dB at 150 Hz). Unbuffered, this path is onset-only; any use
    of its 80–300 Hz content needs a high-impedance buffer.
    """

    disc_diameter_mm: int = 27  # a 35 mm disc does not fit beside the MEMS board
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
    """Piezo-to-ESP32-S3 ADC front end (Path C), used by build 2.

    A 1 MΩ / 1 MΩ divider sets a 1.65 V midpoint bias (~16–19 Hz high-pass cutoff
    depending on the disc — NOT 100 kΩ). The divider also discharges the piezo:
    a further 1 MΩ load across it would pull the bias to 1.10 V. It is followed by a 10 kΩ
    series resistor and dual Schottky clamping diodes (1N5819 / BAT54S) to 3V3 and
    GND, feeding ADC1 on GPIO 4.

    The bias source is 500 kΩ, so every 1 µA of diode leakage imbalance moves the
    midpoint by 0.5 V. Measure it (``hardware/BENCH_CHECKS.md``) before settling on a
    part; the BAV199 is the low-leakage alternative.
    """

    adc_gpio: int = 4
    bias_resistor_ohms: float = 1_000_000.0  # both halves of the divider
    bias_voltage: float = 1.65
    highpass_cutoff_hz: float = 19.0
    series_resistor_ohms: float = 10_000.0
    clamp_diodes: tuple[str, ...] = ("1N5819", "BAT54S")
    low_leakage_diode: str = "BAV199"
    clamp_rails: tuple[str, ...] = ("3V3", "GND")


@dataclass(frozen=True)
class ControlSpec:
    """The Sync and Mark buttons, the status light and the sync pulse.

    A button press is recorded twice: as an event in the ESP32-S3's own stream, and as a
    short electrical pulse in the audio recording. Both carry the same instant, so the
    two clocks can be lined up without judging the shape of a tap.
    """

    sync_gpio: int = 5  # starts and ends a take
    mark_gpio: int = 6  # flags a moment of interest
    led_gpio: int = 7
    pulse_gpio: int = 15
    debounce_ms: int = 40
    #: The pulse length says which button it was.
    sync_pulse_ms: int = 10
    mark_pulse_ms: int = 2
    led_resistor_ohms: float = 1_000.0
    #: In series with each button. If a program ever drives a button's pin high by mistake,
    #: a press then draws 3 mA instead of short-circuiting the pin.
    button_series_ohms: float = 1_000.0
    #: Divider that brings the 3.3 V pulse down to line level.
    pulse_series_ohms: float = 10_000.0
    pulse_shunt_ohms: float = 1_000.0
    #: Ignore haptic data this close to a press. The buttons are in a pod of their own, so a
    #: press may no longer reach the phone: keep this until the bench check has measured it.
    press_blank_s: float = 0.25

    @property
    def pulse_voltage(self) -> float:
        """Height of the pulse at the sync socket, in volts."""
        total = self.pulse_series_ohms + self.pulse_shunt_ohms
        return 3.3 * self.pulse_shunt_ohms / total


@dataclass(frozen=True)
class HubSpec:
    """The sensor hub: a small board where the sensor wires plug in, with their protection.

    Laid out for a 170-point mini breadboard, so that the soldered board can copy it hole
    for hole. The accelerometer and the piezo share the board but not a ground: the piezo's
    ground goes only to its audio input.
    """

    #: Resettable fuse in the sensor's 3.3 V. Bourns MF-R005 datasheet: 50 mA hold, 100 mA
    #: trip, 7.3 Ω at least when new, 22 Ω at most after a trip. The ADXL345 draws 0.14 mA.
    fuse_model: str = "Bourns MF-R005 or equal"
    fuse_hold_ma: float = 50.0
    fuse_trip_ma: float = 100.0
    fuse_min_ohms: float = 7.3
    fuse_max_ohms: float = 22.0
    #: In series with SCK, MOSI, MISO and CS. Limits a wiring mistake to 15 mA, and is small
    #: enough for a 5 MHz clock.
    signal_series_ohms: float = 220.0
    supply_caps_uf: tuple[float, float] = (10.0, 0.1)  # C2, C3
    #: Two in opposite directions across the piezo: a knock can make 20–50 V.
    piezo_clamp_diode: str = "1N4148"
    board_mm: tuple[float, float] = (47.0, 35.0)  # as a 170-point breadboard: 17 rows

    @property
    def signal_fault_ma(self) -> float:
        """Worst current through one signal wire shorted to ground or to 3.3 V."""
        return 3.3 / self.signal_series_ohms * 1000


#: ESP32-S3 datasheet, table 5-4: what one pin can typically source and sink at full drive.
ESP32_PIN_SOURCE_MA: float = 40.0
ESP32_PIN_SINK_MA: float = 28.0


class AudioSetupName(StrEnum):
    """How sound reaches the laptop. Values are stored in every take."""

    ONE_BOX = "one_box"
    SMALL_BOX = "small_box"
    TWO_INPUT = "two_input"


@dataclass(frozen=True)
class AudioInput:
    """One recorded channel and what is plugged into it."""

    socket: str
    source: str


@dataclass(frozen=True)
class AudioSetup:
    """A way to record the phone's sound, the piezo and the sync pulse."""

    name: str
    model: str
    inputs: tuple[AudioInput, ...]
    phone_stereo: bool
    piezo_input_ohms: float
    #: True when every sound channel shares one clock, so only the ESP32-S3 needs aligning.
    one_clock: bool
    line_max_vrms: float  # loudest signal a line input accepts
    price_zar: tuple[int, int]  # shops' listed range, seen on 29/12/2026
    #: Loudest signal the piezo's instrument input accepts. None: it has no such input.
    inst_max_vrms: float | None = None
    #: The sync pulse is mixed into the phone's input, for want of a third one.
    sync_on_phone_input: bool = False
    #: What the maker's own page does not state.
    unconfirmed: tuple[str, ...] = ()

    @property
    def piezo_hears_haptics(self) -> bool:
        """Whether the input is high enough for the piezo to work at 80 Hz."""
        return self.piezo_input_ohms >= 1e6


#: Full-scale output of Apple's Lightning to 3.5 mm adapter, measured by a third party.
LIGHTNING_ADAPTER_VRMS: float = 1.0


def dbu_vrms(level_dbu: float) -> float:
    """A level in dBu as volts RMS."""
    return 0.7746 * 10 ** (level_dbu / 20)


def _parallel(*ohms: float) -> float:
    return 1 / sum(1 / r for r in ohms)


@dataclass(frozen=True)
class MixerSpec:
    """Mixes the phone's left and right into one channel, and the sync pulse where it shares it.

    The sync pulse joins the mix without a resistor of its own: R6 and R7 already hold it to
    0.3 V behind 0.9 kΩ. Every figure is before the audio input loads the mix, which lowers all
    of them alike. The Lightning adapter counts as a short to ground, also while it is silent.
    """

    channel_ohms: float = 1_000.0  # R8 and R9
    sync_ohms: float = _parallel(ControlSpec.pulse_series_ohms, ControlSpec.pulse_shunt_ohms)

    @property
    def sync_volts(self) -> float:
        """Height of the sync pulse in the mix, with the phone connected and paused."""
        phone = _parallel(self.channel_ohms, self.channel_ohms)
        return ControlSpec().pulse_voltage * phone / (phone + self.sync_ohms)

    @property
    def phone_gain(self) -> float:
        """Share of each phone channel that is left in the mix, with the sync lead connected."""
        others = _parallel(self.channel_ohms, self.sync_ohms)
        return others / (others + self.channel_ohms)

    @property
    def output_ohms(self) -> float:
        """What the audio input sees looking back into the mix."""
        return _parallel(self.channel_ohms, self.channel_ohms, self.sync_ohms)


MIXER = MixerSpec()

AUDIO_SETUPS: dict[AudioSetupName, AudioSetup] = {
    AudioSetupName.ONE_BOX: AudioSetup(
        name="One box",
        model="Behringer UMC404HD",
        inputs=(
            AudioInput("Input 1, LINE", "phone left"),
            AudioInput("Input 2, LINE", "phone right"),
            AudioInput("Input 3, INST", "piezo"),
            AudioInput("Input 4, LINE", "sync pulse"),
        ),
        phone_stereo=True,
        piezo_input_ohms=1_000_000.0,  # Behringer: "Instrument in: 1 MΩ"
        one_clock=True,
        line_max_vrms=dbu_vrms(20),
        price_zar=(2_950, 3_660),
        inst_max_vrms=dbu_vrms(-3),
    ),
    AudioSetupName.SMALL_BOX: AudioSetup(
        name="Small box",
        model="Behringer UCA222",
        inputs=(
            AudioInput("Left", "phone, left and right mixed"),
            AudioInput("Right", "sync pulse"),
        ),
        phone_stereo=False,
        piezo_input_ohms=PiezoAudioSpec.sound_card_input_ohms,  # its own sound card
        one_clock=False,
        line_max_vrms=1.26,  # 2 dBV
        price_zar=(700, 899),
    ),
    # Limits: https://www.behringer.com/en/products/0805-AAR?tab=specifications, 29/12/2026.
    AudioSetupName.TWO_INPUT: AudioSetup(
        name="Two inputs",
        model="Behringer UMC202HD",
        inputs=(
            AudioInput("Input 1, LINE", "phone, left and right mixed, plus the sync pulse"),
            AudioInput("Input 2, INST", "piezo"),
        ),
        phone_stereo=False,
        piezo_input_ohms=1_000_000.0,  # Behringer: "Instrument in: 1 MΩ"
        one_clock=True,
        line_max_vrms=dbu_vrms(20),
        price_zar=(1_960, 2_485),
        inst_max_vrms=dbu_vrms(-3),
        sync_on_phone_input=True,
        unconfirmed=("size", "line input impedance", "where 48 V reaches"),
    ),
}


ESP32_PINS = Esp32SpiPins()
CONTROLS = ControlSpec()
HUB = HubSpec()
PIEZO_AUDIO = PiezoAudioSpec()
PIEZO_ADC = PiezoAdcSpec()


# --------------------------------------------------------------------------- #
# Mechanical mounting modes
# --------------------------------------------------------------------------- #


class MountingMode(StrEnum):
    """Mechanical mounting modes for the bare phone.

    Values are stored in every take, so existing ones must never be renamed.
    """

    #: Screen-down on microfibre over 20–30 mm open-cell foam. Audio/Video/Music.
    FACE_DOWN_FOAM = "face_down_foam"
    #: Screen-up on soft pads in the 3D-printed cradle. The planned main rig.
    PRINTED_CRADLE = "printed_cradle"
    #: Superseded by PRINTED_CRADLE; kept so that older takes still load.
    FACE_UP_SPLIT_CRADLE = "face_up_split_cradle"
    #: Comparison only — phone directly on the hard desk (bad, for reference).
    DIRECT_ON_DESK = "direct_on_desk"


@dataclass(frozen=True)
class MountingModeSpec:
    """Description of a mounting mode and its intended capture stimuli."""

    mode: MountingMode
    summary: str
    foam_thickness_mm: tuple[int, int] | None  # None: not a foam mount
    screen_up: bool
    used_for: tuple[str, ...]


MOUNTING_MODES: dict[MountingMode, MountingModeSpec] = {
    MountingMode.FACE_DOWN_FOAM: MountingModeSpec(
        mode=MountingMode.FACE_DOWN_FOAM,
        summary=(
            "Screen down on a clean microfibre cloth over 20–30 mm open-cell "
            "acoustic foam; sensors on the lower rear glass beside the Taptic "
            "Engine, overlapping its edge (below the MagSafe ring)."
        ),
        foam_thickness_mm=(20, 30),
        screen_up=False,
        used_for=("audio", "video", "apple_music_haptics"),
    ),
    MountingMode.PRINTED_CRADLE: MountingModeSpec(
        mode=MountingMode.PRINTED_CRADLE,
        summary=(
            "Screen-up in a 3D-printed cradle, floating on soft perimeter pads with no "
            "hard contact; sensors hang in an open cavity under the lower rear glass."
        ),
        foam_thickness_mm=None,
        screen_up=True,
        used_for=("audio", "video", "apple_music_haptics", "interactive_typing", "ios_ui_events"),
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
        screen_up=True,
        used_for=("interactive_typing", "ios_ui_events"),
    ),
    MountingMode.DIRECT_ON_DESK: MountingModeSpec(
        mode=MountingMode.DIRECT_ON_DESK,
        summary="Phone directly on a hard desk — BAD; desk chatter and damping. Comparison only.",
        foam_thickness_mm=(0, 0),
        screen_up=False,
        used_for=("comparison_only",),
    ),
}


# --------------------------------------------------------------------------- #
# Phase 2 ML target bands
# --------------------------------------------------------------------------- #


DEFAULT_MEMS: MemsSensorSpec = MEMS_PRESETS[SensorModel.ADXL345]


# --------------------------------------------------------------------------- #
# Rig geometry (exported to docs/data/rig.json for the visualiser and the CAD)
# --------------------------------------------------------------------------- #
#
# Every (x, y) below is in the *Apple frame*, in millimetres: looking at the rear
# glass, x runs from the camera-side edge (0) to the far edge (78.07) and y from the
# top (0) to the bottom (160.84). ``amh5.geometry`` converts to the scene frame.


@dataclass(frozen=True)
class Circle:
    """A circle in the Apple frame."""

    x_mm: float
    y_mm: float
    diameter_mm: float


@dataclass(frozen=True)
class Rect:
    """An axis-aligned rectangle in the Apple frame."""

    x_min_mm: float
    y_min_mm: float
    x_max_mm: float
    y_max_mm: float

    @classmethod
    def centred(cls, x: float, y: float, width: float, height: float) -> Rect:
        """Build a rectangle from its centre and size."""
        return cls(x - width / 2, y - height / 2, x + width / 2, y + height / 2)


@dataclass(frozen=True)
class EdgeFeature:
    """A button, switch or tray on a long edge, centred on the phone's depth."""

    name: str
    x_mm: float  # 0 or the phone width: which edge it sits on
    y_mm: float
    length_mm: float


@dataclass(frozen=True)
class PhoneGeometry:
    """iPhone 14 Plus outside geometry.

    Source: Apple's dimensional drawing dated 21/09/2022, sheets 1 to 3. The
    Taptic Engine is the exception: it is scaled from Apple's repair photo, ±2 mm.
    """

    width_mm: float = 78.07
    length_mm: float = 160.84
    depth_mm: float = 7.80
    glass_mm: tuple[float, float] = (75.97, 158.74)
    display_mm: tuple[float, float] = (71.13, 153.90)
    bezel_mm: float = 3.47
    #: One corner as distances in from the side edge and from the end edge (detail D).
    corner_profile_mm: tuple[tuple[float, float], ...] = (
        (0.0, 15.96),
        (0.17, 11.32),
        (1.35, 6.85),
        (4.10, 3.14),
        (8.10, 0.85),
        (12.67, 0.07),
        (17.32, 0.0),
    )
    edge_round_mm: float = 0.91  # between the side wall and the glass (detail B)
    display_cutout_mm: tuple[float, float] = (26.83, 5.60)  # camera housing: width, height
    display_cutout_radii_mm: tuple[float, float] = (0.83, 3.71)  # at the edge, at the bottom
    flat_from_edge_mm: float = 1.15  # where the flat part of the front starts
    #: Edge of the housing (detail B): distance from mid-depth, distance in from the side.
    edge_profile_mm: tuple[tuple[float, float], ...] = (
        (2.71, 0.0),
        (3.14, 0.01),
        (3.55, 0.14),
        (3.79, 0.49),
        (3.82, 0.91),
    )
    receiver_mm: tuple[float, float, float] = (11.95, 1.38, 1.74)  # width, height, centre y
    camera_plateau: Rect = Rect(1.28, 1.28, 36.57, 36.57)  # printed as 1.28 on both axes
    camera_plateau_inner: Rect = Rect(3.88, 3.88, 33.97, 33.97)  # top of its sloped edge
    camera_plateau_height_mm: float = 1.85  # above the rear glass
    camera_lens_height_mm: float = 3.42  # above the rear glass
    cameras: tuple[Circle, ...] = (Circle(12.55, 12.55, 14.38), Circle(25.30, 25.30, 14.38))
    flash: Circle = Circle(26.97, 10.87, 6.28)
    rear_mic: Circle = Circle(11.29, 26.56, 2.10)
    edge_features: tuple[EdgeFeature, ...] = (
        EdgeFeature("ring_silent_switch", 78.07, 31.98, 5.92),
        EdgeFeature("volume_up", 78.07, 45.43, 11.84),
        EdgeFeature("volume_down", 78.07, 59.63, 11.84),
        EdgeFeature("sim_tray", 78.07, 110.70, 15.94),
        EdgeFeature("side_button", 0.0, 52.53, 18.34),
    )
    #: How far each stands out from the side wall, and its width across the phone's depth.
    #: The switch's width is that of its pocket. The SIM tray is flush.
    edge_feature_out_mm: tuple[float, ...] = (0.60, 0.45, 0.45, 0.0, 0.45)
    edge_feature_width_mm: tuple[float, ...] = (2.35, 3.31, 3.31, 2.56, 3.31)
    #: Plastic antenna gaps in both long side walls: from, to. Read off, not dimensioned.
    antenna_bands_y_mm: tuple[tuple[float, float], ...] = ((16.0, 17.3), (143.4, 144.7))
    # Bottom edge. Apple measures these from the far edge; here x = 78.07 - value.
    # Its figures for the holes, 20.16 to 28.46 and 49.62 to 62.42, are the outer edges of each
    # row; these are the centres of the first and last hole.
    lightning_x_mm: tuple[float, float] = (34.81, 43.26)  # symmetric either way
    lightning_height_mm: float = 2.70
    lightning_keepout_mm: tuple[float, float, float] = (13.65, 6.85, 14.0)  # w, h, outward
    lightning_keepout_radius_mm: float = 3.40
    bottom_port_diameter_mm: float = 1.53
    bottom_ports_mic_x_mm: tuple[float, float, int] = (50.375, 57.145, 4)  # first, last, count
    bottom_ports_speaker_x_mm: tuple[float, float, int] = (16.415, 27.685, 6)  # with mic 2
    #: Microphone 1 is the second hole of the four and microphone 2 the last of the six, counted
    #: from the volume-button side.
    bottom_mics_x_mm: tuple[float, float] = (54.888, 16.415)
    bottom_screws_x_mm: tuple[float, float] = (32.64, 45.43)
    bottom_screw_diameter_mm: float = 1.50
    taptic_engine: Rect = Rect.centred(65.0, 130.5, 15.0, 16.0)


class Material(StrEnum):
    """What a keep-out zone forbids."""

    METAL = "metal"  # any metal or other conductive material
    MAGNETIC = "magnetic"  # magnets and permeable metal such as steel


@dataclass(frozen=True)
class KeepOut:
    """One of Apple's keep-out zones. Written for cases; breaking one weakens radio
    or compass performance but does not harm the phone."""

    name: str
    shape: Rect | Circle
    forbids: tuple[Material, ...]


PHONE = PhoneGeometry()

_METAL = (Material.METAL,)
_MAGNETIC = (Material.MAGNETIC,)

#: Sheets 2 and 3 of Apple's drawing. The side-wall zone is SIDE_WALL_KEEPOUT_Y_MM.
KEEP_OUTS: tuple[KeepOut, ...] = (
    KeepOut("bottom_band", Rect(0, 146.84, 78.07, 160.84), _METAL),
    KeepOut("bottom_corner_camera_side", Rect(0, 130.01, 14.00, 160.84), _METAL),
    KeepOut("bottom_corner_far_side", Rect(64.07, 130.71, 78.07, 160.84), _METAL),
    KeepOut("top_band", Rect(0, 0, 78.07, 15.97), _METAL),
    KeepOut("top_corner_camera_side", Rect(0, 0, 14.00, 35.53), _METAL),
    KeepOut("top_corner_far_side", Rect(64.07, 0, 78.07, 25.84), _METAL),
    KeepOut("magsafe_inner", Circle(39.04, 80.42, 57.50), (Material.METAL, Material.MAGNETIC)),
    # Between MAGSAFE_SURROUND_Y_MM this zone spans the full width; below that it is this circle.
    KeepOut("magsafe_surround", Circle(39.04, 80.42, 2 * 52.49), _MAGNETIC),
    KeepOut("camera_block", Rect(0, 0, 36.57, 40.2), _MAGNETIC),  # its lower edge is read off
    KeepOut("compass", Circle(66.36, 9.88, 6.4), _MAGNETIC),  # size read off, not dimensioned
    KeepOut("patch_1", Rect.centred(43.43, 18.15, 12.52, 7.52), _METAL),
    KeepOut("patch_2", Rect.centred(57.03, 16.04, 9.40, 13.22), _METAL),
    KeepOut("patch_3", Rect.centred(59.45, 34.05, 26.87, 10.05), _METAL),
)

#: Zones that Apple says reach through the whole phone, side walls included. It gives no depth for
#: the compass; treat that one the same way to be safe.
FULL_DEPTH_ZONES: tuple[str, ...] = (
    *(z.name for z in KEEP_OUTS if z.name.startswith(("top", "bottom"))),
    "camera_block",
)
#: Full-width part of the zone around MagSafe. The upper value is read off, not dimensioned.
MAGSAFE_SURROUND_Y_MM: tuple[float, float] = (40.2, 115.52)
#: Corner radii of patch_1 to patch_3. Read off, not dimensioned.
PATCH_RADII_MM: tuple[float, ...] = (2.0, 2.0, 3.2)


@dataclass(frozen=True)
class OpticalKeepOut:
    """A cone in front of a camera or sensor that a case must leave open (sheets 2 and 3)."""

    name: str
    angle_deg: float
    #: Where the cone starts, measured from the front glass. 0 for those on the front. The rear
    #: ones start inside the camera block, below the glass that covers them.
    base_depth_mm: float
    #: How far out the drawing follows it, where it says so.
    reach_mm: float | None = None
    base_mm: float | None = None  # width at its start. Read off for the rear cameras


OPTICAL_KEEP_OUTS: tuple[OpticalKeepOut, ...] = (
    OpticalKeepOut("front_camera", 90.0, 0.0, 3.47, 25.36),
    OpticalKeepOut("ambient_light", 120.0, 0.0, 0.88, 9.44),
    OpticalKeepOut("rear_camera_1", 129.61, 8.51, None, 2.9),
    OpticalKeepOut("rear_camera_2", 80.25, 8.76, None, 4.3),
    OpticalKeepOut("flash_inner", 112.01, 9.05, 11.11 - 9.05, 6.28),
    OpticalKeepOut("flash_outer", 157.00, 11.11, None, None),
    OpticalKeepOut("patch_1", 80.0, 7.80, None, 7.52),
    OpticalKeepOut("patch_2", 80.0, 7.80, None, 13.22),
    OpticalKeepOut("patch_3", 120.0, 7.80, None, 10.05),
)
#: Apple gives no length for the rear cones. Ours are cut off this far from the front glass.
CONE_CUT_MM: float = 13.0
#: Front keep-outs of detail E, in the front view's own frame: x from the left of the screen.
FRONT_CAMERA_ZONE: Rect = Rect.centred(39.04, 5.32, 25.36, 5.70)
AMBIENT_LIGHT_ZONE: Rect = Rect(52.43 - 12.49, 6.94, 52.43, 6.94 + 6.68)
RECEIVER_ZONE: Rect = Rect(39.04 - 11.70 / 2, 1.05, 39.04 + 11.70 / 2, 1.05 + 1.38)

#: Side wall on the side-button edge (x = 0): no metal between these y values.
SIDE_WALL_KEEPOUT_Y_MM: tuple[float, float] = (103.09 - 12.55, 103.09 + 12.55)
SIDE_WALL_KEEPOUT_WIDTH_MM: float = 5.26


@dataclass(frozen=True)
class PartSpec:
    """A real part of the rig. ``size_mm`` is (length, width, height)."""

    name: str
    size_mm: tuple[float, float, float] | None  # None: measure the real part
    mass_g: float | None = None
    #: True once the part in hand has been measured with callipers.
    measured: bool = False
    notes: str = ""


PARTS: dict[str, PartSpec] = {
    "esp32": PartSpec(
        "ESP32-S3-N16R8 dev board, two USB-C",
        (62.74, 25.40, 1.6),
        notes=(
            "Size and 22.86 header row spacing are Espressif's DevKitC-1. Clones vary: "
            "measure the board in hand."
        ),
    ),
    "breadboard": PartSpec("830-point breadboard", (165.1, 54.6, 8.5), notes="63 rows"),
    "adxl345": PartSpec("ADXL345 breakout (Adafruit 1231)", (25.0, 19.0, 3.1), 1.27),
    "lis3dh": PartSpec("LIS3DH breakout (Adafruit 2809)", (20.6, 20.3, 2.6), 1.5),
    "piezo": PartSpec("Piezo disc (Murata 7BB-27-4 class)", (27.0, 27.0, 0.54)),
    "c1": PartSpec("1 µF film capacitor (WIMA MKS2 class)", (7.2, 5.0, 10.0), notes="5.0 pitch"),
    "schottky": PartSpec("1N5819 (DO-41)", (5.2, 2.7, 2.7)),
    "resistor": PartSpec("1/4 W resistor", None),
    "trs_plug": PartSpec("3.5 mm TRS screw-terminal plug", None),
    "soundcard": PartSpec("USB sound card", None),
    "lightning_adapter": PartSpec(
        "Lightning to 3.5 mm adapter",
        (82.0, 8.75, 7.0),
        notes="From photos of the owner's own part, not callipers. Every piece is in ADAPTER.",
    ),
    "sensor_connector": PartSpec(
        "JST XH plugs with side-entry headers, 6-way and 2-way",
        (17.4, 14.5, 6.1),  # the 6-way pair: across, along the wires, high
        notes="2.5 pitch, 3 A, for 30 to 22 AWG wire. Length when joined is an assumption.",
    ),
    "hub_breadboard": PartSpec("170-point mini breadboard", (47.0, 35.0, 8.5), notes="17 rows"),
    "fuse": PartSpec("Bourns MF-R005 resettable fuse", (8.0, 3.1, 8.3), notes="5.1 pitch"),
    "button": PartSpec(
        "12 mm soft tactile switch with cap",
        (12.0, 12.0, 7.3),
        notes="Silent or soft type: a click would be recorded. Size without the cap.",
    ),
    "pod_connector": PartSpec(
        "JST XH plug with side-entry header, 4-way", (12.4, 14.5, 6.1), notes="2.5 pitch"
    ),
    "led": PartSpec("3 mm green LED", (3.0, 3.0, 5.0)),
    "sync_socket": PartSpec("3.5 mm panel socket", None),
    "umc404hd": PartSpec("Behringer UMC404HD", (292.0, 130.0, 46.0), 1200.0),
    "uca222": PartSpec("Behringer UCA222", (88.0, 60.0, 22.0), 100.0),
    "umc202hd": PartSpec(
        "Behringer UMC202HD",
        (170.0, 124.0, 46.0),
        500.0,
        notes="Size and mass from a shop's listing. Behringer's page gives neither: assumed.",
    ),
    "perfboard": PartSpec("Perfboard, 2.54 pitch", None),
}


@dataclass(frozen=True)
class AdapterSpec:
    """The owner's own Apple Lightning to 3.5 mm adapter, piece by piece from the phone outwards.

    Read from photos beside a steel ruler, not measured with callipers: about 1 to 2 mm per piece
    and 3 mm overall. Gate 1 of ``hardware/BENCH_CHECKS.md`` replaces these figures.
    """

    tip_mm: float = 6.0  # the metal tip, inside the phone
    housing_mm: float = 15.0
    housing_width_mm: float = 8.75  # 8.5 to 9
    phone_sleeve_mm: float = 5.5
    cable_mm: float = 28.5  # the only part that bends
    socket_sleeve_mm: float = 6.0
    body_mm: float = 21.0  # the round socket
    sleeve_diameter_mm: float = 3.5
    cable_diameter_mm: float = 2.0
    body_diameter_mm: float = 7.0
    #: Not measured at all: assumptions, for the drawing only.
    housing_thick_mm: float = 5.0
    tip_width_mm: float = 6.7
    tip_thick_mm: float = 1.5
    assumed: tuple[str, ...] = ("housing thickness", "tip width", "tip thickness")
    #: The saddle has to take any adapter between these overall lengths.
    overall_range_mm: tuple[float, float] = (78.0, 86.0)
    #: How far short of full stretch the socket is set by hand, so that the cable never pulls:
    #: the aim, and the range allowed. Any more, and the cable bends tighter than 4 mm.
    slack_mm: float = 4.0
    slack_range_mm: tuple[float, float] = (3.0, 4.5)
    #: The plug of the audio lead that goes into it: as drawn, and the longest to allow for. Assumed.
    lead_plug_mm: tuple[float, float] = (24.0, 35.0)

    @property
    def overall_mm(self) -> float:
        """The whole adapter, laid out straight."""
        return sum(
            (self.tip_mm, self.housing_mm, self.phone_sleeve_mm, self.cable_mm,
             self.socket_sleeve_mm, self.body_mm)
        )  # fmt: skip

    def body_span_mm(
        self, overall_mm: float | None = None, slack_mm: float | None = None
    ) -> tuple[float, float]:
        """Where the socket's body starts and ends, measured straight out from the phone."""
        overall = self.overall_mm if overall_mm is None else overall_mm
        end = overall - self.tip_mm - (self.slack_mm if slack_mm is None else slack_mm)
        return end - self.body_mm, end


ADAPTER = AdapterSpec()

#: Thickness of the double-sided tape between a sensor and the glass. 3M lists its 9425
#: removable tape at 0.13 to 0.15 mm.
MOUNT_LAYER_MM: float = 0.15
#: What it replaced: four soft putty dabs, about 1 mm thick and 4.4 mm wide.
PUTTY_LAYER_MM: float = 1.0

BREADBOARD_PITCH_MM: float = 2.54


@dataclass(frozen=True)
class SensorPlacement:
    """Where the sensors sit on the rear glass, as their full envelopes."""

    name: str
    mems: Rect
    piezo: Circle
    #: Rows map sensor axes onto phone X (right, seen from the screen), Y (towards the
    #: top) and Z (out of the screen).
    sensor_to_phone: tuple[tuple[float, float, float], ...]
    notes: str = ""


#: Default placement: clear of every no-metal zone. Its parts do lie inside the
#: MagSafe surround, so nothing on them may be steel or magnetic.
PLACEMENT_A = SensorPlacement(
    name="A",
    mems=Rect.centred(54.0, 124.5, 19.0, 25.0),
    piezo=Circle(29.0, 125.0, 27.0),
    # Chip facing away from the glass, with the sensor's Y arrow towards the bottom edge.
    # The gravity check catches a flipped board but not one turned about Z, so compare
    # the arrows printed on the real board before the first take.
    sensor_to_phone=((1.0, 0.0, 0.0), (0.0, -1.0, 0.0), (0.0, 0.0, -1.0)),
    notes="27 mm piezo only: a 35 mm disc does not fit beside the MEMS board.",
)


@dataclass(frozen=True)
class CradleSpec:
    """Starting parameters of the printed cradle. All are to be tuned, none is final."""

    wall_gap_mm: float = 5.0  # phone frame to wall, filled by soft pads
    wall_mm: float = 3.0
    floor_mm: float = 3.0
    foot_mm: float = 3.0  # rubber feet: they grip the desk and let air reach the vents
    cavity_depth_mm: float = 15.0  # below the rear glass
    min_clearance_mm: float = 5.0  # sensors and wires to shell and pads
    #: Kept free of pads and shell from the top camera-side corner (Apple frame).
    camera_pocket_mm: tuple[float, float] = (38.0, 38.0)
    #: 5 mm clear of Placement A on every side.
    sensor_cavity: Rect = Rect(10.5, 106.5, 68.5, 143.5)
    button_scallop_y_mm: tuple[float, float] = (26.0, 68.0)  # edge x = 78.07
    side_button_scallop_y_mm: tuple[float, float] = (40.0, 65.0)  # edge x = 0
    #: The cradle stands alone. No other print may come this near, so that a press or a tug
    #: elsewhere cannot reach the phone through plastic.
    cradle_gap_mm: float = 20.0
    #: The phone settles this far into its foam. The walls end the larger amount below the glass.
    settle_mm: tuple[float, float] = (0.75, 1.5)
    wall_drop_mm: float = 1.5
    #: The electronics base is one plate with trays that lift out, so a board of another size
    #: costs one small reprint. The sync board lies in the strip beyond the ESP32-S3's tray.
    electronics_base_mm: tuple[float, float] = (118.4, 114.5)  # along, across
    hub_tray_mm: tuple[float, float] = (61.0, 51.0)
    esp32_tray_mm: tuple[float, float] = (78.0, 34.0)
    #: In the corner of the base furthest from the ESP32-S3's antenna.
    path_c_tray_mm: tuple[float, float] = (40.0, 49.0)
    tray_floor_mm: float = 1.6
    sync_strip_width_mm: float = 24.0
    button_pod_mm: tuple[float, float] = (46.0, 68.0)
    button_pod_lead_mm: tuple[float, float] = (300.0, 500.0)  # shortest and longest
    mixer_tray_mm: tuple[float, float] = (48.0, 50.0)  # wherever the phone is mixed to one channel
    card_tray_mm: tuple[float, float] = (96.0, 35.0)  # for the piezo's own sound card only
    foam_tape_mm: float = 1.5  # under the sync board and the mixer
    #: Fits over the bottom corner of the phone while the sensors go on, then comes off.
    jig_mm: tuple[float, float] = (45.0, 72.0)
    jig_gap_mm: float = 0.2  # play around each sensor
    #: Length of the stub between the two sensors. They nearly touch where the disc is widest, so a
    #: longer one would be 1.6 mm thin. Their outer edges and the bar below them set the place.
    jig_stub_mm: float = 4.7
    #: The hatch sits in a sloped seat, this wide at 45°, so that neither it nor the floor needs
    #: supports. At one end the slope is turned round: there the hatch hooks over the floor.
    hatch_ledge_mm: float = 2.0
    #: Two turn-buttons hold the hatch: along, across, thick. Each turns on a nylon M3 × 8 mm
    #: countersunk screw, driven up into a boss on the inside of the floor, and stays on it when open.
    hatch_button_mm: tuple[float, float, float] = (16.0, 8.0, 1.9)
    #: Where they turn (Apple frame): in the two gaps between the bottom pads.
    hatch_button_at_mm: tuple[tuple[float, float], ...] = ((24.5, 151.0), (56.0, 151.0))
    hatch_boss_mm: tuple[float, float] = (8.0, 4.0)  # across, height above the floor
    hatch_screw_mm: tuple[float, float, float] = (8.0, 5.5, 1.65)  # length, head across, head high
    esp32_post_mm: float = 2.4  # hook posts; thinner ones snap across the printed layers
    #: Behind the ESP32-S3, on the half without the USB cable: how far the wall that keeps the board
    #: in place, when that cable is pulled out, reaches from the middle to the side.
    esp32_stop_mm: tuple[float, float] = (-0.3, 12.4)
    #: Play between a board and the printed stops around it.
    board_play_mm: float = 0.4
    #: Strips of hook-and-loop tape, cut 4 mm wide, go through slots of this size.
    tie_slot_mm: tuple[float, float] = (5.0, 2.5)
    #: Rail outside the wire slot: along, across. The sensor wires are tied to it.
    wire_rail_mm: tuple[float, float] = (51.0, 8.0)
    #: Soft corner bumpers follow Apple's corner profile between these two of its points.
    #: They stop the phone sliding any way, and stay clear of the ports.
    corner_bumper_points: tuple[int, int] = (2, 5)
    side_bumper_y_mm: float = 73.2  # one more on each long edge, clear of buttons and the window
    side_bumper_length_mm: float = 8.0
    bumper_height_mm: float = 5.0
    bumper_centre_mm: float = 3.5  # above the rear glass
    sensor_mass_g: float = 6.0  # both sensors, tape and the hanging wire: assumed
    vent_slot_mm: tuple[float, float] = (44.0, 3.0)  # across, along
    vent_y_mm: tuple[float, ...] = (20.4, 32.4, 44.4, 56.4, 68.4, 80.4)
    hub_first_row_y_mm: float = 112.4  # Apple y of the hub's row 1, the first sensor wire
    #: The arm carries the Lightning adapter straight out from the port. In one piece with the
    #: cradle it would not fit the printer, so it sits on a lip: two pegs, and two nylon screws
    #: close to the wall, where they have the most leverage against a push on the arm's far end.
    arm_lip_mm: tuple[float, float] = (16.0, 34.0)  # along, across
    arm_mm: tuple[float, float] = (119.5, 30.0)
    #: Both measured straight out from the phone's bottom edge. The saddle is an open trough of soft
    #: foam: it holds the adapter's socket loosely, wherever along it the length asks for.
    arm_saddle_mm: tuple[float, float] = (56.0, 67.5)
    arm_clamp_mm: float = 122.0  # middle of the strain relief on the audio lead
    #: Soft foam under the arm's end: across, along, and as cut. It stands half a millimetre taller
    #: than its gap, so it steadies the arm while the four rubber corner feet carry the cradle.
    arm_foot_mm: tuple[float, float, float] = (12.0, 12.0, 6.5)
    #: Every way the phone can swing on its pads should fall in this band.
    pad_resonance_hz: tuple[float, float] = (10.0, 25.0)
    #: Foam pads under the rear glass (Apple frame): perimeter only, clear of the
    #: camera pocket, the three patches, the sensor cavity and the wire channel. Their sizes put the
    #: centre of support under the middle of the phone, so that it sits level. Each is at
    #: least 10 mm wide: a 15 mm tall strip any thinner bends sideways too easily.
    pads: tuple[Rect, ...] = (
        Rect(63.0, 3.0, 75.0, 26.0),
        Rect(63.0, 83.0, 75.0, 96.0),
        Rect(3.0, 44.0, 15.0, 79.0),
        Rect(3.0, 145.0, 19.0, 157.0),
        Rect(62.0, 145.0, 75.0, 157.0),
        Rect(30.0, 147.0, 50.0, 157.0),  # under the space bar: typing lifts the phone less
    )

    @property
    def bay_outside_mm(self) -> tuple[float, float]:
        """Outside (length, width) of the phone bay."""
        margin = 2 * (self.wall_gap_mm + self.wall_mm)
        return (PHONE.length_mm + margin, PHONE.width_mm + margin)

    @property
    def port_height_mm(self) -> float:
        """Middle of the Lightning port above the desk, once the phone has settled in its foam."""
        rest = self.foot_mm + self.floor_mm + self.cavity_depth_mm + PHONE.depth_mm / 2
        return rest - sum(self.settle_mm) / 2

    @property
    def modules_mm(self) -> dict[str, tuple[float, float]]:
        """Outside (length, width) of each printed module, for the printer's bed."""
        length, width = self.bay_outside_mm
        hatch = 2 * self.hatch_ledge_mm - 0.6
        cavity = self.sensor_cavity
        return {
            "phone_cradle": (length + self.arm_lip_mm[0], width),
            "cradle_arm": self.arm_mm,
            "sensor_hatch": (
                cavity.y_max_mm - cavity.y_min_mm + hatch,
                cavity.x_max_mm - cavity.x_min_mm + hatch,
            ),
            "hatch_button": self.hatch_button_mm[:2],
            "electronics_base": self.electronics_base_mm,
            "hub_tray": self.hub_tray_mm,
            "esp32_tray": self.esp32_tray_mm,
            "path_c_tray": self.path_c_tray_mm,
            "button_pod": self.button_pod_mm,
            "mixer_tray": self.mixer_tray_mm,
            "card_tray": self.card_tray_mm,
            "sensor_jig": self.jig_mm,
        }

    @property
    def height_mm(self) -> float:
        """Overall height of the walls, a little below the front glass."""
        return (
            self.foot_mm + self.floor_mm + self.cavity_depth_mm + PHONE.depth_mm - self.wall_drop_mm
        )


CRADLE = CradleSpec()


@dataclass(frozen=True)
class PrintSpec:
    """One printed piece. Its size is in :attr:`CradleSpec.modules_mm`, under the same key."""

    name: str
    label: str  # the name as marked on the piece itself
    part: str  # its entry on the page
    holds: str
    on_bed: str  # the side that lies on the printer's bed. None of them needs supports
    quantity: int = 1
    #: Printed the other way up from how it sits in the rig.
    flipped: bool = False


#: The bed of the owner's Bambu Lab A1. ``PRINT_BED_MM`` leaves a margin round it.
A1_BED_MM: float = 256.0

#: Every print, each with a name of its own.
PRINTS: dict[str, PrintSpec] = {
    "phone_cradle": PrintSpec(
        "Phone cradle",
        "PHONE CRADLE",
        "cradle_shell",
        "The phone, on foam. The slot for the sensor wires is open at the top",
        "Floor down",
    ),
    "cradle_arm": PrintSpec(
        "Cradle arm",
        "CRADLE ARM",
        "cradle_arm",
        "The Lightning adapter in a foam saddle, and the audio lead at its end",
        "Flat underside down",
    ),
    "sensor_hatch": PrintSpec(
        "Sensor hatch",
        "SENSOR HATCH",
        "cradle_hatch",
        "Closes the opening under the sensors",
        "Outside face down",
    ),
    "hatch_button": PrintSpec(
        "Hatch button",
        "BUTTON",
        "hatch_buttons",
        "Turns over the hatch to hold it shut",
        "Plain face down, countersink up",
        quantity=2,
        flipped=True,
    ),
    "electronics_base": PrintSpec(
        "Electronics base",
        "ELECTRONICS BASE",
        "electronics_base",
        "Its trays and the sync board",
        "Floor down",
    ),
    "hub_tray": PrintSpec(
        "Hub tray", "HUB TRAY", "hub_tray", "The breadboard, later the soldered board", "Floor down"
    ),
    "esp32_tray": PrintSpec("ESP32 tray", "ESP32 TRAY", "esp32_tray", "The ESP32-S3", "Floor down"),
    "path_c_tray": PrintSpec(
        "Path C tray",
        "PATH C TRAY",
        "path_c_tray",
        "The Path C board, away from the ESP32-S3's antenna",
        "Floor down",
    ),
    "button_pod": PrintSpec(
        "Button pod",
        "BUTTON POD",
        "button_pod",
        "SYNC, MARK and the light. Stands on its own",
        "Floor down",
    ),
    "mixer_tray": PrintSpec("Mixer tray", "MIXER TRAY", "mixer_tray", "The mixer", "Floor down"),
    "card_tray": PrintSpec(
        "Card tray", "CARD TRAY", "card_tray", "The USB sound card", "Floor down"
    ),
    "sensor_jig": PrintSpec(
        "Sensor jig",
        "SENSOR JIG",
        "sensor_jig",
        "Nothing: it sets both sensors in place, and comes off before a take",
        "Flat plate down, hooks up",
    ),
}

#: Tightest bend allowed in the drawn wires and cables, away from soldered joints.
MIN_WIRE_BEND_MM: float = 4.0
MIN_CABLE_BEND_MM: float = 10.0

#: Usable bed of the owner's printer, a Bambu Lab A1 (256 × 256), less a margin for a brim.
PRINT_BED_MM: float = 246.0


@dataclass(frozen=True)
class SimulationSpec:
    """Timing of the visualiser's *simulated* events. Illustrative, not measured."""

    click_hz: float = 150.0
    finger_contact_s: float = 0.12  # fingertip reaches the glass
    typing_click_delay_s: float = 0.06  # from contact to the Taptic response
    scope_window_s: float = 0.5
    take_window_s: float = 3.0  # long enough for a whole miniature take, both taps included


SIMULATION = SimulationSpec()


# --------------------------------------------------------------------------- #
# Connections (exported to docs/data/netlist.json)
# --------------------------------------------------------------------------- #

#: ESP32-S3-DevKitC-1 v1.1 headers, pin 1 first (Espressif user guide). With the
#: antenna at the top, J1 is the left header.
ESP32_HEADERS: dict[str, tuple[str, ...]] = {
    "J1": tuple("3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V G".split()),
    "J3": tuple("G TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 G G".split()),
}


@dataclass(frozen=True)
class Net:
    """One connection. Endpoints are ``part.pin``."""

    name: str
    path: str  # "A", "B", "C", "audio" or "sync"
    ends: tuple[str, ...]
    colour: str
    #: The audio setups that have this connection. Empty: all of them.
    setups: frozenset[AudioSetupName] = frozenset()
    #: Draw a wire from the first end to each other one, as in a Y-cable, not end to end.
    star: bool = False

    def in_setup(self, setup: AudioSetupName) -> bool:
        """Whether the connection exists in *setup*."""
        return not self.setups or setup in self.setups

    @property
    def carries(self) -> str:
        """The signals that travel along it, as the page's path letters.

        A is the motion data, B and C the piezo (to an audio input or to the ESP32-S3), P the
        phone's sound and S the SYNC press. Grounds, supplies, the light and the MARK button
        carry none of these.
        """
        if self.name in _ALSO_CARRIES:
            return _ALSO_CARRIES[self.name]
        if self.colour == "black" or self.name.startswith(("3V3", "LED", "BTN_MARK")):
            return ""
        return {"audio": "P", "sync": "S"}.get(self.path, self.path)


#: What carries more than one signal. A USB cable takes whatever its box records, and the
#: ESP32-S3 also reports each press.
_ALSO_CARRIES = {
    "USB_DATA": "ACS",
    "USB_AUDIO": "B",
    "USB_UCA": "PS",
    "USB_UMC": "BPS",
    "USB_UMC202": "BPS",
    "PHONE_MIX_TWO": "PS",
}


_ONE = frozenset({AudioSetupName.ONE_BOX})
_SMALL = frozenset({AudioSetupName.SMALL_BOX})
_TWO = frozenset({AudioSetupName.TWO_INPUT})
#: The piezo as far as the hub's edge. What follows depends on the audio box.
_PIEZO_HOT = ("piezo.ceramic", "hub_b.1", "r1.1", "d3.anode", "d4.cathode")
_PIEZO_COLD = ("piezo.brass", "hub_b.2", "r1.2", "d3.cathode", "d4.anode", "hub.shield")


#: Path B and Path C are alternatives: one piezo must never feed both at once.
#: No two wires share a header pin: a breadboard leaves one free hole beside each.
NETLIST: tuple[Net, ...] = (
    # hub_a is the 6-way sensor plug, hub_b the 2-way piezo plug. Nets ending in _S are the
    # sensor's side of the fuse or of a series resistor.
    Net("3V3", "A", ("esp32.J1-1", "f1.1"), "red"),
    Net("3V3_S", "A", ("f1.2", "c2.1", "c3.1", "hub_a.6", "mems.VIN"), "red"),
    Net("GND", "A", ("esp32.J1-22", "hub.gnd", "c2.2", "c3.2", "hub_a.1", "mems.GND"), "black"),
    Net("SCK", "A", ("esp32.J1-18", "r10.1"), "orange"),
    Net("SCK_S", "A", ("r10.2", "hub_a.3", "mems.SCL"), "orange"),
    Net("MOSI", "A", ("esp32.J1-17", "r11.1"), "blue"),
    Net("MOSI_S", "A", ("r11.2", "hub_a.4", "mems.SDA"), "blue"),
    Net("MISO", "A", ("esp32.J1-19", "r12.1"), "green"),
    Net("MISO_S", "A", ("r12.2", "hub_a.2", "mems.SDO"), "green"),
    Net("CS", "A", ("esp32.J1-16", "r13.1"), "purple"),
    Net("CS_S", "A", ("r13.2", "hub_a.5", "mems.CS"), "purple"),
    Net("USB_DATA", "A", ("esp32.USB", "laptop.USB_1"), "cable"),
    Net("PIEZO+", "B", (*_PIEZO_HOT, "c1.1"), "red", _SMALL),
    Net("PIEZO-", "B", (*_PIEZO_COLD, "trs.sleeve"), "black", _SMALL),
    Net("MIC", "B", ("c1.2", "hub.mic", "trs.tip"), "white", _SMALL),
    Net("USB_AUDIO", "B", ("soundcard.USB", "laptop.USB_2"), "cable", _SMALL),
    # An instrument input takes the piezo as it is. No C1, no sound card.
    Net("PIEZO+_ONE", "B", (*_PIEZO_HOT, "hub.inst", "umc.in3_tip"), "red", _ONE),
    Net("PIEZO-_ONE", "B", (*_PIEZO_COLD, "umc.in3_sleeve"), "black", _ONE),
    Net("PIEZO+_TWO", "B", (*_PIEZO_HOT, "hub.inst", "umc202.in2_tip"), "red", _TWO),
    Net("PIEZO-_TWO", "B", (*_PIEZO_COLD, "umc202.in2_sleeve"), "black", _TWO),
    # Path C: the piezo's plug moves from the hub to a socket on the Path C board, hub_c.
    Net("NODE_A", "C", ("piezo.ceramic", "hub_c.1", "r2.2", "r3.1", "r4.1"), "red"),
    Net("ADC", "C", ("r4.2", "d1.anode", "d2.cathode", "esp32.J1-4"), "yellow"),
    Net("3V3_C", "C", ("esp32.J1-2", "r2.1", "d1.cathode"), "red"),
    Net("GND_C", "C", ("piezo.brass", "hub_c.2", "r3.2", "d2.anode", "esp32.J3-1"), "black"),
    Net("AUDIO_OUT", "audio", ("phone.lightning", "lightning_adapter.plug"), "cable"),
    # Sound from the phone. *phone_plug* is the 3.5 mm plug that goes into the adapter.
    Net("PHONE_L_ONE", "audio", ("phone_plug.tip", "umc.in1_tip"), "white", _ONE),
    Net("PHONE_R_ONE", "audio", ("phone_plug.ring", "umc.in2_tip"), "red", _ONE),
    Net(
        "PHONE_GND_ONE",
        "audio",
        ("phone_plug.sleeve", "umc.in1_sleeve", "umc.in2_sleeve"),
        "black",
        _ONE,
        star=True,
    ),
    Net("USB_UMC", "audio", ("umc.USB", "laptop.USB_2"), "cable", _ONE),
    # With a mixer: a 3.5 mm lead with a plug at each end, from the adapter to the mixer's socket.
    Net("PHONE_L", "audio", ("phone_plug.tip", "mixer_plug.tip"), "white", _SMALL | _TWO),
    Net("PHONE_R", "audio", ("phone_plug.ring", "mixer_plug.ring"), "red", _SMALL | _TWO),
    Net("PHONE_GND", "audio", ("phone_plug.sleeve", "mixer_plug.sleeve"), "black", _SMALL | _TWO),
    Net("MIX_L", "audio", ("mixer_in.tip", "r8.1"), "white", _SMALL | _TWO),
    Net("MIX_R", "audio", ("mixer_in.ring", "r9.1"), "red", _SMALL | _TWO),
    Net("PHONE_MIX", "audio", ("r8.2", "r9.2", "uca.left"), "green", _SMALL),
    Net("MIX_GND", "audio", ("mixer_in.sleeve", "mixer.gnd", "uca.left_gnd"), "black", _SMALL),
    Net("USB_UCA", "audio", ("uca.USB", "laptop.USB_3"), "cable", _SMALL),
    # Two inputs: the sync pulse joins the phone's sound in the mixer, by way of a socket of its own.
    Net(
        "PHONE_MIX_TWO",
        "audio",
        ("mixer_sync.tip", "r8.2", "r9.2", "umc202.in1_tip"),
        "green",
        _TWO,
    ),
    Net(
        "MIX_GND_TWO",
        "audio",
        ("mixer_in.sleeve", "mixer_sync.sleeve", "mixer.gnd", "umc202.in1_sleeve"),
        "black",
        _TWO,
    ),
    Net("USB_UMC202", "audio", ("umc202.USB", "laptop.USB_2"), "cable", _TWO),
    # Buttons, light and sync pulse. *sync* is the socket on the electronics base; *pod* is the
    # 4-way plug of the button pod. Its resistors stay on the base, next to the pins they protect.
    Net("BTN_SYNC", "sync", ("esp32.J1-5", "r14.1"), "yellow"),
    Net("BTN_SYNC_S", "sync", ("r14.2", "pod.2", "sw1.1"), "yellow"),
    Net("BTN_MARK", "sync", ("esp32.J1-6", "r15.1"), "blue"),
    Net("BTN_MARK_S", "sync", ("r15.2", "pod.3", "sw2.1"), "blue"),
    Net("LED", "sync", ("esp32.J1-7", "r5.1"), "green"),
    Net("LED_A", "sync", ("r5.2", "pod.4", "led1.anode"), "green"),
    Net("PULSE", "sync", ("esp32.J1-8", "r6.1"), "orange"),
    Net("SYNC", "sync", ("r6.2", "r7.1", "sync.tip"), "purple"),
    Net(
        "GND_BTN",
        "sync",
        ("esp32.J3-22", "base.gnd", "pod.1", "led1.cathode", "sw2.2", "sw1.2"),
        "black",
    ),
    Net("GND_SYNC", "sync", ("esp32.J3-21", "r7.2", "sync.sleeve"), "black"),
    Net("SYNC_ONE", "sync", ("sync_plug.tip", "umc.in4_tip"), "purple", _ONE),
    Net("SYNC_GND_ONE", "sync", ("sync_plug.sleeve", "umc.in4_sleeve"), "black", _ONE),
    Net("SYNC_SMALL", "sync", ("sync_plug.tip", "uca.right"), "purple", _SMALL),
    Net("SYNC_GND_SMALL", "sync", ("sync_plug.sleeve", "uca.right_gnd"), "black", _SMALL),
    Net("SYNC_TWO", "sync", ("sync_plug.tip", "mixer_sync_plug.tip"), "purple", _TWO),
    Net("SYNC_GND_TWO", "sync", ("sync_plug.sleeve", "mixer_sync_plug.sleeve"), "black", _TWO),
)


# --------------------------------------------------------------------------- #
# Builds: the combinations of audio box, piezo path and sensor board on offer
# --------------------------------------------------------------------------- #


class BuildName(StrEnum):
    """The builds, in the order of preference. Values appear in links to the page."""

    UMC202HD = "umc202hd"
    UCA222_ESP32 = "uca222-esp32"
    UCA222_CARD = "uca222-card"
    UMC404HD = "umc404hd"


@dataclass(frozen=True)
class Build:
    """One complete way to build the rig."""

    title: str
    line: str  # what sets it apart
    audio: AudioSetupName
    piezo_path: str  # "B": to an audio input. "C": to the ESP32-S3
    #: Every build starts on the breadboard. Solder it before recording anything that counts.
    hub_board: str = "breadboard"

    @property
    def paths(self) -> str:
        """The path letters that the page switches on."""
        return f"A{self.piezo_path}PS"

    @property
    def sound_card(self) -> bool:
        """Whether the piezo needs a USB sound card of its own."""
        return self.piezo_path == "B" and not AUDIO_SETUPS[self.audio].piezo_hears_haptics

    @property
    def nets(self) -> tuple[Net, ...]:
        """Every connection of this build. Path B and Path C never appear together."""
        other = "C" if self.piezo_path == "B" else "B"
        return tuple(n for n in NETLIST if n.in_setup(self.audio) and n.path != other)

    @property
    def prints(self) -> tuple[str, ...]:
        """The printed modules this build needs."""
        optional = {
            "mixer_tray": not AUDIO_SETUPS[self.audio].phone_stereo,
            "card_tray": self.sound_card,
            "path_c_tray": self.piezo_path == "C",
        }
        return tuple(name for name in CRADLE.modules_mm if optional.get(name, True))

    @property
    def drawings(self) -> tuple[str, ...]:
        """Its circuit drawings, by file name."""
        audio = f"audio-{self.audio.value.replace('_', '-')}"
        piezo = {True: ("path-b-piezo-audio",), False: ()}[self.sound_card]
        if self.piezo_path == "C":
            piezo = ("path-c-piezo-adc",)
        return ("path-a-mems-spi", audio, *piezo, "buttons-and-sync")


BUILDS: dict[BuildName, Build] = {
    BuildName.UMC202HD: Build(
        "UMC202HD",
        "Phone and sync mixed on input 1, piezo on input 2. One sound clock.",
        AudioSetupName.TWO_INPUT,
        "B",
    ),
    BuildName.UCA222_ESP32: Build(
        "UCA222 + ESP32",
        "The ESP32-S3 records the piezo, in step with the motion. No sound card.",
        AudioSetupName.SMALL_BOX,
        "C",
    ),
    BuildName.UCA222_CARD: Build(
        "UCA222 + card",
        "The piezo has its own USB sound card: onsets only, and a second sound clock.",
        AudioSetupName.SMALL_BOX,
        "B",
    ),
    BuildName.UMC404HD: Build(
        "UMC404HD",
        "Phone in stereo, piezo and sync each on an input. No mixer. One sound clock.",
        AudioSetupName.ONE_BOX,
        "B",
    ),
}
DEFAULT_BUILD = BuildName.UMC202HD
DEFAULT_AUDIO_SETUP = BUILDS[DEFAULT_BUILD].audio

#: Pins that must be marked as hazards wherever the board is drawn.
HAZARD_PINS: dict[str, str] = {"esp32.J1-21": "5V: never connect. Directly beside GND."}
