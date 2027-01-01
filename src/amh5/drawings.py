"""To-scale drawings of the prints, the small boards, the leads, the bought parts and the whole rig.

The shapes of the prints and the places of everything in the rig come from the 3D page itself:
``scripts/export_shapes.py`` reads them into ``hardware/reference/shapes.json``, and a browser test
fails if that file and the page differ. Everything else comes from :mod:`amh5.config`. So no size is
typed in here.
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from . import config, geometry
from .schematics import (
    BAND_INK,
    DIM,
    FONTS,
    INK,
    METAL,
    MUTED,
    WIRE_INK,
    Draft,
    _audio_item,
    _pin_name,
    _spread,
    resistor_bands,
)

SHAPES_PATH = config.PROJECT_ROOT / "hardware" / "reference" / "shapes.json"

Point = tuple[float, float]
Array = np.ndarray

#: The five bands of a 1 % resistor along its body, from its middle, and the body of a metal-film one.
BAND_AT = (-2.1, -1.25, -0.4, 0.45, 1.9)
RESISTOR_BLUE = "#c3ddf0"


@lru_cache
def shapes() -> dict:
    """What the 3D page is made of, in millimetres."""
    return json.loads(SHAPES_PATH.read_text(encoding="utf-8"))


def mm(value: float, digits: int = 2) -> str:
    """A size as it is written on a drawing: no more digits than it has."""
    text = f"{round(value, digits) + 0.0:.{digits}f}"
    return text.rstrip("0").rstrip(".") if "." in text else text


# --------------------------------------------------------------------------- #
# Seeing a print: exact edges, from any side or cut open
# --------------------------------------------------------------------------- #

EPS = 1e-6
NONE, CUT, FACE = -1, 0, 1  # what a line of sight meets


@dataclass(frozen=True)
class Solid:
    """One convex block, wedge or round post of a print. Holes go straight down through it."""

    y0: float
    y1: float
    bottom: tuple[float, float, float, float]  # x from, x to, z from, z to
    top: tuple[float, float, float, float]
    holes: tuple[dict, ...] = ()
    round: tuple[float, float, float] | None = None  # x, z, radius

    def planes(self) -> tuple[Array, Array]:
        """Its six faces as normals n and offsets k: inside, n · p ≤ k."""
        h = self.y1 - self.y0
        n = [(0.0, 1.0, 0.0), (0.0, -1.0, 0.0)]
        k = [self.y1, -self.y0]
        for i, (axis, sign) in enumerate(((0, -1), (0, 1), (2, -1), (2, 1))):
            low, high = self.bottom[i], self.top[i]
            slope = (high - low) / h
            normal = [0.0, -sign * slope, 0.0]
            normal[axis] = float(sign)
            n.append(tuple(normal))
            k.append(sign * (low - slope * self.y0))
        return np.array(n), np.array(k)

    def corners(self) -> tuple[Array, Array]:
        """The four corners of its underside and of its top, in the same order."""
        loop = lambda r, y: np.array([(r[a], y, r[b]) for a, b in ((0, 2), (1, 2), (1, 3), (0, 3))])  # noqa: E731
        return loop(self.bottom, self.y0), loop(self.top, self.y1)


def solids_of(blocks: Iterable[dict]) -> tuple[Solid, ...]:
    """The blocks of ``shapes.json``."""
    return tuple(
        Solid(
            b["y"][0], b["y"][1], tuple(b["bottom"]), tuple(b["top"]),
            tuple(b.get("holes", ())), tuple(b["round"]) if b.get("round") else None,
        )
        for b in blocks
    )  # fmt: skip


@dataclass(frozen=True)
class Look:
    """A direction to look in. On the sheet *right* runs to the right and *up* upwards."""

    right: tuple[int, int, int]
    up: tuple[int, int, int]

    @property
    def along(self) -> Array:
        """The way that the eye looks."""
        return np.cross(self.up, self.right).astype(float)

    def flat(self, points: Array) -> Array:
        """Points in space as (u, v) on the sheet, with v downwards."""
        p = np.atleast_2d(points)
        return np.stack([p @ np.array(self.right, float), -(p @ np.array(self.up, float))], axis=1)

    def space(self, uv: Array, depth: float) -> Array:
        """Back into space, on the plane at *depth* along the way of looking."""
        return np.outer(uv[:, 0], self.right) - np.outer(uv[:, 1], self.up) + depth * self.along


#: From above, with x or z along the sheet; and level, towards each side.
ABOVE = Look((1, 0, 0), (0, 0, -1))
ABOVE_TURNED = Look((0, 0, 1), (1, 0, 0))
BELOW = Look((1, 0, 0), (0, 0, 1))
BELOW_TURNED = Look((0, 0, 1), (-1, 0, 0))
FROM_Z = Look((1, 0, 0), (0, 1, 0))  # from +z, towards −z
FROM_MINUS_Z = Look((-1, 0, 0), (0, 1, 0))
FROM_X = Look((0, 0, -1), (0, 1, 0))
FROM_MINUS_X = Look((0, 0, 1), (0, 1, 0))


def _in_hole(hole: dict, x: Array, z: Array) -> Array:
    if "r" in hole:
        return (x - hole["x"]) ** 2 + (z - hole["z"]) ** 2 < hole["r"] ** 2 - EPS
    return (abs(x - hole["x"]) < hole["w"] / 2 - EPS) & (abs(z - hole["z"]) < hole["d"] / 2 - EPS)


def sight(solids: Sequence[Solid], look: Look, uv: Array, at: float | None = None) -> tuple:
    """What the eye meets at each point of the sheet: how far away, what, and which way it faces.

    With *at*, everything nearer than that is cut away.
    """
    way = look.along
    start = look.space(uv, -1e4 if at is None else at)
    count = len(uv)
    far, kind, facing = np.full(count, np.inf), np.full(count, NONE), np.zeros((count, 3))
    level = abs(way[1]) < EPS
    for s in solids:
        if s.round:
            cx, cz, r = s.round
            if level:
                w = np.array([way[0], way[2]])
                rel = start[:, [0, 2]] - (cx, cz)
                b = rel @ w
                c = (rel**2).sum(1) - r * r
                inside = b * b - c
                hits = (inside > EPS) & (start[:, 1] < s.y1 - EPS) & (start[:, 1] > s.y0 + EPS)
                root = np.sqrt(np.maximum(inside, 0))
                enter, leave = -b - root, -b + root
                spot = start + enter[:, None] * way
                normal = (spot - (cx, 0, cz)) / r
                normal[:, 1] = 0
            else:
                hits = (start[:, 0] - cx) ** 2 + (start[:, 2] - cz) ** 2 < r * r - EPS
                ends = np.stack([(s.y0 - start[:, 1]) / way[1], (s.y1 - start[:, 1]) / way[1]])
                enter, leave = ends.min(0), ends.max(0)
                normal = np.tile(-way, (count, 1))
        else:
            n, k = s.planes()
            speed, room = n @ way, k - start @ n.T
            enter, leave = np.full(count, -np.inf), np.full(count, np.inf)
            hits, face = np.ones(count, bool), np.zeros(count, int)
            for i in range(6):
                if abs(speed[i]) < EPS:
                    hits &= room[:, i] > EPS
                    continue
                t = room[:, i] / speed[i]
                if speed[i] < 0:
                    face = np.where(t > enter, i, face)
                    enter = np.maximum(enter, t)
                else:
                    leave = np.minimum(leave, t)
            hits &= leave - enter > EPS
            unit = n / np.linalg.norm(n, axis=1, keepdims=True)
            normal = unit[face]
        hits &= leave > EPS
        x, z = start[:, 0], start[:, 2]
        for hole in s.holes:
            void = _in_hole(hole, x, z)
            if not level:
                hits &= ~void
                continue
            # A cut that runs through a hole: the eye sees its far wall.
            void &= hits & (enter <= EPS)
            if not void.any():
                continue
            if "r" in hole:
                rel = np.stack([x - hole["x"], z - hole["z"]], 1)
                w = np.array([way[0], way[2]])
                b = rel @ w
                out = -b + np.sqrt(np.maximum(b * b - (rel**2).sum(1) + hole["r"] ** 2, 0))
            else:
                half = hole["w"] / 2 if abs(way[0]) > 0.5 else hole["d"] / 2
                mid = (hole["x"] - x) * way[0] + (hole["z"] - z) * way[2]
                out = mid + half
            enter = np.where(void, out, enter)
            normal = np.where(void[:, None], -way, normal)
        near = np.maximum(enter, 0)
        mark = np.where(enter <= EPS, CUT, FACE)
        better = hits & ((near < far - EPS) | ((near < far + EPS) & (mark == CUT) & (kind != CUT)))
        far = np.where(better, near, far)
        kind = np.where(better, mark, kind)
        facing = np.where(better[:, None], normal, facing)
    return far, kind, facing


def _differs(a: tuple, b: tuple, uv_a: Array, uv_b: Array, look: Look, at: float | None) -> Array:
    """Whether there is an edge between two neighbouring points of the sheet."""
    (ta, ka, na), (tb, kb, nb) = a, b
    start = -1e4 if at is None else at
    pa = look.space(uv_a, start) + np.where(np.isfinite(ta), ta, 0)[:, None] * look.along
    pb = look.space(uv_b, start) + np.where(np.isfinite(tb), tb, 0)[:, None] * look.along
    same_way = (na * nb).sum(1) > 0.995
    flush = abs(((pa - pb) * na).sum(1)) < 0.012
    faces = (ka == FACE) & (kb == FACE)
    return (ka != kb) | (faces & ~(same_way & flush))


def _plane_cut(solid: Solid, look: Look, at: float) -> list[tuple[Array, Array]]:
    """The outline of a block where a plane goes through it, as segments on the sheet."""
    low, high = solid.corners()
    rims = [(p[i], p[(i + 1) % 4]) for p in (low, high) for i in range(4)] + list(
        zip(low, high, strict=True)
    )
    found = []
    for a, b in rims:
        da, db = a @ look.along - at, b @ look.along - at
        if da * db < 0:
            found.append(a + (b - a) * da / (da - db))
    if len(found) < 3:
        return []
    uv = look.flat(np.array(found))
    middle = uv.mean(0)
    uv = uv[np.argsort(np.arctan2(uv[:, 1] - middle[1], uv[:, 0] - middle[0]))]
    return [(uv[i], uv[(i + 1) % len(uv)]) for i in range(len(uv))]


def edges(
    solids: Sequence[Solid], look: Look, at: float | None = None
) -> list[tuple[Point, Point]]:
    """Every edge that can be seen, as straight lines on the sheet. Round ones come apart."""
    raw: list[tuple[Array, Array]] = []
    level = abs(look.along[1]) < EPS
    for s in solids:
        if s.round:
            if level:
                x, z, r = s.round
                m = look.flat(np.array([[x, s.y0, z], [x, s.y1, z]]))
                for d in (-r, r):
                    raw.append((m[0] + (d, 0), m[1] + (d, 0)))
                raw += [(m[i] - (r, 0), m[i] + (r, 0)) for i in (0, 1)]
                if at is not None:
                    away = (x * look.along[0] + z * look.along[2]) - at
                    if abs(away) < r:
                        half = math.sqrt(r * r - away * away)
                        raw += [(m[0] + (d, 0), m[1] + (d, 0)) for d in (-half, half)]
            continue
        low, high = (look.flat(c) for c in s.corners())
        for loop in (low, high):
            raw += [(loop[i], loop[(i + 1) % 4]) for i in range(4)]
        raw += list(zip(low, high, strict=True))
        if at is not None:
            raw += _plane_cut(s, look, at)
        for hole in s.holes:
            if "r" in hole:
                if level and at is not None:
                    c = look.flat(
                        np.array([[hole["x"], s.y0, hole["z"]], [hole["x"], s.y1, hole["z"]]])
                    )
                    away = (hole["x"] * look.along[0] + hole["z"] * look.along[2]) - at
                    if abs(away) < hole["r"]:
                        half = math.sqrt(hole["r"] ** 2 - away**2)
                        raw += [(c[0] + (d, 0), c[1] + (d, 0)) for d in (-half, half)]
                continue
            x, z, w, d = hole["x"], hole["z"], hole["w"] / 2, hole["d"] / 2
            for y in (s.y0, s.y1):
                loop = look.flat(
                    np.array(
                        [[x - w, y, z - d], [x + w, y, z - d], [x + w, y, z + d], [x - w, y, z + d]]
                    )
                )
                raw += [(loop[i], loop[(i + 1) % 4]) for i in range(4)]
            if level:
                ends = look.flat(
                    np.array(
                        [[x - w, y, z - d] for y in (s.y0, s.y1)]
                        + [[x + w, y, z + d] for y in (s.y0, s.y1)]
                    )
                )
                raw += [(ends[0], ends[1]), (ends[2], ends[3])]
    lines: dict[tuple, tuple[Array, Array]] = {}
    for a, b in raw:
        a, b = np.round(a, 4), np.round(b, 4)
        if np.allclose(a, b, atol=1e-3):
            continue
        a, b = (a, b) if tuple(a) < tuple(b) else (b, a)
        lines[(*a, *b)] = (a, b)
    # Lines along the same row or column are cut wherever any other line could cross them.
    us = np.unique(np.concatenate([[a[0], b[0]] for a, b in lines.values()]))
    vs = np.unique(np.concatenate([[a[1], b[1]] for a, b in lines.values()]))
    slanted = [(a, b) for a, b in lines.values() if a[0] != b[0] and a[1] != b[1]]
    rows: dict[float, list] = {}
    columns: dict[float, list] = {}
    for a, b in lines.values():
        if a[1] == b[1]:
            rows.setdefault(a[1], []).append((a[0], b[0]))
        elif a[0] == b[0]:
            columns.setdefault(a[0], []).append((a[1], b[1]))
    pieces: list[tuple[Point, Point]] = []

    def split(spans: list, stops: Array) -> list[tuple[float, float]]:
        found = []
        for p, q in zip(stops, stops[1:], strict=False):
            mid = (p + q) / 2
            if any(min(s) < mid < max(s) for s in spans):
                found.append((p, q))
        return found

    for v, spans in rows.items():
        extra = [
            a[0] + (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1])
            for a, b in slanted
            if min(a[1], b[1]) < v < max(a[1], b[1])
        ]
        pieces += [
            ((p, v), (q, v)) for p, q in split(spans, np.unique(np.concatenate([us, extra])))
        ]
    for u, spans in columns.items():
        extra = [
            a[1] + (b[1] - a[1]) * (u - a[0]) / (b[0] - a[0])
            for a, b in slanted
            if min(a[0], b[0]) < u < max(a[0], b[0])
        ]
        pieces += [
            ((u, p), (u, q)) for p, q in split(spans, np.unique(np.concatenate([vs, extra])))
        ]
    for a, b in slanted:
        ts = {0.0, 1.0}
        for i, stops in ((0, us), (1, vs)):
            ts |= {float(t) for t in (stops - a[i]) / (b[i] - a[i]) if 0 < t < 1}
        for p, q in slanted:
            cross = (b[0] - a[0]) * (q[1] - p[1]) - (b[1] - a[1]) * (q[0] - p[0])
            if abs(cross) > EPS:
                t = ((p[0] - a[0]) * (q[1] - p[1]) - (p[1] - a[1]) * (q[0] - p[0])) / cross
                if 0 < t < 1:
                    ts.add(float(t))
        order = sorted(ts)
        pieces += [
            (tuple(a + (b - a) * p), tuple(a + (b - a) * q))
            for p, q in zip(order, order[1:], strict=False)
            if q - p > 1e-4
        ]
    if not pieces:
        return []
    kept = _seen(
        solids, look, at, np.array([p for p, _ in pieces]), np.array([q for _, q in pieces])
    )
    return _joined([p for p, keep in zip(pieces, kept, strict=True) if keep])


def _seen(solids: Sequence[Solid], look: Look, at: float | None, a: Array, b: Array) -> Array:
    """Which of these short lines are edges: what lies on their two sides differs."""
    way = b - a
    length = np.linalg.norm(way, axis=1, keepdims=True)
    side = np.stack([-way[:, 1], way[:, 0]], 1) / length * 0.004
    middle = (a + b) / 2 + way * 0.013  # off the exact middle, where a corner may lie
    left, right = middle + side, middle - side
    return _differs(
        sight(solids, look, left, at), sight(solids, look, right, at), left, right, look, at
    )


def _joined(lines: list[tuple[Point, Point]]) -> list[tuple[Point, Point]]:
    """Pieces of the same straight line that touch, as one."""
    groups: dict[tuple, list] = {}
    for a, b in lines:
        dx, dy = b[0] - a[0], b[1] - a[1]
        size = math.hypot(dx, dy)
        dx, dy = dx / size, dy / size
        groups.setdefault((round(dx, 3), round(dy, 3), round(a[0] * dy - a[1] * dx, 2)), []).append(
            (a[0] * dx + a[1] * dy, b[0] * dx + b[1] * dy, a, b)
        )
    found = []
    for spans in groups.values():
        spans.sort(key=lambda s: s[0])
        _, end, first, last = spans[0]
        for start, stop, a, b in spans[1:]:
            if start <= end + 1e-3:
                if stop > end:
                    end, last = stop, b
            else:
                found.append((first, last))
                end, first, last = stop, a, b
        found.append((first, last))
    return [((float(a[0]), float(a[1])), (float(b[0]), float(b[1]))) for a, b in found]


def rounds(solids: Sequence[Solid], look: Look) -> list[tuple[Point, float, float, list[bool]]]:
    """Every circle, seen from above or below: its middle, radius, height and which parts show."""
    circles = {}
    for s in solids:
        if s.round:
            circles[(round(s.round[0], 3), round(s.round[1], 3), round(s.round[2], 3))] = s.y1
        for h in s.holes:
            if "r" in h:
                circles.setdefault((round(h["x"], 3), round(h["z"], 3), round(h["r"], 3)), s.y1)
    found = []
    turn = np.linspace(0, 2 * math.pi, 73)[:-1] + math.pi / 72
    for (x, z, r), y in circles.items():
        ring = lambda q, x=x, z=z, y=y: look.flat(  # noqa: E731
            np.stack([x + q * np.cos(turn), np.full(72, y), z + q * np.sin(turn)], 1)
        )
        inner, outer = ring(r - 0.004), ring(r + 0.004)
        shown = _differs(
            sight(solids, look, inner), sight(solids, look, outer), inner, outer, look, None
        )
        if shown.any():
            centre = look.flat(np.array([[x, y, z]]))[0]
            found.append(((float(centre[0]), float(centre[1])), r, y, shown.tolist()))
    return found


def heights_at(solids: Sequence[Solid], look: Look, uv: Array) -> Array:
    """The height of what is seen from above at each point. Not a number where there is nothing."""
    far, kind, _ = sight(solids, look, uv)
    y = look.space(uv, -1e4)[:, 1] + np.where(np.isfinite(far), far, 0) * look.along[1]
    return np.where(kind == NONE, np.nan, y)


def bounds(solids: Sequence[Solid]) -> tuple[float, float, float, float, float, float]:
    """x from, x to, y from, y to, z from, z to."""
    xs = [v for s in solids for v in (s.bottom[0], s.bottom[1], s.top[0], s.top[1])]
    zs = [v for s in solids for v in (s.bottom[2], s.bottom[3], s.top[2], s.top[3])]
    return min(xs), max(xs), min(s.y0 for s in solids), max(s.y1 for s in solids), min(zs), max(zs)


# --------------------------------------------------------------------------- #
# Putting views on a sheet
# --------------------------------------------------------------------------- #

PLASTIC, LOW, HIGH = "#f3f6fd", (238, 243, 255), (126, 160, 228)
CUT_INK = "#b4552d"


def tint(part: float) -> str:
    """A shade for a height: 0 is the lowest and lightest, 1 the highest."""
    return "#" + "".join(f"{round(a + (b - a) * part):02x}" for a, b in zip(LOW, HIGH, strict=True))


@dataclass
class Placed:
    """A view on its sheet: *k* pixels to a millimetre, with the point *u, v* at *x, y*."""

    sheet: Draft
    x: float
    y: float
    k: float
    u: float = 0.0
    v: float = 0.0

    def at(self, u: float, v: float) -> Point:
        return self.x + (u - self.u) * self.k, self.y + (v - self.v) * self.k

    def poly(
        self,
        points: Iterable[Point],
        fill: str,
        ink: str = "none",
        width: float = 0,
        more: str = "",
    ) -> None:
        d = " ".join(f"{x:.2f},{y:.2f}" for x, y in (self.at(*p) for p in points))
        ink, width = (ink, width) if width else ("none" if fill.startswith("url") else fill, 0.6)
        stroke = f' stroke="{ink}" stroke-width="{width:g}"'  # its own colour closes the joints
        self.sheet.shapes.append(f'<polygon points="{d}" fill="{fill}"{stroke}{more}/>')

    def box(
        self,
        u0: float,
        v0: float,
        u1: float,
        v1: float,
        fill: str,
        ink: str = INK,
        width: float = 1,
        r: float = 0,
        dash: str = "",
    ) -> None:
        (x0, y0), (x1, y1) = self.at(min(u0, u1), min(v0, v1)), self.at(max(u0, u1), max(v0, v1))
        rx = f' rx="{r * self.k:.2f}"' if r else ""
        dashes = f' stroke-dasharray="{dash}"' if dash else ""
        self.sheet.shapes.append(
            f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}"{rx} '
            f'fill="{fill}" stroke="{ink}" stroke-width="{width:g}"{dashes}/>'
        )

    def disc(
        self,
        u: float,
        v: float,
        r: float,
        fill: str,
        ink: str = INK,
        width: float = 1,
        dash: str = "",
    ) -> None:
        x, y = self.at(u, v)
        dashes = f' stroke-dasharray="{dash}"' if dash else ""
        self.sheet.shapes.append(
            f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r * self.k:.2f}" fill="{fill}" '
            f'stroke="{ink}" stroke-width="{width:g}"{dashes}/>'
        )

    def path(
        self, points: Iterable[Point], ink: str = INK, width: float = 1.2, dash: str = ""
    ) -> None:
        self.sheet.line([self.at(*p) for p in points], ink, width, dash)

    def edges(self, found: Iterable[tuple[Point, Point]], width: float = 1.3) -> None:
        d = "".join(
            "M{:.2f} {:.2f}L{:.2f} {:.2f}".format(*self.at(*a), *self.at(*b)) for a, b in found
        )
        self.sheet.shapes.append(
            f'<path d="{d}" fill="none" stroke="{INK}" stroke-width="{width:g}" stroke-linecap="round"/>'
        )


def draw_circles(
    view: Placed, solids: Sequence[Solid], look: Look, fill: bool = True
) -> list[tuple[Point, float]]:
    """The round holes and posts, each as far as it shows. Returns those that show whole."""
    whole = []
    for (u, v), r, _, shown in rounds(solids, look):
        if all(shown):
            view.disc(u, v, r, "none", width=1.2)
            whole.append(((u, v), r))
            continue
        run: list[Point] = []
        turn = [2 * math.pi * i / 72 for i in range(73)]
        for i, on in enumerate(shown):
            if on:
                ends = [(u + r * math.cos(a), v + r * math.sin(a)) for a in turn[i : i + 2]]
                run = [*run, ends[1]] if run else ends
            elif run:
                view.path(run)
                run = []
        if run:
            view.path(run)
    return whole


def draw_plan(view: Placed, solids: Sequence[Solid], look: Look) -> list[float]:
    """A print seen from above, a shade for each height. Returns its heights."""
    base = min(s.y0 for s in solids)
    levels = sorted({round(s.y1 - base, 2) for s in solids})
    top = max(levels)
    shade = lambda y: tint((y - base) / top if top else 0)  # noqa: E731

    def flat(loop: Sequence[float], y: float) -> list[Point]:
        corners = [(loop[a], y, loop[b]) for a, b in ((0, 2), (1, 2), (1, 3), (0, 3))]
        return [tuple(p) for p in look.flat(np.array(corners))]

    for s in sorted(solids, key=lambda s: s.y1):
        if s.round:
            (u, v), r = look.flat(np.array([[s.round[0], s.y1, s.round[1]]]))[0], s.round[2]
            view.disc(u, v, r, shade(s.y1), "none", 0)
            continue
        if s.bottom != s.top:
            view.poly(flat(s.bottom, s.y0), shade((s.y0 + s.y1) / 2))
        view.poly(flat(s.top, s.y1), shade(s.y1))
    for s in solids:
        for h in s.holes:
            uv = look.flat(np.array([[h["x"], s.y1, h["z"]]]))
            y = heights_at(solids, look, uv)[0]
            fill = "#ffffff" if math.isnan(y) else shade(y)
            if "r" in h:
                view.disc(*uv[0], h["r"], fill, "none", 0)
            else:
                loop = (
                    h["x"] - h["w"] / 2,
                    h["x"] + h["w"] / 2,
                    h["z"] - h["d"] / 2,
                    h["z"] + h["d"] / 2,
                )
                view.poly(flat(loop, s.y1), fill)
    view.edges(edges(solids, look))
    return levels


def draw_side(view: Placed, solids: Sequence[Solid], look: Look, at: float | None = None) -> None:
    """A print seen from one side, or cut open at *at* with the cut faces hatched."""
    if at is not None and "cutface" not in "".join(view.sheet.shapes[:3]):
        view.sheet.shapes.insert(0, (
            '<defs><pattern id="cutface" width="7" height="7" patternUnits="userSpaceOnUse" '
            'patternTransform="rotate(45)"><rect width="7" height="7" fill="#fbe9df"/>'
            f'<path d="M0 0V7" stroke="{CUT_INK}" stroke-width="1.5"/></pattern></defs>'))  # fmt: skip
    way = look.along
    for s in solids:
        low, high = s.corners()
        everything = np.concatenate([low, high])
        if at is not None and (everything @ way).max() <= at + EPS:
            continue
        uv = look.flat(everything)
        view.poly(_hull(uv), PLASTIC)
    if at is not None:
        for s in solids:
            if s.round:
                x, z, r = s.round
                away = x * way[0] + z * way[2] - at
                if abs(away) < r:
                    half = math.sqrt(r * r - away * away)
                    m = look.flat(np.array([[x, s.y0, z], [x, s.y1, z]]))
                    view.poly(
                        [
                            (m[0][0] - half, m[0][1]),
                            (m[0][0] + half, m[0][1]),
                            (m[1][0] + half, m[1][1]),
                            (m[1][0] - half, m[1][1]),
                        ],
                        "url(#cutface)",
                    )
                continue
            if cut := _plane_cut(s, look, at):
                view.poly([tuple(a) for a, _ in cut], "url(#cutface)")
            for h in s.holes:
                away = h["x"] * way[0] + h["z"] * way[2] - at
                across, deep = (
                    (h["r"], h["r"])
                    if "r" in h
                    else (
                        (h["d"] / 2, h["w"] / 2) if abs(way[0]) > 0.5 else (h["w"] / 2, h["d"] / 2)
                    )
                )
                if abs(away) < deep:
                    half = math.sqrt(deep**2 - away**2) if "r" in h else across
                    m = look.flat(np.array([[h["x"], s.y0, h["z"]], [h["x"], s.y1, h["z"]]]))
                    view.poly(
                        [
                            (m[0][0] - half, m[0][1]),
                            (m[0][0] + half, m[0][1]),
                            (m[1][0] + half, m[1][1]),
                            (m[1][0] - half, m[1][1]),
                        ],
                        PLASTIC,
                    )
    view.edges(edges(solids, look, at))


def _hull(points: Array) -> list[Point]:
    """The convex outline of a few points."""
    pts = sorted({(round(float(u), 4), round(float(v), 4)) for u, v in points})
    if len(pts) < 3:
        return pts

    def half(order: list[Point]) -> list[Point]:
        out: list[Point] = []
        for p in order:
            while (
                len(out) > 1
                and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1])
                - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])
                <= 0
            ):
                out.pop()
            out.append(p)
        return out[:-1]

    return half(pts) + half(pts[::-1])


def ruler_below(
    view: Placed,
    places: Iterable[float],
    start: float,
    edge: float,
    row: float,
    *,
    gap: float = 14,
    size: int = 11,
) -> None:
    """Every place along the sheet, measured from *start*, below the view."""
    found = sorted(set(places))
    screen = [view.at(u, 0)[0] for u in found]
    foot = view.at(0, edge)[1]
    for u, px, lx in zip(found, screen, _spread(screen, gap), strict=True):
        view.sheet.line([(px, foot + 3), (px, row - 16), (lx, row - 5), (lx, row)], DIM, 0.6)
        view.sheet.put(
            lx + 4,
            row + 4,
            mm(abs(u - start)),
            size=size,
            ink=DIM,
            anchor="end",
            bold=True,
            turn=True,
        )


def ruler_left(
    view: Placed,
    places: Iterable[float],
    start: float,
    edge: float,
    column: float,
    *,
    gap: float = 13,
    size: int = 11,
) -> None:
    """Every place up the sheet, measured from *start*, to the left of the view."""
    found = sorted(set(places))
    screen = [view.at(0, v)[1] for v in found]
    side = view.at(edge, 0)[0]
    for v, py, ly in zip(found, screen, _spread(screen, gap), strict=True):
        view.sheet.line(
            [(side - 3, py), (column + 16, py), (column + 5, ly), (column, ly)], DIM, 0.6
        )
        view.sheet.put(
            column - 4, ly + 4, mm(abs(v - start)), size=size, ink=DIM, anchor="end", bold=True
        )


def scale_bar(s: Draft, x: float, y: float, k: float, long: int = 50) -> None:
    """A bar to check the drawing's size against, on a screen or on paper."""
    for i in range(5):
        s.shapes.append(
            f'<rect x="{x + i * long * k / 5:.2f}" y="{y:g}" width="{long * k / 5:.2f}" height="7" '
            f'fill="{INK if i % 2 == 0 else "#ffffff"}" stroke="{INK}" stroke-width="0.8"/>'
        )
    s.put(x, y + 21, "0", size=11, ink=MUTED)
    s.put(x + long * k, y + 21, f"{long} mm", size=11, ink=MUTED)


