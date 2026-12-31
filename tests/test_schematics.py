"""The generated wiring diagrams, and the check that keeps them honest."""

from __future__ import annotations

import json
import xml.etree.ElementTree as ET

import pytest

from amh5.config import PIEZO_ADC, Net
from amh5.schematics import (
    ESP32_PATH,
    PHONE_DATA_PATH,
    SCHEMATICS_DIR,
    SITE_DIAGRAMS_DIR,
    Sheet,
    esp32_page,
    phone_data,
    resistor_bands,
    schematic_files,
    spec_table,
)


@pytest.mark.parametrize("name", sorted(schematic_files()))
def test_drawings_are_valid_and_up_to_date(name: str) -> None:
    """Fails when config changed without running scripts/export_site_data.py."""
    text = schematic_files()[name]
    ET.fromstring(text)
    assert (SCHEMATICS_DIR / name).read_text(encoding="utf-8") == text
    assert (SITE_DIAGRAMS_DIR / name).read_text(encoding="utf-8") == text  # the page's copy


def test_esp32_page_is_up_to_date_and_its_drawings_stay_on_the_sheet() -> None:
    page = esp32_page()
    assert ESP32_PATH.read_text(encoding="utf-8") == page
    drawings = {name: text for name, text in schematic_files().items() if name.startswith("esp32-")}
    assert len(drawings) == 6
    for name, text in drawings.items():
        assert name in page
        root = ET.fromstring(text)
        wide, high = float(root.get("width")), float(root.get("height"))
        for label in root.iter("{http://www.w3.org/2000/svg}text"):
            assert 0 < float(label.get("x")) < wide - 5, label.text
            assert 0 < float(label.get("y")) < high, label.text


def test_phone_tables_for_the_page_are_up_to_date() -> None:
    text = phone_data()
    assert PHONE_DATA_PATH.read_text(encoding="utf-8") == text
    data, page = json.loads(text), spec_table()
    for section, rows in data["sections"].items():
        for row in (
            rows if section != "Taptic Engine" else []
        ):  # that one is on no drawing of Apple's
            line = f"| {row['what']} | {row['value']} | {row['tolerance']} | {row['sheet']} |"
            assert line in page, section
    assert len(data["rules"]) == 9


def test_resistor_colour_bands() -> None:
    assert resistor_bands(PIEZO_ADC.bias_resistor_ohms) == (
        "brown",
        "black",
        "black",
        "yellow",
        "brown",
    )
    assert resistor_bands(PIEZO_ADC.series_resistor_ohms) == (
        "brown",
        "black",
        "black",
        "red",
        "brown",
    )
    assert resistor_bands(4700) == ("yellow", "violet", "black", "brown", "brown")
    assert resistor_bands(4700, 5) == ("yellow", "violet", "red", "gold")
    assert resistor_bands(220, 5) == ("red", "red", "brown", "gold")


NETS = [Net("SIG", "B", ("a.1", "b.1"), "red"), Net("GND", "B", ("a.2", "b.2"), "black")]
GOOD = {"SIG": [[(0, 0), (100, 0)]], "GND": [[(0, 50), (100, 50)]]}


def _sheet(routes: dict, **extra_pins: tuple[float, float]) -> Sheet:
    pins = {"a.1": (0, 0), "b.1": (100, 0), "a.2": (0, 50), "b.2": (100, 50)}
    pins |= {name.replace("_", "."): at for name, at in extra_pins.items()}
    return Sheet("test", "", 200, 100, pins=pins, routes=routes)


def test_a_correct_sheet_passes_and_wires_may_cross() -> None:
    _sheet(GOOD).check(NETS)
    crossing = GOOD | {"GND": [[(0, 50), (50, 50), (50, -20), (150, -20), (150, 50), (100, 50)]]}
    _sheet(crossing).check(NETS)


@pytest.mark.parametrize(
    ("routes", "pins", "message"),
    [
        ({"SIG": GOOD["SIG"]}, {}, "nets drawn differ"),
        (GOOD | {"SIG": [[(0, 0), (60, 0)]]}, {}, "SIG: joins"),
        (GOOD | {"SIG": [[(0, 0), (40, 0)], [(60, 0), (100, 0)]]}, {}, "separate pieces"),
        (GOOD | {"SIG": [[(0, 0), (100, 0)], [(50, 0), (50, 50)]]}, {}, "SIG touches GND"),
        (GOOD | {"SIG": [[(0, 0), (100, 10)]]}, {}, "horizontal or vertical"),
        # The old Path B picture: a signal wire running through the Ring terminal.
        (GOOD, {"trs_ring": (50, 0)}, "SIG: joins"),
    ],
)
def test_wrong_wiring_is_refused(routes: dict, pins: dict, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        _sheet(routes, **pins).check(NETS)
