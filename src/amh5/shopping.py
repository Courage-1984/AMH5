"""What to buy for each build, and which sizes have to be measured before anything is printed.

Everything that sits on one of the small boards is counted from ``BOARD_LAYOUTS``, so a part that is
added there is on the list as well. The rest is listed here. The page shows it all in "My build", and
``hardware/bom/SHOPPING_LIST.md`` is made from it. ``BOM.md`` holds the reasons, and where to buy.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

from . import config
from .config import (
    ADAPTER,
    AUDIO_BOXES,
    AUDIO_SETUPS,
    BOARD_LAYOUTS,
    BUILDS,
    CRADLE,
    ESP32_BOARDS,
    ESP32_TRAY,
    PARTS,
    PRINTS,
    PROJECT_ROOT,
    AudioSetupName,
    Build,
    BuildName,
)
from .geometry import board_parts, has_board

__all__ = [
    "ITEMS",
    "MEASURES",
    "count",
    "shopping_data",
    "shopping_files",
    "shopping_page",
    "write_shopping",
]

SHOPPING_PAGE = PROJECT_ROOT / "hardware" / "bom" / "SHOPPING_LIST.md"
SEEN = "29/12/2026"  # when the prices were looked up
GROUPS = (
    "Main parts",
    "Sensors",
    "Small parts",
    "Boards and sockets",
    "Leads and wire",
    "Foam, tape and screws",
    "Printing",
    "Tools",
)


@dataclass(frozen=True)
class Item:
    """One line of the list. *quantity* gives how many a build needs: 0 leaves the line out."""

    key: str
    group: str
    name: str
    spec: str
    quantity: Callable[[Build], int]
    #: How it is counted, when "1" alone would say too little: a length, a roll, a pair.
    unit: str = ""
    note: str = ""
    #: How many to buy where a spare is wise. 0: as many as are needed.
    buy: int = 0
    #: What shops asked, with the date in ``SEEN``. Empty: no price was found.
    price: str = ""
    #: The owner has it already.
    have: bool = False
    #: Not every rig needs it, so it does not count as missing.
    optional: bool = False
    #: Its entry on the page.
    part: str = ""


def _on_boards(build: Build) -> Counter[tuple[str, str]]:
    """The parts on this build's boards, as (key in PARTS, value)."""
    return Counter(
        (p.part, p.value)
        for key in BOARD_LAYOUTS
        if has_board(key, build)
        for p in board_parts(key, build)
    )


def _board(part: str, value: str | None = None) -> Callable[[Build], int]:
    """As many as the boards hold."""
    return lambda b: sum(
        n for (key, v), n in _on_boards(b).items() if key == part and value in (None, v)
    )


def _always(number: int = 1) -> Callable[[Build], int]:
    return lambda _: number


def _when(test: Callable[[Build], bool], number: int = 1) -> Callable[[Build], int]:
    return lambda b: number if test(b) else 0


def _two(b: Build) -> bool:
    return b.audio is AudioSetupName.TWO_INPUT


def _small(b: Build) -> bool:
    return b.audio is AudioSetupName.SMALL_BOX


def _one(b: Build) -> bool:
    return b.audio is AudioSetupName.ONE_BOX


def _path_c(b: Build) -> bool:
    return b.piezo_path == "C"


def _card(b: Build) -> bool:
    return b.sound_card


def _rand(low: int, high: int) -> str:
    return f"R{low:,}–R{high:,}"


def _box(key: str, setup: AudioSetupName, test: Callable[[Build], bool], note: str) -> Item:
    low, high = AUDIO_SETUPS[setup].price_zar
    name = AUDIO_BOXES[key].name
    return Item(
        key, "Main parts", name, note, _when(test), price=_rand(low, high), part=key
    )  # fmt: skip


def _resistor(value: str, first: str) -> Item:
    return Item(
        f"r_{value.replace(' ', '').replace('Ω', 'ohm').lower()}",
        "Small parts",
        f"Resistor {value}",
        "Yageo MFR-25, 1/4 W, 1 %: five colour bands",
        _board("resistor", value),
        note="Sold by ten or more",
        part=first,
    )


