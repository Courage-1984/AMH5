"""The to-scale drawings: that they show the shapes they are made from, and nothing else."""

from __future__ import annotations

import math
import re
import xml.etree.ElementTree as ET

import numpy as np
import pytest

from amh5 import config, drawings
from amh5.config import BUILDS, CRADLE, ESP32_BOARDS, ESP32_TRAY, PRINTS
from amh5.drawings import (
    ABOVE,
    BUILD_KEYS,
    FROM_Z,
    INDEX_DATA_PATH,
    INDEX_PATH,
    PRINT_VIEWS,
    Solid,
    bounds,
    drawing_index,
    edges,
    heights_at,
    index_data,
    index_page,
    mm,
    print_solids,
    rounds,
    shapes,
    sight,
)
from amh5.schematics import SCHEMATICS_DIR, schematic_files

SVG = "{http://www.w3.org/2000/svg}"


def _box(x0: float, x1: float, y0: float, y1: float, z0: float, z1: float, **more) -> Solid:
    return Solid(y0, y1, (x0, x1, z0, z1), (x0, x1, z0, z1), **more)


# --- Seeing a shape ---


def test_two_flush_blocks_look_like_one() -> None:
    whole = edges([_box(0, 20, 0, 3, 0, 10)], ABOVE)
    halves = edges([_box(0, 8, 0, 3, 0, 10), _box(8, 20, 0, 3, 0, 10)], ABOVE)
    assert sorted(whole) == sorted(halves) and len(whole) == 4
    # A step shows, and what lies under a higher block does not.
    step = edges([_box(0, 20, 0, 3, 0, 10), _box(5, 9, 3, 6, 2, 8)], ABOVE)
    assert len(step) == 8
    hidden = edges([_box(0, 20, 0, 3, 0, 10), _box(5, 9, 0, 2, 2, 8)], ABOVE)
    assert sorted(hidden) == sorted(whole)


def test_a_slope_and_a_section_come_out_exactly() -> None:
    wedge = Solid(0, 2, (0, 10, 0, 10), (2, 8, 0, 10))
    side = edges([wedge], FROM_Z)
    slopes = [(a, b) for a, b in side if a[0] != b[0] and a[1] != b[1]]
    assert sorted(round(math.dist(a, b), 6) for a, b in slopes) == pytest.approx([math.sqrt(8)] * 2)
    # Cut across the middle: the same trapezium.
    cut = edges([wedge], FROM_Z, -5)
    assert sorted(cut) == sorted(side)


def test_holes_are_seen_through_and_their_walls_show_in_a_section() -> None:
    plate = _box(
        0, 20, 0, 3, 0, 10, holes=({"x": 5, "z": 5, "r": 2}, {"x": 14, "z": 5, "w": 4, "d": 2})
    )
    assert np.isnan(heights_at([plate], ABOVE, np.array([[5.0, 5.0], [14.0, 5.0]]))).all()
    assert heights_at([plate], ABOVE, np.array([[10.0, 5.0]]))[0] == 3
    ((middle, radius, _, shown),) = rounds([plate], ABOVE)
    assert (middle, radius, all(shown)) == ((5, 5), 2, True)
    # Cut through both: solid, hole, solid, slot, solid.
    at = np.array([[1.0, -1.5], [5.0, -1.5], [10.0, -1.5], [14.0, -1.5], [18.0, -1.5]])
    assert sight([plate], FROM_Z, at, -5.0)[1].tolist() == [0, 1, 0, 1, 0]
    uprights = sorted({round(a[0], 3) for a, b in edges([plate], FROM_Z, -5.0) if a[0] == b[0]})
    assert uprights == [0, 3, 7, 12, 16, 20]


# --- The prints ---


@pytest.mark.parametrize("key", PRINT_VIEWS)
def test_every_size_on_a_print_sheet_is_one_of_its_shape(key: str) -> None:
    solids = print_solids(key)
    b = bounds(solids)
    # The shape is as large as the print list says.
    long, wide = CRADLE.modules_mm[key]
    rail = CRADLE.wire_rail_mm[1] if key == "phone_cradle" else 0
    assert (b[5] - b[4], b[1] - b[0]) == pytest.approx((long, wide + rail), abs=0.6)
    # Every number along its edges is the place of a face of some block, seen from one of the corners.
    faces = {axis: set() for axis in "xyz"}
    for s in solids:
        for rect in (s.bottom, s.top):
            faces["x"] |= {rect[0], rect[1]}
            faces["z"] |= {rect[2], rect[3]}
        faces["y"] |= {s.y0, s.y1}
        for h in s.holes:
            half = (h["r"], h["r"]) if "r" in h else (h["w"] / 2, h["d"] / 2)
            faces["x"] |= {h["x"] - half[0], h["x"] + half[0]}
            faces["z"] |= {h["z"] - half[1], h["z"] + half[1]}
        if s.round:
            x, z, r = s.round
            faces["x"] |= {x - r, x + r}
            faces["z"] |= {z - r, z + r}
    allowed = {
        round(abs(v - end), 2)
        for i, axis in enumerate("xyz")
        for v in faces[axis]
        for end in b[2 * i : 2 * i + 2]
    }
    root = ET.fromstring(schematic_files()[f"print-{key.replace('_', '-')}.svg"])
    rulers = [
        t.text
        for t in root.iter(f"{SVG}text")
        if t.get("font-size") == "11"
        and t.get("fill") == drawings.DIM
        and t.get("text-anchor") == "end"
    ]
    assert len(rulers) > 10
    for text in rulers:
        assert any(abs(float(text) - a) < 0.021 for a in allowed), (key, text)
    # The outside of the whole print is always there.
    for i in range(3):
        assert mm(b[2 * i + 1] - b[2 * i]) in rulers, (key, "xyz"[i])


