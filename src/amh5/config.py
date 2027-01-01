"""Typed configuration for Project AMH5.

This module is the single source of truth for the verified hardware and physics
constants of the capture rig: the bare iPhone 14 Plus target device, the Taptic
Engine (LRA) behaviour, the three sensor paths (A/B/C), the mechanical
mounting modes, and the canonical project paths.

All values use metric units and UK-English spelling, matching ``CLAUDE.md``.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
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
    series resistor and dual Schottky clamping diodes (BAT54S) to 3V3 and GND,
    feeding ADC1 on GPIO 4.

    The bias source is 500 kΩ, so every 1 µA of diode leakage imbalance moves the
    midpoint by 0.5 V. The 1N5819 as drawn typically leaks 1.6 to 35 µA near 2 V, the
    BAT54S about 0.03 µA; the BAV199 is the low-leakage alternative. Measure it before
    settling on a part. The bias has two more problems, both open: it lies in the band that
    Espressif forbids on an ADC pin at start-up, and it puts steady DC on the piezo. The
    options are in ``hardware/BENCH_CHECKS.md``.
    """

    adc_gpio: int = 4
    bias_resistor_ohms: float = 1_000_000.0  # both halves of the divider
    bias_voltage: float = 1.65
    highpass_cutoff_hz: float = 19.0
    series_resistor_ohms: float = 10_000.0
    clamp_diodes: tuple[str, ...] = ("BAT54S", "1N5819")  # in order of preference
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
    #: It is slow. Bourns promises 5 s at 500 mA, and nothing at 100 mA.
    fuse_model: str = "Bourns MF-R005 or equal"
    fuse_hold_ma: float = 50.0
    fuse_trip_ma: float = 100.0
    fuse_min_ohms: float = 7.3
    fuse_new_max_ohms: float = 11.1
    fuse_max_ohms: float = 22.0
    #: How long a dead short takes to trip it, read off Bourns's typical curve.
    fuse_short_trip_s: tuple[float, float] = (2.0, 8.0)
    #: In series with SCK, MOSI, MISO and CS. Limits a wiring mistake to 15 mA, and is small
    #: enough for a 5 MHz clock.
    signal_series_ohms: float = 220.0
    supply_caps_uf: tuple[float, float] = (10.0, 0.1)  # C2, C3
    #: Two in opposite directions across the piezo: a knock can make 20–50 V.
    piezo_clamp_diode: str = "1N4148"
    board_mm: tuple[float, float] = (47.0, 35.0)  # as a 170-point breadboard: 17 rows

    @property
    def fuse_short_a(self) -> tuple[float, float]:
        """Current through a new fuse when the sensor's 3.3 V is shorted to ground."""
        return 3.3 / self.fuse_new_max_ohms, 3.3 / self.fuse_min_ohms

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
    #: What the maker does not state.
    unconfirmed: tuple[str, ...] = ()
    #: One contact of a line input to ground. The UCA222's is Behringer's. The UMC202HD's was worked
    #: out from the input circuit of a sister model, the UMC204HD, and is unconfirmed for this box.
    line_input_ohms: float | None = None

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
        line_input_ohms=27_000.0,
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
        unconfirmed=("line input impedance", "where 48 V reaches"),
        line_input_ohms=21_000.0,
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


class Basis(StrEnum):
    """Where a figure of a part comes from."""

    OFFICIAL = "official"  # printed or drawn by the maker
    SISTER = "official, sister board"  # the maker's file of a board with the same outline
    #: Scaled from a maker's drawing that carries no dimensions: about ±1 mm.
    READ_OFF = "read off"
    ASSUMED = "assumed"


@dataclass(frozen=True)
class PanelItem:
    """A socket, knob, button, light, screw or foot on one face of an audio box.

    On the front and the rear, *x* runs from the left edge of the face you look at and *y* down
    from the top of the body, without the feet. The UCA222's own faces are explained at
    :data:`AUDIO_BOXES`.
    """

    name: str
    kind: str  # one of PANEL_OUT_MM
    label: str
    x_mm: float
    y_mm: float
    wide_mm: float
    high_mm: float | None = None  # None: round
    #: For a place that is partly a guess, such as the height of the UCA222's sockets.
    basis: Basis = Basis.READ_OFF

    @property
    def size_mm(self) -> tuple[float, float]:
        """Width and height; both are the diameter of a round item."""
        return self.wide_mm, self.high_mm or self.wide_mm


#: How far each kind of item stands out from its face. No drawing shows the boxes from the side,
#: so all are assumed, apart from the UCA222's RCA sockets and its cable (read off).
PANEL_OUT_MM: dict[str, float] = {
    "combo": 2.0,
    "jack": 2.0,
    "rca": 8.7,
    "xlr": 1.5,
    "din": 1.0,
    "dc": 0.6,
    "usb_b": 0.6,
    "minijack": 0.6,
    "optical": 0.6,
    "knob": 11.0,
    "wheel": 1.0,
    "button": 2.5,
    "slide": 1.2,
    "light": 0.4,
    "lock": 0.1,
    "screw": 0.8,
    "cable": 7.0,
}


@dataclass(frozen=True)
class AudioBoxSpec:
    """An audio box as a whole, and everything on its faces.

    Sizes and mass are Behringer's own. The rest is read off its drawings, which show the front and
    the rear (or the top) only: nothing is known of the box from the side.
    """

    name: str
    size_mm: tuple[float, float, float]  # wide, deep, high, all included
    mass_g: float
    #: The body without its feet. The drawings give it, and the feet are what is left of the height.
    body_high_mm: float
    body_deep_mm: float  # without the UCA222's RCA sockets
    corner_mm: float  # radius of the corners: of the front, or of the UCA222 seen from above
    faces: dict[str, tuple[PanelItem, ...]]
    foot_mm: tuple[float, float] = (0.0, 0.0)  # middle of the feet, from each side; none: 0
    foot_wide_mm: float = 10.4
    foot_basis: Basis = Basis.READ_OFF
    rim_mm: float = 0.0  # the light edge around the front
    #: Printed lines on a face: x, and from y to y.
    lines: dict[str, tuple[tuple[float, float, float], ...]] = field(default_factory=dict)

    @property
    def foot_high_mm(self) -> float:
        """What the published height leaves for the feet."""
        return round(self.size_mm[2] - self.body_high_mm, 2)

    def item(self, face: str, name: str) -> PanelItem:
        """One item by its name."""
        return next(i for i in self.faces[face] if i.name == name)


def _channels(
    count: int, x0: float, step: float, line_y: float, pad: float, gain: tuple[float, float]
) -> tuple[PanelItem, ...]:
    """The LINE/INST and PAD buttons, the GAIN knob and the two lights of each input."""
    big = count == 2
    button = (7.4, 6.0) if big else (7.0, 5.6)
    lights = (27.6, 34.0) if big else (27.1, 33.3)
    out = []
    for i in range(count):
        n, x = i + 1, round(x0 + step * i, 1)
        out += [
            PanelItem(f"line_inst{n}", "button", "LINE / INST", x, line_y, *button),
            PanelItem(f"pad{n}", "button", "PAD", round(x + pad, 1), line_y, *button),
            PanelItem(
                f"gain{n}",
                "knob",
                f"GAIN {n}",
                round(x + gain[0], 1),
                gain[1],
                12.5 if big else 12.3,
            ),
            PanelItem(f"clip{n}", "light", "CLIP", round(x - 1.3, 1), lights[0], 2.0, 1.0),
            PanelItem(f"signal{n}", "light", "SIG", round(x - 1.3, 1), lights[1], 2.0, 1.0),
        ]
    return tuple(out)


