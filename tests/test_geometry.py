"""Rig geometry, placement clearances and the generated visualiser data."""

from __future__ import annotations

import math
from dataclasses import replace
from itertools import pairwise

import pytest

from amh5 import config
from amh5.config import (
    ADAPTER,
    AUDIO_SETUPS,
    BOARD_LAYOUTS,
    BREADBOARD_PITCH_MM,
    BREAKOUT,
    BUILDS,
    CONTROLS,
    CRADLE,
    DEFAULT_BUILD,
    DEVICE,
    ESP32_BOARDS,
    ESP32_HEADERS,
    ESP32_PIN_SINK_MA,
    ESP32_PIN_SOURCE_MA,
    ESP32_PINS,
    ESP32_TRAY,
    HAZARD_PINS,
    HUB,
    KEEP_OUTS,
    LIGHTNING_ADAPTER_VRMS,
    MIXER,
    MOUNT_LAYER_MM,
    NETLIST,
    PARTS,
    PHONE,
    PIEZO_ADC,
    PIEZO_DISCS,
    PLACEMENT_A,
    PRINT_BED_MM,
    PRINTS,
    PROJECT_ROOT,
    SIDE_WALL_KEEPOUT_Y_MM,
    AudioSetupName,
    BuildName,
    Circle,
    Material,
    Rect,
)
from amh5.geometry import (
    DATA_DIR,
    board_nets,
    board_pins,
    check_board,
    clearance_mm,
    has_board,
    on_phone,
    placement_conflicts,
    site_files,
    to_scene,
)
from amh5.schematics import schematic_files


def test_site_data_is_up_to_date() -> None:
    """Fails when config changed without running scripts/export_site_data.py."""
    for name, expected in site_files().items():
        assert (DATA_DIR / name).read_text(encoding="utf-8") == expected, name


def test_scene_frame_puts_rear_left_camera_at_positive_x() -> None:
    assert to_scene(PHONE.width_mm / 2, PHONE.length_mm / 2) == pytest.approx((0, 0))
    x, z = to_scene(PHONE.cameras[0].x_mm, PHONE.cameras[0].y_mm)
    assert x > 0 and z < 0


@pytest.mark.parametrize(
    ("a", "b", "expected"),
    [
        (Rect(0, 0, 1, 1), Rect(4, 5, 6, 6), 5.0),
        (Rect(0, 0, 2, 2), Rect(1, 0, 3, 2), -1.0),
        (Circle(0, 0, 2), Circle(5, 0, 2), 3.0),
        (Rect(0, 0, 2, 2), Circle(5, 1, 2), 2.0),
        (Circle(1, 1, 1), Rect(0, 0, 4, 4), -1.5),
    ],
)
def test_clearance(a: Rect | Circle, b: Rect | Circle, expected: float) -> None:
    assert clearance_mm(a, b) == pytest.approx(expected)
    assert clearance_mm(b, a) == pytest.approx(expected)


def test_placement_a_is_clear_of_every_no_metal_zone() -> None:
    assert placement_conflicts(PLACEMENT_A) == []
    assert clearance_mm(PLACEMENT_A.mems, PLACEMENT_A.piezo) == pytest.approx(2.61)
    # Inside the MagSafe surround, so its parts must not be magnetic.
    assert placement_conflicts(PLACEMENT_A, Material.MAGNETIC)


def test_the_matrix_follows_from_the_printed_arrows() -> None:
    """Worked out again from how the board is taped on, without using the matrix itself."""
    assert PLACEMENT_A.vin_row_faces == "piezo"  # and the chip faces away from the glass
    vin = next(p for p in BREAKOUT.pads if p.name == "VIN")
    cs = next(p for p in BREAKOUT.pads if p.name == "CS")
    # In the phone's axes: out of the chip is away from the rear glass, so towards -Z.
    out = (0.0, 0.0, -1.0)
    # The board's own "up" runs from the VIN row to the other one: away from the piezo.
    middle = (PLACEMENT_A.mems.x_min_mm + PLACEMENT_A.mems.x_max_mm) / 2
    away = -math.copysign(1.0, middle - PLACEMENT_A.piezo.x_mm)  # Apple's x runs against phone X
    up = (away * math.copysign(1.0, cs.y_mm - vin.y_mm), 0.0, 0.0)
    # Right = up × out, as on any board seen from above.
    right = (
        up[1] * out[2] - up[2] * out[1],
        up[2] * out[0] - up[0] * out[2],
        up[0] * out[1] - up[1] * out[0],
    )
    x, y = (
        tuple(a * r + b * u for r, u in zip(right, up, strict=True))
        for a, b in (BREAKOUT.x_arrow, BREAKOUT.y_arrow)
    )
    columns = tuple(zip(*PLACEMENT_A.sensor_to_phone, strict=True))
    assert columns == (pytest.approx(x), pytest.approx(y), pytest.approx(out))
    # A real turn, not a mirror image: the arrows stay right-handed.
    (a, b, c), (d, e, f), (g, h, i) = PLACEMENT_A.sensor_to_phone
    assert a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g) == pytest.approx(1)


