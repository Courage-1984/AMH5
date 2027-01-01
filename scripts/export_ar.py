"""Make the files that put a build on a real desk, through the camera of an iPhone or iPad.

    uv run --extra e2e --extra ar python scripts/export_ar.py

One ``docs/ar/<build>.usdz`` for each build, read from the 3D page, at true size. Apple's viewer gives
no hard limit but speaks of 100,000 triangles, so wires and round parts get fewer corners than on the
page. ``index.json`` beside them lists what is inside: a browser test compares it with the page, and
fails when this script has to run again. It also makes the QR codes and the preview pictures.
"""

from __future__ import annotations

import base64
import functools
import io
import json
import tempfile
import threading
from pathlib import Path

import numpy as np
import segno
from playwright.sync_api import sync_playwright
from pxr import Gf, Kind, Sdf, Usd, UsdGeom, UsdShade, UsdUtils, Vt

from amh5.config import BUILDS, PROJECT_ROOT
from export_shapes import _Quiet, _Server

AR_DIR = PROJECT_ROOT / "docs" / "ar"
PAGE = "https://courage-1984.github.io/AMH5/"
MOST_TRIANGLES = 100_000
#: What the page draws around the rig, and what would run to a laptop that is not there.
LEFT_OUT = "^(desk|laptop|usb_|phone_map|phone_sizes|keep_outs|magsafe|taptic)"

#: Runs in the page. Every visible piece as positions, normals and corners in millimetres, by part and finish.
READ = """async (leftOut) => {
  const A = window.__AMH5__, T = A.THREE, skip = new RegExp(leftOut), pieces = [], pictures = {}, v = new T.Vector3(), n = new T.Vector3(), turn = new T.Matrix3();
  const shown = (o) => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
  const back = A.world.matrixWorld.clone().invert(), at = new T.Matrix4();
  A.scene.updateMatrixWorld(true);
  const pack = (array) => { const bytes = new Uint8Array(array.buffer, array.byteOffset, array.byteLength); let text = ''; for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768)); return btoa(text); };
  // A small round part needs few sides: nobody comes that close to it.
  const lighter = (g) => {
    const p = g.parameters;
    if (g.type === 'CylinderGeometry') { const r = Math.max(p.radiusTop, p.radiusBottom), sides = r < 1 ? 6 : r < 2.5 ? 8 : r < 6 ? 16 : 28; return sides < p.radialSegments ? new T.CylinderGeometry(p.radiusTop, p.radiusBottom, p.height, sides, 1, p.openEnded, p.thetaStart, p.thetaLength) : g; }
    if (g.type === 'SphereGeometry') return new T.SphereGeometry(p.radius, 10, 6, p.phiStart, p.phiLength, p.thetaStart, p.thetaLength);
    return g;
  };
  A.world.traverse((o) => {
    const { compId } = o.userData;
    if (!o.isMesh || o.isInstancedMesh || !compId || skip.test(compId) || !shown(o) || o.geometry.type === 'TubeGeometry') return;
    at.multiplyMatrices(back, o.matrixWorld); turn.getNormalMatrix(at);
    [o.material].flat().forEach((m, slot, all) => {
      if (!m.visible) return;
      const g = lighter(o.geometry), { position, normal, uv, color } = g.attributes, order = g.index ? g.index.array : null;
      const groups = all.length > 1 ? g.groups.filter((one) => one.materialIndex === slot) : [{ start: 0, count: order ? order.length : position.count }];
      if (!groups.length) return;
      // Small print is left out: nobody could read it there. Names stand a little further out, or they would flicker.
      const image = m.map?.image; g.computeBoundingBox(); const size = g.boundingBox.getSize(v.clone()).toArray().sort((a, b) => b - a), area = size[0] * size[1];
      const name = Boolean(m.map && m.transparent); if (name && area < 25) return;
      const P = new Float32Array(position.count * 3), N = new Float32Array(position.count * 3), corners = [];
      for (let i = 0; i < position.count; i++) { v.fromBufferAttribute(position, i).applyMatrix4(at).toArray(P, i * 3); n.fromBufferAttribute(normal, i).applyMatrix3(turn).normalize().toArray(N, i * 3); if (name) for (let k = 0; k < 3; k++) P[i * 3 + k] += 0.25 * N[i * 3 + k]; }
      groups.forEach(({ start, count }) => { for (let i = start; i < start + count; i++) corners.push(order ? order[i] : i); });
      let picture = null;
      if (m.map && image?.toDataURL) { picture = m.map.uuid; pictures[picture] ??= image.toDataURL('image/png'); }
      const colours = color && m.vertexColors ? Array.from({ length: position.count }, (_, i) => [color.getX(i), color.getY(i), color.getZ(i)]) : null;
      const piece = { part: compId, colour: m.color.toArray(), rough: m.roughness ?? 0.6, metal: m.metalness ?? 0, clear: m.transparent && !m.map ? m.opacity : 1, lit: !m.isMeshStandardMaterial && !name, picture, cutout: Boolean(m.map && m.transparent),
        P: pack(P), N: pack(N), I: pack(Uint32Array.from(corners)), UV: picture ? pack(new Float32Array(uv.array)) : null };
      if (!colours) { pieces.push(piece); return; }
      // A plug carries the colour of each of its pieces in its corners: one piece for each colour.
      const by = new Map();
      for (let i = 0; i < corners.length; i += 3) { const key = colours[corners[i]].map((c) => c.toFixed(4)).join(); if (!by.has(key)) by.set(key, []); by.get(key).push(corners[i], corners[i + 1], corners[i + 2]); }
      by.forEach((list, key) => pieces.push({ ...piece, colour: key.split(',').map((c, k) => Number(c) * piece.colour[k]), I: pack(Uint32Array.from(list)) }));
    });
  });
  const tubes = [], add = (part, mesh, curve, radius) => { if (shown(mesh) && !skip.test(part)) tubes.push({ part, radius, colour: mesh.material.color.toArray(), points: curve.pts.map((p) => p.toArray()) }); };
  A.wires.forEach((w) => add(w.mesh.userData.compId, w.mesh, w.curve, w.radius));
  A.jackets().forEach((j) => add(j.part, j.mesh, j.curve, j.radius));
  return { pieces, tubes, pictures };
}"""