#: The three audio boxes. Sizes and masses: Behringer's U-PHORIA Quick Start Guide of 09/11/2022,
#: page 62, and its UCA222 user manual of 13/02/2024, page 77.
#:
#: The UCA222 lies flat, and its drawing shows it from above, with the RCA sockets at the back. Its
#: ``rear`` and ``front`` are listed as that drawing shows them: *x* from the left edge **seen from
#: above with the RCA sockets away from you**. On its ``left`` side *x* runs forward from the rear
#: edge, and on its ``top`` *y* does. No drawing shows how high anything on its sides is: the middle
#: of the case is assumed.
AUDIO_BOXES: dict[str, AudioBoxSpec] = {
    "umc202hd": AudioBoxSpec(
        "Behringer UMC202HD",
        size_mm=(170.0, 125.0, 46.45),
        mass_g=500.0,
        body_high_mm=44.5,
        body_deep_mm=125.0,
        corner_mm=8.2,
        rim_mm=1.75,
        foot_mm=(20.4, 20.6),
        faces={
            "front": (
                PanelItem("input1", "combo", "INPUT 1", 23.5, 22.2, 23.4),
                PanelItem("input2", "combo", "INPUT 2", 51.7, 22.2, 23.4),
                *_channels(2, 73.5, 25.6, 15.2, 12.8, (10.2, 30.8)),
                PanelItem("monitor", "button", "DIRECT MONITOR", 129.8, 15.2, 7.4, 6.0),
                PanelItem("output", "knob", "OUTPUT", 129.8, 30.8, 12.5),
                PanelItem("power", "light", "POWER", 141.4, 27.6, 2.0, 1.0),
                PanelItem("phantom_light", "light", "+48 V", 141.4, 34.0, 2.0, 1.0),
                PanelItem("phones_knob", "knob", "PHONES", 152.9, 13.6, 12.5),
                PanelItem("phones", "jack", "", 152.9, 30.8, 11.2),
            ),
            "rear": (
                PanelItem("usb", "usb_b", "USB", 33.7, 31.9, 11.5, 10.2),
                PanelItem("phantom", "slide", "+48 V", 94.0, 30.2, 9.8, 4.0),
                PanelItem("lock", "lock", "", 94.0, 16.2, 7.4, 3.3),
                PanelItem("output2", "jack", "2 (R)", 128.0, 30.7, 10.2),
                PanelItem("output1", "jack", "1 (L)", 146.0, 30.7, 10.2),
                PanelItem("screw1", "screw", "", 5.0, 24.5, 5.7),
                PanelItem("screw2", "screw", "", 85.0, 5.3, 5.7),
                PanelItem("screw3", "screw", "", 165.0, 24.5, 5.7),
            ),
        },
        lines={
            "front": tuple((x, 3.0, 41.4) for x in (67.1, 92.7, 118.3)),
            "rear": ((82.1, 17.0, 37.6), (105.8, 17.0, 37.6)),
        },
    ),
    "umc404hd": AudioBoxSpec(
        "Behringer UMC404HD",
        size_mm=(292.0, 130.0, 45.81),
        mass_g=1200.0,
        body_high_mm=43.9,
        body_deep_mm=130.0,
        corner_mm=8.2,
        rim_mm=1.9,
        foot_mm=(20.4, 20.6),
        foot_basis=Basis.ASSUMED,  # its drawing leaves the feet out
        faces={
            "front": (
                *(
                    PanelItem(f"input{n}", "combo", f"INPUT {n}", x, 22.0, 23.4)
                    for n, x in enumerate((23.5, 51.5, 79.4, 107.4), start=1)
                ),
                *_channels(4, 130.3, 25.4, 14.6, 12.6, (10.2, 30.0)),
                PanelItem("mono", "button", "STEREO / MONO", 231.9, 14.6, 7.0, 5.7),
                PanelItem("midi_in_light", "light", "IN", 231.9, 27.1, 2.0, 1.0),
                PanelItem("midi_out_light", "light", "OUT", 231.9, 33.3, 2.0, 1.0),
                PanelItem("mix", "knob", "MIX", 245.8, 13.0, 12.3),
                PanelItem("main_out", "knob", "MAIN OUT", 245.8, 30.0, 12.3),
                PanelItem("monitor", "button", "MONITOR A / B", 260.9, 14.6, 7.0, 5.7),
                PanelItem("power", "light", "POWER", 261.0, 27.1, 2.0, 1.0),
                PanelItem("phantom_light", "light", "+48 V", 261.0, 33.3, 2.0, 1.0),
                PanelItem("phones_knob", "knob", "PHONES", 275.0, 13.0, 12.3),
                PanelItem("phones", "jack", "", 275.0, 30.8, 11.0),
            ),
            "rear": (
                PanelItem("power_in", "dc", "DC IN", 15.3, 30.9, 8.0, 9.8),
                PanelItem("usb", "usb_b", "USB", 33.2, 31.0, 11.1, 9.8),
                PanelItem("midi_out", "din", "MIDI OUT", 56.1, 26.4, 15.9),
                PanelItem("midi_in", "din", "MIDI IN", 77.1, 26.4, 15.9),
                PanelItem("phantom", "slide", "+48 V", 101.3, 29.6, 9.7, 4.0),
                PanelItem("lock", "lock", "", 100.0, 15.6, 7.2, 3.2),
                PanelItem("play3", "jack", "3 / L", 120.4, 14.0, 10.2),
                PanelItem("play4", "jack", "4 / R", 120.4, 30.1, 10.2),
                PanelItem("play3_rca", "rca", "", 136.2, 14.4, 8.0),
                PanelItem("play4_rca", "rca", "", 136.2, 29.9, 8.0),
                PanelItem("play1_rca", "rca", "", 150.3, 14.4, 8.0),
                PanelItem("play2_rca", "rca", "", 150.3, 29.9, 8.0),
                PanelItem("play1", "jack", "1 / L", 166.1, 14.0, 10.2),
                PanelItem("play2", "jack", "2 / R", 166.1, 30.1, 10.2),
                PanelItem("main_l", "jack", "L", 183.1, 14.0, 10.2),
                PanelItem("main_r", "jack", "R", 183.1, 30.1, 10.2),
                PanelItem("main_r_xlr", "xlr", "MAIN R", 206.9, 23.5, 21.5),
                PanelItem("main_l_xlr", "xlr", "MAIN L", 232.8, 23.5, 21.5),
                PanelItem("insert3", "jack", "3", 254.8, 14.0, 10.2),
                PanelItem("insert4", "jack", "4", 254.8, 30.1, 10.2),
                PanelItem("insert1", "jack", "1", 272.9, 14.0, 10.2),
                PanelItem("insert2", "jack", "2", 272.9, 30.1, 10.2),
                PanelItem("screw1", "screw", "", 143.5, 22.1, 5.7),
            ),
        },
        lines={
            "front": tuple((x, 3.0, 40.8) for x in (123.8, 149.2, 174.6, 199.9, 225.6)),
            "rear": tuple((x, 5.4, 38.8) for x in (111.7, 175.0, 247.9)),
        },
    ),
    "uca222": AudioBoxSpec(
        "Behringer UCA222",
        size_mm=(88.0, 60.0, 22.0),
        mass_g=100.0,
        body_high_mm=22.0,
        body_deep_mm=51.3,
        corner_mm=5.0,
        faces={
            "rear": (
                PanelItem("monitor", "slide", "MONITOR", 16.8, 11.0, 5.0, 2.4, Basis.ASSUMED),
                PanelItem("input_l", "rca", "INPUT L", 34.0, 11.0, 8.2),
                PanelItem("input_r", "rca", "INPUT R", 48.7, 11.0, 8.2),
                PanelItem("output_l", "rca", "OUTPUT L", 61.9, 11.0, 8.2),
                PanelItem("output_r", "rca", "OUTPUT R", 76.7, 11.0, 8.2),
            ),
            "front": (
                PanelItem("optical", "optical", "OPTICAL", 34.1, 11.0, 9.5, 9.0, Basis.ASSUMED),
                PanelItem("phones", "minijack", "PHONES", 49.4, 11.0, 6.0, None, Basis.ASSUMED),
                PanelItem("volume", "wheel", "VOLUME", 69.4, 11.0, 16.0, 3.0, Basis.ASSUMED),
            ),
            "left": (PanelItem("usb", "cable", "USB", 34.8, 11.0, 4.2),),
            "top": (PanelItem("power", "light", "USB", 25.1, 36.2, 3.0),),
        },
    ),
}