def test_the_boards_holes_land_where_the_wires_expect_them() -> None:
    mems, piezo = PLACEMENT_A.mems, PLACEMENT_A.piezo
    at = {(p.name, p.y_mm): on_phone(p.x_mm, p.y_mm) for p in BREAKOUT.pads}
    for x, y in at.values():
        assert mems.x_min_mm < x < mems.x_max_mm and mems.y_min_mm < y < mems.y_max_mm
    rows = {y: {x for (_, row), (x, _) in at.items() if row == y} for y in (2.54, 15.24)}
    near, far = (abs(next(iter(rows[y])) - piezo.x_mm) for y in (2.54, 15.24))
    assert near < far and all(len(x) == 1 for x in rows.values())
    # Every wire of the netlist has one hole, and the hub takes them in the same order but for VIN.
    wired = {p.wire: on_phone(p.x_mm, p.y_mm)[1] for p in BREAKOUT.pads if p.wire}
    ends = {end for net in NETLIST for end in net.ends if end.startswith("mems.")}
    assert set(wired) == ends and len(ends) == 6
    hub = {
        end: int(plug.split(".")[1])
        for net in NETLIST
        for plug in net.ends
        for end in net.ends
        if plug.startswith("hub_a.") and end in ends
    }
    order = sorted(ends - {"mems.VIN"}, key=hub.get)
    assert [wired[e] for e in order] == sorted(wired[e] for e in order)


def test_the_breakout_agrees_with_itself() -> None:
    (long, wide), board = BREAKOUT.outline_mm, BREAKOUT
    for key in ("adxl345", "lis3dh"):
        assert PARTS[key].size_mm == pytest.approx((long, wide, board.height_mm))
    for x, y in board.holes_mm:
        assert (min(x, long - x), min(y, wide - y)) == pytest.approx((board.corner_radius_mm,) * 2)
    for item in board.items:
        w, h, _ = item.size_mm
        assert w / 2 <= item.x_mm <= long - w / 2 and h / 2 <= item.y_mm <= wide - h / 2
    ys = {p.y_mm for p in board.pads}
    assert max(ys) - min(ys) == pytest.approx(12.70)
    for row in ys:
        xs = [p.x_mm for p in board.pads if p.y_mm == row]
        assert all(b - a == pytest.approx(BREADBOARD_PITCH_MM) for a, b in pairwise(xs))


def test_either_piezo_disc_fits() -> None:
    c, first = CRADLE, PIEZO_DISCS[0]
    assert PARTS["piezo"].size_mm == (first.plate_mm[0], first.plate_mm[0], first.total_mm)
    for disc in PIEZO_DISCS:
        # A second disc may be a little larger than the one the jig is made for, by its tolerance.
        largest = disc.plate_mm[0] + (disc.plate_tolerance_mm or 0)
        assert largest <= PLACEMENT_A.piezo.diameter_mm + 2 * c.jig_gap_mm
        assert (
            placement_conflicts(
                replace(PLACEMENT_A, piezo=replace(PLACEMENT_A.piezo, diameter_mm=largest))
            )
            == []
        )
        assert (disc.electrode_mm or 0) < disc.ceramic_mm < disc.plate_mm[0]
        assert disc.plate_mm[1] < disc.total_mm < BREAKOUT.height_mm


def test_the_sensors_hang_clear_of_the_hatch() -> None:
    lowest = BREAKOUT.height_mm + MOUNT_LAYER_MM + max(CRADLE.settle_mm)
    assert CRADLE.cavity_depth_mm - lowest >= CRADLE.min_clearance_mm


