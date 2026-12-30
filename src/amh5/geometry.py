"""Rig geometry helpers: frame conversion, clearances and the data export.

The numbers live in :mod:`amh5.config`. This module turns them into the scene frame,
checks placements against Apple's keep-out zones, and writes the JSON that
``docs/index.html`` loads, so that the page never repeats a constant by hand.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

from . import config
from .config import PHONE, PROJECT_ROOT, Circle, KeepOut, Material, Rect, SensorPlacement

__all__ = [
    "BODY",
    "DATA_DIR",
    "GLASS_IN",
    "PLATEAU",
    "PLATEAU_TOP",
    "WALL",
    "clearance_mm",
    "corners",
    "inset",
    "netlist_data",
    "on_phone",
    "placement_conflicts",
    "rig_data",
    "smooth",
    "to_scene",
    "write_site_data",
]

#: Where the visualiser's generated data lives.
DATA_DIR: Path = PROJECT_ROOT / "docs" / "data"

Point = tuple[float, float]


def to_scene(x_mm: float, y_mm: float) -> tuple[float, float]:
    """Convert an Apple-frame point to the scene's (X, Z), in millimetres.

    The scene's canonical phone lies screen-up with its bottom edge towards +Z.
    """
    return (PHONE.width_mm / 2 - x_mm, y_mm - PHONE.length_mm / 2)


def clearance_mm(a: Rect | Circle, b: Rect | Circle) -> float:
    """Shortest gap between two shapes; zero or negative when they overlap."""
    if isinstance(a, Circle) and isinstance(b, Circle):
        centres = math.hypot(a.x_mm - b.x_mm, a.y_mm - b.y_mm)
        return centres - (a.diameter_mm + b.diameter_mm) / 2
    if isinstance(a, Circle):
        a, b = b, a
    if isinstance(b, Circle):
        # Signed distance from the circle's centre to the rectangle's boundary.
        dx = max(a.x_min_mm - b.x_mm, b.x_mm - a.x_max_mm)
        dy = max(a.y_min_mm - b.y_mm, b.y_mm - a.y_max_mm)
        outside = math.hypot(max(dx, 0.0), max(dy, 0.0))
        return outside + min(max(dx, dy), 0.0) - b.diameter_mm / 2
    dx = max(a.x_min_mm - b.x_max_mm, b.x_min_mm - a.x_max_mm)
    dy = max(a.y_min_mm - b.y_max_mm, b.y_min_mm - a.y_max_mm)
    return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0)


def on_phone(x_mm: float, y_mm: float, placement: SensorPlacement = config.PLACEMENT_A) -> Point:
    """Where a point of the breakout lies on the phone, in the Apple frame.

    It turns the board by ``sensor_to_phone``, so the drawings, the 3D board and the axes that the
    data is read in cannot disagree.
    """
    board, rect = config.BREAKOUT, placement.mems
    dx, dy = x_mm - board.outline_mm[0] / 2, y_mm - board.outline_mm[1] / 2
    along = [dx * arrow[0] + dy * arrow[1] for arrow in (board.x_arrow, board.y_arrow)]
    right, up = (sum(m * a for m, a in zip(row, along, strict=False))
                 for row in placement.sensor_to_phone[:2])  # fmt: skip
    # Phone X points right as seen from the screen, which is towards x = 0 on the rear.
    return (rect.x_min_mm + rect.x_max_mm) / 2 - right, (rect.y_min_mm + rect.y_max_mm) / 2 - up


def placement_conflicts(
    placement: SensorPlacement, material: Material = Material.METAL
) -> list[tuple[str, KeepOut]]:
    """List every (part, zone) pair where a sensor enters a zone forbidding *material*."""
    return [
        (part, zone)
        for part, shape in (("mems", placement.mems), ("piezo", placement.piezo))
        for zone in config.KEEP_OUTS
        if material in zone.forbids and clearance_mm(shape, zone.shape) <= 0
    ]


# The iPhone's outline: smooth curves through Apple's points. The drawings and the 3D page both
# use these, so that they always show the same shape.


def smooth(points: tuple[Point, ...], steps: int = 10) -> list[Point]:
    """A curve through *points* that never passes them: a monotone cubic along its length.

    Both ends run on into a straight side, so the coordinate that changes least there stands still.
    """
    long = [math.dist(a, b) for a, b in pairwise(points)]
    rise = [[(b[i] - a[i]) / h for (a, b), h in zip(pairwise(points), long, strict=True)]
            for i in (0, 1)]  # fmt: skip
    slopes = []
    for i in (0, 1):
        ends = [0.0 if abs(rise[i][e]) < abs(rise[1 - i][e]) else rise[i][e] for e in (0, -1)]
        inner = []
        for (m, n), (g, h) in zip(pairwise(rise[i]), pairwise(long), strict=True):
            mean, limit = (h * m + g * n) / (g + h), 3 * min(abs(m), abs(n))
            inner.append(0.0 if m * n <= 0 else max(-limit, min(limit, mean)))
        slopes.append([ends[0], *inner, ends[1]])
    out = [points[0]]
    for j, (a, b) in enumerate(pairwise(points)):
        for k in range(1, steps + 1):
            t = k / steps
            out.append(tuple(
                (1 + 2 * t) * (1 - t) ** 2 * a[i] + t**2 * (3 - 2 * t) * b[i]
                + long[j] * t * (1 - t) * ((1 - t) * slopes[i][j] - t * slopes[i][j + 1])
                for i in (0, 1)
            ))  # fmt: skip
    return out


def corners(corner: list[Point], x0: float, y0: float, x1: float, y1: float) -> list[Point]:
    """Lay one corner, as distances in from the side and the end, into all four."""
    back = corner[::-1]
    return [
        *((x0 + a, y0 + b) for a, b in corner),
        *((x1 - a, y0 + b) for a, b in back),
        *((x1 - a, y1 - b) for a, b in corner),
        *((x0 + a, y1 - b) for a, b in back),
    ]


def inset(loop: list[Point], by: float) -> list[Point]:
    """The same distance in from a loop, all the way round. The loop runs clockwise on screen."""
    out = []
    for i, (x, y) in enumerate(loop):
        (ax, ay), (bx, by_) = loop[i - 1], loop[(i + 1) % len(loop)]
        n = math.hypot(bx - ax, by_ - ay) or 1
        out.append((x - (by_ - ay) / n * by, y + (bx - ax) / n * by))
    return out


def _soft(extent: float, handle: float, steps: int = 16) -> list[Point]:
    """A corner that eases into its straight sides, as on the camera plateau. Read off."""
    p = ((0.0, extent), (0.0, handle), (handle, 0.0), (extent, 0.0))
    out = []
    for k in range(steps + 1):
        t = k / steps
        w = ((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t**2 * (1 - t), t**3)
        out.append(tuple(sum(wi * q[i] for wi, q in zip(w, p, strict=True)) for i in (0, 1)))
    return out


BODY = corners(smooth(PHONE.corner_profile_mm), 0, 0, PHONE.width_mm, PHONE.length_mm)
_o, _i = PHONE.camera_plateau, PHONE.camera_plateau_inner
#: Half of the edge, as (in from the side, from mid-depth): the housing, then the glass, which
#: starts 1.05 in and is flat from 1.15.
GLASS_IN = (PHONE.width_mm - PHONE.glass_mm[0]) / 2
WALL = [(a, d) for d, a in smooth(PHONE.edge_profile_mm)]
WALL += [(GLASS_IN, WALL[-1][1]), (PHONE.flat_from_edge_mm, PHONE.depth_mm / 2)]
#: The plateau's corners, at its foot and at the top of its slope. Read off.
_PLATEAU_CORNER, _PLATEAU_TOP_CORNER = _soft(15.3, 3.9), _soft(12.7, 2.8)
PLATEAU = corners(_PLATEAU_CORNER, _o.x_min_mm, _o.y_min_mm, _o.x_max_mm, _o.y_max_mm)
PLATEAU_TOP = corners(_PLATEAU_TOP_CORNER, _i.x_min_mm, _i.y_min_mm, _i.x_max_mm, _i.y_max_mm)


def outline_data() -> dict[str, list[Point]]:
    """The curves for the 3D page: corners as (in from the side, in from the end)."""
    curves = {
        "corner": smooth(PHONE.corner_profile_mm, 6),
        "plateau_corner": _PLATEAU_CORNER,
        "plateau_top_corner": _PLATEAU_TOP_CORNER,
        # The housing only, from mid-depth outwards. The page adds the two glasses.
        "wall": [(a, d) for d, a in smooth(PHONE.edge_profile_mm, 4)],
    }
    return {name: [(round(a, 4), round(b, 4)) for a, b in c] for name, c in curves.items()}


def rig_data() -> dict:
    """Everything the visualiser needs apart from the connections."""
    cradle = asdict(config.CRADLE)
    cradle["bay_outside_mm"] = config.CRADLE.bay_outside_mm
    cradle["height_mm"] = config.CRADLE.height_mm
    cradle["port_height_mm"] = config.CRADLE.port_height_mm
    cradle["modules_mm"] = config.CRADLE.modules_mm
    return {
        "device": asdict(config.DEVICE),
        "taptic": asdict(config.TAPTIC),
        "phone": asdict(PHONE),
        "outline": outline_data(),
        "keep_outs": [asdict(z) for z in config.KEEP_OUTS],
        "magsafe_surround_y_mm": config.MAGSAFE_SURROUND_Y_MM,
        "side_wall_keepout_y_mm": config.SIDE_WALL_KEEPOUT_Y_MM,
        "side_wall_keepout_width_mm": config.SIDE_WALL_KEEPOUT_WIDTH_MM,
        "full_depth_zones": config.FULL_DEPTH_ZONES,
        "patch_radii_mm": config.PATCH_RADII_MM,
        "optical_keep_outs": {c.name: asdict(c) for c in config.OPTICAL_KEEP_OUTS},
        "cone_cut_mm": config.CONE_CUT_MM,
        # In the front view's own frame: x from the volume-button side.
        "front_keep_outs": {
            "front_camera": asdict(config.FRONT_CAMERA_ZONE),
            "ambient_light": asdict(config.AMBIENT_LIGHT_ZONE),
            "receiver": asdict(config.RECEIVER_ZONE),
        },
        "parts": {k: asdict(v) for k, v in config.PARTS.items()},
        "audio_boxes": {
            k: asdict(v) | {"foot_high_mm": v.foot_high_mm} for k, v in config.AUDIO_BOXES.items()
        },
        "audio_plugs": {k: asdict(v) for k, v in config.AUDIO_PLUGS.items()},
        "panel_out_mm": config.PANEL_OUT_MM,
        "adapter": asdict(config.ADAPTER) | {"overall_mm": config.ADAPTER.overall_mm},
        "breadboard_pitch_mm": config.BREADBOARD_PITCH_MM,
        "placement": asdict(config.PLACEMENT_A),
        "breakout": asdict(config.BREAKOUT) | {"height_mm": config.BREAKOUT.height_mm},
        "piezo_discs": [asdict(d) for d in config.PIEZO_DISCS],
        "cradle": cradle,
        "prints": {k: asdict(v) for k, v in config.PRINTS.items()},
        "printer_bed_mm": config.A1_BED_MM,
        "mount_layer_mm": config.MOUNT_LAYER_MM,
        "simulation": asdict(config.SIMULATION),
        "sensors": {
            model.value: {
                "odr_hz": spec.odr_hz,
                "bandwidth_hz": spec.bandwidth_hz,
                "resolution_bits": spec.resolution_bits,
                "full_scale_g": spec.full_scale_g,
                "sensitivity_mg_per_lsb": spec.sensitivity_mg_per_lsb,
                "step_mg": spec.step_mg,
                "mode": spec.mode,
            }
            for model, spec in config.MEMS_PRESETS.items()
        },
        "default_sensor": config.DEFAULT_MEMS.model.value,
        "esp32_pins": asdict(config.ESP32_PINS),
        "esp32_boards": {
            name.value: asdict(b)
            | {
                "overall_mm": b.overall_mm,
                "free_holes": b.free_holes,
                "tray_mm": config.ESP32_TRAY.size_mm(b),
                "tray_stops_mm": config.ESP32_TRAY.stops_mm(b),
            }
            for name, b in config.ESP32_BOARDS.items()
        },
        "default_esp32_board": config.DEFAULT_ESP32_BOARD.value,
        "esp32_tray": asdict(config.ESP32_TRAY),
        "wroom": asdict(config.WROOM),
        "piezo_audio": asdict(config.PIEZO_AUDIO),
        "controls": asdict(config.CONTROLS) | {"pulse_volts": config.CONTROLS.pulse_voltage},
        "hub": asdict(config.HUB) | {"fuse_short_a": config.HUB.fuse_short_a},
        "audio_setups": {k.value: asdict(v) for k, v in config.AUDIO_SETUPS.items()},
        "builds": {
            name.value: asdict(b)
            | {
                "paths": b.paths,
                "sound_card": b.sound_card,
                "prints": b.prints,
                "drawings": b.drawings,
            }
            for name, b in config.BUILDS.items()
        },
        "default_build": config.DEFAULT_BUILD.value,
        "mixer": asdict(config.MIXER)
        | {
            "sync_volts": config.MIXER.sync_volts,
            "phone_gain": config.MIXER.phone_gain,
            "output_ohms": config.MIXER.output_ohms,
        },
        "piezo_adc": asdict(config.PIEZO_ADC),
        "mounting_modes": {k.value: asdict(v) for k, v in config.MOUNTING_MODES.items()},
    }


def netlist_data() -> dict:
    """The connection map, board headers and hazard pins."""
    return {
        "esp32_headers": config.ESP32_HEADERS,
        "nets": [
            asdict(n) | {"setups": sorted(n.setups), "carries": n.carries} for n in config.NETLIST
        ],
        "hazard_pins": config.HAZARD_PINS,
    }


def _to_json(data: dict) -> str:
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def site_files() -> dict[str, str]:
    """File name to exact expected content, for writing and for the drift test."""
    return {"rig.json": _to_json(rig_data()), "netlist.json": _to_json(netlist_data())}


def write_site_data(directory: Path = DATA_DIR) -> list[Path]:
    """Regenerate the visualiser's data files and return their paths."""
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, text in site_files().items():
        path = directory / name
        path.write_text(text, encoding="utf-8", newline="\n")
        paths.append(path)
    return paths
