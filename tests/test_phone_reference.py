"""Our own iPhone drawings and table: up to date, and consistent with themselves."""

from __future__ import annotations

import re
import subprocess
import xml.etree.ElementTree as ET

import pytest

from amh5 import config
from amh5.config import PHONE, PROJECT_ROOT
from amh5.geometry import BODY, smooth
from amh5.schematics import (
    AUDIO_SPEC_PATH,
    FILES,
    SPEC_PATH,
    _tolerance,
    audio_box_files,
    audio_box_table,
    reference_files,
    spec_table,
    tolerance_mm,
)

REFERENCE = reference_files() | audio_box_files()


@pytest.mark.parametrize("name", sorted(REFERENCE))
def test_every_label_is_on_the_sheet(name: str) -> None:
    text = REFERENCE[name]
    root = ET.fromstring(text)
    wide, high = float(root.get("width")), float(root.get("height"))
    for label in root.iter("{http://www.w3.org/2000/svg}text"):
        assert 0 < float(label.get("x")) < wide, label.text
        assert 0 < float(label.get("y")) < high, label.text


@pytest.mark.parametrize("name", sorted(REFERENCE))
def test_drawing_works_as_a_plain_image(name: str) -> None:
    """GitHub shows these inside <img>: no page styles, and some viewers skip the root's font."""
    text = REFERENCE[name]
    root = ET.fromstring(text)
    assert all(root.get(k) for k in ("width", "height", "viewBox"))
    assert not re.search(r"foreignObject|<style|var\(|class=", text)
    labels = list(root.iter("{http://www.w3.org/2000/svg}text"))
    assert labels
    for label in labels:
        assert re.fullmatch(r"#[0-9a-f]{6}", label.get("fill", "")), label.text
        assert "Arial" in label.get("font-family", ""), label.text


def test_curves_stay_inside_the_phone() -> None:
    """Between Apple's points the outline only ever moves one way, so it cannot bulge out."""
    for points in (PHONE.corner_profile_mm, PHONE.edge_profile_mm):
        curve = smooth(points, 200)
        assert min(min(p) for p in curve) >= 0
        for axis in (0, 1):
            steps = [b[axis] - a[axis] for a, b in zip(curve, curve[1:], strict=False)]
            way = 1 if points[-1][axis] > points[0][axis] else -1
            assert all(way * step >= -1e-12 for step in steps)
        for p in points:
            assert min(abs(q[0] - p[0]) + abs(q[1] - p[1]) for q in curve) < 1e-9
    assert min(min(p) for p in BODY) == 0


def test_plateau_is_the_same_both_ways() -> None:
    """Apple prints 1.28 below detail A and 1.28 beside it. The 11.29 next to it is the mic."""
    outer, inner = PHONE.camera_plateau, PHONE.camera_plateau_inner
    assert (outer.x_min_mm, outer.y_min_mm) == (1.28, 1.28)
    slopes = (inner.x_min_mm - outer.x_min_mm, outer.x_max_mm - inner.x_max_mm)
    assert slopes == pytest.approx((2.60, 2.60))


def test_rear_cones_start_inside_the_camera_block() -> None:
    rear = PHONE.depth_mm
    plateau, lens = rear + PHONE.camera_plateau_height_mm, rear + PHONE.camera_lens_height_mm
    start = {c.name: c.base_depth_mm for c in config.OPTICAL_KEEP_OUTS}
    for name in ("rear_camera_1", "rear_camera_2", "flash_inner"):
        assert rear < start[name] < plateau
    assert plateau < start["flash_outer"] < lens
    drawing = reference_files()["iphone-cones.svg"]
    for height in ("8.51", "8.76", "9.05", "11.11", "7.80", "9.65", "11.22"):
        assert f">{height}" in drawing


def test_table_is_up_to_date_and_shows_every_drawing() -> None:
    assert SPEC_PATH.read_text(encoding="utf-8") == spec_table()
    assert all(f"iphone-{name}.svg" in spec_table() for name, _ in FILES)