def test_the_fuse_is_slow() -> None:
    low, high = HUB.fuse_short_a
    assert (low, high) == pytest.approx((0.30, 0.45), abs=0.005)
    assert low * 1000 > HUB.fuse_trip_ma  # a dead short does trip it, in the end


def test_conflict_check_catches_a_bad_placement() -> None:
    over_actuator = Rect.centred(65.0, 130.5, *BREAKOUT.outline_mm[::-1])
    moved = replace(PLACEMENT_A, mems=over_actuator)
    assert "bottom_corner_far_side" in {z.name for _, z in placement_conflicts(moved)}


def test_sensor_cavity_leaves_the_minimum_clearance() -> None:
    c = CRADLE.sensor_cavity
    m, p = PLACEMENT_A.mems, PLACEMENT_A.piezo
    r = p.diameter_mm / 2
    for x0, y0, x1, y1 in (
        (m.x_min_mm, m.y_min_mm, m.x_max_mm, m.y_max_mm),
        (p.x_mm - r, p.y_mm - r, p.x_mm + r, p.y_mm + r),
    ):
        gaps = (x0 - c.x_min_mm, y0 - c.y_min_mm, c.x_max_mm - x1, c.y_max_mm - y1)
        assert min(gaps) >= CRADLE.min_clearance_mm


def test_cradle_pads_leave_the_camera_pocket_free() -> None:
    pocket = Rect(0, 0, *CRADLE.camera_pocket_mm)
    assert all(clearance_mm(pocket, p) >= 0 for p in CRADLE.pads)


def test_keep_outs_lie_on_the_phone() -> None:
    for zone in KEEP_OUTS:
        if isinstance(zone.shape, Rect):
            assert 0 <= zone.shape.x_min_mm < zone.shape.x_max_mm <= PHONE.width_mm, zone.name
            assert 0 <= zone.shape.y_min_mm < zone.shape.y_max_mm <= PHONE.length_mm, zone.name


def test_magsafe_surround_matches_its_second_dimension() -> None:
    # The drawing gives both R 52.49 and the height where the arc meets the edge.
    half_chord = math.sqrt(52.49**2 - (PHONE.width_mm / 2) ** 2)
    assert PHONE.length_mm / 2 + half_chord == pytest.approx(115.52, abs=0.02)


def _pin(ref: str) -> str:
    header, number = ref.removeprefix("esp32.").split("-")
    return ESP32_HEADERS[header][int(number) - 1]


def test_netlist_lands_on_the_configured_pins() -> None:
    assert [len(h) for h in ESP32_HEADERS.values()] == [22, 22]
    expected = {
        "3V3": "3V3",
        "3V3_C": "3V3",
        "GND": "G",
        "GND_C": "G",
        "SCK": str(ESP32_PINS.sck),
        "MOSI": str(ESP32_PINS.mosi),
        "MISO": str(ESP32_PINS.miso),
        "CS": str(ESP32_PINS.cs),
        "ADC": str(PIEZO_ADC.adc_gpio),
        "BTN_SYNC": str(CONTROLS.sync_gpio),
        "BTN_MARK": str(CONTROLS.mark_gpio),
        "LED": str(CONTROLS.led_gpio),
        "PULSE": str(CONTROLS.pulse_gpio),
        "GND_BTN": "G",
        "GND_SYNC": "G",
    }
    found = {
        net.name: _pin(end)
        for net in NETLIST
        for end in net.ends
        if end.startswith(("esp32.J1", "esp32.J3"))
    }
    assert found == expected


def test_hub_limits_every_fault_the_pins_can_see() -> None:
    assert HUB.signal_fault_ma < min(ESP32_PIN_SOURCE_MA, ESP32_PIN_SINK_MA)
    # The worst ADXL345 supply drop, across a fuse that has already tripped once.
    assert 0.14 / 1000 * HUB.fuse_max_ohms < 0.01
    # A 5 MHz clock bit is high for 100 ns; 50 pF of wire and pins must settle well inside it.
    assert 5 * HUB.signal_series_ohms * 50e-12 < 100e-9


def test_nothing_reaches_the_sensor_unprotected() -> None:
    """Apart from ground, no net joins the ESP32-S3 or an audio input straight to a sensor."""
    for net in NETLIST:
        owners = {end.split(".")[0] for end in net.ends}
        if not net.name.startswith("GND"):
            assert not ("esp32" in owners and owners & {"mems", "piezo", "sw1", "sw2"}), net.name
        if owners & {"trs", "umc", "umc202"} and "piezo" in owners:
            assert {"d3", "d4"} <= owners, net.name


