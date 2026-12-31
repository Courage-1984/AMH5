"""Draws the wiring diagrams, the sensor placement and the iPhone as SVG, from ``config.py``.

Every wire is a route for one net of :data:`amh5.config.NETLIST`. :meth:`Sheet.check`
traces the drawn lines and refuses a sheet that joins anything the netlist does not, so
a diagram cannot disagree with the wiring the way a hand-drawn picture can.
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from html import escape
from itertools import pairwise
from pathlib import Path

from . import config
from .config import KEEP_OUTS, PHONE, PROJECT_ROOT, AudioSetupName, Circle, Material, Net, Rect
from .geometry import (
    BODY,
    GLASS_IN,
    PLATEAU,
    PLATEAU_TOP,
    WALL,
    clearance_mm,
    inset,
    on_phone,
    smooth,
)

__all__ = [
    "PHONE_DATA_PATH",
    "SCHEMATICS_DIR",
    "SITE_DIAGRAMS_DIR",
    "SPEC_PATH",
    "Sheet",
    "phone_data",
    "reference_files",
    "resistor_bands",
    "schematic_files",
    "spec_table",
    "tolerance_mm",
    "write_schematics",
]

SPEC_PATH = config.PROJECT_ROOT / "hardware" / "reference" / "IPHONE_14_PLUS.md"
#: The same tables for the web page.
PHONE_DATA_PATH = config.PROJECT_ROOT / "docs" / "data" / "phone.json"
SCHEMATICS_DIR: Path = PROJECT_ROOT / "hardware" / "schematics"
#: The page can only show files from ``docs/``, so it gets its own copies.
SITE_DIAGRAMS_DIR: Path = PROJECT_ROOT / "docs" / "diagrams"

Point = tuple[float, float]

INK, MUTED, WARN, PANEL = "#1b2028", "#5b6472", "#b3261e", "#f3f5f8"
WIRE_INK = {
    "red": "#d32f2f",
    "black": "#1b2028",
    "orange": "#e07b00",
    "blue": "#1f6fd6",
    "green": "#2e8b3d",
    "purple": "#7b3fb8",
    "yellow": "#c79a00",
    "white": "#9aa3af",
    "cable": "#5b6472",
}
BAND_NAMES = "black brown red orange yellow green blue violet grey white".split()
BAND_INK = dict(
    zip(
        [*BAND_NAMES, "gold"],
        "#111 #7a4420 #d32f2f #f08000 #f2d100 #2e8b3d #1f6fd6 #8a4fc7 #888 #fff #c9a227".split(),
        strict=True,
    )
)


def resistor_bands(ohms: float) -> tuple[str, ...]:
    """Colour bands of a four-band, 5 % resistor."""
    digits, exponent = f"{ohms:.1e}".split("e")
    first, second = digits.split(".")
    bands = (int(first), int(second), int(exponent) - 1)
    return (*(BAND_NAMES[b] for b in bands), "gold")


def ohm_text(ohms: float) -> str:
    """A resistance as printed on a parts list."""
    if ohms >= 1e6:
        return f"{ohms / 1e6:g} MΩ"
    return f"{ohms / 1e3:g} kΩ" if ohms >= 1e3 else f"{ohms:g} Ω"


def _on_segment(p: Point, a: Point, b: Point) -> bool:
    """Whether *p* lies on the horizontal or vertical segment *a*–*b*."""
    return min(a[0], b[0]) <= p[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= p[1] <= max(a[1], b[1])


def _touches(line: list[Point], other: list[Point]) -> bool:
    """Whether an end of either line, or a corner, lands on the other one."""
    return any(_on_segment(p, *s) for p in line for s in pairwise(other)) or any(
        _on_segment(p, *s) for p in other for s in pairwise(line)
    )


@dataclass
class Sheet:
    """One drawing: named pins, a route per net, and the symbols around them."""

    title: str
    subtitle: str
    width: int
    height: int
    pins: dict[str, Point] = field(default_factory=dict)
    routes: dict[str, list[list[Point]]] = field(default_factory=dict)
    shapes: list[str] = field(default_factory=list)
    labels: list[str] = field(default_factory=list)

    # -- drawing -------------------------------------------------------------- #

    def text(
        self, x: float, y: float, content: str, *, size: int = 13, ink: str = INK,
        anchor: str = "start", bold: bool = False,
    ) -> None:  # fmt: skip
        weight = ' font-weight="700"' if bold else ""
        self.labels.append(
            f'<text x="{x:g}" y="{y:g}" font-size="{size}" fill="{ink}" '
            f'text-anchor="{anchor}"{weight}>{escape(content)}</text>'
        )

    def notes(self, x: float, y: float, lines: list[str]) -> None:
        for i, line in enumerate(lines):
            self.text(x, y + i * 21, line, ink=WARN if line.startswith("!") else INK)

    def box(self, x: float, y: float, w: float, h: float, title: str, detail: str = "") -> None:
        self.shapes.append(
            f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="6" '
            f'fill="{PANEL}" stroke="{INK}" stroke-width="1.5"/>'
        )
        self.text(x + w / 2, y + 22, title, size=14, anchor="middle", bold=True)
        if detail:
            self.text(x + w / 2, y + 39, detail, size=12, ink=MUTED, anchor="middle")

    def resistor(
        self, name: str, ohms: float, centre: Point, *, vertical: bool, tight: bool = False
    ) -> None:
        """A resistor with its real colour bands. Pin 1 is the top or left end.

        *tight* leaves out the value, for rows of equal ones.
        """
        x, y = centre
        turn = f' transform="rotate(90 {x:g} {y:g})"' if vertical else ""
        bands = "".join(
            f'<rect x="{x - 18 + i * 9 + (4 if i == 3 else 0):g}" y="{y - 8:g}" width="5" '
            f'height="16" fill="{BAND_INK[b]}"/>'
            for i, b in enumerate(resistor_bands(ohms))
        )
        self.shapes.append(
            f'<g{turn}><path d="M{x - 40:g} {y:g}h80" stroke="{INK}" stroke-width="2"/>'
            f'<rect x="{x - 25:g}" y="{y - 8:g}" width="50" height="16" rx="3" '
            f'fill="#ead9b5" stroke="{INK}"/>{bands}</g>'
        )
        self.pins[f"{name}.1"] = (x, y - 40) if vertical else (x - 40, y)
        self.pins[f"{name}.2"] = (x, y + 40) if vertical else (x + 40, y)
        value = ohm_text(ohms)
        if tight:
            self.text(x + 46, y - 6, name.upper(), size=12, bold=True)
        elif vertical:
            self.text(x + 16, y - 2, name.upper(), bold=True)
            self.text(x + 16, y + 15, value)
        else:
            self.text(x, y - 16, f"{name.upper()}  {value}", anchor="middle", bold=True)

    def diode(self, name: str, part: str, centre: Point, *, cathode: str = "top") -> None:
        """A diode standing upright. Its cathode is the banded end."""
        x, y = centre
        turn = "" if cathode == "top" else f' transform="rotate(180 {x:g} {y:g})"'
        self.shapes.append(
            f'<path d="M{x:g} {y - 40:g}v80" stroke="{INK}" stroke-width="2"/>'
            f'<g{turn}><path d="M{x - 12:g} {y + 11:g}h24l-12 -22z" fill="{INK}"/>'
            f'<path d="M{x - 13:g} {y - 11:g}h26" stroke="{INK}" stroke-width="4"/></g>'
        )
        top, bottom = (x, y - 40), (x, y + 40)
        ends = (top, bottom) if cathode == "top" else (bottom, top)
        self.pins[f"{name}.cathode"], self.pins[f"{name}.anode"] = ends
        self.text(x + 20, y - 2, name.upper(), bold=True)
        self.text(x + 20, y + 15, part)

    def capacitor(self, name: str, value: str, centre: Point, *, vertical: bool) -> None:
        """A capacitor without polarity. Pin 1 is the top or left end."""
        x, y = centre
        turn = f' transform="rotate(90 {x:g} {y:g})"' if vertical else ""
        self.shapes.append(
            f'<g{turn}><path d="M{x - 40:g} {y:g}h34M{x + 6:g} {y:g}h34" stroke="{INK}" '
            f'stroke-width="2"/><path d="M{x - 6:g} {y - 18:g}v36M{x + 6:g} {y - 18:g}v36" '
            f'stroke="{INK}" stroke-width="4"/></g>'
        )
        self.pins[f"{name}.1"] = (x, y - 40) if vertical else (x - 40, y)
        self.pins[f"{name}.2"] = (x, y + 40) if vertical else (x + 40, y)
        if vertical:
            self.text(x + 24, y - 2, name.upper(), bold=True)
            self.text(x + 24, y + 15, value)
        else:
            self.text(x, y - 28, f"{name.upper()}  {value}", anchor="middle", bold=True)

    def piezo(self, x: float, y_top: float, y_bottom: float) -> None:
        """The disc, with the ceramic (+) lead at the top and the brass (−) at the bottom."""
        y = (y_top + y_bottom) / 2
        self.shapes.append(
            f'<path d="M{x:g} {y_top:g}V{y_bottom:g}" stroke="{INK}" stroke-width="2"/>'
            f'<circle cx="{x:g}" cy="{y:g}" r="34" fill="#d9b44a" stroke="{INK}"/>'
            f'<circle cx="{x:g}" cy="{y:g}" r="23" fill="#f4f1e8" stroke="{INK}"/>'
        )
        self.pins["piezo.ceramic"], self.pins["piezo.brass"] = (x, y_top), (x, y_bottom)
        self.text(x - 8, y_top + 4, "+", size=16, anchor="end", bold=True)
        self.text(x - 8, y_bottom + 4, "−", size=16, anchor="end", bold=True)
        self.text(x, y + 5, "PIEZO", size=11, anchor="middle", bold=True)

    # -- checking ------------------------------------------------------------- #

    def check(self, nets: list[Net]) -> None:
        """Raise ``ValueError`` unless the drawn wires match *nets* exactly."""
        if {n.name for n in nets} != set(self.routes):
            raise ValueError(f"{self.title}: nets drawn differ from the netlist")
        wanted = {end for net in nets for end in net.ends}
        for net in nets:
            lines = self.routes[net.name]
            for line in lines:
                if any(a[0] != b[0] and a[1] != b[1] for a, b in pairwise(line)):
                    raise ValueError(f"{net.name}: wires must be horizontal or vertical")
            joined, rest = [lines[0]], list(lines[1:])
            while found := [r for r in rest if any(_touches(r, j) for j in joined)]:
                joined += found
                rest = [r for r in rest if r not in found]
            if rest:
                raise ValueError(f"{net.name}: drawn in separate pieces")
            on_net = {
                pin
                for pin, p in self.pins.items()
                if any(_on_segment(p, *s) for line in lines for s in pairwise(line))
            }
            if on_net != set(net.ends):
                raise ValueError(f"{net.name}: joins {sorted(on_net)}, not {sorted(net.ends)}")
        for i, a in enumerate(nets):
            for b in nets[i + 1 :]:
                if any(_touches(x, y) for x in self.routes[a.name] for y in self.routes[b.name]):
                    raise ValueError(f"{a.name} touches {b.name}")
        if missing := wanted - set(self.pins):
            raise ValueError(f"{self.title}: no symbol for {sorted(missing)}")

    def _junctions(self, lines: list[list[Point]]) -> set[Point]:
        """Points where three or more wire directions meet."""
        found = set()
        for p in {p for line in lines for p in line}:
            arms = set()
            for line in lines:
                for a, b in pairwise(line):
                    if _on_segment(p, a, b):
                        arms |= {(q[0] > p[0]) - (q[0] < p[0]) + 3 * ((q[1] > p[1]) - (q[1] < p[1]))
                                 for q in (a, b) if q != p}  # fmt: skip
            if len(arms) > 2:
                found.add(p)
        return found

    def svg(self, nets: list[Net] | None = None) -> str:
        """The finished drawing. With *nets*, it is checked against them first."""
        wires = []
        if nets is not None:
            self.check(nets)
            for net in nets:
                ink = WIRE_INK[net.colour]
                for line in self.routes[net.name]:
                    points = " ".join(f"{x:g},{y:g}" for x, y in line)
                    wires.append(
                        f'<polyline points="{points}" fill="none" stroke="{ink}" '
                        f'stroke-width="3" stroke-linejoin="round"/>'
                    )
                wires += [
                    f'<circle cx="{x:g}" cy="{y:g}" r="5" fill="{ink}"/>'
                    for x, y in sorted(self._junctions(self.routes[net.name]))
                ]
        self.text(30, 40, self.title, size=20, bold=True)
        self.text(30, 62, self.subtitle, ink=MUTED)
        return "\n".join(
            [
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" '
                f'width="{self.width}" height="{self.height}" '
                'font-family="Segoe UI, Roboto, Helvetica, Arial, sans-serif">',
                f"<title>{escape(self.title)}</title>",
                "<!-- Generated by scripts/export_site_data.py. Do not edit by hand. -->",
                f'<rect width="{self.width}" height="{self.height}" fill="#ffffff"/>',
                *self.shapes,
                *wires,
                *self.labels,
                "</svg>",
                "",
            ]
        )


# --------------------------------------------------------------------------- #
# The drawings
# --------------------------------------------------------------------------- #


def _nets(path: str, setup: AudioSetupName | None = None) -> list[Net]:
    """The nets of one path: those of every audio setup, or those that only some have, for *setup*."""
    return [
        net
        for net in config.NETLIST
        if net.path == path and (setup in net.setups if setup else not net.setups)
    ]


def _setup_nets(setup: AudioSetupName) -> list[Net]:
    """The nets that depend on the audio setup, for this one."""
    return [net for net in config.NETLIST if setup in net.setups]


def _hub_outline(sheet: Sheet, x: float, y: float, w: float, h: float) -> None:
    sheet.shapes.append(
        f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="8" fill="#fbf6ea" '
        f'stroke="{MUTED}" stroke-width="1.5" stroke-dasharray="7 5"/>'
    )
    sheet.text(x + w / 2, y + 22, "Sensor hub", size=14, anchor="middle", bold=True)


def _circuit_a() -> str:
    sheet = Sheet(
        "Path A: ESP32-S3 to MEMS accelerometer",
        "SPI2, 3.3 V only, by way of the sensor hub. Header J1 is drawn in its real order.",
        1120, 1010,
    )  # fmt: skip
    nets, hub = _nets("A"), config.HUB
    names = config.ESP32_HEADERS["J1"]
    used = {end: net for net in nets for end in net.ends}
    pitch, top = 30, 150

    def row(pin: int) -> float:
        return top + (pin - 1) * pitch

    height = row(22) - 50
    sheet.box(60, 90, 260, height, "ESP32-S3 dev board", "header J1, antenna at the top")
    for number, name in enumerate(names, start=1):
        y, key = row(number), f"esp32.J1-{number}"
        net = used.get(key)
        danger = name == "5V"
        ink = WARN if danger else INK if net else "#9aa3af"
        label = {"G": "GND"}.get(name, f"GPIO {name}" if name.isdigit() else name)
        sheet.text(290, y + 4, label, ink=ink, anchor="end", bold=bool(net or danger))
        sheet.text(180, y + 4, f"J1-{number}", size=11, ink=ink, anchor="end")
        fill = WIRE_INK[net.colour] if net else "#ffffff"
        sheet.shapes.append(
            f'<circle cx="320" cy="{y:g}" r="5" fill="{fill}" stroke="{ink}" stroke-width="1.5"/>'
        )
        if net:
            sheet.pins[key] = (320, y)
    sheet.text(332, row(21) + 4, "✕ never connect", ink=WARN, bold=True)

    left, right, sensor = 470, 830, 930
    _hub_outline(sheet, left, 90, right - left, height)
    model = config.DEFAULT_MEMS.model.value
    sheet.box(sensor, 90, 160, height, f"{model} board", "match the names")
    power, ground = row(1), row(22)
    # The fuse, then both capacitors from its far side to ground.
    sheet.shapes.append(
        f'<path d="M500 {power}h80" stroke="{INK}" stroke-width="2"/>'
        f'<rect x="517" y="{power - 9}" width="46" height="18" rx="3" fill="#f6d36b" '
        f'stroke="{INK}"/><path d="M522 {power + 14}h8L550 {power - 14}h8" fill="none" '
        f'stroke="{INK}" stroke-width="1.5"/>'
    )
    sheet.pins |= {"f1.1": (500, power), "f1.2": (580, power)}
    sheet.text(540, power - 18, f"F1  {hub.fuse_hold_ma:g} mA", anchor="middle", bold=True)
    for name, x, value in zip(("c2", "c3"), (640, 740), hub.supply_caps_uf, strict=True):
        text = f"{value:g} µF" if value >= 1 else f"{value * 1000:g} nF"
        sheet.capacitor(name, text, (x, power + 80), vertical=True)
    sheet.pins["hub.gnd"] = (left, ground)
    signals = {"SCK": ("r10", 3), "MOSI": ("r11", 4), "MISO": ("r12", 2), "CS": ("r13", 5)}
    for net in nets:
        if net.name in signals:
            name, plug = signals[net.name]
            y = sheet.pins[net.ends[0]][1]
            sheet.resistor(name, hub.signal_series_ohms, (540, y), vertical=False, tight=True)
            sheet.pins[f"hub_a.{plug}"] = (right, y)
            sheet.routes[net.name] = [[(320, y), (500, y)]]
            sheet.routes[f"{net.name}_S"] = [[(580, y), (sensor, y)]]
    sheet.pins |= {"hub_a.6": (right, power), "hub_a.1": (right, ground)}
    sheet.routes |= {
        "3V3": [[(320, power), (500, power)]],
        "3V3_S": [
            [(580, power), (sensor, power)],
            [(640, power), (640, power + 40)],
            [(740, power), (740, power + 40)],
        ],
        "GND": [
            [(320, ground), (sensor, ground)],
            [(640, power + 120), (640, ground)],
            [(740, power + 120), (740, ground)],
        ],
    }
    for net in nets:
        sensor_pin = net.ends[-1]
        if not sensor_pin.startswith("mems."):
            continue
        plug = next(end for end in net.ends if end.startswith("hub_a."))
        y = sheet.pins[plug][1]
        sheet.pins[sensor_pin] = (sensor, y)
        sheet.text(sensor + 16, y + 4, sensor_pin.removeprefix("mems."), bold=True)
        sheet.shapes.append(
            f'<rect x="{right - 9}" y="{y - 9:g}" width="18" height="18" rx="3" fill="#fff" '
            f'stroke="{INK}" stroke-width="1.5"/>'
        )
        sheet.text(right - 14, y - 5, plug[-1], size=12, anchor="end", bold=True)
        sheet.text(right + 50, y - 6, net.colour, size=12, anchor="middle")
    for net in nets:
        if net.ends[0] in sheet.pins and net.ends[0].startswith("esp32.J"):
            y = sheet.pins[net.ends[0]][1]
            sheet.text(395, y + (16 if net.name == "GND" else -6), net.name, size=12,
                       anchor="middle")  # fmt: skip
    sheet.text(right, 82, "6-way plug", size=12, anchor="middle", bold=True)
    sheet.text(sensor + 16, row(8), "INT1, INT2:", ink=MUTED)
    sheet.text(sensor + 16, row(8) + 18, "leave open", ink=MUTED)

    sheet.box(830, 838, 260, 36, "Laptop, USB port 1")
    sheet.pins["esp32.USB"], sheet.pins["laptop.USB_1"] = (190, 90 + height), (830, 856)
    sheet.routes["USB_DATA"] = [[(190, 90 + height), (190, 856), (830, 856)]]
    sheet.text(204, 848, "USB-C cable, in the socket marked USB (not UART)", size=12)
    bands = "-".join(resistor_bands(hub.signal_series_ohms))
    sheet.notes(30, 906, [
        f"R10 to R13: {ohm_text(hub.signal_series_ohms)} each, bands {bands}. A shorted signal "
        f"wire then takes at most {hub.signal_fault_ma:.0f} mA from an ESP32-S3 pin.",
        f"F1: resettable fuse, holds {hub.fuse_hold_ma:g} mA and trips at {hub.fuse_trip_ma:g} mA. "
        "It resets itself once USB has been unplugged for a minute.",
        "C2 and C3 are ceramic, so either way round is correct.",
        "! 5 V destroys the accelerometer. Cap the 5V pin before you wire anything.",
    ])  # fmt: skip
    return sheet.svg(nets)


def _piezo_front(sheet: Sheet, x: float, top: float, bottom: float) -> None:
    """The piezo, its plug, R1 and the two clamp diodes, between a top and a bottom wire."""
    middle = (top + bottom) / 2
    _hub_outline(sheet, x + 90, top - 54, 330, bottom - top + 84)
    sheet.piezo(x, top, bottom)
    for name, y in (("hub_b.1", top), ("hub_b.2", bottom)):
        sheet.pins[name] = (x + 90, y)
        sheet.shapes.append(
            f'<rect x="{x + 81}" y="{y - 9}" width="18" height="18" rx="3" fill="#fff" '
            f'stroke="{INK}" stroke-width="1.5"/>'
        )
        sheet.text(x + 104, y - 5, name[-1], size=12, bold=True)
    sheet.resistor("r1", config.PIEZO_AUDIO.parallel_load_ohms, (x + 150, middle), vertical=True)
    part = config.HUB.piezo_clamp_diode
    sheet.diode("d3", part, (x + 240, middle), cathode="bottom")
    sheet.diode("d4", part, (x + 330, middle))


def _front_routes(x: float, top: float, bottom: float, end: float) -> dict[str, list[list[Point]]]:
    middle, taps = (top + bottom) / 2, (x + 150, x + 240, x + 330)
    return {
        "+": [[(x, top), (end, top)], *([(t, top), (t, middle - 40)] for t in taps)],
        "-": [[(x, bottom), (end, bottom)], *([(t, middle + 40), (t, bottom)] for t in taps)],
    }


def _circuit_b() -> str:
    spec = config.PIEZO_AUDIO
    sheet = Sheet(
        "Path B with the UCA222: piezo to its own sound card",
        "A 48 kHz contact microphone. Without a buffer it hears onsets only.",
        1120, 520,
    )  # fmt: skip
    top, bottom, plug = 170, 310, 700
    _piezo_front(sheet, 90, top, bottom)
    sheet.shapes[0] = sheet.shapes[0].replace('width="330"', 'width="450"')  # C1 is on it too
    sheet.capacitor("c1", f"{spec.dc_block_uf:g} µF film", (550, top), vertical=False)
    sheet.box(plug, 110, 140, 240, "3.5 mm plug")
    sheet.box(plug + 140, 110, 130, 240, "Sound card", "pink mic socket")
    for name, y in (("tip", top), ("ring", 240), ("sleeve", bottom)):
        sheet.pins[f"trs.{name}"] = (plug, y)
        sheet.text(plug + 16, y + 5, name.capitalize(), bold=True)
        sheet.shapes.append(f'<circle cx="{plug}" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
    sheet.text(plug - 14, 245, "✕ open", ink=WARN, anchor="end", bold=True)
    sheet.box(1010, 180, 90, 60, "Laptop", "USB port 2")
    sheet.pins |= {"soundcard.USB": (970, 230), "laptop.USB_2": (1010, 230)}
    sheet.pins |= {"hub.mic": (630, top), "hub.shield": (630, bottom)}
    front = _front_routes(90, top, bottom, plug)
    sheet.routes = {
        "PIEZO+": [[(90, top), (510, top)], *front["+"][1:]],
        "PIEZO-": front["-"],
        "MIC": [[(590, top), (plug, top)]],
        "USB_AUDIO": [[(970, 230), (1010, 230)]],
    }
    sheet.text(135, top - 8, "red", size=12, anchor="middle")
    sheet.text(135, bottom + 18, "black", size=12, anchor="middle")
    bands = "-".join(resistor_bands(spec.parallel_load_ohms))
    sheet.notes(30, 392, [
        f"R1 goes across the piezo, never in series. Bands: {bands}.",
        "D3 and D4 face opposite ways. A knock can make 20–50 V; they hold it to about 1 V.",
        "C1 is non-polarised. It keeps the sound card's 2.5–4.5 V microphone supply off the piezo.",
        f"The {spec.sound_card_input_ohms / 1000:g} kΩ input removes most content below about "
        "3.7 kHz (−28 dB at 150 Hz).",
        "The piezo's ground is not joined to the accelerometer's on the hub. "
        "Never connect Path B and Path C at once.",
    ])  # fmt: skip
    return sheet.svg(_nets("B", AudioSetupName.SMALL_BOX))


def _circuit_c() -> str:
    spec = config.PIEZO_ADC
    sheet = Sheet(
        "Path C: piezo to the ESP32-S3",
        f"The piezo signal rides on a {spec.bias_voltage:g} V midpoint.",
        980, 560,
    )  # fmt: skip
    rail, mid, ground = 110, 240, 370
    sheet.piezo(90, mid, ground)
    sheet.resistor("r2", spec.bias_resistor_ohms, (240, 175), vertical=True)
    sheet.resistor("r3", spec.bias_resistor_ohms, (240, 305), vertical=True)
    sheet.resistor("r4", spec.series_resistor_ohms, (390, mid), vertical=False)
    part = "see note"
    sheet.diode("d1", part, (540, 175))
    sheet.diode("d2", part, (540, 305))
    sheet.box(740, 70, 190, 330, "ESP32-S3 dev board")
    for key, y, label in (
        ("esp32.J1-2", rail, "J1-2  3V3"),
        ("esp32.J1-4", mid, f"J1-4  GPIO {spec.adc_gpio}"),
        ("esp32.J3-1", ground, "J3-1  GND"),
    ):
        sheet.pins[key] = (740, y)
        sheet.text(756, y + 5, label, bold=True)
        sheet.shapes.append(f'<circle cx="740" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
    for name, y in (("hub_c.1", mid), ("hub_c.2", ground)):  # the same plug as on Path B
        sheet.pins[name] = (150, y)
        sheet.shapes.append(
            f'<rect x="141" y="{y - 9}" width="18" height="18" rx="3" fill="#fff" '
            f'stroke="{INK}" stroke-width="1.5"/>'
        )
        sheet.text(164, y - 5, name[-1], size=12, bold=True)
    sheet.text(150, ground + 28, "2-way plug", size=12, anchor="middle")
    sheet.routes = {
        "3V3_C": [[(240, rail), (740, rail)], [(240, rail), (240, 135)], [(540, rail), (540, 135)]],
        "NODE_A": [[(90, mid), (350, mid)], [(240, 215), (240, mid), (240, 265)]],
        "ADC": [[(430, mid), (740, mid)], [(540, 215), (540, mid), (540, 265)]],
        "GND_C": [
            [(90, ground), (740, ground)],
            [(240, 345), (240, ground)],
            [(540, 345), (540, ground)],
        ],
    }
    sheet.text(228, mid - 8, "node A", size=12, anchor="end")
    sheet.text(528, mid - 8, "node B", size=12, anchor="end")
    diodes = " or ".join(spec.clamp_diodes)
    bias, series = (
        "-".join(resistor_bands(r)) for r in (spec.bias_resistor_ohms, spec.series_resistor_ohms)
    )
    sheet.notes(30, 430, [
        "! D1 and D2 are essential: a knocked piezo can make 20–50 V. Banded ends point up.",
        f"D1 and D2: {diodes} to start. If fitting them moves node A by more than 0.1 V, "
        "see BENCH_CHECKS.md.",
        f"R2 and R3 bands: {bias}. R4 bands: {series}.",
        "Do not add a third 1 MΩ across the piezo: it pulls node A down to 1.10 V.",
        "The piezo has one plug: it goes here or into the hub, never into both.",
    ])  # fmt: skip
    return sheet.svg(_nets("C"))


def _terminals(sheet: Sheet, x: float, side: str, pins: dict[str, tuple[float, str]]) -> None:
    """Named connection points down one side of a box. *side* is where the label goes."""
    shift, anchor = (-14, "end") if side == "left" else (14, "start")
    for pin, (y, label) in pins.items():
        sheet.pins[pin] = (x, y)
        sheet.text(x + shift, y + 5, label, bold=True, anchor=anchor)
        sheet.shapes.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')


POD_PINS = {2: 150, 3: 210, 4: 270, 1: 310}  # pin of the 4-way plug: its height on the sheet


def _controls() -> str:
    spec = config.CONTROLS
    sheet = Sheet(
        "Buttons, status light and sync pulse",
        "The same in every audio setup. The pod stands on its own.",
        980, 705,
    )  # fmt: skip
    ground, pulse_ground = 440, 500
    sheet.box(60, 90, 200, 440, "ESP32-S3 dev board")
    _terminals(sheet, 260, "left", {
        "esp32.J1-5": (150, f"J1-5  GPIO {spec.sync_gpio}"),
        "esp32.J1-6": (210, f"J1-6  GPIO {spec.mark_gpio}"),
        "esp32.J1-7": (270, f"J1-7  GPIO {spec.led_gpio}"),
        "esp32.J1-8": (340, f"J1-8  GPIO {spec.pulse_gpio}"),
        "esp32.J3-22": (ground, "J3-22  GND"),
        "esp32.J3-21": (pulse_ground, "J3-21  GND"),
    })  # fmt: skip
    sheet.box(450, 68, 290, 257, "Button pod", "4-way plug, on its own lead")
    _terminals(sheet, 450, "right", {f"pod.{n}": (y, "") for n, y in POD_PINS.items()})
    for number, y in POD_PINS.items():
        sheet.text(462, y - 7, f"pin {number}", size=11)  # above its wire
    for name, y, title in (("sw1", 150, "SYNC button"), ("sw2", 210, "MARK button")):
        sheet.shapes.append(
            f'<path d="M540 {y}h30M570 {y}l36 -14M610 {y}h30" fill="none" stroke="{INK}" '
            f'stroke-width="2.5"/><circle cx="570" cy="{y}" r="3.5" fill="{INK}"/>'
            f'<circle cx="610" cy="{y}" r="3.5" fill="{INK}"/>'
        )
        sheet.pins |= {f"{name}.1": (540, y), f"{name}.2": (640, y)}
        series = {"sw1": "r14", "sw2": "r15"}[name]
        sheet.resistor(series, spec.button_series_ohms, (320, y), vertical=False)
        sheet.text(590, y - 18, title, anchor="middle", bold=True)
    sheet.resistor("r5", spec.led_resistor_ohms, (370, 270), vertical=False)
    sheet.shapes.append(
        f'<path d="M560 270h60" stroke="{INK}" stroke-width="2"/>'
        f'<path d="M579 258v24l22 -12z" fill="#2e8b3d"/>'
        f'<path d="M601 257v26" stroke="{INK}" stroke-width="3"/>'
    )
    sheet.pins |= {"led1.anode": (560, 270), "led1.cathode": (620, 270)}
    sheet.text(590, 250, "Green LED", anchor="middle", bold=True)
    sheet.resistor("r6", spec.pulse_series_ohms, (370, 340), vertical=False)
    sheet.resistor("r7", spec.pulse_shunt_ohms, (660, 420), vertical=True)
    sheet.box(780, 265, 160, 275, "SYNC socket", "3.5 mm, on the base")
    sheet.pins["base.gnd"] = (420, ground)
    _terminals(sheet, 780, "right", {
        "sync.tip": (340, "Tip"), "sync.sleeve": (pulse_ground, "Sleeve"),
    })  # fmt: skip
    sheet.routes = {
        "BTN_SYNC": [[(260, 150), (280, 150)]],
        "BTN_SYNC_S": [[(360, 150), (540, 150)]],
        "BTN_MARK": [[(260, 210), (280, 210)]],
        "BTN_MARK_S": [[(360, 210), (540, 210)]],
        "LED": [[(260, 270), (330, 270)]],
        "LED_A": [[(410, 270), (560, 270)]],
        "PULSE": [[(260, 340), (330, 340)]],
        "SYNC": [[(410, 340), (780, 340)], [(660, 340), (660, 380)]],
        "GND_BTN": [
            [(640, 150), (700, 150), (700, 310), (420, 310), (420, ground), (260, ground)],
            [(640, 210), (700, 210)],
            [(620, 270), (700, 270)],
        ],
        "GND_SYNC": [[(260, pulse_ground), (780, pulse_ground)], [(660, 460), (660, pulse_ground)]],
    }
    sheet.notes(30, 570, [
        "The board's own pull-up resistors hold both button pins high. A press joins the pin to GND.",
        "R14 and R15 keep a press safe even if a program drives the button's pin by mistake.",
        f"A press sends a {spec.pulse_voltage:.1f} V pulse: {spec.sync_pulse_ms} ms for SYNC, "
        f"{spec.mark_pulse_ms} ms for MARK. R6 and R7 bring it down to line level.",
        f"R5, R7, R14 and R15 bands: {'-'.join(resistor_bands(spec.pulse_shunt_ohms))}. "
        f"R6 bands: {'-'.join(resistor_bands(spec.pulse_series_ohms))}.",
        "All five resistors stay on the electronics base. Unplug USB before joining or parting "
        "the pod's plug.",
        "! Never join SYNC to a microphone input: some supply 48 V.",
    ])  # fmt: skip
    return sheet.svg(_nets("sync"))


def _phone_plug(sheet: Sheet, y: float, pins: tuple[float, float, float]) -> None:
    sheet.box(40, y, 190, pins[2] - y + 40, "3.5 mm plug", "in the Lightning adapter")
    names = (("tip", "Tip: left"), ("ring", "Ring: right"), ("sleeve", "Sleeve"))
    _terminals(sheet, 230, "left", {
        f"phone_plug.{pin}": (at, label) for (pin, label), at in zip(names, pins, strict=True)
    })  # fmt: skip


def _audio_one_box() -> str:
    setup = config.AUDIO_SETUPS[AudioSetupName.ONE_BOX]
    sheet = Sheet(
        f"Audio, one box: {setup.model}",
        "Phone left and right, piezo and sync pulse on one clock, 48 kHz.",
        980, 810,
    )  # fmt: skip
    _phone_plug(sheet, 90, (150, 220, 280))
    _piezo_front(sheet, 130, 380, 500)
    sheet.pins |= {"hub.inst": (550, 380), "hub.shield": (550, 500)}
    front = _front_routes(130, 380, 500, 620)
    sheet.box(40, 550, 190, 130, "3.5 mm plug", "in the SYNC socket")
    _terminals(sheet, 230, "left", {
        "sync_plug.tip": (610, "Tip"), "sync_plug.sleeve": (650, "Sleeve"),
    })  # fmt: skip
    sheet.box(620, 90, 200, 590, setup.model)
    switch = [""] + [c.socket.split(", ")[1] for c in setup.inputs]
    _terminals(sheet, 620, "right", {
        "umc.in1_tip": (150, f"1 tip   ({switch[1]})"), "umc.in1_sleeve": (180, "1 sleeve"),
        "umc.in2_tip": (220, f"2 tip   ({switch[2]})"), "umc.in2_sleeve": (250, "2 sleeve"),
        "umc.in3_tip": (380, f"3 tip   ({switch[3]})"), "umc.in3_sleeve": (500, "3 sleeve"),
        "umc.in4_tip": (610, f"4 tip   ({switch[4]})"), "umc.in4_sleeve": (650, "4 sleeve"),
    })  # fmt: skip
    sheet.box(870, 390, 90, 60, "Laptop", "USB port 2")
    sheet.pins |= {"umc.USB": (820, 420), "laptop.USB_2": (870, 420)}
    sheet.routes = {
        "PHONE_L_ONE": [[(230, 150), (620, 150)]],
        "PHONE_R_ONE": [[(230, 220), (620, 220)]],
        "PHONE_GND_ONE": [
            [(230, 280), (560, 280), (560, 180), (620, 180)],
            [(560, 250), (620, 250)],
        ],
        "PIEZO+_ONE": front["+"],
        "PIEZO-_ONE": front["-"],
        "SYNC_ONE": [[(230, 610), (620, 610)]],
        "SYNC_GND_ONE": [[(230, 650), (620, 650)]],
        "USB_UMC": [[(820, 420), (870, 420)]],
    }
    sheet.notes(30, 720, [
        "Set input 3 to INST: its 1 MΩ lets the piezo work across the haptic band. The others are LINE.",
        "! Keep 48 V phantom power off. Leave out C1 and the pink-socket sound card.",
        f"Input 3 accepts {setup.inst_max_vrms:.2f} V. If a firm tap clips, press its PAD button.",
        "Use a shielded cable from the hub to input 3. D3 and D4 hold a knock to about 1 V.",
    ])  # fmt: skip
    return sheet.svg(_setup_nets(AudioSetupName.ONE_BOX))


def _mixer(sheet: Sheet, height: float) -> None:
    """The phone's lead into the mixer, with R8 and R9. The mix leaves at x = 650."""
    _phone_plug(sheet, 90, (150, 220, 290))
    # The lead's other plug goes into the mixer's socket.
    sheet.box(300, 90, 70, 240, "Plug")
    ends = {"tip": (150, "Tip"), "ring": (220, "Ring"), "sleeve": (290, "Sleeve")}
    for name, (y, _) in ends.items():
        sheet.pins[f"mixer_plug.{name}"] = (300, y)
        sheet.shapes.append(f'<circle cx="300" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
    sheet.shapes.append(
        f'<rect x="376" y="90" width="330" height="{height:g}" rx="8" fill="#fbf6ea" '
        f'stroke="{MUTED}" stroke-width="1.5" stroke-dasharray="7 5"/>'
    )
    sheet.text(541, 114, "Mixer", size=14, anchor="middle", bold=True)
    for name, (y, text) in ends.items():
        sheet.pins[f"mixer_in.{name}"] = (440, y)
        sheet.text(430, y + 5, text, anchor="end", bold=True)
        sheet.shapes.append(f'<circle cx="440" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
    sheet.pins["mixer.gnd"] = (620, 290)
    sheet.resistor("r8", config.MIXER.channel_ohms, (540, 150), vertical=False)
    sheet.resistor("r9", config.MIXER.channel_ohms, (540, 220), vertical=False)
    sheet.text(265, 84, "shielded lead", size=12, anchor="middle")
    sheet.routes |= {
        "PHONE_L": [[(230, 150), (300, 150)]],
        "PHONE_R": [[(230, 220), (300, 220)]],
        "PHONE_GND": [[(230, 290), (300, 290)]],
        "MIX_L": [[(440, 150), (500, 150)]],
        "MIX_R": [[(440, 220), (500, 220)]],
    }


def _audio_two_input() -> str:
    setup, mixer = config.AUDIO_SETUPS[AudioSetupName.TWO_INPUT], config.MIXER
    sheet = Sheet(
        f"Audio, two inputs: {setup.model}",
        "Phone sound and sync pulse mixed on input 1, piezo on input 2. One clock, 48 kHz.",
        1120, 990,
    )  # fmt: skip
    _mixer(sheet, 380)
    sheet.box(40, 360, 190, 120, "3.5 mm plug", "in the SYNC socket")
    _terminals(sheet, 230, "left", {
        "sync_plug.tip": (410, "Tip"), "sync_plug.sleeve": (450, "Sleeve"),
    })  # fmt: skip
    sheet.box(300, 360, 70, 120, "Plug")
    for name, y in (("tip", 410), ("sleeve", 450)):
        for pin, x in ((f"mixer_sync_plug.{name}", 300), (f"mixer_sync.{name}", 440)):
            sheet.pins[pin] = (x, y)
            sheet.shapes.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
        sheet.text(430, y + 5, name.capitalize(), anchor="end", bold=True)
    sheet.text(452, 392, "SYNC socket of its own, no resistor", size=12)
    top, bottom = 620, 740
    _piezo_front(sheet, 130, top, bottom)
    sheet.pins |= {"hub.inst": (550, top), "hub.shield": (550, bottom)}
    front = _front_routes(130, top, bottom, 780)
    sheet.box(780, 90, 200, 700, setup.model)
    _terminals(sheet, 780, "right", {
        "umc202.in1_tip": (185, "1 tip   (LINE)"), "umc202.in1_sleeve": (290, "1 sleeve"),
        "umc202.in2_tip": (top, "2 tip   (INST)"), "umc202.in2_sleeve": (bottom, "2 sleeve"),
    })  # fmt: skip
    sheet.box(1015, 420, 90, 60, "Laptop", "USB port 2")
    sheet.pins |= {"umc202.USB": (980, 450), "laptop.USB_2": (1015, 450)}
    sheet.routes |= {
        "PHONE_MIX_TWO": [
            [(440, 410), (650, 410), (650, 150), (580, 150)],
            [(580, 220), (650, 220)],
            [(650, 185), (780, 185)],
        ],
        "MIX_GND_TWO": [[(440, 290), (780, 290)], [(440, 450), (690, 450), (690, 290)]],
        "SYNC_TWO": [[(230, 410), (300, 410)]],
        "SYNC_GND_TWO": [[(230, 450), (300, 450)]],
        "PIEZO+_TWO": front["+"],
        "PIEZO-_TWO": front["-"],
        "USB_UMC202": [[(980, 450), (1015, 450)]],
    }
    sheet.text(743, 176, "6.35 mm", size=12, anchor="middle")
    sheet.notes(30, 850, [
        f"In the mix, before input 1 loads it: the sync pulse is {mixer.sync_volts * 1000:.0f} mV high, "
        f"and {mixer.phone_gain:.2f} of each phone channel is left.",
        "Press SYNC only while the music is stopped. Loud music can bury a MARK pulse, but the "
        "ESP32-S3 also logs it.",
        f"Input 2 accepts {setup.inst_max_vrms:.2f} V. A hard knock can still overload it, also with "
        "D3 and D4: set its GAIN and PAD with a firm tap.",
        "Set input 2 to INST: its 1 MΩ lets the piezo work across the haptic band. Input 1 is LINE.",
        "! Keep 48 V phantom power off. Leave out C1 and the pink-socket sound card.",
        "The two sockets of the mixer are on opposite sides. Label both.",
    ])  # fmt: skip
    return sheet.svg(_setup_nets(AudioSetupName.TWO_INPUT))


def _audio_small_box() -> str:
    setup = config.AUDIO_SETUPS[AudioSetupName.SMALL_BOX]
    sheet = Sheet(
        f"Audio, small box: {setup.model}",
        "Phone sound on the left channel, sync pulse on the right. The piezo has its own drawing.",
        1120, 580,
    )  # fmt: skip
    _mixer(sheet, 240)
    sheet.box(40, 350, 190, 120, "3.5 mm plug", "in the SYNC socket")
    _terminals(sheet, 230, "left", {
        "sync_plug.tip": (410, "Tip"), "sync_plug.sleeve": (445, "Sleeve"),
    })  # fmt: skip
    sheet.box(780, 90, 200, 380, setup.model, "INPUT sockets")
    _terminals(sheet, 780, "right", {
        "uca.left": (185, "Left (white)"), "uca.left_gnd": (290, "Left, outer ring"),
        "uca.right": (410, "Right (red)"), "uca.right_gnd": (445, "Right, outer ring"),
    })  # fmt: skip
    sheet.box(1015, 250, 90, 60, "Laptop", "USB port 3")
    sheet.pins |= {"uca.USB": (980, 280), "laptop.USB_3": (1015, 280)}
    sheet.routes |= {
        "PHONE_MIX": [[(580, 150), (650, 150), (650, 220), (580, 220)], [(650, 185), (780, 185)]],
        "MIX_GND": [[(440, 290), (780, 290)]],
        "SYNC_SMALL": [[(230, 410), (780, 410)]],
        "SYNC_GND_SMALL": [[(230, 445), (780, 445)]],
        "USB_UCA": [[(980, 280), (1015, 280)]],
    }
    sheet.notes(30, 510, [
        "R8 and R9 mix left and right, so both are heard. Never join Tip and Ring directly.",
        "The piezo's sound card runs on its own clock: the physical Start and End taps stay essential.",
    ])  # fmt: skip
    return sheet.svg([n for n in _setup_nets(AudioSetupName.SMALL_BOX) if n.path != "B"])


def _placement() -> str:
    place, lra = config.PLACEMENT_A, PHONE.taptic_engine
    s = Draft(f"Sensor placement {place.name}, seen from the rear", "To scale. The camera is at "
              "the top left. All sizes are in millimetres.", 1100, 850)  # fmt: skip
    s.shapes.append(f"<defs>{_hatch('r', RED)}{_hatch('p', PURPLE, 8, -45)}</defs>")
    v = View(s, 150, 100, 4)
    v.rear()
    purple = {"ink": PURPLE, "width": 1, "fill": "url(#p)"}
    red = {"ink": RED, "width": 1, "fill": "url(#r)"}
    s.shapes.append(v.clip(BODY))
    v.loop(_surround(), **purple)
    # One path, so that the bands and corners do not darken where they overlap.
    d = ""
    for z in (z.shape for z in KEEP_OUTS if z.name.startswith(("top", "bottom"))):
        (x0, y0), (x1, y1) = v.at(z.x_min_mm, z.y_min_mm), v.at(z.x_max_mm, z.y_max_mm)
        d += f"M{x0:.2f} {y0:.2f}H{x1:.2f}V{y1:.2f}H{x0:.2f}Z"
    s.shapes.append(f'<path d="{d}" fill="{RED}" fill-opacity="0.13"/>')
    for zone in KEEP_OUTS:
        if zone.name in PATCHES:
            v.rect(zone.shape, PATCHES[zone.name], **red)
        elif zone.name == "magsafe_inner":
            v.circle(zone.shape, **red)
        elif zone.name == "camera_block":
            v.rect(zone.shape, ink=PURPLE, width=1, dash="6 4")
        elif zone.name == "compass":
            v.circle(zone.shape, **purple)
    s.shapes.append("</g>")
    a, b = config.SIDE_WALL_KEEPOUT_Y_MM
    v.rect(Rect(-2, a, -0.6, b), ink=RED, fill=RED)
    tray = next(f for f in PHONE.edge_features if f.name == "sim_tray")
    half = tray.length_mm / 2
    v.rect(Rect(W - 0.5, tray.y_mm - half, W, tray.y_mm + half), fill="#eef1f6", width=0.9)
    v.rect(lra, 1, BLUE, 1.2, "#cfe0f7")
    v.rect(place.mems, 1, "#2e8b3d", 2, "#cfe8d3")
    v.circle(place.piezo, "#8a6d10", 2, "#f0dfac")

    m, p = place.mems, place.piezo
    mx, my = (m.x_min_mm + m.x_max_mm) / 2, (m.y_min_mm + m.y_max_mm) / 2
    ly = (lra.y_min_mm + lra.y_max_mm) / 2
    # The board as it is taped on, chip towards the viewer, with its holes and arrows in place.
    board = config.BREAKOUT
    for pad in board.pads:
        ink = _wire_ink(pad.wire) if pad.wire else MUTED
        v.circle(Circle(*on_phone(pad.x_mm, pad.y_mm), 1.6), ink, 0.8, ink if pad.wire else "none")
    chip, (cx, cy) = board.chip, on_phone(board.chip.x_mm, board.chip.y_mm)
    v.rect(Rect.centred(cx, cy, chip.size_mm[1], chip.size_mm[0]), fill=DARK, width=0.8)
    for name, (dx, dy), ink in (("X", board.x_arrow, RED), ("Y", board.y_arrow, "#2e8b3d")):
        tip = on_phone(chip.x_mm + 6.6 * dx, chip.y_mm + 6.6 * dy)
        _axis(s, v.at(cx, cy), v.at(*tip), name, ink)
    v.cross(p.x_mm, p.y_mm)
    foot, side, far = v.at(0, L)[1], v.at(0, 0)[0], v.at(W, 0)[0]
    s.across(side, v.at(p.x_mm, 0)[0], foot + 26, f"{p.x_mm:.2f}", start=foot)
    s.across(side, v.at(mx, 0)[0], foot + 50, f"{mx:.2f}", start=foot)
    s.across(side, far, foot + 74, f"{W:.2f}", start=foot)
    s.down(v.at(0, p.y_mm)[1], foot, side - 34, f"{L - p.y_mm:.2f}", start=side)
    s.down(v.at(0, 0)[1], foot, side - 100, f"{L:.2f}", start=side)
    s.down(v.at(0, my)[1], foot, far + 24, f"{L - my:.2f}", start=far)

    to = far + 84
    s.tag(
        v.at(74, 22),
        (to, 130),
        "Plain red: no metal",
        "Antennas. Full depth, side walls too.",
        ink=RED,
    )
    s.tag(
        v.at(70, 34),
        (to, 186),
        "Hatched red: no metal",
        "Three patches and the MagSafe circle.",
        ink=RED,
    )
    s.tag(v.at(74, 72), (to, 330), "Purple: no magnets, no steel",
          "The sensors overlap it, so nothing on them may be magnetic.", ink=PURPLE)  # fmt: skip
    s.tag(v.at(m.x_max_mm - 2, m.y_min_mm + 2), (to, 500), "Accelerometer board",
          f"{m.x_max_mm - m.x_min_mm:.2f} × {m.y_max_mm - m.y_min_mm:.2f}, chip away from the glass.")  # fmt: skip
    s.tag(v.at(*on_phone(board.pads[0].x_mm, board.pads[0].y_mm)), (to, 560),
          f"The VIN row faces the {place.vin_row_faces}", "Then X points at the bottom edge.")  # fmt: skip
    s.tag(v.at(lra.x_max_mm - 1, ly), (to, 625), "Taptic Engine, inside the phone",
          f"About {L - ly:.0f} from the bottom edge, ±2. Scaled from a repair photo.")  # fmt: skip
    s.tag(v.at(p.x_mm + 5, p.y_mm + 11), (to, 735), f"Piezo disc, Ø {p.diameter_mm:g}",
          "A 35 mm disc does not fit beside the board.")  # fmt: skip
    for i, text in enumerate(("Side wall:", "no metal", f"{a:.2f}–{b:.2f}")):
        s.put(side - 48, v.at(0, 100)[1] + i * 15, text, size=11, ink=RED, anchor="middle")
    s.put(
        to + 19,
        806,
        "Dashed: camera block, no magnets or steel.",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    s.put(to + 19, 824, "Positions are ours. The phone and its zones follow Apple's drawing.",
          size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


# --------------------------------------------------------------------------- #
# Our own iPhone 14 Plus reference: dimensioned drawings and a table.
#
# Everything is drawn from the numbers in config.py, to scale. Nothing is traced from Apple's
# artwork, which may not be published here; hardware/README.md links to it.
# --------------------------------------------------------------------------- #

W, L, D = PHONE.width_mm, PHONE.length_mm, PHONE.depth_mm
DIM, RED, PURPLE, BLUE, GOLD = "#1f5fbf", "#d32f2f", "#7b3fb8", "#1f6fd6", "#c98a00"
GLASS, METAL, DARK = "#e9edf3", "#cfd5de", "#2a303a"
#: Named on every label, because some viewers ignore what the root element says.
FONTS = "Inter, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif"
BAND_Y = PHONE.antenna_bands_y_mm
ZONE = {zone.name: zone for zone in KEEP_OUTS}
#: Corner radius of each patch.
PATCHES = {f"patch_{i}": r for i, r in enumerate(config.PATCH_RADII_MM, start=1)}


def _surround() -> list[Point]:
    """The zone around MagSafe: full width between two heights, then closed by an arc."""
    ring, (y0, y1) = ZONE["magsafe_surround"].shape, config.MAGSAFE_SURROUND_Y_MM
    r = ring.diameter_mm / 2
    a0 = math.asin((y1 - ring.y_mm) / r)
    arc = [a0 + (math.pi - 2 * a0) * i / 40 for i in range(41)]
    curve = [(ring.x_mm + r * math.cos(t), ring.y_mm + r * math.sin(t)) for t in arc]
    return [(0, y0), (W, y0), (W, y1), *curve, (0, y1)]


def tolerance_mm(value: float) -> float:
    """Apple's general tolerance for a dimension of this size (sheet 1, title block)."""
    limits = ((2, 0.05), (10, 0.08), (50, 0.10), (100, 0.20), (200, 0.30))
    return next((t for limit, t in limits if value < limit), 0.40)


# --------------------------------------------------------------------------- #
# Shapes, in millimetres
# --------------------------------------------------------------------------- #


_o, _i = PHONE.camera_plateau, PHONE.camera_plateau_inner


# --------------------------------------------------------------------------- #
# Drawing tools
# --------------------------------------------------------------------------- #


@dataclass
class Draft(Sheet):
    """A sheet with dimension lines."""

    clips: int = field(default=0)

    def svg(self, nets: list[Net] | None = None) -> str:
        """The finished drawing, safe to show as a plain image with no page around it."""
        text = super().svg(nets).replace("<text ", f'<text font-family="{FONTS}" ')
        return text.replace("<svg ", '<svg shape-rendering="geometricPrecision" ', 1)

    def put(self, x: float, y: float, text: str, *, size: float = 13, ink: str = INK,
            anchor: str = "middle", bold: bool = False, turn: bool = False,
            halo: float = 3.5) -> None:  # fmt: skip
        """Text with a white edge, so that lines behind it do not hurt."""
        self.labels.append(
            f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size:g}" fill="{ink}" text-anchor="{anchor}"'
            f"{' font-weight="700"' if bold else ''}"
            f"{f' transform="rotate(-90 {x:.1f} {y:.1f})"' if turn else ''}"
            f' stroke="#ffffff" stroke-width="{halo:g}" stroke-linejoin="round" paint-order="stroke">'
            f"{escape(text)}</text>"
        )

    def line(self, points: list[Point], ink: str = DIM, width: float = 1, dash: str = "",
             fill: str = "none", close: bool = False, more: str = "") -> None:  # fmt: skip
        d = "M" + "L".join(f"{x:.2f} {y:.2f}" for x, y in points) + ("Z" if close else "")
        dashes = f' stroke-dasharray="{dash}"' if dash else ""
        self.shapes.append(
            f'<path d="{d}" fill="{fill}" stroke="{ink}" stroke-width="{width:g}"{dashes}{more}/>'
        )

    def arrow(self, tip: Point, angle: float) -> None:
        a = [(tip[0] - 9 * math.cos(angle + s), tip[1] - 9 * math.sin(angle + s))
             for s in (0.2, -0.2)]  # fmt: skip
        self.line([tip, *a], fill=DIM, close=True, width=0.5)

    def across(self, x0: float, x1: float, y: float, text: str, *, start: float | None = None,
               name: str = "", right: bool = False) -> None:  # fmt: skip
        """A horizontal dimension at height *y*; its extension lines come from *start*."""
        if start is not None:
            over = 5 if y > start else -5
            for x in (x0, x1):
                self.line([(x, start + over), (x, y + over)], width=0.7)
        if x1 - x0 > 26:
            self.line([(x0, y), (x1, y)])
            self.arrow((x0, y), math.pi)
            self.arrow((x1, y), 0)
        else:
            self.line([(x0 - 20, y), (x1 + 20, y)])
            self.arrow((x0, y), 0)
            self.arrow((x1, y), math.pi)
        wide = x1 - x0 > 7 * len(text) + 24 and not right
        at, anchor = ((x0 + x1) / 2, "middle") if wide else (x1 + 25, "start")
        self.put(at, y + 4.5, text, ink=DIM, anchor=anchor, bold=True)
        if name:
            self.put(at, y + 19, name, size=11, ink=MUTED, anchor=anchor)

    def down(self, y0: float, y1: float, x: float, text: str, *, start: float | None = None,
             name: str = "") -> None:  # fmt: skip
        """A vertical dimension at *x*; its extension lines come from *start*."""
        if start is not None:
            over = 5 if x > start else -5
            for y in (y0, y1):
                self.line([(start + over, y), (x + over, y)], width=0.7)
        if y1 - y0 > 26:
            self.line([(x, y0), (x, y1)])
            self.arrow((x, y0), -math.pi / 2)
            self.arrow((x, y1), math.pi / 2)
        else:
            self.line([(x, y0 - 20), (x, y1 + 20)])
            self.arrow((x, y0), math.pi / 2)
            self.arrow((x, y1), -math.pi / 2)
        label = f"{text}  {name}" if name else text
        if y1 - y0 > 7.4 * len(label) + 24:
            self.put(x + 4.5, (y0 + y1) / 2, label, ink=DIM, bold=True, turn=True)
        else:
            self.put(x + 8, (y0 + y1) / 2 + 4, label, ink=DIM, anchor="start", bold=True)

    def tag(self, at: Point, to: Point, text: str, detail: str = "", *, left: bool = False,
            ink: str = INK) -> None:  # fmt: skip
        """A label joined to a point on the drawing. *left* puts the text left of *to*."""
        step = -14 if left else 14
        self.line([at, to, (to[0] + step, to[1])], ink=MUTED, width=0.9)
        self.shapes.append(f'<circle cx="{at[0]:.1f}" cy="{at[1]:.1f}" r="2.6" fill="{MUTED}"/>')
        x, anchor = to[0] + step + (-5 if left else 5), "end" if left else "start"
        self.put(x, to[1] + 4.5, text, anchor=anchor, bold=True, ink=ink)
        if detail:
            self.put(x, to[1] + 20, detail, size=12, anchor=anchor, ink=DIM)

    def heading(self, x: float, y: float, text: str, detail: str = "") -> None:
        self.put(x, y, text, size=15, anchor="start", bold=True)
        if detail:
            self.put(x, y + 17, detail, size=12, anchor="start", ink=MUTED)


@dataclass(frozen=True)
class View:
    """Where a view of the phone sits on its sheet, and how large it is."""

    sheet: Draft
    left: float
    top: float
    scale: float
    mirrored: bool = False  # the front is the rear seen through the phone

    def at(self, x: float, y: float) -> Point:
        return (self.left + (W - x if self.mirrored else x) * self.scale, self.top + y * self.scale)

    def loop(self, points: list[Point], ink: str = INK, width: float = 1.2, fill: str = "none",
             dash: str = "", more: str = "") -> None:  # fmt: skip
        self.sheet.line([self.at(*p) for p in points], ink, width, dash, fill, True, more)

    def circle(self, c: Circle, ink: str = INK, width: float = 1.2, fill: str = "none",
               more: str = "") -> None:  # fmt: skip
        x, y = self.at(c.x_mm, c.y_mm)
        self.sheet.shapes.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{c.diameter_mm / 2 * self.scale:.2f}" '
            f'fill="{fill}" stroke="{ink}" stroke-width="{width:g}"{more}/>'
        )

    def rect(self, r: Rect, radius: float = 0, ink: str = INK, width: float = 1.2,
             fill: str = "none", dash: str = "", more: str = "") -> None:  # fmt: skip
        (x0, y0), (x1, y1) = self.at(r.x_min_mm, r.y_min_mm), self.at(r.x_max_mm, r.y_max_mm)
        dashes = f' stroke-dasharray="{dash}"' if dash else ""
        self.sheet.shapes.append(
            f'<rect x="{min(x0, x1):.2f}" y="{y0:.2f}" width="{abs(x1 - x0):.2f}" '
            f'height="{y1 - y0:.2f}" rx="{radius * self.scale:.2f}" fill="{fill}" stroke="{ink}" '
            f'stroke-width="{width:g}"{dashes}{more}/>'
        )

    def buttons(self) -> None:
        for f, out in zip(PHONE.edge_features, PHONE.edge_feature_out_mm, strict=True):
            if out:
                side = (f.x_mm - 0.2, f.x_mm + out) if f.x_mm else (-out, 0.2)
                half = f.length_mm / 2
                self.rect(Rect(side[0], f.y_mm - half, side[1], f.y_mm + half), 0.2, fill=METAL)

    def cameras(self, *, plain: bool = False) -> None:
        """The plateau, both cameras, the flash and the rear microphone."""
        ink, wash = (MUTED, "none") if plain else (INK, GLASS)
        self.loop(PLATEAU, ink, fill=wash)
        self.loop(PLATEAU_TOP, ink, 0.8)
        for c in PHONE.cameras:
            self.circle(c, ink, fill="none" if plain else METAL)
            for part, fill in ((0.88, "#dfe5ee"), (0.80, DARK), (0.36, "#4a5568")):
                fill = "none" if plain else fill
                self.circle(Circle(c.x_mm, c.y_mm, c.diameter_mm * part), ink, 0.7, fill)
        self.circle(PHONE.flash, ink, fill="none" if plain else "#fff3cf")
        self.circle(PHONE.rear_mic, ink, 0.9, "none" if plain else DARK)

    def rear(self, *, plain: bool = False) -> None:
        self.buttons()
        self.loop(BODY, width=1.8, fill=METAL)
        self.loop(inset(BODY, (W - PHONE.glass_mm[0]) / 2), width=0.9, fill="#f6f8fb")
        self.cameras(plain=plain)

    def cross(self, x: float, y: float, size: float = 7) -> None:
        cx, cy = self.at(x, y)
        self.sheet.line([(cx - size, cy), (cx + size, cy)], width=0.8)
        self.sheet.line([(cx, cy - size), (cx, cy + size)], width=0.8)

    def clip(self, loop: list[Point]) -> str:
        """Start a group cut to *loop*. Close it with ``</g>``."""
        self.sheet.clips += 1
        name = f"cut{self.sheet.clips}"
        d = "M" + "L".join("{:.2f} {:.2f}".format(*self.at(*p)) for p in loop) + "Z"
        return f'<clipPath id="{name}"><path d="{d}"/></clipPath><g clip-path="url(#{name})">'


def _hatch(name: str, ink: str, gap: int = 8, angle: int = 45) -> str:
    return (
        f'<pattern id="{name}" width="{gap}" height="{gap}" patternUnits="userSpaceOnUse" '
        f'patternTransform="rotate({angle})"><rect width="{gap}" height="{gap}" fill="{ink}" '
        f'fill-opacity="0.10"/><path d="M0 0V{gap}" stroke="{ink}" stroke-width="1.6"/></pattern>'
    )


# --------------------------------------------------------------------------- #
# The drawings
# --------------------------------------------------------------------------- #


def _front() -> str:
    s = Draft("iPhone 14 Plus: front", "To scale. All sizes in millimetres.", 1240, 960)
    v = View(s, 270, 150, 4.4, mirrored=True)
    v.buttons()
    v.loop(BODY, width=1.8, fill=METAL)
    v.loop(inset(BODY, (W - PHONE.glass_mm[0]) / 2), width=0.9, fill="#11151c")
    # The lit area, with the notch taken out of it.
    lit = inset(BODY, PHONE.bezel_mm)
    (cw, ch), (r1, r2), top = PHONE.display_cutout_mm, PHONE.display_cutout_radii_mm, PHONE.bezel_mm
    n0, n1 = W / 2 - cw / 2, W / 2 + cw / 2

    def arc(cx: float, cy: float, r: float, a0: int, a1: int) -> list[Point]:
        turn = [math.radians(a0 + (a1 - a0) * k / 8) for k in range(9)]
        return [(cx + r * math.cos(t), cy + r * math.sin(t)) for t in turn]

    notch = [
        *arc(n0 - r1, top + r1, r1, -90, 0), *arc(n0 + r2, top + ch - r2, r2, 180, 90),
        *arc(n1 - r2, top + ch - r2, r2, 90, 0), *arc(n1 + r1, top + r1, r1, 180, 270),
    ]  # fmt: skip
    first = max(i for i, p in enumerate(lit) if p[1] < top + 0.02 and p[0] < W / 2)
    v.loop([*lit[: first + 1], *notch, *lit[first + 1 :]], ink="#5f7fae", width=0.9, fill="#dbe7f8")
    rw, rh, ry = PHONE.receiver_mm
    v.rect(Rect.centred(W / 2, ry, rw, rh), rh / 2, ink="#9aa3af", width=0.9, fill="#3b4454")
    x0, x1, y0, y1 = *(v.left + a * v.scale for a in (0, W)), v.top, v.top + L * v.scale
    gx, gy = (W - PHONE.glass_mm[0]) / 2 * v.scale, (L - PHONE.glass_mm[1]) / 2 * v.scale
    b = PHONE.bezel_mm * v.scale
    s.across(x0, x1, y0 - 58, f"{W}", start=y0, name="")
    s.across(v.left + n0 * 4.4, v.left + n1 * 4.4, y0 - 26, f"{cw}", start=y0 + b)
    s.across(x0 + b, x1 - b, y1 + 28, f"{PHONE.display_mm[0]}", start=y1 - b)
    s.across(x0 + gx, x1 - gx, y1 + 58, f"{PHONE.glass_mm[0]}", start=y1 - gy)
    s.down(y0 + b, y1 - b, x1 + 34, f"{PHONE.display_mm[1]:.2f}", start=x1 - b, name="lit area")
    s.down(y0 + gy, y1 - gy, x1 + 66, f"{PHONE.glass_mm[1]}", start=x1 - gx, name="glass")
    s.down(y0, y1, x1 + 98, f"{L}", start=x1, name="overall")
    s.put(x0 - 12, y1 + 32, "lit area", size=12, ink=MUTED, anchor="end")
    s.put(x0 - 12, y1 + 62, "glass", size=12, ink=MUTED, anchor="end")
    s.put(x0 - 12, y0 - 54, "overall", size=12, ink=MUTED, anchor="end")
    names = ("Ring/silent switch", "Volume up", "Volume down", "", "Side button")
    for f, out, name in zip(PHONE.edge_features, PHONE.edge_feature_out_mm, names, strict=True):
        if name and f.x_mm:
            y = y0 + f.y_mm * v.scale
            s.tag((x0 - out * 2, y), (x0 - 40, y), name, f"stands out {out:.2f}", left=True)
    side = PHONE.edge_features[4]
    y = y0 + side.y_mm * v.scale
    s.tag((x1 + 1, y), (x1 + 128, 240), "Side button", "stands out 0.45")
    y = y0 + 118 * v.scale
    s.tag((x0 + b, y), (x0 - 40, y), "Lit area starts", f"{top} in from the edge, all round",
          left=True)  # fmt: skip
    y += 62
    s.tag((x0 + PHONE.flat_from_edge_mm * v.scale, y), (x0 - 40, y), "Flat glass starts",
          f"{PHONE.flat_from_edge_mm} in from the edge, all round", left=True)  # fmt: skip

    # The top of the front, enlarged.
    s.heading(800, 330, "Notch and sensors, enlarged", "Hatched: keep clear in front of the glass.")
    s.shapes.append(f"<defs>{_hatch('g', GOLD)}{_hatch('p', PURPLE, 8, -45)}"
                    f"{_hatch('r', RED, 6)}</defs>")  # fmt: skip
    z = View(s, 990 - 39.04 * 12, 400, 12)
    left, right = W / 2 - 16, W / 2 + 16
    s.shapes.append(z.clip([(left, 0), (right, 0), (right, 15), (left, 15)]))
    z.loop(BODY, width=2, fill=METAL)
    z.loop(inset(BODY, 1.05), width=1, fill="#fff")
    z.loop([(left - 9, top), *notch, (right + 9, top), (right + 9, 20), (left - 9, 20)], "#5f7fae",
           1, "#eaf1fb")  # fmt: skip
    z.rect(Rect.centred(W / 2, ry, rw, rh), 0.5, INK, 1.2, PANEL)
    cam, light, ear = config.FRONT_CAMERA_ZONE, config.AMBIENT_LIGHT_ZONE, config.RECEIVER_ZONE
    z.rect(cam, 2.85, GOLD, 1.4, "url(#g)")
    z.rect(light, 0, PURPLE, 1.4, "url(#p)")
    z.rect(ear, 0, RED, 1.2, "url(#r)")
    s.shapes.append("</g>")
    px = lambda r: (*z.at(r.x_min_mm, r.y_min_mm), *z.at(r.x_max_mm, r.y_max_mm))  # noqa: E731
    cx0, cy0, cx1, cy1 = px(cam)
    lx0, ly0, lx1, ly1 = px(light)
    s.across(cx0, cx1, 610, "25.36", start=cy1)
    s.across(lx0, lx1, 580, "12.49", start=ly1)
    s.down(ly0, ly1, 1200, "6.68", start=lx1)
    s.down(z.top, cy0 + 2.85 * 12, 780, "5.32", start=cx0)
    s.put(990, 634, "Centred on 39.04", size=12, ink=DIM)
    for i, (ink, name, text) in enumerate((
        (RED, "Earpiece and front microphone keep-out", "11.70 × 1.38, from 1.05 below the top. Slot: 11.95 × 1.38"),
        (GOLD, "Front camera and sensors", "25.36 × 5.70, end radius 2.85, centre 5.32 below the top"),
        (PURPLE, "Ambient light sensor", "12.49 × 6.68, from 6.94 below the top, right side at 52.43"),
    )):  # fmt: skip
        y = 670 + i * 44
        s.shapes.append(f'<rect x="780" y="{y - 11}" width="14" height="14" fill="{ink}" '
                        f'fill-opacity="0.35" stroke="{ink}"/>')  # fmt: skip
        s.put(804, y, name, anchor="start", bold=True)
        s.put(804, y + 17, text, size=12, anchor="start", ink=DIM)
    s.put(780, 820, f"Notch: {cw} × {ch:.2f} from the top of the lit area "
          f"(y {top:.2f}–{top + ch:.2f}),", anchor="start")  # fmt: skip
    s.put(780, 838, f"radius {r1} at the top and {r2} below.", anchor="start")
    s.put(780, 860, "The lit area's corner radius is not printed; it follows the edge here.",
          size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def _rear() -> str:
    s = Draft("iPhone 14 Plus: rear and cameras", "To scale. All sizes in millimetres, "
              "measured from the camera side and the top edge.", 1240, 960)  # fmt: skip
    v = View(s, 150, 130, 4.4)
    v.rear()
    x1, y1 = v.at(W, L)
    s.across(150, x1, y1 + 32, f"{W}", start=y1)
    s.down(130, y1, x1 + 40, f"{L}", start=x1)
    cx, cy = v.at(W / 2, L / 2)
    v.cross(W / 2, L / 2, 12)
    s.tag((cx, cy), (cx + 50, cy + 60), "Centre", "39.04, 80.42")
    s.shapes.append(f'<circle cx="{v.at(19, 19)[0]:.1f}" cy="{v.at(19, 19)[1]:.1f}" r="108" '
                    f'fill="none" stroke="{MUTED}" stroke-dasharray="10 4 2 4"/>')  # fmt: skip
    s.heading(640, 118, "Camera block, enlarged")
    z = View(s, 720, 210, 11)
    s.shapes.append(z.clip([(-2, -2), (40, -2), (40, 42), (-2, 42)]))
    z.loop(BODY, width=2, fill=METAL)
    z.loop(inset(BODY, 1.05), width=1, fill="#f6f8fb")
    s.shapes.append("</g>")
    z.cameras()
    (c1, c2), flash, mic, p, q = PHONE.cameras, PHONE.flash, PHONE.rear_mic, _o, _i
    for c in (c1, c2, flash, mic):
        z.cross(c.x_mm, c.y_mm, 9)
    # Distances from the camera side, below; from the top, to the right.
    for i, (x, y, text) in enumerate((
        (0, 19, "0.00"), (p.x_min_mm, 19, "1.28"), (q.x_min_mm, 19, "3.88"), (mic.x_mm, mic.y_mm, "11.29"),
        (c1.x_mm, c1.y_mm, "12.55"), (c2.x_mm, c2.y_mm, "25.30"), (flash.x_mm, flash.y_mm, "26.97"),
        (q.x_max_mm, 19, "33.97"), (p.x_max_mm, 19, "36.57"),
    )):  # fmt: skip
        px, py = z.at(x, y)
        spread = (696, 726, 756, 834, 864, 990, 1020, 1092, 1122)[i]
        s.line([(px, py), (px, 640), (spread, 668), (spread, 678)], width=0.7)
        s.put(spread + 4.5, 700, text, ink=DIM, bold=True, turn=True)
    for i, (x, y, text) in enumerate((
        (19, 0, "0.00"), (19, p.y_min_mm, "1.28"), (19, q.y_min_mm, "3.88"), (flash.x_mm, flash.y_mm, "10.87"),
        (c1.x_mm, c1.y_mm, "12.55"), (c2.x_mm, c2.y_mm, "25.30"), (mic.x_mm, mic.y_mm, "26.56"),
        (19, q.y_max_mm, "33.97"), (19, p.y_max_mm, "36.57"),
    )):  # fmt: skip
        px, py = z.at(x, y)
        spread = (190, 216, 250, 318, 346, 484, 510, 580, 612)[i]
        s.line([(px, py), (1140, py), (1165, spread), (1175, spread)], width=0.7)
        s.put(1180, spread + 4.5, text, ink=DIM, anchor="start", bold=True)
    rows = (
        (
            "Ultra-wide (upper) and main camera",
            "2 × Ø 14.38. Glass stands 3.42 above the rear glass.",
        ),
        ("Flash", "Ø 6.28"),
        ("Rear microphone", "Ø 2.10"),
        ("Camera plateau", "35.29 × 35.29, 1.85 above the rear glass. Sloped edge 2.60 wide."),
    )
    for i, (name, text) in enumerate(rows):
        s.put(660, 770 + i * 40, name, anchor="start", bold=True)
        s.put(660, 787 + i * 40, text, size=12, anchor="start", ink=DIM)
    s.put(660, 926, "The plateau's corner shape and the lens rings are read off, not printed.",
          size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def _bump(s: Draft, at: Callable[[float, float], Point], cameras: tuple[Circle, ...] = PHONE.cameras,
          fill: str = GLASS, lens_fill: str = DARK) -> None:  # fmt: skip
    """The plateau and lenses from the side. *at* takes (along the edge, above the rear glass).

    It serves both directions, because every one of these sizes is the same across as down.
    """
    lift, lens = PHONE.camera_plateau_height_mm, PHONE.camera_lens_height_mm
    a, b, c, d = _o.x_min_mm, _i.x_min_mm, _i.x_max_mm, _o.x_max_mm
    s.line([at(a, 0), at(b - 0.6, lift * 0.3), at(b, lift), at(c, lift), at(c + 0.6, lift * 0.3),
            at(d, 0)], INK, 1.2, fill=fill, close=True)  # fmt: skip
    for spot in cameras:
        x, r = spot.x_mm, spot.diameter_mm / 2
        s.line([at(x - r, lift), at(x - r + 0.4, lens), at(x + r - 0.4, lens), at(x + r, lift)],
               INK, 1, fill=lens_fill, close=True)  # fmt: skip


def _end(s: Draft, at: Callable[[float, float], Point], fill: str = METAL) -> None:
    """The body seen from a short edge. *at* takes (across the front, depth from the front glass)."""
    half = [*((a, D / 2 - d) for a, d in WALL[::-1]), *((a, D / 2 + d) for a, d in WALL)]
    loop = [*half, *((W - a, d) for a, d in half[::-1])]
    s.line([at(*p) for p in loop], INK, 1.8, fill=fill, close=True)


def _edge_view(s: Draft, x0: float, top: float, k: float, *, cameras_left: bool) -> None:
    """A long edge, upright. The rear glass and the camera bump are on one side."""
    out = -1 if cameras_left else 1
    rear = x0 if cameras_left else x0 + D * k
    at = lambda depth, y: (rear + out * depth * k, top + y * k)  # noqa: E731
    _bump(s, lambda y, up: at(up, y))
    s.shapes.append(f'<rect x="{x0:g}" y="{top:g}" width="{D * k:g}" height="{L * k:g}" '
                    f'rx="{0.9 * k:g}" fill="{METAL}" stroke="{INK}" stroke-width="1.8"/>')  # fmt: skip
    for inner in (3.9 - 2.71, 3.9 + 2.71):
        s.line([(x0 + inner * k, top + 2), (x0 + inner * k, top + L * k - 2)], "#8b95a5", 0.7)
    for a, b in BAND_Y:
        s.shapes.append(f'<rect x="{x0:g}" y="{top + a * k:g}" width="{D * k:g}" '
                        f'height="{(b - a) * k:g}" fill="#aab3c0" stroke="{INK}" '
                        f'stroke-width="0.6"/>')  # fmt: skip


def _edges() -> str:
    s = Draft("iPhone 14 Plus: long edges", "To scale. All sizes in millimetres, "
              "measured from the top edge. Every button sits at mid-depth, 3.90.", 1240, 970)  # fmt: skip
    k, top = 4.7, 130
    for x0, on_left in ((330, True), (820, False)):
        _edge_view(s, x0, top, k, cameras_left=on_left)
        mid = x0 + D / 2 * k
        s.line([(mid, top - 12), (mid, top + L * k + 12)], MUTED, 0.7, "12 4 2 4")
        shown = [f for f in zip(PHONE.edge_features, PHONE.edge_feature_width_mm, strict=True)
                 if bool(f[0].x_mm) == on_left]  # fmt: skip
        for i, (f, wide) in enumerate(shown):
            y, h, w = top + f.y_mm * k, f.length_mm * k, wide * k
            s.shapes.append(f'<rect x="{mid - w / 2:.2f}" y="{y - h / 2:.2f}" width="{w:.2f}" '
                            f'height="{h:.2f}" rx="{w / 2:.2f}" fill="#eef1f6" stroke="{INK}" '
                            f'stroke-width="1.5"/>')  # fmt: skip
            s.down(top, y, x0 - 60 - 45 * i, f"{f.y_mm:.2f}", start=x0)
            title = {"ring_silent_switch": "Ring/silent switch", "volume_up": "Volume up",
                     "volume_down": "Volume down", "sim_tray": "SIM tray",
                     "side_button": "Side button"}[f.name]  # fmt: skip
            s.tag((mid + w / 2, y), (x0 + D * k + 50, y), title, f"{f.length_mm:.2f} × {wide}")
    # On the camera-side edge: the window that metal must not cover.
    x0, (a, b) = 820, config.SIDE_WALL_KEEPOUT_Y_MM
    w = config.SIDE_WALL_KEEPOUT_WIDTH_MM * k
    s.shapes.append(f"<defs>{_hatch('r', RED)}</defs>")
    s.shapes.append(f'<rect x="{x0 + (D * k - w) / 2:.2f}" y="{top + a * k:.2f}" width="{w:.2f}" '
                    f'height="{(b - a) * k:.2f}" fill="url(#r)" stroke="{RED}"/>')  # fmt: skip
    s.tag((x0 + D * k / 2 + w / 2, top + 103.09 * k), (x0 + D * k + 50, top + 103.09 * k),
          "No metal or conductive material", "25.10 × 5.26, centred at 103.09", ink=RED)  # fmt: skip
    s.put(x0 + D * k + 69, top + 103.09 * k + 36, "Even thickness if covered.", size=12,
          anchor="start", ink=DIM)  # fmt: skip
    s.across(x0, x0 + D * k, top + L * k + 40, f"{D:.2f}", start=top + L * k, right=True)
    rear = x0 + D * k
    for reach, y, text in ((1.85, top - 14, "1.85 plateau"), (3.42, top - 40, "3.42 camera glass")):
        s.across(rear, rear + reach * k, y, text, start=top + 30)
    s.heading(190, top + L * k + 34, "Volume side")
    s.heading(660, top + L * k + 34, "Side-button side")
    s.put(190, 950, "Grey bands: antenna gaps at about 16–17 and 143–145, read off. "
          "Heights above the rear glass.", size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def _bottom() -> str:
    s = Draft("iPhone 14 Plus: bottom edge", "To scale, screen up. All sizes in millimetres, "
              "measured from the volume-button side.", 1240, 620)  # fmt: skip
    k, left, top = 13, 110, 230
    at = lambda x, y: (left + x * k, top + y * k)  # noqa: E731
    flip = lambda x: W - x  # noqa: E731
    _bump(s, lambda x, up: at(flip(x), D + up))
    _end(s, at)
    s.shapes.append(f"<defs>{_hatch('g', GOLD)}</defs>")
    kw, kh, reach = PHONE.lightning_keepout_mm
    r = PHONE.lightning_keepout_radius_mm
    slot = [flip(x) for x in PHONE.lightning_x_mm][::-1]
    for wide, high, radius, ink, fill in (
        (kw, kh, r, GOLD, "url(#g)"),
        (slot[1] - slot[0], PHONE.lightning_height_mm, 1.35, INK, DARK),
    ):
        x, y = at(W / 2 - wide / 2, D / 2 - high / 2)
        s.shapes.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{wide * k:.2f}" '
                        f'height="{high * k:.2f}" rx="{radius * k:.2f}" fill="{fill}" '
                        f'stroke="{ink}" stroke-width="1.4"/>')  # fmt: skip
    holes = []
    for a, b, n in (PHONE.bottom_ports_mic_x_mm, PHONE.bottom_ports_speaker_x_mm):
        holes.append(sorted(flip(a + (b - a) * i / (n - 1)) for i in range(n)))
    for x in (*holes[0], *holes[1]):
        s.shapes.append('<circle cx="{:.2f}" cy="{:.2f}" r="{:.2f}" fill="{}"/>'.format(
            *at(x, D / 2), PHONE.bottom_port_diameter_mm / 2 * k, DARK))  # fmt: skip
    for x in PHONE.bottom_screws_x_mm:
        cx, cy = at(x, D / 2)
        r = PHONE.bottom_screw_diameter_mm / 2 * k
        s.shapes.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{r:.2f}" fill="#eef1f6" '
                        f'stroke="{INK}" stroke-width="1.4"/>')  # fmt: skip
        for t in range(5):
            a = math.tau * t / 5 - math.pi / 2
            s.line([(cx, cy), (cx + r * 0.6 * math.cos(a), cy + r * 0.6 * math.sin(a))], INK, 1.6)
    half = PHONE.bottom_port_diameter_mm / 2
    ordinates = (holes[0][0] - half, holes[0][-1] + half, PHONE.bottom_screws_x_mm[0], slot[0],
                 slot[1], PHONE.bottom_screws_x_mm[1], holes[1][0] - half, holes[1][-1] + half)  # fmt: skip
    printed = ("20.16", "28.46", "32.64", "34.81", "43.26", "45.43", "49.62", "62.42")
    for x, text in zip(ordinates, printed, strict=True):
        px, _ = at(x, 0)
        s.line([(px, top + D / 2 * k), (px, top - 46)], width=0.7)
        s.put(px + 4.5, top - 72, text, ink=DIM, bold=True, turn=True)
    s.line([at(0, 0), (left, top - 46)], width=0.7)
    s.put(left + 4.5, top - 66, "0.00", ink=DIM, bold=True, turn=True)
    s.down(top, top + D / 2 * k, left - 48, "3.90", start=left)
    s.down(top, top + D * k, left + W * k + 40, "7.80", start=left + W * k)
    y = top + D / 2 * k
    s.tag(at(holes[0][1], D / 2), (270, 420), "Microphone 1", "second hole of four")
    s.tag(at(holes[1][-1], D / 2), (left + 64 * k, 440), "Microphone 2", "last hole of six")
    s.tag(at(holes[1][1], D / 2), (left + 45 * k, 440), "Loudspeaker", "first five holes")
    s.tag(at(slot[0] + 3, D / 2 + 0.6), (left + 43 * k, 520), "Lightning", "8.45 × 2.70")
    s.tag((at(W / 2 - kw / 2, 0)[0] + 14, y + 32), (left + 22 * k, 470), "Plug keep-out",
          f"{kw} × {kh}, radius {PHONE.lightning_keepout_radius_mm:.2f}, {reach:.1f} outward")  # fmt: skip
    s.put(110, 578, "Ten holes, Ø 1.53. Two screws, Ø 1.50. The figures for the holes are the outer "
          "edges of each row.", anchor="start")  # fmt: skip
    s.put(110, 600, "Port and screws are centred on the width at 39.04 and on the depth at 3.90.",
          size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def _profiles() -> str:
    s = Draft("iPhone 14 Plus: corner and edge shape", "To scale. All sizes in millimetres. "
              "All four corners are the same.", 1290, 740)  # fmt: skip
    k, left, top = 21, 190, 210
    s.heading(60, 110, "Corner, seen from the front or rear")
    corner = smooth(PHONE.corner_profile_mm)
    curve = [(left + a * k, top + b * k) for a, b in corner]
    s.line([(left, top + 19 * k), *curve, (left + 21 * k, top), (left + 21 * k, top + 19 * k)],
           "none", 0, fill=METAL)  # fmt: skip
    s.line([(left, top + 19 * k), *curve, (left + 21 * k, top)], INK, 2.2)
    s.line([(left, top - 10), (left, top + 19 * k)], width=0.7, dash="6 4")
    s.line([(left - 10, top), (left + 21 * k, top)], width=0.7, dash="6 4")
    for i, (a, b) in enumerate(PHONE.corner_profile_mm):
        x, y = left + a * k, top + b * k
        s.line([(x - 7, y), (x + 7, y)], RED, 1.6)
        s.line([(x, y - 7), (x, y + 7)], RED, 1.6)
        sx = max(x, left + i * 24 - 8)
        s.line([(x, y), (x, top - 14), (sx, top - 26)], width=0.7)
        s.put(sx + 4.5, top - 32, f"{a:.2f}", ink=DIM, bold=True, turn=True, anchor="start")
        sy = max(y, top + (6 - i) * 20 - 2)
        s.line([(x, y), (left - 14, y), (left - 30, sy)], width=0.7)
        s.put(left - 36, sy + 4.5, f"{b:.2f}", ink=DIM, bold=True, anchor="end")
    k, left, mid = 58, 810, 385
    s.heading(720, 110, "Side wall, cut through")
    prof = WALL[:-2]  # the housing alone
    wall = [(left + a * k, mid - d * k) for a, d in prof[::-1]]
    wall += [(left + a * k, mid + d * k) for a, d in prof]
    s.line([(left + 3.6 * k, mid - 3.82 * k), *wall, (left + 3.6 * k, mid + 3.82 * k)], INK, 2.2,
           fill=METAL)  # fmt: skip
    for sign in (-1, 1):
        s.line([(left + a * k, mid + sign * d * k)
                for a, d in (*WALL[-2:], (3.6, 3.9), (3.6, 3.82))], INK, 1.2, fill=GLASS)  # fmt: skip
    s.line([(left - 60, mid), (left + 3.9 * k, mid)], MUTED, 0.8, "12 4 2 4")
    s.put(left - 66, mid + 4.5, "0.00", ink=DIM, bold=True, anchor="end")
    for i, (d, a) in enumerate(PHONE.edge_profile_mm):
        x, sy = left + a * k, mid - 2.5 * k - i * 24
        for sign in (-1, 1):
            y = mid + sign * d * k
            s.line([(x - 6, y), (x + 6, y)], RED, 1.6)
            s.line([(x, y - 6), (x, y + 6)], RED, 1.6)
        s.line([(x, mid - d * k), (left - 14, mid - d * k), (left - 40, sy)], width=0.7)
        s.put(left - 46, sy + 4.5, f"{d:.2f}", ink=DIM, bold=True, anchor="end")
        sx = left - 8 + i * 28
        s.line([(x, mid + d * k), (x, mid + 3.98 * k), (sx, mid + 4.2 * k)], width=0.7)
        s.put(sx + 4.5, mid + 4.2 * k + 34, f"{a:.2f}", ink=DIM, bold=True, turn=True)
    s.down(mid - 3.9 * k, mid + 3.9 * k, left + 3.6 * k + 40, "7.80", start=left + 3.6 * k)
    s.tag((left + 2.6 * k, mid - 3.86 * k), (left + 3.6 * k + 80, mid - 3.2 * k), "Cover glass",
          "front: flat from 1.15 in")  # fmt: skip
    s.put(left + 3.6 * k + 99, mid - 3.2 * k + 36, "glass edge at 1.05", size=12, anchor="start",
          ink=DIM)  # fmt: skip
    s.put(720, 716, "The housing spans ±3.82 (7.64). The glass stands 0.08 further out on each side: "
          "7.80.", size=12, anchor="start", ink=MUTED)  # fmt: skip
    s.put(720, 696, "The lower half mirrors the upper half. Red crosses are printed points.",
          size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def _zones() -> str:
    s = Draft("iPhone 14 Plus: keep-out zones on the rear", "To scale. All sizes in millimetres, "
              "measured from the camera side and the top edge.", 1370, 790)  # fmt: skip
    k = 3.35
    s.shapes.append(f"<defs>{_hatch('r', RED)}{_hatch('p', PURPLE, 8, -45)}</defs>")
    red = {"ink": RED, "width": 1, "fill": "url(#r)"}
    purple = {"ink": PURPLE, "width": 1, "fill": "url(#p)"}
    views = [View(s, x, 140, k) for x in (70, 500, 960)]
    bottom = views[0].at(0, L)[1]

    v = views[0]
    s.heading(v.left, 108, "No metal or conductive material: antennas")
    v.rear(plain=True)
    s.shapes.append(v.clip(BODY))
    top, bot = ZONE["top_band"].shape, ZONE["bottom_band"].shape
    (tl, tr, bl, br) = (ZONE[n].shape for n in ("top_corner_camera_side", "top_corner_far_side",
                        "bottom_corner_camera_side", "bottom_corner_far_side"))  # fmt: skip
    v.loop([(0, 0), (W, 0), (W, tr.y_max_mm), (tr.x_min_mm, tr.y_max_mm), (tr.x_min_mm, top.y_max_mm),
            (tl.x_max_mm, top.y_max_mm), (tl.x_max_mm, tl.y_max_mm), (0, tl.y_max_mm)], **red)  # fmt: skip
    v.loop([(0, L), (W, L), (W, br.y_min_mm), (br.x_min_mm, br.y_min_mm), (br.x_min_mm, bot.y_min_mm),
            (bl.x_max_mm, bot.y_min_mm), (bl.x_max_mm, bl.y_min_mm), (0, bl.y_min_mm)], **red)  # fmt: skip
    s.shapes.append("</g>")
    x1 = v.at(W, 0)[0]
    for y in (top.y_max_mm, tr.y_max_mm, br.y_min_mm, bot.y_min_mm):
        s.line([v.at(W - 5, y), (x1 + 14, v.at(0, y)[1])], width=0.7)
        s.put(x1 + 18, v.at(0, y)[1] + 4.5, f"{y:.2f}", ink=DIM, bold=True, anchor="start")
    for y in (tl.y_max_mm, bl.y_min_mm):
        s.line([v.at(5, y), (v.left - 10, v.at(0, y)[1])], width=0.7)
        s.put(v.left - 13, v.at(0, y)[1] + 4.5, f"{y:.2f}", ink=DIM, bold=True, anchor="end")
    for x in (14.00, 64.07):
        s.line([v.at(x, L - 4), (v.at(x, 0)[0], bottom + 14)], width=0.7)
        s.put(v.at(x, 0)[0], bottom + 30, f"{x:.2f}", ink=DIM, bold=True)
    s.put(v.left, bottom + 56, "Full depth, side walls included.", size=12, anchor="start")

    v = views[1]
    s.heading(v.left, 108, "No magnets or magnetisable metal")
    v.rear(plain=True)
    ring, inner, block, compass = (ZONE[n].shape for n in ("magsafe_surround", "magsafe_inner",
                                                           "camera_block", "compass"))  # fmt: skip
    y0, y1 = config.MAGSAFE_SURROUND_Y_MM
    r = ring.diameter_mm / 2
    s.shapes.append(v.clip(BODY))
    v.loop(_surround(), **purple)
    v.rect(block, **purple)
    s.shapes.append("</g>")
    v.circle(compass, **purple)
    v.circle(inner, RED, 1.6, "url(#r)")
    v.cross(ring.x_mm, ring.y_mm, 9)
    x1 = v.at(W, 0)[0]
    s.tag(v.at(compass.x_mm, compass.y_mm), (x1 + 12, v.at(0, 6)[1]), "Compass", "66.36, 9.88")
    s.tag(v.at(inner.x_mm + 18, inner.y_mm), (x1 + 12, v.at(0, 72)[1]), "Ø 57.50",
          "also no metal or other", ink=RED)  # fmt: skip
    s.put(x1 + 31, v.at(0, 72)[1] + 36, "conductive material", size=12, anchor="start", ink=DIM)
    for y, text in ((y0, "40.2 *"), (y1, "115.52")):
        s.line([v.at(W, y), (x1 + 12, v.at(0, y)[1])], width=0.7)
        s.put(x1 + 16, v.at(0, y)[1] + 4.5, text, ink=DIM, bold=True, anchor="start")
    s.tag(v.at(ring.x_mm + 20, ring.y_mm + math.sqrt(r * r - 400)), (x1 + 12, v.at(0, 140)[1]),
          "R 52.49", "centre 39.04, 80.42")  # fmt: skip
    s.tag(v.at(6, 36), (v.left - 14, v.at(0, 52)[1]), "", left=True)
    s.put(v.left - 18, v.at(0, 52)[1] + 4.5, "36.57 wide", ink=DIM, bold=True, anchor="end")
    for i, (text, ink) in enumerate((
        ("Purple: no magnets or magnetisable metal. MagSafe magnets are allowed,", INK),
        ("but only in the large area around the red circle.", INK),
        ("Camera block: full depth, side walls included. Compass: no depth given.", INK),
        ("* Read off, as are the compass circle's size and the patches' corner radii.", MUTED),
    )):  # fmt: skip
        s.put(v.left, bottom + 30 + i * 17, text, size=12, anchor="start", ink=ink)

    v = views[2]
    s.heading(v.left, 108, "No metal or conductive material: three patches")
    v.rear(plain=True)
    x1 = v.at(W, 0)[0]
    for i, radius in enumerate(config.PATCH_RADII_MM, start=1):
        p = ZONE[f"patch_{i}"].shape
        v.rect(p, radius, **red)
        cx, cy = (p.x_min_mm + p.x_max_mm) / 2, (p.y_min_mm + p.y_max_mm) / 2
        s.put(v.at(cx, 0)[0], v.at(0, cy)[1] + 5, str(i), bold=True, ink=RED, size=16,
              halo=6)  # fmt: skip
        y = v.at(0, 70)[1] + (i - 1) * 62
        s.put(v.at(9, 0)[0], y, f"{i}", bold=True, ink=RED, size=15)
        size = f"{p.x_max_mm - p.x_min_mm:.2f} × {p.y_max_mm - p.y_min_mm:.2f}"
        s.put(v.at(14, 0)[0], y, size, bold=True, ink=DIM, anchor="start")
        s.put(
            v.at(14, 0)[0], y + 17, f"centre {cx:.2f}, {cy:.2f}", size=12, ink=DIM, anchor="start"
        )
    s.put(v.left, bottom + 30, "Even, non-conductive thickness here (2.1 at most).", size=12,
          anchor="start")  # fmt: skip
    s.put(v.left, bottom + 47, "The 2.1 limit covers the whole rear.", size=12, anchor="start")
    return s.svg()


def _cones() -> str:
    s = Draft("iPhone 14 Plus: keep-out cones", "To scale. What a case or cradle must leave open in "
              "front of each camera and sensor. All sizes in millimetres.", 1330, 890)  # fmt: skip
    s.shapes.append(f"<defs>{_hatch('g', GOLD)}{_hatch('b', '#7c8798', 9)}</defs>")
    cones = {c.name: c for c in config.OPTICAL_KEEP_OUTS}
    lift, lens = PHONE.camera_plateau_height_mm, PHONE.camera_lens_height_mm

    def hatched(points: list[Point]) -> None:
        for fill in ("#ffffff", "url(#g)"):  # white first, so the phone does not show through
            s.line(points, GOLD, 1.5, fill=fill, close=True)

    def cone(at: Callable[[float, float], Point], base: float, angle: float, start: float,
             end: float) -> float:  # fmt: skip
        """A cone along *at*'s second axis. Returns the half-width at its far end."""
        far = base / 2 + abs(end - start) * math.tan(math.radians(angle / 2))
        hatched([at(-base / 2, start), at(-far, end), at(far, end), at(base / 2, start)])
        return far

    s.heading(60, 112, "Front, seen from the top edge", "Screen down, cameras up.")
    k, base = 3.6, 226  # the front glass
    for x0, name, title in ((60, "front_camera", "Front camera and sensors"),
                            (480, "receiver", "Earpiece and front microphone"),
                            (900, "ambient_light", "Ambient light sensor")):  # fmt: skip
        s.put(x0 + W * k / 2, 162, title, bold=True)
        at = lambda x, depth, x0=x0: (x0 + x * k, base - depth * k)  # noqa: E731
        _bump(s, lambda x, up, at=at: at(W - x, D + up))
        _end(s, at)
        edge = x0 + W * k
        if name == "receiver":
            zone, deep = config.RECEIVER_ZONE, 4
            a, b = zone.x_min_mm, zone.x_max_mm
            hatched([at(a, 0), at(a, -deep), at(b, -deep), at(b, 0)])
            s.across(at(a, 0)[0], at(b, 0)[0], base + 30, f"{b - a:.2f}", start=base + deep * k)
            s.put(x0 + W * k / 2, base + 56, "Straight out, no angle", bold=True, ink=DIM)
            continue
        c = cones[name]
        zone = config.FRONT_CAMERA_ZONE if name == "front_camera" else config.AMBIENT_LIGHT_ZONE
        mid = (zone.x_min_mm + zone.x_max_mm) / 2
        cone(lambda x, depth, at=at, mid=mid: at(mid + x, depth), c.base_mm, c.angle_deg, 0,
             -c.reach_mm)  # fmt: skip
        s.down(base, base + c.reach_mm * k, edge + 18, f"{c.reach_mm:.2f}", start=edge)
        s.put(at(mid, 0)[0], base + c.reach_mm * k + 20, f"{c.angle_deg:.2f}°", bold=True, ink=DIM)

    s.heading(60, 330, "Rear cameras and flash, cut through", "Front glass at the bottom. Every "
              "height is measured from it. The cones start inside the camera block, not at its "
              "outer glass.")  # fmt: skip
    k, ground, top = 11, 560, config.CONE_CUT_MM
    (c1, c2), flash = PHONE.cameras, PHONE.flash
    for left, name, title, spot, x0, x1 in (
        (130, "rear_camera_1", "Rear camera 1, ultra-wide", c1, -1, 24),
        (580, "rear_camera_2", "Rear camera 2, main", c2, 14, 41),
        (1030, "flash_inner", "Flash", flash, 20.5, 42),
    ):
        c = cones[name]
        at = lambda x, up, left=left, x0=x0: (left + (x - x0) * k, ground - up * k)  # noqa: E731
        right = at(x1, 0)[0]
        # The phone, cut off at both sides of the window.
        s.clips += 1
        s.shapes.append(f'<clipPath id="cut{s.clips}"><rect x="{left}" y="{ground - 15 * k}" '
                        f'width="{right - left:g}" height="{15 * k + 2}"/></clipPath>'
                        f'<g clip-path="url(#cut{s.clips})">')  # fmt: skip
        lenses = () if spot is flash else (spot,)
        _bump(s, lambda x, up, at=at: at(x, D + up), lenses, "url(#b)", "url(#b)")
        _end(s, at, "url(#b)")
        s.shapes.append("</g>")
        axis = lambda x, up, at=at, spot=spot: at(spot.x_mm + x, up)  # noqa: E731
        ends = [(c.base_depth_mm, 30)]
        if spot is flash:
            outer = cones["flash_outer"]
            knee = c.base_depth_mm + c.reach_mm
            ends.append((outer.base_depth_mm, 74))
            half = cone(axis, c.base_mm, c.angle_deg, c.base_depth_mm, knee)
            cone(axis, half * 2, outer.angle_deg, knee, top)
            x, y = axis(0, top)
            s.put(x, y - 28, f"Outer {outer.angle_deg:.2f}°", bold=True, ink=DIM)
            s.put(x, y - 11, f"Inner {c.angle_deg:.2f}°, up to {knee:.2f}", bold=True, ink=DIM)
        else:
            cone(axis, c.base_mm, c.angle_deg, c.base_depth_mm, top)
            x, y = axis(0, top)
            s.put(x, y - 11, f"{c.angle_deg:.2f}°", bold=True, ink=DIM)
        for height, out in ends:
            edge = axis(-(c.base_mm if height == c.base_depth_mm else half * 2) / 2, height)[0]
            y = ground - height * k
            s.line([(edge, y), (left - out - 5, y)], width=0.7)
            s.down(y, ground, left - out, f"{height:.2f}")
        s.line([(left - max(o for _, o in ends) - 5, ground), (left, ground)], width=0.7)
        marks = [(0, "front glass"), (D, "rear glass"), (D + lift, "plateau")]
        marks += [(D + lens, "camera glass")] if lenses else []
        for height, what in marks:
            y = ground - height * k
            end = {0: x1, D: x1}.get(height, spot.x_mm + spot.diameter_mm / 2 if height > D + lift
                                     else min(x1, _i.x_max_mm))  # fmt: skip
            s.line([(at(end, 0)[0] + 3, y), (right + 8, y)], MUTED, 0.7, "3 3")
            text = f"{height:.2f} {what}" if lenses == (c1,) else f"{height:.2f}"
            s.put(right + 12, y + 4, text, size=12, anchor="start", ink=MUTED)
        s.put((left + right) / 2, ground + 24, title, bold=True)

    s.heading(60, 640, "Three patches on the rear", "Seen from the volume-button side, top edge on "
              "the left. The rear glass faces down, into the cone.")  # fmt: skip
    k, rear = 4.6, 730
    for left, i in ((60, 1), (480, 2), (900, 3)):
        at = lambda y, up, left=left: (left + y * k, rear + up * k)  # noqa: E731
        _bump(s, at)
        end = [*((a, d - D / 2) for a, d in WALL[::-1]), *((a, -d - D / 2) for a, d in WALL)]
        cut = [(75.0, -D), (75.0, 0.0)]
        s.line([at(*p) for p in (*end, *cut)], "none", 0, fill=METAL, close=True)
        s.line([at(*p) for p in (cut[1], *end, cut[0])], INK, 1.8)
        for a, b in BAND_Y[:1]:
            s.line([at(a, -D + 0.6), at(b, -D + 0.6), at(b, -0.6), at(a, -0.6)], INK, 0.6,
                   fill="#aab3c0", close=True)  # fmt: skip
        for f, wide in zip(PHONE.edge_features, PHONE.edge_feature_width_mm, strict=True):
            if f.x_mm and f.y_mm < 70:
                (x, y), w, h = at(f.y_mm - f.length_mm / 2, -(D + wide) / 2), f.length_mm, wide
                s.shapes.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w * k:.2f}" '
                                f'height="{h * k:.2f}" rx="{h * k / 2:.2f}" fill="#eef1f6" '
                                f'stroke="{INK}" stroke-width="1.2"/>')  # fmt: skip
        zone, c = ZONE[f"patch_{i}"].shape, cones[f"patch_{i}"]
        mid, deep = (zone.y_min_mm + zone.y_max_mm) / 2, 6
        cone(lambda y, up, at=at, mid=mid: at(mid + y, up), c.base_mm, c.angle_deg, 0, deep)
        x, y = at(mid, deep)
        s.put(x, y + 20, f"Patch {i}: {c.angle_deg:.2f}°", bold=True, ink=DIM)
        s.put(left, y + 37, f"{c.base_mm:.2f} long at the glass, centred {mid:.2f} from the top edge",
              size=12, anchor="start", ink=DIM)  # fmt: skip
    s.put(60, 846, "Apple gives no length for the rear cones or the earpiece zone. Cone widths where the "
          "rear cameras start are read off.", size=12, anchor="start", ink=MUTED)  # fmt: skip
    s.put(60, 864, "The camera block's slope and lens edges are simplified.", size=12, anchor="start",
          ink=MUTED)  # fmt: skip
    return s.svg()


def _overview() -> str:
    s = Draft("iPhone 14 Plus: overview", "Seen from the rear and one side. Not for measuring.",
              1240, 760)  # fmt: skip
    turn, tilt, k = math.radians(-52), math.radians(38), 5.2

    def at(x: float, y: float, up: float) -> Point:
        a = (x - W / 2) * math.cos(turn) - (y - L / 2) * math.sin(turn)
        b = (x - W / 2) * math.sin(turn) + (y - L / 2) * math.cos(turn)
        return (610 + a * k, 420 + b * math.sin(tilt) * k - up * math.cos(tilt) * k)

    def slab(loop: list[Point], low: float, high: float, side: str, face: str,
             upper: list[Point] | None = None) -> None:  # fmt: skip
        """A plate between two heights: its wall as strips, then its top."""
        top = upper or loop
        for i, a in enumerate(loop):
            j = (i + 1) % len(loop)
            quad = [at(*a, low), at(*loop[j], low), at(*top[j], high), at(*top[i], high)]
            s.line(quad, side, 1.4, fill=side, close=True)
        for i, a in enumerate(loop):
            j = (i + 1) % len(loop)
            (ax, ay), (bx, by) = at(*a, low), at(*loop[j], low)
            if bx < ax:  # this part of the wall faces the viewer, so it goes on top of the rest
                quad = [(ax, ay), (bx, by), at(*top[j], high), at(*top[i], high)]
                s.line(quad, side, 1.4, fill=side, close=True)
        # Its foot goes over every strip, so that no strip can break the line.
        foot, head = [at(*a, low) for a in loop], [at(*a, high) for a in top]
        if upper is None:  # an upright wall hides its far side: only the near edge and both ends
            first = foot.index(max(foot))
            foot, head = foot[first:] + foot[:first], head[first:] + head[:first]
            last = foot.index(min(foot))
            foot = [head[0], *foot[: last + 1], head[last]]
        s.line(foot, INK, 1.4, close=upper is not None, more=' stroke-linejoin="round"')
        s.line([at(*a, high) for a in top], INK, 1.4, fill=face, close=True)

    slab(BODY, 0.6, D - 0.6, "#b9c1cd", METAL)
    slab(BODY, D - 0.6, D, "#c6cdd7", "#f3f6fa", inset(BODY, 1.05))
    # Antenna bands and buttons, on whichever long wall faces the viewer.
    wall = W if at(W, 0, 0)[1] > at(0, 0, 0)[1] else 0
    for a, b in BAND_Y:
        s.line([at(wall, a, 0.6), at(wall, b, 0.6), at(wall, b, D - 0.6), at(wall, a, D - 0.6)],
               "#5b6472", 0.7, fill="#8e98a7", close=True)  # fmt: skip
    seen = [f for f in PHONE.edge_features if (f.x_mm > 0) == (wall > 0)]
    for f in seen:
        wide = PHONE.edge_feature_width_mm[PHONE.edge_features.index(f)]
        a0, a1, r = f.y_mm - f.length_mm / 2, f.y_mm + f.length_mm / 2, wide / 2
        ends = [(a1 - r, -90, 90), (a0 + r, 90, 270)]
        loop = [(c + r * math.cos(math.radians(t)), D / 2 + r * math.sin(math.radians(t)))
                for c, t0, t1 in ends for t in range(t0, t1 + 1, 15)]  # fmt: skip
        s.line([at(f.x_mm, y, h) for y, h in loop], INK, 1.2, fill="#eef1f6", close=True)
    lift, lens = PHONE.camera_plateau_height_mm, PHONE.camera_lens_height_mm
    slab(PLATEAU, D, D + lift, "#dfe4eb", GLASS, PLATEAU_TOP)

    def ring(c: Circle, part: float = 1) -> list[Point]:
        r = c.diameter_mm / 2 * part
        return [(c.x_mm + r * math.cos(t * math.tau / 60), c.y_mm + r * math.sin(t * math.tau / 60))
                for t in range(60)]  # fmt: skip

    for c in PHONE.cameras:
        slab(ring(c), D + lift, D + lens, "#8b95a5", METAL)
        s.line([at(*p, D + lens) for p in ring(c, 0.8)], INK, 1, fill=DARK, close=True)
        s.line([at(*p, D + lens) for p in ring(c, 0.36)], "#6b7687", 1, fill="#4a5568", close=True)
    s.line([at(*p, D + lift) for p in ring(PHONE.flash)], INK, 1.1, fill="#fff3cf", close=True)
    s.line([at(*p, D + lift) for p in ring(PHONE.rear_mic)], INK, 1, fill=DARK, close=True)
    names = {"ring_silent_switch": "Ring/silent switch", "volume_up": "Volume up",
             "volume_down": "Volume down", "sim_tray": "SIM tray", "side_button": "Side button"}  # fmt: skip
    for i, f in enumerate(seen):
        x, y = at(f.x_mm, f.y_mm, D / 2)
        s.tag((x, y), (x + 30, y + 110 - 12 * i), names[f.name])
    c1, c2 = PHONE.cameras
    for spot, up, to, text, left in (
        ((c1.x_mm, c1.y_mm), D + lens, (250, 200), "Ultra-wide camera", True),
        ((c2.x_mm, c2.y_mm), D + lens, (520, 170), "Main camera", False),
        ((PHONE.flash.x_mm, PHONE.flash.y_mm), D + lift, (430, 130), "Flash", False),
        ((PHONE.rear_mic.x_mm, PHONE.rear_mic.y_mm), D + lift, (230, 640), "Rear microphone", True),
        ((60, 100), D, (930, 190), "Rear glass", False),
    ):
        s.tag(at(*spot, up), to, text, left=left)
    s.put(60, 700, f"{W} × {L} × {D:.2f} mm", size=18, anchor="start", bold=True, ink=DIM)
    s.put(60, 724, "203 g (Apple's product page, not on the drawing)", anchor="start", ink=MUTED)
    for i, text in enumerate((
        "Whole surface: no metal may touch it. Metal in a case: relative permeability 1.05 at most.",
        "Rear only: no magnets except MagSafe's. A case back may be 2.1 mm thick at most.",
        "Apple's notes 1, 5, 7 and 8, in our words. Grey bands: antenna gaps.",
    )):  # fmt: skip
        s.put(1210, 700 + i * 18, text, size=12, anchor="end", ink=MUTED if i == 2 else INK)
    return s.svg()


# --------------------------------------------------------------------------- #
# The table
# --------------------------------------------------------------------------- #


#: What sets a row's tolerance: one size, several in the order shown, ready text, or nothing.
Sizes = float | tuple[float, ...] | str | None
Row = tuple[str, str, Sizes, str]


def _tolerance(sizes: Sizes) -> str:
    """The tolerance cell of a row. Several sizes with the same tolerance share one figure."""
    if sizes is None or isinstance(sizes, str):
        return sizes or "—"
    each = [f"±{tolerance_mm(v):.2f}" for v in (sizes if isinstance(sizes, tuple) else (sizes,))]
    return each[0] if len(set(each)) == 1 else " / ".join(each)


def _zone_rows() -> list[Row]:
    """The keep-out zones on the rear, each with what it forbids."""
    rows: list[Row] = []
    for z in KEEP_OUTS:
        c, name = z.shape, z.name.replace("_", " ").capitalize().replace("Magsafe", "MagSafe")
        bans = ("no metal, other conductive material or magnetic material" if len(z.forbids) == 2
                else "no metal or other conductive material" if Material.METAL in z.forbids
                else "no magnetic or magnetisable material")  # fmt: skip
        where = "2, rear views"
        if z.name == "magsafe_surround":
            y0, y1 = config.MAGSAFE_SURROUND_Y_MM
            r = c.diameter_mm / 2
            bans += ", except MagSafe magnets"
            size = (f"flat top at y ≈ {y0:.1f}, full width (x 0.00–{W}) down to y {y1:.2f}, then "
                    f"closed by an arc of R {r:.2f} around {c.x_mm:.2f}, {c.y_mm:.2f} "
                    f"(lowest point y {c.y_mm + r:.2f})")  # fmt: skip
            tolerance = f"y {_tolerance(y1)}, R {_tolerance(r)}"
            where += " (top read off)"
        elif isinstance(c, Circle):
            size = f"Ø {c.diameter_mm:.2f} at {c.x_mm:.2f}, {c.y_mm:.2f}"
            tolerance = f"centre {_tolerance((c.x_mm, c.y_mm))}"
            if z.name == "compass":
                size = size.replace("Ø 6.40", "Ø ≈ 6.4")
                where += " (Ø read off)"
            else:
                tolerance = f"Ø {_tolerance(c.diameter_mm)}, {tolerance}"
        elif "patch" in z.name:
            wide, high = c.x_max_mm - c.x_min_mm, c.y_max_mm - c.y_min_mm
            x, y = (c.x_min_mm + c.x_max_mm) / 2, (c.y_min_mm + c.y_max_mm) / 2
            n = 3 if z.name == "patch_3" else 2  # its edges fall on half hundredths
            size = (f"{wide:.2f} × {high:.2f}, centre {x:.2f}, {y:.2f} (x {c.x_min_mm:.{n}f}–"
                    f"{c.x_max_mm:.{n}f}, y {c.y_min_mm:.{n}f}–{c.y_max_mm:.{n}f})")  # fmt: skip
            tolerance = f"size {_tolerance((wide, high))}, centre {_tolerance((x, y))}"
            where = "3, detail K (edges worked out)"
        else:
            size = f"x {c.x_min_mm:.2f}–{c.x_max_mm:.2f}, y {c.y_min_mm:.2f}–{c.y_max_mm:.2f}"
            x, y = (tuple(v for v in pair if v) for pair in ((c.x_min_mm, c.x_max_mm),
                                                             (c.y_min_mm, c.y_max_mm)))  # fmt: skip
            tolerance = f"x {_tolerance(x)}, y {_tolerance(y)}"
            if z.name == "camera_block":
                size = size.replace("–40.20", " to ≈ 40.2")
                tolerance = f"x {_tolerance(x)}"
                where += " (lower edge read off)"
        if z.name in config.FULL_DEPTH_ZONES:
            size += "; full product volume including side walls"
        rows.append((f"{name}: {bans}", size, tolerance, where))
    s0, s1 = config.SIDE_WALL_KEEPOUT_Y_MM
    wide = config.SIDE_WALL_KEEPOUT_WIDTH_MM
    mid, half = (s0 + s1) / 2, (s1 - s0) / 2
    rows.append(("Side wall, side-button side: no metal or other conductive material",
                 f"{half * 2:.2f} × {wide:.2f}, centred at y {mid:.2f} (y {s0:.2f}–{s1:.2f}) and at "
                 "mid-depth",
                 f"half-length {_tolerance(half)}, width {_tolerance(wide)}, centre {_tolerance(mid)}",
                 "2, side view"))  # fmt: skip
    return rows


def _rows() -> dict[str, list[Row]]:
    """Section → (what, value as text, the sizes that set its tolerance, where it is printed)."""
    p, f = PHONE, {e.name: e for e in PHONE.edge_features}
    out = dict(zip((e.name for e in p.edge_features), p.edge_feature_out_mm, strict=True))
    wide = dict(zip((e.name for e in p.edge_features), p.edge_feature_width_mm, strict=True))
    one = lambda what, v, where: (what, f"{v:.2f}", v, where)  # noqa: E731
    pair = lambda what, a, b, where: (what, f"{a:.2f} × {b:.2f}", (a, b), where)  # noqa: E731
    (c1, c2), lit = p.cameras, p.display_mm
    half = p.bottom_port_diameter_mm / 2

    def button(name: str, title: str) -> list[Row]:
        e, sheet = f[name], "1, side views"
        rows = [one(f"{title}: centre from the top", e.y_mm, sheet),
                (f"{title}: length × width", f"{e.length_mm:.2f} × {wide[name]:.2f}",
                 f"{_tolerance(e.length_mm / 2)} per half-length / {_tolerance(wide[name])}",
                 f"{sheet} (half-length {e.length_mm / 2:.2f})")]  # fmt: skip
        return [*rows, one(f"{title}: stands out", out[name], "1, front")] if out[name] else rows

    def edges(what: str, a: float, b: float, note: str) -> Row:
        return what, f"{a:.2f} to {b:.2f} ({b - a:.2f} {note})", (a, b), "1, detail A"

    titles = {"front_camera": "Front camera and sensors", "ambient_light": "Ambient light sensor",
              "rear_camera_1": "Rear camera 1, ultra-wide", "rear_camera_2": "Rear camera 2, main",
              "flash_inner": "Flash, inner", "flash_outer": "Flash, outer"}  # fmt: skip
    cones = []
    for c in config.OPTICAL_KEEP_OUTS:
        name = titles.get(c.name, c.name.replace("_", " ").capitalize())
        value, tolerance = f"{c.angle_deg:.2f}°", "±0.50°"
        if "patch" not in c.name:
            size = c.base_depth_mm or c.reach_mm
            tolerance += f" / {_tolerance(size)}"
            value += (f", takes over from the inner cone at {size:.2f} from the front glass"
                      if c.name == "flash_outer" else
                      f", starts {size:.2f} from the front glass" if c.base_depth_mm else
                      f", {size:.2f} deep")  # fmt: skip
        cones.append((name, value, tolerance, "3" if "patch" in c.name else "2"))
    return {
        "Body": [
            one("Width", W, "1, front"), one("Length", L, "1, front"),
            one("Thickness, without cameras", D, "1, side views"),
            pair("Glass", *p.glass_mm, "1, front"), pair("Lit screen area", *lit, "1, front"),
            one("Edge to lit area, all round", p.bezel_mm, "1, front"),
            one("Front: edge to flat glass, all round", p.flat_from_edge_mm, "1, front"),
            ("Notch", "{:.2f} × {:.2f}, measured from the top of the lit area (y {:.2f}–{:.2f} from the "
             "top edge)".format(*p.display_cutout_mm, p.bezel_mm, p.bezel_mm + p.display_cutout_mm[1]),
             p.display_cutout_mm, "1, front"),
            ("Notch radii: top, bottom", " and ".join(f"{r:.2f}" for r in p.display_cutout_radii_mm),
             p.display_cutout_radii_mm, "1, front"),
            pair("Earpiece / receiver and front microphone: slot", *p.receiver_mm[:2], "1, detail D"),
            one("The same slot: centre from the top", p.receiver_mm[2], "1, detail D"),
        ],
        "Cameras": [
            ("Ultra-wide camera: centre", f"{c1.x_mm:.2f}, {c1.y_mm:.2f}", c1.x_mm, "1, detail A"),
            ("Main camera: centre", f"{c2.x_mm:.2f}, {c2.y_mm:.2f}", c2.x_mm, "1, detail A"),
            one("Both cameras: diameter", c1.diameter_mm, "1, detail A"),
            ("Flash: centre", f"{p.flash.x_mm:.2f}, {p.flash.y_mm:.2f}", (p.flash.x_mm, p.flash.y_mm), "1, detail A"),
            one("Flash: diameter", p.flash.diameter_mm, "1, detail A"),
            ("Rear microphone: centre", f"{p.rear_mic.x_mm:.2f}, {p.rear_mic.y_mm:.2f}",
             p.rear_mic.y_mm, "1, detail A"),
            one("Rear microphone: diameter", p.rear_mic.diameter_mm, "1, detail A"),
            edges("Plateau: outer edge, both ways", _o.x_min_mm, _o.x_max_mm, "each way"),
            edges("Plateau: inner edge, both ways", _i.x_min_mm, _i.x_max_mm,
                  "each way; the sloped edge is 2.60 on all four sides"),
            one("Rear glass to plateau", p.camera_plateau_height_mm, "1, side views"),
            one("Rear glass to camera glass", p.camera_lens_height_mm, "1, side views"),
        ],
        "Buttons and SIM tray": [
            *button("ring_silent_switch", "Ring/silent switch"), *button("volume_up", "Volume up"),
            *button("volume_down", "Volume down"), *button("side_button", "Side button"),
            *button("sim_tray", "SIM tray"),
            one("All: centre from the front or rear face", D / 2, "1, side views"),
        ],
        "Bottom edge": [
            ("Lightning opening", "34.81 to 43.26 (8.45 wide)", 43.26, "1, bottom view"),
            one("Lightning opening: height", p.lightning_height_mm, "1, detail C"),
            pair("Plug keep-out", *p.lightning_keepout_mm[:2], "1, detail C"),
            one("Plug keep-out: radius", p.lightning_keepout_radius_mm, "1, detail C"),
            ("Plug keep-out: outward", f"{p.lightning_keepout_mm[2]:.1f}", p.lightning_keepout_mm[2],
             "1, detail C"),
            ("Row of 4 holes, outer edges (the second hole is bottom microphone 1)", "20.16 to 28.46",
             (20.16, 28.46), "1, bottom view"),
            ("Row of 6 holes, outer edges (the first five are the loudspeaker, the last is bottom "
             "microphone 2)", "49.62 to 62.42", (49.62, 62.42), "1, bottom view"),
            one("Holes: diameter, 10 of them", half * 2, "1, bottom view"),
            ("Screws: centres", "32.64 and 45.43", 45.43, "1, bottom view"),
            one("Screws: diameter", p.bottom_screw_diameter_mm, "1, bottom view"),
            one("Holes, screws and Lightning opening: centre line across the depth", D / 2,
                "1, bottom view and detail C"),
            one("Lightning opening: centre line across the width; the screws sit evenly about it",
                39.04, "1, detail C"),
        ],
        "Keep-out zones on the rear": _zone_rows(),
        "Keep-outs on the front": [
            ("Front camera and sensors", "25.36 × 5.70, end radius 2.85, centre 5.32 from the top",
             f"length {_tolerance(25.36)}, radius {_tolerance(2.85)}, centre {_tolerance(5.32)}",
             "2, detail E"),
            ("Ambient light sensor", "12.49 × 6.68, right edge at x 52.43, top at y 6.94 "
             "(x 39.94–52.43, y 6.94–13.62)", f"width {_tolerance(12.49)}, height and top "
             f"{_tolerance(6.68)}, right edge {_tolerance(52.43)}", "2, detail E"),
            ("Earpiece / receiver and front microphone, straight out", "11.70 × 1.38, from y 1.05",
             f"width {_tolerance(11.70)}, height and top {_tolerance(1.38)}", "2, detail E"),
        ],
        "Keep-out cones": cones,
    }  # fmt: skip


FILES = (
    ("overview", "Overview"), ("front", "Front, notch and front sensors"),
    ("rear", "Rear and cameras"), ("edges", "Long edges and buttons"),
    ("bottom", "Bottom edge and Lightning port"), ("profiles", "Corner and edge shape"),
    ("zones", "Keep-out zones on the rear"), ("cones", "Keep-out cones"),
)  # fmt: skip


def _notes() -> dict[str, tuple[str, ...]]:
    """Section → what the reader has to know beside its rows."""
    p = PHONE
    plateau, lens = D + p.camera_plateau_height_mm, D + p.camera_lens_height_mm
    cones = {c.name: c.base_depth_mm for c in config.OPTICAL_KEEP_OUTS}
    inside = [cones[n] for n in ("rear_camera_1", "rear_camera_2", "flash_inner")]
    return {
        "Body": (
            f"The {p.flat_from_edge_mm} is for the front only. The glass itself starts {GLASS_IN:.2f} "
            f"in, worked out as ({W} − {p.glass_mm[0]}) / 2. The last "
            f"{p.flat_from_edge_mm - GLASS_IN:.2f} must be the rounded edge of the glass.",
        ),
        "Buttons and SIM tray": (
            "Apple prints half of each length, measured from the middle, so each half has its own "
            "tolerance. The full lengths here are twice that.",
        ),
        "Keep-out zones on the rear": (
            "Conductive material includes carbon fibre, graphite and conductive (ESD) foam. "
            "Magnetisable material includes plain steel screws, magnetised or not.",
            "Apple gives no depth for the compass zone. Treat it as the full depth, to be safe.",
            "Over the three patches and the side wall, even non-conductive material must have the "
            "same thickness everywhere.",
            "Apple does not say what sits behind the side-wall window. Our reading: a mmWave antenna.",
        ),
        "Keep-out cones": (
            "The rear cones start **inside** the camera block, not at its outer glass: "
            + ", ".join(f"{v:.2f}" for v in inside) + " are only "
            + ", ".join(f"{v - D:.2f}" for v in inside) + f" above the {D:.2f} rear glass. The "
            f"plateau is at {plateau:.2f} and the camera glass at {lens:.2f}.",
            f"The flash cone widens at {cones['flash_outer']:.2f}, which is "
            f"{cones['flash_outer'] - plateau:.2f} above the plateau.",
            "The patch cones start at the rear glass.",
        ),
    }  # fmt: skip


GENERAL_TOLERANCES = (
    ("under 2", "±0.05"), ("2 to 10", "±0.08"), ("10 to 50", "±0.10"), ("50 to 100", "±0.20"),
    ("100 to 200", "±0.30"), ("over 200", "±0.40"), ("angles", "±0.50°"),
)  # fmt: skip

#: Apple's rules for cases, in our words: the rule, what it applies to, and what it means here.
CASE_RULES = (
    ("No metal may touch the phone", "everywhere", "Only foam and tape touch it."),
    ("Leave ports open", "Lightning, microphones, speaker, earpiece", "No bumper covers them."),
    ("Leave cameras and flash open", "front and rear", "The camera pocket stays open."),
    ("Leave the front sensors open", "notch", "The phone lies screen-up."),
    ("Metal in a case must be almost non-magnetic: relative permeability 1.05 at most "
     "(ASTM A342/A342M-14)", "everywhere", "Fasteners are nylon or brass."),
    ("Do not touch the glass", "cover glass", "Our pads and sensors do touch the **rear** glass. "
     "The rule is written for cases, and the note points at the front."),
    ("No magnets on the rear except MagSafe's", "rear", "The rig has none near the phone."),
    ("A case back may be 2.1 mm thick at most, so that everything keeps working",
     "rear, and the three patches again", "Apple gives no detail. Our reading: it protects wireless "
     "charging, NFC and radio through the back. The rig needs none of them while recording."),
    ("Even thickness of non-conductive material", "side-wall window and the three patches",
     "No pad, bumper or wall notch lies over them."),
)  # fmt: skip


def phone_data() -> str:
    """The same tables as JSON, for the phone tour of the web page."""
    plain = lambda text: text.replace("**", "")  # noqa: E731
    e = PHONE.taptic_engine
    wide, long = e.x_max_mm - e.x_min_mm, e.y_max_mm - e.y_min_mm
    middle = (e.x_min_mm + e.x_max_mm) / 2, (e.y_min_mm + e.y_max_mm) / 2
    photo = "repair photo (read off)"
    sections = {
        section: [
            {"what": what, "value": value, "tolerance": _tolerance(size), "sheet": where}
            for what, value, size, where in rows
        ]
        for section, rows in _rows().items()
    }
    sections["Taptic Engine"] = [
        {"what": what, "value": value, "tolerance": tolerance, "sheet": where}
        for what, value, tolerance, where in (
            ("Size", f"{wide:.1f} × {long:.1f}", "±2", photo),
            ("Centre", f"{middle[0]:.1f}, {middle[1]:.1f}", "±2", photo),
            ("Centre above the bottom edge", f"{L - middle[1]:.1f}", "±2", photo),
        )
    ]
    data = {
        "sections": sections,
        "notes": {section: [plain(note) for note in each] for section, each in _notes().items()},
        "corner": PHONE.corner_profile_mm,
        "wall": PHONE.edge_profile_mm,
        "general": GENERAL_TOLERANCES,
        "rules": [
            {"rule": rule, "applies": applies, "means": plain(means)}
            for rule, applies, means in CASE_RULES
        ],
    }
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def spec_table() -> str:
    """The whole specification as one Markdown page."""
    wall, notes = PHONE.edge_profile_mm[-1][0], _notes()
    lines = [
        "# iPhone 14 Plus: sizes and keep-out zones",
        "",
        "<!-- Generated by scripts/export_site_data.py. Do not edit by hand. -->",
        "",
        "Our own table and drawings, made from the numbers in `src/amh5/config.py`. The numbers were",
        "read from [Apple's dimensional drawing](https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-14-plus.pdf)",
        "of 21/09/2022, sheets 1 to 3. Apple's own artwork is not in this repo.",
        "",
        "- All sizes are in millimetres.",
        "- On the rear, x is measured from the camera side and y from the top edge. On the front and the",
        "  bottom edge, x is measured from the volume-button side.",
        "- **Read off** means Apple prints no figure, so the value was measured from the drawing. Apple",
        "  says not to scale the drawing, so treat those as approximate.",
        "- Apple only says rear camera 1 and 2. Which is which is worked out from their cones: 129.61° suits",
        "  the ultra-wide camera and 80.25° the main one.",
        "- The ambient light zone is the hatched rectangle of detail E, which Apple does not name. Its place",
        "  matches the light sensor's cone.",
        "- The Taptic Engine is on neither drawing. Its place is an estimate from a repair photo, ±2 mm.",
        "",
        "## Drawings",
        "",
    ]
    for name, title in FILES:
        lines += [f"### {title}", "", f"![{title}](../schematics/iphone-{name}.svg)", ""]
    lines += ["## Sizes", ""]
    for section, rows in _rows().items():
        lines += [f"### {section}", "", "| What | Size | Tolerance | Apple's sheet |",
                  "| --- | --- | --- | --- |"]  # fmt: skip
        for what, value, size, where in rows:
            lines.append(f"| {what} | {value} | {_tolerance(size)} | {where} |")
        lines += ["", *(f"- {note}" for note in notes.get(section, ())), ""]
        if section not in notes:
            lines.pop()
    lines += [
        "### Corner shape, all four corners", "", "Sheet 1, detail D.", "",
        "| In from the side | In from the end |", "| --- | --- |",
        *(f"| {a:.2f} | {b:.2f} |" for a, b in PHONE.corner_profile_mm), "",
        "### Side wall shape", "", "Sheet 1, detail B. The other half is a mirror image.", "",
        f"These points are the housing, which spans ±{wall} ({wall * 2:.2f}). The front and rear glass "
        f"stand {D / 2 - wall:.2f} further out on each side, which makes the full {D:.2f}.", "",
        "| From mid-depth | In from the side |", "| --- | --- |",
        *(f"| {a:.2f} | {b:.2f} |" for a, b in PHONE.edge_profile_mm), "",
        "### General tolerances", "",
        "| Size | Tolerance |", "| --- | --- |",
        *(f"| {size} | {tolerance} |" for size, tolerance in GENERAL_TOLERANCES), "",
        "## Apple's rules for cases, in our words", "",
        "| Rule | Applies to | What it means for the cradle |", "| --- | --- | --- |",
        *(f"| {rule} | {applies} | {means} |" for rule, applies, means in CASE_RULES),
        "",
    ]  # fmt: skip
    return "\n".join(lines)


def reference_files() -> dict[str, str]:
    """File name to exact content of every drawing."""
    makers = (_overview, _front, _rear, _edges, _bottom, _profiles, _zones, _cones)
    return {f"iphone-{name}.svg": make() for (name, _), make in zip(FILES, makers, strict=True)}


# --------------------------------------------------------------------------- #
# Audio boxes
#
# Our own reference for the three boxes: dimensioned drawings and a table, from AUDIO_BOXES. Places
# are measured on the maker's undimensioned drawings; none of that artwork is in this repo.
# --------------------------------------------------------------------------- #

AUDIO_SPEC_PATH = PROJECT_ROOT / "hardware" / "reference" / "AUDIO_BOXES.md"
#: What each item is, by its name without the channel number.
AUDIO_ITEMS = {
    "input": "Input, XLR and 6.35 mm in one", "line_inst": "LINE / INST button",
    "pad": "PAD button", "gain": "GAIN knob", "clip": "CLIP light", "signal": "SIG light",
    "monitor": "DIRECT MONITOR button", "output": "OUTPUT knob", "power": "Power light",
    "phantom_light": "+48 V light", "phones_knob": "PHONES knob", "phones": "Phones, 6.35 mm",
    "usb": "USB, type B", "phantom": "+48 V switch", "lock": "Lock slot", "screw": "Screw",
    "mono": "STEREO / MONO button", "midi_in_light": "MIDI IN light",
    "midi_out_light": "MIDI OUT light", "mix": "MIX knob", "main_out": "MAIN OUT knob",
    "power_in": "DC IN", "midi_out": "MIDI OUT, 5-pin DIN", "midi_in": "MIDI IN, 5-pin DIN",
    "play": "Playback output, 6.35 mm", "play_rca": "Playback output, RCA",
    "main_l": "MAIN OUT left, 6.35 mm", "main_r": "MAIN OUT right, 6.35 mm",
    "main_l_xlr": "MAIN OUT left, XLR", "main_r_xlr": "MAIN OUT right, XLR",
    "insert": "Insert, 6.35 mm", "input_l": "INPUT left, RCA", "input_r": "INPUT right, RCA",
    "output_l": "OUTPUT left, RCA", "output_r": "OUTPUT right, RCA",
    "optical": "Optical output, Toslink", "volume": "Volume wheel",
}  # fmt: skip
#: Names that mean something else on one face of one box.
AUDIO_ITEMS_HERE = {
    ("umc202hd", "rear", "output"): "Line output, 6.35 mm",
    ("umc404hd", "front", "monitor"): "MONITOR A / B button",
    ("uca222", "rear", "monitor"): "MONITOR switch, off or on",
    ("uca222", "front", "phones"): "Phones, 3.5 mm",
    ("uca222", "left", "usb"): "USB cable, fixed",
}
AUDIO_FACES = {
    "umc202hd": ("front", "rear"),
    "umc404hd": ("front", "rear"),
    "uca222": ("top", "rear", "front"),
}


def _stem(name: str) -> str:
    return "".join(c for c in name if not c.isdigit())


def _item_name(key: str, face: str, item: config.PanelItem) -> str:
    stem = _stem(item.name)
    return AUDIO_ITEMS_HERE.get((key, face, stem), AUDIO_ITEMS[stem])


def _item_size(item: config.PanelItem) -> str:
    wide, high = item.wide_mm, item.high_mm
    return f"{wide:g} × {high:g}" if high else f"Ø {wide:g}"


def _spread(places: list[float], gap: float) -> list[float]:
    """Move labels apart until neighbours are *gap* or more from each other, about their middle."""
    groups = [[p, 1] for p in places]
    i = 0
    while i < len(groups) - 1:
        (a, n), (b, m) = groups[i], groups[i + 1]
        if b - a < gap * (n + m) / 2:
            groups[i : i + 2] = [[(a * n + b * m) / (n + m), n + m]]
            i = max(i - 1, 0)
        else:
            i += 1
    return [c + (j - (n - 1) / 2) * gap for c, n in groups for j in range(n)]


def _audio_item(s: Draft, item: config.PanelItem, x: float, y: float, k: float) -> None:
    """One item on a face, in our own plain style."""
    w, h = (a * k for a in item.size_mm)

    def disc(r: float, fill: str, cx: float = 0, cy: float = 0) -> None:
        s.shapes.append(
            f'<circle cx="{x + cx * k:.2f}" cy="{y + cy * k:.2f}" r="{r:.2f}" fill="{fill}" '
            f'stroke="{INK}" stroke-width="1"/>'
        )

    def plate(wide: float, high: float, fill: str, r: float = 1.5, dash: str = "") -> None:
        dashes = f' stroke-dasharray="{dash}"' if dash else ""
        s.shapes.append(
            f'<rect x="{x - wide / 2:.2f}" y="{y - high / 2:.2f}" width="{wide:.2f}" '
            f'height="{high:.2f}" rx="{r:g}" fill="{fill}" stroke="{INK}" stroke-width="1"{dashes}/>'
        )

    kind = item.kind
    if kind == "combo":
        for side in (-1, 1):
            disc(4.2 * k, METAL, side * 10.1, side * 11.6)
            disc(1.8 * k, "#ffffff", side * 10.1, side * 11.6)
        disc(w / 2 + 0.9 * k, METAL)
        disc(w / 2, DARK)
        disc(w / 2 - 1.9 * k, "#dfe3ea")
        disc(4.3 * k, DARK)
    elif item.high_mm is None:
        disc(w / 2, "#ffffff" if kind in ("knob", "light") else METAL)
        if kind == "knob":
            s.line([(x - 0.12 * w, y + 0.2 * w), (x - 0.27 * w, y + 0.44 * w)], INK, 2)
        elif kind not in ("light", "screw"):
            disc(w * 0.32, DARK)
        elif kind == "screw":
            for turn in (0.4, 0.4 + math.pi / 2):
                a = (math.cos(turn) * w * 0.3, math.sin(turn) * w * 0.3)
                s.line([(x - a[0], y - a[1]), (x + a[0], y + a[1])], INK, 1.6)
    else:
        fill = {"light": "#ffffff", "button": "#dfe3ea", "lock": "#ffffff"}.get(kind, METAL)
        plate(w, h, fill)
        if kind == "usb_b":
            plate(w - 3 * k, h - 2.7 * k, DARK)
        elif kind == "dc":
            disc(2.9 * k, DARK)


def _audio_face(key: str, face: str) -> str:
    """One face of a box, with every place measured from its left and its top edge."""
    box = config.AUDIO_BOXES[key]
    flat = face == "top"
    wide, high = box.size_mm[0], box.body_deep_mm if flat else box.body_high_mm
    small = key == "uca222"
    k = 7.0 if small else 5.6 if wide < 200 else 3.55
    left, top = (1240 - wide * k) / 2 + (20 if wide < 200 else 0), 190 if flat else 150
    items = list(box.faces[face])
    if flat:  # what sticks out of its sides belongs on this view too
        items += [i for side in ("rear", "front", "left") for i in box.faces[side]]
    seen = {
        "front": "Seen from the front.",
        "rear": "Seen from behind.",
        "top": "Seen from above, with the RCA sockets away from you.",
    }[face]
    legend: dict[str, list[config.PanelItem]] = {}
    for item in items:
        legend.setdefault(_item_name(key, "left" if item.kind == "cable" else next(
            f for f, there in box.faces.items() if item in there), item), []).append(item)  # fmt: skip
    rows = (len(legend) + 1) // 2
    height = int(top + high * k + 190 + rows * 21 + 24)
    s = Draft(f"{box.name}: {face}", f"To scale. {seen} All sizes in millimetres.", 1240, height)
    # Seen from behind, the UCA222's left end is on the right.
    flip = small and face == "rear"
    at = lambda x, y: (left + (wide - x if flip else x) * k, top + y * k)  # noqa: E731
    (x0, y0), (x1, y1) = (left, top), (left + wide * k, top + high * k)
    foot = box.foot_high_mm * k
    if foot and not flat:
        dash = "" if box.foot_basis is config.Basis.READ_OFF else ' stroke-dasharray="4 3"'
        near, far = box.foot_mm
        for x in (near, wide - far):
            s.shapes.append(
                f'<rect x="{left + (x - box.foot_wide_mm / 2) * k:.2f}" y="{y1:.2f}" '
                f'width="{box.foot_wide_mm * k:.2f}" height="{foot:.2f}" fill="{METAL}" '
                f'stroke="{INK}"{dash}/>'
            )
    # The corners belong to the front of the big boxes, and to the small one seen from above.
    corner = box.corner_mm * k if flat or not small else 1.6 * k
    s.shapes.append(
        f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" '
        f'rx="{corner:.2f}" fill="{GLASS if face != "front" else METAL}" stroke="{INK}" '
        f'stroke-width="1.8"/>'
    )
    if box.rim_mm and face == "front":
        r = box.rim_mm * k
        s.shapes.append(
            f'<rect x="{x0 + r:.2f}" y="{y0 + r:.2f}" width="{x1 - x0 - 2 * r:.2f}" '
            f'height="{y1 - y0 - 2 * r:.2f}" rx="{corner - r:.2f}" fill="#f4f6fa" stroke="{INK}" '
            f'stroke-width="0.9"/>'
        )
    for x, a, b in box.lines.get(face, ()):
        s.line([at(x, a), at(x, b)], MUTED, 1)
    marks: list[tuple[config.PanelItem, float, float]] = []
    for item in items:
        x, y = item.x_mm, item.y_mm
        if flat and item not in box.faces["top"]:
            w, out = item.wide_mm, config.PANEL_OUT_MM[item.kind]
            if item.kind == "cable":
                spot = (-out, x - w / 2, 0.0, x + w / 2)
                x, y = 0.0, x
            else:
                rear = item in box.faces["rear"]
                spot = (
                    x - w / 2,
                    *((-out, x + w / 2, 0.0) if rear else (high, x + w / 2, high + out)),
                )
                y = 0.0 if rear else high
            (a, b), (c, d) = at(spot[0], spot[1]), at(spot[2], spot[3])
            s.shapes.append(
                f'<rect x="{a:.2f}" y="{b:.2f}" width="{c - a:.2f}" height="{d - b:.2f}" '
                f'fill="{METAL}" stroke="{INK}" stroke-width="1"/>'
            )
        else:
            _audio_item(s, item, *at(x, y), k)
        marks.append((item, x, y))
    # Places: below the box from its left edge, and to its left from its top edge.
    places = sorted({x for item, x, _ in marks if item.kind != "cable"})
    if foot and not flat and box.foot_basis is config.Basis.READ_OFF:
        places = sorted({*places, box.foot_mm[0], round(wide - box.foot_mm[1], 1)})
    row = y1 + (foot if not flat else config.PANEL_OUT_MM["wheel"] * k) + 34
    screen = sorted((at(x, 0)[0], x) for x in places)
    for (px, x), lx in zip(screen, _spread([p for p, _ in screen], 17), strict=True):
        lowest = max((y for _, ix, y in marks if ix == x), default=high)
        s.line([(px, at(0, lowest)[1]), (px, row - 18), (lx, row - 4), (lx, row + 4)], DIM, 0.7)
        s.put(lx + 4.5, row + 24, f"{x:g}", size=12, ink=DIM, bold=True, turn=True)
    # Heights that lie closer than the drawing is exact share one line.
    heights: list[list[float]] = []
    for y in sorted({y for _, _, y in marks if not flat or 0 < y < high}):
        if heights and y - heights[-1][0] < 0.6:
            heights[-1].append(y)
        else:
            heights.append([y])
    assumed = small and not flat
    column = x0 - (config.PANEL_OUT_MM["cable"] * k if flat else 0) - 30
    levels = [at(0, (group[0] + group[-1]) / 2)[1] for group in heights]
    for group, level, py in zip(heights, levels, _spread(levels, 16), strict=True):
        first = min(at(x, 0)[0] for _, x, y in marks if y in group)
        route = [(first, level), (x0 - 8, level), (column, py), (column - 6, py)]
        s.line(route, DIM, 0.7, "4 3" if assumed else "")
        words = f"{group[0]:g}" + (f"–{group[-1]:g}" if len(group) > 1 else "")
        words += " (assumed)" if assumed else ""
        s.put(column - 10, py + 4.5, words, size=12, ink=DIM, anchor="end", bold=True)
    # Overall sizes. The whole height is official; the body's is read off.
    over = y0 - (config.PANEL_OUT_MM["rca"] * k if flat else 0)
    s.across(x0, x1, over - 34, f"{wide:g}", start=y0)
    if flat:
        s.down(y0, y1, x1 + 40, f"{high:g}", start=x1, name="case")
        s.down(over, y1, x1 + 84, f"{box.size_mm[1]:g}", start=x1, name="with sockets")
    else:
        s.down(y0, y1, x1 + 30, f"{high:g}", start=x1, name="" if small else "body")
        if foot:
            s.down(y0, y1 + foot, x1 + 66, f"{box.size_mm[2]:g}", start=x1, name="with feet")
    # The key: a number on every item, and what it is below.
    base = row + 76
    s.put(60, base, f"Numbers below the box: from its {'right' if flip else 'left'} edge. "
          f"On its left: from {'the rear edge' if flat else 'the top of the body'}. "
          "All to the middle of the item.", anchor="start", ink=MUTED)  # fmt: skip
    for i, (name, group) in enumerate(legend.items()):
        for item in group:
            x, y = next((a, b) for there, a, b in marks if there is item)
            px, py = at(x, y)
            if item.kind == "light" and item.high_mm:
                if item is not group[0]:
                    continue
                px -= 12
            elif flat and item not in box.faces["top"]:
                px, py = (
                    (px + 20, py) if item.kind == "cable" else (px, py + (14 if y == 0 else -14))
                )
            s.shapes.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="8" fill="#ffffff" '
                            f'stroke="{INK}" stroke-width="1"/>')  # fmt: skip
            s.put(px, py + 3.8, str(i + 1), size=11, bold=True, halo=0)
        x, y = (60, 640)[i // rows], base + 28 + i % rows * 21
        s.put(x, y, f"{i + 1}", anchor="start", bold=True)
        many = f"{len(group)} × " if len(group) > 1 else ""
        mark = ", size assumed" if group[0].basis is config.Basis.ASSUMED else ""
        s.put(x + 26, y, f"{many}{name}: {_item_size(group[0])}{mark}", anchor="start")
    s.put(60, height - 22, "Overall sizes are Behringer's. The rest is read off its drawing, which "
          "carries no dimensions: about ±1 mm." + (" Heights are assumed." if assumed else ""),
          size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def audio_box_files() -> dict[str, str]:
    """File name to exact content of the audio boxes' drawings."""
    return {
        f"{key}-{face}.svg": _audio_face(key, face)
        for key, faces in AUDIO_FACES.items()
        for face in faces
    }


def audio_box_table() -> str:
    """The three audio boxes as one Markdown page."""
    lines = [
        "# Audio boxes: sizes and panels", "",
        "<!-- Generated by scripts/export_site_data.py. Do not edit by hand. -->", "",
        "Our own tables and drawings of the three Behringer boxes, made from `AUDIO_BOXES` in",
        "`src/amh5/config.py`. The 3D page is built from the same numbers. What the boxes do, and every",
        "source, is in [Parts and their specifications](PART_SPECS.md#details-audio-boxes-and-computer).", "",
        "- All sizes are in millimetres.",
        "- **Official**: printed by Behringer.",
        "- **Read off**: scaled from Behringer's drawing, which carries no dimensions. About ±1 mm.",
        "- **Assumed**: on no drawing. It only serves the picture.",
        "- X runs from the left edge of the face you look at, Y down from the top of the body.",
        "- Measure the box in hand with callipers before you build anything around it.", "",
    ]  # fmt: skip
    for key, faces in AUDIO_FACES.items():
        box = config.AUDIO_BOXES[key]
        wide, deep, high = box.size_mm
        lines += [f"## {box.name}", ""]
        for face in faces:
            lines += [f"![{box.name}, {face}](../schematics/{key}-{face}.svg)", ""]
        lines += [
            "| Whole box | Size | Basis |", "| --- | --- | --- |",
            f"| Width × depth × height | {wide:g} × {deep:g} × {high:g} | official |",
            f"| Mass | {box.mass_g:g} g | official |",
        ]  # fmt: skip
        if box.foot_high_mm:
            lines += [
                f"| Height of the body | {box.body_high_mm:g} | read off |",
                f"| Height of the feet | {box.foot_high_mm:g} | what is left of the official height |",
                f"| Feet: middle from the left and the right side | {box.foot_mm[0]:g} and "
                f"{box.foot_mm[1]:g} | {box.foot_basis} |",
                f"| Corner radius of the front | {box.corner_mm:g} | read off |",
                f"| Light edge around the front | {box.rim_mm:g} | read off |",
            ]
        else:
            out = config.PANEL_OUT_MM["rca"]
            lines += [
                f"| Depth of the case, without the RCA sockets | {box.body_deep_mm:g} | read off |",
                f"| RCA sockets stand out | {out:g} | read off |",
                f"| Corner radius seen from above | {box.corner_mm:g} | read off |",
            ]
        lines.append("")
        combos = [i.x_mm for i in box.faces["front"] if i.kind == "combo"]
        if combos:
            gaps = " and ".join(sorted({f"{b - a:.1f}" for a, b in pairwise(combos)}))
            lines += [f"Neighbouring inputs are {gaps} apart, middle to middle.", ""]
        for face, items in box.faces.items():
            head = {
                "top": "Top: X from the left edge, Y forward from the rear edge",
                "left": "Left side: X forward from the rear edge",
            }.get(face, f"{face.capitalize()}, seen from "
                  + ("above with the RCA sockets away from you" if key == "uca222"
                     else "behind" if face == "rear" else "the front"))  # fmt: skip
            lines += [f"### {box.name.split()[1]}: {head[0].lower() + head[1:]}", "",
                      "| Item | X | Y | Size | Basis |", "| --- | --- | --- | --- | --- |"]  # fmt: skip
            for item in items:
                number = "".join(c for c in item.name if c.isdigit())
                name = _item_name(key, face, item) + (f" ({number})" if number else "")
                sides = key == "uca222" and face != "top"
                basis = "X read off, Y and size assumed" if item.basis is config.Basis.ASSUMED else (
                    "X and size read off, Y assumed" if sides else str(item.basis))  # fmt: skip
                lines.append(
                    f"| {name} | {item.x_mm:g} | {item.y_mm:g} | {_item_size(item)} | {basis} |"
                )
            lines.append("")
    plugs = config.AUDIO_PLUGS.values()
    lines += [
        "## Plugs", "",
        "What stays outside the socket, from one documented example of each. Any brand will do.", "",
        "| Example | Diameter | Outside the socket |", "| --- | --- | --- |",
        *(f"| {p.example} | {p.diameter_mm:g} | about {p.outside_mm:g} |" for p in plugs), "",
        "## Not known", "",
        "- How far anything stands out from a face, apart from the UCA222's RCA sockets and cable. No drawing",
        "  shows a box from the side.",
        "- How far the feet sit from the front and the rear, and where the UMC404HD's feet are at all.",
        "- How high the UCA222's sockets sit. The middle of the case is assumed.",
        "- Whether the official depth includes the knobs. The 3D model lets them stand out beyond it.",
        "- The colours. The 3D model uses our own.", "",
    ]  # fmt: skip
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Sensors: the accelerometer board, the piezo disc and a page with their figures.
#
# Drawn from BREAKOUT, PIEZO_DISCS and PLACEMENT_A, to scale. Nothing is traced from a maker's
# artwork; hardware/reference/PART_SPECS.md links to it.
# --------------------------------------------------------------------------- #

SENSORS_PATH = config.PROJECT_ROOT / "hardware" / "reference" / "SENSORS.md"
SENSOR_FILES = (
    ("sensor-placement", "Where they go on the phone"),
    ("sensor-board", "Accelerometer board"),
    ("sensor-piezo", "Piezo disc"),
)
#: How a component is filled on the drawing.
_ITEM_FILL = {"chip": "#2a303a", "socket": "#e6e9ef", "light": "#bfe8c4", "capacitor": "#d8c3a0"}


def _wire_ink(end: str) -> str:
    """The colour of the wire that goes to one of the sensor's holes."""
    return WIRE_INK[next(net.colour for net in config.NETLIST if end in net.ends)]


def _axis(s: Draft, start: Point, to: Point, name: str, ink: str) -> None:
    """One arrow of the sensor, with its letter at the tip."""
    angle = math.atan2(to[1] - start[1], to[0] - start[0])
    back = [
        (to[0] - 13 * math.cos(angle + a), to[1] - 13 * math.sin(angle + a)) for a in (0.4, -0.4)
    ]
    s.line([start, to], ink, 3)
    s.line([to, *back], ink, 1, fill=ink, close=True)
    s.put(to[0] + 14 * math.cos(angle), to[1] + 14 * math.sin(angle) + 5, name, size=16, ink=ink,
          bold=True)  # fmt: skip


def _sensor_board() -> str:
    b = config.BREAKOUT
    (long, wide), k, x0, y0 = b.outline_mm, 24, 190, 190
    s = Draft(f"Accelerometer board: {b.name}, chip side", "The board sold since 23/03/2022. To "
              "scale, in millimetres. Older stock has one row of nine holes.", 1100, 1010)  # fmt: skip

    def at(x: float, y: float) -> Point:
        return x0 + x * k, y0 + (wide - y) * k

    def disc(
        x: float, y: float, across: float, fill: str, ink: str = INK, width: float = 1
    ) -> None:
        cx, cy = at(x, y)
        s.shapes.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{across / 2 * k:.2f}" '
                        f'fill="{fill}" stroke="{ink}" stroke-width="{width:g}"/>')  # fmt: skip

    s.shapes.append(f'<rect x="{x0}" y="{y0}" width="{long * k:g}" height="{wide * k:g}" '
                    f'rx="{b.corner_radius_mm * k:g}" fill="#dfe7f5" stroke="{INK}" '
                    'stroke-width="2"/>')  # fmt: skip
    for x, y in b.holes_mm:
        disc(x, y, b.hole_ring_mm, "#e6cf87")
        disc(x, y, b.hole_diameter_mm, "#ffffff")
    for item in b.items:
        (w, h, _), (cx, cy) = item.size_mm, at(item.x_mm, item.y_mm)
        s.shapes.append(f'<rect x="{cx - w / 2 * k:.2f}" y="{cy - h / 2 * k:.2f}" '
                        f'width="{w * k:.2f}" height="{h * k:.2f}" '
                        f'fill="{_ITEM_FILL.get(item.kind, "#aab3c0")}" stroke="{INK}"/>')  # fmt: skip
    chip, low = b.chip, min(p.y_mm for p in b.pads)
    for p in b.pads:
        ink = _wire_ink(p.wire) if p.wire else MUTED
        disc(p.x_mm, p.y_mm, b.pad_diameter_mm, ink if p.wire else "#e6cf87", ink)
        disc(p.x_mm, p.y_mm, b.pad_drill_mm, "#ffffff", ink)
        cx, cy = at(p.x_mm, p.y_mm + (-1.5 if p.y_mm == low else 1.25))
        s.put(cx, cy, p.name, size=14, ink=ink, bold=bool(p.wire))
    cx, cy = at(chip.x_mm, chip.y_mm)
    for name, (dx, dy), ink in (("X", b.x_arrow, RED), ("Y", b.y_arrow, "#2e8b3d")):
        _axis(s, (cx, cy), (cx + dx * 3.6 * k, cy - dy * 3.6 * k), name, ink)
    s.shapes.append(f'<circle cx="{cx:g}" cy="{cy:g}" r="9" fill="#ffffff" stroke="{BLUE}" '
                    f'stroke-width="3"/><circle cx="{cx:g}" cy="{cy:g}" r="3" fill="{BLUE}"/>')  # fmt: skip
    s.put(cx - 19, cy + 26, "Z", size=16, ink=BLUE, bold=True)

    top, foot, left, right = y0, y0 + wide * k, x0, x0 + long * k
    (hx0, hy0), (hx1, _), (_, hy1), _ = b.holes_mm
    upper = [p for p in b.pads if p.y_mm != low]
    lower = [p for p in b.pads if p.y_mm == low]
    s.across(at(upper[0].x_mm, 0)[0], at(upper[1].x_mm, 0)[0], top - 34,
             f"{upper[1].x_mm - upper[0].x_mm:.2f} between holes", start=top, right=True)  # fmt: skip
    s.across(left, at(upper[0].x_mm, 0)[0], top - 62, f"{upper[0].x_mm:.2f}", start=top)
    s.across(at(hx0, 0)[0], at(hx1, 0)[0], top - 90, f"{hx1 - hx0:.2f}", start=top)
    s.across(left, at(lower[0].x_mm, 0)[0], foot + 34, f"{lower[0].x_mm:.2f}", start=foot)
    s.across(left, right, foot + 62, f"{long:.2f}", start=foot)
    s.down(at(0, hy1)[1], at(0, hy0)[1], left - 34, f"{hy1 - hy0:.2f}", start=left,
           name="between the rows")  # fmt: skip
    s.down(top, foot, left - 74, f"{wide:.2f}", start=left)
    s.down(at(0, hy0)[1], foot, left - 114, f"{hy0:.2f}", start=left)
    to = right + 50
    s.tag(at(hx1 + 0.9, hy1 + 0.9), (to, top - 6), f"4 holes, Ø {b.hole_diameter_mm:g}",
          f"Metal ring Ø {b.hole_ring_mm:g}. Not used here.")  # fmt: skip
    s.tag(at(23.6, 11), (to, top + 82), "STEMMA QT socket", "One at each end. Leave both empty.")
    s.tag(at(chip.x_mm + 2, chip.y_mm + 1), (to, top + 170), "ADXL345",
          f"Middle at {chip.x_mm:.2f}, {chip.y_mm:.2f}")  # fmt: skip
    s.tag(at(18.2, 6), (to, top + 258), "Level shifter", "On SCL and SDA, with 10 kΩ to 3.3 V")
    s.tag(at(16.51, low), (to, top + 346), "Coloured hole: wired", "The colour is that of its wire")

    # From the side: the same length, with every height.
    base = foot + 260
    s.heading(left, foot + 122, "From the side, chip up",
              "The bottom face is the one taped to the glass, over insulating film.")  # fmt: skip
    s.shapes.append(f'<rect x="{left}" y="{base - b.pcb_mm * k:g}" width="{long * k:g}" '
                    f'height="{b.pcb_mm * k:g}" fill="#dfe7f5" stroke="{INK}" stroke-width="2"/>')  # fmt: skip
    for item in sorted(b.items, key=lambda i: -i.y_mm):
        w, _, h = item.size_mm
        s.shapes.append(f'<rect x="{at(item.x_mm - w / 2, 0)[0]:.2f}" '
                        f'y="{base - (b.pcb_mm + h) * k:.2f}" width="{w * k:.2f}" '
                        f'height="{h * k:.2f}" fill="{_ITEM_FILL.get(item.kind, "#aab3c0")}" '
                        f'stroke="{INK}"/>')  # fmt: skip
    s.down(base - b.pcb_mm * k, base, left - 60, f"{b.pcb_mm:.2f}", start=left)
    s.down(base - b.height_mm * k, base, right + 34, f"{b.height_mm:.2f}", start=right)
    chip_top = b.pcb_mm + chip.size_mm[2]
    s.tag((at(chip.x_mm, 0)[0], base - chip_top * k), (at(chip.x_mm, 0)[0] + 90, base + 34),
          f"Chip, {chip.size_mm[2]:g} high")  # fmt: skip
    s.put(left, base + 70, "Heights come from the maker's file of a sister board with the same "
          "outline. The rest is from this board's own file.", size=12, anchor="start", ink=MUTED)  # fmt: skip
    return s.svg()


def _sensor_piezo() -> str:
    disc, other = config.PIEZO_DISCS
    (across, thick), k, cx, cy = disc.plate_mm, 14, 300, 330
    s = Draft(f"Piezo disc: {disc.name}", "Face to scale. The section on the right is stretched "
              "10 times in thickness. Millimetres.", 1100, 700)  # fmt: skip
    rings = ((across, "#e2bf5a"), (disc.ceramic_mm, "#efe8d6"), (disc.electrode_mm, "#d6dae0"))
    for size, fill in rings:
        s.shapes.append(f'<circle cx="{cx}" cy="{cy}" r="{size / 2 * k:.2f}" fill="{fill}" '
                        f'stroke="{INK}" stroke-width="1.5"/>')  # fmt: skip
    for (x, y), ink in (((-6, 0), WIRE_INK["red"]), ((-11.8, 3), WIRE_INK["black"])):
        s.shapes.append(f'<circle cx="{cx - x * k:g}" cy="{cy + y * k:g}" r="{1.1 * k:g}" '
                        f'fill="#c0c5ce" stroke="{ink}" stroke-width="3"/>')  # fmt: skip
    foot = cy + across / 2 * k
    for i, (size, _) in enumerate(reversed(rings)):
        s.across(cx - size / 2 * k, cx + size / 2 * k, foot + 26 + 30 * i, f"{size:.1f}", start=cy)
    s.tag((cx + 6 * k, cy), (cx + 100, cy - 200), "Red lead", "on the silver")
    s.tag((cx + 11.8 * k, cy + 3 * k), (560, cy + 100), "Black lead", "on the bare brass rim")

    # The section, upright, with its brass on the left: that side goes on the glass.
    x0, kt, half = 760, 140, 11
    layers = ((0, thick, across, "#e2bf5a"), (thick, disc.total_mm - 0.02, disc.ceramic_mm, "#efe8d6"),
              (disc.total_mm - 0.02, disc.total_mm, disc.electrode_mm, "#9aa3af"))  # fmt: skip
    for a, b, size, fill in layers:
        s.shapes.append(f'<rect x="{x0 + a * kt:.2f}" y="{cy - size * half / 2:.2f}" '
                        f'width="{(b - a) * kt:.2f}" height="{size * half:.2f}" fill="{fill}" '
                        f'stroke="{INK}"/>')  # fmt: skip
    top, low = cy - across * half / 2, cy + across * half / 2
    s.across(x0, x0 + thick * kt, top - 26, f"{thick:.2f}", start=top, right=True)
    s.across(x0, x0 + disc.total_mm * kt, low + 30, f"{disc.total_mm:.2f}", start=low, right=True)
    s.tag((x0 + 0.1 * kt, cy + 60), (x0 - 40, cy - 90), "Brass plate", "Tape this side", left=True)
    s.tag((x0 + 0.42 * kt, cy - 40), (x0 + 130, cy - 70), "Ceramic", "Never press on it")
    s.tag((x0 + disc.total_mm * kt, cy + 20), (x0 + 130, cy + 10), "Silver", "Do not touch it bare")
    s.put(30, 670, f"{other.name} fits the same place: {other.plate_mm[0]:.1f} across, "
          f"{other.total_mm:.2f} thick, ceramic {other.ceramic_mm:.1f}, about "
          f"{other.capacitance_nf:g} nF instead of {disc.capacitance_nf:g} nF.",
          anchor="start")  # fmt: skip
    return s.svg()


def _sensor_page() -> str:
    """The sensors' figures and drawings as one Markdown page."""
    b, place, c = config.BREAKOUT, config.PLACEMENT_A, config.CRADLE
    gap = clearance_mm(place.mems, place.piezo)
    corner = clearance_mm(place.mems, ZONE["bottom_corner_far_side"].shape)
    hang = c.cavity_depth_mm - max(c.settle_mm) - config.MOUNT_LAYER_MM - b.height_mm
    lines = [
        "# Sensors: sizes, axes and placement", "",
        "<!-- Generated by scripts/export_site_data.py. Do not edit by hand. -->", "",
        "Our own tables and drawings, made from `BREAKOUT`, `PIEZO_DISCS` and `PLACEMENT_A` in",
        "`src/amh5/config.py`. The makers' files are linked in",
        "[the parts and their specifications](PART_SPECS.md#links-boards-sensors-and-chips); their",
        "artwork is not in this repo. All sizes are in millimetres.", "",
        "**Measure the parts in hand before printing the jig**: shops may still hold the older board.",
        "", "## Drawings", "",
    ]  # fmt: skip
    for name, title in SENSOR_FILES:
        lines += [f"### {title}", "", f"![{title}](../schematics/{name}.svg)", ""]
    lines += [
        "## Which way the board goes", "",
        "1. The chip faces **away** from the glass, and the row with **VIN** is beside the "
        f"{place.vin_row_faces}.",
        "2. The printed X arrow then points at the phone's bottom edge, and Y at the volume buttons.",
        "3. Solder the wires in from the chip's side and trim the joints flush on the other one. A lump "
        "of solder there would lift the board off its thin tape.",
        "4. Cover that flat side with insulating film before the tape: both rows of holes are live.", "",
        "| Phone axis | Reads | Why |", "| --- | --- | --- |",
    ]  # fmt: skip
    why = ("the Taptic Engine's assumed direction", "along the phone", "typing and gravity")
    names = ("X, to the right on the screen", "Y, towards the top edge", "Z, out of the screen")
    for name, row, reason in zip(names, place.sensor_to_phone, why, strict=True):
        i = next(i for i, v in enumerate(row) if v)
        lines.append(f"| {name} | {'−' if row[i] < 0 else ''}{'XYZ'[i]} of the sensor | {reason} |")
    lines += [
        "",
        "A test works this table out again from the printed arrows. The board could also be turned by 90°, "
        "so that its X lies along the phone's X. That was turned down: it would come within 0.7 of a "
        "no-metal corner, need a wider opening and hatch, and lead every wire over a socket.", "",
        "The ball and the ruler on the 3D page count Y towards the bottom edge and Z out of the rear glass, the "
        "other way round from this table.", "",
        "## Where they sit", "",
        "| What | Value |", "| --- | --- |",
        f"| Board, middle from the camera side and from the top | "
        f"{(place.mems.x_min_mm + place.mems.x_max_mm) / 2:.2f}, "
        f"{(place.mems.y_min_mm + place.mems.y_max_mm) / 2:.2f} |",
        f"| Piezo, middle from the same edges | {place.piezo.x_mm:.2f}, {place.piezo.y_mm:.2f} |",
        f"| Gap between them | {gap:.2f} |",
        f"| Board to the nearest no-metal zone | {corner:.2f} |",
        f"| Board to the hatch, with the phone settled | {hang:.1f}, of {c.min_clearance_mm:g} needed |",
        "", "## Accelerometer board", "",
        f"{b.name}. Places are from the lower left corner, seen from the chip's side.", "",
        "| What | Size |", "| --- | --- |",
        f"| Outline | {b.outline_mm[0]:.2f} × {b.outline_mm[1]:.2f}, corners R {b.corner_radius_mm:.2f} |",
        f"| Thickness of the board, and with its sockets | {b.pcb_mm:.2f}, {b.height_mm:.2f} |",
        f"| Mounting holes | 4 × Ø {b.hole_diameter_mm:g}, ring Ø {b.hole_ring_mm:g} |",
        f"| Solder holes | Ø {b.pad_drill_mm:.2f}, ring Ø {b.pad_diameter_mm:.2f} |", "",
        "| Hole | x | y | Wire |", "| --- | --- | --- | --- |",
        *(f"| {p.name} | {p.x_mm:.2f} | {p.y_mm:.2f} | "
          f"{next(n.colour for n in config.NETLIST if p.wire in n.ends) if p.wire else 'none'} |"
          for p in b.pads), "",
        "Both GND holes are joined on the board. The one in the row with SDO makes the shorter wire.", "",
        "| Part | Middle, x | y | Across | Up | High |", "| --- | --- | --- | --- | --- | --- |",
        *(f"| {i.name or i.kind.capitalize()} | {i.x_mm:.2f} | {i.y_mm:.2f} | "
          + " | ".join(f"{v:.2f}" for v in i.size_mm) + " |" for i in b.items), "",
        "| What | Basis | Read from |", "| --- | --- | --- |",
        *(f"| {what} | {basis.value} | {source} |" for what, basis, source in b.basis), "",
        "## Piezo disc", "",
        "| What | " + " | ".join(d.name for d in config.PIEZO_DISCS) + " |", "| --- | --- | --- |",
    ]  # fmt: skip
    rows = (
        ("Brass plate", lambda d: f"{d.plate_mm[0]:.1f} × {d.plate_mm[1]:.2f}"),
        ("Ceramic", lambda d: f"{d.ceramic_mm:.1f}"),
        ("Silver", lambda d: f"{d.electrode_mm:.1f}" if d.electrode_mm else "no figure"),
        ("Total thickness", lambda d: f"{d.total_mm:.2f}"),
        ("Capacitance", lambda d: f"{d.capacitance_nf:g} nF ±{d.capacitance_tolerance:.0%}"),
        ("Resonance, free", lambda d: "{:g} ±{:g} kHz".format(*d.resonance_khz)),
        ("Note", lambda d: d.notes),
    )
    lines += [f"| {what} | " + " | ".join(get(d) for d in config.PIEZO_DISCS) + " |"
              for what, get in rows]  # fmt: skip
    lines += ["", "All official, from each maker's own drawing. Where the two solder joints sit is our "
              "assumption: discs with leads vary.", ""]  # fmt: skip
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# ESP32-S3 boards
# --------------------------------------------------------------------------- #

ESP32_PATH = PROJECT_ROOT / "hardware" / "reference" / "ESP32_BOARDS.md"
BOARD_INK, MODULE, PRINTED, USED = "#dfe6dd", "#eef0f4", "#dbe3f6", "#1f6fd6"


def _pin_name(end: str) -> str:
    """``J1-18`` as printed on the boards, with GPIO in front of a bare number."""
    header, number = end.split("-")
    name = config.ESP32_HEADERS[header][int(number) - 1]
    return f"GPIO {name}" if name.isdigit() else {"G": "GND"}.get(name, name)


def _pin_uses() -> dict[str, tuple[str, str]]:
    """Every header pin that a wire goes to: what for, and the wire's colour."""
    uses = {}
    for net in config.NETLIST:
        for end in net.ends:
            if end.startswith("esp32.J"):
                what = net.name.replace("BTN_SYNC", "SYNC button").replace(
                    "BTN_MARK", "MARK button"
                )
                what = {"GND_BTN": "GND, pod", "GND_SYNC": "GND, sync", "GND_C": "GND, Path C",
                        "3V3_C": "3V3, Path C", "ADC": "Piezo, Path C", "PULSE": "Sync pulse",
                        "LED": "Light", "GND": "GND, hub", "3V3": "3V3, hub"}.get(net.name, what)  # fmt: skip
                uses[end.removeprefix("esp32.")] = (what, WIRE_INK[net.colour])
    return uses


def _block(s: Draft, x0: float, y0: float, x1: float, y1: float, fill: str, ink: str = INK,
           *, radius: float = 0, width: float = 1.2, dash: str = "") -> None:  # fmt: skip
    dashes = f' stroke-dasharray="{dash}"' if dash else ""
    s.shapes.append(
        f'<rect x="{min(x0, x1):.2f}" y="{min(y0, y1):.2f}" width="{abs(x1 - x0):.2f}" '
        f'height="{abs(y1 - y0):.2f}" rx="{radius:.2f}" fill="{fill}" stroke="{ink}" '
        f'stroke-width="{width:g}"{dashes}/>'
    )


def _esp32_board(key: config.Esp32BoardName) -> str:
    b, w, k = config.ESP32_BOARDS[key], config.WROOM, 9.0
    long, wide, _ = b.size_mm
    tip = long + b.antenna_overhang_mm
    cx, foot = 620.0, 95 + (tip + w.antenna_clear_mm) * k
    s = Draft(f"{b.name}: sizes and pins",
              f"{b.maker}, N16R8. Seen from above. Millimetres. Our own drawing from the maker's figures.",
              1240, round(foot + 170))  # fmt: skip
    at = lambda x, y: (cx + x * k, foot - y * k)  # noqa: E731
    clear, half = w.antenna_clear_mm, w.size_mm[1] / 2
    s.shapes.append("<defs>" + _hatch("clear", WARN) + "</defs>")
    low = tip - w.antenna_mm
    _block(s, *at(-half - clear, low - clear), *at(half + clear, tip + clear), "url(#clear)", WARN,
           radius=clear * k, width=1, dash="6 4")  # fmt: skip
    s.put(cx, at(0, tip + clear)[1] + 24, f"Keep metal {clear:g} mm away while the radio is on",
          size=12, ink=WARN, bold=True)  # fmt: skip
    _block(s, *at(-wide / 2, 0), *at(wide / 2, long), BOARD_INK, radius=b.corner_mm * k, width=1.8)
    if b.holes_mm:
        across, inset_by = b.holes_mm
        for x in (inset_by - wide / 2, wide / 2 - inset_by):
            for y in (inset_by, long - inset_by):
                hx, hy = at(x, y)
                s.shapes.append(f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="{across / 2 * k:.2f}" '
                                f'fill="#ffffff" stroke="{INK}" stroke-width="1"/>')  # fmt: skip
    # The module, its can and its antenna.
    end = tip - w.size_mm[0]
    _block(s, *at(-half, end), *at(half, tip), MODULE)
    can = end + w.can_from_lower_edge_mm
    _block(s, *at(-w.can_mm[1] / 2, can), *at(w.can_mm[1] / 2, can + w.can_mm[0]), METAL, radius=3)
    _block(s, *at(-half, low), *at(half, tip), "#fff3cf", MUTED)
    s.put(cx, at(0, low + 2.4)[1], "Antenna", bold=True)
    s.put(cx, at(0, can + 9.4)[1], "ESP32-S3-WROOM-1", bold=True)
    s.put(cx, at(0, can + 7.4)[1], "N16R8", ink=MUTED)
    # What stands on the board.
    for socket in b.sockets:
        x, (sw, sl, _) = socket.x_mm, b.socket_mm
        _block(s, *at(x - sw / 2, -b.socket_lip_mm), *at(x + sw / 2, sl - b.socket_lip_mm),
               "#cfe3ff" if socket.native else METAL, radius=5)  # fmt: skip
        px, py = at(x, sl / 2 - b.socket_lip_mm)
        s.put(px, py, socket.label, bold=True)
        s.put(px, py + 15, "use this" if socket.native else "leave empty", size=11,
              ink=USED if socket.native else MUTED)  # fmt: skip
    for item in (*b.buttons, b.light, b.regulator):
        x, y, (sw, sl) = item.x_mm, item.y_mm, item.size_mm
        _block(s, *at(x - sw / 2, y - sl / 2), *at(x + sw / 2, y + sl / 2), "#ffffff", radius=2)
        px, py = at(x, y)
        s.put(px, py + 4, item.name, size=11 if sw * k > 7 * len(item.name) else 10)
    # Both headers, pin by pin.
    uses = _pin_uses()
    danger = {name.removeprefix("esp32."): text for name, text in config.HAZARD_PINS.items()}
    for header, names in config.ESP32_HEADERS.items():
        side = -1 if header == "J1" else 1
        anchor = "end" if side < 0 else "start"
        for number in range(1, len(names) + 1):
            pin = f"{header}-{number}"
            px, py = at(*b.pin_at(pin))
            what, ink = uses.get(pin, ("", MUTED))
            ink = WARN if pin in danger else ink
            s.shapes.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r="6.5" '
                            f'fill="{ink if what or pin in danger else "#ffffff"}" stroke="{INK}"/>')  # fmt: skip
            name = _pin_name(pin)
            label = what if what.startswith(name) else f"{name}: {what}" if what else name
            label = "5V: never connect" if pin in danger else label
            outer = cx + side * (wide / 2 * k + 12)
            s.put(outer, py + 4.5, f"{number}", size=11, ink=MUTED, anchor=anchor)
            s.put(outer + side * 22, py + 4.5, label, size=12, anchor=anchor, bold=bool(what) or pin in danger,
                  ink=ink if what or pin in danger else MUTED)  # fmt: skip
        x, y = at(b.pin_at(f"{header}-1")[0], long)
        s.put(cx + side * (wide / 2 * k + 20), y - 9, header, size=15, bold=True, anchor=anchor)
    # Sizes. Read-off ones are marked.
    left, right = cx - wide / 2 * k, cx + wide / 2 * k
    about = lambda name: "≈ " if name in b.read_off else ""  # noqa: E731
    s.down(at(0, long)[1], foot, 170, f"{long:.2f}", start=left - 190)
    s.down(at(0, tip)[1], foot + b.socket_lip_mm * k, 110, f"{b.overall_mm:.1f}", start=left - 190,
           name="overall")  # fmt: skip
    if b.antenna_overhang_mm:
        s.down(at(0, tip)[1], at(0, long)[1], 960, f"{about('antenna_overhang_mm')}{b.antenna_overhang_mm:.2f}",
               start=right + 150, name="overhang")  # fmt: skip
    first, last = b.pin_at("J3-1")[1], b.pin_at("J3-22")[1]
    s.down(at(0, long)[1], at(0, first)[1], 1050, f"{b.first_pin_mm:.2f}", start=right + 160)
    s.down(at(0, first)[1], at(0, last)[1], 1050, "21 × 2.54 = 53.34", start=right + 160)
    s.down(at(0, last)[1], foot, 1050, f"{last:.2f}", start=right + 160)
    if len(b.sockets) > 1:
        s.across(at(b.sockets[0].x_mm, 0)[0], at(b.sockets[1].x_mm, 0)[0], foot + 34,
                 f"≈ {b.sockets[1].x_mm - b.sockets[0].x_mm:.1f}", start=foot + 8)  # fmt: skip
    s.across(cx - b.row_spacing_mm / 2 * k, cx + b.row_spacing_mm / 2 * k, foot + 68,
             f"{b.row_spacing_mm:.2f} between the rows", start=foot + 8)  # fmt: skip
    s.across(left, right, foot + 102, f"{wide:.2f}", start=foot + 8)
    for i, line in enumerate((
        f"5V pin: {b.five_volt}",
        f"{b.connector} sockets, light on GPIO {b.light_gpio}, UART chip {b.uart_chip}, regulator {b.regulator_type}. "
        "Coloured pins are the ones this rig uses.",
    )):  # fmt: skip
        s.put(60, foot + 134 + i * 19, line, size=12, anchor="start", ink=MUTED if i else WARN)
    return s.svg()


def _esp32_tray(key: config.Esp32BoardName) -> str:
    b, t, k = config.ESP32_BOARDS[key], config.ESP32_TRAY, 9.5
    long, wide = t.size_mm(b)
    s = Draft(f"ESP32 tray for the {b.name}",
              f"Marked “{config.PRINTS['esp32_tray'].label} {b.tray_mark}”. Floor down, no supports. Millimetres.",
              1240, 890)  # fmt: skip
    x0, cy = 130.0, 335.0
    at = lambda along, across: (x0 + along * k, cy + across * k)  # noqa: E731
    blong, bwide, thick = b.size_mm
    usb, far, edge = t.usb_end_mm, t.usb_end_mm + blong, bwide / 2
    _block(s, *at(0, -wide / 2), *at(long, wide / 2), "#f3f6fd", width=1.8)
    piece = lambda a0, a1, c0, c1: _block(s, *at(a0, c0), *at(a1, c1), PRINTED)  # noqa: E731
    # The cable's tie, with a slot on each side for the strip.
    radius, native = 2.2, b.native.x_mm
    slot_long, slot_wide = config.CRADLE.tie_slot_mm
    for side in (-1, 1):
        piece(
            t.tie_mm - slot_long / 2,
            t.tie_mm + slot_long / 2,
            native + side * 2.3,
            native + side * 4.7,
        )
        off = native + side * (radius + 4.6)
        _block(s, *at(t.tie_mm - slot_long / 2, off - slot_wide / 2),
               *at(t.tie_mm + slot_long / 2, off + slot_wide / 2), "#ffffff")  # fmt: skip
    for (a0, a1), (b0, b1) in (t.rests_mm,):
        for from_, to in ((usb + a0, usb + a1), (far - b1, far - b0)):
            piece(from_, to, -t.rest_wide_mm / 2, t.rest_wide_mm / 2)
    (a0, a1), (b0, b1) = t.guides_mm
    hook = usb + b.pin_at(f"J1-{t.hook_pin}")[1]
    for side in (-1, 1):
        face = side * (edge + t.play_mm)
        for from_, to in ((usb + a0, usb + a1), (far - b1, far - b0)):
            piece(from_, to, face, face + side * t.post_mm)
        piece(hook - t.hook_long_mm / 2, hook + t.hook_long_mm / 2, side * (edge - t.lip_mm),
              face + side * t.post_mm)  # fmt: skip
        piece(far + t.play_mm, far + t.play_mm + t.stop_mm, side * t.stop_from_centre_mm,
              side * (edge - 0.3))  # fmt: skip
    for from_, to in t.stops_mm(b):
        piece(usb - t.play_mm - t.stop_mm, usb - t.play_mm, from_, to)
    holes = [(at(a, -x), 3.8) for x, a in t.pegs_mm] + [(at(t.screw_mm[1], -t.screw_mm[0]), 3.4)]
    for (hx, hy), across in holes:
        s.shapes.append(
            f'<circle cx="{hx:.2f}" cy="{hy:.2f}" r="{across / 2 * k:.2f}" fill="#ffffff" stroke="{INK}"/>'
        )
    # The board, its antenna and the plug's body, as dashed outlines.
    tip = far + b.antenna_overhang_mm
    _block(s, *at(usb, -edge), *at(far, edge), "none", USED, dash="7 4", width=1.4)
    _block(s, *at(tip - config.WROOM.antenna_mm, -9), *at(tip, 9), "none", WARN, dash="4 3")
    s.put(*at(tip - 3, 0.4), "Antenna", size=11, ink=WARN)
    plug_wide, plug_long, _ = t.plug_mm
    mouth = usb - b.socket_lip_mm
    _block(s, *at(mouth - plug_long, native - plug_wide / 2), *at(mouth, native + plug_wide / 2),
           "none", MUTED, dash="4 3")  # fmt: skip
    s.put(*at(mouth - 11, native + 0.4), "plug's body", size=11, ink=MUTED)
    s.put(*at(usb + blong / 2 - 3, 9), "board", ink=USED, bold=True)
    top, under = at(0, -wide / 2)[1], at(0, wide / 2)[1]
    s.across(*(at(v, 0)[0] for v in (0, long)), top - 74, f"{long:.2f}", start=top)
    s.across(*(at(v, 0)[0] for v in (usb, far)), top - 40, f"{blong:.2f} board", start=top)
    s.across(*(at(v, 0)[0] for v in (0, usb)), top - 40, f"{usb:.1f}", start=top)
    s.down(top, under, 62, f"{wide:.0f}", start=x0)
    s.across(*(at(v, 0)[0] for v in (0, hook)), under + 40, f"{hook:.1f} to the hooks", start=under)
    (_, near), (_, away) = t.pegs_mm
    s.across(*(at(v, 0)[0] for v in (near, away)), under + 76,
             f"{away - near:.1f} between the pegs: the same for every board", start=under)  # fmt: skip
    # From the side.
    floor = 800.0
    plate = config.CRADLE.tray_floor_mm
    up = lambda along, h: (x0 + along * k, floor - h * k)  # noqa: E731
    _block(s, *up(0, 0), *up(long, plate), "#f3f6fd", width=1.8)
    lift, on = plate + t.lift_mm, plate + t.lift_mm + thick
    side_piece = lambda a, z, h: _block(s, *up(a, plate), *up(z, h), PRINTED)  # noqa: E731
    side_piece(
        t.tie_mm - slot_long / 2, t.tie_mm + slot_long / 2, on + b.socket_mm[2] / 2 + radius + 0.8
    )
    for from_, to in ((usb + 10, usb + 13), (far - 8, far - 5)):
        side_piece(from_, to, lift)
    side_piece(
        hook - t.hook_long_mm / 2, hook + t.hook_long_mm / 2, on + 0.1 + t.lip_mm + t.hook_play_mm
    )
    side_piece(usb - t.play_mm - t.stop_mm, usb - t.play_mm, on - 0.2)
    side_piece(far + t.play_mm, far + t.play_mm + t.stop_mm, on - 0.2)
    _block(s, *up(usb, lift), *up(far, on), BOARD_INK, USED)
    module = tip - config.WROOM.size_mm[0]
    _block(s, *up(module, on), *up(tip, on + config.WROOM.pcb_mm), MODULE)
    _block(s, *up(module + 1.05, on + config.WROOM.pcb_mm), *up(module + 18.65, on + 3.1), METAL)
    _block(s, *up(mouth - plug_long, on + b.socket_mm[2] / 2 - t.plug_mm[2] / 2),
           *up(mouth, on + b.socket_mm[2] / 2 + t.plug_mm[2] / 2), "none", MUTED, dash="4 3")  # fmt: skip
    s.down(
        up(0, lift)[1], up(0, plate)[1], x0 + (long + 3) * k, f"{t.lift_mm:g}", start=x0 + long * k
    )
    s.put(60, 612, "From the side", size=15, anchor="start", bold=True)
    for i, line in enumerate((
        "The two pegs, the screw and the base are the same for every board. Only this tray changes.",
        "The end stops stay below the antenna. Nothing holds the board down there, and the tray has no metal there.",
    )):  # fmt: skip
        s.put(130, 838 + i * 19, line, size=12, anchor="start", ink=MUTED)
    return s.svg()


def esp32_page() -> str:
    """The reference page of the boards, like the phone's."""
    boards = list(config.ESP32_BOARDS.items())

    def basis(b: config.Esp32Board, name: str) -> str:
        return " (read off)" if name in b.read_off else " (assumed)" if name in b.assumed else ""

    row = lambda what, cell: f"| {what} | " + " | ".join(cell(b) for _, b in boards) + " |"  # noqa: E731
    uses = _pin_uses()
    default = config.ESP32_BOARDS[config.DEFAULT_ESP32_BOARD]
    lines = [
        "# ESP32-S3 boards: sizes and pins",
        "",
        "Made by `src/amh5/schematics.py` from `ESP32_BOARDS` and `ESP32_TRAY` in `config.py`. Do not edit by hand. "
        "The 3D page builds each board and its tray from the same values.",
        "",
        "Sizes are in millimetres, with the antenna at the top. A plain figure is printed by the maker. "
        "“Read off” means taken from the geometry of the maker's drawing. “Assumed” means that the maker does not say.",
        "**None of these boards has been measured here: measure yours before you print its tray.**",
        "",
        "## Which board",
        "",
        f"- **Default: {default.name}** ({default.maker}). Two USB-C sockets, as the plan asked for.",
        "- **ESP32-S3-DevKitC-1** (Espressif). The original, and the best documented. Its sockets are Micro-B.",
        "- **ESP32-S3-DEV-KIT-N16R8** (Waveshare). One USB-C socket, so the cable cannot go into the wrong one. "
        "A hub chip on the board splits it, and Windows shows two COM ports.",
        "- Many shops sell boards named “DevKitC-1” with two USB-C sockets. They are clones, and their sizes differ. "
        "Compare the rows and the length with this table first.",
        "",
        "## Compared",
        "",
        "| | " + " | ".join(b.name for _, b in boards) + " |",
        "| --- |" + " --- |" * len(boards),
        row("Maker", lambda b: b.maker),
        row("Board, long × wide", lambda b: "{:.2f} × {:.2f}".format(*b.size_mm)),
        row("Board, thick", lambda b: f"{b.size_mm[2]}{basis(b, 'thickness')}"),
        row("Corner radius", lambda b: f"{b.corner_mm:g}{basis(b, 'corner_mm')}"),
        row("Antenna past the board's end", lambda b: f"{b.antenna_overhang_mm:.2f}{basis(b, 'antenna_overhang_mm')}"
            if b.antenna_overhang_mm else "none: level with it"),
        row("Overall, socket to antenna", lambda b: f"{b.overall_mm:.1f}"),
        row("Between the header rows", lambda b: f"{b.row_spacing_mm:.2f}"),
        row("Pin 1 to the antenna end", lambda b: f"{b.first_pin_mm:.2f}"),
        row("Pin 22 to the USB end", lambda b: f"{b.last_pin_mm:.2f}"),
        row("Sockets", lambda b: f"{len(b.sockets)} × {b.connector}"),
        row("Socket for the laptop", lambda b: f"{b.native.label}, " + ("left" if b.native.x_mm < 0 else "right" if b.native.x_mm else "middle")
            + (f", {abs(b.native.x_mm):.2f} from the middle{basis(b, 'sockets')}" if b.native.x_mm else "")),
        row("Socket, wide × deep × high", lambda b: "{:.1f} × {:.1f} × {:.1f}".format(*b.socket_mm) + basis(b, "socket_mm")
            + (", height assumed" if "socket height" in b.assumed else "")),
        row("Socket past the board's end", lambda b: f"{b.socket_lip_mm:g}{basis(b, 'socket_lip_mm')}"),
        row("Mounting holes", lambda b: "four, Ø {:g}, {:g} from both edges".format(*b.holes_mm) if b.holes_mm else "none"),
        row("Light", lambda b: f"GPIO {b.light_gpio}"),
        row("Regulator", lambda b: b.regulator_type),
        row("USB-to-UART chip", lambda b: b.uart_chip),
        row("5V pin", lambda b: b.five_volt),
        row("Free breadboard hole", lambda b: "beside every pin" if b.free_holes[1] else "beside J1 only"),
        row("Its tray, long × wide", lambda b: "{:.2f} × {:.0f}".format(*config.ESP32_TRAY.size_mm(b))),
        "",
        "## Pins",
        "",
        "All three makers use the same order on both headers, so the wiring never changes. Pin 1 is at the antenna.",
        "",
        "| Pin | Name | Used for |",
        "| --- | --- | --- |",
        *(f"| {pin} | {_pin_name(pin)} | {uses[pin][0]} |" for pin in
          sorted(uses, key=lambda p: (p[:2], int(p[3:])))),
        "",
        "- **J1-21 is 5 V on every board, right beside GND.** Cap it before you wire anything. On the "
        "DevKitC-1 and the Waveshare it carries 5 V whenever USB is plugged in. On the YD-ESP32-S3 it is an input behind "
        "a diode, unless its IN-OUT pads are bridged. Treat it as live on all of them.",
        "- The YD board also has pads marked USB-OTG on its back. Leave them open: bridged, they send 5 V back "
        "to the laptop.",
        "- GPIO 35 to 37 are on the headers, but the module's own memory uses them. Leave them open.",
        "- **The socket for the laptop is on the left of the YD board and on the right of the DevKitC-1.** Read the print.",
        "",
        "## On a breadboard",
        "",
        "The outer columns of a breadboard are 27.94 apart. Rows 22.86 apart leave a free column on both sides. "
        "Rows 25.40 apart (YD-ESP32-S3) leave one on one side only.",
        "",
        "- Put J1 in column i. Column j beside it stays free, and most wires go there.",
        "- J3 then stands in column a. Only its three ground pins are used. Before the board goes in, lay flat jumpers under "
        "it: from J3-21 to four rows past it, from J3-22 to two rows past it (both towards the USB end), "
        "and from J3-1 to two rows past it (towards the antenna, for Path C only). The wires go into those rows.",
        "",
        "## The antenna",
        "",
        f"Espressif asks for {config.WROOM.antenna_clear_mm:g} mm of free space round it. The rig sends everything over USB and needs no "
        "radio, so this is good practice here, not a condition. The tray has only plastic near it: two corner "
        "stops that end below the antenna, and no hook. The wires to pins 1 and 2 cannot keep that distance on any board.",
        "",
    ]  # fmt: skip
    for key, b in boards:
        lines += [
            f"## {b.name}",
            "",
            f"![{b.name}: sizes and pins](../schematics/esp32-{key}.svg)",
            "",
            f"![The tray for the {b.name}](../schematics/esp32-tray-{key}.svg)",
            "",
            f"Maker's files: {b.source}",
            "",
        ]
    return "\n".join(lines)


@lru_cache
def schematic_files() -> dict[str, str]:
    """File name to exact expected content, for writing and for the drift test."""
    from .drawings import drawing_files  # it builds on this module

    return {
        "path-a-mems-spi.svg": _circuit_a(),
        "path-b-piezo-audio.svg": _circuit_b(),
        "path-c-piezo-adc.svg": _circuit_c(),
        "buttons-and-sync.svg": _controls(),
        "audio-one-box.svg": _audio_one_box(),
        "audio-small-box.svg": _audio_small_box(),
        "audio-two-input.svg": _audio_two_input(),
        "sensor-placement.svg": _placement(),
        "sensor-board.svg": _sensor_board(),
        "sensor-piezo.svg": _sensor_piezo(),
        **reference_files(),
        **audio_box_files(),
        **{f"esp32-{key}.svg": _esp32_board(key) for key in config.ESP32_BOARDS},
        **{f"esp32-tray-{key}.svg": _esp32_tray(key) for key in config.ESP32_BOARDS},
        **drawing_files(),
    }


def write_schematics(
    directories: tuple[Path, ...] = (SCHEMATICS_DIR, SITE_DIAGRAMS_DIR),
) -> list[Path]:
    """Regenerate the drawings, also for the web page, and the iPhone table."""
    SPEC_PATH.write_text(spec_table(), encoding="utf-8", newline="\n")
    PHONE_DATA_PATH.write_text(phone_data(), encoding="utf-8", newline="\n")
    AUDIO_SPEC_PATH.write_text(audio_box_table(), encoding="utf-8", newline="\n")
    SENSORS_PATH.write_text(_sensor_page(), encoding="utf-8", newline="\n")
    ESP32_PATH.write_text(esp32_page(), encoding="utf-8", newline="\n")
    from .drawings import INDEX_DATA_PATH, INDEX_PATH, index_data, index_page

    INDEX_PATH.write_text(index_page(), encoding="utf-8", newline="\n")
    INDEX_DATA_PATH.write_text(index_data(), encoding="utf-8", newline="\n")
    paths = [
        SPEC_PATH,
        PHONE_DATA_PATH,
        AUDIO_SPEC_PATH,
        SENSORS_PATH,
        ESP32_PATH,
        INDEX_PATH,
        INDEX_DATA_PATH,
    ]
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        for name, text in schematic_files().items():
            path = directory / name
            path.write_text(text, encoding="utf-8", newline="\n")
            paths.append(path)
    return paths