def _array(text: str, kind: str) -> np.ndarray:
    return np.frombuffer(base64.b64decode(text), dtype=kind)


def _thin(points: np.ndarray, off: float) -> np.ndarray:
    """Leaves out what lies within *off* mm of the line between its neighbours (Douglas and Peucker)."""
    if len(points) < 3:
        return points
    way = points[-1] - points[0]
    long = np.linalg.norm(way)
    rest = points - points[0]
    away = (
        np.linalg.norm(rest - np.outer(rest @ way / long**2, way), axis=1)
        if long > 1e-6
        else np.linalg.norm(rest, axis=1)
    )
    far = int(np.argmax(away))
    if away[far] <= off:
        return points[[0, -1]]
    return np.vstack([_thin(points[: far + 1], off)[:-1], _thin(points[far:], off)])


def tube(points: np.ndarray, radius: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """A wire along *points*: positions, normals and triangle corners."""
    keep = np.concatenate([[True], np.linalg.norm(np.diff(points, axis=0), axis=1) > 1e-4])
    line = _thin(points[keep], 0.12 if radius < 1 else 0.2)
    sides = 5 if radius < 0.5 else 6 if radius < 1.5 else 8
    along = np.gradient(line, axis=0)
    along /= np.linalg.norm(along, axis=1, keepdims=True)
    side = np.cross(along[0], [0, 1, 0] if abs(along[0][1]) < 0.9 else [1, 0, 0])
    rings, turns = [], np.arange(sides) / sides * 2 * np.pi
    for way in along:
        side = side - way * (side @ way)  # carried along, so that the wire does not twist
        side /= np.linalg.norm(side)
        rings.append(np.outer(np.cos(turns), side) + np.outer(np.sin(turns), np.cross(way, side)))
    normals = np.vstack(rings)
    positions = np.repeat(line, sides, axis=0) + radius * normals
    a = np.arange((len(line) - 1) * sides).reshape(-1, sides)
    b = np.roll(a, -1, axis=1)
    faces = np.stack([a, b, a + sides, b, b + sides, a + sides], axis=-1).reshape(-1)
    return positions, normals, faces


def _name(text: str) -> str:
    return "".join(c if c.isalnum() else "_" for c in text)


def write_build(found: dict, path: Path) -> dict:
    """One build as a file for Apple's viewer. Returns its triangles and the box of each part, in mm."""
    groups: dict[tuple, list] = {}
    for p in found["pieces"]:
        look = (tuple(round(c, 3) for c in p["colour"]), round(p["rough"], 2), round(p["metal"], 2), round(p["clear"], 2), p["lit"], p["picture"], p["cutout"])  # fmt: skip
        data = _array(p["P"], "f4").reshape(-1, 3), _array(p["N"], "f4").reshape(-1, 3), _array(p["I"], "u4"), _array(p["UV"], "f4").reshape(-1, 2) if p["UV"] else None  # fmt: skip
        groups.setdefault((p["part"], look), []).append(data)
    for t in found["tubes"]:
        look = (tuple(round(c, 3) for c in t["colour"]), 0.55, 0.05, 1, False, None, False)
        groups.setdefault((t["part"], look), []).append((*tube(np.array(t["points"]), t["radius"]), None))  # fmt: skip
    everything = np.vstack([p for parts in groups.values() for p, *_ in parts])
    low, high = everything.min(axis=0), everything.max(axis=0)
    middle = np.array([(low[0] + high[0]) / 2, 0, (low[2] + high[2]) / 2])
    boxes: dict[str, list] = {}
    triangles = 0
    with tempfile.TemporaryDirectory() as folder:
        stage = Usd.Stage.CreateNew(str(Path(folder) / f"{path.stem}.usdc"))
        UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.y)
        UsdGeom.SetStageMetersPerUnit(stage, 1)
        rig = UsdGeom.Xform.Define(stage, "/Rig")
        stage.SetDefaultPrim(rig.GetPrim())
        Usd.ModelAPI(rig).SetKind(Kind.Tokens.component)
        # It stands on a table or a floor, which the viewer looks for by itself.
        rig.GetPrim().CreateAttribute("preliminary:anchoring:type", Sdf.ValueTypeNames.Token, False, Sdf.VariabilityUniform).Set("plane")  # fmt: skip
        rig.GetPrim().CreateAttribute("preliminary:planeAnchoring:alignment", Sdf.ValueTypeNames.Token, False, Sdf.VariabilityUniform).Set("horizontal")  # fmt: skip
        for key, uri in found["pictures"].items():
            (Path(folder) / f"{_name(key)}.png").write_bytes(base64.b64decode(uri.split(",", 1)[1]))
        looks: dict[tuple, UsdShade.Material] = {}
        for i, ((part, look), pieces) in enumerate(groups.items()):
            points = np.vstack([p for p, *_ in pieces])
            normals = np.vstack([n for _, n, *_ in pieces])
            starts = np.cumsum([0, *(len(p) for p, *_ in pieces[:-1])])
            corners = np.concatenate([c.astype("i8") + s for (_, _, c, _), s in zip(pieces, starts, strict=True)])  # fmt: skip
            used, corners = np.unique(corners, return_inverse=True)
            points, normals = points[used], normals[used]
            box = [*points.min(axis=0), *points.max(axis=0)]
            if part in boxes:
                box = [*np.minimum(box[:3], boxes[part][:3]), *np.maximum(box[3:], boxes[part][3:])]
            boxes[part] = box
            triangles += len(corners) // 3
            mesh = UsdGeom.Mesh.Define(stage, f"/Rig/{_name(part)}/piece_{i}")
            mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(((points - middle) / 1000).astype("f4")))
            mesh.CreateNormalsAttr(Vt.Vec3fArray.FromNumpy(normals.astype("f4")))
            mesh.SetNormalsInterpolation(UsdGeom.Tokens.vertex)
            mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(len(corners) // 3, 3, "i4")))  # fmt: skip
            mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(corners.astype("i4")))
            mesh.CreateSubdivisionSchemeAttr(UsdGeom.Tokens.none)
            mesh.CreateDoubleSidedAttr(True)
            mesh.CreateExtentAttr(mesh.ComputeExtent(mesh.GetPointsAttr().Get()))
            if pieces[0][3] is not None:
                uv = np.vstack([u for *_, u in pieces])[used]
                UsdGeom.PrimvarsAPI(mesh).CreatePrimvar("st", Sdf.ValueTypeNames.TexCoord2fArray, UsdGeom.Tokens.vertex).Set(Vt.Vec2fArray.FromNumpy(uv.astype("f4")))  # fmt: skip
            if look not in looks:
                looks[look] = _material(stage, f"/Rig/Looks/look_{len(looks)}", look)
            UsdShade.MaterialBindingAPI.Apply(mesh.GetPrim()).Bind(looks[look])
        stage.GetRootLayer().Save()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.unlink(missing_ok=True)
        if not UsdUtils.CreateNewARKitUsdzPackage(
            str(Path(folder) / f"{path.stem}.usdc"), str(path)
        ):
            raise RuntimeError(f"could not pack {path.name}")
        del stage
    if triangles > MOST_TRIANGLES:
        raise RuntimeError(f"{path.name}: {triangles:,} triangles are too many")
    return {
        "triangles": triangles,
        "size_mm": [round(float(v), 1) for v in high - low],
        "parts": {k: [round(float(v), 1) for v in b] for k, b in sorted(boxes.items())},
    }