def _perfboard(key: str, title: str, part: str) -> Item:
    layout = BOARD_LAYOUTS[key]
    across, along = sorted(layout.size_mm, reverse=True)
    holes = sorted((len(layout.columns), layout.rows), reverse=True)
    return Item(
        f"perfboard_{key}",
        "Boards and sockets",
        f"Perfboard: {title}",
        f"2.54 mm pitch, cut to {across:g} × {along:g} mm: {holes[0]} × {holes[1]} holes",
        lambda b: int(has_board(key, b)),
        note="All pieces come from one large sheet",
        part=part,
    )


def _standing(b: Build) -> int:
    """The prints that stand on the desk, on four rubber feet each."""
    return 4 * sum(
        name in b.prints
        for name in ("phone_cradle", "electronics_base", "button_pod", "mixer_tray", "card_tray")
    )


def _screws(b: Build) -> int:
    """One for each tray on the electronics base, two for the arm."""
    return 2 + sum(name in b.prints for name in ("hub_tray", "esp32_tray", "path_c_tray"))


ITEMS: tuple[Item, ...] = (
    Item("phone", "Main parts", "iPhone 14 Plus", "Without a case", _always(), have=True, part="phone"),
    Item("laptop", "Main parts", "Laptop with Windows", "Records motion and sound", _always(), have=True, part="laptop"),
    Item("lightning_adapter", "Main parts", "Lightning to 3.5 mm adapter", "Apple's own. No longer made, so look after it", _always(), have=True, part="lightning_adapter"),
    Item("esp32", "Main parts", "ESP32-S3-N16R8 board", "YD-ESP32-S3, DevKitC-1 or Waveshare DEV-KIT, with its pins soldered on", _always(), note="Choose before printing: each has its own tray", part="esp32"),
    _box("umc202hd", AudioSetupName.TWO_INPUT, _two, "With its USB cable"),
    _box("uca222", AudioSetupName.SMALL_BOX, _small, "Its USB cable is fixed to it"),
    _box("umc404hd", AudioSetupName.ONE_BOX, _one, "With its own power supply"),
    Item("soundcard", "Main parts", "USB sound card", "StarTech ICUSBAUDIOB: pink mic jack, 48 kHz", _when(_card), part="soundcard"),
    Item("usb_hub", "Main parts", "Powered USB hub", "Only if the laptop has too few ports", _always(), "if needed", note="Needs 2 ports, or 3 with the sound card", optional=True),
    Item("adxl345", "Sensors", "Accelerometer board", "ADXL345: Adafruit 1231, with two rows of holes", _always(), part="mems"),
    Item("piezo", "Sensors", "Piezo disc, 27 mm", "Murata 7BB-27-4, or PUI Audio AB2746B. Never a buzzer", _always(), buy=2, note="Murata has stopped making it", part="piezo"),
    Item("mount_tape", "Sensors", "Thin removable tape", "Clear, double-sided, about 0.15 mm: 3M 9425 or alike", _always(), "roll", part="mount_tape"),
    Item("kapton", "Sensors", "Polyimide tape (Kapton)", "One layer, under the accelerometer board", _always(), "roll", part="mems"),
    _resistor("220 Ω", "r10"),
    _resistor("1 kΩ", "r7"),
    _resistor("10 kΩ", "r6"),
    _resistor("1 MΩ", "r1"),
    Item("c1", "Small parts", "Capacitor C1, 1 µF film", "WIMA MKS 2, 63 V, legs 5 mm apart", _board("c1"), part="cap_1uf"),
    Item("c2", "Small parts", "Capacitor C2, 10 µF ceramic", "KEMET C324C106K3R5TA, at most 4.1 mm thick", _board("c2"), part="c2"),
    Item("c3", "Small parts", "Capacitor C3, 100 nF ceramic", "Vishay K104K15X7RF5TL2", _board("c3"), part="c3"),
    Item("fuse", "Small parts", "Fuse F1, resettable", "Bourns MF-R005: holds 50 mA", _board("fuse"), buy=2, part="f1"),
    Item("signal_diode", "Small parts", "Diode 1N4148", "D3 and D4, across the piezo", _board("signal_diode"), part="d3"),
    Item("bat54s", "Small parts", "Clamping diodes BAT54S", "Two in one SOT-23, on an adapter board", _when(_path_c), note="Not final. Compare it with a BAV199", part="d1"),
    Item("led", "Small parts", "LED, 3 mm green", "Kingbright WP710A10GD", _board("led"), part="status_led"),
    Item("button", "Small parts", "Tactile switch with cap", "12 × 12 mm, soft or silent: a click would be recorded", _board("button"), part="button_sync"),
    Item("cap_5v", "Small parts", "Cap for the 5V pin", "Heat-shrink, or an empty jumper housing", _always(), part="esp32_5v"),
    Item("hub_breadboard", "Boards and sockets", "Mini breadboard", "170 points, 47 × 35 mm", _always(), part="hub_breadboard"),
    _perfboard("hub", "the hub", "sensor_hub"),
    _perfboard("sync", "the sync board", "control_board"),
    _perfboard("pod", "the button pod", "pod_board"),
    _perfboard("mixer", "the mixer", "mixer_board"),
    _perfboard("path_c", "Path C", "pathc_circuit"),
    Item("xh6", "Boards and sockets", "Plug and socket, 6-way", "JST XH, 2.5 mm, side-entry header", _board("sensor_connector", "6-way"), "pair", buy=2, part="sensor_connector"),
    Item("xh2", "Boards and sockets", "Plug and socket, 2-way", "JST XH, 2.5 mm, side-entry header", _board("sensor_connector", "2-way"), "pair", buy=2, part="sensor_connector"),
    Item("xh4", "Boards and sockets", "Plug and socket, 4-way", "JST XH, 2.5 mm, side-entry header", _board("pod_connector", "4-way"), "pair", buy=2, part="pod_plug"),
    Item("mini_socket", "Boards and sockets", "Socket, 3.5 mm", "Same Sky SJ1-3523N", _board("sync_socket"), part="sync_socket"),
    Item("board_feet", "Boards and sockets", "Nylon feet, 3 mm high", "Four under each soldered board", lambda b: 4 * sum(has_board(key, b) for key in BOARD_LAYOUTS)),
    Item("wire_bare", "Boards and sockets", "Bare tinned wire", "0.5 to 0.6 mm, for the links under the boards", _always(), "1 m"),
    Item("phone_lead", "Leads and wire", "Phone lead", "3.5 mm stereo plug at both ends, shielded, 0.75 to 1 m", _when(lambda b: not _one(b)), price="about R34", note="Label it PHONE", part="phone_lead"),
    Item("phone_y_lead", "Leads and wire", "Phone lead: a Y", "3.5 mm stereo to two 6.35 mm mono plugs, shielded, 1 to 2 m", _when(_one), part="phone_lead"),
    Item("jack_lead", "Leads and wire", "Lead, 6.35 mm mono plug to plug", "Shielded, about 1.5 m. Cut it in two", _when(_two), note="The short end goes to input 1, the rest from the hub to input 2", part="jack_plugs"),
    Item("jack_bare", "Leads and wire", "Lead, 6.35 mm mono plug to bare ends", "Shielded, under 1 m", _when(_one), part="jack_plugs"),
    Item("rca_bare", "Leads and wire", "Lead, RCA plug to bare ends", "Shielded, cut to about 15 cm", _when(_small), part="rca_plugs"),
    Item("sync_mini", "Leads and wire", "Sync lead", "3.5 mm plug at both ends, shielded, 0.5 to 1 m", _when(_two), note="Label it SYNC. Mono or stereo both work", part="sync_lead"),
    Item("sync_rca", "Leads and wire", "Sync lead", "3.5 mm mono plug to RCA, shielded, 1 to 2 m", _when(_small), part="sync_lead"),
    Item("sync_jack", "Leads and wire", "Sync lead", "3.5 mm mono to 6.35 mm mono plug, shielded, 1 to 2 m", _when(_one), part="sync_lead"),
    Item("trs_plug", "Leads and wire", "3.5 mm plug with screw terminals", "Adafruit 2790", _when(_card), part="trs_plug"),
    Item("mic_cable", "Leads and wire", "Thin shielded cable", "One core, under 1 m, from the hub to the screw plug", _when(_card), "1 m", part="wires_b"),
    Item("wire_30", "Leads and wire", "Silicone wire, thin", "28 to 30 AWG, stranded, six colours", _always(), "1 m each", part="wires_a"),
    Item("wire_26", "Leads and wire", "Silicone wire", "26 to 28 AWG, stranded, six colours", _always(), "1 m each", part="wires_a"),
    Item("pod_cable", "Leads and wire", "Soft four-core cable", "26 to 28 AWG, for the button pod", _always(), "0.5 m", part="pod_lead"),
    Item("usb_cable", "Leads and wire", "USB cable that carries data", "1 m or less. USB-C, or Micro-USB for the DevKitC-1", _always(), note="Plug body at most 12 × 18 mm", part="usb_cable"),
    Item("foam_soft", "Foam, tape and screws", "Very soft foam", "Open-cell, CV40 of 3 to 4 kPa, at least 15 mm thick, 200 × 200 mm", _always(), "sheet", buy=2, note="Buy two kinds and test them", part="cradle_pads"),
    Item("foam_block", "Foam, tape and screws", "Acoustic foam", "Open-cell, 20 to 30 mm thick, for the reference rig", _always(), "sheet", part="foam"),
    Item("cloth", "Foam, tape and screws", "Microfibre cloth", "Clean, without lint", _always(), part="cloth"),
    Item("foam_tape", "Foam, tape and screws", "Thin foam tape", "Single-sided, about 1.6 mm thick and 10 mm wide", _always(), "roll", part="module_foam"),
    Item("hook_loop", "Foam, tape and screws", "Hook-and-loop tape", "The kind that sticks to itself. Cut into strips 4 mm wide", _always(), "0.5 m", part="cable_clips"),
    Item("rubber_feet", "Foam, tape and screws", "Rubber feet", "Self-adhesive, 8 mm wide, 3 mm high", _standing, buy=25, part="cradle_feet"),
    Item("screw_m3x6", "Foam, tape and screws", "Nylon screw M3 × 6, cheese head", "Never steel", _screws, buy=10, part="hub_tray"),
    Item("screw_m3x8", "Foam, tape and screws", "Nylon screw M3 × 8, countersunk", "One for each hatch button", _always(2), buy=10, part="hatch_buttons"),
    Item("screw_steel", "Foam, tape and screws", "Steel screw M3 × 8", "Only to cut the threads: in once, and out again", _always()),
    Item("petg", "Printing", "PETG filament", "About 1 kg, for the prints and their test pieces. Dried before use", _always(), "spool", price="R250–R350", note="Clear Creality PETG is at hand", part="cradle_shell"),
    Item("pla", "Printing", "PLA filament", "For the sensor jig only. Test pieces are printed in the plastic of the final part", _always(), "a little", have=True, part="sensor_jig"),
    Item("callipers", "Tools", "Callipers", "To 0.1 mm or better", _always()),
    Item("multimeter", "Tools", "Multimeter", "With a beeper", _always()),
    Item("iron", "Tools", "Soldering iron and solder", "", _always()),
    Item("scale", "Tools", "Kitchen scale", "For the foam test: 370 g", _always()),
    Item("cutters", "Tools", "Fine saw, sharp knife, side cutters", "For boards, foam and wires", _always()),
    Item("screwdriver", "Tools", "Small screwdriver", "", _always()),
)  # fmt: skip