@dataclass(frozen=True)
class PlugPiece:
    """One length of a plug, from its tip to its cable. Round, unless ``high_mm`` is given."""

    name: str
    long_mm: float
    across_mm: tuple[float, float]  # at its start and at its end
    high_mm: float | None = None


@dataclass(frozen=True)
class PlugSpec:
    """One documented plug. Overall sizes are printed by the maker; the pieces are read off."""

    example: str
    pieces: tuple[PlugPiece, ...]
    #: How many of the pieces go into the socket.
    inside: int
    overall_mm: float  # as the maker prints it
    diameter_mm: float  # its handle, as the maker prints it
    cable_mm: tuple[float, float]  # thinnest and thickest cable that it grips
    source: str

    @property
    def outside_mm(self) -> float:
        """How far it stands out of its socket."""
        return round(sum(p.long_mm for p in self.pieces[self.inside :]), 2)


#: The sum of the pieces is the maker's overall length. A test checks it.
AUDIO_PLUGS: dict[str, PlugSpec] = {
    "jack": PlugSpec(
        "Neutrik NP2X, 6.35 mm mono",
        (
            PlugPiece("finger", 30.7, (6.29, 6.29)),
            PlugPiece("shoulder", 1.1, (8.9, 8.9)),
            PlugPiece("body", 28.1, (13.0, 13.5)),
            PlugPiece("ribs", 11.7, (14.3, 14.3)),
            PlugPiece("collar", 10.7, (14.5, 14.5)),
            PlugPiece("sleeve", 9.7, (11.8, 9.7)),
        ),
        1,
        92.0,
        14.5,
        (4.0, 7.0),
        "https://www.neutrik.com/media/8522/download/np2x-1.pdf",
    ),
    "rca": PlugSpec(
        "REAN NYS352, RCA",
        (
            PlugPiece("pin", 8.2, (3.2, 3.2)),
            PlugPiece("ring", 5.7, (8.9, 9.6)),
            PlugPiece("flange", 1.8, (11.2, 11.2)),
            PlugPiece("handle", 27.6, (11.3, 11.3)),
        ),
        1,  # the ring goes over the socket, down to the case
        43.3,
        11.3,
        (0.0, 7.2),
        "https://www.rean-connectors.com/media/14512/download/NYS352%28LINE%29.pdf",
    ),
    "mini": PlugSpec(
        "REAN NYS231, 3.5 mm stereo",
        (
            PlugPiece("finger", 14.15, (3.5, 3.5)),
            PlugPiece("nose", 3.0, (6.0, 6.0)),
            PlugPiece("shoulder", 1.2, (7.0, 7.0)),
            PlugPiece("rim", 0.4, (8.5, 8.5)),
            PlugPiece("handle", 23.0, (9.2, 9.2)),
        ),
        1,
        41.75,
        9.2,
        (0.0, 4.5),
        "https://www.rean-connectors.com/media/14506/download/NYS231%28LINE%29.pdf",
    ),
    "screw": PlugSpec(
        "Adafruit 2790, 3.5 mm with screws",
        (
            PlugPiece("finger", 14.2, (3.5, 3.5)),
            PlugPiece("collar", 0.4, (6.0, 6.0)),
            PlugPiece("grip", 11.8, (10.5, 17.0)),
            PlugPiece("housing", 10.0, (19.0, 19.0), 12.8),
            PlugPiece("terminals", 6.0, (15.0, 15.0), 10.0),
        ),
        1,
        42.4,
        19.0,
        (0.4, 1.3),  # each wire: 26 to 16 AWG
        "https://cdn-shop.adafruit.com/product-files/2790/C4341++3.5.pdf",
    ),
}
#: The screws of the plug above, side by side. Seen with the screws up and the finger towards you, the
#: ground is on the left and the tip on the right.
SCREW_PITCH_MM: float = 5.0


@dataclass(frozen=True)
class MiniSocketSpec:
    """The 3.5 mm socket on the sync and mixer boards: Same Sky SJ1-3523N, all printed by the maker.

    Its three pins and its four plastic pegs fall on a 2.54 mm grid within 0.12 mm.
    """

    model: str = "Same Sky SJ1-3523N"
    body_mm: tuple[float, float, float] = (12.0, 11.0, 5.0)  # across, deep, high
    nose_mm: tuple[float, float] = (6.0, 3.3)  # diameter, how far it stands out
    hole_mm: float = 3.6
    axis_mm: float = 2.5  # the hole's middle, above the board
    #: Behind the front of the body: the sleeve's pin, then the pins of tip and ring.
    pin_rows_mm: tuple[float, float] = (3.5, 8.5)
    tip_to_ring_mm: float = 10.0
    pin_mm: tuple[float, float] = (1.0, 3.0)  # wide, long
    pegs_mm: tuple[float, float, float] = (1.0, 3.5, 10.0)  # two rows, and across
    peg_diameter_mm: float = 0.9
    source: str = "https://jp.sameskydevices.com/product/resource/sj1-352xn.pdf"


MINI_SOCKET = MiniSocketSpec()


@dataclass(frozen=True)
class SwitchSpec:
    """The sizes of a 12 mm push switch. Omron's B3F-4050 clicks, so it stands in for the size only:
    no silent 12 mm switch has a drawing that we could open."""

    model: str = "Omron B3F-4050, for its size only: it clicks"
    body_mm: float = 12.0
    body_high_mm: float = 4.3
    high_mm: float = 7.3  # to the top of the plunger
    plunger_mm: float = 3.8  # square
    #: Between the pins: across, where two pins are one contact, and between the two contacts.
    pins_mm: tuple[float, float] = (12.5, 5.0)
    pin_long_mm: float = 3.5
    pegs_mm: float = 9.0  # two pegs, Ø 1.6. Cut them off: perfboard has no holes there
    cap_mm: tuple[float, float] = (12.0, 5.5)  # square, high: Omron B32-13x0
    cap_top_mm: float = 10.0  # above the board
    source: str = "https://omronfs.omron.com/en_US/ecb/products/pdf/en-b3f.pdf"


SWITCH = SwitchSpec()


@dataclass(frozen=True)
class LedSpec:
    """The status light: Kingbright WP710A10GD, 3 mm, green."""

    model: str = "Kingbright WP710A10GD"
    lens_mm: float = 2.9
    flange_mm: tuple[float, float] = (3.2, 1.0)  # across, high
    high_mm: float = 4.6  # flange and lens
    leg_pitch_mm: float = 2.54
    leg_mm: float = 0.5
    legs_long_mm: tuple[float, float] = (25.5, 27.0)  # cathode, anode
    source: str = "https://www.kingbrightusa.com/images/catalog/SPEC/WP710A10GD.pdf"


LED = LedSpec()


# --------------------------------------------------------------------------- #
# ESP32-S3 boards
# --------------------------------------------------------------------------- #

#: Headers of the ESP32-S3-DevKitC-1 v1.1, pin 1 first (Espressif user guide). With the antenna at
#: the top, J1 is the left header. Every board below has this same order, by its maker's schematic.
ESP32_HEADERS: dict[str, tuple[str, ...]] = {
    "J1": tuple("3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V G".split()),
    "J3": tuple("G TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 G G".split()),
}
HEADER_PITCH_MM: float = 2.54


@dataclass(frozen=True)
class WroomModule:
    """The ESP32-S3-WROOM-1 module, the same on every board (Espressif's drawing)."""

    size_mm: tuple[float, float, float] = (25.5, 18.0, 3.1)  # along, across, high
    pcb_mm: float = 0.8
    can_mm: tuple[float, float] = (17.6, 15.8)  # along, across
    can_from_lower_edge_mm: float = 1.05
    antenna_mm: float = 6.0  # the far end, over the full width
    #: Espressif asks for this much free space round the antenna. It matters only with radio on,
    #: and this rig sends everything over USB.
    antenna_clear_mm: float = 15.0


