"""Sensor scaling, frame decoding, and agreement with the firmware header."""

from __future__ import annotations

import re
import struct
from dataclasses import replace

import pytest

from amh5.capture.mems_reader import FRAME_MAGIC, FRAME_SIZE, MemsReader
from amh5.config import ESP32_PINS, MEMS_PRESETS, PROJECT_ROOT, SensorModel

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
    assert _define("AMH5_FRAME_MAGIC") == FRAME_MAGIC
    assert f"packed = {FRAME_SIZE} bytes" in HEADER