def test_piezo_ground_stays_apart_from_the_accelerometers() -> None:
    piezo = [net for net in NETLIST if net.path == "B"]
    assert piezo
    assert not {end for net in piezo for end in net.ends if end.startswith(("esp32", "hub_a"))}


def test_no_net_touches_a_hazard_pin() -> None:
    assert {_pin(p) for p in HAZARD_PINS} == {"5V"}
    assert not {end for net in NETLIST for end in net.ends} & set(HAZARD_PINS)


def test_net_names_are_unique() -> None:
    names = [net.name for net in NETLIST]
    assert len(names) == len(set(names))


def test_no_two_wires_share_a_header_pin() -> None:
    used = [end for net in NETLIST for end in net.ends if end.startswith("esp32.J")]
    assert len(used) == len(set(used))


def test_cradle_fits_the_print_bed() -> None:
    assert len(CRADLE.modules_mm) == 12
    assert CRADLE.cradle_gap_mm >= 10  # nothing hard reaches the phone's own print
    for name, size in CRADLE.modules_mm.items():
        assert max(size) <= PRINT_BED_MM, name


def test_the_adapter_adds_up_and_its_saddle_takes_every_length() -> None:
    assert ADAPTER.overall_mm == pytest.approx(82.0)
    assert ADAPTER.overall_mm - ADAPTER.tip_mm == pytest.approx(
        76.0
    )  # what sticks out of the phone
    saddle, face = CRADLE.arm_saddle_mm, PHONE.length_mm / 2
    assert face + sum(saddle) / 2 == pytest.approx(142, abs=0.5)  # in the cradle's own frame
    low, high = ADAPTER.slack_range_mm
    assert low <= ADAPTER.slack_mm <= high
    for overall in (*ADAPTER.overall_range_mm, ADAPTER.overall_mm):
        for slack in (low, ADAPTER.slack_mm, high):
            start, end = ADAPTER.body_span_mm(overall, slack)
            # The whole saddle stays under the socket's body, and never reaches the bendy cable.
            assert start <= saddle[0] and saddle[1] <= end, (overall, slack)
            # The longest plug still ends before the strain relief, which is 8 mm long.
            assert end + ADAPTER.lead_plug_mm[1] <= CRADLE.arm_clamp_mm - 4, (overall, slack)
    # The arm ends just past the strain relief, and one piece with the cradle would not fit the bed.
    lip = CRADLE.wall_gap_mm + CRADLE.wall_mm
    assert CRADLE.arm_clamp_mm + 4 < lip + CRADLE.arm_mm[0] < CRADLE.arm_clamp_mm + 8
    assert CRADLE.bay_outside_mm[0] + CRADLE.arm_mm[0] > PRINT_BED_MM


def test_the_hatch_buttons_clear_the_desk_the_pads_the_phone_and_the_sensors() -> None:
    long, wide, thick = CRADLE.hatch_button_mm
    across, high = CRADLE.hatch_boss_mm
    screw, _, head = CRADLE.hatch_screw_mm
    gap = CRADLE.foot_mm - 0.1 - thick
    assert gap >= 1.0 - 1e-9 and head < thick  # the countersunk head sits inside the button
    # The screw ends inside its closed boss, with at least twice its own width of thread.
    tip, top = gap + screw, CRADLE.foot_mm + CRADLE.floor_mm + high
    assert tip <= top - 0.8 and tip - CRADLE.foot_mm >= 6
    # The phone cannot reach the boss: settled as far as it goes, and pressed by another millimetre.
    glass = CRADLE.foot_mm + CRADLE.floor_mm + CRADLE.cavity_depth_mm
    assert glass - max(CRADLE.settle_mm) - 1 - top >= 8
    edge = CRADLE.sensor_cavity.y_max_mm + CRADLE.hatch_ledge_mm
    for x, y in CRADLE.hatch_button_at_mm:
        boss = Circle(x, y, across)
        assert min(clearance_mm(boss, pad) for pad in CRADLE.pads) >= 1.5
        for sensor in (PLACEMENT_A.mems, PLACEMENT_A.piezo):
            assert clearance_mm(boss, sensor) >= CRADLE.min_clearance_mm
        # Shut, it reaches well under the hatch. Turned aside, it is clear of the opening.
        assert y - (long - wide / 2) < edge - 5 and y - wide / 2 > edge + 1
    # The hatch's weight lies between the two.
    xs = [x for x, _ in CRADLE.hatch_button_at_mm]
    middle = (CRADLE.sensor_cavity.x_min_mm + CRADLE.sensor_cavity.x_max_mm) / 2
    assert min(xs) < middle < max(xs)