WROOM = WroomModule()


@dataclass(frozen=True)
class BoardItem:
    """Something on a board, seen from above with the antenna at the top.

    ``x_mm`` runs to the right from the centre line, ``y_mm`` up from the edge with the USB sockets.
    """

    name: str
    x_mm: float
    y_mm: float
    size_mm: tuple[float, float]  # across, along


@dataclass(frozen=True)
class BoardSocket:
    """A USB socket on the lower edge of a board."""

    label: str  # as printed on the board
    x_mm: float
    #: True where the ESP32-S3's own USB arrives, on GPIO 19 and 20.
    native: bool


class Esp32BoardName(StrEnum):
    """Names of the boards, also used in links."""

    YD = "yd"
    DEVKITC = "devkitc"
    WAVESHARE = "waveshare"


@dataclass(frozen=True)
class Esp32Board:
    """One ESP32-S3-N16R8 board. Every field is the maker's own printed figure, unless it is named
    in ``read_off`` (taken from the geometry of the maker's drawing) or in ``assumed``."""

    name: str
    title: str  # on the page's button
    maker: str
    line: str  # one short line on why to choose it
    size_mm: tuple[float, float, float]  # the PCB: along, across, thick
    corner_mm: float
    antenna_overhang_mm: float  # how far the module sticks out past the PCB
    row_spacing_mm: float
    first_pin_mm: float  # pin 1 to the antenna end of the PCB
    last_pin_mm: float  # pin 22 to the USB end
    connector: str  # "USB-C" or "Micro-B"
    sockets: tuple[BoardSocket, ...]
    socket_mm: tuple[float, float, float]  # across, along, high
    socket_lip_mm: float  # how far the sockets stand out past the PCB
    buttons: tuple[BoardItem, ...]
    light: BoardItem
    light_gpio: int
    regulator: BoardItem
    regulator_type: str
    uart_chip: str
    five_volt: str  # what the 5V pin does
    five_volt_feeds: bool  # True: it carries 5 V whenever USB is plugged in
    source: str
    tray_mark: str  # marked on its tray, after the name of the print
    holes_mm: tuple[float, float] | None = None  # diameter, centre to both edges
    read_off: tuple[str, ...] = ()
    assumed: tuple[str, ...] = ()

    @property
    def overall_mm(self) -> float:
        """From the lip of the sockets to the tip of the antenna."""
        return self.size_mm[0] + self.antenna_overhang_mm + self.socket_lip_mm

    @property
    def native(self) -> BoardSocket:
        """The socket for the laptop's cable."""
        return next(s for s in self.sockets if s.native)

    def pin_at(self, end: str) -> tuple[float, float]:
        """Place of a header pin such as ``J1-18``: x from the centre line, y from the USB end."""
        header, number = end.split("-")
        side = -1 if header == "J1" else 1
        up = (len(ESP32_HEADERS[header]) - int(number)) * HEADER_PITCH_MM
        return side * self.row_spacing_mm / 2, round(self.last_pin_mm + up, 2)

    @property
    def free_holes(self) -> tuple[bool, bool]:
        """Whether a breadboard (27.94 between its outer columns) leaves a hole beside J1 and J3."""
        both = self.row_spacing_mm + 2 * HEADER_PITCH_MM <= 27.95
        return True, both


ESP32_BOARDS: dict[Esp32BoardName, Esp32Board] = {
    Esp32BoardName.YD: Esp32Board(
        name="YD-ESP32-S3",
        title="YD-ESP32-S3",
        maker="VCC-GND Studio",
        line="Two USB-C sockets",
        size_mm=(57.15, 27.94, 1.6),
        corner_mm=0.0,
        antenna_overhang_mm=6.24,
        row_spacing_mm=25.40,
        first_pin_mm=1.91,
        last_pin_mm=1.91,
        connector="USB-C",
        sockets=(BoardSocket("USB", -5.97, True), BoardSocket("COM", 5.97, False)),
        socket_mm=(8.65, 8.1, 3.2),
        socket_lip_mm=0.0,
        buttons=(
            BoardItem("RST", 5.16, 33.5, (4.0, 3.0)),
            BoardItem("BOOT", 5.16, 28.2, (4.0, 3.0)),
        ),
        light=BoardItem("RGB", -5.16, 18.4, (5.0, 5.0)),
        light_gpio=48,
        regulator=BoardItem("3.3 V", -4.6, 28.6, (3.7, 6.7)),
        regulator_type="CJ6107A33GW",
        uart_chip="CH343P",
        five_volt="Takes 5 V in only. Bridging the IN-OUT pads on the board lets 5 V out as well.",
        five_volt_feeds=False,
        source="https://github.com/vcc-gnd/YD-ESP32-S3",
        tray_mark="YD",
        read_off=("sockets", "socket_mm", "buttons", "light", "regulator"),
        assumed=("thickness", "corner_mm", "socket height"),
    ),
    Esp32BoardName.DEVKITC: Esp32Board(
        name="ESP32-S3-DevKitC-1",
        title="DevKitC-1",
        maker="Espressif",
        line="Espressif's own, two Micro-B sockets",
        size_mm=(62.74, 25.40, 1.6),
        corner_mm=0.5,
        antenna_overhang_mm=6.3,
        row_spacing_mm=22.86,
        first_pin_mm=1.4,
        last_pin_mm=8.0,
        connector="Micro-B",
        sockets=(BoardSocket("UART", -6.7, False), BoardSocket("USB", 6.7, True)),
        socket_mm=(7.4, 6.7, 2.8),
        socket_lip_mm=0.9,
        buttons=(
            BoardItem("BOOT", -5.17, 13.96, (4.2, 3.25)),
            BoardItem("RESET", 5.21, 13.96, (4.2, 3.25)),
        ),
        light=BoardItem("RGB", -5.21, 29.08, (2.8, 4.8)),
        light_gpio=38,
        regulator=BoardItem("3.3 V", -0.4, 36.35, (6.4, 6.7)),
        regulator_type="SGM2212-3.3",
        uart_chip="CP2102N",
        five_volt="Joined to the board's 5 V rail, so it feeds 5 V out whenever USB is plugged in.",
        five_volt_feeds=True,
        source=(
            "https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/"
            "esp32-s3-devkitc-1/user_guide_v1.1.html"
        ),
        tray_mark="DEVKITC",
        read_off=(
            "corner_mm",
            "antenna_overhang_mm",
            "sockets",
            "socket_mm",
            "socket_lip_mm",
            "buttons",
            "light",
            "regulator",
        ),
        assumed=("thickness", "socket height"),
    ),
    Esp32BoardName.WAVESHARE: Esp32Board(
        name="ESP32-S3-DEV-KIT",
        title="Waveshare",
        maker="Waveshare",
        line="One USB-C socket for both",
        size_mm=(63.30, 25.40, 1.6),
        corner_mm=1.0,
        antenna_overhang_mm=0.0,
        row_spacing_mm=22.86,
        first_pin_mm=4.91,
        last_pin_mm=5.05,
        connector="USB-C",
        sockets=(BoardSocket("USB", 0.0, True),),
        socket_mm=(9.2, 7.7, 3.1),
        socket_lip_mm=0.5,
        buttons=(
            BoardItem("BOOT", -7.45, 3.1, (4.2, 3.2)),
            BoardItem("RESET", 7.45, 3.1, (4.2, 3.2)),
        ),
        light=BoardItem("RGB", 0.0, 20.7, (1.8, 1.8)),
        light_gpio=38,
        regulator=BoardItem("3.3 V", 0.0, 29.2, (3.6, 6.5)),
        regulator_type="SGM2212-3.3 or AMS1117",
        uart_chip="CH343P, behind a CH334F hub",
        five_volt="Joined to the board's 5 V rail, so it feeds 5 V out whenever USB is plugged in.",
        five_volt_feeds=True,
        source="https://www.waveshare.com/wiki/ESP32-S3-DEV-KIT-N8R8-M",
        tray_mark="WAVESHARE",
        holes_mm=(2.0, 1.8),
        read_off=("socket_mm", "socket_lip_mm", "light", "regulator"),
    ),
}
DEFAULT_ESP32_BOARD = Esp32BoardName.YD


