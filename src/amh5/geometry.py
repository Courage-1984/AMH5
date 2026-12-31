"""Rig geometry helpers: frame conversion, clearances and the data export.

The numbers live in :mod:`amh5.config`. This module turns them into the scene frame,
checks placements against Apple's keep-out zones, and writes the JSON that
``docs/index.html`` loads, so that the page never repeats a constant by hand.
"""

from __future__ import annotations

import json
import math
from collections import deque
from dataclasses import asdict
from itertools import pairwise
from pathlib import Path

from . import config
from .config import PHONE, PROJECT_ROOT, Circle, KeepOut, Material, Rect, SensorPlacement
from .isolation import vibration_data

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


# --------------------------------------------------------------------------- #
# The small boards, checked hole by hole against the netlist
# --------------------------------------------------------------------------- #
# It works on whole grid points, so "touching" is exact: two links meet only if they share a point.

Grid = tuple[int, int]  # column and row, counted from 0 and 1

#: Where a wire runs: on the solder side, or on the side of the parts.
UNDER, OVER = 0, 1

#: Every perfboard stands on four nylon feet: their radius, and how far in from both edges they are.
FEET_MM: dict[str, Point] = {"hub": (1.25, 1.4)}
FOOT_MM: Point = (1.5, 2.0)

#: A part's body, as a box round it: x from, x to, z from, z to.
Box = tuple[float, float, float, float]


def _grid(board: config.BoardLayout, hole: str) -> Grid:
    """The grid point of a hole such as ``B25``."""
    return board.columns.index(hole[0]), int(hole[1:])


def _line(a: Grid, b: Grid) -> list[Grid]:
    """Every grid point from *a* to *b*, both included."""
    if a[0] != b[0] and a[1] != b[1]:
        raise ValueError(f"a link has to run along a column or a row, not from {a} to {b}")
    steps = max(abs(a[0] - b[0]), abs(a[1] - b[1]))
    way = [(b[i] > a[i]) - (b[i] < a[i]) for i in (0, 1)]
    return [(a[0] + way[0] * k, a[1] + way[1] * k) for k in range(steps + 1)]


def _chain(board: config.BoardLayout, text: str) -> list[Grid]:
    """Every grid point along a link."""
    corners = [_grid(board, hole) for hole in text.split()]
    points = [corners[0]]
    for a, b in pairwise(corners):
        points += _line(a, b)[1:]
    return points


def board_legs(board: config.BoardLayout, *, spare: bool = True) -> dict[str, str]:
    """Every leg of every part and its hole. Without *spare*, only those that a net can reach."""
    found = {}
    for part in board.parts:
        for leg, hole in part.legs.items():
            if spare or not (leg in part.spare or leg.endswith("b")):
                found[f"{part.name}.{leg}"] = hole
    return found


def board_pins(board: config.BoardLayout) -> dict[str, str]:
    """Every end of NETLIST that is on this board, and its hole."""
    own = {end: hole for end, hole in board.wire_holes.items() if end not in board_legs(board)}
    return board_legs(board, spare=False) | own


def board_nets(key: str, build: config.Build) -> dict[str, list[str]]:
    """The nets that touch this board in *build*, with their ends on it."""
    here = board_pins(config.BOARD_LAYOUTS[key])
    found = {n.name: [end for end in n.ends if end in here] for n in build.nets}
    return {name: ends for name, ends in found.items() if ends}


def board_parts(key: str, build: config.Build) -> list[config.BoardPart]:
    """The parts that *build* puts on this board."""
    used = {end.split(".")[0] for ends in board_nets(key, build).values() for end in ends}
    return [part for part in config.BOARD_LAYOUTS[key].parts if part.name in used]


def has_board(key: str, build: config.Build) -> bool:
    """Whether *build* has this board at all."""
    return bool(board_parts(key, build))


def _edges(board: config.BoardLayout, *, breadboard: bool) -> list[tuple[Grid, Grid, int]]:
    """Every piece of wire or metal between two neighbouring points, or the ends of a jumper."""
    found = []
    if breadboard:
        for row in range(1, board.rows + 1):
            for half in (board.columns[:5], board.columns[-5:]):
                strip = [(board.columns.index(c), row) for c in half]
                found += [(a, b, UNDER) for a, b in pairwise(strip)]
        jumpers = board.breadboard_jumpers
    else:
        for text in board.links:
            found += [(a, b, UNDER) for a, b in pairwise(_chain(board, text))]
        jumpers = board.jumpers
    for text in jumpers:
        a, b = (_grid(board, hole) for hole in text.split())
        found.append((a, b, OVER))
    return found


