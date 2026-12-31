"""How the phone moves on its soft pads: a rigid body on foam springs.

The pads must isolate the phone in *every* direction, not only up and down: the Taptic
Engine is assumed to push sideways. This module finds the six ways the phone can swing on
a given set of pads and bumpers, and how firm the foam has to be.

It is an estimate. Foam gets softer or firmer with squeeze and speed, so the tap test in
``hardware/BENCH_CHECKS.md`` decides, not this figure.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np
from numpy.typing import NDArray

from .config import (
    ADAPTER,
    CRADLE,
    DEVICE,
    MOUNTING_MODES,
    PHONE,
    PLACEMENT_A,
    SIMULATION,
    CradleSpec,
    MountingMode,
    Rect,
)

__all__ = [
    "CABLE_LIMIT_N_PER_M",
    "Mode",
    "Motion",
    "foam_range_kpa",
    "level_error_db",
    "lift_off_force_n",
    "modes",
    "modulus_for_kpa",
    "motion",
    "mount_resonance_hz",
    "press_dip_mm",
    "rest_tilt_mm",
    "vibration_data",
]

GRAVITY = 9.80665
#: Up to this stiffness the adapter's cable leaves all six swings in the target band, on foam from
#: 16 to 30 kPa. It is 10 g for each millimetre, which a kitchen scale can check.
CABLE_LIMIT_N_PER_M = 100.0
AXES = ("side to side (X)", "end to end (Y)", "up and down (Z)", "pitch", "roll", "twist")


@dataclass(frozen=True)
class Mode:
    """One way the phone can swing on its pads."""

    frequency_hz: float
    name: str  # the direction that dominates it


@dataclass(frozen=True)
class _Spring:
    """A foam piece at a point (mm from the phone's centre): stiffness per kPa, N/m, by axis."""

    at: tuple[float, float, float]
    k: tuple[float, float, float]


def _sideways(area: float, width: float, height: float) -> float:
    """Sideways stiffness of a foam block over its modulus, in mm: bending plus shear.

    A tall, thin block bends long before it shears, so its width along the motion matters.
    The shear modulus is taken as a third of Young's modulus.
    """
    return area / (height**3 / width**2 + 3.0 * height)


def _pad_springs(pads: Sequence[Rect], height: float, face: int = -1) -> list[_Spring]:
    """*face* is the side that lies on them: -1 for the rear glass, 1 for the screen."""
    springs = []
    for p in pads:
        w, d = p.x_max_mm - p.x_min_mm, p.y_max_mm - p.y_min_mm
        x = (p.x_min_mm + p.x_max_mm) / 2 - PHONE.width_mm / 2
        z = face * PHONE.depth_mm / 2
        k = (_sideways(w * d, w, height), _sideways(w * d, d, height), w * d / height)
        # Split along both sides, so that a long pad also resists tilting.
        for i in range(4):
            for j in range(4):
                at = (
                    x + ((i + 0.5) / 4 - 0.5) * w,
                    p.y_min_mm + (j + 0.5) / 4 * d - PHONE.length_mm / 2,
                    z,
                )
                springs.append(_Spring(at, tuple(v / 16 for v in k)))
    return springs


def _bumper_springs(cradle: CradleSpec) -> list[_Spring]:
    """Corner and side bumpers: they push straight back, and their sideways part is ignored."""
    gap, tall = cradle.wall_gap_mm, cradle.bumper_height_mm
    half_w, half_l = PHONE.width_mm / 2, PHONE.length_mm / 2
    z = cradle.bumper_centre_mm - PHONE.depth_mm / 2
    first, last = cradle.corner_bumper_points
    k_x = k_y = 0.0
    for (x0, y0), (x1, y1) in pairwise(PHONE.corner_profile_mm[first : last + 1]):
        k_x += abs(y1 - y0) * tall / (gap + (x0 + x1) / 2)
        k_y += abs(x1 - x0) * tall / (gap + (y0 + y1) / 2)
    x_in, y_in = PHONE.corner_profile_mm[last][0] / 2, PHONE.corner_profile_mm[first][1] / 2
    springs = [
        _Spring((sx * half_w, sy * (half_l - y_in), z), (k_x, 0.0, 0.0))
        for sx in (-1, 1)
        for sy in (-1, 1)
    ]
    springs += [
        _Spring((sx * (half_w - x_in), sy * half_l, z), (0.0, k_y, 0.0))
        for sx in (-1, 1)
        for sy in (-1, 1)
    ]
    side = cradle.side_bumper_length_mm * tall / gap
    y = cradle.side_bumper_y_mm - half_l
    return springs + [_Spring((sx * half_w, y, z), (side, 0.0, 0.0)) for sx in (-1, 1)]


def _stiffness(springs: Sequence[_Spring]) -> NDArray[np.float64]:
    """6 × 6 stiffness about the phone's centre, per kPa of modulus (N/m, N, N·m)."""
    total = np.zeros((6, 6))
    for s in springs:
        x, y, z = (v / 1000 for v in s.at)
        # Motion of the attachment point for unit moves and turns of the phone.
        move = np.hstack([np.eye(3), np.array([[0, z, -y], [-z, 0, x], [y, -x, 0]])])
        total += move.T @ np.diag(s.k) @ move  # mm × kPa = N/m
    return total


def _mass(mass_g: float) -> NDArray[np.float64]:
    m = mass_g / 1000
    w, length, d = PHONE.width_mm / 1000, PHONE.length_mm / 1000, PHONE.depth_mm / 1000
    turn = [length**2 + d**2, w**2 + d**2, w**2 + length**2]
    return np.diag([m, m, m, *(m * t / 12 for t in turn)])


@dataclass(frozen=True)
class Motion:
    """How the phone moves, as one stiff piece, while its motor swings from side to side.

    It is scaled so that the accelerometer moves by 1 mm along X. The axes are those of this module:
    X across the rear glass from the camera's side, Y towards the port, Z out of the screen.
    """

    shift: tuple[float, float, float]  # of the phone's centre, mm
    turn: tuple[float, float, float]  # radians
    passed: float  # the part of the motor's push that gets through the foam to what it lies on

    def at(self, x_mm: float, y_mm: float, z_mm: float = 0.0) -> tuple[float, float, float]:
        """The movement of a place on the phone, given in Apple's frame, in mm."""
        x, y = x_mm - PHONE.width_mm / 2, y_mm - PHONE.length_mm / 2
        (a, b, c), (sx, sy, sz) = self.turn, self.shift
        return sx + b * z_mm - c * y, sy + c * x - a * z_mm, sz + a * y - b * x

    @property
    def still_point_mm(self) -> tuple[float, float]:
        """The one place that does not move, in Apple's frame: the phone swings about it.

        Elsewhere the movement grows with the distance from there.
        """
        x, y = -self.shift[1] / self.turn[2], self.shift[0] / self.turn[2]
        return x + PHONE.width_mm / 2, y + PHONE.length_mm / 2


def foam_range_kpa(cradle: CradleSpec = CRADLE) -> tuple[float, float]:
    """The softest and the firmest foam that keep all six swings in the target band."""
    low, high = cradle.pad_resonance_hz
    firm = modulus_for_kpa(high, cradle)
    return firm * (low / modes(firm, cradle)[0].frequency_hz) ** 2, firm


def motion(hz: float, modulus_kpa: float, rig: str = "cradle") -> Motion:
    """The phone's answer to its motor at *hz*, in the ``cradle`` or face down on the ``foam`` block.

    The motor is taken to push along X through its own centre, the phone to be stiff and its
    weight to be spread evenly. None of the three is confirmed by Apple.
    """
    if rig == "cradle":
        springs = _pad_springs(CRADLE.pads, CRADLE.cavity_depth_mm) + _bumper_springs(CRADLE)
    else:
        low, high = MOUNTING_MODES[MountingMode.FACE_DOWN_FOAM].foam_thickness_mm
        whole = Rect(0.0, 0.0, PHONE.width_mm, PHONE.length_mm)
        springs = _pad_springs((whole,), (low + high) / 2, face=1)
    stiffness = _stiffness(springs) * modulus_kpa
    omega = 2 * math.pi * hz
    motor = PHONE.taptic_engine
    lever = ((motor.y_min_mm + motor.y_max_mm) - PHONE.length_mm) / 2000
    push = np.array([1.0, 0, 0, 0, 0, -lever])
    mass = _mass(DEVICE.mass_g + CRADLE.sensor_mass_g)
    move = np.linalg.solve(stiffness - omega**2 * mass, push)
    raw = Motion(tuple(move[:3] * 1000), tuple(move[3:]), abs(float((stiffness @ move)[0])))
    one = raw.at(*_centre(PLACEMENT_A.mems))[0]
    return Motion(
        tuple(float(v) / one for v in raw.shift),
        tuple(float(v) / one for v in raw.turn),
        raw.passed,
    )


def _centre(r: Rect) -> tuple[float, float]:
    return (r.x_min_mm + r.x_max_mm) / 2, (r.y_min_mm + r.y_max_mm) / 2


def vibration_data() -> dict:
    """What the page shows of the vibration. Calculated, not measured."""
    hz, foam = SIMULATION.click_hz, foam_range_kpa()
    middle = sum(foam) / 2
    rigs = {}
    for name in ("cradle", "foam"):
        m = motion(hz, middle, name)
        rigs[name] = {
            "shift": m.shift,
            "turn": m.turn,
            "passed": [motion(hz, kpa, name).passed for kpa in foam],
        }
    m = motion(hz, middle)
    half = PHONE.width_mm / 2
    return {
        "hz": hz,
        "foam_kpa": foam,
        "rigs": rigs,
        "still_point_mm": m.still_point_mm,
        # Sideways movement compared with the middle of the phone. Below zero: the other way.
        "compared": {
            name: m.at(x, y)[0] / m.shift[0]
            for name, (x, y) in {
                "top": (half, 0.0),
                "bottom": (half, PHONE.length_mm),
                "mems": _centre(PLACEMENT_A.mems),
                "piezo": (PLACEMENT_A.piezo.x_mm, PLACEMENT_A.piezo.y_mm),
            }.items()
        },
        # How far something moves to and fro, from the middle to one side, at 1 g of acceleration.
        "mm_per_g": GRAVITY / (2 * math.pi * hz) ** 2 * 1000,
    }


def modes(
    modulus_kpa: float,
    cradle: CradleSpec = CRADLE,
    *,
    pads: Sequence[Rect] | None = None,
    bumpers: bool = True,
    mass_g: float | None = None,
    cable_n_per_m: float = 0.0,
) -> list[Mode]:
    """The six swinging frequencies on foam of this modulus, lowest first.

    *cable_n_per_m* is how hard the Lightning adapter's cable pushes back, taken as the same in
    every direction. The adapter's far end rests on the cradle, so its short cable is one more spring.
    """
    mass_g = mass_g or DEVICE.mass_g + cradle.sensor_mass_g
    springs = _pad_springs(cradle.pads if pads is None else pads, cradle.cavity_depth_mm)
    if bumpers:
        springs += _bumper_springs(cradle)
    root = np.diag(1 / np.sqrt(np.diag(_mass(mass_g))))
    cable = _Spring((0.0, PHONE.length_mm / 2 + ADAPTER.housing_mm, 0.0), (cable_n_per_m,) * 3)
    stiffness = _stiffness(springs) * modulus_kpa + _stiffness([cable])
    values, vectors = np.linalg.eigh(root @ stiffness @ root)
    return [
        Mode(math.sqrt(max(v, 0.0)) / (2 * math.pi), AXES[int(np.argmax(np.abs(vectors[:, i])))])
        for i, v in enumerate(values)
    ]


def modulus_for_kpa(highest_hz: float, cradle: CradleSpec = CRADLE, **options: object) -> float:
    """Foam modulus that puts the *fastest* of the six swings at this frequency."""
    return (highest_hz / modes(1.0, cradle, **options)[-1].frequency_hz) ** 2


def level_error_db(resonance_hz: float, signal_hz: float) -> float:
    """How much the pads raise the measured level at *signal_hz*, without damping."""
    ratio = (resonance_hz / signal_hz) ** 2
    if ratio >= 1:
        raise ValueError("the signal must be above the resonance")
    return -20 * math.log10(1 - ratio)


def mount_resonance_hz(
    mass_g: float, area_mm2: float, thickness_mm: float, shear_kpa: float
) -> float:
    """Where a sensor starts to swing sideways on the layer that holds it to the glass.

    Above this the reading is wrong, so it must lie far above the haptic band. The shear
    stiffness of putty and tape is an assumption: compare layers with it, do not rely on
    the figure itself.
    """
    stiffness = shear_kpa * area_mm2 / thickness_mm  # kPa × mm = N/m
    return math.sqrt(stiffness / (mass_g / 1000)) / (2 * math.pi)


def _load(at: tuple[float, float], force_n: float) -> NDArray[np.float64]:
    x, y = (at[0] - PHONE.width_mm / 2) / 1000, (at[1] - PHONE.length_mm / 2) / 1000
    return np.array([0, 0, -force_n, -y * force_n, x * force_n, 0])


def press_dip_mm(
    modulus_kpa: float,
    at: tuple[float, float],
    force_n: float,
    cradle: CradleSpec = CRADLE,
    pads: Sequence[Rect] | None = None,
) -> float:
    """How far the glass sinks under a finger at *at* (Apple frame)."""
    springs = _pad_springs(cradle.pads if pads is None else pads, cradle.cavity_depth_mm)
    springs += _bumper_springs(cradle)
    move = np.linalg.solve(_stiffness(springs) * modulus_kpa, _load(at, force_n))
    unit = _load(at, 1.0)
    return float(move @ unit) * 1000


def rest_tilt_mm(modulus_kpa: float, cradle: CradleSpec = CRADLE) -> tuple[float, float]:
    """How much lower the phone's bottom edge, and its volume-button edge, rest than the
    opposite one.

    The phone's weight is taken to act at its centre, which Apple does not state.
    """
    springs = _pad_springs(cradle.pads, cradle.cavity_depth_mm) + _bumper_springs(cradle)
    weight = (DEVICE.mass_g + cradle.sensor_mass_g) / 1000 * GRAVITY
    centre = (PHONE.width_mm / 2, PHONE.length_mm / 2)
    move = np.linalg.solve(_stiffness(springs) * modulus_kpa, _load(centre, weight))
    return float(-move[3] * PHONE.length_mm), float(move[4] * PHONE.width_mm)


def lift_off_force_n(
    at: tuple[float, float], cradle: CradleSpec = CRADLE, pads: Sequence[Rect] | None = None
) -> float:
    """Finger force at *at* that starts to lift the phone off one of its pads.

    The pads are not glued to the phone, so past this force it rocks. The answer does not
    depend on how firm the foam is.
    """
    springs = _pad_springs(cradle.pads if pads is None else pads, cradle.cavity_depth_mm)
    stiffness = _stiffness(springs + _bumper_springs(cradle))
    weight = (DEVICE.mass_g + cradle.sensor_mass_g) / 1000 * GRAVITY
    centre = (PHONE.width_mm / 2, PHONE.length_mm / 2)
    rest = np.linalg.solve(stiffness, _load(centre, weight))
    push = np.linalg.solve(stiffness, _load(at, 1.0))
    limit = math.inf
    for s in springs:
        x, y = s.at[0] / 1000, s.at[1] / 1000
        lever = np.array([0, 0, 1, y, -x, 0])
        down, change = -(lever @ rest), -(lever @ push)
        if change < 0:
            limit = min(limit, down / -change)
    return float(limit)