# --------------------------------------------------------------------------- #
# The prints
# --------------------------------------------------------------------------- #

#: What a round hole or post of this radius is for.
ROUND_USE = {
    1.9: "Hole for a peg",
    1.7: "Hole, M3 nylon screw goes through",
    1.3: "Pilot, M3 nylon screw cuts its thread",
    1.6: "Peg",
}
FROM_PAGE = {ABOVE_TURNED: (FROM_MINUS_X, FROM_Z), ABOVE: (FROM_Z, FROM_X)}  # views A and B


@dataclass(frozen=True)
class PrintView:
    """How a print is laid out on its sheet."""

    k: float  # pixels to a millimetre
    turned: bool  # its length along the sheet
    #: Cuts: a letter, "A" or "B" for the side it is seen from, and where it runs, in shapes.json's frame.
    cuts: tuple[tuple[str, str, float], ...] = ()
    #: What the numbers do not say.
    notes: tuple[str, ...] = ()


PRINT_VIEWS: dict[str, PrintView] = {
    "phone_cradle": PrintView(5.6, True, (("C", "A", 0.6), ("D", "A", 14.53), ("E", "B", 44.58), ("F", "B", 100.42))),
    "cradle_arm": PrintView(8.6, True, (("C", "A", 0.4), ("D", "B", 142.0), ("E", "B", 202.42))),
    "sensor_hatch": PrintView(11, True, (("C", "A", -0.6), ("D", "B", 44.0))),
    "electronics_base": PrintView(6.6, True, (("C", "A", -104.53), ("D", "A", -170.0), ("E", "B", 10.42))),
    "hub_tray": PrintView(11, True, (("C", "A", -104.53), ("D", "B", 25.35))),
    "path_c_tray": PrintView(13, True, (("C", "A", -112.03), ("D", "B", 10.42))),
    "button_pod": PrintView(10, False, (("C", "A", -13.0), ("D", "B", -30.0))),
    "mixer_tray": PrintView(12, True, (("C", "A", -266.43), ("D", "B", 40.5))),
    "card_tray": PrintView(8.4, True, (("C", "A", -204.0), ("D", "B", 54.0))),
    "sensor_jig": PrintView(12, False, (("C", "A", 55.0), ("D", "B", -1.0))),
}  # fmt: skip

LEFT, RIGHT_COLUMN = 128, 440


def print_solids(key: str) -> tuple[Solid, ...]:
    """A print's blocks."""
    return solids_of(shapes()["prints"][key])


def edge_places(
    found: list[tuple[Point, Point]], least: float = 1.0
) -> tuple[list[float], list[float]]:
    """Every place across and up the sheet where an edge of some length runs."""
    us = {round(a[0], 2) for a, b in found if a[0] == b[0] and abs(a[1] - b[1]) >= least}
    vs = {round(a[1], 2) for a, b in found if a[1] == b[1] and abs(a[0] - b[0]) >= least}
    for a, b in found:  # where a slope starts and ends
        if a[0] != b[0] and a[1] != b[1]:
            us |= {round(a[0], 2), round(b[0], 2)}
            vs |= {round(a[1], 2), round(b[1], 2)}
    return sorted(us), sorted(vs)


def holes_of(solids: Sequence[Solid], look: Look, start: Point) -> list[dict]:
    """Every hole, slot, peg and boss, by its place on the sheet from the lower left corner."""
    found: dict[tuple, dict] = {}
    base = min(s.y0 for s in solids)
    for s in solids:
        here = (
            [{"x": s.round[0], "z": s.round[1], "r": s.round[2], "post": s}]
            if s.round
            else list(s.holes)
        )
        for h in here:
            u, v = look.flat(np.array([[h["x"], 0, h["z"]]]))[0]
            key = (round(u, 2), round(v, 2), "post" in h, h.get("r"))
            one = found.setdefault(
                key, {"u": float(u), "v": float(v), "low": s.y0 - base, "high": s.y1 - base, **h}
            )
            one["low"], one["high"] = min(one["low"], s.y0 - base), max(one["high"], s.y1 - base)
    out = []
    for h in found.values():
        h["across"], h["along"] = h["u"] - start[0], start[1] - h["v"]
        if "r" in h:
            boss = h["r"] > 3
            h["size"] = f"Ø {mm(2 * h['r'])}"
            h["use"] = "Boss" if boss else ROUND_USE[h["r"]]
            if "post" in h:
                h["use"] += f", {mm(h['low'])} to {mm(h['high'])} high"
        else:
            flat = [h["w"], h["d"]] if look.right[0] else [h["d"], h["w"]]
            h["size"] = f"{mm(flat[0])} × {mm(flat[1])}"
            h["use"] = "Slot for hook-and-loop, 4 wide"
        out.append(h)
    order = {"Peg": 0, "Boss": 1, "Hole": 2, "Pilot": 3, "Slot": 4}
    return sorted(
        out, key=lambda h: (order[h["use"].split()[0].rstrip(",:")], h["across"], h["along"])
    )


def table(
    s: Draft,
    x: float,
    y: float,
    columns: Sequence[tuple[str, float]],
    rows: Iterable[Sequence[str]],
    *,
    size: int = 12,
    step: float = 19,
) -> float:
    """A small table. Returns where it ends."""
    left = x
    for name, wide in columns:
        s.put(left, y, name, size=11, anchor="start", ink=MUTED, halo=0)
        left += wide
    s.line([(x, y + 6), (left, y + 6)], MUTED, 0.7)
    y += step + 3
    for row in rows:
        left = x
        for (_, wide), cell in zip(columns, row, strict=True):
            s.put(left, y, str(cell), size=size, anchor="start", halo=0)
            left += wide
        y += step
    return y


def paragraph(
    s: Draft,
    x: float,
    y: float,
    text: str,
    wide: float,
    *,
    size: float = 12.5,
    ink: str = INK,
    bold: bool = False,
) -> float:
    """Text in lines no wider than *wide* pixels. Returns where the next line goes."""
    room, line = int(wide / (size * 0.53)), ""
    for word in text.split():
        if line and len(line) + 1 + len(word) > room:
            s.put(x, y, line, size=size, ink=ink, anchor="start", bold=bold, halo=0)
            y, line = y + size * 1.45, word
        else:
            line = f"{line} {word}".strip()
    s.put(x, y, line, size=size, ink=ink, anchor="start", bold=bold, halo=0)
    return y + size * 1.45


def _cut_line(view: Placed, letter: str, across: bool, at: float, low: float, high: float) -> None:
    """Where a section runs on the plan: a dash-dot line with a letter and an arrow at each end."""
    s, over = view.sheet, 20 / view.k
    ends = (
        [(low - over, at), (high + over, at)] if across else [(at, low - over), (at, high + over)]
    )
    view.path(ends, CUT_INK, 1.1, "14 4 3 4")
    for u, v in ends:
        x, y = view.at(u, v)
        tip = (x, y - 16) if across else (x - 16, y)
        s.line([(x, y), tip], CUT_INK, 1.6)
        turn = -math.pi / 2 if across else math.pi
        s.line(
            [
                tip,
                *(
                    (tip[0] - 7 * math.cos(turn + q), tip[1] - 7 * math.sin(turn + q))
                    for q in (0.45, -0.45)
                ),
            ],
            CUT_INK,
            0.5,
            fill=CUT_INK,
            close=True,
        )
        first = (u, v) == ends[0]
        if across:
            s.put(x + (-10 if first else 10), y + 4, letter, size=14, ink=CUT_INK, bold=True)
        else:
            s.put(x, y + (-6 if first else 16), letter, size=14, ink=CUT_INK, bold=True)


def _heights_left(
    view: Placed, solids: Sequence[Solid], look: Look, at: float | None, side: float
) -> None:
    """Every height of a side view, from the printer's bed, to its left."""
    base = min(s.y0 for s in solids)
    _, vs = edge_places(edges(solids, look, at), 0.8)
    ruler_left(view, vs, -base, side, view.at(side, 0)[0] - 26)


def _print_plan(
    s: Draft, key: str, shape: str, x: float, y: float
) -> tuple[Placed, float, list[dict]]:
    """The view from above with its rulers, holes, feet and cuts. Returns where the next view may start."""
    how, solids = PRINT_VIEWS[key], print_solids(shape)
    look = ABOVE_TURNED if how.turned else ABOVE
    b = bounds(solids)
    corners = look.flat(np.array([[b[0], 0, b[4]], [b[1], 0, b[5]]]))
    (u0, v0), (u1, v1) = corners.min(0), corners.max(0)
    view = Placed(s, x, y, how.k, float(u0), float(v0))
    levels = draw_plan(view, solids, look)
    draw_circles(view, solids, look)
    start = (float(u0), float(v1))
    us, vs = edge_places(edges(solids, look))
    foot = view.at(0, v1)[1]
    ruler_below(view, us, start[0], float(v1), foot + 58)
    ruler_left(view, vs, start[1], float(u0), x - 44)
    extras = shapes()["extras"].get(key, {})
    for part, boxes in extras.items():
        for one in boxes:
            if part == "adapter_saddle":
                continue
            loop = look.flat(np.array([[one[0], 0, one[4]], [one[1], 0, one[5]]]))
            (a, c), (d, e) = loop.min(0), loop.max(0)
            if part == "cradle_feet":
                view.disc((a + d) / 2, (c + e) / 2, (d - a) / 2, "none", MUTED, 0.9, "4 3")
            else:
                view.box(a, c, d, e, "none", MUTED, 0.9, dash="4 3")
    holes = holes_of(solids, look, start)
    for i, h in enumerate(holes, start=1):
        px, py = view.at(h["u"], h["v"])
        if "r" in h:
            px, py = px + h["r"] * how.k * 0.75 + 5, py - h["r"] * how.k * 0.75 - 1
        else:
            px, py = px + (h["w"] if look.right[0] else h["d"]) / 2 * how.k + 8, py + 4
        s.put(px, py, str(i), size=11, bold=True, ink=DIM)
    for letter, like, at in how.cuts:
        # A runs along the sheet, B up it.
        place = look.flat(np.array([[at, 0, 0]] if (like == "A") == how.turned else [[0, 0, at]]))[
            0
        ]
        if like == "A":
            _cut_line(view, letter, True, float(place[1]), float(u0), float(u1))
        else:
            _cut_line(view, letter, False, float(place[0]), float(v0), float(v1))
    _view_arrow(s, "A", ((view.at(u0, 0)[0] + view.at(u1, 0)[0]) / 2, foot + 134), -math.pi / 2)
    _view_arrow(s, "B", (view.at(u1, 0)[0] + 76, view.at(0, (v0 + v1) / 2)[1]), math.pi)
    _height_key(s, x + (float(u1 - u0)) * how.k + 116, y + 4, levels)
    return view, foot + 146, holes


def _view_arrow(s: Draft, letter: str, at: Point, turn: float) -> None:
    tip = (at[0] + 20 * math.cos(turn), at[1] + 20 * math.sin(turn))
    s.line([at, tip], INK, 2)
    s.line(
        [
            tip,
            *(
                (tip[0] - 9 * math.cos(turn + q), tip[1] - 9 * math.sin(turn + q))
                for q in (0.45, -0.45)
            ),
        ],
        INK,
        0.5,
        fill=INK,
        close=True,
    )
    s.put(
        at[0] - 10 * math.cos(turn) + (0 if math.cos(turn) else 13),
        at[1] - 10 * math.sin(turn) + 5,
        letter,
        size=15,
        bold=True,
    )