def test_the_jigs_stub_is_sturdy_and_misses_the_disc() -> None:
    piezo, mems, play = PLACEMENT_A.piezo, PLACEMENT_A.mems, CRADLE.jig_gap_mm
    reach = piezo.diameter_mm / 2 + play
    down = reach - CRADLE.jig_stub_mm
    width = mems.x_min_mm - play - (piezo.x_mm + math.sqrt(reach**2 - down**2))
    assert width >= 4 and CRADLE.jig_stub_mm / width < 1.2


def test_the_corner_feet_always_carry_the_cradle() -> None:
    """The foam foot pushes up at the arm's end. Even an empty shell of no weight must stay down."""
    across, along, tall = CRADLE.arm_foot_mm
    gap = CRADLE.foot_mm + CRADLE.floor_mm
    assert 0 < tall - gap <= 1
    push = (
        32e3 * (tall - gap) / tall * across * along * 1e-6
    )  # newtons, on the firmest foam allowed
    half = CRADLE.bay_outside_mm[0] / 2 - 7  # from the middle to the rubber feet
    reach = PHONE.length_mm / 2 + CRADLE.arm_clamp_mm
    assert push * (reach + half) < 0.7 * DEVICE.mass_g / 1000 * 9.81 * half


def test_the_adapter_leaves_the_port_level() -> None:
    port = CRADLE.foot_mm + CRADLE.floor_mm + CRADLE.cavity_depth_mm + PHONE.depth_mm / 2
    least, most = CRADLE.settle_mm
    assert port - most < CRADLE.port_height_mm < port - least
    assert CRADLE.wall_drop_mm >= most


def test_new_pins_are_safe() -> None:
    pins = {CONTROLS.sync_gpio, CONTROLS.mark_gpio, CONTROLS.led_gpio, CONTROLS.pulse_gpio}
    taken = {ESP32_PINS.cs, ESP32_PINS.mosi, ESP32_PINS.sck, ESP32_PINS.miso, PIEZO_ADC.adc_gpio}
    assert len(pins) == 4
    assert not pins & (taken | {*ESP32_PINS.reserved_psram, *ESP32_PINS.reserved_strapping})


@pytest.mark.parametrize("setup", list(AUDIO_SETUPS))
def test_each_audio_setup_is_complete_and_within_limits(setup) -> None:
    nets = [n for n in NETLIST if n.in_setup(setup) and n.path != "C"]
    ends = [end for net in nets for end in net.ends]
    assert len(ends) == len(set(ends))  # nothing is wired twice
    for needed in ("phone_plug.tip", "phone_plug.ring", "piezo.ceramic", "sync_plug.tip"):
        assert needed in ends
    spec = AUDIO_SETUPS[setup]
    assert spec.line_max_vrms > max(LIGHTNING_ADAPTER_VRMS, CONTROLS.pulse_voltage)
    # Every input that the setup lists is wired, and no other one.
    boxes = {"umc", "umc202", "uca"}
    wired = {end.split("_")[0] for end in ends if end.split(".")[0] in boxes and "USB" not in end}
    assert len(wired) == len(spec.inputs)


def test_the_mixer_leaves_a_clear_sync_pulse() -> None:
    """Worked out the long way round: Kirchhoff's current law at the mix, phone paused."""
    r, r6, r7 = MIXER.channel_ohms, CONTROLS.pulse_series_ohms, CONTROLS.pulse_shunt_ohms
    node = 3.3 / r6 / (1 / r6 + 1 / r7 + 2 / r)
    assert MIXER.sync_volts == pytest.approx(node)
    assert MIXER.sync_volts == pytest.approx(0.105, abs=0.003)
    # One channel driven, the other and the pulse at zero.
    assert MIXER.phone_gain == pytest.approx(1 / r / (1 / r6 + 1 / r7 + 2 / r))
    assert MIXER.phone_gain == pytest.approx(0.32, abs=0.005)
    # Even a 10 kΩ line input, which Behringer does not state, takes little off.
    assert MIXER.output_ohms / (MIXER.output_ohms + 10_000) < 0.05