@dataclass(frozen=True)
class Esp32TraySpec:
    """The ESP32 tray. Every board has a variant of this one print, and all of them fit the same two
    pegs and one screw on the electronics base, so another board costs one small reprint.

    Lengths along the tray are measured from its USB end.
    """

    width_mm: float = 34.0
    #: The board's USB end: room for a plug's body before the tie, and for pulling it out of the socket.
    usb_end_mm: float = 33.0
    past_board_mm: float = 3.8  # floor beyond the board's other end
    lift_mm: float = 10.0  # underside of the board above the floor: its pins hang down 8.5
    play_mm: float = 0.3
    post_mm: float = 2.4  # thinner posts snap across the printed layers
    #: The lips end before the solder of the pins, which starts 0.47 from the edge. So that they still
    #: hold, the hooks stand closer to the board than the guides do.
    lip_mm: float = 0.45
    hook_play_mm: float = 0.1
    #: One hook on each long edge, beside pin 12 of both headers, where no wire ever lands. None
    #: stands at the antenna's end: the module sticks out there.
    hook_pin: int = 12
    hook_long_mm: float = 5.0
    #: Bars under the board: along, from its USB end and back from its antenna end.
    rests_mm: tuple[tuple[float, float], tuple[float, float]] = ((10.0, 13.0), (5.0, 8.0))
    rest_wide_mm: float = 12.0
    #: Guides beside the long edges, in the same way.
    guides_mm: tuple[tuple[float, float], tuple[float, float]] = ((13.0, 18.0), (9.0, 14.0))
    #: The end stops. At the antenna's end only the two corners reach the board, beside the module
    #: and below it. At the USB end they leave room for the plug's body.
    stop_mm: float = 3.0
    stop_from_centre_mm: float = 9.6
    end_wall_mm: float = 5.0  # joins the two corners, well below the antenna
    plug_half_mm: float = 6.3  # half a plug's body, and a little play
    #: The USB cable's tie, straight behind the socket.
    tie_mm: float = 3.8
    #: Shared by every variant: the two pegs and the screw, as (across, along).
    pegs_mm: tuple[tuple[float, float], tuple[float, float]] = ((13.4, 10.7), (0.0, 68.0))
    screw_mm: tuple[float, float] = (-13.4, 10.7)
    #: The body of the cable's plug, as drawn: across, along, high. Makers' plugs differ.
    plug_mm: tuple[float, float, float] = (12.0, 18.0, 6.4)
    plug_shell_mm: float = 6.7  # how far a USB-C plug goes into its socket: 6.65 at most

    def size_mm(self, board: Esp32Board) -> tuple[float, float]:
        """Outside (length, width) of the variant for *board*."""
        return round(self.usb_end_mm + board.size_mm[0] + self.past_board_mm, 2), self.width_mm

    def stops_mm(self, board: Esp32Board) -> tuple[tuple[float, float], ...]:
        """Where the stops at the USB end stand, across: beside the plug, never behind it."""
        edge, x, half = board.size_mm[1] / 2 - 0.3, board.native.x_mm, self.plug_half_mm
        spans = ((-edge, x - half), (x + half, edge))
        # Half a board carries a wide one. A narrow strip on the plug's other side is left out.
        return tuple((round(a, 2), round(b, 2)) for a, b in spans if b - a >= 4)


ESP32_TRAY = Esp32TraySpec()


@dataclass(frozen=True)
class PartSpec:
    """A real part of the rig. ``size_mm`` is (length, width, height)."""

    name: str
    size_mm: tuple[float, float, float] | None  # None: it has no size of its own
    mass_g: float | None = None
    #: True once the part in hand has been measured with callipers, and its size entered here.
    measured: bool = False
    notes: str = ""
    #: Where the size comes from until then.
    basis: Basis = Basis.OFFICIAL
    #: What to call it in one or two words.
    short: str = ""