def _height_key(s: Draft, x: float, y: float, levels: list[float]) -> float:
    s.put(x, y, "Height above the printer's bed", size=11, anchor="start", ink=MUTED, halo=0)
    for i, level in enumerate(levels):
        cx, cy = x + (i % 5) * 70, y + 12 + (i // 5) * 22
        s.shapes.append(
            f'<rect x="{cx}" y="{cy}" width="16" height="14" fill="{tint(level / max(levels))}" stroke="{INK}" stroke-width="0.8"/>'
        )
        s.put(cx + 22, cy + 12, mm(level), size=12, anchor="start", halo=0)
    return y + 12 + ((len(levels) - 1) // 5 + 1) * 22


def _side_views(
    s: Draft,
    key: str,
    shape: str,
    x: float,
    y: float,
    which: Sequence[tuple[str, str, float | None]],
    right: float,
    taken: Point,
) -> float:
    """Views and sections, one below the other, or side by side where there is room.

    *taken* is the lower left corner of the text on the right: rows above it end there.
    """
    how, solids = PRINT_VIEWS[key], print_solids(shape)
    look = ABOVE_TURNED if how.turned else ABOVE
    b = bounds(solids)
    row_x, row_high = x, 0.0
    for letter, like, at in which:
        side = FROM_PAGE[look][0 if like == "A" else 1]
        ends = side.flat(np.array([[b[0], b[2], b[4]], [b[1], b[3], b[5]]]))
        (u0, v0), (u1, v1) = ends.min(0), ends.max(0)
        wide, high = float(u1 - u0) * how.k, float(v1 - v0) * how.k
        if row_x > x and row_x + wide > (right if y > taken[1] else taken[0]):
            row_x, y, row_high = x, y + row_high + 74, 0.0
        view = Placed(s, row_x, y + 22, how.k, float(u0), float(v0))
        s.put(
            row_x,
            y + 4,
            f"View {letter}" if at is None else f"Section {letter}–{letter}",
            size=14,
            anchor="start",
            bold=True,
            ink=INK if at is None else CUT_INK,
        )
        depth = None
        if at is not None:
            place = [at, 0, 0] if abs(side.along[0]) else [0, 0, at]
            depth = float(np.array(place, float) @ side.along)
        draw_side(view, solids, side, depth)
        _heights_left(view, solids, side, depth, float(u0))
        if like == "B":
            us, _ = edge_places(edges(solids, side, depth), 0.8)
            ruler_below(view, us, float(u0), float(v1), view.at(0, v1)[1] + 46, gap=13)
            high += 60
        row_high = max(row_high, high)
        row_x += wide + 110
    return y + row_high + 50


def _holds(spec: config.PrintSpec) -> str:
    does = spec.holds.split(maxsplit=1)[0].rstrip(":") in ("Nothing", "Closes", "Turns")
    return (
        f"{spec.holds}."
        if does
        else f"Holds: {spec.holds[0].lower() if spec.holds[1].islower() else spec.holds[0]}{spec.holds[1:]}."
    )


def _print_notes(s: Draft, key: str, x: float, y: float, wide: float) -> float:
    spec = config.PRINTS[key]
    s.put(x, y, "To make it", size=14, anchor="start", bold=True, halo=0)
    builds = [str(i) for i, b in enumerate(config.BUILDS.values(), start=1) if key in b.prints]
    every = (
        "every build"
        if len(builds) == len(config.BUILDS)
        else f"build {' and '.join(builds)}"
        if len(builds) < 3
        else f"builds {', '.join(builds[:-1])} and {builds[-1]}"
    )
    lines = [
        _holds(spec),
        f"Print {spec.quantity if spec.quantity > 1 else 'one'}, for {every}. {spec.on_bed}, no supports.",
        "PETG first, PLA+ second. Marked with its own name: " + spec.label + ".",
        *PRINT_VIEWS[key].notes,
    ]
    y += 22
    for text in lines:
        y = paragraph(s, x, y, text, wide) + 3
    if spec.measure_first:
        y = paragraph(
            s,
            x,
            y + 4,
            f"Measure first: {', '.join(spec.measure_first)}. This print is drawn for the size in config.py, not for the part in your hand.",
            wide,
            ink=config_warn,
            bold=True,
        )
    return y


config_warn = "#b42318"


def print_sheet(key: str) -> str:
    """One print: from above, from two sides and cut open, with every place and height."""
    how, spec = PRINT_VIEWS[key], config.PRINTS[key]
    solids = print_solids(key)
    b = bounds(solids)
    long, wide = (b[5] - b[4], b[1] - b[0]) if how.turned else (b[1] - b[0], b[5] - b[4])
    right = LEFT + long * how.k + 116
    width = int(right + RIGHT_COLUMN)
    s = Draft(spec.name, "", width, 100)
    s.subtitle = f"To scale, in millimetres. {mm(long)} × {mm(wide)} × {mm(b[3] - b[2])}. Places are measured from the lower left corner, holes to their middle."
    view, low, holes = _print_plan(s, key, key, LEFT, 116)
    y = 116 + 12 + ((len({round(q.y1 - b[2], 2) for q in solids}) - 1) // 5 + 1) * 22 + 34
    if holes:
        s.put(right, y, "Holes, slots and pegs", size=14, anchor="start", bold=True, halo=0)
        rows = [
            (i, mm(h["across"]), mm(h["along"]), h["size"], h["use"])
            for i, h in enumerate(holes, start=1)
        ]
        y = (
            table(
                s,
                right,
                y + 20,
                (("No.", 30), ("Across", 52), ("Up", 48), ("Size", 62), ("What for", 190)),
                rows,
                size=11,
                step=18,
            )
            + 16
        )
    y = _print_notes(s, key, right, y, RIGHT_COLUMN - 30)
    if feet := shapes()["extras"].get(key, {}).get("cradle_feet"):
        y = paragraph(
            s,
            right,
            y + 2,
            f"Dashed circles: {len(feet)} rubber feet, Ø 8, stuck on underneath.",
            RIGHT_COLUMN - 30,
        )
    if shapes()["extras"].get(key, {}).get("module_foam"):
        y = paragraph(
            s,
            right,
            y + 2,
            "Dashed rectangle: foam tape, 1.5 thick, under the board.",
            RIGHT_COLUMN - 30,
        )
    if shapes()["extras"].get(key, {}).get("arm_foot"):
        y = paragraph(
            s,
            right,
            y + 2,
            "Dashed square: the soft foam foot, 12 × 12, cut 6.5 tall.",
            RIGHT_COLUMN - 30,
        )
    views = [("A", "A", None), ("B", "B", None), *how.cuts]
    low = _side_views(s, key, key, LEFT, low + 24, views, width - 40, (right - 40, y))
    end = max(low, y) + 20
    scale_bar(s, LEFT, end, how.k, 50 if long > 60 else 20)
    s.put(
        width - 30,
        end + 10,
        "Drawn from the shapes of the 3D page.",
        size=11,
        anchor="end",
        ink=MUTED,
    )
    s.height = int(end + 44)
    return s.svg()


def hatch_button_sheet() -> str:
    """The smallest print, which is made from CradleSpec and not from blocks."""
    c, spec = config.CRADLE, config.PRINTS["hatch_button"]
    long, wide, thick = c.hatch_button_mm
    screw, head, sunk = c.hatch_screw_mm
    k = 34.0
    s = Draft(
        spec.name,
        f"To scale, in millimetres. {mm(long)} × {mm(wide)} × {mm(thick)}. Print {spec.quantity}.",
        1180,
        760,
    )
    view = Placed(s, 140, 130, k)
    hole = 3.4
    view.box(0, 0, long, wide, tint(0.4), width=1.5, r=wide / 2)
    view.disc(wide / 2, wide / 2, head / 2 + 0.05, tint(0.15), width=1.2)
    view.disc(wide / 2, wide / 2, hole / 2, "#ffffff", width=1.2)
    s.put(140, 116, "From above, as it lies on the printer", size=14, anchor="start", bold=True)
    s.across(140, 140 + wide / 2 * k, 130 + wide * k + 40, mm(wide / 2), start=130 + wide * k)
    s.across(140, 140 + long * k, 130 + wide * k + 74, mm(long), start=130 + wide * k)
    s.down(130, 130 + wide * k, 140 + long * k + 36, mm(wide), start=140 + long * k)
    s.tag(
        view.at(wide / 2 + hole / 2 * 0.7, wide / 2 - hole / 2 * 0.7),
        (460, 84),
        f"Ø {mm(hole)}, through",
        "M3 nylon screw",
    )
    s.tag(
        view.at(wide / 2 + (head / 2 + 0.05) * 0.7, wide / 2 + (head / 2 + 0.05) * 0.7),
        (460, 440),
        f"Ø {mm(head + 0.1)}, countersunk",
        f"{mm(sunk)} deep, for the screw's head",
    )
    side = Placed(s, 140, 560, k)
    s.put(140, 546, "Section through the hole", size=14, anchor="start", bold=True, ink=CUT_INK)
    s.shapes.insert(0, '<defs><pattern id="cutface" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="7" height="7" fill="#fbe9df"/>'
                    f'<path d="M0 0V7" stroke="{CUT_INK}" stroke-width="1.5"/></pattern></defs>')  # fmt: skip
    a, d = head / 2 + 0.05, hole / 2
    m = wide / 2
    side.poly(
        [(0, 0), (m - a, 0), (m - d, sunk), (m - d, thick), (0, thick)], "url(#cutface)", INK, 1.4
    )
    side.poly(
        [(m + a, 0), (long, 0), (long, thick), (m + d, thick), (m + d, sunk)],
        "url(#cutface)",
        INK,
        1.4,
    )
    side.path([(m - a, 0), (m + a, 0)], width=0.8)
    side.path([(m - d, thick), (m + d, thick)], width=0.8)
    s.down(560, 560 + thick * k, 140 + long * k + 36, mm(thick), start=140 + long * k)
    x = 830
    y = _print_notes_plain(s, spec, x, 140, 310)
    y = paragraph(
        s,
        x,
        y + 6,
        f"It turns on a countersunk nylon screw M3 × {mm(screw)}, up into a boss on the cradle's floor. In the rig it hangs the other way up, with the screw's head towards the desk and {mm(c.foot_mm - 0.1 - thick)} clear of it.",
        310,
    )
    scale_bar(s, 140, 690, k, 10)
    s.height = 740
    return s.svg()


def _print_notes_plain(s: Draft, spec: config.PrintSpec, x: float, y: float, wide: float) -> float:
    s.put(x, y, "To make it", size=14, anchor="start", bold=True, halo=0)
    for text in (
        f"{spec.holds}.",
        f"Print {spec.quantity}, for every build. {spec.on_bed}, no supports.",
        f"PETG first, PLA+ second. Marked with its own name: {spec.label}.",
    ):
        y = paragraph(s, x, y + 22 if text.startswith(spec.holds) else y + 3, text, wide)
    return y


# --------------------------------------------------------------------------- #
# The small boards, hole by hole
# --------------------------------------------------------------------------- #

BOARD_FILL, HOLE_FILL, BREAD = "#f1e3cd", "#ffffff", "#f7f8fa"
LETTERS = {"3V3": "3.3 V", "GND": "ground"}


def _ohms(value: str) -> float:
    number, unit = value.split()
    return float(number) * {"Ω": 1, "kΩ": 1e3, "MΩ": 1e6}[unit]


def goes_to(end: str) -> str:
    """The far end of a wire, in words."""
    owner, contact = end.split(".")
    if owner == "esp32":
        return f"ESP32-S3 {_pin_name(contact)} ({contact})"
    side = {"tip": "tip", "sleeve": "sleeve"}
    if owner in ("umc", "umc202"):
        number, part = contact[2], contact[4:]
        return f"input {number}, {side[part]} of its plug"
    names = {
        "uca.left": "white RCA plug, pin",
        "uca.left_gnd": "white RCA plug, ring",
        "trs.tip": "screw plug, L",
        "trs.sleeve": "screw plug, ground",
    }
    if end in names:
        return names[end]
    if owner == "pod":
        return f"pod lead, pin {contact} of its plug"
    raise ValueError(end)


def wires_on(key: str) -> list[dict]:
    """Every wire that comes to a board from elsewhere: its hole, colour, far end and builds."""
    board = config.BOARD_LAYOUTS[key]
    here = geometry.board_pins(board)
    found: dict[tuple[str, str], dict] = {}
    for i, build in enumerate(config.BUILDS.values(), start=1):
        for net in build.nets:
            for a, b in zip(net.ends, net.ends[1:], strict=False):
                for mine, other in ((a, b), (b, a)):
                    if mine not in here or other in here or mine not in board.wire_holes:
                        continue
                    one = found.setdefault(
                        (mine, goes_to(other)),
                        {
                            "hole": board.wire_holes[mine],
                            "colour": net.colour,
                            "to": goes_to(other),
                            "net": net.name,
                            "builds": [],
                        },
                    )
                    one["builds"].append(i)
    order = lambda w: (int(w["hole"][1:]), w["hole"][0])  # noqa: E731
    return sorted(found.values(), key=order)


def builds_of(key: str, name: str) -> list[int]:
    """The numbers of the builds that have this part on this board."""
    return [
        i
        for i, b in enumerate(config.BUILDS.values(), start=1)
        if name in {p.name for p in geometry.board_parts(key, b)}
    ]


def only(builds: Sequence[int], usual: Sequence[int]) -> str:
    """A remark where a thing is not in every build that has the board."""
    if list(builds) == list(usual):
        return ""
    if len(builds) == 1:
        return f"build {builds[0]} only"
    return f"builds {', '.join(map(str, builds[:-1]))} and {builds[-1]}"


@dataclass
class BoardView:
    """One side of a board on its sheet."""

    view: Placed
    board: config.BoardLayout
    mirrored: bool = False

    def spot(self, x: float, z: float) -> Point:
        return (-x if self.mirrored else x), z

    def hole(self, name: str) -> Point:
        return self.spot(*self.board.hole_mm(name))

    def plate(self, *, breadboard: bool = False, over: Sequence[config.BoardPart] = ()) -> None:
        """The board with its holes. No letter or number goes where one of *over* stands."""
        wide, long = self.board.size_mm
        boxes = [reach_of(self.board, p) for p in over]

        def free(x: float, z: float) -> bool:
            return not any(a - 0.4 < x < b + 0.4 and c - 0.4 < z < d + 0.4 for a, b, c, d in boxes)

        v, pitch = self.view, config.BREADBOARD_PITCH_MM
        v.box(
            -wide / 2,
            -long / 2,
            wide / 2,
            long / 2,
            BREAD if breadboard else BOARD_FILL,
            width=1.6,
            r=0.8 if breadboard else 0,
        )
        columns = self.board.columns
        for i, letter in enumerate(columns):
            x = (i - (len(columns) - 1) / 2) * pitch
            u, _ = self.spot(x, 0)
            if letter != "·":
                for z, dy in ((-long / 2, -8), (long / 2, 16)):
                    if not free(x, z + dy / v.k):
                        continue
                    px, py = v.at(u, z)
                    v.sheet.put(px, py + dy, letter, size=12, bold=True, ink=MUTED, halo=0)
        if breadboard:
            for row in range(1, self.board.rows + 1):
                for half in (columns[:5], columns[-5:]):
                    (u0, z), (u1, _) = self.hole(f"{half[0]}{row}"), self.hole(f"{half[-1]}{row}")
                    v.box(
                        min(u0, u1) - 0.9,
                        z - 0.85,
                        max(u0, u1) + 0.9,
                        z + 0.85,
                        "#e4e8ef",
                        "none",
                        0,
                        r=0.8,
                    )
        for row in range(1, self.board.rows + 1):
            z = (row - (self.board.rows + 1) / 2) * pitch
            for side, dx in ((-wide / 2, -10), (wide / 2, 10)):
                if not free(side + dx / v.k, z):
                    continue
                px, py = v.at(side, z)
                v.sheet.put(
                    px + dx,
                    py + 4,
                    str(row),
                    size=11,
                    ink=MUTED,
                    anchor="end" if dx < 0 else "start",
                    halo=0,
                )
            for i, letter in enumerate(columns):
                if letter == "·" and breadboard:
                    continue
                u, _ = self.spot((i - (len(columns) - 1) / 2) * pitch, 0)
                v.disc(
                    u,
                    z,
                    0.5,
                    "#c9d0dc" if breadboard else HOLE_FILL,
                    "#8a7350" if not breadboard else "#8f99a8",
                    0.7,
                )

    def lead(self, a: Point, b: Point, width: float = 0.55, ink: str = "#7d8696") -> None:
        self.view.sheet.line([self.view.at(*a), self.view.at(*b)], ink, width * self.view.k)

    def part(self, part: config.BoardPart) -> None:
        """A part from above, at its real size."""
        v, box = self.view, geometry.part_box(self.board, part)
        legs = [self.board.hole_mm(h) for h in part.legs.values()]
        (x0, x1, z0, z1) = box
        lying = part.part in ("resistor", "signal_diode", "schottky")
        if lying or part.part in ("c1", "c2", "c3", "fuse"):
            first, second = legs[0], legs[1]
            self.lead(first, second)
            along = abs(first[0] - second[0]) > abs(first[1] - second[1])
            fill = {
                "resistor": RESISTOR_BLUE,
                "signal_diode": "#d98a72",
                "schottky": "#3a3d48",
                "c1": "#d9695c",
                "c2": "#9dbdf0",
                "c3": "#f3bd94",
                "fuse": "#f4cf6a",
            }[part.part]
            v.box(x0, z0, x1, z1, fill, width=1, r=0.7)
            sign = 1 if (second[0 if along else 1] > first[0 if along else 1]) else -1
            middle = ((x0 + x1) / 2, (z0 + z1) / 2)
            bands: list[tuple[float, float, str]] = []
            if part.part == "resistor":
                bands = [
                    (at, 0.5, BAND_INK[name])
                    for at, name in zip(BAND_AT, resistor_bands(_ohms(part.value)), strict=True)
                ]
            elif part.part in ("signal_diode", "schottky"):  # the band is at the cathode
                near = 1 if list(part.legs)[1] == "cathode" else -1
                bands = [
                    (
                        near * (abs(x1 - x0) if along else abs(z1 - z0)) * 0.33,
                        0.6,
                        "#14161c" if part.part == "signal_diode" else "#eef0f4",
                    )
                ]
            for at, wide, ink in bands:
                c = (
                    (middle[0] + sign * at, middle[1])
                    if along
                    else (middle[0], middle[1] + sign * at)
                )
                if along:
                    v.box(c[0] - wide / 2, z0, c[0] + wide / 2, z1, ink, "none", 0)
                else:
                    v.box(x0, c[1] - wide / 2, x1, c[1] + wide / 2, ink, "none", 0)
            if bands:
                v.box(x0, z0, x1, z1, "none", width=1, r=0.7)
        elif part.part in ("sensor_connector", "pod_connector"):
            v.box(x0, z0, x1, z1, "#f6f7fa", width=1.3)
            sign = 1 if part.facing[1] == "+" else -1
            for n, (x, z) in zip(part.legs, legs, strict=True):
                v.box(x - 0.32, z - 0.32, x + 0.32, z + 0.32, "#c6a24a", width=0.6)
                px, py = v.at(
                    x + (sign * 2.2 if part.facing[0] == "x" else 0),
                    z + (sign * 2.2 if part.facing[0] == "z" else 0),
                )
                v.sheet.put(px, py + 4, n, size=11, bold=True, ink=DIM, halo=0)
        elif part.part == "sync_socket":
            v.box(x0, z0, x1, z1, "#565b69", width=1.2)
            r, out = config.MINI_SOCKET.nose_mm[0] / 2, config.MINI_SOCKET.nose_mm[1]
            x, z = self.board.hole_mm(part.legs["sleeve"])
            nose = {
                "x-": (x0 - out, z - r, x0, z + r),
                "x+": (x1, z - r, x1 + out, z + r),
                "z-": (x - r, z0 - out, x + r, z0),
                "z+": (x - r, z1, x + r, z1 + out),
            }[part.facing]
            v.box(*nose, METAL, width=1.2)
            for leg, (lx, lz) in zip(part.legs, legs, strict=True):
                v.disc(lx, lz, 0.5, "#c6a24a", "#ffffff", 0.9)
                px, py = v.at(lx, lz)
                text = "free" if leg in part.spare else leg
                if part.facing[0] == "z":
                    v.sheet.put(px, py - 10, text, size=11, ink="#ffffff", halo=0)
                else:
                    side = 10 if leg == "sleeve" else -10
                    v.sheet.put(
                        px + side,
                        py + 4,
                        text,
                        size=11,
                        ink="#ffffff",
                        anchor="start" if side > 0 else "end",
                        halo=0,
                    )
        elif part.part == "button":
            v.box(x0, z0, x1, z1, "#565b69", width=1.2, r=0.8)
            v.box(
                (x0 + x1) / 2 - 1.9,
                (z0 + z1) / 2 - 1.9,
                (x0 + x1) / 2 + 1.9,
                (z0 + z1) / 2 + 1.9,
                "#aeb5c4",
                width=1,
            )
        elif part.part == "led":
            v.disc((x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0) / 2, "#bfe8c4", width=1.1)
            v.disc((x0 + x1) / 2, (z0 + z1) / 2, config.LED.lens_mm / 2, "#dff5e1", width=0.8)
        for (x, z), leg in zip(legs, part.legs, strict=True):
            if part.part in ("sensor_connector", "pod_connector", "sync_socket"):
                continue
            v.disc(
                x,
                z,
                0.42,
                "#c6a24a" if leg not in part.spare and not leg.endswith("b") else "#ffffff",
                INK,
                0.7,
            )

    def name(self, part: config.BoardPart) -> None:
        x0, x1, z0, z1 = geometry.part_box(self.board, part)
        x, y = self.view.at((x0 + x1) / 2, (z0 + z1) / 2)
        light = part.part in ("sync_socket", "button", "schottky")
        text = {
            "hub_a": "6-way",
            "hub_b": "2-way",
            "hub_c": "2-way",
            "pod": "4-way",
            "sync": "SYNC",
            "mixer_in": "PHONE",
            "mixer_sync": "SYNC",
            "sw1": "SYNC",
            "sw2": "MARK",
        }.get(part.name, part.name.upper())
        s = self.view.sheet
        if part.part in ("sensor_connector", "pod_connector"):
            sign = 1 if part.facing[1] == "+" else -1
            if part.facing[0] == "x":
                s.put(
                    x + sign * 1.5 * self.view.k, y + 4, text, size=11, bold=True, turn=True, halo=0
                )
            else:
                s.put(x, y + sign * 1.6 * self.view.k + 4, text, size=12, bold=True, halo=0)
        elif part.part in ("sync_socket",):
            if part.facing[0] == "x":
                s.put(
                    x + 2 * self.view.k,
                    y - 2.5 * self.view.k + 4,
                    text,
                    size=12,
                    bold=True,
                    ink="#ffffff",
                    halo=0,
                )
            else:
                s.put(
                    x,
                    y + (2.4 if part.facing == "z-" else -1.6) * self.view.k,
                    text,
                    size=12,
                    bold=True,
                    ink="#ffffff",
                    halo=0,
                )
        elif part.part == "button":
            s.put(x, y + 4.2 * self.view.k, text, size=12, bold=True, ink="#ffffff", halo=0)
        elif part.part == "led":
            s.put(x, y - 2.3 * self.view.k, "LED1", size=11, bold=True)
        elif light or (z1 - z0) < 3 or (x1 - x0) < 3:
            along = (x1 - x0) >= (z1 - z0)
            if along:
                s.put(x, y + 4, text, size=11, bold=True, halo=3)
            else:
                s.put(x, y + 4, text, size=11, bold=True, halo=3, turn=True)
        else:
            s.put(x, y + 4, text, size=12, bold=True, halo=3)


def reach_of(
    board: config.BoardLayout, part: config.BoardPart
) -> tuple[float, float, float, float]:
    """A part's outline with the nose of a socket."""
    x0, x1, z0, z1 = geometry.part_box(board, part)
    if part.part == "sync_socket":
        out = config.MINI_SOCKET.nose_mm[1]
        x0, x1 = x0 - out * (part.facing == "x-"), x1 + out * (part.facing == "x+")
        z0, z1 = z0 - out * (part.facing == "z-"), z1 + out * (part.facing == "z+")
    return x0, x1, z0, z1


def _net_ink(key: str, link: str) -> tuple[str, str]:
    """The colour and the plain name of the net that a link belongs to."""
    board = config.BOARD_LAYOUTS[key]
    holes = geometry.board_pins(board)
    points = {f"{board.columns[c]}{r}" for c, r in geometry._chain(board, link)}
    for build in config.BUILDS.values():
        for net in build.nets:
            here = {holes[e] for e in net.ends if e in holes} | {
                board.wire_holes[e] for e in net.ends if e in board.wire_holes
            }
            if here & points:
                return WIRE_INK[net.colour], plain_net(net.name)
    raise ValueError(link)


def plain_net(name: str) -> str:
    """A net's name without the letters that tell the builds apart."""
    for tail in ("_ONE", "_TWO", "_SMALL", "_C", "_S"):
        name = name.removesuffix(tail)
    words = {
        "3V3": "3.3 V", "GND": "ground", "GND_BTN": "ground", "GND_SYNC": "ground", "MIX_GND": "ground", "PIEZO+": "piezo +", "PIEZO-": "piezo −",
        "MIC": "to the sound card", "BTN_SYNC": "SYNC button", "BTN_MARK": "MARK button", "LED": "light", "LED_A": "light", "PULSE": "pulse, 3.3 V", "SYNC": "pulse, 0.3 V",
        "MIX_L": "phone left", "MIX_R": "phone right", "PHONE_MIX": "the mix", "NODE_A": "piezo +, node A", "ADC": "to GPIO 4",
    }  # fmt: skip
    return words.get(name, name)


BOARD_SHEETS: dict[str, tuple[str, str, bool, tuple[int, ...], float]] = {
    # file: board, title, on the breadboard, builds, pixels to a millimetre
    "board-hub-breadboard": ("hub", "Sensor hub on the breadboard", True, (1, 2, 3, 4), 13.0),
    "board-hub-soldered": ("hub", "Sensor hub, soldered", False, (1, 2, 3, 4), 13.0),
    "board-sync": ("sync", "Sync board", False, (1, 2, 3, 4), 11.5),
    "board-pod": ("pod", "Button pod's board", False, (1, 2, 3, 4), 12.0),
    "board-mixer-umc202hd": ("mixer", "Mixer for the UMC202HD", False, (1,), 15.0),
    "board-mixer-uca222": ("mixer", "Mixer for the UCA222", False, (2, 3), 15.0),
    "board-path-c": ("path_c", "Path C board", False, (2,), 13.0),
}


def board_sheet(file: str) -> str:
    """One small board, hole by hole: the parts from above, the links from the solder side."""
    key, title, bread, builds, k = BOARD_SHEETS[file]
    board = config.BOARD_LAYOUTS[key]
    every = list(config.BUILDS.values())
    mine = [every[i - 1] for i in builds]
    wide, long = board.size_mm
    present = {p.name for b in mine for p in geometry.board_parts(key, b)}
    parts = [p for p in board.parts if p.name in present]
    links = [
        link for link in board.links if any(link in geometry.shown_links(key, b) for b in mine)
    ]
    wires = [w for w in wires_on(key) if set(w["builds"]) & set(builds)]
    s = Draft(title, "", 1500, 100)
    size = (
        "170 points, 47 × 35"
        if bread
        else f"Cut the perfboard to {mm(wide)} × {mm(long)}: {len(board.columns)} by {board.rows} holes"
    )
    s.subtitle = f"To scale, in millimetres. {size}. Holes are 2.54 apart."
    # What stands out past the edges needs room around the board.
    boxes = [reach_of(board, p) for p in parts]
    out = [
        max(0.0, -min(b[2] for b in boxes) - long / 2),
        max(0.0, max(b[3] for b in boxes) - long / 2),
    ]
    left, top = 90.0 + max(0.0, -min(b[0] for b in boxes) - wide / 2) * k, 150.0 + out[0] * k
    front = BoardView(Placed(s, left + wide / 2 * k, top + long / 2 * k, k), board)
    s.put(left, 100, "Side of the parts", size=14, anchor="start", bold=True)
    s.put(left, 116, "Seen from above", size=11, anchor="start", ink=MUTED)
    front.plate(breadboard=bread, over=parts)
    jumpers = board.breadboard_jumpers if bread else board.jumpers
    for part in parts:
        front.part(part)
    for text in jumpers:
        a, b = (front.hole(h) for h in text.split())
        front.lead(a, b, 0.9, "#2b3a55")
        for p in (a, b):
            front.view.disc(*p, 0.55, "#2b3a55", "#ffffff", 0.8)
    for part in parts:
        front.name(part)
    for w in wires:
        x, z = board.hole_mm(w["hole"])
        front.view.disc(x, z, 0.95, WIRE_INK[w["colour"]], "#ffffff", 1.2)
    foot_r, inset = geometry.FEET_MM.get(key, geometry.FOOT_MM)
    if not bread:
        for sx in (-1, 1):
            for sz in (-1, 1):
                front.view.disc(
                    sx * (wide / 2 - inset),
                    sz * (long / 2 - inset),
                    foot_r,
                    "none",
                    MUTED,
                    0.8,
                    "3 3",
                )
    x_next = left + max(wide / 2, *(b[1] for b in boxes)) * k + wide / 2 * k + 90
    bottom = top + (long + out[1]) * k
    if not bread:
        back = BoardView(
            Placed(s, x_next + wide / 2 * k, top + long / 2 * k, k), board, mirrored=True
        )
        s.put(x_next, 100, "Solder side", size=14, anchor="start", bold=True)
        s.put(
            x_next,
            116,
            "Turned over: left and right are swapped",
            size=11,
            anchor="start",
            ink=MUTED,
        )
        back.plate()
        for text in links:
            ink, _ = _net_ink(key, text)
            back.view.sheet.line([back.view.at(*back.hole(h)) for h in text.split()], ink, 0.6 * k)
        for hole in [h for p in parts for h in p.legs.values()]:
            u, z = back.hole(hole)
            back.view.disc(u, z, 0.62, "#c9ced8", INK, 0.8)
        for w in wires:
            u, z = back.hole(w["hole"])
            back.view.disc(u, z, 0.62, WIRE_INK[w["colour"]], INK, 0.8)
        for text in jumpers:
            back.view.path([back.hole(h) for h in text.split()], "#2b3a55", 1.4, "5 4")
        x_next += wide * k + 100
    column = max(x_next, 90 + 0)
    y = 100
    s.put(column, y, "Parts", size=14, anchor="start", bold=True, halo=0)
    rows = []
    for p in parts:
        kind = {
            "sensor_connector": f"JST XH socket, {p.value}",
            "pod_connector": "JST XH socket, 4-way",
            "sync_socket": "3.5 mm socket",
            "button": "12 mm push switch",
            "led": "3 mm LED, green",
            "resistor": p.value,
            "signal_diode": p.value,
            "schottky": p.value,
            "fuse": "Fuse, 50 mA",
            "c1": "1 µF film",
            "c2": "10 µF ceramic",
            "c3": "100 nF ceramic",
        }[p.part]
        holes = _legs_in_words(p)
        rows.append(
            (
                board_name(p.name),
                kind,
                holes,
                only([b for b in builds_of(key, p.name) if b in builds], builds),
            )
        )
    y = (
        table(
            s,
            column,
            y + 20,
            (("Name", 82), ("What", 140), ("Holes", 236), ("", 90)),
            rows,
            step=18,
        )
        + 14
    )
    if jumpers:
        s.put(
            column,
            y,
            "Jumpers: insulated wire, on the side of the parts",
            size=14,
            anchor="start",
            bold=True,
            halo=0,
        )
        y = (
            table(
                s,
                column,
                y + 20,
                (("From", 60), ("To", 60), ("", 420)),
                [(*j.split(), _jumper_use(j)) for j in jumpers],
                step=18,
            )
            + 14
        )
    s.put(column, y, "Wires that come from elsewhere", size=14, anchor="start", bold=True, halo=0)
    y += 20
    head = y
    y = table(s, column, y, (("Hole", 82), ("Colour", 80), ("Goes to", 296), ("", 90)),
              [(w["hole"], "", w["to"], only([b for b in w["builds"] if b in builds], builds)) for w in wires], step=18)  # fmt: skip
    for i, w in enumerate(wires):
        cy = head + 22 + i * 18 - 4
        s.shapes.append(
            f'<circle cx="{column + 88}" cy="{cy}" r="6" fill="{WIRE_INK[w["colour"]]}"/>'
        )
        s.put(column + 99, cy + 4, w["colour"], size=12, anchor="start", halo=0)
    y += 14
    if not bread:
        s.put(
            column,
            y,
            "Links: bare wire on the solder side, 0.5 thick",
            size=14,
            anchor="start",
            bold=True,
            halo=0,
        )
        rows = [(link.replace(" ", " – "), _net_ink(key, link)[1]) for link in links]
        y = (
            table(
                s,
                column,
                y + 20,
                (("Holes, in this order", 300), ("What it carries", 240)),
                rows,
                step=18,
            )
            + 14
        )
    for text in _board_notes(key, bread):
        y = paragraph(s, column, y, text, 540) + 4
    end = max(bottom + 60, y + 10)
    scale_bar(s, left, end, k, 20)
    s.width = int(column + 580)
    s.height = int(end + 42)
    return s.svg()


def board_name(name: str) -> str:
    """A part's name as it is printed on the drawings."""
    return {
        "hub_a": "6-way",
        "hub_b": "2-way",
        "hub_c": "2-way",
        "pod": "4-way",
        "sync": "SYNC OUT",
        "mixer_in": "PHONE",
        "mixer_sync": "SYNC",
        "sw1": "SYNC",
        "sw2": "MARK",
        "led1": "LED1",
    }.get(name, name.upper())


def _legs_in_words(p: config.BoardPart) -> str:
    if p.part in ("sensor_connector", "pod_connector"):
        first, last = list(p.legs.values())[0], list(p.legs.values())[-1]
        return f"pin 1 in {first}, pin {len(p.legs)} in {last}"
    if p.part == "button":
        return f"{p.legs['1']} and {p.legs['1b']} are one contact, {p.legs['2b']} and {p.legs['2']} the other"
    if p.part == "resistor" or p.part in ("c1", "c2", "c3", "fuse"):
        return " and ".join(p.legs.values()) + (
            ", either way round" if p.part == "resistor" else ""
        )
    if p.part == "sync_socket":
        return ", ".join(
            f"{leg} {hole}" + (" (free)" if leg in p.spare else "") for leg, hole in p.legs.items()
        )
    return ", ".join(f"{leg} {hole}" for leg, hole in p.legs.items()) + (
        " (the band)"
        if "diode" in p.part or p.part == "schottky"
        else ", the short leg first"
        if p.part == "led"
        else ""
    )


def _jumper_use(text: str) -> str:
    return {
        "f1 e1": "Ground across the middle",
        "b1 b7": "Ground to both capacitors",
        "d9 f9": "Piezo signal across the middle. Not in build 2",
        "d10 d14": "Piezo ground. Not in build 2",
        "e14 f14": "Piezo ground across the middle. Not in build 2",
    }[text]


def _board_notes(key: str, bread: bool) -> list[str]:
    if key == "hub":
        first = (
            "The five holes of each half row are joined inside the breadboard (grey). Never link row 1 or 7 to row 10 or 14: the two grounds must stay apart."
            if bread
            else "Every part goes in the same hole as on the breadboard. The links take the place of its joined rows and of four jumpers; the fifth stays a jumper, on top."
        )
        return [
            first,
            "Build 2 has no parts in rows 9 to 14. C2 leans a little towards column e and C1 towards column h, to clear what stands beside them.",
        ]
    return {
        "sync": [
            "Dashed circles: nylon feet, 3 tall. File the edge beside the socket until its round nose stands clear of the board.",
            "The socket's pins are 1.0 wide: open their three holes to 1.2.",
        ],
        "pod": [
            "The switches have two plastic pegs: cut them off, the board has no holes there. Their pins are 1.0 wide: open the holes a little if they are tight.",
            "Dashed circles: nylon feet, 3 tall.",
        ],
        "mixer": [
            "The sockets' pins are 1.0 wide: open their holes to 1.2. File both ends of the board until the round noses stand clear.",
            "Dashed circles: nylon feet, 3 tall. Label both sockets.",
        ],
        "path_c": [
            "Not recommended: see Path C in the bench checks before you build it. The diodes are drawn as 1N5819; a BAT54S leaks far less.",
            "Dashed circles: nylon feet, 3 tall.",
        ],
    }[key]


# --------------------------------------------------------------------------- #
# Bought parts
# --------------------------------------------------------------------------- #

DARK_PART, STEEL, GREENISH = "#565b69", "#d9dee7", "#bfe3c5"


def _mark(basis: config.Basis) -> str:
    return {
        config.Basis.OFFICIAL: "maker's figures",
        config.Basis.SISTER: "maker's figures for a sister board",
        config.Basis.READ_OFF: "read off a drawing or photo, not measured",
        config.Basis.ASSUMED: "assumed",
    }[basis]


def turned_part(
    view: Placed, pieces: Sequence[tuple[float, float, float, str]], u: float = 0.0
) -> list[float]:
    """Something round, lying along the sheet: length, width at both ends and fill. Returns its joints."""
    stops = [u]
    for long, a, b, fill in pieces:
        view.poly([(u, -a / 2), (u + long, -b / 2), (u + long, b / 2), (u, a / 2)], fill, INK, 1.2)
        u += long
        stops.append(u)
    return stops


PLUG_FILLS = {
    "finger": STEEL, "pin": STEEL, "ring": STEEL, "flange": STEEL, "nose": STEEL, "shoulder": STEEL, "rim": STEEL, "collar": "#8d93a1",
    "body": DARK_PART, "ribs": "#6d7382", "sleeve": DARK_PART, "handle": DARK_PART, "grip": DARK_PART, "housing": DARK_PART, "terminals": GREENISH,
}  # fmt: skip
PLUG_NOTES = {
    "jack": (
        "6.35 mm plug",
        "For the inputs of the UMC202HD and the UMC404HD. Tip: signal. Sleeve: ground.",
    ),
    "rca": (
        "RCA plug",
        "For the UCA222. Pin: signal. Ring: ground. White is the phone, red is the sync pulse.",
    ),
    "mini": (
        "3.5 mm plug",
        "For the phone's lead and the sync lead. Tip: left or pulse. Ring: right. Sleeve: ground.",
    ),
    "screw": (
        "3.5 mm plug with screws",
        "For the piezo at the sound card (build 3). L is the tip. R stays empty. The third screw is the ground.",
    ),
}


def plugs_sheet() -> str:
    """The four plugs, piece by piece."""
    k, y = 7.0, 150.0
    s = Draft(
        "Plugs",
        "To scale, in millimetres. Overall sizes are the makers' own; the joints between are read off their drawings.",
        1240,
        100,
    )
    for key, plug in config.AUDIO_PLUGS.items():
        title, use = PLUG_NOTES[key]
        half = max(max(p.across_mm) for p in plug.pieces) / 2
        s.put(80, y - 34, title, size=15, anchor="start", bold=True)
        s.put(80, y - 17, f"{plug.example}. {use}", size=12, anchor="start", ink=MUTED)
        view = Placed(s, 80, y + 26 + half * k, k)
        u, stops = 0.0, [0.0]
        for piece in plug.pieces:
            (a, b), long = piece.across_mm, piece.long_mm
            view.poly(
                [(u, -a / 2), (u + long, -b / 2), (u + long, b / 2), (u, a / 2)],
                PLUG_FILLS[piece.name],
                INK,
                1.2,
            )
            u += long
            stops.append(round(u, 2))
        _finger_rings(view, key)
        widths = {}
        for piece, at in zip(plug.pieces, stops, strict=False):
            widths[at + piece.long_mm / 2] = "–".join(
                dict.fromkeys(mm(v) for v in piece.across_mm)
            ) + (f" × {mm(piece.high_mm)}" if piece.high_mm else "")
        xs = [view.at(m, 0)[0] for m in widths]
        round_part = {p.name: p.high_mm is None for p in plug.pieces}
        for (m, text), lx, piece in zip(widths.items(), _spread(xs, 52), plug.pieces, strict=True):
            px = view.at(m, 0)[0]
            top = view.at(0, -max(piece.across_mm) / 2)[1]
            line_y = view.at(0, -half)[1]
            s.line([(px, top), (px, line_y - 6), (lx, line_y - 14)], DIM, 0.6)
            s.put(
                lx,
                line_y - 19,
                ("Ø " if round_part[piece.name] else "") + text,
                size=11,
                ink=DIM,
                bold=True,
            )
        ruler_below(view, stops, 0, half, view.at(0, half)[1] + 40)
        inside = sum(p.long_mm for p in plug.pieces[: plug.inside])
        x = 80 + max(plug.overall_mm * k, 0) + 60
        rows = [("Overall", f"{mm(plug.overall_mm)}"), ("Goes into the socket", f"{mm(inside)}"), ("Stands out of it", f"{mm(plug.outside_mm)}"),
                ("Handle", f"{mm(plug.diameter_mm)}" + (" wide" if key == "screw" else " across")), ("Cable" if key != "screw" else "Each wire", (f"{mm(plug.cable_mm[0])} to " if plug.cable_mm[0] else "up to ") + f"{mm(plug.cable_mm[1])}")]  # fmt: skip
        table(s, max(x, 800), y + 6, (("", 170), ("", 160)), rows, step=18)
        y += half * 2 * k + 178
    scale_bar(s, 80, y - 70, k, 50)
    s.height = int(y - 24)
    return s.svg()


def _finger_rings(view: Placed, key: str) -> None:
    """The black rings that part the contacts, where the drawing shows them."""
    if key in ("mini", "screw"):
        for at in (4.5, 7.6) if key == "mini" else (5.1, 8.3):
            view.box(at, -1.75, at + 0.9, 1.75, "#14161c", "none", 0)
    if key == "jack":
        view.box(9.6, -3.145, 11.1, 3.145, "#14161c", "none", 0)


def sockets_sheet() -> str:
    """The 3.5 mm board socket, and the JST XH pairs."""
    c = config.MINI_SOCKET
    wide, deep, high = c.body_mm
    nose, out = c.nose_mm
    k, y = 15.0, 150.0
    s = Draft(
        "Sockets and board plugs",
        "To scale, in millimetres. All sizes are the makers' own.",
        1240,
        100,
    )
    s.put(80, 96, "3.5 mm socket for perfboard", size=15, anchor="start", bold=True)
    s.put(
        80,
        113,
        f"{c.model}. SYNC OUT on the sync board, PHONE and SYNC on the mixer.",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    front = Placed(s, 120, y + 10, k)
    front.box(0, 0, wide, high, DARK_PART)
    front.disc(wide / 2, high - c.axis_mm, nose / 2, STEEL, width=1.2)
    front.disc(wide / 2, high - c.axis_mm, c.hole_mm / 2, "#14161c")
    for x in (1.0, 6.0, 11.0):
        front.box(
            x - 0.1 if x != 6.0 else x - 0.5,
            high,
            x + 0.1 if x != 6.0 else x + 0.5,
            high + c.pin_mm[1],
            "#c6a24a",
            width=0.8,
        )
    s.put(120, y - 4, "Front", size=12, anchor="start", bold=True)
    s.across(120, 120 + wide * k, y + 10 + (high + 3) * k + 26, mm(wide), start=y + 10 + high * k)
    s.down(y + 10, y + 10 + high * k, 120 + wide * k + 24, mm(high), start=120 + wide * k)
    s.down(y + 10 + (high - c.axis_mm) * k, y + 10 + high * k, 120 - 22, mm(c.axis_mm), start=120)
    side = Placed(s, 440, y + 10, k, -out)
    side.box(-out, high - c.axis_mm - nose / 2, 0, high - c.axis_mm + nose / 2, STEEL)
    side.box(0, 0, deep, high, DARK_PART)
    for row in c.pin_rows_mm:
        side.box(
            row - 0.5 if row > 4 else row - 0.1,
            high,
            row + 0.5 if row > 4 else row + 0.1,
            high + c.pin_mm[1],
            "#c6a24a",
            width=0.8,
        )
    for row in c.pegs_mm[:2]:
        side.box(
            row - c.peg_diameter_mm / 2,
            high,
            row + c.peg_diameter_mm / 2,
            high + 1.0,
            "#8d93a1",
            width=0.8,
        )
    s.put(440, y - 4, "Side", size=12, anchor="start", bold=True)
    ruler_below(
        side,
        [-out, 0, c.pegs_mm[0], c.pin_rows_mm[0], c.pin_rows_mm[1], deep],
        0,
        high + 3,
        y + 10 + (high + 3) * k + 40,
    )
    s.tag(
        side.at(-out / 2, high - c.axis_mm - nose / 2),
        (520, y - 12),
        f"Ø {mm(nose)} nose, hole Ø {mm(c.hole_mm)}",
    )
    under = Placed(s, 780, y + 10 + out * k, k)
    under.box(wide / 2 - nose / 2, -out, wide / 2 + nose / 2, 0, STEEL)
    under.box(0, 0, wide, deep, "#eef0f4")
    middle = wide / 2
    for name, x, z in (
        ("sleeve", middle, c.pin_rows_mm[0]),
        ("tip", middle - c.tip_to_ring_mm / 2, c.pin_rows_mm[1]),
        ("ring", middle + c.tip_to_ring_mm / 2, c.pin_rows_mm[1]),
    ):
        under.disc(x, z, 0.5, "#c6a24a")
        px, py = under.at(x, z)
        s.put(px, py + 22, name, size=11, bold=True)
    for x in (middle - c.pegs_mm[2] / 2, middle + c.pegs_mm[2] / 2):
        for z in c.pegs_mm[:2]:
            under.disc(x, z, c.peg_diameter_mm / 2, "#ffffff", MUTED, 0.9, "3 2")
    s.put(
        780, y - 4, "Pins, seen from above through the socket", size=12, anchor="start", bold=True
    )
    s.across(
        under.at(1, 0)[0],
        under.at(11, 0)[0],
        under.at(0, deep)[1] + 30,
        mm(c.tip_to_ring_mm),
        start=under.at(0, deep)[1],
    )
    ruler_left(under, [0, *c.pegs_mm[:2], c.pin_rows_mm[1], deep], 0, 0, 780 - 40)
    s.put(1000, y + 60, "Pins 1.0 wide, 3 long: open", size=12, anchor="start")
    s.put(1000, y + 76, "their holes to 1.2.", size=12, anchor="start")
    s.put(1000, y + 98, "Dashed: four plastic pegs, Ø 0.9.", size=12, anchor="start")
    s.put(1000, y + 114, "They fit the board's holes too.", size=12, anchor="start")
    y += 330
    s.put(
        80,
        y,
        "JST XH: socket on the board and plug on the wires",
        size=15,
        anchor="start",
        bold=True,
    )
    s.put(
        80,
        y + 17,
        "Side entry. 6-way for the accelerometer, 4-way for the button pod, 2-way for the piezo: none fits another's socket.",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    x = 120.0
    k = 11.0
    y += 58
    for ways in (6, 4, 2):
        across = 2.5 * (ways - 1) + 4.9
        v = Placed(s, x, y, k)
        v.box(0, 0, across, 11.5, "#f6f7fa", width=1.3)
        v.box(0.7, 14.3 - 7.75, across - 0.7, 14.3, "#dfe4ee", width=1.2)
        v.box(across * 0.3, 14.3 - 2.4, across * 0.7, 14.3, "#f3dfa0", width=0.8)
        for i in range(ways):
            v.box(
                2.45 + 2.5 * i - 0.32,
                2.3 - 0.32,
                2.45 + 2.5 * i + 0.32,
                2.3 + 0.32,
                "#c6a24a",
                width=0.7,
            )
            px, py = v.at(2.45 + 2.5 * i, 2.3)
            s.put(px, py + 18, str(i + 1), size=11, bold=True, ink=DIM)
        s.across(x, x + across * k, y - 14, mm(across), start=y)
        s.put(x, y + 14.3 * k + 22, f"{ways}-way, joined", size=12, anchor="start", bold=True)
        if ways == 6:
            ruler_left(v, [0, 2.3, 14.3 - 7.75, 11.5, 14.3], 0, 0, x - 40)
        x += across * k + 90
    v = Placed(s, x + 30, y + 40, k)
    v.box(0, 0, 1.2 + 2.3, 2.4, "#f6f7fa", width=1.2)
    v.box(3.5, -3.7, 11.5, 2.4, "#f6f7fa", width=1.2)
    v.box(14.3 - 7.75, -3.0, 14.3, 1.7, "#dfe4ee", width=1.2)
    v.box(2.3 - 0.32, 2.4, 2.3 + 0.32, 2.4 + 3.4, "#c6a24a", width=0.8)
    s.put(x + 30, y - 14, "Side", size=12, anchor="start", bold=True)
    s.across(
        v.at(0, 0)[0], v.at(14.3, 0)[0], v.at(0, 5.8)[1] + 24, "14.3 joined", start=v.at(0, 2.4)[1]
    )
    s.down(v.at(0, -3.7)[1], v.at(0, 2.4)[1], v.at(14.3, 0)[0] + 22, "6.1", start=v.at(14.3, 0)[0])
    y += 14.3 * k + 60
    s.put(
        80,
        y,
        "Pitch 2.5, pins 0.64 square and 3.4 long, holes 0.9. Two and a half against 2.54: over six pins that is 0.1 at each end, and it fits.",
        size=12,
        anchor="start",
    )
    s.put(
        80,
        y + 18,
        "Contacts SXH-001T-P0.6 take 28 to 22 AWG wire with insulation 0.9 to 1.9 thick; SXH-002T-P0.6 takes 30 to 26 AWG, 0.9 to 1.3.",
        size=12,
        anchor="start",
    )
    scale_bar(s, 80, y + 40, 11.0, 20)
    s.height = int(y + 84)
    return s.svg()


#: Every resistor of the rig by its value.
def _resistor_values() -> dict[float, list[str]]:
    found: dict[float, set[str]] = {}
    for board in config.BOARD_LAYOUTS.values():
        for p in board.parts:
            if p.part == "resistor":
                found.setdefault(_ohms(p.value), set()).add(p.name.upper())
    return {ohms: sorted(names, key=lambda n: int(n[1:])) for ohms, names in sorted(found.items())}


def small_parts_sheet() -> str:
    """Resistors, capacitors, diodes, the fuse, the light and the push switch."""
    k = 15.0
    s = Draft(
        "Small electronic parts",
        "To scale, in millimetres. Makers' figures; bodies of capacitors and the fuse at their largest.",
        1240,
        100,
    )
    size = {
        key: config.PARTS[key].size_mm
        for key in ("resistor", "signal_diode", "schottky", "c1", "c2", "c3", "fuse")
    }

    def lying(
        x: float,
        y: float,
        key: str,
        fill: str,
        bands: Sequence[tuple[float, float, str]],
        title: str,
        detail: str,
    ) -> None:
        long, across, _ = size[key]
        v = Placed(s, x + 5.08 * k, y, k)
        v.path([(-5.08, 0), (5.08, 0)], "#7d8696", 0.55 * k)
        v.box(-long / 2, -across / 2, long / 2, across / 2, fill, r=0.7)
        for at, wide, ink in bands:
            v.box(at - wide / 2, -across / 2, at + wide / 2, across / 2, ink, "none", 0)
        v.box(-long / 2, -across / 2, long / 2, across / 2, "none", r=0.7)
        for u in (-5.08, 5.08):
            v.disc(u, 0, 0.4, "#c6a24a", width=0.7)
        s.put(x, y - 46, title, size=13, anchor="start", bold=True)
        s.put(x, y - 30, detail, size=11.5, anchor="start", ink=MUTED)
        s.across(
            v.at(-long / 2, 0)[0],
            v.at(long / 2, 0)[0],
            y + across / 2 * k + 18,
            mm(long),
            start=y + across / 2 * k,
        )
        s.across(
            v.at(-5.08, 0)[0],
            v.at(5.08, 0)[0],
            y + across / 2 * k + 40,
            "10.16 between holes",
            start=y,
        )
        s.down(
            y - across / 2 * k,
            y + across / 2 * k,
            v.at(5.08, 0)[0] + 24,
            f"Ø {mm(across)}",
            start=v.at(long / 2, 0)[0],
        )

    y = 160.0
    ohms = 10_000.0
    bands = [(at, 0.5, BAND_INK[b]) for at, b in zip(BAND_AT, resistor_bands(ohms), strict=True)]
    lying(
        80, y, "resistor", RESISTOR_BLUE, bands, "Resistor, 1/4 W", "Yageo MFR-25. Either way round"
    )
    lying(
        420,
        y,
        "signal_diode",
        "#d98a72",
        [(1.1, 0.6, "#14161c")],
        "Diode 1N4148 (D3, D4)",
        "Glass, DO-35. The band is the cathode",
    )
    lying(
        760,
        y,
        "schottky",
        "#3a3d48",
        [(1.7, 0.6, "#eef0f4")],
        "Diode 1N5819 (D1, D2)",
        "DO-41, build 2 only. The band is the cathode",
    )
    y = 300.0
    s.put(80, y, "The resistors and their colours", size=13, anchor="start", bold=True)
    for i, (value, names) in enumerate(_resistor_values().items()):
        cy = y + 28 + i * 30
        v = Placed(s, 130, cy, 9.0)
        v.path([(-5.08, 0), (5.08, 0)], "#7d8696", 4)
        v.box(-3.15, -1.2, 3.15, 1.2, RESISTOR_BLUE, r=0.7)
        for at, b in zip(BAND_AT, resistor_bands(value), strict=True):
            v.box(at - 0.27, -1.2, at + 0.27, 1.2, BAND_INK[b], "none", 0)
        text = (
            f"{value / 1e6:g} MΩ"
            if value >= 1e6
            else f"{value / 1e3:g} kΩ"
            if value >= 1e3
            else f"{value:g} Ω"
        )
        s.put(200, cy + 5, text, size=14, anchor="start", bold=True)
        s.put(270, cy + 5, ", ".join(resistor_bands(value)), size=12, anchor="start")
        s.put(500, cy + 5, ", ".join(names), size=12, anchor="start", ink=MUTED)
    y = 510.0
    x = 80.0
    for key, title, detail, fill, pitch, sunk in (
        ("c1", "C1, 1 µF film", "WIMA MKS 2, build 3", "#d9695c", 5.08, 0.2),
        ("c2", "C2, 10 µF ceramic", "KEMET C324C106K3R5TA", "#9dbdf0", 2.54, 1.6),
        ("c3", "C3, 100 nF ceramic", "Vishay K104K15X7RF5TL2", "#f3bd94", 2.54, 1.6),
        ("fuse", "F1, resettable fuse", "Bourns MF-R005, 50 mA", "#f4cf6a", 5.1, 1.0),
    ):
        long, thick, high = size[key]
        s.put(x, y - 24, title, size=13, anchor="start", bold=True)
        s.put(x, y - 8, detail, size=11.5, anchor="start", ink=MUTED)
        v = Placed(s, x + 30 + long / 2 * k, y + 16 + high * k, k)
        for u in (-pitch / 2, pitch / 2):
            v.path([(u, 0), (u, sunk + 3)], "#7d8696", 0.5 * k)
        v.box(-long / 2, -high, long / 2, 0, fill, r=0.8)
        s.across(
            v.at(-long / 2, 0)[0],
            v.at(long / 2, 0)[0],
            v.at(0, sunk + 3)[1] + 26,
            mm(long),
            start=v.at(0, 0)[1],
        )
        s.down(
            v.at(0, -high)[1],
            v.at(0, 0)[1],
            v.at(long / 2, 0)[0] + 20,
            mm(high),
            start=v.at(long / 2, 0)[0],
        )
        s.put(
            x + 30,
            v.at(0, sunk + 3)[1] + 50,
            f"{mm(thick)} thick, legs {mm(pitch)} apart",
            size=11.5,
            anchor="start",
            ink=DIM,
        )
        x += 290
    y = 836.0
    led, switch = config.LED, config.SWITCH
    s.put(80, y - 24, "LED1, 3 mm, green", size=13, anchor="start", bold=True)
    s.put(
        80,
        y - 8,
        led.model + ". The short leg is the cathode",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 150, y + 16 + led.high_mm * k, k)
    dome = led.lens_mm / 2
    v.box(-0.25 - 1.27, 0, 0.25 - 1.27, 5.5, "#c9ced8", width=0.8)
    v.box(-0.25 + 1.27, 0, 0.25 + 1.27, 7.0, "#c9ced8", width=0.8)
    v.box(-dome, -(led.high_mm - dome), dome, -led.flange_mm[1], GREENISH)
    arc = [
        (dome * math.cos(a), -(led.high_mm - dome) - dome * math.sin(a))
        for a in np.linspace(0, math.pi, 24)
    ]
    v.poly(arc, GREENISH, INK, 1)
    v.box(-led.flange_mm[0] / 2, -led.flange_mm[1], led.flange_mm[0] / 2, 0, GREENISH)
    s.down(
        v.at(0, -led.high_mm)[1],
        v.at(0, 0)[1],
        v.at(1.6, 0)[0] + 22,
        mm(led.high_mm),
        start=v.at(1.6, 0)[0],
    )
    s.across(
        v.at(-1.6, 0)[0],
        v.at(1.6, 0)[0],
        v.at(0, 7)[1] + 22,
        mm(led.flange_mm[0]),
        start=v.at(0, 0)[1],
    )
    s.put(
        230, v.at(0, 3)[1], f"legs {mm(led.leg_pitch_mm)} apart", size=11.5, anchor="start", ink=DIM
    )
    x = 480.0
    s.put(
        x, y - 24, "SYNC and MARK, 12 mm push switch with cap", size=13, anchor="start", bold=True
    )
    s.put(
        x,
        y - 8,
        "Sizes of Omron's B3F-4050, which clicks: buy a silent one of the same size, and measure it",
        size=11.5,
        anchor="start",
        ink=config_warn,
    )
    v = Placed(s, x + 30, y + 20, 12.0)
    top = switch.cap_top_mm
    v.box(0, top - switch.body_high_mm, switch.body_mm, top, DARK_PART)
    v.box(
        switch.body_mm / 2 - switch.plunger_mm / 2,
        top - switch.high_mm,
        switch.body_mm / 2 + switch.plunger_mm / 2,
        top - switch.body_high_mm,
        "#aeb5c4",
    )
    v.box(0, 0, switch.cap_mm[0], switch.cap_mm[1], "#cfe0fb", dash="5 3")
    for u in (-0.25, switch.body_mm + 0.25):
        v.box(u - 0.15, top - 0.6, u + 0.15, top + switch.pin_long_mm, "#c6a24a", width=0.7)
    s.down(
        v.at(0, 0)[1],
        v.at(0, top)[1],
        v.at(12, 0)[0] + 30,
        mm(top),
        start=v.at(12, 0)[0],
        name="with cap",
    )
    s.across(
        v.at(0, 0)[0],
        v.at(12, 0)[0],
        v.at(0, top + 3.5)[1] + 22,
        mm(switch.body_mm),
        start=v.at(0, top)[1],
    )
    v = Placed(s, x + 330, y + 20, 12.0)
    v.box(0, 0, 12, 12, DARK_PART, r=0.8)
    v.box(6 - 1.9, 6 - 1.9, 6 + 1.9, 6 + 1.9, "#aeb5c4")
    for u in (-0.25, 12.25):
        for w in (3.5, 8.5):
            v.disc(u, w, 0.5, "#c6a24a")
    for w in (3.5, 8.5):
        v.path([(-0.25, w), (12.25, w)], "#ffffff", 1, "3 3")
    s.down(
        v.at(0, 3.5)[1],
        v.at(0, 8.5)[1],
        v.at(12.25, 0)[0] + 24,
        mm(switch.pins_mm[1]),
        start=v.at(12.25, 0)[0],
    )
    s.across(
        v.at(-0.25, 0)[0],
        v.at(12.25, 0)[0],
        v.at(0, 12)[1] + 26,
        mm(switch.pins_mm[0]),
        start=v.at(0, 8.5)[1],
    )
    s.put(
        x + 330,
        v.at(0, 12)[1] + 58,
        "Seen from above. The two pins of a row are one contact.",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    s.put(
        x + 330,
        v.at(0, 12)[1] + 74,
        "Cut off the two plastic pegs underneath.",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    end = y + 270
    scale_bar(s, 80, end, k, 10)
    s.height = int(end + 42)
    return s.svg()


def breadboards_sheet() -> str:
    """Both breadboards with every hole, and the perfboard's grid."""
    k = 6.2
    pitch = config.BREADBOARD_PITCH_MM
    s = Draft(
        "Breadboards and perfboard", "To scale, in millimetres. Holes are 2.54 apart.", 1240, 100
    )
    long, wide, high = config.PARTS["breadboard"].size_mm
    v = Placed(s, 100 + long / 2 * k, 170 + wide / 2 * k, k)
    s.put(100, 104, "830 points: foam and desk rigs only", size=15, anchor="start", bold=True)
    s.put(
        100,
        121,
        "BusBoard BB830. Each column of five is joined; so is each half of a rail",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    v.box(-long / 2, -wide / 2, long / 2, wide / 2, BREAD, width=1.6, r=1)
    rows = [-13.97, -11.43, -8.89, -6.35, -3.81, 3.81, 6.35, 8.89, 11.43, 13.97]
    for c in range(63):
        u = (c - 31) * pitch
        for half in (rows[:5], rows[5:]):
            v.box(u - 0.8, half[0] - 0.8, u + 0.8, half[-1] + 0.8, "#e4e8ef", "none", 0, r=0.7)
        for w in rows:
            v.disc(u, w, 0.45, "#c9d0dc", "#8f99a8", 0.6)
        if c % 5 == 0:
            px, py = v.at(u, -16.6)
            s.put(px, py + 4, str(c + 1), size=9, ink=MUTED, halo=0)
    for w, ink in (
        (-22.86, "#d32f2f"),
        (-20.32, "#1f6fd6"),
        (20.32, "#d32f2f"),
        (22.86, "#1f6fd6"),
    ):
        for i in range(50):
            v.disc((2 + i + i // 5 - 31) * pitch, w, 0.45, "#c9d0dc", ink, 0.6)
    for w, letter in zip(rows, "abcdefghij", strict=True):
        px, py = v.at(-long / 2, w)
        s.put(px - 10, py + 4, letter, size=11, bold=True, ink=MUTED)
    s.across(100, 100 + long * k, 170 + wide * k + 30, mm(long), start=170 + wide * k)
    s.down(170, 170 + wide * k, 100 + long * k + 30, mm(wide), start=100 + long * k)
    y = 170 + wide * k + 110
    k = 8.0
    hub = config.BOARD_LAYOUTS["hub"]
    across, along = hub.size_mm
    s.put(100, y - 34, "170 points: the trial hub", size=15, anchor="start", bold=True)
    s.put(
        100,
        y - 17,
        f"47 × 35, {mm(config.PARTS['hub_breadboard'].size_mm[2])} high: brands differ from 8 to 10",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    bv = BoardView(Placed(s, 130 + across / 2 * k, y + 20 + along / 2 * k, k), hub)
    bv.plate(breadboard=True)
    s.across(130, 130 + across * k, y + 20 + along * k + 40, mm(across), start=y + 20 + along * k)
    s.down(y + 20, y + 20 + along * k, 130 + across * k + 44, mm(along), start=130 + across * k)
    x = 600.0
    s.put(x, y - 34, "Perfboard", size=15, anchor="start", bold=True)
    s.put(
        x,
        y - 17,
        "Holes Ø 1.0 with a ring of copper each, none joined. 1.6 thick",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    g = Placed(s, x + 20, y + 30, 16.0)
    g.box(-1.27, -1.27, 6 * pitch + 1.27, 4 * pitch + 1.27, BOARD_FILL, width=1.4)
    for i in range(7):
        for j in range(5):
            g.disc(i * pitch, j * pitch, 0.85, "#c58b4e", "none", 0)
            g.disc(i * pitch, j * pitch, 0.5, "#ffffff", INK, 0.7)
    s.across(
        g.at(0, 0)[0],
        g.at(pitch, 0)[0],
        g.at(0, 4 * pitch + 1.27)[1] + 24,
        "2.54",
        start=g.at(0, 4 * pitch)[1],
    )
    ty = g.at(0, 4 * pitch + 1.27)[1] + 66
    s.put(x, ty, "Cut one piece for each board", size=13, anchor="start", bold=True)
    rows_out = [
        (b.title, f"{mm(b.size_mm[0])} × {mm(b.size_mm[1])}", f"{len(b.columns)} by {b.rows} holes")
        for b in config.BOARD_LAYOUTS.values()
    ]
    table(s, x, ty + 20, (("Board", 170), ("Size", 120), ("", 150)), rows_out)
    end = y + 20 + along * k + 90
    scale_bar(s, 100, end, 8.0, 20)
    s.height = int(end + 42)
    return s.svg()


def soundcard_sheet() -> str:
    """The sound card of build 3, with its plug."""
    long, wide, high = config.PARTS["soundcard"].size_mm
    plug = config.AUDIO_PLUGS["screw"]
    k, y = 8.0, 170.0
    usb, case, jack = 12.0, long - 12.0, 6.5
    s = Draft(
        "USB sound card, with the screw plug", "To scale, in millimetres. Build 3 only.", 1240, 100
    )
    s.put(80, 104, config.PARTS["soundcard"].name, size=15, anchor="start", bold=True)
    s.put(
        80,
        121,
        "Its maker prints the outside only. We take the length to include the USB plug; the places of both sockets are assumed.",
        size=12,
        anchor="start",
        ink=config_warn,
    )
    out = plug.outside_mm
    v = Placed(s, 100 + (case + out) * k, y + 10 + wide / 2 * k, k)
    v.box(0, -6, usb, 6, STEEL)
    v.box(-case, -wide / 2, 0, wide / 2, "#dfe3ec", r=3)
    u = -case
    for piece in plug.pieces[plug.inside :]:
        a, b = piece.across_mm
        v.poly(
            [
                (u, -jack - a / 2),
                (u - piece.long_mm, -jack - b / 2),
                (u - piece.long_mm, -jack + b / 2),
                (u, -jack + a / 2),
            ],
            PLUG_FILLS[piece.name],
            INK,
            1.1,
        )
        u -= piece.long_mm
    for i, name in enumerate(("L: signal", "R: leave empty", "⏚: ground")):
        at = -jack + (i - 1) * config.SCREW_PITCH_MM
        v.disc(u + 3, at, 1.9, STEEL, width=0.9)
        px, py = v.at(u, at)
        s.put(px - 8, py + 4, name, size=11, anchor="end", bold=True)
    v.disc(-case + 1.2, jack, 0.9, GREENISH, width=0.8)
    px, py = v.at(-case + 3.4, jack)
    s.put(px, py + 4, "headphones, unused", size=11, anchor="start", halo=0)
    px, py = v.at(-case + 3.4, -jack)
    s.put(px, py + 4, "pink: microphone", size=11, anchor="start", halo=0)
    s.across(
        v.at(-case, 0)[0],
        v.at(usb, 0)[0],
        y + 10 + wide * k + 26,
        mm(long),
        start=y + 10 + wide * k,
    )
    s.across(
        v.at(-case, 0)[0],
        v.at(0, 0)[0],
        y + 10 + wide * k + 50,
        f"{mm(case)} (assumed)",
        start=y + 10 + wide * k,
    )
    s.across(
        v.at(-case - out, 0)[0],
        v.at(-case, 0)[0],
        y + 10 + wide * k + 50,
        mm(out),
        start=y + 10 + wide * k,
    )
    s.down(y + 10, y + 10 + wide * k, v.at(usb, 0)[0] + 26, mm(wide), start=v.at(usb, 0)[0])
    s.put(100, y - 24, "From above", size=12, anchor="start", bold=True)
    y += wide * k + 120
    e = Placed(s, 100, y, k)
    s.put(100, y - 14, "From the side of the sockets", size=12, anchor="start", bold=True)
    e.box(0, 0, wide, high, "#dfe3ec", r=3)
    for at, fill in ((wide / 2 - jack, "#f3a9bd"), (wide / 2 + jack, GREENISH)):
        e.disc(at, high / 2, 4, fill)
        e.disc(at, high / 2, 1.8, "#14161c")
    s.across(
        e.at(wide / 2 - jack, 0)[0],
        e.at(wide / 2 + jack, 0)[0],
        y + high * k + 24,
        f"{mm(2 * jack)} (assumed)",
        start=y + high / 2 * k,
    )
    s.down(y, y + high * k, e.at(wide, 0)[0] + 22, mm(high), start=e.at(wide, 0)[0])
    s.put(
        520,
        y + 20,
        "Measure the card before you print its tray: a card of another size needs another tray.",
        size=13,
        anchor="start",
        bold=True,
        ink=config_warn,
    )
    s.put(
        520,
        y + 42,
        "The wires go in at the end of the green block and are held by its screws. Leave R empty:",
        size=12,
        anchor="start",
    )
    s.put(520, y + 58, "many cards put a voltage on it.", size=12, anchor="start")
    end = y + high * k + 70
    scale_bar(s, 100, end, k, 50)
    s.height = int(end + 42)
    return s.svg()


def adapter_sheet() -> str:
    """The owner's own Lightning adapter, piece by piece, with room for the measured sizes."""
    a = config.ADAPTER
    k, y = 11.0, 190.0
    s = Draft(
        "Lightning to 3.5 mm adapter",
        "To scale, in millimetres. Read from photos of your own adapter: about ±1 to 2 per piece and ±3 overall. Not final.",
        1240,
        100,
    )
    pieces = [
        ("Metal tip, inside the phone", a.tip_mm, a.tip_width_mm, STEEL),
        ("Plug housing", a.housing_mm, a.housing_width_mm, "#f3f4f7"),
        ("Sleeve, plug end", a.phone_sleeve_mm, a.sleeve_diameter_mm, "#e6e8ee"),
        ("Bendy cable", a.cable_mm, a.cable_diameter_mm, "#f3f4f7"),
        ("Sleeve, socket end", a.socket_sleeve_mm, a.sleeve_diameter_mm, "#e6e8ee"),
        ("Round socket", a.body_mm, a.body_diameter_mm, "#f3f4f7"),
    ]
    v = Placed(s, 100, y, k)
    stops = turned_part(v, [(long, wide, wide, fill) for _, long, wide, fill in pieces])
    s.put(100, y - 74, "Straight, seen from above", size=13, anchor="start", bold=True)
    ruler_below(v, stops, 0, a.housing_width_mm / 2, y + a.housing_width_mm / 2 * k + 44)
    for (_, _, wide, _), at, nxt in zip(pieces, stops, stops[1:], strict=False):
        px, _ = v.at((at + nxt) / 2, 0)
        s.put(px, v.at(0, -wide / 2)[1] - 8, f"{mm(wide)}", size=11, ink=DIM, bold=True)
    y += 170
    s.put(
        100,
        y,
        "Measure each piece with callipers, and enter it in AdapterSpec in config.py",
        size=14,
        anchor="start",
        bold=True,
        ink=config_warn,
    )
    y += 24
    x0, columns = (
        100,
        (
            ("Piece", 260),
            ("Long, from photos", 160),
            ("Across, from photos", 170),
            ("Long, measured", 160),
            ("Across, measured", 160),
        ),
    )
    rows = [
        (
            name,
            mm(long),
            mm(wide)
            + (
                f" × {mm(a.tip_thick_mm)}, assumed"
                if i == 0
                else f" × {mm(a.housing_thick_mm)} (assumed)"
                if i == 1
                else ""
            ),
            "",
            "",
        )
        for i, (name, long, wide, _) in enumerate(pieces)
    ]
    rows.append(("Overall, laid out straight", mm(a.overall_mm), "", "", ""))
    bottom = table(s, x0, y, columns, rows, step=30, size=13)
    for i in range(len(rows)):
        cy = y + 33 + i * 30
        for left in (x0 + 590, x0 + 750):
            s.shapes.append(
                f'<rect x="{left - 4}" y="{cy - 17}" width="130" height="24" fill="#ffffff" stroke="{MUTED}" stroke-width="0.9"/>'
            )
    y = bottom + 18
    for text in (
        f"In the rig its socket lies loosely in the arm's foam saddle, {mm(a.slack_mm)} short of full stretch ({mm(a.slack_range_mm[0])} to {mm(a.slack_range_mm[1])}), so that the bendy part bows and never pulls.",
        f"The saddle takes any adapter from {mm(a.overall_range_mm[0])} to {mm(a.overall_range_mm[1])} overall. Outside that range, change the arm before you print it.",
    ):
        y = paragraph(s, 100, y, text, 1000) + 4
    scale_bar(s, 100, y + 10, k, 50)
    s.height = int(y + 54)
    return s.svg()


def fixings_sheet() -> str:
    """Screws, feet and strips."""
    k = 15.0
    s = Draft(
        "Screws, feet and strips",
        "To scale, in millimetres.",
        1240,
        100,
    )
    screw, head, sunk = config.CRADLE.hatch_screw_mm
    y = 170.0

    def shank(v: Placed, start: float, long: float) -> None:
        v.box(-1.5, start, 1.5, start + long, "#eef0f4")
        for i in range(int(long / 0.5)):
            v.path([(-1.5, start + i * 0.5 + 0.1), (1.5, start + i * 0.5 + 0.35)], MUTED, 0.6)

    down, wide, high = config.CRADLE.tray_screw_mm
    s.put(80, y - 50, f"M3 × {mm(down)}, cheese head", size=14, anchor="start", bold=True)
    s.put(
        80,
        y - 34,
        "Nylon. One for each tray, two for the arm",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 160, y, k)
    v.box(-wide / 2, 0, wide / 2, high, "#eef0f4")
    shank(v, high, down)
    side = v.at(wide / 2, 0)[0]
    s.across(v.at(-wide / 2, 0)[0], side, y - 14, mm(wide), start=y)
    s.down(y, y + high * k, side + 20, mm(high), start=side)
    s.down(y + high * k, y + (high + down) * k, side + 60, mm(down), start=v.at(1.5, 0)[0])
    s.put(400, y - 50, f"M3 × {mm(screw)}, countersunk", size=14, anchor="start", bold=True)
    s.put(400, y - 34, "Nylon. One for each hatch button", size=11.5, anchor="start", ink=MUTED)
    v = Placed(s, 480, y, k)
    v.poly([(-head / 2, 0), (head / 2, 0), (1.5, sunk), (-1.5, sunk)], "#eef0f4", INK, 1.1)
    shank(v, sunk, screw - sunk)
    s.across(v.at(-head / 2, 0)[0], v.at(head / 2, 0)[0], y - 14, mm(head), start=y)
    s.down(y, y + sunk * k, v.at(head / 2, 0)[0] + 18, mm(sunk), start=v.at(head / 2, 0)[0])
    s.down(y, y + screw * k, v.at(head / 2, 0)[0] + 66, mm(screw), start=v.at(1.5, 0)[0])
    s.put(720, y - 50, "Rubber foot", size=14, anchor="start", bold=True)
    s.put(
        720,
        y - 34,
        "Self-adhesive. Four under each print that stands on the desk",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 790, y, k)
    v.box(-4, 0, 4, 3, "#3a3d48", r=0.4)
    s.across(v.at(-4, 0)[0], v.at(4, 0)[0], y + 3 * k + 20, "8", start=y + 3 * k)
    s.down(y, y + 3 * k, v.at(4, 0)[0] + 20, mm(config.CRADLE.foot_mm), start=v.at(4, 0)[0])
    s.put(720, y + 120, "Nylon foot", size=14, anchor="start", bold=True)
    s.put(
        720,
        y + 136,
        "Under every perfboard: 2.5 across on the hub, 3 on the others",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 790, y + 150, k)
    v.box(-1.5, 0, 1.5, 3, "#eef0f4")
    s.down(y + 150, y + 150 + 3 * k, v.at(1.5, 0)[0] + 20, "3", start=v.at(1.5, 0)[0])
    y += 270
    s.put(80, y, "Hook-and-loop strip", size=14, anchor="start", bold=True)
    slot_long, slot_wide = config.CRADLE.tie_slot_mm
    s.put(
        80,
        y + 16,
        f"Cut 4 wide and about 100 long, for the {mm(slot_long)} × {mm(slot_wide)} slots. Up to seven",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 80, y + 34, 6.0)
    v.box(0, 0, 100, 4, "#3a3d48")
    s.across(80, 80 + 600, y + 34 + 24 + 22, "100", start=y + 34 + 24)
    s.down(y + 34, y + 34 + 24, 80 + 600 + 20, "4", start=680)
    y += 130
    thick = mm(config.CRADLE.foam_tape_mm)
    s.put(80, y, f"Foam tape, one sticky side, {thick} thick", size=14, anchor="start", bold=True)
    s.put(80, y + 16, "Never under the phone or a sensor", size=11.5, anchor="start", ink=MUTED)
    x = 80.0
    for key, name in (
        ("electronics_base", "under the sync board"),
        ("mixer_tray", "under the mixer"),
    ):
        one = shapes()["extras"][key]["module_foam"][0]
        long, wide = sorted((one[1] - one[0], one[5] - one[4]), reverse=True)
        v = Placed(s, x, y + 34, 6.0)
        v.box(0, 0, long, wide, "#cfd4de")
        s.across(x, x + long * 6, y + 34 + wide * 6 + 24, mm(long), start=y + 34 + wide * 6)
        s.down(y + 34, y + 34 + wide * 6, x + long * 6 + 18, mm(wide), start=x + long * 6)
        s.put(x + long * 3, y + 34 + wide * 3 + 4, name, size=12, halo=0)
        x += long * 6 + 110
    y += 190
    for text in ("Turn a steel M3 screw in and out first to cut the thread, then fit the nylon one fingertip tight: 0.1 N·m at most.",
                 "Head sizes: DIN 84 and DIN 963, from the seller's tables. The page draws the cheese head. A pan head (Ø 6.0 × 2.4) fits as well."):  # fmt: skip
        y = paragraph(s, 80, y, text, 1050) + 2
    scale_bar(s, 80, y + 8, k, 10)
    s.height = int(y + 52)
    return s.svg()


def corner_bumper() -> list[Point]:
    """A corner bumper seen from above, in from the phone's side and in from its end."""
    c = config.CRADLE
    first, last = (config.PHONE.corner_profile_mm[i] for i in c.corner_bumper_points)
    hug = [p for p in geometry.outline_data()["corner"] if first[0] <= p[0] <= last[0]]
    g = c.wall_gap_mm
    return [*hug, (last[0], -g), (-g, -g), (-g, first[1])]


def foam_pieces() -> list[tuple[str, int, list[Point], float, str]]:
    """Every piece of the rig's soft foam: name, how many, outline, height and use."""
    c = config.CRADLE
    box = lambda a, b: [(0.0, 0.0), (a, 0.0), (a, b), (0.0, b)]  # noqa: E731
    found = []
    for i, p in enumerate(c.pads, start=1):
        found.append(
            (
                f"Pad {i}",
                1,
                box(p.x_max_mm - p.x_min_mm, p.y_max_mm - p.y_min_mm),
                c.cavity_depth_mm,
                "under the rear glass",
            )
        )
    found.append(
        ("Corner bumper", 4, corner_bumper(), c.bumper_height_mm, "two as drawn, two turned over")
    )
    found.append(
        (
            "Side bumper",
            2,
            box(c.wall_gap_mm, c.side_bumper_length_mm),
            c.bumper_height_mm,
            "one on each long edge",
        )
    )
    saddle = shapes()["extras"]["cradle_arm"]["adapter_saddle"]
    floor, side = saddle[0], saddle[1]
    found.append(
        (
            "Saddle, floor",
            1,
            box(floor[1] - floor[0], floor[5] - floor[4]),
            floor[3] - floor[2],
            "under the adapter's socket",
        )
    )
    found.append(
        (
            "Saddle, sides",
            2,
            box(side[1] - side[0], side[5] - side[4]),
            side[3] - side[2],
            "beside the adapter's socket",
        )
    )
    found.append(
        ("Arm's foot", 1, box(*c.arm_foot_mm[:2]), c.arm_foot_mm[2], "under the end of the arm")
    )
    return found


def foam_sheet() -> str:
    """The soft foam, piece by piece, and where the pads go."""
    k = 6.0
    s = Draft(
        "Soft foam pieces",
        "To scale, in millimetres. Very soft open-cell foam: CV40 of 3 to 4 kPa. Test it before cutting.",
        1240,
        100,
    )
    x, y, high = 80.0, 150.0, 0.0
    for name, many, loop, tall, use in foam_pieces():
        us, vs = [p[0] for p in loop], [p[1] for p in loop]
        wide, long = max(us) - min(us), max(vs) - min(vs)
        room = max(wide * k + 70, 170)
        if x + room > 1200:
            x, y, high = 80.0, y + high + 100, 0.0
        s.put(
            x, y - 24, name + (f" × {many}" if many > 1 else ""), size=13, anchor="start", bold=True
        )
        s.put(x, y - 9, f"{mm(tall)} tall", size=11.5, anchor="start", ink=DIM)
        v = Placed(s, x, y, k, min(us), min(vs))
        v.poly(loop, "#dfe3ec", INK, 1.2)
        s.across(x, x + wide * k, y + long * k + 20, mm(wide), start=y + long * k)
        s.down(y, y + long * k, x + wide * k + 16, mm(long), start=x + wide * k)
        s.put(x, y + long * k + 50, use, size=11, anchor="start", ink=MUTED)
        x, high = x + room, max(high, long * k)
    y += high + 120
    s.put(
        80,
        y - 20,
        "Where the pads and bumpers go, seen from above with the phone out",
        size=14,
        anchor="start",
        bold=True,
    )
    s.put(
        80,
        y - 4,
        "Places are measured on the phone: from the edge with its side button, and from its top edge",
        size=11.5,
        anchor="start",
        ink=MUTED,
    )
    phone, c = config.PHONE, config.CRADLE
    q = 4.2
    # The phone lies screen up, so seen from above its rear is mirrored: x runs to the left.
    v = Placed(s, 160, y + 66, q)
    along = lambda x, y_: (y_, x)  # the phone's length along the sheet  # noqa: E731
    gap, wall = c.wall_gap_mm, c.wall_mm
    v.box(
        -gap - wall,
        -gap - wall,
        phone.length_mm + gap + wall,
        phone.width_mm + gap + wall,
        "#eef3ff",
        width=1.2,
    )
    v.box(-gap, -gap, phone.length_mm + gap, phone.width_mm + gap, "#ffffff", width=1.0)
    v.poly([along(a, b) for a, b in geometry.BODY], "#fbfcfe", MUTED, 1)
    for i, p in enumerate(c.pads, start=1):
        v.box(p.y_min_mm, p.x_min_mm, p.y_max_mm, p.x_max_mm, "#cfd4de")
        px, py = v.at((p.y_min_mm + p.y_max_mm) / 2, (p.x_min_mm + p.x_max_mm) / 2)
        s.put(px, py + 5, str(i), size=13, bold=True, halo=0)
    for side in (0, 1):
        for end in (0, 1):
            pts = [
                ((phone.length_mm - b) if end else b, (phone.width_mm - a) if side else a)
                for a, b in corner_bumper()
            ]
            v.poly(pts, "#b9c0ce", INK, 0.9)
        z = c.side_bumper_y_mm
        u0 = -gap if not side else phone.width_mm
        v.box(
            z - c.side_bumper_length_mm / 2,
            u0,
            z + c.side_bumper_length_mm / 2,
            u0 + gap,
            "#b9c0ce",
            width=0.9,
        )
    cav = c.sensor_cavity
    v.box(cav.y_min_mm, cav.x_min_mm, cav.y_max_mm, cav.x_max_mm, "none", CUT_INK, 1.1, dash="6 4")
    px, py = v.at((cav.y_min_mm + cav.y_max_mm) / 2, (cav.x_min_mm + cav.x_max_mm) / 2)
    s.put(px, py, "keep clear:", size=12, ink=CUT_INK)
    s.put(px, py + 16, "the sensors", size=12, ink=CUT_INK)
    ruler_below(
        v,
        sorted({e for p in c.pads for e in (p.y_min_mm, p.y_max_mm)} | {0.0, phone.length_mm}),
        0,
        phone.width_mm + gap + wall,
        v.at(0, phone.width_mm + gap + wall)[1] + 44,
    )
    ruler_left(
        v,
        sorted({e for p in c.pads for e in (p.x_min_mm, p.x_max_mm)} | {0.0, phone.width_mm}),
        0,
        -gap - wall,
        160 - (gap + wall) * q - 26,
    )
    s.put(
        v.at(0, 0)[0],
        v.at(0, -gap - wall)[1] - 8,
        "top edge of the phone",
        size=11,
        anchor="start",
        ink=MUTED,
    )
    s.put(
        v.at(phone.length_mm, 0)[0],
        v.at(0, -gap - wall)[1] - 8,
        "Lightning end",
        size=11,
        anchor="end",
        ink=MUTED,
    )
    end = v.at(0, phone.width_mm + gap + wall)[1] + 100
    scale_bar(s, 80, end, k, 50)
    s.height = int(end + 42)
    return s.svg()


def box_sides_sheet(key: str) -> str:
    """The sides of an audio box that its maker does not show: from above and from the end."""
    b = config.AUDIO_BOXES[key]
    wide, deep, high = b.size_mm
    small = key == "uca222"
    k = 8.0 if small else 4.6 if wide < 200 else 3.4
    out = config.PANEL_OUT_MM
    s = Draft(
        f"{b.name}: " + ("sides" if small else "top and side"),
        "To scale, in millimetres. The outside is Behringer's own; what sticks out is assumed.",
        1240,
        100,
    )
    y = 150.0
    if not small:
        v = Placed(s, 140, y + out["jack"] * k, k)
        s.put(140, y - 14, "From above, the rear at the top", size=13, anchor="start", bold=True)
        v.box(0, 0, wide, b.body_deep_mm, "#e9ecf2", width=1.6, r=1.5)
        for face, edge, sign in (("rear", 0.0, -1), ("front", b.body_deep_mm, 1)):
            for item in b.faces[face]:
                reach = out.get(item.kind, 0)
                if reach < 1 or item.kind in ("light", "screw"):
                    continue
                x = wide - item.x_mm if face == "rear" else item.x_mm
                v.box(
                    x - item.wide_mm / 2,
                    edge,
                    x + item.wide_mm / 2,
                    edge + sign * reach,
                    STEEL if item.kind != "knob" else DARK_PART,
                    width=0.8,
                )
        s.across(
            140,
            140 + wide * k,
            v.at(0, b.body_deep_mm + 14)[1] + 22,
            mm(wide),
            start=v.at(0, b.body_deep_mm)[1],
        )
        s.down(
            v.at(0, 0)[1],
            v.at(0, b.body_deep_mm)[1],
            140 + wide * k + 30,
            mm(deep),
            start=140 + wide * k,
        )
        y = v.at(0, b.body_deep_mm + 14)[1] + 90
        v = Placed(s, 140, y, k)
        s.put(
            140,
            y - 14,
            "From its left end, the front on the right",
            size=13,
            anchor="start",
            bold=True,
        )
        v.box(0, 0, deep, b.body_high_mm, "#e9ecf2", width=1.6, r=1.5)
        foot = b.foot_high_mm
        for x in (20.0, deep - 20.0):
            v.box(
                x - b.foot_wide_mm / 2,
                b.body_high_mm,
                x + b.foot_wide_mm / 2,
                b.body_high_mm + foot,
                STEEL,
                dash="4 3",
            )
        knob = max((i.y_mm for i in b.faces["front"] if i.kind == "knob"), default=0)
        v.box(deep, knob - 6.2, deep + out["knob"], knob + 6.2, DARK_PART, width=0.9)
        usb = b.item("rear", "usb")
        v.box(
            -out["usb_b"],
            usb.y_mm - (usb.high_mm or 0) / 2,
            0,
            usb.y_mm + (usb.high_mm or 0) / 2,
            STEEL,
            width=0.9,
        )
        s.across(140, 140 + deep * k, v.at(0, high)[1] + 30, mm(deep), start=v.at(0, high)[1])
        s.down(
            y,
            v.at(0, b.body_high_mm)[1],
            140 + (deep + 16) * k + 10,
            mm(b.body_high_mm),
            start=140 + deep * k,
            name="body",
        )
        s.down(
            y,
            v.at(0, high)[1],
            140 + (deep + 16) * k + 56,
            mm(high),
            start=140 + deep * k,
            name="with feet",
        )
        s.put(
            140 + (deep + 40) * k,
            y + 40,
            "Dashed: where along the depth the feet stand is assumed.",
            size=12,
            anchor="start",
            ink=MUTED,
        )
        end = v.at(0, high)[1] + 70
    else:
        mid = high / 2
        for i, (title, side, name) in enumerate(
            (("Left end: the USB cable", "left", "usb"), ("Right end: nothing on it", "", ""))
        ):
            v = Placed(s, 140, y + 24, k)
            s.put(140, y + 8, title, size=13, anchor="start", bold=True)
            rca = b.size_mm[1] - b.body_deep_mm
            v.box(0, 0, b.body_deep_mm, high, "#c65a62", width=1.6, r=1.6)
            first = b.body_deep_mm if i else -rca
            v.box(first, mid - 4.1, first + rca, mid + 4.1, STEEL, width=1)
            if side:
                item = b.item(side, name)
                v.disc(item.x_mm, item.y_mm, item.wide_mm / 2, "#14161c")
                s.across(
                    v.at(0, 0)[0],
                    v.at(item.x_mm, 0)[0],
                    y + 24 + high * k + 24,
                    mm(item.x_mm),
                    start=y + 24 + high * k,
                )
            s.across(
                v.at(0, 0)[0],
                v.at(b.body_deep_mm, 0)[0],
                y + 24 + high * k + 48,
                f"{mm(b.body_deep_mm)}, case",
                start=y + 24 + high * k,
            )
            s.down(
                y + 24,
                y + 24 + high * k,
                v.at(b.body_deep_mm + rca, 0)[0] + 30,
                mm(high),
                start=v.at(b.body_deep_mm, 0)[0],
            )
            s.put(
                140 + 70 * k + 60,
                y + 60,
                "RCA sockets "
                + ("on the right" if i else "on the left")
                + f", {mm(rca)} out of the case",
                size=12,
                anchor="start",
                ink=MUTED,
            )
            y += high * k + 120
        s.put(
            140,
            y,
            "How high everything sits on its sides is on no drawing: the middle of the case is assumed.",
            size=12,
            anchor="start",
            ink=config_warn,
        )
        end = y + 30
    scale_bar(s, 140, end, k, 50 if wide > 100 else 20)
    s.height = int(end + 42)
    return s.svg()


PART_SHEETS = {
    "part-plugs": plugs_sheet,
    "part-sockets": sockets_sheet,
    "part-small": small_parts_sheet,
    "part-breadboards": breadboards_sheet,
    "part-soundcard": soundcard_sheet,
    "part-adapter": adapter_sheet,
    "part-fixings": fixings_sheet,
    "part-foam": foam_sheet,
    "umc202hd-sides": lambda: box_sides_sheet("umc202hd"),
    "umc404hd-sides": lambda: box_sides_sheet("umc404hd"),
    "uca222-sides": lambda: box_sides_sheet("uca222"),
}


# --------------------------------------------------------------------------- #
# Leads: what is at each end, and how long
# --------------------------------------------------------------------------- #

BUILD_KEYS = list(config.BUILDS)


def cable_mm(rig: str, start: str, end: str) -> float:
    """How long a wire or cable is on the 3D page, between its two ends."""
    return next(
        c["length"] for c in shapes()["rigs"][rig]["cables"] if (c["from"], c["to"]) == (start, end)
    )


def to_cut(drawn: float, spare: float = 15) -> int:
    """How long to cut it: some spare, rounded up to the next centimetre."""
    return math.ceil((drawn + spare) / 10) * 10


@dataclass(frozen=True)
class Lead:
    """A lead to make or to buy, and what is at each end."""

    title: str
    left: tuple[str, str]  # kind of end, where it goes
    rights: tuple[tuple[str, str], ...]
    #: Contact on the left, colour, contact on the right, which of the rights.
    wires: tuple[tuple[str, str, str, int], ...]
    drawn_mm: float
    note: str
    shielded: bool = True


def leads_of(build: config.BuildName) -> list[Lead]:
    """The leads of one build, from its nets."""
    b, key = config.BUILDS[build], build.value
    found = []
    setup = b.audio
    if setup is config.AudioSetupName.ONE_BOX:
        long = max(
            cable_mm(key, "phone_plug.tip", "umc.in1_tip"),
            cable_mm(key, "phone_plug.ring", "umc.in2_tip"),
        )
        found.append(Lead("Phone lead: a Y-cable", ("mini", "the Lightning adapter"), (("jack", "input 1, on LINE"), ("jack", "input 2, on LINE")),
                          (("tip", "white", "tip", 0), ("ring", "red", "tip", 1), ("sleeve", "black", "sleeve", 0), ("sleeve", "black", "sleeve", 1)), long,
                          "Buy it: 3.5 mm stereo to two 6.35 mm mono, 1 to 2 m. Tie it at the end of the arm."))  # fmt: skip
        found.append(Lead("Sync lead", ("mini1", "SYNC OUT on the sync board"), (("jack", "input 4, on LINE"),), (("tip", "purple", "tip", 0), ("sleeve", "black", "sleeve", 0)),
                          cable_mm(key, "sync_plug.tip", "umc.in4_tip"), "Buy or make it, up to 2 m. The 3.5 mm plug must be mono."))  # fmt: skip
        piezo = ("umc.in3_tip", "input 3, on INST")
    else:
        found.append(Lead("Phone lead", ("mini", "the Lightning adapter"), (("mini", "PHONE on the mixer"),), (("tip", "white", "tip", 0), ("ring", "red", "ring", 0), ("sleeve", "black", "sleeve", 0)),
                          cable_mm(key, "phone_plug.tip", "mixer_plug.tip"), "Buy it: 3.5 mm stereo at both ends, 0.75 to 1 m. Its plug may stand out of the adapter by 35 mm at most."))  # fmt: skip
        big = setup is config.AudioSetupName.TWO_INPUT
        out = "umc202.in1_tip" if big else "uca.left"
        found.append(Lead("Mixer lead", ("wires", "K8 and L8 on the mixer"), (("jack", "input 1, on LINE") if big else ("rca", "the white input, left"),), (("K8", "green", "tip" if big else "pin", 0), ("L8", "black", "sleeve" if big else "ring", 0)),
                          cable_mm(key, "r9.2", out), "Make it from shielded cable. Tie it down on the mixer tray before it is soldered in."))  # fmt: skip
        if big:
            found.append(Lead("Sync lead", ("mini1", "SYNC OUT on the sync board"), (("mini1", "SYNC on the mixer"),), (("tip", "purple", "tip", 0), ("sleeve", "black", "sleeve", 0)),
                              cable_mm(key, "sync_plug.tip", "mixer_sync_plug.tip"), "Buy or make it, up to 2 m. Mono or stereo: the rings stay free."))  # fmt: skip
        else:
            found.append(Lead("Sync lead", ("mini1", "SYNC OUT on the sync board"), (("rca", "the red input, right"),), (("tip", "purple", "pin", 0), ("sleeve", "black", "ring", 0)),
                              cable_mm(key, "sync_plug.tip", "uca.right"), "Buy or make it, up to 2 m. The 3.5 mm plug must be mono."))  # fmt: skip
        piezo = ("umc202.in2_tip", "input 2, on INST")
    if b.piezo_path == "B":
        if b.sound_card:
            long = (
                cable_mm(key, "c1.2", "trs.tip") if False else cable_mm(key, "hub.mic", "trs.tip")
            )
            found.append(Lead("Piezo lead", ("wires", "j11 and j14 on the hub"), (("screw", "the pink jack of the sound card"),), (("j11", "white", "L", 0), ("j14", "black", "⏚", 0)), long,
                              "Make it from thin shielded cable, under 1 m. The shield goes to j14 and ⏚. R stays empty."))  # fmt: skip
        else:
            found.append(Lead("Piezo lead", ("wires", "j9 and j14 on the hub"), (("jack", piezo[1]),), (("j9", "red", "tip", 0), ("j14", "black", "sleeve", 0)), cable_mm(key, "hub.inst", piezo[0]),
                              "Make it from thin shielded cable, under 1 m. The shield goes to j14 and the sleeve."))  # fmt: skip
    pod = config.BOARD_LAYOUTS["pod"].wire_holes
    low, high = config.CRADLE.button_pod_lead_mm
    found.append(Lead("Pod lead", ("xh4", "the 4-way socket on the sync board"), (("wires4", "the button pod's board"),),
                      (("1", "black", pod["led1.cathode"], 0), ("2", "yellow", pod["sw1.1"], 0), ("3", "blue", pod["sw2.1"], 0), ("4", "green", pod["led1.anode"], 0)),
                      cable_mm(key, "pod.3", "sw2.1"), f"Make it from soft four-core cable, {mm(low)} to {mm(high)} long. Tie it at both ends.", False))  # fmt: skip
    return found


def _draw_end(
    s: Draft, kind: str, x: float, y: float, k: float, sign: int
) -> tuple[dict[str, Point], float]:
    """One end of a lead with its cable towards the middle of the sheet. Returns its contacts and where the cable starts."""
    if kind in ("mini", "mini1", "jack", "rca", "screw"):
        plug = config.AUDIO_PLUGS["mini" if kind == "mini1" else kind]
        u = 0.0
        for piece in plug.pieces:
            a, b = piece.across_mm
            pts = [(u, -a / 2), (u + piece.long_mm, -b / 2), (u + piece.long_mm, b / 2), (u, a / 2)]
            Placed(s, x, y, k).poly(
                [(sign * p, q) for p, q in pts], PLUG_FILLS[piece.name], INK, 1.1
            )
            u += piece.long_mm
        rings = {
            "mini": (4.5, 7.6),
            "mini1": (4.5,),
            "jack": (9.7,),
            "screw": (5.1, 8.3),
            "rca": (),
        }[kind]
        for at in rings:
            wide = 0.9 if kind != "jack" else 1.5
            r = 1.75 if kind != "jack" else 3.145
            Placed(s, x, y, k).box(sign * at, -r, sign * (at + wide), r, "#14161c", "none", 0)
        spots = {
            "mini": {"tip": 2.2, "ring": 6.4, "sleeve": 11.5},
            "mini1": {"tip": 2.2, "sleeve": 10},
            "jack": {"tip": 4.5, "sleeve": 21},
            "rca": {"pin": 4, "ring": 11},
            "screw": {},
        }[kind]
        contacts = {name: (x + sign * at * k, y) for name, at in spots.items()}
        if kind == "screw":
            end = plug.overall_mm
            for i, name in enumerate(("L", "R", "⏚")):
                at = (i - 1) * config.SCREW_PITCH_MM
                Placed(s, x, y, k).disc(sign * (end - 3), at, 1.9, STEEL, width=0.8)
                contacts[name] = (x + sign * (end - 3) * k, y + at * k)
        return contacts, x + sign * plug.overall_mm * k
    if kind == "xh4":
        v = Placed(s, x, y, k * 1.6)
        v.box(0, -5.5, sign * 7.75, 5.5, "#dfe4ee", width=1.2)
        contacts = {}
        for i in range(4):
            v.box(
                sign * 1.2,
                -3.75 + 2.5 * i - 0.5,
                sign * 3.2,
                -3.75 + 2.5 * i + 0.5,
                "#c6a24a",
                width=0.6,
            )
            contacts[str(i + 1)] = v.at(sign * 2.2, -3.75 + 2.5 * i)
        return contacts, v.at(sign * 7.75, 0)[0]
    return {}, x + sign * 26


def leads_sheet(build: config.BuildName) -> str:
    """Every lead of a build: its ends, its wires and its length."""
    b = config.BUILDS[build]
    number = BUILD_KEYS.index(build) + 1
    k = 4.6
    s = Draft(
        f"Leads of build {number}: {b.title}",
        "Plugs to scale. Cables are shortened; their lengths are written beside them. Millimetres.",
        1240,
        100,
    )
    y = 110.0
    left, right = 90.0, 1150.0
    for lead in leads_of(build):
        two = len(lead.rights) == 2
        tall = 190 if two else 128
        s.put(left, y, lead.title, size=15, anchor="start", bold=True)
        s.put(left + 260, y, lead.note, size=12, anchor="start", ink=MUTED)
        cy = y + tall / 2 + 8
        contacts, start = _draw_end(s, lead.left[0], left, cy, k, 1)
        ends = []
        for i, (kind, _) in enumerate(lead.rights):
            ry = cy + ((i - 0.5) * 92 if two else 0)
            ends.append((*_draw_end(s, kind, right, ry, k, -1), ry))
        many = len(lead.wires)
        middle = (left + 92 * k + right - 92 * k) / 2 if not two else 560
        # The jacket, then the wires that show at both ends.
        for i, (_, stop, ry) in enumerate(ends):
            path = (
                [(start + 34, cy), (middle - 60, cy), (middle, ry), (stop - 34, ry)]
                if two
                else [(start + 34, cy), (stop - 34, ry)]
            )
            s.line(path, "#b9c0ce", 13)
            del i
        offs: dict[int, int] = {}
        for n, (a, colour, z, which) in enumerate(lead.wires):
            off = (n - (many - 1) / 2) * 5.5
            seat = offs.get(which, 0)
            offs[which] = seat + 1
            mine = sum(1 for w in lead.wires if w[3] == which)
            _, stop, ry = ends[which]
            far = (seat - (mine - 1) / 2) * 5.5
            ink = WIRE_INK[colour]
            from_y = cy + (off if lead.left[0].startswith(("wires", "xh")) else 0) * (
                2.2 if lead.left[0] == "wires" else 1
            )
            near = contacts[a][1] if lead.left[0] == "xh4" else from_y
            s.line(
                [
                    (start - (0 if lead.left[0] != "wires" else 20), near),
                    (start + 30, cy + off * 0.8),
                    (start + 44, cy + off * 0.8),
                ],
                ink,
                2.4,
            )
            kind = lead.rights[which][0]
            to_y = (
                ends[which][0].get(z, (0, ry))[1]
                if kind == "screw"
                else ry + far * (2.6 if kind.startswith("wires") else 0)
            )
            s.line(
                [
                    (stop - 44, ry + far * 0.8),
                    (stop - 30, ry + far * 0.8),
                    (stop + (0 if not kind.startswith("wires") else 20), to_y),
                ],
                ink,
                2.4,
            )
            if lead.left[0] == "wires":
                s.put(start - 26, near + 4, a, size=12, anchor="end", bold=True)
            if kind.startswith("wires"):
                s.put(stop + 26, to_y + 4, z, size=12, anchor="start", bold=True)
        for table_, half in ((contacts, 1), *((e[0], -1) for e in ends)):
            for name, (px, py) in table_.items():
                if name in ("L", "R", "⏚"):
                    s.put(px, py + 4, name, size=11, bold=True, halo=0)
                elif name.isdigit():
                    s.put(
                        px - half * 26,
                        py + 4,
                        name,
                        size=11,
                        bold=True,
                        anchor="end" if half > 0 else "start",
                    )
                else:  # the ring's name one line lower, where all three stand close together
                    drop = 12 if name == "ring" and "sleeve" in table_ else 0
                    s.line([(px, py + 6), (px, py + 24 + drop)], MUTED, 0.7)
                    s.put(px, py + 36 + drop, name, size=11, bold=True)
        low = cy + 64
        s.put(
            left,
            low,
            ("soldered into " if lead.left[0] == "wires" else "into ") + lead.left[1],
            size=12,
            anchor="start",
        )
        for i, (kind, where) in enumerate(lead.rights):
            ry = ends[i][2]
            s.put(
                right,
                ry + 62 if not two else ry + (-40 if i == 0 else 56),
                ("soldered into " if kind.startswith("wires") else "into ") + where,
                size=12,
                anchor="end",
            )
        text = f"{lead.drawn_mm:.0f} long in the rig, without the plugs"
        at = (start + 34 + (440 if two else ends[0][1] - 34)) / 2 + (30 if two else 0)
        s.put(at, cy - 18, text, size=12, bold=True, ink=DIM)
        rows = [
            f"{a} – {c} – {z}" + (f" of input {w + 1}" if two else "") for a, c, z, w in lead.wires
        ]
        if two:
            for n, row in enumerate(rows):
                s.put(start + 40, cy + 26 + n * 15, row, size=11, anchor="start")
        else:
            s.put(at, cy + 26, "\u2003".join(rows), size=11.5)
        y += tall + 44
        s.line([(left, y - 30), (right, y - 30)], "#dfe3ea", 1)
    usb = [
        (
            "ESP32-S3 to the laptop",
            "USB_DATA",
            "carries data; plug body 12 × 18 at most, 1 m or less",
        )
    ]
    if b.audio is config.AudioSetupName.SMALL_BOX:
        usb.append(("UCA222 to the laptop", "USB_UCA", "fixed to the box"))
    else:
        usb.append(
            (
                f"{b.title} to the laptop",
                "USB_UMC202" if b.audio is config.AudioSetupName.TWO_INPUT else "USB_UMC",
                "type B plug, comes with the box",
            )
        )
    if b.sound_card:
        usb.append(("Sound card to the laptop", "USB_AUDIO", "a USB extension lead, type A"))
    s.put(left, y, "USB cables", size=15, anchor="start", bold=True)
    rows = []
    for name, net, what in usb:
        long = next(
            c["length"] for c in shapes()["rigs"][build.value]["cables"] if c["name"] == net
        )
        rows.append((name, f"{long:.0f} as drawn, to the laptop's side", what))
    y = table(s, left, y + 20, (("", 260), ("Length", 280), ("", 420)), rows)
    s.height = int(y + 16)
    return s.svg()


def wires_sheet() -> str:
    """The sensors' leads, and every single wire with the length to cut."""
    s = Draft(
        "Sensor leads and single wires",
        "Boards and plugs to scale, wires shortened. Millimetres. Lengths to cut are the 3D page's, with 15 to spare, rounded up.",
        1240,
        100,
    )
    first = config.DEFAULT_BUILD.value
    b, k = config.BREAKOUT, 11.0
    wide, long = b.outline_mm[0], b.outline_mm[1]
    x, y = 120.0, 226.0
    s.put(
        80,
        104,
        "Accelerometer to the hub: six silicone wires, 28 AWG",
        size=15,
        anchor="start",
        bold=True,
    )
    s.put(
        80,
        121,
        "Solder them in from the chip's side, and trim the other side flush",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, x, y, k)
    v.box(0, 0, wide, long, "#cfe3d4", width=1.5)
    plug = Placed(s, 900, y - 10, k)
    across = 17.4 - 1.4
    plug.box(0, 0, 7.75, across, "#dfe4ee", width=1.3)
    pins = {}
    for i in range(6):
        z = across / 2 + (i - 2.5) * 2.5
        plug.box(4.5, z - 0.5, 6.8, z + 0.5, "#c6a24a", width=0.6)
        pins[i + 1] = plug.at(0, z)
        px, py = plug.at(7.75, z)
        s.put(px + 10, py + 4, str(i + 1), size=12, bold=True, ink=DIM)
    s.put(plug.at(4, 0)[0], y - 24, "6-way plug", size=12, bold=True)
    order = {}
    for net in config.NETLIST:
        for end in net.ends:
            if end.startswith("mems."):
                pin = next(int(e.split(".")[1]) for e in net.ends if e.startswith("hub_a."))
                order[pin] = (end.split(".")[1], net.colour)
    pads = {}
    for pad in b.pads:
        px, py = v.at(pad.x_mm, long - pad.y_mm)
        v.disc(pad.x_mm, long - pad.y_mm, 0.95, "#c58b4e", INK, 0.7)
        v.disc(pad.x_mm, long - pad.y_mm, 0.5, "#ffffff", INK, 0.6)
        if pad.wire:
            pads[pad.wire.split(".")[1]] = (px, py)
        top = pad.y_mm > long / 2
        s.put(
            px,
            py + (20 if top else -13),
            pad.name,
            size=11,
            bold=bool(pad.wire),
            ink=INK if pad.wire else MUTED,
            halo=0,
        )
    lengths = {}
    for pin, (pad, colour) in sorted(order.items()):
        lengths[pin] = cable_mm(first, f"hub_a.{pin}", f"mems.{pad}")
        a, z = pads[pad], pins[pin]
        lane = 560 + pin * 34
        top = a[1] < y + long / 2 * k
        away = y - 26 - pin * 7 if top else y + long * k + 26 + (6 - pin) * 7
        s.line([a, (a[0], away), (lane, away), (lane, z[1]), z], WIRE_INK[colour], 2.6)
    ty = y + long * k + 90
    ends = table(
        s,
        120,
        ty,
        (("Pin", 50), ("Pad", 70), ("Colour", 90), ("As drawn", 90), ("Cut", 60)),
        [
            (pin, pad, colour, f"{lengths[pin]:.0f}", to_cut(lengths[pin]))
            for pin, (pad, colour) in sorted(order.items())
        ],
    )
    s.put(
        620,
        ty,
        "Piezo to the hub: two thin wires, twisted together",
        size=15,
        anchor="start",
        bold=True,
    )
    disc = config.PIEZO_DISCS[0]
    q = Placed(s, 700, ty + 100, 5.0)
    q.disc(0, 0, disc.plate_mm[0] / 2, "#d9b44a", width=1.4)
    q.disc(0, 0, disc.ceramic_mm / 2, "#f4f1e8", width=1.1)
    p2 = Placed(s, 1040, ty + 85, 8.0)
    p2.box(0, 0, 7.75, 6.0, "#dfe4ee", width=1.2)
    for i, (at, colour, name) in enumerate(
        (((4.5, -3.0), "red", "1: ceramic"), ((0.0, 11.8), "black", "2: brass"))
    ):
        a, z = q.at(*at), p2.at(0, 1.75 + 2.5 * i)
        s.line([a, (840, a[1]), (900, z[1]), z], WIRE_INK[colour], 2.4)
        px, py = p2.at(7.75, 1.75 + 2.5 * i)
        s.put(px + 8, py + 4, name, size=12, anchor="start", bold=True)
    rows = [(n, colour, f"{cable_mm(first, end, pin):.0f}", to_cut(cable_mm(first, end, pin)), f"{cable_mm('uca222-esp32', end, 'hub_c.' + pin[-1]):.0f}", to_cut(cable_mm("uca222-esp32", end, "hub_c." + pin[-1])))
            for n, colour, end, pin in (("ceramic", "red", "piezo.ceramic", "hub_b.1"), ("brass", "black", "piezo.brass", "hub_b.2"))]  # fmt: skip
    table(
        s,
        620,
        ty + 196,
        (("To", 80), ("Colour", 80), ("As drawn", 80), ("Cut", 60), ("Build 2", 80), ("Cut", 60)),
        rows,
    )
    y = max(ends, ty + 260) + 40
    s.put(80, y, "Single wires on the electronics base", size=15, anchor="start", bold=True)
    s.put(
        80,
        y + 17,
        "Silicone, 26 to 28 AWG. The far ends are holes on the boards: see each board's own drawing",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    columns = (("From the ESP32-S3", 170), ("Colour", 80), ("To", 190), ("Drawn", 60), ("Cut", 50))
    halves: list[list[tuple]] = [[], []]
    for key, title, side, rig in (
        ("hub", "hub", 0, first),
        ("sync", "sync board", 1, first),
        ("path_c", "Path C board, build 2", 1, "uca222-esp32"),
    ):
        for w in wires_on(key):
            if not w["to"].startswith("ESP32"):
                continue
            net = next(n for n in config.NETLIST if n.name == w["net"])
            mine = next(
                e for e in net.ends if config.BOARD_LAYOUTS[key].wire_holes.get(e) == w["hole"]
            )
            esp = next(e for e in net.ends if e.startswith("esp32."))
            pair = next(
                c for c in shapes()["rigs"][rig]["cables"] if {c["from"], c["to"]} == {mine, esp}
            )
            halves[side].append(
                (
                    w["to"].removeprefix("ESP32-S3 "),
                    w["colour"],
                    f"{w['hole']} on the {title}",
                    f"{pair['length']:.0f}",
                    to_cut(pair["length"]),
                )
            )
    low = max(table(s, 80 + i * 590, y + 42, columns, rows) for i, rows in enumerate(halves))
    low = paragraph(
        s,
        80,
        low + 8,
        "On the ESP32-S3 each wire is soldered to the top of its header pin, or pushed on with a socket. Put a cap on the 5V pin first.",
        1080,
    )
    s.height = int(low + 20)
    return s.svg()


# --------------------------------------------------------------------------- #
# Connections: which plug goes where, and how the box is set
# --------------------------------------------------------------------------- #

USED_INK = "#d6336c"


def _face(s: Draft, key: str, face: str, x: float, y: float, k: float) -> Placed:
    """One face of an audio box, plain."""
    b = config.AUDIO_BOXES[key]
    wide, high = b.size_mm[0], b.body_deep_mm if face == "top" else b.body_high_mm
    v = Placed(s, x, y, k)
    v.box(0, 0, wide, high, "#f4f6fa", width=1.6, r=b.corner_mm)
    for u, a, c in b.lines.get(face, ()):
        v.path([(u, a), (u, c)], MUTED, 0.8)
    for item in b.faces[face]:
        _audio_item(s, item, *v.at(item.x_mm, item.y_mm), k)
    return v


def _used(v: Placed, item: config.PanelItem, number: int, ink: str) -> None:
    x, y = v.at(item.x_mm, item.y_mm)
    r = max(item.wide_mm, item.high_mm or 0) / 2 * v.k + 5
    v.sheet.shapes.append(
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" fill="none" stroke="{ink}" stroke-width="3"/>'
    )
    v.sheet.shapes.append(
        f'<circle cx="{x + r * 0.72:.1f}" cy="{y - r * 0.72:.1f}" r="11" fill="{ink}"/>'
    )
    v.sheet.put(
        x + r * 0.72, y - r * 0.72 + 5, str(number), size=13, bold=True, ink="#ffffff", halo=0
    )


def connections_sheet(build: config.BuildName) -> str:
    """How the whole build is plugged together."""
    b = config.BUILDS[build]
    number = BUILD_KEYS.index(build) + 1
    s = Draft(
        f"Connections of build {number}: {b.title}",
        "The panels are to scale; the plan below is not. Plug in USB last.",
        1240,
        100,
    )
    setup = b.audio
    y = 130.0
    jobs: list[tuple[int, str, str, str]] = []
    if setup is config.AudioSetupName.SMALL_BOX:
        s.put(80, y - 18, "UCA222, seen from its RCA sockets", size=14, anchor="start", bold=True)
        k = 7.0
        box = config.AUDIO_BOXES["uca222"]
        v = Placed(s, 80, y, k)
        v.box(0, 0, 88, 22, "#c65a62", width=1.6, r=1.6)
        for item in box.faces["rear"]:
            u = 88 - item.x_mm
            _audio_item(s, item, *v.at(u, item.y_mm), k)
            px, py = v.at(u, item.y_mm)
            s.put(px, py + 46, item.label, size=11, bold=True, halo=0, ink="#ffffff")
        used = {"input_l": (1, WIRE_INK["green"]), "input_r": (2, WIRE_INK["purple"])}
        for name, (n, ink) in used.items():
            item = box.item("rear", name)
            _used(v, config.PanelItem("", "", "", 88 - item.x_mm, item.y_mm, item.wide_mm), n, ink)
        jobs = [(1, "Mixer lead", "INPUT L, white", ""), (2, "Sync lead", "INPUT R, red", "")]
        y += 22 * k + 50
        notes = [
            "Use the sockets marked INPUT, not OUTPUT.",
            "MONITOR stays OFF.",
            "Its sensitivity is fixed: set the level on the phone.",
        ]
        nx, ny = 760.0, 130.0
    else:
        key = "umc202hd" if setup is config.AudioSetupName.TWO_INPUT else "umc404hd"
        box = config.AUDIO_BOXES[key]
        k = 4.6 if key == "umc202hd" else 3.7
        s.put(80, y - 18, "Front", size=14, anchor="start", bold=True)
        v = _face(s, key, "front", 80, y, k)
        if key == "umc202hd":
            jobs = [(1, "Mixer lead", "input 1", "LINE"), (2, "Piezo lead", "input 2", "INST")]
            inks = {1: WIRE_INK["green"], 2: WIRE_INK["red"]}
        else:
            jobs = [
                (1, "Phone lead, tip", "input 1", "LINE"),
                (2, "Phone lead, ring", "input 2", "LINE"),
                (3, "Piezo lead", "input 3", "INST"),
                (4, "Sync lead", "input 4", "LINE"),
            ]
            inks = {1: "#7d8696", 2: "#e4572e", 3: WIRE_INK["red"], 4: WIRE_INK["purple"]}
        for n, _, socket, _ in jobs:
            _used(v, box.item("front", f"input{socket[-1]}"), n, inks[n])
        for n, _, _, level in jobs:
            item = box.item("front", f"line_inst{n}")
            px, py = v.at(item.x_mm, item.y_mm)
            s.line([(px, py - 10), (px, 130 - 24)], INK, 0.8)
            s.put(px, 130 - 30, level, size=12, bold=True, ink=USED_INK if level == "INST" else INK)
        y += box.body_high_mm * k + 40
        s.put(80, y, "Rear", size=14, anchor="start", bold=True)
        r = _face(s, key, "rear", 80, y + 14, k)
        usb, phantom = box.item("rear", "usb"), box.item("rear", "phantom")
        _used(r, usb, len(jobs) + 1, MUTED)
        px, py = r.at(phantom.x_mm, phantom.y_mm)
        s.line([(px, py + 12), (px, r.at(0, box.body_high_mm)[1] + 16)], USED_INK, 1.2)
        s.put(px, r.at(0, box.body_high_mm)[1] + 30, "+48 V: OFF", size=13, bold=True, ink=USED_INK)
        jobs.append((len(jobs) + 1, "USB cable", "USB", ""))
        y += box.body_high_mm * k + 70
        notes = ["48 V stays off: nothing here needs it.", "The LINE / INST button: INST for the piezo, LINE for all the others.",
                 "PAD off. GAIN lowest at first, then set it as the bench checks say.", "DIRECT MONITOR off." if key == "umc202hd" else "Each input has its own GAIN and PAD."]  # fmt: skip
        nx, ny = 80 + box.size_mm[0] * k + 50, 130.0
    room = 1200 - nx
    if room < 260:
        nx, ny, room = 80.0, y, 1080
        y += 110
    for text in notes:
        ny = paragraph(s, nx, ny, text, room) + 5
    y = max(y, ny) + 10
    s.put(80, y, "In this order", size=14, anchor="start", bold=True)
    steps = _plug_order(b)
    y = table(
        s,
        80,
        y + 20,
        (("", 34), ("Plug", 270), ("Into", 330), ("Then", 420)),
        [(i, *row) for i, row in enumerate(steps, start=1)],
    )
    y = _plan(s, b, y + 40)
    s.height = int(y + 20)
    return s.svg()


def _plug_order(b: config.Build) -> list[tuple[str, str, str]]:
    """Every plug of a build, in the order that the tour uses."""
    small, one = (
        b.audio is config.AudioSetupName.SMALL_BOX,
        b.audio is config.AudioSetupName.ONE_BOX,
    )
    rows = [("4-way plug of the pod lead", "sync board", "tie the lead at the base's edge")]
    rows.append(
        (
            "6-way plug of the accelerometer",
            "hub, rows 1 to 6",
            "tie the wires to the cradle's rail",
        )
    )
    rows.append(
        (
            "2-way plug of the piezo",
            "hub, rows 9 and 10"
            if b.piezo_path == "B"
            else "Path C board. The hub has no piezo socket",
            "",
        )
    )
    rows.append(("Lightning adapter", "the phone's port", "lay its socket in the foam saddle"))
    rows.append(("Phone lead, 3.5 mm", "the adapter", "tie it at the end of the arm"))
    if one:
        rows.append(("Phone lead, two 6.35 mm", "inputs 1 and 2", "LINE"))
    else:
        rows.append(("Phone lead, other end", "PHONE on the mixer", "never into SYNC"))
        rows.append(("Mixer lead", "white input" if small else "input 1", "" if small else "LINE"))
    rows.append(("Sync lead, 3.5 mm", "SYNC OUT on the sync board", ""))
    rows.append(
        (
            "Sync lead, other end",
            "red input" if small else "input 4" if one else "SYNC on the mixer",
            "" if small else "LINE" if one else "",
        )
    )
    if b.sound_card:
        rows.append(("Piezo lead, screw plug", "pink jack of the sound card", ""))
    elif b.piezo_path == "B":
        rows.append(("Piezo lead", "input 3" if one else "input 2", "INST"))
    if one:
        rows.append(("The box's own power supply", "DC IN", ""))
    rows.append(
        (
            "USB of the audio box" + (" and of the sound card" if b.sound_card else ""),
            "laptop",
            "Windows lists " + ("both" if b.sound_card else "it"),
        )
    )
    rows.append(("USB of the ESP32-S3", "its socket marked USB", "always last"))
    return rows


def _plan(s: Draft, b: config.Build, y: float) -> float:
    """The build as boxes and lines."""
    small, one = (
        b.audio is config.AudioSetupName.SMALL_BOX,
        b.audio is config.AudioSetupName.ONE_BOX,
    )
    s.put(80, y, "Everything together", size=14, anchor="start", bold=True)
    top = y + 20
    rows = {"A": top + 10, "B": top + 130, "C": top + 250, "D": top + 370}
    columns = (80, 320, 560, 800, 1040)
    wide, high = 150, 74

    def block(
        column: int, row: str, title: str, detail: str = "", span: str = "", fill: str = "#f3f5f8"
    ) -> None:
        x, y0 = columns[column], rows[row]
        tall = (rows[span] - rows[row] if span else 0) + high
        s.shapes.append(
            f'<rect x="{x}" y="{y0}" width="{wide}" height="{tall}" rx="7" fill="{fill}" stroke="{INK}" stroke-width="1.5"/>'
        )
        s.put(x + wide / 2, y0 + tall / 2 + (0 if detail else 5), title, size=13, bold=True, halo=0)
        if detail:
            s.put(x + wide / 2, y0 + tall / 2 + 17, detail, size=11, ink=MUTED, halo=0)

    def wire(
        points: Sequence[Point], ink: str, text: str = "", at: Point | None = None, thick: float = 3
    ) -> None:
        s.line(list(points), ink, thick)
        if text and at:
            s.put(at[0], at[1], text, size=11, bold=True, ink=ink)

    mid = lambda row, off=0.0: rows[row] + high / 2 + off  # noqa: E731
    out = lambda column: columns[column] + wide  # noqa: E731
    block(0, "A", "iPhone 14 Plus", "with both sensors", "C", "#eef3ff")
    block(1, "A", "Lightning adapter", "in the foam saddle")
    if not one:
        block(2, "A", "Mixer", "R8 and R9")
    box_row = "B" if (one or not small) else ""
    block(3, "A", b.title.split(" + ")[0], "audio box", box_row, "#eef7ef")
    block(4, "A", "Laptop", "", "C", "#f3f5f8")
    path_c = b.piezo_path == "C"
    if path_c:
        block(1, "B", "Path C board", "not recommended")
        block(1, "C", "Sensor hub", "fuse, resistors")
    else:
        block(1, "B", "Sensor hub", "fuse, resistors, clamps", "C")
    if b.sound_card:
        block(3, "B", "USB sound card", "onsets only")
    block(2, "C", "ESP32-S3", "motion" + (" and piezo" if path_c else ""))
    block(1, "D", "Button pod", "SYNC, MARK, light")
    block(2, "D", "Sync board", "SYNC OUT")
    grey, black = "#7d8696", MUTED
    wire(
        [(out(0), mid("A")), (columns[1], mid("A"))], grey, "Lightning", (out(0) + 45, mid("A") - 8)
    )
    if one:
        wire(
            [(out(1), mid("A", -9)), (columns[3], mid("A", -9))],
            grey,
            "left: input 1",
            (700, mid("A") - 16),
        )
        wire(
            [(out(1), mid("A", 9)), (columns[3], mid("A", 9))],
            "#e4572e",
            "right: input 2",
            (700, mid("A") + 24),
        )
    else:
        wire(
            [(out(1), mid("A")), (columns[2], mid("A"))],
            grey,
            "phone lead",
            (out(1) + 45, mid("A") - 8),
        )
        wire(
            [(out(2), mid("A")), (columns[3], mid("A"))],
            WIRE_INK["green"],
            "white input" if small else "input 1",
            (out(2) + 45, mid("A") - 8),
        )
    wire(
        [(out(0), mid("B")), (columns[1], mid("B"))],
        WIRE_INK["red"],
        "piezo",
        (out(0) + 45, mid("B") - 8),
    )
    wire(
        [(out(0), mid("C")), (columns[1], mid("C"))],
        WIRE_INK["blue"],
        "motion",
        (out(0) + 45, mid("C") - 8),
    )
    wire(
        [(out(1), mid("C")), (columns[2], mid("C"))],
        WIRE_INK["blue"],
        "6 wires",
        (out(1) + 45, mid("C") - 8),
    )
    if path_c:
        wire(
            [(out(1), mid("B")), (columns[2] + 50, mid("B")), (columns[2] + 50, rows["C"])],
            WIRE_INK["yellow"],
            "3 wires",
            (out(1) + 45, mid("B") - 8),
        )
    else:
        name = "pink jack" if b.sound_card else "input 3, INST" if one else "input 2, INST"
        wire(
            [(out(1), mid("B")), (columns[3], mid("B"))],
            WIRE_INK["red"],
            f"piezo lead: {name}",
            (columns[2] + wide / 2, mid("B") - 8),
        )
    wire(
        [(out(1), mid("D")), (columns[2], mid("D"))],
        WIRE_INK["yellow"],
        "pod lead",
        (out(1) + 45, mid("D") - 8),
    )
    wire(
        [(columns[2] + 75, rows["C"] + high), (columns[2] + 75, rows["D"])],
        WIRE_INK["yellow"],
        "6 wires",
        (columns[2] + 104, rows["D"] - 20),
    )
    ink, lane = WIRE_INK["purple"], out(2) + 26
    if one or small:
        target = mid("B", 22) if one else mid("A", 24)
        wire(
            [(out(2), mid("D")), (lane, mid("D")), (lane, target), (columns[3], target)],
            ink,
            "sync lead: " + ("input 4" if one else "red input"),
            (lane + 78, mid("D") - 8),
        )
    else:
        wire(
            [
                (out(2), mid("D")),
                (lane, mid("D")),
                (lane, rows["A"] + high + 24),
                (columns[2] + 75, rows["A"] + high + 24),
                (columns[2] + 75, rows["A"] + high),
            ],
            ink,
            "sync lead: SYNC on the mixer",
            (lane + 95, mid("D") - 8),
        )
    wire([(out(3), mid("A")), (columns[4], mid("A"))], black, "USB", (out(3) + 45, mid("A") - 8), 4)
    if b.sound_card:
        wire(
            [(out(3), mid("B")), (columns[4], mid("B"))],
            black,
            "USB",
            (out(3) + 45, mid("B") - 8),
            4,
        )
    wire(
        [(out(2), mid("C")), (columns[4], mid("C"))],
        black,
        "USB, always last",
        (out(3) + 20, mid("C") - 8),
        4,
    )
    return rows["D"] + high + 30


# --------------------------------------------------------------------------- #
# The whole rig
# --------------------------------------------------------------------------- #

PRINT_ON_PAGE = {
    "phone_cradle": "Phone cradle",
    "cradle_arm": "Arm",
    "electronics_base": "Electronics base",
    "button_pod": "Button pod",
    "mixer_tray": "Mixer tray",
    "card_tray": "Card tray",
}


def moved(solids: Iterable[Solid], x: float, z: float) -> tuple[Solid, ...]:
    """The same print somewhere else on the desk."""
    if not x and not z:
        return tuple(solids)
    shift = lambda r: (r[0] + x, r[1] + x, r[2] + z, r[3] + z)  # noqa: E731
    return tuple(
        Solid(s.y0, s.y1, shift(s.bottom), shift(s.top), tuple({**h, "x": h["x"] + x, "z": h["z"] + z} for h in s.holes),
              (s.round[0] + x, s.round[1] + z, s.round[2]) if s.round else None)
        for s in solids
    )  # fmt: skip


def rig_prints(build: config.Build, rig: dict) -> dict[str, tuple[Solid, ...]]:
    """Every print of a build, where it stands."""
    found = {}
    for key in build.prints:
        if key in ("hatch_button", "sensor_jig", "sensor_hatch"):
            continue
        shape = f"esp32_tray:{config.DEFAULT_ESP32_BOARD.value}" if key == "esp32_tray" else key
        away = rig["pod"] if key == "button_pod" else (0, 0)
        found[key] = moved(print_solids(shape), *away)
    return found


BOX_FILL = {
    "umc202hd": "#d3d7e0", "umc404hd": "#d3d7e0", "uca222": "#dd9197", "control_board": BOARD_FILL, "pod_board": BOARD_FILL, "mixer_board": BOARD_FILL, "pathc_circuit": BOARD_FILL,
    "sensor_hub": BREAD, "esp32": "#cfd8cd", "soundcard": "#dfe3ec", "breadboard": BREAD, "foam": "#e3e6ee", "adapter_rest": "#e3e6ee", "cloth": "#cdeaf3",
}  # fmt: skip
CABLE_INK = {
    "phone_lead": "#7d8696",
    "wires_audio": "#7d8696",
    "sync_lead": WIRE_INK["purple"],
    "piezo_lead": WIRE_INK["red"],
    "pod_lead": WIRE_INK["yellow"],
    "usb_cable": "#4a5262",
    "usb_audio": "#4a5262",
    "lightning_adapter": "#aab1bf",
}


def _cable_ink(cable: dict) -> str:
    if cable["name"].startswith(("PHONE_MIX", "MIX_GND")):
        return WIRE_INK["green"]
    if cable["name"].startswith("SYNC"):
        return WIRE_INK["purple"]
    if cable["name"].startswith(("PIEZO", "MIC")):
        return WIRE_INK["red"]
    if cable["from"].startswith("pod."):
        return WIRE_INK["yellow"]
    return CABLE_INK.get(cable["part"], "#7d8696")


def rig_layout_sheet(name: str) -> str:
    """A rig from above and from the front, with the place of everything on the desk."""
    rig = shapes()["rigs"][name]
    cradled = name not in ("foam", "desk")
    build = (
        config.BUILDS[config.BuildName(name)] if cradled else config.BUILDS[config.DEFAULT_BUILD]
    )
    number = BUILD_KEYS.index(config.BuildName(name)) + 1 if cradled else 1
    title = (
        f"Layout of build {number}: {build.title}"
        if cradled
        else {
            "foam": "Layout of the foam rig (Mode 1)",
            "desk": "Layout on the bare desk (comparison only)",
        }[name]
    )
    boxes = rig["boxes"]
    solids = rig_prints(build, rig) if cradled else {}
    skip = {
        "laptop",
        "cradle_shell",
        "cradle_arm",
        "electronics_base",
        "hub_tray",
        "esp32_tray",
        "path_c_tray",
        "button_pod",
        "mixer_tray",
        "card_tray",
        "card_holder",
        "cradle_bumpers",
        "cradle_pads",
        "cradle_hatch",
        "sensor_connector",
        "lightning_adapter",
        "mems",
        "piezo",
        "mount_tape",
        "phone",
    }
    shown = {k: b for k, b in boxes.items() if k not in skip}
    spans = [bounds(q) for q in solids.values()]
    for part in (
        "umc202hd",
        "umc404hd",
    ):  # the case, without the knobs in front and the sockets behind
        if part in shown:
            b = list(shown[part])
            b[5] = round(b[5] - config.PANEL_OUT_MM["knob"], 2)
            b[4] = round(b[5] - config.AUDIO_BOXES[part].body_deep_mm, 2)
            shown[part] = b
    reach = [
        q
        for c in rig["cables"]
        if c["radius"] > 0.8 and not c["name"].startswith("USB")
        for q in c["points"]
    ]
    x0 = min(
        [b[0] for b in shown.values()] + [q[0] - 2 for q in reach] + [b[0] for b in spans] + [-42]
    )
    x1 = max(
        [b[1] for b in shown.values()] + [q[0] + 2 for q in reach] + [b[1] for b in spans] + [48]
    )
    z0 = min(
        [b[4] for b in shown.values()] + [q[2] + 28 for q in reach] + [b[4] for b in spans] + [-90]
    )
    z1 = max(
        [b[5] for b in shown.values()] + [q[2] + 2 for q in reach] + [b[5] for b in spans] + [90]
    )
    k = min(2.25, 1080 / (x1 - x0))
    left, top = 170.0, 120.0
    s = Draft(
        title,
        "To scale, in millimetres, from above. The laptop stands behind.",
        int(left + (x1 - x0) * k + 420),
        100,
    )
    v = Placed(s, left, top + 20, k, x0, z0 - 34)
    v.box(x0 - 6, z0 - 34, x1 + 6, z1 + 8, "#fafbfd", "#dfe3ea", 1)
    for cable in rig["cables"]:
        if cable["name"].startswith("USB"):
            _cable(v, cable, z0 - 34)
    for part in ("foam", "cloth", "adapter_rest", "breadboard"):
        if part in shown:
            b = shown[part]
            v.box(b[0], b[4], b[1], b[5], BOX_FILL[part], width=1.1, r=1.5)
    for key, q in solids.items():
        if key == "sensor_hatch":
            continue
        draw_plan(v, q, ABOVE)
        draw_circles(v, q, ABOVE)
    for part, b in shown.items():
        if part in ("foam", "cloth", "adapter_rest", "breadboard"):
            continue
        u0, u1, w0, w1 = b[0], b[1], b[4], b[5]
        v.box(u0, w0, u1, w1, BOX_FILL.get(part, "#e6e9ef"), width=1.1, r=0.8)
    face_up = cradled

    def turn(x: float, y_: float) -> Point:
        """A place on the phone, on the desk. On the foam it lies on its face, its top towards you."""
        z = y_ - config.PHONE.length_mm / 2
        return config.PHONE.width_mm / 2 - x, z if face_up else -z

    v.poly([turn(a, b) for a, b in geometry.BODY], "#e9eefb", INK, 1.5)
    m, p = config.PLACEMENT_A.mems, config.PLACEMENT_A.piezo
    dash = "4 3" if face_up else ""
    a, c = turn(m.x_min_mm, m.y_min_mm), turn(m.x_max_mm, m.y_max_mm)
    v.box(a[0], a[1], c[0], c[1], "none" if face_up else "#cfe3d4", INK, 1, dash=dash)
    v.disc(
        *turn(p.x_mm, p.y_mm),
        p.diameter_mm / 2,
        "none" if face_up else "#d9b44a",
        INK,
        1,
        dash=dash,
    )
    for one in rig["plugs"]:
        part, b = one[0], one[1:]
        if part in (
            "usb_audio",
            "usb_cable",
            "trs_plug",
            "phone_lead",
            "sync_lead",
            "jack_plugs",
            "rca_plugs",
        ):
            v.box(
                b[0],
                b[4],
                b[1],
                b[5],
                "#8d93a1" if part != "trs_plug" else GREENISH,
                width=0.8,
                r=0.6,
            )
    for cable in rig["cables"]:
        if not cable["name"].startswith("USB"):
            _cable(v, cable, z0 - 34)
    names = [
        (
            "phone",
            (0.0, -30.0 if cradled else 30.0),
            "iPhone",
            "screen up" if cradled else "screen down",
        )
    ]
    for text in names:
        px, py = v.at(*text[1])
        s.put(px, py, text[2], size=14, bold=True)
        s.put(px, py + 16, text[3], size=11, ink=MUTED)
    for part, text in (
        ("umc202hd", "UMC202HD"),
        ("umc404hd", "UMC404HD"),
        ("uca222", "UCA222"),
        ("soundcard", "Sound card"),
        ("breadboard", "Breadboard"),
        ("foam", "Foam, 25 thick"),
        ("adapter_rest", "Foam offcut"),
        ("control_board", "Sync board"),
        ("sensor_hub", "Hub"),
        ("esp32", "ESP32-S3"),
        ("mixer_board", "Mixer"),
        ("pod_board", "Buttons"),
    ):
        if part in shown:
            b = shown[part]
            px, py = v.at((b[0] + b[1]) / 2, (b[4] + b[5]) / 2)
            wide = (b[1] - b[0]) * k
            if part in ("foam", "breadboard"):  # clear of what lies on them
                py = v.at(0, b[5])[1] - 9
            if part == "adapter_rest":
                s.put(v.at(b[0], 0)[0] - 6, py + 4, text, size=11, bold=True, anchor="end")
                continue
            s.put(
                px,
                py + 4,
                text,
                size=11 if wide < 90 else 13,
                bold=True,
                turn=wide < 6.4 * len(text),
            )
    # Where to put things: the edges of everything that stands on the desk.
    stands: dict[str, tuple[float, float, float, float]] = {}
    for key, q in solids.items():
        if key in PRINT_ON_PAGE and key != "cradle_arm":
            b = bounds(q)
            stands[PRINT_ON_PAGE[key]] = (b[0], b[1], b[4], b[5])
    for part, text in (
        ("umc202hd", "UMC202HD"),
        ("umc404hd", "UMC404HD"),
        ("uca222", "UCA222"),
        ("foam", "Foam"),
        ("breadboard", "Breadboard"),
        ("adapter_rest", "Foam offcut"),
    ) + (
        (
            ("sensor_hub", "Sensor hub"),
            ("control_board", "Sync board"),
            ("mixer_board", "Mixer"),
            ("pod_board", "Button board"),
        )
        if not cradled
        else ()
    ):
        if part in shown:
            b = shown[part]
            stands[text] = (b[0], b[1], b[4], b[5])
    if name == "desk":
        stands = {
            "Phone": (
                -config.PHONE.width_mm / 2,
                config.PHONE.width_mm / 2,
                -config.PHONE.length_mm / 2,
                config.PHONE.length_mm / 2,
            ),
            **stands,
        }
    first = "Phone cradle" if cradled else "Foam" if name == "foam" else "Phone"
    home = stands[first]
    if cradled:  # the wall, not the rail and the lip
        c = config.CRADLE.bay_outside_mm
        home = (-c[1] / 2, c[1] / 2, -c[0] / 2, c[0] / 2)
        stands[first] = home
    zero = (home[0], home[3])
    ruler_below(
        v,
        sorted({e for b in stands.values() for e in b[:2]}),
        zero[0],
        z1 + 8,
        v.at(0, z1 + 8)[1] + 46,
    )
    ruler_left(v, sorted({e for b in stands.values() for e in b[2:]}), zero[1], x0 - 6, left - 48)
    x = v.at(x1 + 6, 0)[0] + 40
    s.put(x, 140, "Where it stands", size=14, anchor="start", bold=True)
    s.put(
        x,
        157,
        f"From the left and the front of the {first.lower()}'s " + ("wall" if cradled else "edge"),
        size=11,
        anchor="start",
        ink=MUTED,
    )
    rows = []
    for text, b in stands.items():
        if text == first:
            continue
        across = (
            f"{mm(zero[0] - b[1], 0)} to its left"
            if b[1] <= zero[0]
            else f"{mm(b[0] - home[1], 0)} to its right"
            if b[0] >= home[1]
            else "in front of it"
            if b[2] >= zero[1]
            else "behind it"
            if b[3] <= home[2]
            else "under it"
        )
        front = b[3] - zero[1]
        rows.append(
            (
                text,
                across,
                "level with it"
                if abs(front) < 0.6
                else f"{mm(abs(front), 0)} {'in front' if front > 0 else 'behind'}",
            )
        )
    y = table(s, x, 180, (("", 120), ("Gap", 120), ("Its front edge", 120)), rows) + 14
    notes = {
        "foam": [
            "The phone lies screen down on a clean cloth, over open-cell foam 20 to 30 thick.",
            "The hub and the sync board stand free on the desk, and the ESP32-S3 on the breadboard.",
        ],
        "desk": [
            "Do not record like this: the desk chatters and damps the phone. It is here for comparison only."
        ],
    }.get(
        name,
        [
            f"Nothing may touch the cradle but its own arm: keep the {mm(config.CRADLE.cradle_gap_mm)} gap to the base.",
            "Dashed on the phone: the sensors, underneath.",
            "The boxes may stand elsewhere if the leads reach. Keep the piezo lead 20 away from the buttons.",
        ],
    )
    for text in notes:
        y = paragraph(s, x, y, text, 340) + 5
    y += 8
    s.put(x, y, "Cables", size=14, anchor="start", bold=True)
    y += 20
    seen = {}
    for cable in rig["cables"]:
        kind = {
            "phone_lead": "phone lead",
            "piezo_lead": "piezo lead",
            "pod_lead": "pod lead",
            "usb_cable": "USB",
            "usb_audio": "USB",
            "sync_lead": "sync lead",
            "lightning_adapter": "Lightning adapter",
        }.get(cable["part"])
        if cable["name"].startswith(("PHONE_MIX", "MIX_GND")):
            kind = "mixer lead"
        elif cable["name"].startswith("PHONE_"):
            kind = "phone lead"
        elif cable["name"].startswith("SYNC") and cable["radius"] > 0.8:
            kind = "sync lead"
        if kind and cable["radius"] > 0.8:
            seen.setdefault(kind, _cable_ink(cable))
    for text, ink in seen.items():
        s.line([(x, y - 4), (x + 34, y - 4)], ink, 4)
        s.put(x + 44, y, text, size=12, anchor="start", halo=0)
        y += 19
    low = v.at(0, z1 + 8)[1] + 110
    s.put(left, low, "From the front", size=14, anchor="start", bold=True)
    high = max([b[3] for b in shown.values()] + [b[3] for b in spans] + [40.0])
    f = Placed(s, left, low + 18, k, x0, -high)
    order = []
    for q in solids.values():
        order.append((bounds(q)[5], "print", q))
    for part, b in shown.items():
        order.append((b[5], part, b))
    if not cradled or True:
        ph = boxes["phone"]
        order.append((ph[5], "phone", ph))
    for _, kind, what in sorted(order, key=lambda o: o[0]):
        if kind == "print":
            draw_side(f, what, FROM_Z)
        else:
            f.box(
                what[0],
                -what[3],
                what[1],
                -what[2],
                "#e9eefb" if kind == "phone" else BOX_FILL.get(kind, "#e6e9ef"),
                width=1.1,
                r=0.8,
            )
    f.path([(x0 - 6, 0), (x1 + 6, 0)], INK, 1.6)
    levels = {0.0, round(boxes["phone"][3], 1)} | {
        round(b[3], 1) for p, b in shown.items() if p in ("umc202hd", "umc404hd", "uca222")
    }
    ruler_left(f, sorted(-e for e in levels), 0, x0 - 6, left - 48)
    end = max(f.at(0, 0)[1] + 40, y)
    scale_bar(s, left, end, k, 100)
    s.height = int(end + 42)
    return s.svg()


def _cable(v: Placed, cable: dict, far: float) -> None:
    """A cable from above. Behind *far* it runs on to the laptop and is left out."""
    if not cable["points"]:
        return
    points: list[Point] = []
    for a, b in zip(cable["points"], cable["points"][1:], strict=False):
        if a[2] >= far:
            points.append((a[0], a[2]))
        if (a[2] - far) * (b[2] - far) < 0:
            t = (far - a[2]) / (b[2] - a[2])
            points.append((a[0] + (b[0] - a[0]) * t, far))
    if cable["points"][-1][2] >= far:
        points.append((cable["points"][-1][0], cable["points"][-1][2]))
    if len(points) > 1:
        wide = max(2 * cable["radius"] * v.k, 1.6)
        v.path(points, "#ffffff", wide + 1.6)
        v.path(points, _cable_ink(cable), wide)


def phone_profile() -> list[Point]:
    """The phone cut across: across and up from its middle, screen up."""
    half = [(config.PHONE.width_mm / 2 - a, d) for a, d in geometry.WALL if d >= 0]
    side = half + [(0.0, config.PHONE.depth_mm / 2)]
    upper = [*side, *[(-u, d) for u, d in reversed(half)]]
    return [*upper, *[(u, -d) for u, d in reversed(upper)]]


def cradle_section_sheet() -> str:
    """The phone in its cradle, cut open three times."""
    c, phone = config.CRADLE, config.PHONE
    glass = c.foot_mm + c.floor_mm + c.cavity_depth_mm
    middle = glass + phone.depth_mm / 2
    s = Draft(
        "The phone in its cradle, cut open",
        "To scale, in millimetres. The phone as it is first laid in; in its foam it settles 0.75 to 1.5 lower.",
        1500,
        100,
    )
    foam = '<defs><pattern id="foam" width="9" height="9" patternUnits="userSpaceOnUse"><rect width="9" height="9" fill="#e6e9f0"/><circle cx="2" cy="3" r="1.1" fill="#b6bdca"/><circle cx="6.5" cy="7" r="0.9" fill="#b6bdca"/></pattern></defs>'
    k, y = 11.0, 150.0
    pieces = [*print_solids("phone_cradle"), *print_solids("sensor_hatch")]
    x0, x1 = -57.0, 50.0
    s.put(
        120, y - 26, "Across, through both sensors", size=15, anchor="start", bold=True, ink=CUT_INK
    )
    s.put(
        120,
        y - 9,
        "Seen from the Lightning end. The slot for the sensor wires is on the left",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 120, y + 6, k, x0, -30)
    z = geometry.to_scene(0, config.PLACEMENT_A.piezo.y_mm)[1]
    draw_side(v, pieces, FROM_Z, -(z - 0.4))
    s.shapes.insert(0, foam)
    v.poly([(u, -(middle + d)) for u, d in phone_profile()], "#e9eefb", INK, 1.5)
    px, py = v.at(0, -middle)
    s.put(px, py + 5, "iPhone, screen up", size=13, bold=True)
    m, p, b = config.PLACEMENT_A.mems, config.PLACEMENT_A.piezo, config.BREAKOUT
    left_, right_ = geometry.to_scene(m.x_max_mm, 0)[0], geometry.to_scene(m.x_min_mm, 0)[0]
    tape = config.MOUNT_LAYER_MM
    v.box(left_, -(glass - tape), right_, -(glass - tape - 1.6), "#9cc7a5", width=1)
    v.box(
        left_ + 5,
        -(glass - tape - 1.6),
        right_ - 5,
        -(glass - tape - b.height_mm),
        "#d5e6d9",
        width=0.9,
    )
    pz = geometry.to_scene(p.x_mm, 0)[0]
    disc = config.PIEZO_DISCS[0]
    v.box(
        pz - p.diameter_mm / 2,
        -(glass - tape),
        pz + p.diameter_mm / 2,
        -(glass - tape - disc.plate_mm[1]),
        "#d9b44a",
        width=0.8,
    )
    v.box(
        pz - disc.ceramic_mm / 2,
        -(glass - tape - disc.plate_mm[1]),
        pz + disc.ceramic_mm / 2,
        -(glass - tape - disc.total_mm),
        "#f4f1e8",
        width=0.8,
    )
    s.tag(
        v.at((left_ + right_) / 2, -(glass - tape - 3)),
        (v.at(-34, 0)[0], v.at(0, -9.6)[1]),
        "Accelerometer",
        f"{mm(b.height_mm)} deep",
        left=False,
    )
    s.tag(
        v.at(pz + 6, -(glass - tape - 0.4)),
        (v.at(14, 0)[0], v.at(0, -12.4)[1]),
        "Piezo disc",
        f"{mm(disc.total_mm)} thick",
    )
    low = glass - tape - b.height_mm
    s.down(
        v.at(0, -low)[1],
        v.at(0, -(c.foot_mm + c.floor_mm))[1],
        v.at(0.8, 0)[0],
        mm(low - c.foot_mm - c.floor_mm, 1),
        name="free",
    )
    ruler_left(
        v,
        [
            -e
            for e in (
                0,
                c.foot_mm,
                c.foot_mm + c.floor_mm,
                glass,
                c.height_mm,
                glass + phone.depth_mm,
            )
        ],
        0,
        x0,
        74,
    )
    v.path([(x0, 0), (x1, 0)], INK, 1.6)
    ruler_below(
        v,
        [
            -55.03,
            -47.03,
            -44.03,
            left_,
            right_,
            pz - p.diameter_mm / 2,
            pz + p.diameter_mm / 2,
            44.03,
            47.03,
        ],
        -47.03,
        0,
        v.at(0, 0)[1] + 46,
    )
    s.put(v.at(x1, 0)[0] + 20, y + 40, "Heights are above the desk.", size=12, anchor="start")
    s.put(v.at(x1, 0)[0] + 20, y + 58, "Across: from the wall's outside.", size=12, anchor="start")
    y = v.at(0, 0)[1] + 150
    k = 7.0
    s.put(
        120,
        y - 26,
        "Along, through pads 1, 2 and 5",
        size=15,
        anchor="start",
        bold=True,
        ink=CUT_INK,
    )
    s.put(
        120,
        y - 9,
        "Seen from the volume side, the top of the phone on the left",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    v = Placed(s, 120, y + 6, k, -92, -30)
    at = geometry.to_scene(69, 0)[0]
    draw_side(v, pieces, FROM_MINUS_X, at + 0.2)
    half = phone.length_mm / 2
    edge = [(half - a, d) for a, d in geometry.WALL if d >= 0] + [(0.0, phone.depth_mm / 2)]
    upper = [*edge, *[(-u, d) for u, d in reversed(edge)]]
    v.poly(
        [(u, -(middle + d)) for u, d in [*upper, *[(u, -d) for u, d in reversed(upper)]]],
        "#e9eefb",
        INK,
        1.5,
    )
    px, py = v.at(0, -middle)
    s.put(px, py + 5, "iPhone", size=13, bold=True)
    for i in (0, 1, 4):
        pad = c.pads[i]
        v.box(
            pad.y_min_mm - half,
            -glass,
            pad.y_max_mm - half,
            -(c.foot_mm + c.floor_mm),
            "url(#foam)",
            INK,
            1,
        )
        px, py = v.at((pad.y_min_mm + pad.y_max_mm) / 2 - half, -13)
        s.put(px, py + 4, f"pad {i + 1}", size=12, bold=True)
    for sign in (-1, 1):
        u = sign * half
        v.box(
            u,
            -(glass + c.bumper_centre_mm + c.bumper_height_mm / 2),
            u + sign * c.wall_gap_mm,
            -(glass + c.bumper_centre_mm - c.bumper_height_mm / 2),
            "url(#foam)",
            INK,
            1,
        )
    v.path([(-92, 0), (106, 0)], INK, 1.6)
    ruler_left(
        v,
        [
            -e
            for e in (
                0,
                c.foot_mm,
                c.foot_mm + c.floor_mm,
                glass,
                c.height_mm,
                glass + phone.depth_mm,
            )
        ],
        0,
        -92,
        74,
    )
    y = v.at(0, 0)[1] + 110
    s.put(
        120,
        y - 26,
        "Along the middle: the Lightning end and the arm",
        size=15,
        anchor="start",
        bold=True,
        ink=CUT_INK,
    )
    s.put(
        120,
        y - 9,
        "The adapter as set by hand, 4 short of full stretch, with the phone settled in its foam",
        size=12,
        anchor="start",
        ink=MUTED,
    )
    k = 7.6
    v = Placed(s, 120, y + 6, k, 44, -32)
    arm = print_solids("cradle_arm")
    near = [q for q in [*pieces, *arm] if max(q.bottom[3], q.top[3]) > 45]
    first_shape = len(s.shapes)
    draw_side(v, near, FROM_MINUS_X, 0.4)
    port = c.port_height_mm
    v.poly(
        [
            (max(u, 44), -(port + d))
            for u, d in [
                *edge,
                (44, phone.depth_mm / 2),
                (44, -phone.depth_mm / 2),
                *[(u, -d) for u, d in reversed(edge)],
            ]
        ],
        "#e9eefb",
        INK,
        1.5,
    )
    px, py = v.at(60, -port)
    s.put(px, py + 5, "iPhone", size=13, bold=True)
    a = config.ADAPTER
    body0, body1 = a.body_span_mm()
    v.box(
        half,
        -(port + a.housing_thick_mm / 2),
        half + a.housing_mm,
        -(port - a.housing_thick_mm / 2),
        "#f3f4f7",
        width=1.1,
    )
    v.box(
        half + a.housing_mm,
        -(port + 1.75),
        half + a.housing_mm + a.phone_sleeve_mm,
        -(port - 1.75),
        "#e6e8ee",
        width=0.9,
    )
    start, stop = half + a.housing_mm + a.phone_sleeve_mm, half + body0 - a.socket_sleeve_mm
    cable = next(
        q
        for q in shapes()["rigs"][config.DEFAULT_BUILD.value]["cables"]
        if q["name"] == "AUDIO_OUT"
    )
    drop = port - min(q[1] for q in cable["points"])
    bow = [
        (start + (stop - start) * t, -(port - drop * (1 - math.cos(2 * math.pi * t)) / 2))
        for t in np.linspace(0, 1, 40)
    ]
    v.path(bow, INK, a.cable_diameter_mm * k + 1.6)
    v.path(bow, "#f3f4f7", a.cable_diameter_mm * k)
    v.box(stop, -(port + 1.75), half + body0, -(port - 1.75), "#e6e8ee", width=0.9)
    v.box(
        half + body0,
        -(port + a.body_diameter_mm / 2),
        half + body1,
        -(port - a.body_diameter_mm / 2),
        "#f3f4f7",
        width=1.1,
    )
    saddle = shapes()["extras"]["cradle_arm"]["adapter_saddle"][0]
    v.box(saddle[4], -saddle[3], saddle[5], -saddle[2], "url(#foam)", INK, 1)
    foot = shapes()["extras"]["cradle_arm"]["arm_foot"][0]
    v.box(foot[4], -foot[3], foot[5], 0, "url(#foam)", INK, 1)
    plug = config.AUDIO_PLUGS["mini"]
    u = half + body1
    for piece in plug.pieces[plug.inside :]:
        w = piece.across_mm[0] / 2
        v.box(u, -(port + w), u + piece.long_mm, -(port - w), PLUG_FILLS[piece.name], width=0.9)
        u += piece.long_mm
    x_cut, y_cut = v.at(44, -32)
    s.shapes.insert(
        first_shape,
        f'<clipPath id="arm"><rect x="{x_cut:.1f}" y="{y_cut:.1f}" width="1400" height="{34 * k:.1f}"/></clipPath><g clip-path="url(#arm)">',
    )
    s.shapes.append("</g>")
    v.path([(44, 0), (212, 0)], INK, 1.6)
    ruler_left(v, [-e for e in (0, c.foot_mm, c.foot_mm + c.floor_mm, round(port, 2))], 0, 44, 74)
    ruler_below(
        v,
        [
            half,
            half + a.housing_mm,
            start,
            stop,
            half + body0,
            half + body1,
            u,
            half + c.arm_clamp_mm,
            half + c.arm_clamp_mm + 5.6,
        ],
        half,
        0,
        v.at(0, 0)[1] + 46,
    )
    for text, at_, to in (
        ("Foam saddle", (saddle[5] - 2, -(saddle[2] + 2)), (152, -9)),
        ("Bendy cable, bowed", ((start + stop) / 2, -(port - drop)), (108, -30)),
        ("Tie for the audio lead", (half + c.arm_clamp_mm, -12), (196, -22)),
        ("Plug of the phone lead", (half + body1 + 14, -(port + 3)), (166, -30.5)),
        ("Foam foot", (foot[4] + 3, -3), (178, 3.2)),
    ):
        s.tag(v.at(*at_), v.at(*to), text)
    end = v.at(0, 0)[1] + 110
    scale_bar(s, 120, end, k, 50)
    s.height = int(end + 42)
    return s.svg()


# --------------------------------------------------------------------------- #
# True size: A4 sheets to print at 100 %
# --------------------------------------------------------------------------- #


def _a4(title: str, wide: bool = False) -> Draft:
    s = Draft(title, "", 297 if wide else 210, 210 if wide else 297)
    return s


def _a4_svg(s: Draft, title: str, text: str) -> str:
    """A page of A4 on which one unit is one millimetre."""
    w, h = s.width, s.height
    bar = "".join(
        f'<rect x="{12 + i * 10}" y="{h - 13}" width="10" height="2.4" fill="{INK if i % 2 == 0 else "#ffffff"}" stroke="{INK}" stroke-width="0.2"/>'
        for i in range(5)
    )
    words = (
        f'<text x="12" y="14" font-size="5" font-weight="700" fill="{INK}">{title}</text><text x="12" y="19.5" font-size="3" fill="{MUTED}">{text}</text>'
        f'<text x="65" y="{h - 10.9}" font-size="3" fill="{INK}">This bar is 50 mm. If it is not, print again at 100 %, without “fit to page”.</text>'
    )
    return "\n".join([
        f'<svg shape-rendering="geometricPrecision" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}mm" height="{h}mm" font-family="{FONTS}">',
        f"<title>{title}</title>", "<!-- Generated by scripts/export_site_data.py. Do not edit by hand. -->",
        f'<rect width="{w}" height="{h}" fill="#ffffff"/>', *s.shapes, *s.labels, bar, words, "</svg>", "",
    ])  # fmt: skip


def _tiny(
    s: Draft,
    x: float,
    y: float,
    text: str,
    size: float = 3,
    *,
    anchor: str = "middle",
    bold: bool = False,
    ink: str = INK,
    turn: bool = False,
) -> None:
    s.labels.append(f'<text x="{x:.2f}" y="{y:.2f}" font-size="{size:g}" fill="{ink}" text-anchor="{anchor}"{' font-weight="700"' if bold else ""}'
                    f"{f' transform="rotate(-90 {x:.2f} {y:.2f})"' if turn else ''}>{text}</text>")  # fmt: skip


def true_foam() -> str:
    """Every foam piece as a template."""
    s = _a4("")
    x, y, high = 14.0, 32.0, 0.0
    for name, many, loop, tall, _ in foam_pieces():
        for n in range(many):
            pts = [(-a, b) for a, b in loop] if name.startswith("Corner") and n >= 2 else loop
            us, vs = [p[0] for p in pts], [p[1] for p in pts]
            wide, long = max(us) - min(us), max(vs) - min(vs)
            if x + max(wide, 24) > 200:
                x, y, high = 14.0, y + high + 16, 0.0
            v = Placed(s, x, y, 1, min(us), min(vs))
            v.poly(pts, "#eef0f4", INK, 0.25)
            _tiny(s, x, y - 1.6, f"{name}, {mm(tall, 1)} tall", 2.6, anchor="start", bold=True)
            _tiny(
                s,
                x,
                y + long + 3.6,
                f"{mm(wide, 1)} × {mm(long, 1)}",
                2.4,
                anchor="start",
                ink=MUTED,
            )
            x, high = x + max(wide, 26) + 8, max(high, long)
    return _a4_svg(
        s,
        "Foam pieces, true size",
        "Cut the paper out, pin it to the foam and cut along it. Two corner bumpers are the mirror image of the other two.",
    )


def true_boards() -> str:
    """The perfboards as templates, from the side of the parts."""
    s = _a4("")
    spots = {
        "pod": (16, 34),
        "sync": (84, 34),
        "hub": (138, 34),
        "path_c": (16, 88),
        "mixer": (16, 134),
    }
    for key, (x, y) in spots.items():
        board = config.BOARD_LAYOUTS[key]
        wide, long = board.size_mm
        v = Placed(s, x + wide / 2, y + long / 2, 1)
        v.box(-wide / 2, -long / 2, wide / 2, long / 2, "#ffffff", INK, 0.3)
        used = {h for p in board.parts for h in p.legs.values()} | set(board.wire_holes.values())
        for i, letter in enumerate(board.columns):
            for row in range(1, board.rows + 1):
                u = (i - (len(board.columns) - 1) / 2) * 2.54
                w = (row - (board.rows + 1) / 2) * 2.54
                on = f"{letter}{row}" in used
                v.disc(u, w, 0.5, INK if on else "#ffffff", INK if on else "#9aa3af", 0.12)
        for part in board.parts:
            x0, x1, z0, z1 = geometry.part_box(board, part)
            v.box(x0, z0, x1, z1, "none", DIM, 0.2)
            text = board_name(part.name)
            if part.part == "led":
                _tiny(s, *v.at((x0 + x1) / 2, z0 - 0.8), text, 2.0, bold=True)
                continue
            _tiny(
                s,
                *(lambda q: (q[0], q[1] + 0.7))(v.at((x0 + x1) / 2, (z0 + z1) / 2)),
                text,
                2.0,
                bold=True,
                turn=(x1 - x0) < 1.3 * len(text) and (z1 - z0) > (x1 - x0),
            )
        _tiny(
            s, x, y - 3.4, f"{board.title}: {mm(wide)} × {mm(long)}", 2.8, anchor="start", bold=True
        )
    return _a4_svg(
        s,
        "Boards, true size, side of the parts",
        "Lay the perfboard on it to check the size and the holes. Black: a leg or a wire goes in here. The hub is shown with every part of any build.",
    )


def true_placement() -> str:
    """The rear of the phone with both sensors, and the jig."""
    s = _a4("")
    v = Placed(s, 24, 34, 1)
    v.poly(geometry.BODY, "#fbfcfe", INK, 0.35)
    v.poly(geometry.PLATEAU, "#eef0f4", MUTED, 0.2)
    m, p = config.PLACEMENT_A.mems, config.PLACEMENT_A.piezo
    v.box(m.x_min_mm, m.y_min_mm, m.x_max_mm, m.y_max_mm, "#dcebdf", INK, 0.3)
    v.disc(p.x_mm, p.y_mm, p.diameter_mm / 2, "#f1dfa9", INK, 0.3)
    b = config.BREAKOUT
    for pad in b.pads:
        # The board lies along the phone, chip away from the glass, VIN row beside the piezo.
        x = (
            m.x_min_mm + (b.outline_mm[1] - pad.y_mm)
            if pad.y_mm > b.outline_mm[1] / 2
            else m.x_min_mm + (b.outline_mm[1] - pad.y_mm)
        )
        y = m.y_min_mm + pad.x_mm
        vin = next(q for q in b.pads if q.name == "VIN")
        if vin.y_mm < b.outline_mm[1] / 2:
            x = m.x_min_mm + pad.y_mm
        v.disc(x, y, 0.5, "#ffffff", INK, 0.15)
    t = config.PHONE.taptic_engine
    v.box(t.x_min_mm, t.y_min_mm, t.x_max_mm, t.y_max_mm, "none", CUT_INK, 0.25, dash="1.5 1")
    for (x, y), text in (
        ((54, 124.5), "accelerometer"),
        ((p.x_mm, p.y_mm + 1), "piezo"),
        ((39, 60), "rear glass, seen from behind"),
        ((39, 157.5), "Lightning port"),
    ):
        _tiny(s, *v.at(x, y), text, 3, bold=True)
    _tiny(
        s,
        *v.at((t.x_min_mm + t.x_max_mm) / 2, t.y_max_mm + 3),
        "Taptic Engine, ±2",
        2.4,
        ink=CUT_INK,
    )
    jig = print_solids("sensor_jig")
    look = Look((-1, 0, 0), (0, 0, -1))  # as it lies on the rear glass, seen from behind the phone
    bx = bounds(jig)
    j = Placed(s, 120, 60, 1, -bx[1], bx[4])
    for a, c in edges(jig, look):
        s.line([j.at(*a), j.at(*c)], INK, 0.3)
    _tiny(s, 120, 56, "The sensor jig, as it lies on the glass", 2.8, anchor="start", bold=True)
    _tiny(
        s,
        120,
        60 + (bx[5] - bx[4]) + 6,
        "Lay the print on it: every edge has to match.",
        2.6,
        anchor="start",
    )
    return _a4_svg(
        s,
        "Sensor placement and jig, true size",
        "Lay the phone face down on the outline to check it. Set the sensors with the jig, not with this sheet.",
    )


def true_cradle() -> str:
    """The floor of the cradle and of the base, to check prints against."""
    s = _a4("", wide=True)
    solids = print_solids("phone_cradle")
    b = bounds(solids)
    v = Placed(s, 14, 30, 1, b[4], -b[1])
    for a, c in edges(solids, ABOVE_TURNED):
        s.line([v.at(*a), v.at(*c)], INK, 0.3)
    for (u, w), r, _, _ in rounds(solids, ABOVE_TURNED):
        v.disc(u, w, r, "none", INK, 0.3)
    c = config.CRADLE
    for i, pad in enumerate(c.pads, start=1):
        x0, z0 = geometry.to_scene(pad.x_max_mm, pad.y_min_mm)
        x1, z1 = geometry.to_scene(pad.x_min_mm, pad.y_max_mm)
        v.box(z0, -x1, z1, -x0, "#eef0f4", DIM, 0.25, dash="1.5 1")
        _tiny(
            s,
            *(lambda q: (q[0], q[1] + 1))(v.at((z0 + z1) / 2, -(x0 + x1) / 2)),
            f"pad {i}",
            2.8,
            bold=True,
            ink=DIM,
        )
    _tiny(
        s,
        14,
        30 + (b[1] - b[0]) + 5,
        "Phone cradle from above, with its six foam pads (dashed)",
        3,
        anchor="start",
        bold=True,
    )
    x = 14 + (b[5] - b[4]) + 6
    button = c.hatch_button_mm
    q = Placed(s, x, 40, 1)
    q.box(0, 0, button[0], button[1], "#ffffff", INK, 0.3, r=button[1] / 2)
    q.disc(4, 4, 1.7, "none", INK, 0.3)
    _tiny(s, x, 38, "Hatch button × 2", 2.8, anchor="start", bold=True)
    hatch = print_solids("sensor_hatch")
    h = bounds(hatch)
    q = Placed(s, x, 62, 1, h[4], -h[1])
    for a, d in edges(hatch, ABOVE_TURNED):
        s.line([q.at(*a), q.at(*d)], INK, 0.3)
    _tiny(s, x, 60, "Sensor hatch", 2.8, anchor="start", bold=True)
    return _a4_svg(
        s,
        "Cradle, hatch and button, true size",
        "For checking prints, and for setting the pads: lay the sheet under the light or cut the pads out of it.",
    )


RIG_SHEETS = {
    **{f"rig-{key.value}": (lambda key=key: rig_layout_sheet(key.value)) for key in config.BUILDS},
    "rig-foam": lambda: rig_layout_sheet("foam"),
    "rig-desk": lambda: rig_layout_sheet("desk"),
    "rig-cradle-section": cradle_section_sheet,
}
CONNECT_SHEETS = {
    f"connect-{key.value}": (lambda key=key: connections_sheet(key)) for key in config.BUILDS
}
LEAD_SHEETS = {
    "leads-sensors": wires_sheet,
    **{f"leads-{key.value}": (lambda key=key: leads_sheet(key)) for key in config.BUILDS},
}
TRUE_SHEETS = {
    "true-size-foam": true_foam,
    "true-size-boards": true_boards,
    "true-size-placement": true_placement,
    "true-size-cradle": true_cradle,
}


# --------------------------------------------------------------------------- #
# The list of every drawing
# --------------------------------------------------------------------------- #

INDEX_PATH = config.PROJECT_ROOT / "hardware" / "reference" / "DRAWINGS.md"
INDEX_DATA_PATH = config.PROJECT_ROOT / "docs" / "data" / "drawings.json"


@dataclass(frozen=True)
class Listed:
    """A drawing in the list: its file, its name there, and where it belongs."""

    file: str
    title: str
    #: Keys of the builds that it is about. Empty: all of them.
    builds: tuple[str, ...] = ()
    #: The ESP32-S3 board that it is about, if one.
    board: str = ""
    #: "to scale", "no scale" for circuits, or "true size" for the A4 templates.
    scale: str = "to scale"


def _per_build(stem: str, title: str, scale: str = "to scale") -> list[Listed]:
    return [
        Listed(f"{stem}-{key.value}", f"{title}, build {i}", (key.value,), scale=scale)
        for i, key in enumerate(config.BUILDS, start=1)
    ]


def drawing_index() -> dict[str, list[Listed]]:
    """Every drawing by its group, in the order of the page's list."""
    of = lambda *names: tuple(name for name in names)  # noqa: E731
    one, two, three, four = (k.value for k in config.BUILDS)
    prints = []
    for key, spec in config.PRINTS.items():
        needs = tuple(k.value for k, b in config.BUILDS.items() if key in b.prints)
        needs = () if len(needs) == len(config.BUILDS) else needs
        if key == "esp32_tray":
            prints += [
                Listed(f"esp32-tray-{name.value}", f"ESP32 tray, {b.title}", board=name.value)
                for name, b in config.ESP32_BOARDS.items()
            ]
        else:
            prints.append(Listed(f"print-{key.replace('_', '-')}", spec.name, needs))
    return {
        "Whole rig": [
            *_per_build("connect", "Connections", "no scale"),
            *_per_build("rig", "Layout"),
            Listed("rig-cradle-section", "Cradle, cut open"),
            Listed("rig-foam", "Foam rig"),
            Listed("rig-desk", "Bare desk"),
        ],
        "Circuits": [
            Listed("path-a-mems-spi", "Accelerometer", scale="no scale"),
            Listed("audio-two-input", "UMC202HD", of(one), scale="no scale"),
            Listed("audio-small-box", "UCA222", of(two, three), scale="no scale"),
            Listed("audio-one-box", "UMC404HD", of(four), scale="no scale"),
            Listed("path-b-piezo-audio", "Piezo", of(three), scale="no scale"),
            Listed("path-c-piezo-adc", "Path C", of(two), scale="no scale"),
            Listed("buttons-and-sync", "Buttons", scale="no scale"),
        ],
        "Boards": [
            Listed("board-hub-breadboard", "Hub, breadboard"),
            Listed("board-hub-soldered", "Hub, soldered"),
            Listed("board-sync", "Sync board"),
            Listed("board-pod", "Button pod"),
            Listed("board-mixer-umc202hd", "Mixer, UMC202HD", of(one)),
            Listed("board-mixer-uca222", "Mixer, UCA222", of(two, three)),
            Listed("board-path-c", "Path C board", of(two)),
        ],
        "Leads and wires": [Listed("leads-sensors", "Sensors, single wires"), *_per_build("leads", "Leads")],
        "Prints": prints,
        "Sensors": [
            Listed("sensor-placement", "Sensor placement"),
            Listed("sensor-board", "Sensor board"),
            Listed("sensor-piezo", "Piezo disc"),
        ],
        "ESP32-S3": [Listed(f"esp32-{name.value}", b.title, board=name.value) for name, b in config.ESP32_BOARDS.items()],
        "Audio boxes": [
            Listed("umc202hd-front", "UMC202HD front", of(one)),
            Listed("umc202hd-rear", "UMC202HD rear", of(one)),
            Listed("umc202hd-sides", "UMC202HD sides", of(one)),
            Listed("umc404hd-front", "UMC404HD front", of(four)),
            Listed("umc404hd-rear", "UMC404HD rear", of(four)),
            Listed("umc404hd-sides", "UMC404HD sides", of(four)),
            Listed("uca222-top", "UCA222 top", of(two, three)),
            Listed("uca222-rear", "UCA222 rear", of(two, three)),
            Listed("uca222-front", "UCA222 front", of(two, three)),
            Listed("uca222-sides", "UCA222 sides", of(two, three)),
        ],
        "Parts to buy": [
            Listed("part-plugs", "Plugs"),
            Listed("part-sockets", "Sockets"),
            Listed("part-small", "Small electronics"),
            Listed("part-breadboards", "Breadboards"),
            Listed("part-adapter", "Lightning adapter"),
            Listed("part-soundcard", "Sound card", of(three)),
            Listed("part-foam", "Foam pieces"),
            Listed("part-fixings", "Screws and feet"),
        ],
        "Phone": [
            Listed("iphone-overview", "Phone"),
            Listed("iphone-front", "Phone front"),
            Listed("iphone-rear", "Phone rear"),
            Listed("iphone-edges", "Phone sides"),
            Listed("iphone-bottom", "Phone bottom"),
            Listed("iphone-profiles", "Phone corners"),
            Listed("iphone-zones", "Keep-out zones"),
            Listed("iphone-cones", "Keep-out cones"),
        ],
        "Print on A4": [
            Listed("true-size-foam", "Foam templates", scale="true size"),
            Listed("true-size-boards", "Board templates", scale="true size"),
            Listed("true-size-placement", "Sensors and jig", scale="true size"),
            Listed("true-size-cradle", "Cradle and hatch", scale="true size"),
        ],
    }  # fmt: skip


def index_data() -> str:
    """The list for the page."""
    groups = [
        {
            "title": title,
            "drawings": [
                {
                    "file": d.file,
                    "title": d.title,
                    "builds": d.builds,
                    "board": d.board,
                    "scale": d.scale,
                }
                for d in found
            ],
        }
        for title, found in drawing_index().items()
    ]
    return json.dumps(groups, indent=1, ensure_ascii=False) + "\n"


def index_page() -> str:
    """The list as a Markdown page."""
    index = drawing_index()
    many = sum(len(found) for found in index.values())
    names = {key.value: str(i) for i, key in enumerate(config.BUILDS, start=1)}
    lines = [
        "# Every drawing", "",
        "<!-- Generated by scripts/export_site_data.py. Do not edit by hand. -->", "",
        f"{many} drawings, generated from `src/amh5/config.py` and `shapes.json`. Edit neither them nor this list.", "",
        "- **To scale** drawings have a scale bar. **True size** ones are A4 pages: print them at 100 %, and check their 50 mm bar.",
        "- Sizes come from the maker unless the drawing says *read off*, *assumed* or *measure first*.",
        "- Prints, layouts and cable lengths are read from the 3D page by `scripts/export_shapes.py`. A browser test fails if they differ.",
        "- What they match is the 3D page. Whether your own part matches, only your callipers can tell: see the",
        "  [bench checks](../BENCH_CHECKS.md#gate-1-measure-the-parts).", "",
    ]  # fmt: skip
    for title, found in index.items():
        lines += [f"## {title}", "", "| Drawing | Builds | Scale |", "| --- | --- | --- |"]
        for d in found:
            builds = ", ".join(names[b] for b in d.builds) or "all"
            lines.append(f"| [{d.title}](../schematics/{d.file}.svg) | {builds} | {d.scale} |")
        lines.append("")
    return "\n".join(lines)


@lru_cache
def drawing_files() -> dict[str, str]:
    """File name to exact content of every drawing in this module."""
    found = {f"print-{key.replace('_', '-')}.svg": print_sheet(key) for key in PRINT_VIEWS}
    found["print-hatch-button.svg"] = hatch_button_sheet()
    found |= {f"{file}.svg": board_sheet(file) for file in BOARD_SHEETS}
    for sheets in (PART_SHEETS, LEAD_SHEETS, CONNECT_SHEETS, RIG_SHEETS, TRUE_SHEETS):
        found |= {f"{file}.svg": draw() for file, draw in sheets.items()}
    return found