def test_the_phones_sound_cannot_hurt_the_sync_pin() -> None:
    """In the mix it reaches GPIO 15 backwards through R6. Worst case: both channels at full volume."""
    loudest = 2 * MIXER.phone_gain * LIGHTNING_ADAPTER_VRMS * math.sqrt(2)
    assert loudest / CONTROLS.pulse_series_ohms < 0.1e-3


def test_two_inputs_take_every_signal() -> None:
    two = AUDIO_SETUPS[AudioSetupName.TWO_INPUT]
    assert (two.phone_stereo, two.one_clock, two.sync_on_phone_input) == (False, True, True)
    assert two.piezo_hears_haptics and two.inst_max_vrms == pytest.approx(0.55, abs=0.01)
    ends = {end for net in NETLIST if AudioSetupName.TWO_INPUT in net.setups for end in net.ends}
    assert not {e for e in ends if e.startswith(("c1", "trs", "soundcard", "hub.mic"))}
    # The mixer's parts and leads are the small box's, not copies.
    shared = {n.name for n in NETLIST if len(n.setups) == 2}
    assert shared == {"PHONE_L", "PHONE_R", "PHONE_GND", "MIX_L", "MIX_R"}


def test_builds_come_in_order_and_start_on_the_breadboard() -> None:
    assert list(BUILDS) == list(BuildName) and DEFAULT_BUILD is BuildName.UMC202HD
    assert [(b.audio.value, b.piezo_path) for b in BUILDS.values()] == [
        ("two_input", "B"),
        ("small_box", "C"),
        ("small_box", "B"),
        ("one_box", "B"),
    ]
    assert {b.hub_board for b in BUILDS.values()} == {"breadboard"}
    assert [name for name, b in BUILDS.items() if b.sound_card] == [BuildName.UCA222_CARD]


@pytest.mark.parametrize("name", list(BUILDS))
def test_each_build_is_wired_once_and_prints_only_what_it_needs(name) -> None:
    build = BUILDS[name]
    ends = [end for net in build.nets for end in net.ends]
    assert len(ends) == len(set(ends))
    # The piezo has one plug: in the hub or on the Path C board, never in both.
    assert ("hub_b.1" in ends, "hub_c.1" in ends) == (
        build.piezo_path == "B",
        build.piezo_path == "C",
    )
    assert ("trs.tip" in ends) == ("soundcard.USB" in ends) == build.sound_card
    extra = set(build.prints) & {"mixer_tray", "card_tray", "path_c_tray"}
    assert (
        extra
        == {
            BuildName.UMC202HD: {"mixer_tray"},
            BuildName.UCA222_ESP32: {"mixer_tray", "path_c_tray"},
            BuildName.UCA222_CARD: {"mixer_tray", "card_tray"},
            BuildName.UMC404HD: set(),
        }[name]
    )
    files = set(schematic_files())
    assert {f"{d}.svg" for d in build.drawings} <= files


def test_the_parts_list_covers_every_build_and_print() -> None:
    text = (PROJECT_ROOT / "hardware" / "bom" / "BOM.md").read_text(encoding="utf-8")
    for build in BUILDS.values():
        assert build.title in text, build.title
    counts = next(line for line in text.splitlines() if line.startswith("| Printed pieces |"))
    assert [int(n) for n in counts.split("|")[2:6]] == [len(b.prints) for b in BUILDS.values()]
    for name, (long, wide) in CRADLE.modules_mm.items():
        title = {"card_tray": "Card tray", "esp32_tray": "ESP32 tray", "path_c_tray": "Path C tray"}
        row = f"| {title.get(name, name.replace('_', ' ').capitalize())}"
        line = next(line for line in text.splitlines() if line.startswith(row))
        # Halves go up, as on the page.
        assert f"{int(wide + 0.5)} × {int(long + 0.5)} mm" in line, name
        assert PRINTS[name].holds in line and PRINTS[name].on_bed in line, name


def test_every_print_has_a_name_of_its_own() -> None:
    assert list(PRINTS) == list(CRADLE.modules_mm)
    for field in ("name", "label", "part"):
        assert len({getattr(p, field) for p in PRINTS.values()}) == len(PRINTS), field


