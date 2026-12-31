"""The shopping list and the size limits, against the wiring and the prints."""

from __future__ import annotations

from collections import Counter

import pytest

from amh5.config import (
    ADAPTER,
    BOARD_LAYOUTS,
    BUILDS,
    CRADLE,
    ESP32_BOARDS,
    PARTS,
    PRINTS,
    BuildName,
)
from amh5.geometry import board_parts, has_board
from amh5.shopping import GROUPS, ITEMS, MEASURES, count, shopping_files

BY_KEY = {item.key: item for item in ITEMS}


def test_list_and_page_data_are_up_to_date() -> None:
    for path, text in shopping_files().items():
        assert path.read_text(encoding="utf-8") == text, f"{path.name}: run export_site_data.py"


def test_every_line_is_complete_and_used_by_some_build() -> None:
    assert len(BY_KEY) == len(ITEMS)
    for item in ITEMS:
        assert item.group in GROUPS and item.name, item.key
        assert any(count(item, b) for b in BUILDS), item.key
        assert item.buy == 0 or item.buy >= max(count(item, b) for b in BUILDS), item.key


@pytest.mark.parametrize("build", list(BUILDS))
def test_the_list_holds_what_the_wiring_uses(build: BuildName) -> None:
    """Counted a second way: from the names in the connections, not from the boards."""
    spec = BUILDS[build]
    used = {end.split(".")[0] for net in spec.nets for end in net.ends}
    parts = {p.name: p for key in BOARD_LAYOUTS for p in BOARD_LAYOUTS[key].parts}
    kinds = Counter((parts[n].part, parts[n].value) for n in used if n in parts)
    resistors = {v: n for (part, v), n in kinds.items() if part == "resistor"}
    listed = {
        i.name.removeprefix("Resistor "): count(i, build) for i in ITEMS if i.key.startswith("r_")
    }
    assert {v: n for v, n in listed.items() if n} == resistors
    for part, key in {
        "c1": "c1",
        "c2": "c2",
        "c3": "c3",
        "fuse": "fuse",
        "signal_diode": "signal_diode",
        "led": "led",
    }.items():
        assert count(BY_KEY[key], build) == sum(n for (p, _), n in kinds.items() if p == part), key
    assert count(BY_KEY["mini_socket"], build) == sum(
        n for (p, _), n in kinds.items() if p == "sync_socket"
    )
    assert count(BY_KEY["button"], build) == 2
    for key in BOARD_LAYOUTS:
        assert count(BY_KEY[f"perfboard_{key}"], build) == int(has_board(key, spec)), key


@pytest.mark.parametrize("build", list(BUILDS))
def test_every_part_on_a_board_is_on_the_list(build: BuildName) -> None:
    on_list = {
        "resistor": "r_", "c1": "c1", "c2": "c2", "c3": "c3", "fuse": "fuse", "signal_diode": "signal_diode", "schottky": "bat54s", "led": "led",
        "button": "button", "sync_socket": "mini_socket", "sensor_connector": "xh", "pod_connector": "xh4",
    }  # fmt: skip
    spec = BUILDS[build]
    for key in BOARD_LAYOUTS:
        for part in board_parts(key, spec) if has_board(key, spec) else []:
            stem = on_list[part.part]
            assert any(i.key.startswith(stem) and count(i, build) for i in ITEMS), part.name


def test_each_build_has_one_audio_box_and_the_leads_for_it() -> None:
    boxes = {
        BuildName.UMC202HD: "umc202hd",
        BuildName.UCA222_ESP32: "uca222",
        BuildName.UCA222_CARD: "uca222",
        BuildName.UMC404HD: "umc404hd",
    }
    for build, box in boxes.items():
        assert [k for k in ("umc202hd", "uca222", "umc404hd") if count(BY_KEY[k], build)] == [box]
        assert sum(count(BY_KEY[k], build) for k in ("phone_lead", "phone_y_lead")) == 1
        assert sum(count(BY_KEY[k], build) for k in ("sync_mini", "sync_rca", "sync_jack")) == 1
        assert count(BY_KEY["soundcard"], build) == int(BUILDS[build].sound_card)


# --- What to measure ---


def test_every_print_that_has_to_wait_has_its_parts_measured() -> None:
    for key, spec in PRINTS.items():
        for part in spec.fits:
            found = [
                m
                for m in MEASURES
                if key in m.prints and (m.key == part or m.key.startswith(f"{part}_"))
            ]
            assert found, f"{key} waits for {part}"
            assert any(s.low is not None or s.high is not None for m in found for s in m.sizes)


def test_what_we_assume_lies_inside_every_limit() -> None:
    for m in MEASURES:
        assert (
            bool(m.prints) or m.key == "mount_tape" or all(s.low is s.high is None for s in m.sizes)
        ), m.key
        for s in m.sizes:
            assert s.low is None or s.low < s.assumed, (m.key, s)
            assert s.high is None or s.assumed <= s.high, (m.key, s)


def test_limits_are_the_room_in_the_print() -> None:
    sizes = {m.key: {s.name: s for s in m.sizes} for m in MEASURES}
    bread = PARTS["hub_breadboard"].size_mm
    assert sizes["hub_breadboard"]["Length"].high == pytest.approx(
        bread[0] + 2 * CRADLE.board_play_mm - 0.1
    )
    assert sizes["piezo"]["Across"].high < PARTS["piezo"].size_mm[0] + 2 * CRADLE.jig_gap_mm
    adapter = sizes["lightning_adapter"]["Length"]
    assert (adapter.low, adapter.high) == ADAPTER.overall_range_mm
    for name, board in ESP32_BOARDS.items():
        assert sizes[f"esp32_{name.value}"]["Length"].assumed == board.size_mm[0]
    # The hatch buttons must not scrape along the desk.
    assert sizes["rubber_feet"]["Height"].low > CRADLE.hatch_button_mm[2] + 0.5