def _material(stage: Usd.Stage, path: str, look: tuple) -> UsdShade.Material:
    colour, rough, metal, clear, lit, picture, cutout = look
    kinds = Sdf.ValueTypeNames
    material = UsdShade.Material.Define(stage, path)
    shader = UsdShade.Shader.Define(stage, f"{path}/surface")
    shader.CreateIdAttr("UsdPreviewSurface")
    paint = shader.CreateInput("emissiveColor" if lit else "diffuseColor", kinds.Color3f)
    if lit:
        shader.CreateInput("diffuseColor", kinds.Color3f).Set(Gf.Vec3f(0, 0, 0))
    if picture:
        reader = UsdShade.Shader.Define(stage, f"{path}/st")
        reader.CreateIdAttr("UsdPrimvarReader_float2")
        reader.CreateInput("varname", kinds.String).Set("st")
        image = UsdShade.Shader.Define(stage, f"{path}/picture")
        image.CreateIdAttr("UsdUVTexture")
        image.CreateInput("file", kinds.Asset).Set(f"{_name(picture)}.png")
        image.CreateInput("st", kinds.Float2).ConnectToSource(reader.CreateOutput("result", kinds.Float2))  # fmt: skip
        image.CreateInput("sourceColorSpace", kinds.Token).Set("sRGB")
        paint.ConnectToSource(image.CreateOutput("rgb", kinds.Float3))
        if cutout:
            shader.CreateInput("opacity", kinds.Float).ConnectToSource(image.CreateOutput("a", kinds.Float))  # fmt: skip
            # The letters are cut out, not blended: Apple's viewer lets even clear parts shine, which
            # showed as a pale box round every name.
            shader.CreateInput("opacityThreshold", kinds.Float).Set(0.4)
    else:
        paint.Set(Gf.Vec3f(*colour))
    shader.CreateInput("roughness", kinds.Float).Set(rough)
    shader.CreateInput("metallic", kinds.Float).Set(metal)
    if clear < 1 and not cutout:
        shader.CreateInput("opacity", kinds.Float).Set(clear)
    material.CreateSurfaceOutput().ConnectToSource(shader.CreateOutput("surface", kinds.Token))
    return material


