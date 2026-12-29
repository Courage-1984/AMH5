"""Rig geometry helpers: frame conversion, clearances and the data export.

The numbers live in :mod:`amh5.config`. This module turns them into the scene frame,
checks placements against Apple's keep-out zones, and writes the JSON that
``docs/index.html`` loads, so that the page never repeats a constant by hand.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from pathlib import Path

from . import config
from .config import PHONE, PROJECT_ROOT, Circle, KeepOut, Material, Rect, SensorPlacement

__all__ = [
    "DATA_DIR",
    "clearance_mm",
    "netlist_data",
    "placement_conflicts",
    "rig_data",
    "to_scene",
    "write_site_data",
]

#: Where the visualiser's generated data lives.
DATA_DIR: Path = PROJECT_ROOT / "docs" / "data"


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


def rig_data() -> dict:
    """Everything the visualiser needs apart from the connections."""
    cradle = asdict(config.CRADLE)
    cradle["bay_outside_mm"] = config.CRADLE.bay_outside_mm
    cradle["height_mm"] = config.CRADLE.height_mm
    cradle["modules_mm"] = config.CRADLE.modules_mm
    return {
        "device": asdict(config.DEVICE),
        "taptic": asdict(config.TAPTIC),
        "phone": asdict(PHONE),
        "keep_outs": [asdict(z) for z in config.KEEP_OUTS],
        "magsafe_surround_y_mm": config.MAGSAFE_SURROUND_Y_MM,
        "side_wall_keepout_y_mm": config.SIDE_WALL_KEEPOUT_Y_MM,
        "parts": {k: asdict(v) for k, v in config.PARTS.items()},
        "breadboard_pitch_mm": config.BREADBOARD_PITCH_MM,
        "placement": asdict(config.PLACEMENT_A),
        "cradle": cradle,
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
        "piezo_audio": asdict(config.PIEZO_AUDIO),
        "controls": asdict(config.CONTROLS),
        "hub": asdict(config.HUB),
        "audio_setups": {k.value: asdict(v) for k, v in config.AUDIO_SETUPS.items()},
        "default_audio_setup": config.DEFAULT_AUDIO_SETUP.value,
        "piezo_adc": asdict(config.PIEZO_ADC),
        "mounting_modes": {k.value: asdict(v) for k, v in config.MOUNTING_MODES.items()},
    }


def netlist_data() -> dict:
    """The connection map, board headers and hazard pins."""
    return {
        "esp32_headers": config.ESP32_HEADERS,
        "nets": [asdict(n) for n in config.NETLIST],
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
