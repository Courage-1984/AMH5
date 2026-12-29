"""The phone on its foam pads."""

from __future__ import annotations

import math

import pytest

from amh5.config import CRADLE, DEVICE, MOUNT_LAYER_MM, PARTS, PHONE, PUTTY_LAYER_MM, Rect
from amh5.isolation import (
    level_error_db,
    lift_off_force_n,
    modes,
    modulus_for_kpa,
    mount_resonance_hz,
    press_dip_mm,
)

#: One big pad centred under the phone, so that its swings are known in closed form.
CENTRED = (Rect.centred(PHONE.width_mm / 2, PHONE.length_mm / 2, 60, 120),)


def test_up_and_down_matches_the_textbook_spring() -> None:
    area, height, modulus, mass = 60 * 120e-6, CRADLE.cavity_depth_mm / 1000, 10e3, 0.2
    expected = math.sqrt(modulus * area / height / mass) / (2 * math.pi)
    found = modes(10, pads=CENTRED, bumpers=False, mass_g=200)
    (vertical,) = [m for m in found if "(Z)" in m.name]
    assert vertical.frequency_hz == pytest.approx(expected, rel=1e-6)


def test_frequency_grows_with_the_root_of_the_modulus() -> None:
    assert modes(40)[0].frequency_hz == pytest.approx(2 * modes(10)[0].frequency_hz)
    assert modes(modulus_for_kpa(25))[-1].frequency_hz == pytest.approx(25)


def test_one_foam_puts_every_swing_inside_the_target_band() -> None:
    low, high = CRADLE.pad_resonance_hz
    found = modes(modulus_for_kpa(high))
    assert low < found[0].frequency_hz < found[-1].frequency_hz <= high + 1e-6
    # A foam need not be exact: this much softer still passes.
    softest = modulus_for_kpa(high) * (low / found[0].frequency_hz) ** 2
    assert modulus_for_kpa(high) / softest > 2


def test_bumpers_are_what_holds_the_phone_sideways() -> None:
    def lowest(bumpers: bool) -> float:
        return next(m.frequency_hz for m in modes(30, bumpers=bumpers) if "(X)" in m.name)

    assert lowest(True) > 1.5 * lowest(False)


def test_pads_barely_change_the_level_in_the_haptic_band() -> None:
    assert level_error_db(CRADLE.pad_resonance_hz[1], 80) < 1.0  # gate 7 allows 1.5 dB
    with pytest.raises(ValueError):
        level_error_db(100, 80)


def test_thin_tape_holds_the_sensor_far_better_than_putty() -> None:
    long, wide, _ = PARTS["adxl345"].size_mm
    dabs = 4 * math.pi * 2.2**2
    putty = mount_resonance_hz(3.0, dabs, PUTTY_LAYER_MM, 150)
    tape = mount_resonance_hz(3.0, long * wide, MOUNT_LAYER_MM, 150)
    assert putty < 300 < 5 * 300 < tape  # putty would ring inside the haptic band


def test_typing_does_not_rock_the_phone() -> None:
    for key in ((8, 110), (70, 110), (39, 125), (8, 140), (70, 140)):
        assert lift_off_force_n(key) > 1.0  # a light tap is about half a newton
        assert press_dip_mm(30, key, 0.5) < 1.0


def test_pads_carry_the_whole_phone() -> None:
    assert DEVICE.mass_g + CRADLE.sensor_mass_g > 200
    for pad in CRADLE.pads:
        assert min(pad.x_max_mm - pad.x_min_mm, pad.y_max_mm - pad.y_min_mm) >= 10