def count(item: Item, build: BuildName) -> int:
    """How many of it this build needs."""
    return item.quantity(BUILDS[build])


# --------------------------------------------------------------------------- #
# What to measure
# --------------------------------------------------------------------------- #

#: How much smaller than drawn a part may be before it rattles in its print, per size.
LOOSE_MM = 0.8


@dataclass(frozen=True)
class Size:
    """One size of a part. Between *low* and *high* its print fits. None: no print depends on it."""

    name: str
    assumed: float
    low: float | None = None
    high: float | None = None


@dataclass(frozen=True)
class Measure:
    """A part to measure, with the prints that it has to fit."""

    key: str
    name: str
    sizes: tuple[Size, ...]
    how: str = ""
    prints: tuple[str, ...] = ()
    #: The builds that have it. Empty: all.
    builds: tuple[str, ...] = ()
    #: The ESP32-S3 board that it belongs to, if any.
    board: str = ""


def _held(name: str, size: float, play: float) -> Size:
    """A size between two stops that stand *play* away on both sides. 0.1 mm of it has to stay."""
    return Size(name, size, round(size - LOOSE_MM, 2), round(size + 2 * play - 0.1, 2))


def _free(names: str, sizes: tuple[float, ...]) -> tuple[Size, ...]:
    return tuple(Size(n, s) for n, s in zip(names.split(", "), sizes, strict=True))