def _joined(board: config.BoardLayout, *, breadboard: bool = False) -> dict[Grid, int]:
    """Which grid points are one piece of metal: point to the number of its piece."""
    near: dict[Grid, set[Grid]] = {}
    for a, b, _ in _edges(board, breadboard=breadboard):
        near.setdefault(a, set()).add(b)
        near.setdefault(b, set()).add(a)
    piece: dict[Grid, int] = {}
    for start in near:
        if start in piece:
            continue
        number, todo = len(piece), [start]
        while todo:
            point = todo.pop()
            if point not in piece:
                piece[point] = number
                todo += near[point]
    return piece


def shown_links(key: str, build: config.Build) -> list[str]:
    """The links that *build* needs: those that join two or more of its holes."""
    board, wanted = config.BOARD_LAYOUTS[key], set()
    piece = _joined(board)
    names = [end for ends in board_nets(key, build).values() for end in ends]
    holes = board_pins(board)
    used = [_grid(board, holes[end]) for end in names]
    used += [_grid(board, board.wire_holes[end]) for end in names if end in board.wire_holes]
    for number in set(piece.values()):
        if len({p for p in used if piece.get(p) == number}) > 1:
            wanted.add(number)
    return [text for text in board.links if piece[_chain(board, text)[0]] in wanted]


def check_board(key: str) -> None:
    """Raise ``ValueError`` unless the board can be built and joins exactly what NETLIST says."""
    board = config.BOARD_LAYOUTS[key]
    every = board_legs(board)
    for name, hole in {**every, **board.wire_holes}.items():
        if hole[0] == "·":
            raise ValueError(f"{key}: {name} is in a column without a name")
    radius, inward = FEET_MM.get(key, FOOT_MM)
    corner = [side / 2 - inward for side in board.size_mm]
    for name, hole in {**every, **board.wire_holes}.items():
        away = math.dist([abs(v) for v in board.hole_mm(hole)], corner)
        if away < radius + 0.8:
            raise ValueError(f"{key}: {name} is soldered over a foot")
    ways = [False, True] if board.breadboard_jumpers else [False]
    for breadboard in ways:
        jumpers = board.breadboard_jumpers if breadboard else board.jumpers
        # A wire hole of a leg's own is a second hole. One that is the end itself is the only one.
        taken = [*every.values(), *board.wire_holes.values()]
        taken += [hole for text in jumpers for hole in text.split()]
        if doubles := {hole for hole in taken if taken.count(hole) > 1}:
            raise ValueError(f"{key}: more than one thing in {sorted(doubles)}")
        _check_nets(key, breadboard=breadboard)
    for build in config.BUILDS.values():
        for breadboard in ways:
            _check_bodies(key, build, breadboard=breadboard)


def _check_nets(key: str, *, breadboard: bool) -> None:
    board = config.BOARD_LAYOUTS[key]
    piece = _joined(board, breadboard=breadboard)
    alone = iter(range(10_000, 99_999))

    def number(hole: str) -> int:
        return piece.get(_grid(board, hole), -1)

    for build in config.BUILDS.values():
        owner: dict[int, str] = {}
        nets = board_nets(key, build)
        if not nets:
            continue
        for name, ends in nets.items():
            holes = [board_pins(board)[end] for end in ends]
            holes += [board.wire_holes[e] for e in ends if e in board.wire_holes]
            holes = list(dict.fromkeys(holes))
            found = {number(h) if number(h) >= 0 else next(alone) for h in holes}
            if len(holes) > 1 and len(found) > 1:
                raise ValueError(f"{key}: {name} is not joined: {', '.join(holes)}")
            if (first := found.pop()) in owner:
                raise ValueError(f"{key}: {name} touches {owner[first]}")
            owner[first] = name
        # A leg that no net uses may only touch the net of its twin, as in a switch.
        present = board_parts(key, build)
        for part in present:
            for leg, hole in part.legs.items():
                twin = f"{part.name}.{leg.removesuffix('b')}"
                if (on := owner.get(number(hole))) and f"{part.name}.{leg}" not in nets[on]:
                    if twin not in nets[on]:
                        raise ValueError(f"{key}: {on} touches the spare leg {part.name}.{leg}")