def test_every_hole_of_a_print_is_in_its_table() -> None:
    for key in PRINT_VIEWS:
        there = {(round(h["x"], 1), round(h["z"], 1)) for s in print_solids(key) for h in s.holes}
        there |= {
            (round(s.round[0], 1), round(s.round[1], 1)) for s in print_solids(key) if s.round
        }
        text = schematic_files()[f"print-{key.replace('_', '-')}.svg"]
        rows = len(re.findall(r">(?:Peg|Boss|Hole|Pilot|Slot)[^<]*<", text))
        assert rows >= len(there), key


def test_the_page_builds_each_tray_at_the_size_of_the_configuration() -> None:
    for name, board in ESP32_BOARDS.items():
        b = bounds(print_solids(f"esp32_tray:{name.value}"))
        assert (b[5] - b[4], b[1] - b[0]) == pytest.approx(ESP32_TRAY.size_mm(board), abs=0.05)


# --- The list ---


def test_the_list_holds_every_drawing_once_and_is_up_to_date() -> None:
    listed = [d.file for found in drawing_index().values() for d in found]
    assert len(listed) == len(set(listed))
    assert {f"{name}.svg" for name in listed} == set(schematic_files())
    assert {p.name for p in SCHEMATICS_DIR.glob("*.svg")} == set(
        schematic_files()
    )  # no old ones left
    assert INDEX_PATH.read_text(encoding="utf-8") == index_page()
    assert INDEX_DATA_PATH.read_text(encoding="utf-8") == index_data()
    for found in drawing_index().values():
        for d in found:
            assert len(d.title.split()) <= 4, d.title
            assert set(d.builds) <= {key.value for key in BUILD_KEYS}


def test_every_print_and_every_board_has_a_sheet() -> None:
    files = set(schematic_files())
    for key in PRINTS:
        assert f"print-{key.replace('_', '-')}.svg" in files or key == "esp32_tray", key
    assert {b for b, *_ in drawings.BOARD_SHEETS.values()} == set(config.BOARD_LAYOUTS)


def test_scaled_drawings_have_a_scale_bar_and_a4_pages_their_true_size() -> None:
    for name, text in drawings.drawing_files().items():
        if name.startswith(("connect-", "leads-")):
            continue  # plugs to scale, cables shortened: they say so
        assert re.search(r">(10|20|50|100) mm<|This bar is 50 mm", text), name
        if name.startswith("true-size"):
            root = ET.fromstring(text)
            box = [float(v) for v in root.get("viewBox").split()]
            assert (root.get("width"), root.get("height")) == (f"{box[2]:g}mm", f"{box[3]:g}mm")
            assert sorted(box[2:]) == [210, 297]


# --- Leads and connections ---


@pytest.mark.parametrize("build", BUILDS)
def test_leads_join_what_the_netlist_joins(build) -> None:
    """Every net that leaves a board or a plug is a wire of one of the leads."""
    b = BUILDS[build]
    leads = {lead.title.split(":")[0]: lead for lead in drawings.leads_of(build)}
    wanted = {"Phone lead", "Sync lead", "Pod lead"}
    wanted |= {"Mixer lead"} if "mixer_tray" in b.prints else set()
    wanted |= {"Piezo lead"} if b.piezo_path == "B" else set()
    assert set(leads) == wanted
    colours = {n.name: n.colour for n in b.nets}
    assert sorted(w[1] for w in leads["Pod lead"].wires) == ["black", "blue", "green", "yellow"]
    phone = [colours[n] for n in colours if n.startswith("PHONE_") and "MIX" not in n]
    assert {w[1] for w in leads["Phone lead"].wires} == set(phone)
    rig = shapes()["rigs"][build.value]
    assert max(lead.drawn_mm for lead in leads.values()) <= max(c["length"] for c in rig["cables"])


def test_every_wire_from_the_esp32_is_in_the_cutting_list() -> None:
    text = schematic_files()["leads-sensors.svg"]
    ends = {e for b in BUILDS.values() for n in b.nets for e in n.ends if e.startswith("esp32.J")}
    for end in ends:
        assert f"({end.removeprefix('esp32.')})" in text, end