def test_tray_screws_hold_and_stay_off_the_desk() -> None:
    """A nylon M3 × 6 mm screw through a tray or the arm, into 3 mm of the print below."""
    below = CRADLE.foot_mm + CRADLE.floor_mm
    for plate in (CRADLE.tray_floor_mm, CRADLE.floor_mm):
        tip = below + plate - 6
        assert 1 <= tip <= CRADLE.foot_mm  # through the whole floor, and clear of the desk


def test_stored_setup_names_never_change() -> None:
    assert {s.value for s in AudioSetupName} == {"one_box", "small_box", "two_input"}


def test_cradle_pads_support_only_the_perimeter() -> None:
    for pad in CRADLE.pads:
        assert clearance_mm(pad, PHONE.camera_plateau) > 0
        assert clearance_mm(pad, CRADLE.sensor_cavity) > 0
        assert 0 < pad.x_min_mm < pad.x_max_mm < PHONE.width_mm
        assert 0 < pad.y_min_mm < pad.y_max_mm < PHONE.length_mm


def test_foam_keeps_off_the_patches_and_the_side_wall_window() -> None:
    """There, even foam must have the same thickness everywhere."""
    patches = [z for z in KEEP_OUTS if z.name.startswith("patch_")]
    assert len(patches) == 3
    for pad in CRADLE.pads:
        for patch in patches:
            assert clearance_mm(pad, patch.shape) > 1, patch.name
    half = CRADLE.side_bumper_length_mm / 2
    low, high = CRADLE.side_bumper_y_mm - half, CRADLE.side_bumper_y_mm + half
    assert high < SIDE_WALL_KEEPOUT_Y_MM[0]
    # Behind the bumpers the walls are at full height: past the lowered part beside the buttons.
    assert low > max(CRADLE.button_scallop_y_mm[1], CRADLE.side_button_scallop_y_mm[1])
    for f in PHONE.edge_features:
        assert abs(f.y_mm - CRADLE.side_bumper_y_mm) > f.length_mm / 2 + half, f.name


def test_microphones_are_two_of_the_bottom_holes() -> None:
    four, six = PHONE.bottom_ports_mic_x_mm, PHONE.bottom_ports_speaker_x_mm
    second = four[1] - (four[1] - four[0]) / (four[2] - 1)
    assert PHONE.bottom_mics_x_mm == pytest.approx((second, six[0]), abs=0.001)


@pytest.mark.parametrize("name", ["README.md", "CLAUDE.md", "hardware/bom/BOM.md"])
def test_documents_state_the_phones_exact_size(name: str) -> None:
    text = (PROJECT_ROOT / name).read_text(encoding="utf-8")
    assert f"{PHONE.length_mm} × {PHONE.width_mm} × {PHONE.depth_mm:.2f}" in text
    assert "160.8 " not in text and "78.1 " not in text


@pytest.mark.parametrize("board", ESP32_BOARDS.values(), ids=lambda b: b.title)
def test_esp32_boards_add_up_and_fit_their_tray(board) -> None:
    long, wide, thick = board.size_mm
    # Pin 1, the row of pins and pin 22 fill the length, and the rows lie on the board.
    assert board.first_pin_mm + 21 * 2.54 + board.last_pin_mm == pytest.approx(long, abs=0.02)
    assert (wide - board.row_spacing_mm) / 2 == pytest.approx(1.27)
    assert board.row_spacing_mm / 2.54 == pytest.approx(round(board.row_spacing_mm / 2.54))
    assert [s.native for s in board.sockets].count(True) == 1
    # The tray holds the widest part of every board, and its shared pegs miss what stands on it.
    tray_long, tray_wide = ESP32_TRAY.size_mm(board)
    assert wide / 2 + ESP32_TRAY.play_mm + ESP32_TRAY.post_mm <= tray_wide / 2
    far = ESP32_TRAY.usb_end_mm + long
    assert ESP32_TRAY.pegs_mm[1][1] + 1.9 + 1.2 < far - ESP32_TRAY.rests_mm[1][1]
    # The plug can be pulled out while the board is clipped in: the tie stands further behind the plug's
    # body than the plug goes into the socket. The stops beside it never stand behind it.
    tie = ESP32_TRAY.tie_mm + CRADLE.tie_slot_mm[0] / 2
    mouth = ESP32_TRAY.usb_end_mm - board.socket_lip_mm
    assert mouth - ESP32_TRAY.plug_mm[1] - tie > ESP32_TRAY.plug_shell_mm + 0.5
    stops, half = ESP32_TRAY.stops_mm(board), ESP32_TRAY.plug_mm[0] / 2
    assert sum(b - a for a, b in stops) >= 11
    for a, b in stops:
        assert b <= board.native.x_mm - half or a >= board.native.x_mm + half
        assert -wide / 2 < a < b < wide / 2
    # A hook's lip is beside pins that no wire ever uses, on both headers.
    reach = (ESP32_TRAY.hook_long_mm / 2 + 1) / 2.54
    used = [end.split("-") for n in NETLIST for end in n.ends if end.startswith("esp32.J")]
    assert all(abs(int(number) - ESP32_TRAY.hook_pin) > reach for _, number in used)
    assert thick == 1.6


