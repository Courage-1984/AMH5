"""Rig geometry, placement clearances and the generated visualiser data."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest

from amh5.config import (
    ADAPTER,
    AUDIO_SETUPS,
    BUILDS,
    CONTROLS,
    CRADLE,
    DEFAULT_BUILD,
    DEVICE,
    ESP32_HEADERS,
    ESP32_PIN_SINK_MA,
    ESP32_PIN_SOURCE_MA,
    ESP32_PINS,
    HAZARD_PINS,
    HUB,
    KEEP_OUTS,
    LIGHTNING_ADAPTER_VRMS,
    MIXER,
    NETLIST,
    PHONE,
    PIEZO_ADC,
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
    clearance_mm,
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
    assert clearance_mm(PLACEMENT_A.mems, PLACEMENT_A.piezo) == pytest.approx(2.0)
    # Inside the MagSafe surround, so its parts must not be magnetic.
    assert placement_conflicts(PLACEMENT_A, Material.MAGNETIC)


def test_conflict_check_catches_a_bad_placement() -> None:
    over_actuator = Rect.centred(65.0, 130.5, 19.0, 25.0)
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