PARTS: dict[str, PartSpec] = {
    "esp32": PartSpec(
        f"ESP32-S3-N16R8 dev board ({ESP32_BOARDS[DEFAULT_ESP32_BOARD].name})",
        ESP32_BOARDS[DEFAULT_ESP32_BOARD].size_mm,
        notes="Every board to choose from is in ESP32_BOARDS. Measure the one in hand.",
        short="ESP32 board",
    ),
    "breadboard": PartSpec("830-point breadboard", (165.1, 54.6, 8.5), notes="63 rows"),
    # Every hole and chip of this board is in BREAKOUT, and both discs are in PIEZO_DISCS.
    "adxl345": PartSpec(
        "ADXL345 breakout (Adafruit 1231, sold since 23/03/2022)",
        (25.40, 17.78, 4.53),
        1.5,
        notes="Mass is that of the sister board 2809. Older stock is 24.13 × 19.05.",
        short="accelerometer board",
    ),
    "lis3dh": PartSpec("LIS3DH breakout (Adafruit 2809)", (25.40, 17.78, 4.53), 1.5),
    "piezo": PartSpec(
        "Piezo disc (Murata 7BB-27-4, or PUI AB2746B)", (27.0, 27.0, 0.54), short="piezo disc"
    ),
    "c1": PartSpec("1 µF film capacitor (WIMA MKS2 class)", (7.2, 5.0, 10.0), notes="5.0 pitch"),
    "c2": PartSpec("10 µF ceramic capacitor (KEMET C324C106K3R5TA)", (5.08, 4.07, 5.84)),
    "c3": PartSpec("100 nF ceramic capacitor (Vishay K104K15X7RF5TL2)", (4.0, 2.6, 4.0)),
    "signal_diode": PartSpec("1N4148 (DO-35)", (3.4, 1.75, 1.75)),
    "schottky": PartSpec("1N5819 (DO-41)", (5.2, 2.7, 2.7)),
    "resistor": PartSpec(
        "1/4 W resistor (Yageo MFR-25)", (6.3, 2.4, 2.4), notes="Legs 0.55 across, bent to 10.16."
    ),
    "trs_plug": PartSpec(
        "3.5 mm screw-terminal plug (Adafruit 2790)", (42.4, 19.0, 12.8), short="screw plug"
    ),
    "soundcard": PartSpec(
        "USB sound card (StarTech ICUSBAUDIOB)",
        (62.0, 27.0, 12.0),
        14.0,
        notes="The maker prints the outside only. We take the length to include its USB plug, and the "
        "places of the two sockets are assumed.",
        short="sound card",
    ),
    "lightning_adapter": PartSpec(
        "Lightning to 3.5 mm adapter",
        (82.0, 8.75, 7.0),
        notes="From photos of the owner's own part, not callipers. Every piece is in ADAPTER.",
        basis=Basis.READ_OFF,
        short="Lightning adapter",
    ),
    "sensor_connector": PartSpec(
        "JST XH plugs with side-entry headers, 6-way and 2-way",
        (17.4, 14.3, 6.1),  # the 6-way pair, joined: across, along the wires, high
        notes="2.5 pitch, 3 A, for 30 to 22 AWG wire. The header is 11.5 long, 2.3 of it behind its pins.",
    ),
    "hub_breadboard": PartSpec(
        "170-point mini breadboard",
        (47.0, 35.0, 8.5),
        notes="17 rows. 8 to 10 high, by brand.",
        basis=Basis.READ_OFF,
        short="breadboard",
    ),
    "fuse": PartSpec("Bourns MF-R005 resettable fuse", (8.0, 3.1, 8.3), notes="5.1 pitch"),
    "button": PartSpec(
        "12 mm soft tactile switch with cap",
        (12.0, 12.0, 7.3),
        notes="Silent or soft type: a click would be recorded. Size without the cap.",
    ),
    "pod_connector": PartSpec(
        "JST XH plug with side-entry header, 4-way", (12.4, 14.3, 6.1), notes="2.5 pitch"
    ),
    "led": PartSpec(f"3 mm green LED ({LED.model})", (3.2, 3.2, 4.6)),
    "sync_socket": PartSpec(
        f"3.5 mm board socket ({MINI_SOCKET.model})",
        (14.3, 12.0, 5.0),
        notes="With its nose. On the sync board and, once or twice, on the mixer.",
    ),
    "mini_plug": PartSpec("3.5 mm plug (REAN NYS231)", (41.75, 9.2, 9.2)),
    **{
        key: PartSpec(box.name, box.size_mm, box.mass_g, notes="Behringer's own figures")
        for key, box in AUDIO_BOXES.items()
    },
    "perfboard": PartSpec(
        "Perfboard, 2.54 pitch",
        None,
        notes="1.6 thick, holes 1.0 across. Cut each board to its size in BOARD_LAYOUTS.",
    ),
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
    #: The plug of the audio lead that goes into it, outside the socket: the REAN NYS231 as drawn, and
    #: the longest to allow for.
    lead_plug_mm: tuple[float, float] = (27.6, 35.0)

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
class BoardPad:
    """A soldering hole of the breakout, seen from the side of the chip, from the lower left."""

    name: str
    x_mm: float
    y_mm: float
    #: The wire that goes there: its end in NETLIST. Empty: leave the hole free.
    wire: str = ""


@dataclass(frozen=True)
class BreakoutItem:
    """A component on the breakout: its middle, and its size across, up and high as it lies."""

    kind: str
    x_mm: float
    y_mm: float
    size_mm: tuple[float, float, float]
    name: str = ""


@dataclass(frozen=True)
class BreakoutSpec:
    """The accelerometer board: Adafruit 1231, as sold since 23/03/2022.

    Measured in Adafruit's own Eagle file and checked on its fabrication print. That file has no
    heights, so they come from the STEP file of the 4097, which has the same outline. Everything
    is seen from the side of the chip, with the printed text upright: x to the right and y up,
    from the lower left corner.
    """

    name: str = "Adafruit 1231"
    outline_mm: tuple[float, float] = (25.40, 17.78)
    corner_radius_mm: float = 2.54
    pcb_mm: float = 1.57
    holes_mm: tuple[tuple[float, float], ...] = (
        (2.54, 2.54), (22.86, 2.54), (2.54, 15.24), (22.86, 15.24),
    )  # fmt: skip
    hole_diameter_mm: float = 2.5
    hole_ring_mm: float = 3.2  # the metal round each hole
    pad_diameter_mm: float = 1.778
    pad_drill_mm: float = 1.0
    #: Two rows. Both GND holes are the same copper: the one in the row with SDO makes the shorter wire.
    pads: tuple[BoardPad, ...] = (
        BoardPad("VIN", 6.35, 2.54, "mems.VIN"),
        BoardPad("3Vo", 8.89, 2.54),
        BoardPad("GND", 11.43, 2.54),
        BoardPad("SCL", 13.97, 2.54, "mems.SCL"),
        BoardPad("SDA", 16.51, 2.54, "mems.SDA"),
        BoardPad("INT1", 19.05, 2.54),
        BoardPad("GND", 8.89, 15.24, "mems.GND"),
        BoardPad("INT2", 11.43, 15.24),
        BoardPad("SDO", 13.97, 15.24, "mems.SDO"),
        BoardPad("CS", 16.51, 15.24, "mems.CS"),
    )
    items: tuple[BreakoutItem, ...] = (
        BreakoutItem("chip", 12.70, 8.636, (5.0, 3.0, 1.0), "ADXL345"),
        BreakoutItem("regulator", 7.747, 8.509, (2.84, 1.62, 1.4), "3.3 V regulator"),
        BreakoutItem("socket", 2.315, 8.89, (4.25, 6.0, 2.96), "STEMMA QT socket"),
        BreakoutItem("socket", 23.085, 8.89, (4.25, 6.0, 2.96), "STEMMA QT socket"),
        BreakoutItem("shifter", 17.78, 6.096, (1.25, 2.0, 1.1), "Level shifter, 2 × BSS138"),
        BreakoutItem("resistors", 17.717, 9.716, (1.6, 3.04, 0.5), "10 kΩ × 4"),
        BreakoutItem("resistors", 8.636, 12.065, (3.04, 1.6, 0.5), "10 kΩ × 4"),
        BreakoutItem("capacitor", 7.366, 5.525, (2.0, 1.25, 1.0)),
        BreakoutItem("capacitor", 5.842, 12.573, (1.25, 2.0, 1.0)),
        BreakoutItem("capacitor", 12.954, 11.176, (1.6, 0.9, 0.8)),
        BreakoutItem("diode", 19.685, 12.70, (2.7, 1.36, 1.1), "1N4148 in CS"),
        BreakoutItem("light", 3.556, 12.573, (0.8, 1.6, 0.71)),
    )
    #: The arrows printed on the board, as directions in its own x and y. Z points out of the chip.
    #: They agree with the chip's datasheet: +X runs along its long side, towards pins 1 and 14.
    x_arrow: tuple[float, float] = (1.0, 0.0)
    y_arrow: tuple[float, float] = (0.0, 1.0)
    #: The arrows' own place on the board: the middle of the printed cross.
    arrows_at_mm: tuple[float, float] = (19.67, 15.54)
    basis: tuple[tuple[str, Basis, str], ...] = (
        ("Outline, corners and mounting holes", Basis.OFFICIAL, "Eagle file, fabrication print"),
        ("Solder holes and their names", Basis.OFFICIAL, "Eagle file, fabrication print"),
        ("Direction of the X and Y arrows", Basis.OFFICIAL,
         "Eagle file, fabrication print, chip datasheet"),
        ("Place of the chip and the other parts", Basis.OFFICIAL, "Eagle file"),
        ("Thickness of the board, height of the parts", Basis.SISTER, "STEP file of the 4097"),
        ("Size of the sockets", Basis.SISTER, "STEP and STL files of the 4097"),
        ("Mass, 1.5 g", Basis.SISTER, "product page of the 2809"),
        ("Colour, as drawn on the page", Basis.ASSUMED, "not checked"),
    )  # fmt: skip

    @property
    def height_mm(self) -> float:
        """From the glass side to the top of the sockets."""
        return self.pcb_mm + max(item.size_mm[2] for item in self.items)

    @property
    def chip(self) -> BreakoutItem:
        """The accelerometer itself."""
        return next(item for item in self.items if item.kind == "chip")


BREAKOUT = BreakoutSpec()


@dataclass(frozen=True)
class PiezoDisc:
    """A bare piezo disc, from its maker's drawing. ``None``: the drawing gives no figure."""

    name: str
    plate_mm: tuple[float, float]  # the brass: across, thick
    ceramic_mm: float
    electrode_mm: float | None
    total_mm: float
    plate_tolerance_mm: float | None
    capacitance_nf: float
    capacitance_tolerance: float = 0.30
    resonance_khz: tuple[float, float] = (4.6, 0.5)  # of the free disc, and its tolerance
    notes: str = ""


#: The disc as drawn, then its stand-in. Both have to fit the placement and the jig.
PIEZO_DISCS: tuple[PiezoDisc, ...] = (
    PiezoDisc("Murata 7BB-27-4", (27.0, 0.30), 19.7, 18.2, 0.54, None, 20.0,
              notes="Withdrawn: last orders closed on 31/03/2026. Buy it while shops have stock."),
    PiezoDisc("PUI Audio AB2746B", (27.0, 0.25), 20.0, None, 0.51, 0.1, 16.0,
              notes="The documented stand-in. 20 V peak to peak at most."),
)  # fmt: skip


@dataclass(frozen=True)
class SensorPlacement:
    """Where the sensors sit on the rear glass, as their full envelopes."""

    name: str
    mems: Rect
    piezo: Circle
    #: Rows map sensor axes onto phone X (right, seen from the screen), Y (towards the
    #: top) and Z (out of the screen). The page turns the whole board by it.
    sensor_to_phone: tuple[tuple[float, float, float], ...]
    #: The same thing in words that a builder can follow. The chip always faces away from the glass.
    vin_row_faces: str
    notes: str = ""


#: Default placement: clear of every no-metal zone. Its parts do lie inside the
#: MagSafe surround, so nothing on them may be steel or magnetic.
PLACEMENT_A = SensorPlacement(
    name="A",
    mems=Rect.centred(54.0, 124.5, BREAKOUT.outline_mm[1], BREAKOUT.outline_mm[0]),
    piezo=Circle(29.0, 125.0, PIEZO_DISCS[0].plate_mm[0]),
    # The board's long side, and with it the sensor's X arrow, lies along the phone. Turned by 90°
    # the arrows would match the phone's own, but the board would come within 0.7 mm of a no-metal
    # corner, need a hatch and an opening 6.4 mm wider, and send every wire over the 4.5 mm high
    # socket on its short side. This way both rows of holes lie side on to the electronics, and the
    # maths is a swap of two axes that a test works out again from the printed arrows.
    #
    # The VIN row faces the piezo. The wires then reach the hub's plug in the order of its pins,
    # and only the 3.3 V wire crosses others. So the X arrow points at the bottom edge, and Y away
    # from the piezo, towards the volume buttons: phone X = −Y, phone Y = −X, phone Z = −Z.
    # The gravity check catches a flipped board but not one turned about Z, so compare
    # the arrows printed on the real board before the first take.
    sensor_to_phone=((0.0, -1.0, 0.0), (-1.0, 0.0, 0.0), (0.0, 0.0, -1.0)),
    vin_row_faces="piezo",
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
    #: In the corner of the base furthest from the ESP32-S3's antenna.
    path_c_tray_mm: tuple[float, float] = (40.0, 49.0)
    tray_floor_mm: float = 1.6
    sync_strip_width_mm: float = 24.0
    button_pod_mm: tuple[float, float] = (46.0, 68.0)
    button_pod_lead_mm: tuple[float, float] = (300.0, 500.0)  # shortest and longest
    mixer_tray_mm: tuple[float, float] = (49.0, 50.0)  # wherever the phone is mixed to one channel
    card_tray_mm: tuple[float, float] = (106.0, 37.0)  # for the piezo's own sound card only
    foam_tape_mm: float = 1.6  # under the sync board and the mixer: the usual thickness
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
    #: Nylon M3 screw with a cheese head (DIN 84) for each tray and the arm: length, head across, head high.
    tray_screw_mm: tuple[float, float, float] = (6.0, 5.5, 2.0)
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
            "esp32_tray": ESP32_TRAY.size_mm(ESP32_BOARDS[DEFAULT_ESP32_BOARD]),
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
    #: The bought parts that it has to fit, as keys of PARTS. Measure them before printing it.
    fits: tuple[str, ...] = ()

    @property
    def measure_first(self) -> tuple[str, ...]:
        """What has to be measured before it is printed. Empty once that is done."""
        return tuple(PARTS[key].short for key in self.fits if not PARTS[key].measured)


#: The bed of the Bambu Lab A1 at hand. ``PRINT_BED_MM`` leaves a margin round it.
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
        fits=("lightning_adapter",),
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
        "Hub tray",
        "HUB TRAY",
        "hub_tray",
        "The breadboard, later the soldered board",
        "Floor down",
        fits=("hub_breadboard",),
    ),
    "esp32_tray": PrintSpec(
        "ESP32 tray", "ESP32 TRAY", "esp32_tray", "The ESP32-S3", "Floor down", fits=("esp32",)
    ),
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
        "Card tray",
        "CARD TRAY",
        "card_tray",
        "The USB sound card",
        "Floor down",
        fits=("soundcard", "trs_plug"),
    ),
    "sensor_jig": PrintSpec(
        "Sensor jig",
        "SENSOR JIG",
        "sensor_jig",
        "Nothing: it sets both sensors in place, and comes off before a take",
        "Flat plate down, hooks up",
        fits=("adxl345", "piezo"),
    ),
}

