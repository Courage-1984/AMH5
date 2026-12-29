"""Draws the wiring diagrams and the sensor placement as SVG, from ``config.py``.

Every wire is a route for one net of :data:`amh5.config.NETLIST`. :meth:`Sheet.check`
traces the drawn lines and refuses a sheet that joins anything the netlist does not, so
a diagram cannot disagree with the wiring the way a hand-drawn picture can.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
from itertools import pairwise
from pathlib import Path

from . import config
from .config import PHONE, PROJECT_ROOT, AudioSetupName, Circle, Material, Net, Rect

__all__ = [
    "SCHEMATICS_DIR",
    "SITE_DIAGRAMS_DIR",
    "Sheet",
    "resistor_bands",
    "schematic_files",
    "write_schematics",
]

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
    """The nets of one path, either common to both audio setups or special to *setup*."""
    return [net for net in config.NETLIST if net.path == path and net.setup == setup]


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
        "Path B with the small box: piezo to its own sound card",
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
        "Path C (optional): piezo to ESP32-S3 ADC",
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
        "Never connect Path B and Path C to the same piezo at once.",
    ])  # fmt: skip
    return sheet.svg(_nets("C"))


def _terminals(sheet: Sheet, x: float, side: str, pins: dict[str, tuple[float, str]]) -> None:
    """Named connection points down one side of a box. *side* is where the label goes."""
    shift, anchor = (-14, "end") if side == "left" else (14, "start")
    for pin, (y, label) in pins.items():
        sheet.pins[pin] = (x, y)
        sheet.text(x + shift, y + 5, label, bold=True, anchor=anchor)
        sheet.shapes.append(f'<circle cx="{x}" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')


def _controls() -> str:
    spec = config.CONTROLS
    sheet = Sheet(
        "Buttons, status light and sync pulse",
        "The same in both audio setups. All parts sit on the edge of the electronics bay.",
        980, 680,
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
    for name, y, title in (("sw1", 150, "SYNC button"), ("sw2", 210, "MARK button")):
        sheet.shapes.append(
            f'<path d="M400 {y}h30M430 {y}l36 -14M470 {y}h30" fill="none" stroke="{INK}" '
            f'stroke-width="2.5"/><circle cx="430" cy="{y}" r="3.5" fill="{INK}"/>'
            f'<circle cx="470" cy="{y}" r="3.5" fill="{INK}"/>'
        )
        sheet.pins |= {f"{name}.1": (400, y), f"{name}.2": (500, y)}
        series = {"sw1": "r14", "sw2": "r15"}[name]
        sheet.resistor(series, spec.button_series_ohms, (320, y), vertical=False)
        sheet.text(450, y - 20, title, anchor="middle", bold=True)
    sheet.resistor("r5", spec.led_resistor_ohms, (370, 270), vertical=False)
    sheet.shapes.append(
        f'<path d="M460 270h60" stroke="{INK}" stroke-width="2"/>'
        f'<path d="M479 258v24l22 -12z" fill="#2e8b3d"/>'
        f'<path d="M501 257v26" stroke="{INK}" stroke-width="3"/>'
    )
    sheet.pins |= {"led1.anode": (460, 270), "led1.cathode": (520, 270)}
    sheet.text(490, 248, "Green LED", anchor="middle", bold=True)
    sheet.resistor("r6", spec.pulse_series_ohms, (370, 340), vertical=False)
    sheet.resistor("r7", spec.pulse_shunt_ohms, (660, 420), vertical=True)
    sheet.box(780, 265, 160, 275, "SYNC socket", "3.5 mm, on the cradle")
    _terminals(sheet, 780, "right", {
        "sync.tip": (340, "Tip"), "sync.sleeve": (pulse_ground, "Sleeve"),
    })  # fmt: skip
    sheet.routes = {
        "BTN_SYNC": [[(260, 150), (280, 150)]],
        "BTN_SYNC_S": [[(360, 150), (400, 150)]],
        "BTN_MARK": [[(260, 210), (280, 210)]],
        "BTN_MARK_S": [[(360, 210), (400, 210)]],
        "LED": [[(260, 270), (330, 270)]],
        "LED_A": [[(410, 270), (460, 270)]],
        "PULSE": [[(260, 340), (330, 340)]],
        "SYNC": [[(410, 340), (780, 340)], [(660, 340), (660, 380)]],
        "GND_BTN": [
            [(500, 150), (580, 150), (580, ground), (260, ground)],
            [(500, 210), (580, 210)],
            [(520, 270), (580, 270)],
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
        "Input 3 accepts about 0.5 V. If taps clip, press its PAD button.",
        "Use a shielded cable from the hub to input 3. D3 and D4 hold a knock to about 1 V.",
    ])  # fmt: skip
    return sheet.svg([n for n in config.NETLIST if n.setup is AudioSetupName.ONE_BOX])


def _audio_small_box() -> str:
    setup = config.AUDIO_SETUPS[AudioSetupName.SMALL_BOX]
    sheet = Sheet(
        f"Audio, small box: {setup.model}",
        "Phone sound on the left channel, sync pulse on the right. The piezo has its own drawing.",
        1120, 580,
    )  # fmt: skip
    _phone_plug(sheet, 90, (150, 220, 290))
    # The lead's other plug goes into the mixer's socket.
    sheet.box(300, 90, 70, 240, "Plug")
    ends = {"tip": (150, "Tip"), "ring": (220, "Ring"), "sleeve": (290, "Sleeve")}
    for name, (y, _) in ends.items():
        sheet.pins[f"mixer_plug.{name}"] = (300, y)
        sheet.shapes.append(f'<circle cx="300" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
    sheet.shapes.append(
        f'<rect x="376" y="90" width="330" height="240" rx="8" fill="#fbf6ea" stroke="{MUTED}" '
        f'stroke-width="1.5" stroke-dasharray="7 5"/>'
    )
    sheet.text(541, 114, "Mixer box", size=14, anchor="middle", bold=True)
    for name, (y, text) in ends.items():
        sheet.pins[f"mixer_in.{name}"] = (440, y)
        sheet.text(430, y + 5, text, anchor="end", bold=True)
        sheet.shapes.append(f'<circle cx="440" cy="{y}" r="5" fill="#fff" stroke="{INK}"/>')
    sheet.pins["mixer.gnd"] = (620, 290)
    sheet.resistor("r8", config.PHONE_MIX_OHMS, (540, 150), vertical=False)
    sheet.resistor("r9", config.PHONE_MIX_OHMS, (540, 220), vertical=False)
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
    sheet.routes = {
        "PHONE_L": [[(230, 150), (300, 150)]],
        "PHONE_R": [[(230, 220), (300, 220)]],
        "PHONE_GND": [[(230, 290), (300, 290)]],
        "MIX_L": [[(440, 150), (500, 150)]],
        "MIX_R": [[(440, 220), (500, 220)]],
        "PHONE_MIX": [[(580, 150), (650, 150), (650, 220), (580, 220)], [(650, 185), (780, 185)]],
        "MIX_GND": [[(440, 290), (780, 290)]],
        "SYNC_SMALL": [[(230, 410), (780, 410)]],
        "SYNC_GND_SMALL": [[(230, 445), (780, 445)]],
        "USB_UCA": [[(980, 280), (1015, 280)]],
    }
    sheet.text(265, 84, "shielded lead", size=12, anchor="middle")
    sheet.notes(30, 510, [
        "R8 and R9 mix left and right, so both are heard. Never join Tip and Ring directly.",
        "The piezo's sound card runs on its own clock: the physical Start and End taps stay essential.",
    ])  # fmt: skip
    skip = {n.name for n in _nets("B", AudioSetupName.SMALL_BOX)}
    return sheet.svg([
        n for n in config.NETLIST if n.setup is AudioSetupName.SMALL_BOX and n.name not in skip
    ])  # fmt: skip


def _placement() -> str:
    place, scale, left, top = config.PLACEMENT_A, 4.0, 60, 90
    sheet = Sheet(
        f"Sensor placement {place.name}, seen from the rear",
        "To scale. The camera is at the top left. All sizes are in millimetres.",
        980, 780,
    )  # fmt: skip

    def outline(shape: Rect | Circle, style: str, radius: float = 0) -> None:
        if isinstance(shape, Circle):
            sheet.shapes.append(
                f'<circle cx="{left + shape.x_mm * scale:g}" cy="{top + shape.y_mm * scale:g}" '
                f'r="{shape.diameter_mm / 2 * scale:g}" {style}/>'
            )
            return
        sheet.shapes.append(
            f'<rect x="{left + shape.x_min_mm * scale:g}" y="{top + shape.y_min_mm * scale:g}" '
            f'width="{(shape.x_max_mm - shape.x_min_mm) * scale:g}" '
            f'height="{(shape.y_max_mm - shape.y_min_mm) * scale:g}" rx="{radius}" {style}/>'
        )

    def callout(x_mm: float, y_mm: float, y: float, title: str, lines: list[str]) -> None:
        x0, y0 = left + x_mm * scale, top + y_mm * scale
        sheet.shapes.append(
            f'<path d="M{x0:g} {y0:g}L420 {y:g}H436" fill="none" stroke="{MUTED}"/>'
            f'<circle cx="{x0:g}" cy="{y0:g}" r="3" fill="{INK}"/>'
        )
        sheet.text(444, y + 5, title, size=15, bold=True)
        for i, line in enumerate(lines):
            sheet.text(444, y + 25 + i * 18, line, ink=MUTED)

    # The phone's outline: a smooth curve through Apple's points in each corner, straight between.
    w, h, corner = PHONE.width_mm, PHONE.length_mm, PHONE.corner_profile_mm
    body = ""
    for points in (
        [(x, y) for x, y in corner],
        [(w - x, y) for x, y in reversed(corner)],
        [(w - x, h - y) for x, y in corner],
        [(x, h - y) for x, y in reversed(corner)],
    ):
        p = [(left + x * scale, top + y * scale) for x, y in points]
        p = [p[0], *p, p[-1]]
        body += f"{'L' if body else 'M'}{p[1][0]:g} {p[1][1]:g}"
        for a, b, c, d in zip(p, p[1:], p[2:], p[3:], strict=False):
            body += (
                f"C{b[0] + (c[0] - a[0]) / 6:.1f} {b[1] + (c[1] - a[1]) / 6:.1f} "
                f"{c[0] - (d[0] - b[0]) / 6:.1f} {c[1] - (d[1] - b[1]) / 6:.1f} {c[0]:g} {c[1]:g}"
            )
    body = f'<path d="{body}Z"'
    sheet.shapes.append(f'{body} fill="{PANEL}" stroke="{INK}" stroke-width="2"/>')
    sheet.shapes.append(f'<clipPath id="body">{body}/></clipPath>')
    sheet.shapes.append('<g clip-path="url(#body)">')
    for zone in config.KEEP_OUTS:
        if Material.METAL in zone.forbids:
            outline(zone.shape, 'fill="#d32f2f" fill-opacity="0.13"')
    sheet.shapes.append("</g>")
    lra = PHONE.taptic_engine
    magsafe = next(z.shape for z in config.KEEP_OUTS if z.name == "magsafe_inner")
    outline(magsafe, f'fill="none" stroke="{MUTED}" stroke-dasharray="6 5"')
    outline(lra, 'fill="#1f6fd6" fill-opacity="0.35" stroke="#1f6fd6"', 4)
    outline(place.mems, 'fill="#2e8b3d" fill-opacity="0.3" stroke="#2e8b3d" stroke-width="2"', 4)
    outline(place.piezo, 'fill="#d9b44a" fill-opacity="0.5" stroke="#8a6d10" stroke-width="2"')

    mems_x = (place.mems.x_min_mm + place.mems.x_max_mm) / 2
    mems_y = (place.mems.y_min_mm + place.mems.y_max_mm) / 2
    lra_y = (lra.y_min_mm + lra.y_max_mm) / 2
    bottom = PHONE.length_mm
    callout(magsafe.x_mm + 20, magsafe.y_mm - 20, 290, "MagSafe zone", [
        "Keep metal and magnets out.",
    ])  # fmt: skip
    callout(72, 9, 130, "Red areas: no metal", ["From Apple's drawing: antennas and camera."])
    callout(place.mems.x_max_mm - 2, place.mems.y_min_mm + 2, 400, "MEMS board", [
        f"Centre {mems_x:g} from the camera side, {bottom - mems_y:.1f} from the bottom edge.",
        f"Drawn {place.mems.x_max_mm - place.mems.x_min_mm:g} × "
        f"{place.mems.y_max_mm - place.mems.y_min_mm:g}. Measure the real board.",
    ])  # fmt: skip
    callout(lra.x_max_mm - 1, lra_y, 530, "Taptic Engine (inside the phone)", [
        f"Centre about {bottom - lra_y:.0f} from the bottom edge, ±2.",
        "Scaled from Apple's repair photo, not measured.",
    ])  # fmt: skip
    callout(place.piezo.x_mm + 4, place.piezo.y_mm + 12, 700, "Piezo disc", [
        f"{place.piezo.diameter_mm:g} mm. Centre {place.piezo.x_mm:g} from the camera side,",
        f"{bottom - place.piezo.y_mm:.1f} from the bottom edge.",
        "A 35 mm disc does not fit beside the MEMS board.",
    ])  # fmt: skip
    sheet.text(left, top + bottom * scale + 30,
               f"Phone {PHONE.width_mm:g} × {PHONE.length_mm:g}", ink=MUTED)  # fmt: skip
    return sheet.svg()


def schematic_files() -> dict[str, str]:
    """File name to exact expected content, for writing and for the drift test."""
    return {
        "path-a-mems-spi.svg": _circuit_a(),
        "path-b-piezo-audio.svg": _circuit_b(),
        "path-c-piezo-adc.svg": _circuit_c(),
        "buttons-and-sync.svg": _controls(),
        "audio-one-box.svg": _audio_one_box(),
        "audio-small-box.svg": _audio_small_box(),
        "sensor-placement.svg": _placement(),
    }


def write_schematics(
    directories: tuple[Path, ...] = (SCHEMATICS_DIR, SITE_DIAGRAMS_DIR),
) -> list[Path]:
    """Regenerate the drawings, also for the web page, and return their paths."""
    paths = []
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        for name, text in schematic_files().items():
            path = directory / name
            path.write_text(text, encoding="utf-8", newline="\n")
            paths.append(path)
    return paths