def _esp32(key: config.Esp32BoardName) -> Measure:
    board, tray = ESP32_BOARDS[key], ESP32_TRAY
    long, wide, thick = board.size_mm
    return Measure(
        f"esp32_{key.value}",
        f"ESP32-S3 board: {board.name}",
        (
            _held("Length", long, tray.play_mm),
            # The hooks reach over its edges, so a narrow board slips out from under them.
            Size("Width", wide, round(wide - tray.lip_mm + 0.05, 2), round(wide + 2 * tray.hook_play_mm, 2)),
            Size("Thickness", thick, round(thick - 0.2, 2), round(thick + 0.1, 2)),
            Size("Between the rows of pins", board.row_spacing_mm),
        ),
        "The bare board, without its sockets. For the rows, from the middle of one pin to the middle of the other",
        ("esp32_tray",),
        board=key.value,
    )  # fmt: skip


def _usb_plug() -> Measure:
    tray = ESP32_TRAY
    wide, long, high = tray.plug_mm
    # From the board's edge back to the cable's tie, less the way that the plug has to come out.
    room = tray.usb_end_mm - tray.tie_mm - CRADLE.tie_slot_mm[0] / 2 - tray.plug_shell_mm
    return Measure(
        "usb_plug",
        "USB plug at the ESP32-S3",
        (
            Size("Width of its body", wide, None, 2 * tray.plug_half_mm),
            Size("Length of its body", long, None, round(room, 1)),
            Size("Height of its body", high),
        ),
        "The plastic body only, without the metal",
        ("esp32_tray",),
    )