#: Tightest bend allowed in the drawn wires and cables, away from soldered joints. A cable with a jacket takes
#: four times its width when it lies still: 14.4 mm for a PVC lead of 3.6 mm (LAPP LiYY 4 × 0.14 mm²).
MIN_WIRE_BEND_MM: float = 4.0
MIN_CABLE_BEND_MM: float = 14.4

#: Usable bed of the printer at hand, a Bambu Lab A1 (256 × 256), less a margin for a brim.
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
# The small boards, hole by hole
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class BoardPart:
    """A part on a small board, by the holes that its legs go into."""

    name: str  # as in NETLIST, before the dot
    part: str  # its key in PARTS
    legs: dict[str, str]  # leg, as in NETLIST after the dot: hole
    value: str = ""
    #: For plugs and sockets: the side that they open to, "x-", "x+", "z-" or "z+".
    facing: str = ""
    #: The body stands this far beside the middle of its legs.
    lean_mm: tuple[float, float] = (0.0, 0.0)
    #: Legs that no wire uses. They have to stay clear of everything else.
    spare: tuple[str, ...] = ()


@dataclass(frozen=True)
class BoardLayout:
    """One small board, seen from the side of its parts. Holes are named by column and row, as "B25".

    ``x`` runs along the columns and ``z`` along the rows, as on the 3D page. Every hole lies on a
    2.54 mm grid. ``links`` are bare wires on the solder side, each a chain of holes in straight
    lines; no two nets may meet. ``jumpers`` are insulated wires on the side of the parts, and may
    cross anything. ``amh5.geometry`` checks all of it against NETLIST for every build.
    """

    title: str
    columns: str  # one letter for each, from the left. "·" is a column that is never used
    rows: int
    parts: tuple[BoardPart, ...]
    #: Where a wire from elsewhere is soldered in: its end in NETLIST and the hole.
    wire_holes: dict[str, str]
    links: tuple[str, ...]
    jumpers: tuple[str, ...] = ()
    #: From the outer holes to the edge of the board: at the sides, and at both ends.
    edge_mm: tuple[float, float] = (1.27, 1.27)
    #: What the breadboard needs in place of the links: it joins each half row by itself.
    breadboard_jumpers: tuple[str, ...] = ()

    @property
    def size_mm(self) -> tuple[float, float]:
        """Across (x) and along (z)."""
        across = (len(self.columns) - 1) * BREADBOARD_PITCH_MM + 2 * self.edge_mm[0]
        along = (self.rows - 1) * BREADBOARD_PITCH_MM + 2 * self.edge_mm[1]
        return round(across, 2), round(along, 2)

    def hole_mm(self, hole: str) -> tuple[float, float]:
        """Where a hole lies, from the middle of the board."""
        column, row = self.columns.index(hole[0]), int(hole[1:])
        if not 1 <= row <= self.rows:
            raise ValueError(f"{self.title}: no row {row}")
        x = (column - (len(self.columns) - 1) / 2) * BREADBOARD_PITCH_MM
        return round(x, 3), round((row - (self.rows + 1) / 2) * BREADBOARD_PITCH_MM, 3)


def _resistor(name: str, ohms: float, first: str, second: str, **more: object) -> BoardPart:
    value = f"{ohms / 1e6:g} MΩ" if ohms >= 1e6 else f"{ohms / 1e3:g} kΩ" if ohms >= 1e3 else f"{ohms:g} Ω"  # fmt: skip
    return BoardPart(name, "resistor", {"1": first, "2": second}, value, **more)


def _mini_socket(name: str, sleeve: str, tip: str, ring: str, facing: str) -> BoardPart:
    spare = () if name == "mixer_in" else ("ring",)
    legs = {"sleeve": sleeve, "tip": tip, "ring": ring}
    return BoardPart(name, "sync_socket", legs, facing=facing, spare=spare)


