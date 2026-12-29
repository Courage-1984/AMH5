"""Sensor scaling, frame decoding, and agreement with the firmware header."""

from __future__ import annotations

import re
import struct
from dataclasses import replace

import pytest

from amh5.capture.mems_reader import (
    EVENT_MAGIC,
    FRAME_MAGIC,
    FRAME_SIZE,
    MemsFrame,
    MemsReader,
    measure_timing,
)
from amh5.config import CONTROLS, ESP32_PINS, MEMS_PRESETS, PROJECT_ROOT, SensorModel

HEADER = (
    PROJECT_ROOT / "firmware" / "esp32s3-mems-streamer" / "include" / "amh5_pins.h"
).read_text(encoding="utf-8")


@pytest.mark.parametrize(("full_scale_g", "mg"), [(2, 1.0), (4, 2.0), (8, 4.0), (16, 12.0)])
def test_lis3dh_sensitivity_follows_the_range(full_scale_g: int, mg: float) -> None:
    spec = MEMS_PRESETS[SensorModel.LIS3DH].at_range(full_scale_g)
    assert spec.sensitivity_mg_per_lsb == mg


def test_every_preset_has_a_real_scale() -> None:
    for spec in MEMS_PRESETS.values():
        assert spec.sensitivity_mg_per_lsb > 0
    mpu = MEMS_PRESETS[SensorModel.MPU6500].at_range(2)
    assert mpu.sensitivity_mg_per_lsb == pytest.approx(1000 / 16384)


def test_unset_or_unknown_sensitivity_is_an_error() -> None:
    lis = MEMS_PRESETS[SensorModel.LIS3DH]
    with pytest.raises(ValueError, match="no sensitivity"):
        lis.at_range(3)
    with pytest.raises(ValueError, match="no sensitivity"):
        replace(lis, mg_per_lsb_by_range=((4, 0.0),))


@pytest.mark.parametrize("model", list(MEMS_PRESETS))
def test_decoded_one_g_reads_one_g(model: SensorModel) -> None:
    """Shift a register value as the firmware does, stream it, and convert it."""
    spec = MEMS_PRESETS[model]
    counts = round(1000 / spec.sensitivity_mg_per_lsb)
    register = counts << spec.left_shift_bits
    x, z = -register >> spec.left_shift_bits, register >> spec.left_shift_bits
    frame = MemsReader.decode_frame(struct.pack("<HIIhhh", FRAME_MAGIC, 7, 123, x, 0, z))
    assert frame.to_g(spec) == pytest.approx((-1.0, 0.0, 1.0), abs=0.003)


def _define(name: str) -> int:
    match = re.search(rf"#define {name} (0x[0-9A-Fa-f]+|\d+)", HEADER)
    assert match, name
    return int(match.group(1), 0)


def test_firmware_header_matches_config() -> None:
    lis, adxl = MEMS_PRESETS[SensorModel.LIS3DH], MEMS_PRESETS[SensorModel.ADXL345]
    assert _define("AMH5_PIN_CS") == ESP32_PINS.cs
    assert _define("AMH5_PIN_MOSI") == ESP32_PINS.mosi
    assert _define("AMH5_PIN_SCK") == ESP32_PINS.sck
    assert _define("AMH5_PIN_MISO") == ESP32_PINS.miso
    assert _define("AMH5_ODR_LIS3DH_HZ") == lis.odr_hz
    assert _define("AMH5_ODR_ADXL345_HZ") == adxl.odr_hz
    assert _define("AMH5_LIS3DH_SHIFT") == lis.left_shift_bits
    assert _define("AMH5_ADXL345_SHIFT") == adxl.left_shift_bits
    assert _define("AMH5_ADXL345_FULL_SCALE_G") == adxl.full_scale_g
    assert adxl.spi is not None
    assert _define("AMH5_ADXL345_SPI_HZ") == adxl.spi.clock_hz
    assert _define("AMH5_ADXL345_SPI_MODE") == adxl.spi.mode
    assert _define("AMH5_ADXL345_DEVICE_ID") == adxl.spi.device_id
    assert _define("AMH5_ADXL345_DATA_FORMAT") == adxl.spi.data_format
    assert _define("AMH5_FRAME_MAGIC") == FRAME_MAGIC
    assert _define("AMH5_EVENT_MAGIC") == EVENT_MAGIC
    for name, value in (
        ("PIN_SYNC_BUTTON", CONTROLS.sync_gpio),
        ("PIN_MARK_BUTTON", CONTROLS.mark_gpio),
        ("PIN_LED", CONTROLS.led_gpio),
        ("PIN_PULSE", CONTROLS.pulse_gpio),
        ("DEBOUNCE_MS", CONTROLS.debounce_ms),
        ("SYNC_PULSE_MS", CONTROLS.sync_pulse_ms),
        ("MARK_PULSE_MS", CONTROLS.mark_pulse_ms),
    ):
        assert _define(f"AMH5_{name}") == value, name
    assert f"packed = {FRAME_SIZE} bytes" in HEADER


def test_spi_clock_must_suit_the_data_rate() -> None:
    spi = MEMS_PRESETS[SensorModel.ADXL345].spi
    with pytest.raises(ValueError, match="outside"):
        replace(spi, clock_hz=1_000_000)


def test_adxl345_reports_in_two_count_steps_at_its_top_rate() -> None:
    assert MEMS_PRESETS[SensorModel.ADXL345].step_mg == pytest.approx(7.8)
    assert MEMS_PRESETS[SensorModel.LIS3DH].step_mg == 2.0


def _stream(rate_hz: float, count: int, start: int = 0) -> list[MemsFrame]:
    """Frames as the firmware stamps them: up to 60 µs late, and in FIFO bursts."""
    wrap = 1 << 32
    return [
        MemsFrame(
            (start + n) % wrap, (start + round(n * 1e6 / rate_hz) + n * 37 % 60) % wrap, 0, 0, 0
        )
        for n in range(count)
    ]


@pytest.mark.parametrize("rate_hz", [3200.0, 3120.0, 1344.0])
@pytest.mark.parametrize("start", [0, 2**32 - 1500])
def test_true_rate_comes_from_the_time_stamps(rate_hz: float, start: int) -> None:
    timing = measure_timing(_stream(rate_hz, 3000, start))
    assert timing.rate_hz == pytest.approx(rate_hz, rel=2e-4)
    assert timing.gaps == 0


def test_lost_samples_are_counted_and_do_not_bend_the_rate() -> None:
    frames = _stream(3200.0, 3000)
    timing = measure_timing(frames[:400] + frames[440:2000] + frames[2001:])
    assert timing.gaps == 2
    assert timing.rate_hz == pytest.approx(3200.0, rel=2e-4)


def test_unusable_timing_is_an_error() -> None:
    frames = _stream(3200.0, 100)
    with pytest.raises(ValueError, match="at least 3"):
        measure_timing(frames[:2])
    with pytest.raises(ValueError, match="restarted"):
        measure_timing(frames + frames)
    with pytest.raises(ValueError, match="too many gaps"):
        measure_timing(frames[::2])
    with pytest.raises(ValueError, match="do not advance"):
        measure_timing([replace(f, micros=5) for f in frames])