_CARD = (BuildName.UCA222_CARD.value,)


def _measures() -> tuple[Measure, ...]:
    play, jig = CRADLE.board_play_mm, CRADLE.jig_gap_mm
    bread, card, plug = (PARTS[k].size_mm for k in ("hub_breadboard", "soundcard", "trs_plug"))
    mems, disc = PARTS["adxl345"].size_mm, PARTS["piezo"].size_mm
    low, high = ADAPTER.overall_range_mm
    lead, longest = ADAPTER.lead_plug_mm
    xh, mini, switch = (PARTS[k].size_mm for k in ("sensor_connector", "sync_socket", "button"))
    names = "Length, Width, Height"
    boxes = [
        Measure(key, AUDIO_BOXES[key].name, _free(names, PARTS[key].size_mm), builds=builds)
        for key, builds in (
            ("umc202hd", (BuildName.UMC202HD.value,)),
            ("uca222", (BuildName.UCA222_ESP32.value, *_CARD)),
            ("umc404hd", (BuildName.UMC404HD.value,)),
        )
    ]
    return (
        *(_esp32(key) for key in ESP32_BOARDS),
        _usb_plug(),
        Measure("adxl345", "Accelerometer board", (_held("Length", mems[0], jig), _held("Width", mems[1], jig), Size("Height", mems[2])), "Height with its parts, without wires", ("sensor_jig",)),
        Measure("piezo", "Piezo disc", (_held("Across", disc[0], jig), Size("Thickness", disc[2])), "Before its leads are soldered on", ("sensor_jig",)),
        Measure("hub_breadboard", "Mini breadboard", (_held("Length", bread[0], play), _held("Width", bread[1], play), Size("Height", bread[2])), "", ("hub_tray",)),
        Measure("lightning_adapter", "Lightning adapter", (Size("Length", ADAPTER.overall_mm, low, high), Size("Across its socket", ADAPTER.body_diameter_mm, 6.0, 8.0)), "Laid out straight, from the metal tip to the end of its socket", ("cradle_arm",)),
        Measure("lead_plug", "Plug of the phone lead", (Size("What sticks out of the adapter", lead, None, longest),), "Plugged in, without the cable", ("cradle_arm",)),
        Measure("soundcard", "USB sound card", (_held("Length", card[0], play), _held("Width", card[1], 0.3), Size("Height", card[2], card[2] - LOOSE_MM, card[2] + 0.1)), "Length with its USB plug", ("card_tray",), _CARD),
        # It stands 12 mm short of the tray's end, and its wires need 4 mm of that to turn.
        Measure("trs_plug", "Plug with screw terminals", (Size("Length", plug[0], None, plug[0] + 8), Size("Width", plug[1], None, plug[1] + 1.5), Size("Height", plug[2])), "", ("card_tray",), _CARD),
        # The hatch buttons turn between the floor and the desk.
        Measure("rubber_feet", "Rubber feet", (Size("Height", CRADLE.foot_mm, round(CRADLE.hatch_button_mm[2] + 0.6, 1), CRADLE.foot_mm + 1),), "Once stuck on", ("phone_cradle",)),
        Measure("foam_tape", "Thin foam tape", (Size("Thickness", CRADLE.foam_tape_mm, CRADLE.foam_tape_mm - 0.5, CRADLE.foam_tape_mm + 0.5),), "Pressed down as the board will press it", ("electronics_base", "mixer_tray")),
        Measure("mount_tape", "Mounting tape", (Size("Thickness", config.MOUNT_LAYER_MM, None, 0.3),), "Stack ten layers and divide by ten"),
        Measure("xh6", "6-way plug in its socket", _free(names, xh), "Joined"),
        Measure("mini_socket", "3.5 mm socket", _free(names, mini), "With its round nose"),
        Measure("button", "Tactile switch", _free(names, switch), "Without its cap"),
        *boxes,
    )  # fmt: skip


