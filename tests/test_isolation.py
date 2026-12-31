"""The phone on its foam pads."""

from __future__ import annotations

import math

import pytest

from amh5.config import (
    CRADLE,
    DEVICE,
    MOUNT_LAYER_MM,
    PARTS,
    PHONE,
    PLACEMENT_A,
    PROJECT_ROOT,
    PUTTY_LAYER_MM,
    Rect,
)
from amh5.isolation import (
    CABLE_LIMIT_N_PER_M,
    GRAVITY,
    foam_range_kpa,
    level_error_db,
    lift_off_force_n,
    modes,
    modulus_for_kpa,
    motion,
    mount_resonance_hz,
    press_dip_mm,
    rest_tilt_mm,
    vibration_data,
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


def test_the_adapters_cable_may_be_this_stiff_and_no_more() -> None:
    low, high = CRADLE.pad_resonance_hz
    for foam in (16, 20, 30):
        with_cable = modes(foam, cable_n_per_m=CABLE_LIMIT_N_PER_M)
        assert low <= with_cable[0].frequency_hz and with_cable[-1].frequency_hz <= high, foam
        # A spring more can only make every swing faster.
        for bare, held in zip(modes(foam), with_cable, strict=True):
            assert held.frequency_hz >= bare.frequency_hz - 1e-9
    assert modes(30, cable_n_per_m=2 * CABLE_LIMIT_N_PER_M)[-1].frequency_hz > high
    # The bench check says: 5 mm, and no more than 50 g on the scale.
    assert CABLE_LIMIT_N_PER_M * 0.005 / GRAVITY * 1000 == pytest.approx(50, abs=2)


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


def test_the_middle_pad_steadies_typing_and_the_camera_corner_stays_weak() -> None:
    # x = 0 is the camera side: the right-hand side of the screen, where P is.
    p, q, space = (lift_off_force_n(at) for at in ((8, 110), (70, 110), (39, 140)))
    assert p > 3.5 and q > 2.5 and space > 7
    before = lift_off_force_n((39, 140), pads=CRADLE.pads[:-1])
    assert space > 1.8 * before
    assert 0.4 < lift_off_force_n((5, 5)) < 0.6  # the page warns not to press here


def test_the_lift_off_table_matches_the_calculation() -> None:
    text = (PROJECT_ROOT / "hardware" / "BENCH_CHECKS.md").read_text(encoding="utf-8")
    places = {
        "Letter Q, left side of the screen": (70, 110),
        "Letter P, right side of the screen": (8, 110),
        "Space bar": (39, 140),
        "Bottom corners of the screen": (70, 153),
        "Top right corner of the screen, above the camera": (5, 5),
    }
    for place, at in places.items():
        row = next(line for line in text.splitlines() if line.startswith(f"| {place} |"))
        assert f"{lift_off_force_n(at):.1f} N" in row, place


def test_the_phone_rests_almost_level() -> None:
    # The pads lie a little towards the bottom edge, so the top edge sinks slightly further.
    for modulus in (16, 32):
        assert all(abs(tilt) < 1.0 for tilt in rest_tilt_mm(modulus))
    along, _ = rest_tilt_mm(16)
    assert abs(along) / PHONE.length_mm < 0.01  # under 1 % of 1 g leaks into Y, and is constant


def test_pads_carry_the_whole_phone() -> None:
    assert DEVICE.mass_g + CRADLE.sensor_mass_g > 200
    for pad in CRADLE.pads:
        assert min(pad.x_max_mm - pad.x_min_mm, pad.y_max_mm - pad.y_min_mm) >= 10


# --- How the phone moves while its motor swings ---


def test_the_phone_moves_as_a_free_body_would() -> None:
    """On soft foam and well above its swings, the textbook answer for a push beside the middle."""
    length, width = PHONE.length_mm / 1000, PHONE.width_mm / 1000
    motor = PHONE.taptic_engine
    lever = (motor.y_min_mm + motor.y_max_mm) / 2000 - length / 2
    still = length / 2 - (length**2 + width**2) / 12 / lever
    found = motion(150, 1e-6)
    assert found.still_point_mm[1] / 1000 == pytest.approx(still, rel=1e-3)
    assert found.still_point_mm[0] == pytest.approx(PHONE.width_mm / 2, abs=0.05)
    assert found.at(*found.still_point_mm)[:2] == pytest.approx((0, 0), abs=1e-9)
    # Elsewhere it grows with the distance from that point.
    near, far = (math.hypot(*found.at(found.still_point_mm[0] + d, 60)[:2]) for d in (0, 30))
    drop = 60 - found.still_point_mm[1]
    assert far / near == pytest.approx(math.hypot(30, drop) / drop)
    assert found.passed == pytest.approx(0, abs=1e-6)


def test_motion_is_measured_against_the_accelerometer() -> None:
    mems = PLACEMENT_A.mems
    middle = (mems.x_min_mm + mems.x_max_mm) / 2, (mems.y_min_mm + mems.y_max_mm) / 2
    for rig in ("cradle", "foam"):
        found = motion(150, 24, rig)
        assert found.at(*middle)[0] == pytest.approx(1)
        # A stiff body: no two places on it come closer together.
        a, b = found.at(10, 20), found.at(60, 150)
        apart = ((60 - 10) * (b[0] - a[0]) + (150 - 20) * (b[1] - a[1])) / 1000
        assert apart == pytest.approx(0, abs=1e-6)


def test_cradle_and_foam_let_the_phone_move_alike_and_pass_little_on() -> None:
    data = vibration_data()
    cradle, foam = data["rigs"]["cradle"], data["rigs"]["foam"]
    assert cradle["shift"][0] == pytest.approx(foam["shift"][0], rel=0.02)
    assert cradle["turn"][2] == pytest.approx(foam["turn"][2], rel=0.02)
    assert max(cradle["passed"]) < 0.015 < max(foam["passed"]) < 0.04
    compared = data["compared"]
    assert compared["top"] < 0 < 1 < compared["mems"] < compared["bottom"]
    assert data["mm_per_g"] * 1.5 == pytest.approx(0.0166, abs=1e-4)


def test_foam_range_is_the_one_in_the_parts_list() -> None:
    assert [round(kpa) for kpa in foam_range_kpa()] == [16, 33]
    assert "16–32 kPa" in (PROJECT_ROOT / "hardware/bom/BOM.md").read_text(encoding="utf-8")