def qr_code(build: str) -> bytes:
    """The code that leads an iPhone to ``docs/ar/index.html``, a small page without any 3D."""
    code = io.BytesIO()
    segno.make(f"{PAGE}ar/?build={build}", error="m").save(code, kind="svg", border=2, dark="#11111b", light="#ffffff", xmldecl=False, svgclass=None, lineclass=None, omitsize=True)  # fmt: skip
    return code.getvalue()


def main() -> None:
    handler = functools.partial(_Quiet, directory=PROJECT_ROOT / "docs")
    server = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    AR_DIR.mkdir(exist_ok=True)
    index = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-angle=default", "--enable-gpu", "--ignore-gpu-blocklist"])  # fmt: skip
        for name in BUILDS:
            page = browser.new_page(viewport={"width": 900, "height": 600}, reduced_motion="reduce")
            page.goto(f"http://127.0.0.1:{server.server_port}/?debug=1&shade=1&labels=off&arrows=0&hub=soldered&build={name.value}")  # fmt: skip
            page.wait_for_function("window.__AMH5__?.idle")
            index[name.value] = write_build(page.evaluate(READ, LEFT_OUT), AR_DIR / f"{name.value}.usdz")  # fmt: skip
            page.evaluate("document.body.classList.add('bare')")
            page.wait_for_timeout(1200)
            page.locator("#tool-hide").evaluate("e => { e.style.display = 'none'; }")
            page.screenshot(path=str(AR_DIR / f"{name.value}.jpg"), type="jpeg", quality=80)
            (AR_DIR / f"{name.value}.svg").write_bytes(qr_code(name.value))
            made = index[name.value]
            size = (AR_DIR / f"{name.value}.usdz").stat().st_size / 1e6
            print(
                f"{name.value}: {made['triangles']:,} triangles, {size:.1f} MB, {made['size_mm']} mm"
            )
            page.close()
        browser.close()
    (AR_DIR / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8", newline="\n")  # fmt: skip


if __name__ == "__main__":
    main()