#: The soldered hub copies the breadboard hole for hole. Column a faces the phone, column j the ESP32-S3.
BOARD_LAYOUTS: dict[str, BoardLayout] = {
    "hub": BoardLayout(
        title="Sensor hub",
        columns="jihgf··edcba",
        rows=17,
        edge_mm=((HUB.board_mm[1] - 11 * 2.54) / 2, (HUB.board_mm[0] - 16 * 2.54) / 2),
        parts=(
            BoardPart(
                "hub_a", "sensor_connector", {str(i): f"a{i}" for i in range(1, 7)}, "6-way", "x+"
            ),
            _resistor("r12", HUB.signal_series_ohms, "g2", "e2"),
            _resistor("r10", HUB.signal_series_ohms, "g3", "e3"),
            _resistor("r11", HUB.signal_series_ohms, "g4", "e4"),
            _resistor("r13", HUB.signal_series_ohms, "g5", "e5"),
            BoardPart("f1", "fuse", {"1": "g6", "2": "e6"}, "50 mA", lean_mm=(0.0, 0.5)),
            # C2 is thicker than the columns are apart, so it leans away from C3.
            BoardPart("c2", "c2", {"1": "d6", "2": "d7"}, "10 µF", lean_mm=(-0.85, 0.0)),
            BoardPart("c3", "c3", {"1": "c6", "2": "c7"}, "100 nF"),
            BoardPart("hub_b", "sensor_connector", {"1": "a9", "2": "a10"}, "2-way", "x+"),
            # R1's body sits towards row 14, clear of the back of the piezo's socket.
            _resistor("r1", PIEZO_AUDIO.parallel_load_ohms, "b9", "b14", lean_mm=(0.0, 2.0)),
            BoardPart(
                "d3", "signal_diode", {"anode": "c9", "cathode": "c14"}, HUB.piezo_clamp_diode
            ),
            BoardPart(
                "d4", "signal_diode", {"cathode": "i9", "anode": "i14"}, HUB.piezo_clamp_diode
            ),
            # C1 leans away from the jumper beside it.
            BoardPart(
                "c1",
                "c1",
                {"1": "g9", "2": "g11"},
                f"{PIEZO_AUDIO.dc_block_uf:g} µF",
                lean_mm=(-0.4, 0.0),
            ),
        ),
        wire_holes={
            "hub.gnd": "i1",
            "r12.1": "i2",
            "r10.1": "i3",
            "r11.1": "i4",
            "r13.1": "i5",
            "f1.1": "i6",
            "hub.inst": "j9",
            "hub.mic": "j11",
            "hub.shield": "j14",
        },
        links=(
            "a1 i1",
            "a2 e2",
            "g2 i2",
            "a3 e3",
            "g3 i3",
            "a4 e4",
            "g4 i4",
            "a5 e5",
            "g5 i5",
            "a6 e6",
            "g6 i6",
            "b7 d7",
            "a9 j9",
            "a10 d10 d14",
            "b14 j14",
            "g11 j11",
        ),
        jumpers=("b1 b7",),
        breadboard_jumpers=("f1 e1", "b1 b7", "d9 f9", "d10 d14", "e14 f14"),
    ),
    # The wires from the ESP32-S3 arrive on the right, the sync plug on the left, the pod's plug below.
    "sync": BoardLayout(
        title="Sync board",
        columns="ABCDEFG",
        rows=30,
        edge_mm=(1.0, 1.27),  # so that the socket's nose stands clear of the edge
        parts=(
            BoardPart(
                "pod",
                "pod_connector",
                {"1": "B27", "2": "C27", "3": "D27", "4": "E27"},
                "4-way",
                "z+",
            ),
            _resistor("r14", CONTROLS.button_series_ohms, "F25", "B25"),
            _resistor("r15", CONTROLS.button_series_ohms, "F23", "B23"),
            _resistor("r5", CONTROLS.led_resistor_ohms, "F21", "B21"),
            _resistor("r6", CONTROLS.pulse_series_ohms, "F19", "B19"),
            _resistor("r7", CONTROLS.pulse_shunt_ohms, "B17", "F17"),
            _mini_socket("sync", "B10", "D12", "D8", "x-"),
        ),
        wire_holes={
            "r14.1": "G25",
            "r15.1": "G23",
            "r5.1": "G21",
            "r6.1": "G19",
            "r7.2": "G17",
            "base.gnd": "A25",
        },
        links=(
            "F25 G25",
            "F23 G23",
            "F21 G21",
            "F19 G19",
            "B25 C25 C27",
            "B23 D23 D27",
            "B21 E21 E27",
            "A25 A27 B27",
            "B19 B14 D14 D12",
            "G17 F17 F10 B10",
        ),
    ),
    # The four wires of the lead arrive in row 2. A switch has two pins for each of its two contacts.
    "pod": BoardLayout(
        title="Button pod's board",
        columns="ABCDEFGHIJKLMNOPQRSTU",
        rows=14,
        parts=(
            BoardPart("sw1", "button", {"1": "C8", "2": "H10", "1b": "H8", "2b": "C10"}, "SYNC"),
            BoardPart("sw2", "button", {"1": "N8", "2": "N10", "1b": "S8", "2b": "S10"}, "MARK"),
            BoardPart("led1", "led", {"cathode": "J4", "anode": "K4"}, "green"),
        ),
        wire_holes={"sw1.1": "D2", "led1.cathode": "H2", "led1.anode": "K2", "sw2.1": "N2"},
        links=("D2 D8 C8", "H2 H4 J4 J10 N10", "J10 H10", "K2 K4", "N2 N8"),
    ),
    # The phone's socket is at the end of row 1, the sync pulse's at the other end.
    "mixer": BoardLayout(
        title="Mixer",
        columns="ABCDEFGHIJKLM",
        rows=11,
        edge_mm=(1.27, 1.0),
        parts=(
            _mini_socket("mixer_in", "G2", "E4", "I4", "z-"),
            _resistor("r8", MIXER.channel_ohms, "D4", "D8"),
            _resistor("r9", MIXER.channel_ohms, "J4", "J8"),
            _mini_socket("mixer_sync", "G10", "I8", "E8", "z+"),
        ),
        wire_holes={"r9.2": "K8", "mixer.gnd": "L8"},
        links=("E4 D4", "I4 J4", "D8 D6 I6 I8 K8", "G2 L2 L10 G10"),
    ),
    # Path C, with its circuit as it is: only the holes are on the grid now.
    "path_c": BoardLayout(
        title="Path C board",
        columns="ABCDEFGHIJKLMNOP",
        rows=11,
        parts=(
            _resistor("r2", PIEZO_ADC.bias_resistor_ohms, "B2", "G2"),
            _resistor("r3", PIEZO_ADC.bias_resistor_ohms, "G4", "C4"),
            _resistor("r4", PIEZO_ADC.series_resistor_ohms, "G6", "K6"),
            BoardPart("d1", "schottky", {"anode": "K8", "cathode": "G8"}, "1N5819"),
            BoardPart("d2", "schottky", {"anode": "G10", "cathode": "K10"}, "1N5819"),
            BoardPart("hub_c", "sensor_connector", {"1": "M5", "2": "M6"}, "2-way", "x+"),
        ),
        wire_holes={"r2.1": "B5", "d2.cathode": "L10", "d2.anode": "F11"},
        links=(
            "G6 G2 M2 M5",
            "K6 K10 L10",
            "B2 B8 G8",
            "C4 C7 I7 I9 G9 G11 M11 M6",
            "G11 F11",
        ),
    ),
}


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
    #: Why the owner advises against it, in one short line. Empty: nothing speaks against it.
    not_recommended: str = ""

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
        # Decided by the owner on 30/12/2026. The reasons are in hardware/BENCH_CHECKS.md, Path C.
        not_recommended="Open problems: diode leakage, start-up and voltage on the piezo.",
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