def part_box(board: config.BoardLayout, part: config.BoardPart) -> Box:
    """The outline of a part's body, seen from above, in millimetres from the board's middle."""
    at = {leg: board.hole_mm(hole) for leg, hole in part.legs.items()}
    xs, zs = [p[0] for p in at.values()], [p[1] for p in at.values()]
    x, z = (min(xs) + max(xs)) / 2 + part.lean_mm[0], (min(zs) + max(zs)) / 2 + part.lean_mm[1]
    size = config.PARTS[part.part].size_mm
    assert size is not None
    if part.part in ("sensor_connector", "pod_connector"):
        # Side entry: 2.3 behind the pins and 9.2 in front of them, 2.45 past the outer pins.
        wide = 2.5 * (len(part.legs) - 1) + 4.9
        return _faced(part.facing, (x, z), 2.3, 9.2, wide)
    if part.part == "sync_socket":
        front = config.MINI_SOCKET.pin_rows_mm[0]
        wide, deep, _ = config.MINI_SOCKET.body_mm
        return _faced(part.facing, at["sleeve"], deep - front, front, wide)
    if part.part == "button":
        half = config.SWITCH.body_mm / 2
        return x - half, x + half, z - half, z + half
    if part.part == "led":
        half = config.LED.flange_mm[0] / 2
        return x - half, x + half, z - half, z + half
    # Everything else lies or stands between its two legs, its length along them.
    along_x = max(xs) - min(xs) > max(zs) - min(zs)
    half_x, half_z = (size[0] / 2, size[1] / 2) if along_x else (size[1] / 2, size[0] / 2)
    return x - half_x, x + half_x, z - half_z, z + half_z


def _faced(facing: str, at: Point, back: float, front: float, wide: float) -> Box:
    x, z = at
    sign = 1 if facing[1] == "+" else -1
    reach = sorted((-sign * back, sign * front))
    if facing[0] == "x":
        return x + reach[0], x + reach[1], z - wide / 2, z + wide / 2
    return x - wide / 2, x + wide / 2, z + reach[0], z + reach[1]


#: These lie flat on the board, so nothing may go into a hole under them.
FLAT_PARTS = ("sensor_connector", "pod_connector", "sync_socket", "button", "c1")


def _check_bodies(key: str, build: config.Build, *, breadboard: bool = False) -> None:
    board = config.BOARD_LAYOUTS[key]
    present = board_parts(key, build)
    jumpers = board.breadboard_jumpers if breadboard else board.jumpers
    holes = [(f"{p.name}.{leg}", hole, p.name) for p in present for leg, hole in p.legs.items()]
    holes += [(end, hole, "") for end, hole in board.wire_holes.items()]
    holes += [("a jumper", hole, "") for text in jumpers for hole in text.split()]
    for part in present:
        if part.part not in FLAT_PARTS:
            continue
        x0, x1, z0, z1 = part_box(board, part)
        for what, hole, owner in holes:
            x, z = board.hole_mm(hole)
            # A bare wire or leg is half a millimetre thick.
            if owner != part.name and x0 - 0.2 < x < x1 + 0.2 and z0 - 0.2 < z < z1 + 0.2:
                raise ValueError(f"{key}: {part.name} covers the hole {hole} of {what}")
    boxes = [(part.name, part_box(board, part)) for part in board_parts(key, build)]
    for i, (name, a) in enumerate(boxes):
        for other, b in boxes[i + 1 :]:
            if a[0] < b[1] and b[0] < a[1] and a[2] < b[3] and b[2] < a[3]:
                raise ValueError(f"{key}: {name} stands in the way of {other}")


BAND_NAMES = "black brown red orange yellow green blue violet grey white".split()


def resistor_bands(ohms: float, percent: int = 1) -> tuple[str, ...]:
    """The colour bands of a resistor: five on a 1 % one, four on a 5 % one."""
    places = 2 if percent == 1 else 1
    digits, exponent = f"{ohms:.{places}e}".split("e")
    figures = [int(d) for d in digits.replace(".", "")]
    tail = "brown" if percent == 1 else "gold"
    return (*(BAND_NAMES[f] for f in (*figures, int(exponent) - places)), tail)


def resistors_data() -> dict[str, dict]:
    """Every value on the boards, with its colours."""
    unit = {"Ω": 1, "kΩ": 1e3, "MΩ": 1e6}
    found = {}
    for board in config.BOARD_LAYOUTS.values():
        for text in (part.value for part in board.parts if part.part == "resistor"):
            number, name = text.split()
            ohms = float(number) * unit[name]
            found[text] = {"bands": resistor_bands(ohms), "bands_5": resistor_bands(ohms, 5)}
    return found


def board_way(
    key: str, start: str, end: str, *, breadboard: bool = False
) -> list[tuple[Point, int]]:
    """From one end of NETLIST to another on the same board, along its links.

    Each step is a corner in millimetres and the side of the board on which the wire leaves it.
    """
    here = board_pins(config.BOARD_LAYOUTS[key])
    return _way(key, here[start], here[end], breadboard=breadboard)