MEASURES: tuple[Measure, ...] = _measures()


# --------------------------------------------------------------------------- #
# What is made from it
# --------------------------------------------------------------------------- #


def shopping_data() -> dict:
    """For the page: every line with how many each build needs, and every size with its limits."""
    items = []
    for item in ITEMS:
        line = {k: v for k, v in item.__dict__.items() if k != "quantity"}
        items.append(line | {"needs": {b.value: count(item, b) for b in BUILDS}})
    return {
        "seen": SEEN,
        "groups": GROUPS,
        "items": items,
        "measures": [asdict(m) for m in MEASURES],
    }


def shopping_json() -> str:
    return json.dumps(shopping_data(), indent=1, ensure_ascii=False) + "\n"


def _cell(item: Item, build: BuildName) -> str:
    n = count(item, build)
    return "—" if not n else item.unit if item.unit and n == 1 else f"{n} {item.unit}".strip()


def shopping_page() -> str:
    """``SHOPPING_LIST.md``: one table for each group, one column for each build."""
    out = [
        "# Shopping list",
        "",
        "<!-- Generated by scripts/export_site_data.py from src/amh5/shopping.py. Do not edit by hand. -->",
        "",
        "What each build needs, for one rig. A dash means: do not buy it. The page's **My build** shows the same list for the",
        "build of your choice, with boxes to tick. Reasons, choices and shops are in the [parts list](BOM.md).",
        "",
        "Builds: "
        + ", ".join(
            f"**{i}** {b.title}{' (not recommended)' if b.not_recommended else ''}"
            for i, b in enumerate(BUILDS.values(), 1)
        )
        + f". Prices are what South African shops asked on {SEEN}.",
    ]
    for group in GROUPS:
        out += ["", f"## {group}", "", "| Item | What exactly | 1 | 2 | 3 | 4 | Notes |", "| --- | --- | --- | --- | --- | --- | --- |"]  # fmt: skip
        for item in ITEMS:
            if item.group != group:
                continue
            notes = [
                "You have it" if item.have else "",
                f"Buy {item.buy}" if item.buy else "",
                item.price,
                item.note,
            ]
            cells = " | ".join(_cell(item, b) for b in BUILDS)
            out.append(
                f"| {item.name} | {item.spec} | {cells} | {'. '.join(n for n in notes if n)} |"
            )
    out += [
        "",
        "## Prints",
        "",
        "Not bought but made: "
        + "; ".join(
            f"build {i}: {len(b.prints)} different prints" for i, b in enumerate(BUILDS.values(), 1)
        )
        + ". Measure the parts first: "
        + ", ".join(sorted({PRINTS[p].name.lower() for m in MEASURES for p in m.prints}))
        + " depend on them.",
        "",
    ]
    return "\n".join(out)


def shopping_files() -> dict[Path, str]:
    """File to exact expected content, for writing and for the test that nothing has drifted."""
    return {PROJECT_ROOT / "docs" / "data" / "shopping.json": shopping_json(), SHOPPING_PAGE: shopping_page()}  # fmt: skip


def write_shopping() -> list[Path]:
    """Write both, and return their paths."""
    files = shopping_files()
    for path, text in files.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    return list(files)
