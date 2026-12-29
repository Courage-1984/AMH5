"""Our own iPhone drawings and table: up to date, and consistent with themselves."""

from __future__ import annotations

import subprocess
import xml.etree.ElementTree as ET

import pytest

from amh5 import config
from amh5.config import PHONE, PROJECT_ROOT
from amh5.schematics import (
    BODY,
    FILES,
    SPEC_PATH,
    reference_files,
    spec_table,
    tolerance_mm,
)


@pytest.mark.parametrize("name", sorted(reference_files()))
def test_every_label_is_on_the_sheet(name: str) -> None:
    text = reference_files()[name]
    root = ET.fromstring(text)
    wide, high = float(root.get("width")), float(root.get("height"))
    for label in root.iter("{http://www.w3.org/2000/svg}text"):
        assert 0 < float(label.get("x")) < wide, label.text
        assert 0 < float(label.get("y")) < high, label.text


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


def test_no_pdf_is_ever_committed() -> None:
    """Apple's drawing may be linked but not published."""
    files = subprocess.run(
        ["git", "ls-files"], cwd=PROJECT_ROOT, capture_output=True, text=True, check=True
    ).stdout.splitlines()
    assert [f for f in files if f.lower().endswith(".pdf")] == []