# --- The small boards, hole by hole ---


@pytest.mark.parametrize("key", BOARD_LAYOUTS)
def test_every_board_can_be_built_on_the_grid_and_joins_what_the_netlist_says(key: str) -> None:
    check_board(key)
    used = [build for build in BUILDS.values() if has_board(key, build)]
    assert used
    for build in used:
        wanted = {
            n.name for n in build.nets if any(e in board_pins(BOARD_LAYOUTS[key]) for e in n.ends)
        }
        assert set(board_nets(key, build)) == wanted


def test_every_joint_of_the_netlist_has_a_hole_on_one_board() -> None:
    boards = [set(board_pins(board)) for board in BOARD_LAYOUTS.values()]
    owners = {end.split(".")[0] for board in boards for end in board}
    for net in NETLIST:
        for end in net.ends:
            here = [board for board in boards if end in board]
            assert len(here) == (end.split(".")[0] in owners), end


@pytest.mark.parametrize(
    ("key", "change", "message"),
    [
        ("sync", {"links": ("F25 G25", "B25 D25 D27")}, "BTN_SYNC_S is not joined"),
        ("mixer", {"links": ("E4 D4", "I4 J4", "D8 D6 I6 I8 K8", "G2 L2 L10 G10", "D4 D6")}, "touches"),
        ("path_c", {"wire_holes": {"r2.1": "B2", "d2.cathode": "L10", "d2.anode": "F11"}}, "more than one"),
        ("pod", {"links": ("D2 D8 C8", "H2 H4 J4 J10 N10", "J10 H10", "K2 K4", "N2 N8", "H4 H8")}, "touches"),
        ("path_c", {"edge_mm": (1.27, 0.0), "wire_holes": {"r2.1": "A2", "d2.cathode": "L10", "d2.anode": "F11"}}, "foot"),
    ],
)  # fmt: skip
def test_a_wrong_board_is_refused(monkeypatch, key: str, change: dict, message: str) -> None:
    monkeypatch.setitem(BOARD_LAYOUTS, key, replace(BOARD_LAYOUTS[key], **change))
    with pytest.raises(ValueError, match=message):
        check_board(key)


def test_real_legs_reach_the_holes_of_the_grid() -> None:
    """A leg may be up to a quarter of a millimetre beside the middle of its hole."""
    socket, switch = config.MINI_SOCKET, config.SWITCH
    pairs = [
        (socket.pin_rows_mm[1] - socket.pin_rows_mm[0], 2),
        (socket.tip_to_ring_mm, 4),
        (switch.pins_mm[0], 5),
        (switch.pins_mm[1], 2),
        (config.LED.leg_pitch_mm, 1),
        (5 * 2.5, 5),  # the 6-way plug
    ]
    for real, holes in pairs:
        assert abs(real - holes * 2.54) / 2 <= 0.25, (real, holes)


def test_the_pieces_of_every_plug_add_up_to_its_makers_length() -> None:
    for plug in config.AUDIO_PLUGS.values():
        assert sum(p.long_mm for p in plug.pieces) == pytest.approx(plug.overall_mm, abs=0.01)
        assert max(max(p.across_mm) for p in plug.pieces) == pytest.approx(plug.diameter_mm)


def test_a_print_says_what_to_measure_until_it_is_measured(monkeypatch) -> None:
    tray = PRINTS["card_tray"]
    assert len(tray.measure_first) == 2
    for key in tray.fits:
        monkeypatch.setitem(PARTS, key, replace(PARTS[key], measured=True))
    assert tray.measure_first == ()
    assert not PRINTS["phone_cradle"].measure_first