def test_printed_sizes_agree_with_each_other() -> None:
    """Apple prints several sizes twice, in different ways. They must match."""
    p = PHONE
    for whole, glass in zip((p.width_mm, p.length_mm), p.glass_mm, strict=True):
        assert (whole - glass) / 2 == pytest.approx(1.05, abs=0.011)
    for whole, lit in zip((p.width_mm, p.length_mm), p.display_mm, strict=True):
        assert (whole - lit) / 2 == pytest.approx(p.bezel_mm, abs=0.011)
    assert sum(p.lightning_x_mm) / 2 == pytest.approx(p.width_mm / 2, abs=0.01)
    assert sum(p.bottom_screws_x_mm) / 2 == pytest.approx(p.width_mm / 2, abs=0.01)
    # The rows of holes, back to the outer edges that Apple prints.
    r = p.bottom_port_diameter_mm / 2
    for (a, b, _), printed in (
        (p.bottom_ports_mic_x_mm, (20.16, 28.46)),
        (p.bottom_ports_speaker_x_mm, (49.62, 62.42)),
    ):
        edges = (p.width_mm - b - r, p.width_mm - a + r)
        assert edges == pytest.approx(printed, abs=0.011)
    # Both rows then have the same spacing, which confirms the reading.
    pitch = [
        (b - a) / (n - 1) for a, b, n in (p.bottom_ports_mic_x_mm, p.bottom_ports_speaker_x_mm)
    ]
    assert pitch[0] == pytest.approx(pitch[1], abs=0.01)
    x = [q[0] for q in BODY]
    assert min(x) == pytest.approx(0, abs=0.02) and max(x) == pytest.approx(p.width_mm, abs=0.02)
    assert config.RECEIVER_ZONE.y_min_mm + p.receiver_mm[1] / 2 == pytest.approx(p.receiver_mm[2])


def test_tolerances_follow_the_size() -> None:
    assert [tolerance_mm(v) for v in (0.45, 7.8, 14.38, 78.07, 160.84)] == [
        0.05,
        0.08,
        0.1,
        0.2,
        0.3,
    ]


def test_each_size_keeps_its_own_tolerance() -> None:
    assert _tolerance(PHONE.glass_mm) == "±0.20 / ±0.30"
    assert _tolerance((25.30, 12.55)) == "±0.10"
    assert _tolerance(None) == "—"
    rows = [line.split(" | ") for line in spec_table().splitlines() if line.startswith("| ")]
    cells = {row[0][2:]: row[2] for row in rows if len(row) == 4}
    assert cells["Notch"] == "±0.10 / ±0.08"
    assert cells["Flash, outer"] == "±0.50° / ±0.10"
    assert "—" not in cells.values()


def test_no_pdf_is_ever_committed() -> None:
    """Apple's drawing may be linked but not published."""
    files = subprocess.run(
        ["git", "ls-files"], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert [f for f in files if f.lower().endswith(".pdf")] == []


def test_the_audio_box_page_is_up_to_date() -> None:
    text = audio_box_table()
    assert AUDIO_SPEC_PATH.read_text(encoding="utf-8") == text
    for name in audio_box_files():
        assert f"(../schematics/{name})" in text


@pytest.mark.parametrize("key", sorted(config.AUDIO_BOXES))
def test_everything_on_an_audio_box_lies_on_its_face(key: str) -> None:
    box = config.AUDIO_BOXES[key]
    assert config.PARTS[key].size_mm == box.size_mm
    wide, deep, high = box.size_mm
    assert box.foot_high_mm >= 0
    for face, items in box.faces.items():
        across = box.body_deep_mm if face == "left" else wide
        down = box.body_deep_mm if face == "top" else box.body_high_mm
        assert len({i.name for i in items}) == len(items)
        for item in items:
            w, h = item.size_mm
            assert item.kind in config.PANEL_OUT_MM
            assert w / 2 <= item.x_mm <= across - w / 2, item.name
            assert h / 2 <= item.y_mm <= down - h / 2, item.name
    sockets = [i.x_mm for i in box.faces["front"] if i.kind == "combo"]
    sockets = sockets or [i.x_mm for i in box.faces["rear"] if i.kind == "rca"]
    plug = config.AUDIO_PLUGS["rca" if key == "uca222" else "jack"]
    assert all(b - a > plug.diameter_mm for a, b in zip(sockets, sockets[1:], strict=False))