def _way(key: str, start: str, end: str, *, breadboard: bool = False) -> list[tuple[Point, int]]:
    """The same between two holes."""
    board = config.BOARD_LAYOUTS[key]
    near: dict[Grid, list[tuple[Grid, int]]] = {}
    for a, b, side in _edges(board, breadboard=breadboard):
        near.setdefault(a, []).append((b, side))
        near.setdefault(b, []).append((a, side))
    first, last = _grid(board, start), _grid(board, end)
    came: dict[Grid, tuple[Grid, int] | None] = {first: None}
    todo = deque([first])
    while todo and last not in came:
        point = todo.popleft()
        for other, side in near.get(point, []):
            if other not in came:
                came[other] = (point, side)
                todo.append(other)
    if last not in came:
        raise ValueError(f"{key}: no way from {start} to {end}")
    steps: list[tuple[Grid, int]] = [(last, UNDER)]
    while (before := came[steps[-1][0]]) is not None:
        steps.append(before)
    steps.reverse()
    kept = [steps[0]]
    for i in range(1, len(steps) - 1):
        (a, side), (p, on), (b, _) = kept[-1], steps[i], steps[i + 1]
        straight = (a[0] == p[0] == b[0]) or (a[1] == p[1] == b[1])
        if not straight or side != on:
            kept.append(steps[i])
    kept.append(steps[-1])
    return [(_mm(board, point), side) for point, side in kept]


def _mm(board: config.BoardLayout, point: Grid) -> Point:
    pitch = config.BREADBOARD_PITCH_MM
    x = (point[0] - (len(board.columns) - 1) / 2) * pitch
    return round(x, 3), round((point[1] - (board.rows + 1) / 2) * pitch, 3)


def boards_data() -> dict[str, dict]:
    """The boards for the 3D page: every hole in millimetres, and the way of every wire on them."""
    found = {}
    for key, board in config.BOARD_LAYOUTS.items():
        check_board(key)
        here = board_pins(board)
        ways: dict[str, list] = {}
        for build in config.BUILDS.values():
            for ends in board_nets(key, build).values():
                for a, b in pairwise(ends):
                    ways[f"{a}>{b}"] = [[*point, side] for point, side in board_way(key, a, b)]
        found[key] = {
            "title": board.title,
            "columns": board.columns,
            "rows": board.rows,
            "size_mm": board.size_mm,
            "foot_mm": FEET_MM.get(key, FOOT_MM),
            "legs": {end: board.hole_mm(hole) for end, hole in board_legs(board).items()},
            "pins": {end: board.hole_mm(hole) for end, hole in here.items()},
            "wire_holes": {end: board.hole_mm(h) for end, h in board.wire_holes.items()},
            "holes": {**board_legs(board), **here},
            "wires_in": board.wire_holes,
            # The bare wires from a leg to the hole where a wire from elsewhere comes in.
            "stubs": [
                [point for point, _ in _way(key, board_legs(board)[end], hole)]
                for end, hole in board.wire_holes.items()
                if end in board_legs(board)
            ],
            "parts": {
                part.name: {
                    "part": part.part,
                    "value": part.value,
                    "facing": part.facing,
                    "lean_mm": part.lean_mm,
                    "body_mm": part_box(board, part),
                }
                for part in board.parts
            },
            "ways": ways,
            "jumpers": [[board.hole_mm(hole) for hole in text.split()] for text in board.jumpers],
            "breadboard_jumpers": [
                [board.hole_mm(hole) for hole in text.split()] for text in board.breadboard_jumpers
            ],
        }
    return found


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
        "audio_plugs": {
            k: asdict(v) | {"outside_mm": v.outside_mm} for k, v in config.AUDIO_PLUGS.items()
        },
        "screw_pitch_mm": config.SCREW_PITCH_MM,
        "mini_socket": asdict(config.MINI_SOCKET),
        "switch": asdict(config.SWITCH),
        "led": asdict(config.LED),
        "resistors": resistors_data(),
        "boards": boards_data(),
        "panel_out_mm": config.PANEL_OUT_MM,
        "adapter": asdict(config.ADAPTER) | {"overall_mm": config.ADAPTER.overall_mm},
        "breadboard_pitch_mm": config.BREADBOARD_PITCH_MM,
        "placement": asdict(config.PLACEMENT_A),
        "breakout": asdict(config.BREAKOUT) | {"height_mm": config.BREAKOUT.height_mm},
        "piezo_discs": [asdict(d) for d in config.PIEZO_DISCS],
        "cradle": cradle,
        "prints": {
            k: asdict(v) | {"measure_first": v.measure_first} for k, v in config.PRINTS.items()
        },
        "printer_bed_mm": config.A1_BED_MM,
        "mount_layer_mm": config.MOUNT_LAYER_MM,
        "simulation": asdict(config.SIMULATION),
        "vibration": vibration_data(),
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
