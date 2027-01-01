"""Browser checks of the 3D workbench visualiser."""

from __future__ import annotations

import importlib.util
import itertools
import json
import math

import pytest

from amh5.config import (
    ADAPTER,
    AUDIO_BOXES,
    AUDIO_PLUGS,
    BOARD_LAYOUTS,
    BREAKOUT,
    BUILDS,
    CONE_CUT_MM,
    CONTROLS,
    CRADLE,
    DEFAULT_ESP32_BOARD,
    DEFAULT_MEMS,
    DEVICE,
    ESP32_BOARDS,
    ESP32_PINS,
    ESP32_TRAY,
    FULL_DEPTH_ZONES,
    KEEP_OUTS,
    MEMS_PRESETS,
    MIN_CABLE_BEND_MM,
    MIN_WIRE_BEND_MM,
    MIXER,
    NETLIST,
    OPTICAL_KEEP_OUTS,
    PARTS,
    PHONE,
    PIEZO_DISCS,
    PLACEMENT_A,
    PRINT_BED_MM,
    PRINTS,
    PROJECT_ROOT,
    SIDE_WALL_KEEPOUT_WIDTH_MM,
    SIMULATION,
    WROOM,
    SensorModel,
)
from amh5.drawings import SHAPES_PATH
from amh5.geometry import on_phone, to_scene
from amh5.isolation import vibration_data
from amh5.schematics import PHONE_DATA_PATH, schematic_files
from amh5.shopping import GROUPS, ITEMS, MEASURES
from amh5.shopping import count as needs

pytestmark = pytest.mark.e2e

# Every audio setup, each with Path B and with Path C.
SETUPS = [(setup, c) for setup in ("two_input", "small_box", "one_box") for c in (False, True)]

#: The four builds, as they are named in links, and what each must switch on.
BUILD_KEYS = [name.value for name in BUILDS]

# Largest gap, in millimetres, between each visible wire's drawn ends and its pins.
# Ends are measured from the tube's own vertices, not from the curve that made them.
WIRE_GAPS = """() => {
  const A = window.__AMH5__, V = A.THREE.Vector3;
  A.scene.updateMatrixWorld(true);
  const ringCentre = (mesh, last) => {
    const { tubularSegments, radialSegments } = mesh.geometry.parameters;
    const first = last ? tubularSegments * (radialSegments + 1) : 0, c = new V(), v = new V();
    for (let j = 0; j < radialSegments; j++) c.add(v.fromBufferAttribute(mesh.geometry.attributes.position, first + j));
    return mesh.localToWorld(c.divideScalar(radialSegments));
  };
  const shown = A.wires.filter((w) => w.mesh.visible);
  const gaps = shown.flatMap((w) => [[false, w.at[0]], [true, w.at[1]]].map(([last, end]) =>
    ringCentre(w.mesh, last).distanceTo(A.pins[end].getWorldPosition(new V())) / A.MM));
  return { count: shown.length, worst: Math.max(...gaps) };
}"""

# Wires that enter a solid part, touch a wire of another net, or sink into the desk.
# The first and last 3 mm of a wire are inside its own joint and are skipped.
WIRE_COLLISIONS = """() => {
  const A = window.__AMH5__, bad = [];
  A.scene.updateMatrixWorld(true);
  const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  const wires = A.wires.filter((w) => shown(w.mesh)), own = new Set(A.wires.map((w) => w.mesh));
  const paths = wires.map((w) => {
    const length = w.curve.len.at(-1), n = Math.ceil(length);
    return Array.from({ length: n + 1 }, (_, i) => ({ p: w.curve.getPoint(i / n), end: Math.min(i, n - i) * length / n }));
  });
  const flat = ['PlaneGeometry', 'RingGeometry', 'CircleGeometry'];
  // A cable's jacket is drawn around its own conductors, which are tested as wires.
  const jackets = ['pod_lead', 'piezo_lead'];
  const solids = A.interactables.filter((o) => shown(o) && !own.has(o) && !jackets.includes(o.userData.compId) && !o.isInstancedMesh && !o.userData.link && o.parent.type !== 'ArrowHelper'
    && !flat.includes(o.geometry.type)).map((o) => {
    o.geometry.computeBoundingBox();
    return { part: o.userData.compId, plate: o.userData.plate, box: o.geometry.boundingBox, inverse: o.matrixWorld.clone().invert() };
  });
  const tested = { wires: wires.length, solids: solids.length };
  wires.forEach((w, i) => {
    paths[i].forEach(({ p, end }) => {
      if (p.y - w.radius < -0.01) bad.push(`${w.net.name} below the desk`);
      if (end < 3) return;
      solids.forEach((s) => {
        // The sensor wires run through their own plug.
        if (/^(sensor_connector|pathc_plug)$/.test(s.part) && /hub_[abc]/.test(w.from + w.to)) return;
        if (s.part === 'pod_plug' && w.from.startsWith('pod.')) return;
        // A jumper goes through the holes of its own board.
        if (s.plate && w.net.path === 'A' && /^(hub|c3)[.]/.test(w.from) && /^(c2|hub_a)[.]/.test(w.to)) return;
        const q = p.clone().multiplyScalar(A.MM).applyMatrix4(s.inverse);
        if (s.box.distanceToPoint(q) - w.radius < -0.05) bad.push(`${w.net.name} (${w.from} to ${w.to}) in ${s.part}`);
      });
    });
    for (let j = i + 1; j < wires.length; j++) {
      if (wires[j].net === w.net) continue;
      const reach = w.radius + wires[j].radius;
      if (paths[i].some((a) => paths[j].some((b) => a.p.distanceTo(b.p) < reach))) bad.push(`${w.net.name} x ${wires[j].net.name}`);
    }
  });
  return { tested, bad: [...new Set(bad)] };
}"""

BOX_Y = """(name) => {
  const A = window.__AMH5__;
  A.scene.updateMatrixWorld(true);
  const b = new A.THREE.Box3().setFromObject(A[name], true);
  return [b.min.y / A.MM, b.max.y / A.MM];
}"""

OPACITY = """(compId) => {
  const m = window.__AMH5__.interactables.find((o) => o.userData.compId === compId);
  const mat = Array.isArray(m.material) ? m.material[0] : m.material;
  return mat.opacity;
}"""


def settle(page) -> None:
    """Wait until the page has nothing left to draw, however slow the machine is."""
    page.evaluate(
        """async () => {
          const A = window.__AMH5__, next = () => new Promise(requestAnimationFrame);
          for (let quiet = 0, end = performance.now() + 60000; quiet < 4;) {
            if (performance.now() > end) throw new Error('the page never came to rest');
            await next();
            quiet = A.idle ? quiet + 1 : 0;
          }
        }"""
    )


def set_explode(page, percent: int) -> None:
    """Move the Explode slider and wait for the animation to settle."""
    page.evaluate(
        "v => { explode.value = v; explode.dispatchEvent(new Event('input')); }", str(percent)
    )
    page.wait_for_function(f"Math.abs(window.__AMH5__.explode - {percent / 100}) < 0.002")


def press(page, selector: str) -> None:
    """Press a control, whether or not its menu is open."""
    page.locator(selector).evaluate("el => el.click()")


def use_rig(page, rig: str) -> None:
    """Switch rig and let the wires settle."""
    press(page, f"[data-rig={rig}]")
    settle(page)


def set_path(page, path: str, on: bool) -> None:
    """Switch one path, as an old link does. The page has no switch for it: it offers whole builds."""
    page.evaluate(f"window.__AMH5__.setPath('{path}', {str(on).lower()})")
    settle(page)


def show_path_c(page, on: bool) -> None:
    """Connect Path C, or Path B in its place."""
    page.evaluate(f"window.__AMH5__.setPath('C', {str(on).lower()})")
    if not on:
        page.evaluate("window.__AMH5__.setPath('B', true)")
    settle(page)


def use_audio(page, setup: str) -> None:
    """Switch to the build with this audio box and the piezo on Path B."""
    builds = {"two_input": "umc202hd", "small_box": "uca222-card", "one_box": "umc404hd"}
    use_build(page, builds[setup])


def use_build(page, name: str) -> None:
    """Choose one of the builds."""
    press(page, f"[data-build={name}]")
    settle(page)


def use_board(page, name: str) -> None:
    """Switch to another ESP32-S3 board."""
    press(page, f"[data-esp={name}]")
    settle(page)


def canvas_shot(page) -> bytes:
    """The 3D view with every overlay hidden, so only the scene is compared."""
    page.evaluate(
        "document.querySelectorAll('.surface, #label-layer, #hint').forEach(e => e.style.opacity = 0)"
    )
    settle(page)
    return page.locator("#canvas-container canvas").screenshot()


def changed_fraction(page, before: bytes, after: bytes) -> float:
    """Fraction of pixels that differ clearly between two screenshots."""
    import base64

    return page.evaluate(
        """async ([a, b]) => {
          const read = async (s) => {
            const img = await createImageBitmap(await (await fetch('data:image/png;base64,' + s)).blob());
            const c = new OffscreenCanvas(img.width, img.height), x = c.getContext('2d');
            x.drawImage(img, 0, 0);
            return x.getImageData(0, 0, img.width, img.height).data;
          };
          const [p, q] = [await read(a), await read(b)];
          let n = 0;
          for (let i = 0; i < p.length; i += 4) {
            if (Math.abs(p[i] - q[i]) + Math.abs(p[i + 1] - q[i + 1]) + Math.abs(p[i + 2] - q[i + 2]) > 45) n++;
          }
          return n / (p.length / 4);
        }""",
        [base64.b64encode(before).decode(), base64.b64encode(after).decode()],
    )


def test_every_clickable_part_is_in_the_scene(page) -> None:
    orphans = page.evaluate(
        """() => window.__AMH5__.interactables.filter((o) => {
          let r = o; while (r.parent) r = r.parent;
          return r !== window.__AMH5__.scene;
        }).map((o) => o.userData.compId)"""
    )
    assert orphans == []


def test_foam_cloth_and_phone_are_stacked_on_the_desk(page) -> None:
    use_rig(page, "foam")
    foam, cloth = page.evaluate(BOX_Y, "foam1"), page.evaluate(BOX_Y, "cloth")
    frame = page.evaluate(BOX_Y, "frame")
    assert foam[0] == pytest.approx(0, abs=0.5)
    assert cloth[0] == pytest.approx(foam[1], abs=0.5)
    assert frame[0] == pytest.approx(cloth[1], abs=0.5)


def test_explode_keeps_foam_on_the_desk_and_separates_upwards(page) -> None:
    use_rig(page, "foam")
    set_explode(page, 100)
    foam, cloth = page.evaluate(BOX_Y, "foam1"), page.evaluate(BOX_Y, "cloth")
    frame, sensors = page.evaluate(BOX_Y, "frame"), page.evaluate(BOX_Y, "memsGroup")
    assert foam[0] == pytest.approx(0, abs=0.5)
    assert foam[1] < cloth[0] < cloth[1] < frame[0] < frame[1] < sensors[0]


def test_desk_rig_only_removes_the_foam(page) -> None:
    use_rig(page, "desk")
    assert page.evaluate("window.__AMH5__.foam1.parent.visible") is False
    assert page.evaluate(BOX_Y, "sensorsGroup")[0] > 0
    assert page.evaluate(BOX_Y, "frame")[0] == pytest.approx(0, abs=0.5)


@pytest.mark.still
@pytest.mark.parametrize(("setup", "path_c"), SETUPS)
def test_wires_stay_attached_through_explode_and_rig_changes(page, setup, path_c) -> None:
    use_audio(page, setup)
    show_path_c(page, path_c)

    def check(label: str) -> None:
        settle(page)
        gaps = page.evaluate(WIRE_GAPS)
        assert gaps["count"] >= 14, label
        assert gaps["worst"] < 0.5, label

    for percent in (0, 50, 100):
        set_explode(page, percent)
        check(f"cradle, explode {percent}%")
    for rig in ("foam", "desk"):
        use_rig(page, rig)
        check(f"{rig}, switched while exploded")
    for percent in (50, 0):
        set_explode(page, percent)
        check(f"desk, explode {percent}%")
    use_rig(page, "cradle")
    check("cradle again")


# Largest distance from either end of a cable's jacket to a wire that runs inside it.
JACKET_GAPS = """() => window.__AMH5__.jackets().flatMap(({ part, curve, radius, wires }) => wires.map((w) => {
  const path = Array.from({ length: 1201 }, (_, i) => w.curve.getPoint(i / 1200));
  const gap = (t) => { const end = curve.getPoint(t); return Math.min(...path.map((p) => p.distanceTo(end))); };
  return { part, net: w.net.name, gap: Math.max(gap(0), gap(1)), radius };
}))"""


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_cable_jackets_follow_their_wires_between_all_setups(page, rig) -> None:
    use_rig(page, rig)
    # One walk that makes every change from one setup to another exactly once.
    n = len(SETUPS)
    walk = [SETUPS[0]]
    for start in range(n):
        for other in range(start + 1, n):
            walk += [SETUPS[other], SETUPS[start]]
        walk += [SETUPS[start + 1]] if start + 1 < n else []
    changes = set()
    for a, b in itertools.pairwise(walk):
        changes.add((a, b))
        page.evaluate(
            "([build, c]) => { document.querySelector(`[data-build=${build}]`).click(); window.__AMH5__.setPath(c ? 'C' : 'B', true); }",
            [
                {"two_input": "umc202hd", "small_box": "uca222-card", "one_box": "umc404hd"}[b[0]],
                b[1],
            ],
        )
        page.wait_for_function(
            "window.__AMH5__.jackets().length === (window.__AMH5__.state.paths.C ? 1 : 2)"
        )
        settle(page)
        found = page.evaluate(JACKET_GAPS)
        assert {f["part"] for f in found} == ({"pod_lead"} if b[1] else {"pod_lead", "piezo_lead"})
        assert [f for f in found if f["gap"] > f["radius"]] == [], (a, b)
    assert changes >= set(itertools.permutations(SETUPS, 2))


def test_ground_wires_clear_the_board_hooks(page) -> None:
    """Right up to the pin, where the general check looks away because of the joint itself."""
    gaps = page.evaluate(
        """() => {
          const A = window.__AMH5__, out = {};
          A.scene.updateMatrixWorld(true);
          const hooks = A.interactables.filter((o) => o.userData.compId === 'board_hooks').map((o) => { const b = new A.THREE.Box3().setFromObject(o); b.min.divideScalar(A.MM); b.max.divideScalar(A.MM); return b; });
          A.wires.filter((w) => /^esp32.J[13]-(21|22)$/.test(w.from)).forEach((w) => {
            const p = Array.from({ length: 401 }, (_, i) => w.curve.getPoint(i / 400));
            out[w.net.name] = Math.min(...hooks.flatMap((b) => p.map((q) => b.distanceToPoint(q) - w.radius)));
          });
          return out;
        }"""
    )
    assert set(gaps) == {"GND", "GND_BTN", "GND_SYNC"}
    assert min(gaps.values()) > 0.3


@pytest.mark.still
def test_jig_shows_only_when_it_is_needed(page) -> None:
    def shown() -> bool:
        settle(page)
        return "sensor_jig" in page.evaluate(IN_SCENE)["parts"]

    assert not shown()
    page.evaluate("window.__AMH5__.select('sensor_jig')")
    assert shown()
    page.keyboard.press("Escape")
    assert not shown()
    set_explode(page, 60)
    assert shown()
    set_explode(page, 0)
    assert not shown()
    for step in ("phone-down", "jig", "mems", "piezo", "jig-off", "hatch"):
        open_step(page, step)
        assert shown() == (step in ("jig", "mems", "piezo")), step


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_wires_clear_every_part_and_each_other(page, rig) -> None:
    use_rig(page, rig)
    for setup, path_c in SETUPS:
        use_audio(page, setup)
        show_path_c(page, path_c)
        result = page.evaluate(WIRE_COLLISIONS)
        assert result["tested"]["wires"] >= 25 and result["tested"]["solids"] > 60
        assert result["bad"] == [], f"{setup}, path {'C' if path_c else 'B'}"


# Wires that bend tighter than allowed, away from the 5 mm next to a joint. The radius is
# that of the circle through three points on the drawn path.
TIGHT_BENDS = """([wire, cable]) => {
  const A = window.__AMH5__, bad = [];
  // The bare links under a board, 0.5 mm thick, are bent sharply on purpose.
  A.wires.filter((w) => w.mesh.visible && w.radius > 0.3).forEach((w) => {
    const length = w.curve.len.at(-1), limit = w.radius > 1 ? cable : wire, h = w.radius > 1 ? 2 : 1;
    let least = Infinity;
    for (let d = 5; d <= length - 5; d += 0.5) {
      const [a, b, c] = [d - h, d, d + h].map((x) => w.curve.getPoint(x / length));
      const twiceArea = b.clone().sub(a).cross(c.clone().sub(a)).length();
      if (twiceArea > 1e-6) least = Math.min(least, a.distanceTo(b) * b.distanceTo(c) * a.distanceTo(c) / (2 * twiceArea));
    }
    if (least < limit) bad.push(`${w.net.name} (${w.from} to ${w.to}): ${least.toFixed(1)} mm`);
  });
  // The jackets round several wires are cables too.
  A.jackets().filter((j) => j.mesh.visible).forEach((j) => {
    const length = j.curve.len.at(-1);
    let least = Infinity;
    for (let d = 5; d <= length - 5; d += 0.5) {
      const [a, b, c] = [d - 2, d, d + 2].map((x) => j.curve.getPoint(x / length));
      const twiceArea = b.clone().sub(a).cross(c.clone().sub(a)).length();
      if (twiceArea > 1e-6) least = Math.min(least, a.distanceTo(b) * b.distanceTo(c) * a.distanceTo(c) / (2 * twiceArea));
    }
    if (least < cable) bad.push(`jacket ${j.part}: ${least.toFixed(1)} mm`);
  });
  return bad;
}"""

# Sensor wires over one of Apple's no-metal zones, or beside the no-metal side wall.
WIRES_IN_KEEP_OUTS = """() => {
  const A = window.__AMH5__, P = A.rig.phone, bad = new Set();
  A.scene.updateMatrixWorld(true);
  A.wires.filter((w) => w.mesh.visible && /mems|piezo/.test(w.from + w.to)).forEach((w) => {
    for (let k = 0; k <= 400; k++) {
      const q = A.phone.worldToLocal(A.world.localToWorld(w.curve.getPoint(k / 400)));
      const x = P.width_mm / 2 - q.x, y = q.z + P.length_mm / 2;
      const [from, to] = A.rig.side_wall_keepout_y_mm;
      if (y > from && y < to && Math.abs(q.y) < P.depth_mm / 2 && Math.abs(x) < 3) bad.add(`${w.net.name} side wall`);
      if (x < 0 || y < 0 || x > P.width_mm || y > P.length_mm) continue;
      A.rig.keep_outs.filter((z) => z.forbids.includes('metal')).forEach(({ name, shape: s }) => {
        const gap = 'diameter_mm' in s ? Math.hypot(x - s.x_mm, y - s.y_mm) - s.diameter_mm / 2
          : Math.hypot(Math.max(s.x_min_mm - x, x - s.x_max_mm, 0), Math.max(s.y_min_mm - y, y - s.y_max_mm, 0));
        if (gap < w.radius) bad.add(`${w.net.name} ${name}`);
      });
    }
  });
  return [...bad];
}"""


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_wires_bend_gently_and_avoid_apples_no_metal_zones(page, rig) -> None:
    use_rig(page, rig)
    for setup, path_c in SETUPS:
        use_audio(page, setup)
        show_path_c(page, path_c)
        assert page.evaluate(TIGHT_BENDS, [MIN_WIRE_BEND_MM, MIN_CABLE_BEND_MM]) == []
        assert page.evaluate(WIRES_IN_KEEP_OUTS) == []


def test_bend_and_keep_out_checks_notice_a_bad_wire(page) -> None:
    page.evaluate(
        """() => {
          const A = window.__AMH5__, V = A.THREE.Vector3, w = A.wires.find((x) => x.to === 'mems.SCL');
          const y = A.wires.find((x) => x.to === 'mems.SDA').curve.getPoint(0.2).y;
          w.curve.set([new V(-20, y, 40), new V(-30, y, 70), new V(-31, y, 40)]);   // over the far-side corner
        }"""
    )
    tight = page.evaluate(TIGHT_BENDS, [MIN_WIRE_BEND_MM, MIN_CABLE_BEND_MM])
    assert [t for t in tight if t.startswith("SCK")]
    assert "SCK_S bottom_corner_far_side" in page.evaluate(WIRES_IN_KEEP_OUTS)


def test_keep_out_overlay_stays_on_the_phone_and_has_a_legend(page) -> None:
    assert page.locator("#keepout-legend").is_hidden()
    press(page, "[data-toggle=showKeepOuts]")
    assert page.locator("#keepout-legend li").all_inner_texts() == [
        "No metal or conductors",
        "No magnets or steel",
        "Keep open",
    ]
    # How far each zone reaches past the outline: negative area side of any outline edge.
    zones = page.evaluate(
        """() => {
          const A = window.__AMH5__, V = A.THREE.Vector3;
          A.scene.updateMatrixWorld(true);
          return Object.fromEntries(A.keepOutGroup.children.filter((m) => !/^(cone_|plug_space)/.test(m.name)).map((m) => [m.name, Math.max(...Array.from({ length: m.geometry.attributes.position.count }, (_, i) => {
            const p = A.phone.worldToLocal(m.localToWorld(new V().fromBufferAttribute(m.geometry.attributes.position, i)));
            return Math.max(...A.phoneLoop.map(([x, z], k) => {
              const [u, w] = A.phoneLoop[(k + 1) % A.phoneLoop.length], length = Math.hypot(u - x, w - z);
              return -((u - x) * (p.z - z) - (w - z) * (p.x - x)) / length;
            }));
          }))]));
        }"""
    )
    fronts = {"front_camera", "ambient_light", "receiver"}
    walls = {f"{name}_wall" for name in FULL_DEPTH_ZONES}
    assert set(zones) == {z.name for z in KEEP_OUTS} | {"side_wall"} | fronts | walls
    assert zones.pop("side_wall") == pytest.approx(0.25, abs=0.01)
    assert max(zones.values()) < 0.01


def test_cones_and_plug_space_match_the_table(page) -> None:
    """Size of each at its far end, and how far it reaches from the front glass."""
    found = page.evaluate(
        """() => Object.fromEntries(window.__AMH5__.keepOutGroup.children.map((m) => {
          m.geometry.computeBoundingBox();
          const b = m.geometry.boundingBox.clone().applyMatrix4(m.matrix);
          return [m.name, { x: [b.min.x, b.max.x], y: [b.min.y, b.max.y], z: [b.min.z, b.max.z] }];
        }))"""
    )
    span = lambda name, axis: found[name][axis][1] - found[name][axis][0]  # noqa: E731
    cones = {c.name: c for c in OPTICAL_KEEP_OUTS}
    flare = lambda c, far: 2 * far * math.tan(math.radians(c.angle_deg / 2))  # noqa: E731
    front = PHONE.depth_mm / 2
    for i, camera in enumerate(PHONE.cameras, start=1):
        c, name = cones[f"rear_camera_{i}"], f"cone_camera_{i}"
        wide = c.base_mm + flare(c, CONE_CUT_MM - c.base_depth_mm)
        assert span(name, "x") == pytest.approx(wide, abs=0.05)
        assert found[name]["y"] == pytest.approx(
            [front - CONE_CUT_MM, front - c.base_depth_mm], abs=0.01
        )
        x, z = to_scene(camera.x_mm, camera.y_mm)
        assert [sum(found[name][a]) / 2 for a in "xz"] == pytest.approx([x, z], abs=0.01)
    assert found["cone_flash"]["y"][1] == pytest.approx(front - 9.05, abs=0.01)
    face, light = cones["front_camera"], cones["ambient_light"]
    assert found["cone_front_camera"]["y"][1] == pytest.approx(front + 3.47, abs=0.01)
    assert span("cone_front_camera", "x") == pytest.approx(25.36 + flare(face, 3.47), abs=0.1)
    # The light sensor's cone widens to exactly the zone that Apple hatches.
    assert span("cone_ambient_light", "x") == pytest.approx(12.49, abs=0.01)
    assert 12.49 - flare(light, 0.88) == pytest.approx(light.base_mm, abs=0.01)
    # On the front, x is measured from the volume-button side, which is the page's -x.
    assert found["ambient_light"]["x"][1] == pytest.approx(52.43 - PHONE.width_mm / 2, abs=0.01)
    wide, high, out = PHONE.lightning_keepout_mm
    assert [span("plug_space", a) for a in "xyz"] == pytest.approx([wide, high, out], abs=0.01)
    assert span("side_wall", "y") == pytest.approx(SIDE_WALL_KEEPOUT_WIDTH_MM, abs=0.01)


def test_collision_check_notices_a_bad_wire(page) -> None:
    page.evaluate(
        """() => {
          const A = window.__AMH5__, w = A.wires.find((x) => x.net.name === 'SCK');
          w.curve.set([new A.THREE.Vector3(-23, 15, 44), new A.THREE.Vector3(-23, 1, 0), new A.THREE.Vector3(-60, 20, 0)]);
        }"""
    )
    assert any("SCK" in b and "cradle" in b for b in page.evaluate(WIRE_COLLISIONS)["bad"])


def test_every_connection_in_the_netlist_is_drawn_once(page) -> None:
    drawn = page.evaluate("window.__AMH5__.wires.map((w) => [w.net.name, w.from, w.to])")
    # A star net joins its first end to each of the others, as a Y-cable does.
    assert drawn == [
        [n.name, n.ends[0 if n.star else i], end]
        for n in NETLIST
        for i, end in enumerate(n.ends[1:])
    ]


@pytest.mark.still
@pytest.mark.parametrize("board", list(ESP32_BOARDS))
def test_header_wires_land_on_the_right_physical_pin(page, board) -> None:
    """On the pin itself in the cradle, and in a free hole of the same half-row on the breadboard."""
    spec = ESP32_BOARDS[board]
    use_board(page, board)
    for rig in ("cradle", "foam"):
        use_rig(page, rig)
        points = page.evaluate(
            """() => { const A = window.__AMH5__, at = (n) => A.pinPosition(n).toArray();
              return Object.fromEntries(Object.keys(A.pins).filter((n) => n.startsWith('esp32.J')).map((n) => [n, at(n)])); }"""
        )
        x0, _, z0 = page.evaluate("window.__AMH5__.bench.esp.position.toArray()")
        bench = page.evaluate("window.__AMH5__.bench.breadboard.position.toArray()")
        taken = set()
        for name, (x, y, z) in points.items():
            # The board has its USB sockets towards the laptop, so both of its axes are turned round.
            across, along = spec.pin_at(name.removeprefix("esp32."))
            pin_x, pin_z = x0 - across, z0 - spec.size_mm[0] / 2 + along
            if rig == "cradle":
                assert (x, z) == pytest.approx((pin_x, pin_z), abs=0.05), name
                continue
            assert y == pytest.approx(PARTS["breadboard"].size_mm[2], abs=0.05)
            assert abs(x - bench[0]) == pytest.approx(13.97, abs=0.05), name  # columns a and j
            assert (x - bench[0]) * (pin_x - x0) > 0, name  # on the pin's own side
            row, pin_row = ((v - bench[2]) / 2.54 for v in (z, pin_z))
            assert row == pytest.approx(round(row), abs=0.02), name
            assert pin_row == pytest.approx(round(pin_row), abs=0.02), name
            taken.add((round(x), round(row)))
            # Not under the board, and not in the hole that the pin itself is in.
            beside = abs(x - x0) > spec.size_mm[1] / 2
            past = abs(z - z0) > spec.size_mm[0] / 2
            assert beside or past, name
            assert beside == (round(row) == round(pin_row)), name
        assert rig == "cradle" or len(taken) == len(points)  # one wire to a hole


def test_cradle_touches_the_phone_with_pads_only(page) -> None:
    result = page.evaluate("window.__AMH5__.checkClearance()")
    assert result["contacts"] == []
    assert CRADLE.min_clearance_mm <= result["min"] < 15
    gaps = page.evaluate(
        """() => {
          const A = window.__AMH5__, inMm = (o) => { const b = new A.THREE.Box3().setFromObject(o);
            b.min.divideScalar(A.MM); b.max.divideScalar(A.MM); return b; };
          A.scene.updateMatrixWorld(true);
          const phone = [A.frame, A.camBump, ...A.lenses].map(inMm);
          const gap = (a, b) => Math.hypot(...['x', 'y', 'z'].map((k) => Math.max(a.min[k] - b.max[k], b.min[k] - a.max[k], 0)));
          const of = (name) => A.cradle.solids.filter((s) => (s.name === 'pad') === name).map((s) => Math.min(...phone.map((p) => gap(inMm(s.mesh), p))));
          return { hard: Math.min(...of(false)), pads: Math.max(...of(true)) };
        }"""
    )
    assert gaps["hard"] >= CRADLE.wall_gap_mm - 0.05
    assert gaps["pads"] == pytest.approx(0, abs=0.1)


def test_phone_is_held_on_every_side(page) -> None:
    """Soft parts under the phone and against all four edges, clear of the ports."""
    held = page.evaluate(
        """() => {
          const A = window.__AMH5__, P = A.rig.phone, V = A.THREE.Vector3, sides = new Set(), ports = [];
          A.scene.updateMatrixWorld(true);
          const half = [P.width_mm / 2, P.length_mm / 2];
          A.cradle.bumpers.forEach((m) => {
            const pos = m.geometry.attributes.position;
            for (let i = 0; i < pos.count; i++) {
              const p = A.world.worldToLocal(m.localToWorld(new V().fromBufferAttribute(pos, i)));
              // Touching a straight or curved edge: within 0.1 mm of the outline.
              if (Math.abs(Math.abs(p.x) - half[0]) < 0.1 && Math.abs(p.z) < half[1]) sides.add(p.x > 0 ? 'side button' : 'volume');
              const near = Math.min(...A.phoneLoop.map(([x, z]) => Math.hypot(x - p.x, z - p.z)));
              if (near < 0.1 && Math.abs(p.z) > half[1] - 5) sides.add(p.z > 0 ? 'bottom' : 'top');
              if (p.z > half[1] - 1) ports.push(P.width_mm / 2 - p.x);
            }
          });
          return { sides: [...sides].sort(), ports };
        }"""
    )
    assert held["sides"] == ["bottom", "side button", "top", "volume"]
    first = PHONE.bottom_ports_mic_x_mm[:2] + PHONE.bottom_ports_speaker_x_mm[:2]
    assert not [x for x in held["ports"] if min(first) - 1 < x < max(first) + 1]


def test_clearance_check_reports_a_sensor_that_is_too_low(page) -> None:
    page.evaluate("window.__AMH5__.onBoard.position.y -= 8")
    assert any("MEMS" in c for c in page.evaluate("window.__AMH5__.checkClearance()")["contacts"])


def test_camera_and_taptic_engine_are_on_the_correct_sides(page) -> None:
    # Canonical phone frame: +X is the left edge when viewing the rear, +Z the bottom.
    pos = page.evaluate(
        "() => { const A = window.__AMH5__; return [A.camBump, A.lraMesh].map((m) => m.position.toArray()); }"
    )
    camera, lra = pos
    assert camera[0] > 0 and camera[2] < 0
    engine = PHONE.taptic_engine
    x, z = to_scene(
        (engine.x_min_mm + engine.x_max_mm) / 2, (engine.y_min_mm + engine.y_max_mm) / 2
    )
    assert (lra[0], lra[2]) == pytest.approx((x, z), abs=0.2)


def test_view_options_visibly_change_the_scene(page) -> None:
    page.keyboard.press("2")
    settle(page)
    normal = canvas_shot(page)
    options = {
        "[data-toggle=xrayMode]": "[data-toggle=xrayMode]",
        "[data-toggle=showKeepOuts]": "[data-toggle=showKeepOuts]",
        "[data-shell='0.3']": "[data-shell='1']",
        "[data-shell='0']": "[data-shell='1']",
    }
    for on, off in options.items():
        press(page, on)
        settle(page)
        assert changed_fraction(page, normal, canvas_shot(page)) > 0.01, on
        press(page, off)
        settle(page)
        assert changed_fraction(page, normal, canvas_shot(page)) < 0.005, f"{on} restored"


def test_visual_state_survives_any_toggle_order(page) -> None:
    rear = "() => window.__AMH5__.rearGlass.material.opacity"
    press(page, "[data-toggle=xrayMode]")
    set_path(page, "B", False)
    assert page.evaluate(rear) == pytest.approx(0.3)
    page.evaluate("window.__AMH5__.select('esp32')")
    assert page.evaluate(rear) == pytest.approx(0.1)  # faded further than X-Ray fades it
    use_rig(page, "foam")
    page.keyboard.press("Escape")
    assert page.evaluate(rear) == pytest.approx(0.3)
    press(page, "[data-toggle=xrayMode]")
    opacities = page.evaluate(
        """() => window.__AMH5__.interactables.flatMap((m) => [m.material].flat())
              .filter((m) => m.opacity !== m.userData.baseOpacity).length"""
    )
    assert opacities == 0


SHOWN = """(ids) => ids.filter((id) => window.__AMH5__.interactables.some((o) => {
  if (o.userData.compId !== id) return false;
  while (o) { if (!o.visible) return false; o = o.parent; }
  return true;
}))"""


def test_paths_are_separate_layers_and_b_and_c_replace_each_other(page) -> None:
    use_audio(page, "small_box")
    set_path(page, "S", False)
    set_path(page, "P", False)
    a, b = ["mems", "wire_sck"], ["soundcard", "trs_plug", "r1", "wires_b"]
    c, shared = ["pathc_circuit", "wires_c"], ["esp32", "usb_cable"]
    every = [*a, *b, *c, *shared, "piezo"]

    def shown() -> set[str]:
        settle(page)
        return set(page.evaluate(SHOWN, every))

    assert shown() == {*a, *b, *shared, "piezo"}
    set_path(page, "C", True)
    assert shown() == {*a, *c, *shared, "piezo"}
    assert page.evaluate("window.__AMH5__.state.paths.B") is False
    set_path(page, "A", False)
    assert shown() == {*c, *shared, "piezo"}  # Path C still needs the ESP32-S3
    set_path(page, "B", True)
    assert shown() == {*b, "piezo"}
    set_path(page, "B", False)
    assert shown() == set()


def test_shortcuts_work_after_using_the_slider(page) -> None:
    page.hover("#tool-explode")
    page.locator("#explode").fill("30")
    page.locator("#explode").focus()
    page.keyboard.press("3")
    assert page.locator("[data-view=sensors]").get_attribute("aria-pressed") == "true"


def test_space_presses_a_focused_button_and_otherwise_fires_a_click(page) -> None:
    page.locator("[data-rig=foam]").focus()
    page.keyboard.press("Space")
    assert page.evaluate("window.__AMH5__.state.rig") == "foam"
    assert page.locator("#event-name").text_content() == "Idle"
    # Collect the names as they change: a click is over in 0.3 s, sooner than a slow machine may look.
    page.evaluate(
        """() => {
          document.activeElement.blur();
          const el = document.getElementById('event-name');
          window.names = [];
          new MutationObserver(() => window.names.push(el.textContent)).observe(el, { childList: true });
        }"""
    )
    page.keyboard.press("Space")
    page.wait_for_function("window.names.some((name) => name.includes('Taptic click'))")
    page.wait_for_function("document.getElementById('event-name').textContent === 'Idle'")


def test_touch_selects_the_part_under_the_finger(touch_page) -> None:
    page = touch_page
    x, y = page.evaluate(
        """() => {
          const A = window.__AMH5__;
          const v = A.interactables
            .find((o) => o.userData.compId === 'button_sync').getWorldPosition(new A.THREE.Vector3()).project(A.camera);
          return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight];
        }"""
    )
    page.touchscreen.tap(x, y)
    assert page.locator("#card-name").inner_text() == "Sync button"


def test_controls_that_do_not_apply_stay_and_say_why(page) -> None:
    typing = page.locator("[data-trigger=typing]")
    assert typing.get_attribute("aria-disabled") == "false"
    use_rig(page, "foam")
    for selector in ("[data-trigger=typing]", "[data-cut-stop=hatch]", "[data-shell='0']"):
        assert page.locator(selector).get_attribute("aria-disabled") == "true"
        assert "Cradle" in page.locator(selector).get_attribute("data-tip")
        page.evaluate("hint.textContent = ''")
        press(page, selector)
        assert page.locator("#hint").inner_text() == "Cradle rig only", selector
    state = page.evaluate("window.__AMH5__.state")
    assert state["sectionCut"] is False and state["shellOpacity"] == 1
    assert page.evaluate("window.__AMH5__.recorder.event") is None
    page.click("#dock-toggle")
    assert "simulated" in page.locator("#dock").inner_text().lower()


def test_late_script_error_does_not_cover_the_scene(page) -> None:
    page.evaluate("setTimeout(() => { throw new Error('unrelated'); }, 0)")
    page.wait_for_timeout(100)
    assert page.evaluate("getComputedStyle(boot).display") == "none"
    assert page.amh5_errors == ["unrelated"]
    page.amh5_errors.clear()


def test_phone_is_modelled_at_its_configured_size(page) -> None:
    size = page.evaluate(
        """() => {
          const A = window.__AMH5__, size = (m) => {
            m.geometry.computeBoundingBox();
            return m.geometry.boundingBox.getSize(new A.THREE.Vector3()).toArray();
          };
          return { phone: size(A.frame), mems: size(A.memsBoard), piezo: size(A.brassDisc), esp: size(A.bench.espPcb), breadboard: size(A.bench.bbBody) };
        }"""
    )
    board, piezo = PARTS["adxl345"].size_mm, PARTS["piezo"].size_mm
    esp, bb = PARTS["esp32"].size_mm, PARTS["breadboard"].size_mm
    assert size["phone"] == pytest.approx(
        [PHONE.width_mm, PHONE.depth_mm, PHONE.length_mm], abs=0.2
    )
    assert size["mems"] == pytest.approx([*board[:2], BREAKOUT.pcb_mm], abs=0.01)  # in its own axes
    assert [size["piezo"][0], size["piezo"][2]] == pytest.approx(piezo[:2], abs=0.2)
    assert size["esp"] == pytest.approx([esp[1], esp[2], esp[0]], abs=0.2)
    assert size["breadboard"] == pytest.approx([bb[1], bb[2], bb[0]], abs=0.2)


def test_phone_model_matches_the_spec_table(page) -> None:
    """Every printed size, measured on the drawn meshes in the phone's own frame."""
    boxes = page.evaluate(
        """() => {
          const A = window.__AMH5__, box = (m) => {
            m.updateMatrix(); m.geometry.computeBoundingBox();
            const b = m.geometry.boundingBox.clone().applyMatrix4(m.matrix);
            return ['x', 'y', 'z'].map((k) => [b.min[k], b.max[k]]);
          };
          return { frame: box(A.frame), rear: box(A.rearGlass), front: box(A.frontScreen), display: box(A.display),
            bump: box(A.camBump), lenses: A.lenses.map(box), ear: box(A.earpiece), port: box(A.lightningPort),
            holes: A.ports.map(box), edges: Object.fromEntries(Object.entries(A.edgeFeatures).map(([k, m]) => [k, box(m)])) };
        }"""
    )
    near = lambda value, tol=0.01: pytest.approx(value, abs=tol)  # noqa: E731
    size = lambda box: [b - a for a, b in box]  # noqa: E731
    p, half_w, half_l, half_d = PHONE, PHONE.width_mm / 2, PHONE.length_mm / 2, PHONE.depth_mm / 2
    housing = 2 * p.edge_profile_mm[-1][0]
    assert size(boxes["frame"]) == near([p.width_mm, housing, p.length_mm])
    for glass in ("rear", "front"):
        assert [size(boxes[glass])[i] for i in (0, 2)] == near(list(p.glass_mm))
    assert boxes["rear"][1][0] == near(-half_d) and boxes["front"][1][1] == near(half_d)
    assert [size(boxes["display"])[i] for i in (0, 2)] == near(list(p.display_mm))
    assert half_d < boxes["display"][1][1] < half_d + 0.05  # level with the glass
    x0, z0 = to_scene(p.camera_plateau.x_max_mm, p.camera_plateau.y_min_mm)
    side = p.camera_plateau.x_max_mm - p.camera_plateau.x_min_mm
    lift, lens = p.camera_plateau_height_mm, p.camera_lens_height_mm
    assert boxes["bump"][0] == near([x0, x0 + side]) and boxes["bump"][2] == near([z0, z0 + side])
    assert boxes["bump"][1] == near([-half_d - lift, -half_d])
    for box, c in zip(boxes["lenses"], p.cameras, strict=True):
        assert size(box)[0] == near(c.diameter_mm, 0.02)
        assert box[1][0] == near(-half_d - lens)
    ear_w, ear_h, ear_y = p.receiver_mm
    assert [size(boxes["ear"])[i] for i in (0, 2)] == near([ear_w, ear_h])
    assert sum(boxes["ear"][2]) / 2 == near(ear_y - half_l)
    for f, out, wide in zip(
        p.edge_features, p.edge_feature_out_mm, p.edge_feature_width_mm, strict=True
    ):
        across, high, along = boxes["edges"][f.name]
        proud = (across[1] if f.x_mm == 0 else -across[0]) - half_w
        # The flush tray stands out just enough to see.
        assert proud == near(out, 0.01 if out else 0.07), f.name
        assert [high[1] - high[0], along[1] - along[0]] == near([wide, f.length_mm]), f.name
        assert sum(along) / 2 == near(f.y_mm - half_l), f.name
    port = p.lightning_x_mm[1] - p.lightning_x_mm[0]
    assert size(boxes["port"])[:2] == near([port, p.lightning_height_mm])
    for box in [boxes["port"], *boxes["holes"]]:
        assert half_l < box[2][1] < half_l + 0.05  # level with the bottom edge
    assert size(boxes["holes"][0])[0] == near(p.bottom_port_diameter_mm)


def test_microphones_and_speaker_holes_are_told_apart(page) -> None:
    """Counted from the volume-button side: microphone 1 is hole 2 of 4, microphone 2 hole 6 of 6."""
    holes = page.evaluate(
        "window.__AMH5__.ports.map((m) => [window.__AMH5__.rig.phone.width_mm / 2 - m.position.x, m.userData.compId])"
    )
    kinds = [kind for _, kind in sorted(holes, reverse=True)]
    speaker = ["phone_speaker"] * 5
    assert kinds == ["phone", "phone_mics", "phone", "phone", *speaker, "phone_mics"]


def test_phone_outline_matches_apples_corner_points(page) -> None:
    loops = page.evaluate("window.__AMH5__.phoneLoop")
    for sx in (1, -1):
        for sz in (1, -1):
            for x, y in PHONE.corner_profile_mm:
                point = (sx * (PHONE.width_mm / 2 - x), sz * (PHONE.length_mm / 2 - y))
                gap = min(
                    _to_segment(point, a, b)
                    for a, b in zip(loops, loops[1:] + loops[:1], strict=True)
                )
                assert gap < 0.01, (x, y)


def _to_segment(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    size = dx * dx + dy * dy
    t = max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / size)) if size else 0
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def test_phone_features_are_where_apple_puts_them(page) -> None:
    found = page.evaluate(
        """() => { const A = window.__AMH5__, xz = (m) => [m.position.x, m.position.z];
          return { lenses: A.lenses.map(xz), ports: A.ports.map(xz), mems: xz(A.memsGroup), piezo: xz(A.piezoGroup),
            edges: Object.fromEntries(Object.entries(A.edgeFeatures).map(([k, m]) => [k, xz(m)])) }; }"""
    )
    for lens, c in zip(found["lenses"], PHONE.cameras, strict=True):
        assert lens == pytest.approx(to_scene(c.x_mm, c.y_mm), abs=0.2)
    for f in PHONE.edge_features:
        assert found["edges"][f.name] == pytest.approx(to_scene(f.x_mm, f.y_mm), abs=0.2), f.name
    assert len(found["ports"]) == 10
    expected = [PHONE.bottom_ports_mic_x_mm[:2], PHONE.bottom_ports_speaker_x_mm[:2]]
    ends = [(found["ports"][0], found["ports"][3]), (found["ports"][4], found["ports"][9])]
    for (first, last), xs in zip(ends, expected, strict=True):
        assert [first[0], last[0]] == pytest.approx([PHONE.width_mm / 2 - x for x in xs], abs=0.2)
    mems = PLACEMENT_A.mems
    centre = ((mems.x_min_mm + mems.x_max_mm) / 2, (mems.y_min_mm + mems.y_max_mm) / 2)
    assert found["mems"] == pytest.approx(to_scene(*centre), abs=0.2)
    assert found["piezo"] == pytest.approx(
        to_scene(PLACEMENT_A.piezo.x_mm, PLACEMENT_A.piezo.y_mm), abs=0.2
    )


def test_scope_trace_does_not_depend_on_the_frame_rate(page) -> None:
    result = page.evaluate(
        """() => {
          const { signals, rig } = window.__AMH5__;
          const run = (type, fps) => {
            const r = new signals.Recorder(rig.simulation, rig.sensors[rig.default_sensor].odr_hz, 48000);
            r.start(type);
            for (let i = 0; i < fps * 0.4; i++) r.step(1 / fps);
            return r;
          };
          const worst = ['click', 'typing', 'sync', 'music'].map((type) => {
            const a = run(type, 60), b = run(type, 145), n = Math.min(a.memsCount, b.memsCount), m = Math.min(a.piezoCount, b.piezoCount);
            let d = 0;
            for (let i = 0; i < n; i++) for (const k of [0, 1, 2]) d = Math.max(d, Math.abs(a.mems[k][i] - b.mems[k][i]));
            for (let i = 0; i < m; i++) d = Math.max(d, Math.abs(a.piezo[i] - b.piezo[i]));
            return d;
          });
          const click = run('click', 60);
          let crossings = 0;   // of the X trace in the first 100 ms
          for (let i = 1; i < 0.1 * click.memsRate; i++) if (click.mems[0][i - 1] < 0 !== click.mems[0][i] < 0) crossings++;
          return { worst: Math.max(...worst), rate: click.memsRate, hz: crossings / 2 / 0.1 };
        }"""
    )
    assert result["worst"] == 0
    assert result["rate"] == DEFAULT_MEMS.odr_hz
    assert result["hz"] == pytest.approx(SIMULATION.click_hz, rel=0.05)


def test_typing_strike_starts_when_the_finger_meets_the_glass(page) -> None:
    result = page.evaluate(
        """() => {
          const { signals, rig } = window.__AMH5__, sim = rig.simulation, dt = 1 / rig.sensors[rig.default_sensor].odr_hz;
          let lowest = Infinity, contact = null, strike = null, click = null;
          for (let t = 0; t < 0.4; t += dt) {
            const h = signals.fingerHeight(t, sim), [x, , z] = signals.eventAt('typing', t, sim);
            lowest = Math.min(lowest, h);
            if (contact === null && h === 0) contact = t;
            if (strike === null && z !== 0) strike = t;
            if (click === null && x !== 0) click = t;
          }
          return { lowest, strikeLag: (strike - contact) / dt, clickLag: click - contact };
        }"""
    )
    assert result["lowest"] == 0
    assert 0 <= result["strikeLag"] <= 1.01
    assert result["clickLag"] == pytest.approx(SIMULATION.typing_click_delay_s, abs=0.001)


def test_drawn_fingertip_never_passes_the_glass(page) -> None:
    lowest = page.evaluate(
        """async () => {
          const A = window.__AMH5__, box = new A.THREE.Box3();
          let low = Infinity, seen = 0;
          // A slow machine can miss the moment of contact, so strike until one is seen.
          for (let i = 0; i < 400 && (seen < 4 || low > 1); i++) {
            if (!A.recorder.event) A.triggerPulse('typing');
            await new Promise(requestAnimationFrame);
            A.scene.updateMatrixWorld(true);
            if (!A.fingerGroup.visible) continue;
            seen++;
            low = Math.min(low, (box.setFromObject(A.fingerGroup, true).min.y - new A.THREE.Box3().setFromObject(A.display).max.y) / A.MM);
          }
          return { low, seen };
        }"""
    )
    assert lowest["seen"] > 3
    assert lowest["low"] == pytest.approx(0, abs=1) and lowest["low"] > -0.1


def test_card_numbers_come_from_config(page) -> None:
    def card(part: str) -> str:
        page.evaluate("id => window.__AMH5__.select(id)", part)
        page.click("#open-details")
        text = page.locator("#card").text_content() + page.locator("#details").text_content()
        page.click("#details form button")
        return text

    phone = card("phone")
    assert f"{PHONE.length_mm} × {PHONE.width_mm}" in phone and f"{DEVICE.mass_g:g} g" in phone
    lis = MEMS_PRESETS[SensorModel.LIS3DH]
    mems = card("mems")
    assert f"±{lis.full_scale_g} g at {lis.sensitivity_mg_per_lsb:g} mg/LSB" in mems
    assert f"~{lis.bandwidth_hz:.0f} Hz" in mems
    esp = card("esp32")
    assert f"SCK={ESP32_PINS.sck}" in esp and f"GPIO {ESP32_PINS.cs}–{ESP32_PINS.miso}" in esp
    assert f"GPIO {ESP32_PINS.sck} → R10" in card("net:SCK")
    assert "R10 → 6-way pin 3 → SCL" in card("net:SCK_S")


def test_copy_stays_within_the_limits(page) -> None:
    cards = page.evaluate(
        """async () => {
          const { COMPONENT_DB, cardFor } = await import('./js/components.js');
          const ids = [...Object.keys(COMPONENT_DB), ...window.__AMH5__.netlist.nets.map((n) => `net:${n.name}`)];
          return ids.map((id) => ({ id, label: COMPONENT_DB[id]?.label ?? '', ...cardFor(id) }));
        }"""
    )
    assert len(cards) > 40
    for card in cards:
        assert len(card["label"].split()) <= 3, card["id"]
        assert len(card["name"].split()) <= 3, card["id"]
        assert len([w for w in card["line"].split() if w != "→"]) <= 12, card["id"]
        assert card["line"] or card["id"].startswith("wire"), card["id"]
        assert len(card["facts"]) <= 3, card["id"]
    warned = {c["id"] for c in cards if c["warn"]}
    assert warned == {
        "mems",
        "esp32",
        "pathc_circuit",
        "net:3V3",
        "net:3V3_C",
        "net:3V3_S",
        "net:ADC",
        "esp32_5v",
        "umc404hd",
        "umc202hd",
    } | {spec.part for spec in PRINTS.values() if spec.measure_first}
    buttons = page.evaluate(
        "[...document.querySelectorAll('button:not([data-build]):not(#build-tag):not(#rail button)')].map((b) => b.textContent.trim())"
    )
    parts = set(
        page.evaluate("[...document.querySelectorAll('[data-part]')].map((b) => b.textContent)")
    )
    long = [b for b in buttons if b not in parts and len(b.split()) > 2]
    assert sorted(long) == ["On your desk", "See it work"]


def test_selecting_a_part_frames_it_and_fades_the_rest(page) -> None:
    for part, net in (("mems", "SCK_S"), ("trs_plug", "MIC"), ("net:CS", "CS")):
        page.evaluate("id => window.__AMH5__.select(id)", part)
        settle(page)
        result = page.evaluate(
            """([id, net]) => {
              const A = window.__AMH5__, box = new A.THREE.Box3(), f = A.freeArea(), one = new A.THREE.Box3();
              const mine = A.interactables.filter((o) => o.visible && (id.startsWith('net:') ? o.userData.net === net : o.userData.compId === id));
              A.camera.updateMatrixWorld(); A.scene.updateMatrixWorld(true);
              mine.forEach((o) => box.union(one.setFromObject(o)));
              const c = box.getCenter(new A.THREE.Vector3()).project(A.camera);
              const wire = A.wires.find((w) => w.net.name === net).mesh.material;
              return { x: (c.x * 0.5 + 0.5) * innerWidth - (f.x + f.w / 2), y: (-c.y * 0.5 + 0.5) * innerHeight - (f.y + f.h / 2),
                card: f.w < innerWidth, solid: Math.min(...mine.map((o) => o.material.opacity)),
                faded: A.frame.material.opacity, glow: wire.emissiveIntensity };
            }""",
            [part, net],
        )
        assert abs(result["x"]) < 30 and abs(result["y"]) < 30, part
        assert result["card"] and result["solid"] == 1, part
        assert result["faded"] == pytest.approx(0.1) and result["glow"] > 0.5, part
    page.keyboard.press("Escape")
    assert page.locator("#card").is_hidden()
    assert page.evaluate("window.__AMH5__.frame.material.opacity") == 1


LABELS = """() => [...document.querySelectorAll('.label:not([hidden])')].map((el) => {
  const r = el.getBoundingClientRect(); return { text: el.textContent, x: r.x, y: r.y, r: r.right, b: r.bottom };
})"""


@pytest.mark.still
def test_labels_never_overlap_and_at_most_five_show(page) -> None:
    settle(page)
    assert page.evaluate("window.__AMH5__.state.labels") == "main"  # from the start
    assert len(page.evaluate(LABELS)) >= 3
    for rig in ("cradle", "foam", "desk"):
        use_rig(page, rig)
        for view in "123456":
            page.keyboard.press(view)
            settle(page)
            labels = page.evaluate(LABELS)
            assert len(labels) <= 5
            for i, a in enumerate(labels):
                for b in labels[i + 1 :]:
                    apart = (
                        a["r"] <= b["x"] or b["r"] <= a["x"] or a["b"] <= b["y"] or b["b"] <= a["y"]
                    )
                    assert apart, (rig, view, a, b)
    page.evaluate("window.__AMH5__.select('esp32')")
    settle(page)
    texts = [label["text"] for label in page.evaluate(LABELS)]
    assert "ESP32-S3" in texts and "5V: don't use" in texts


@pytest.mark.still
@pytest.mark.parametrize("width", [390, 820, 1114, 1366, 1920])
def test_panels_never_overlap_and_controls_are_big_enough(page, width) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    press(page, "[data-toggle=showKeepOuts]")
    use_rig(page, "desk")
    clashes = """() => {
      const shown = [...document.querySelectorAll('#top-bar, .menu, .fly, .panel, .side, #camera-tools, #tools-toggle, #tool-strip, #pan-box, #dock, #hint, #build-tag, #view-bar, #tool-hide, #desk-warning, #keepout-legend, #rail')].filter((e) => e.getClientRects().length);
      const rects = shown.map((e) => [e.id, e.getBoundingClientRect()]);
      const least = matchMedia('(pointer: coarse), (max-width: 899px)').matches ? 40 : 30;   // fingers need more room than a mouse
      const out = rects.filter(([, r]) => r.left < 0 || r.right > innerWidth + 0.5 || r.top < 0 || r.bottom > innerHeight + 0.5).map(([id]) => id + ' off screen');
      rects.forEach(([a, r], i) => rects.slice(i + 1).forEach(([b, q]) => {
        const pair = [a, b].join();
        // A menu may cover the panel or the dock while it is open; nothing else may overlap.
        if (/menu/.test(pair) && !/top-bar|camera-tools|pan-box|tool-strip/.test(pair)) return;
        if (r.left < q.right && q.left < r.right && r.top < q.bottom - 0.5 && q.top < r.bottom - 0.5) out.push(pair);
      }));
      document.querySelectorAll('button, summary, input[type=range]').forEach((b) => {
        const r = b.getBoundingClientRect();
        if (r.width && (r.height < least || r.width < least)) out.push(`small: ${b.id || b.textContent}`);
      });
      const bar = document.getElementById('top-bar'), dock = document.querySelector('.dock-row');
      if (bar.scrollWidth > bar.clientWidth || dock.scrollWidth > dock.clientWidth) out.push('bar overflows');
      document.querySelectorAll('body *').forEach((e) => {
        if (e.childNodes.length && [...e.childNodes].some((n) => n.nodeType === 3 && n.data.trim()) && e.getClientRects().length
          && parseFloat(getComputedStyle(e).fontSize) < 12) out.push(`small text: ${e.textContent}`);
      });
      return out;
    }"""
    assert page.evaluate(clashes) == []
    page.click("#dock-toggle")
    page.evaluate("window.__AMH5__.select('pathc_circuit')")
    settle(page)
    assert page.evaluate(clashes) == []
    for menu in ("menu-wiring", "menu-more"):
        if width < 900 and menu == "menu-more":  # one menu leads to the other
            page.click("#menu-main-button")
            assert page.evaluate(clashes) == [], "main menu"
            page.click(f"[data-menu={menu}]")
        else:
            if width < 900:
                if page.locator(".menu:visible").count():
                    page.keyboard.press("Escape")
                if page.locator("#tool-strip").is_hidden():
                    page.click("#tools-toggle")
            page.click(f"[aria-controls={menu}]")
        assert page.evaluate(clashes) == [], menu
        open_menus = page.locator(".menu:visible").count()
        assert open_menus == 1
        if width < 900:
            assert page.locator("#card").is_hidden()  # one sheet at a time
    press(page, "#open-guide")
    assert page.evaluate(clashes) == []
    press(page, "#guide [data-close]")
    if width < 900:
        page.click("#tools-toggle")
        assert page.locator("#tool-measure").is_visible()
        assert page.evaluate(clashes) == [], "tools"
    # Every panel that opens beside a tool, and those that stay open.
    for i in range(page.locator(".fly").count()):
        page.locator("button:has(+ .fly)").nth(i).hover()
        settle(page)
        assert page.locator(".fly:visible").count() == 1
        assert page.locator(".fly:visible").bounding_box()["width"] < 400
        assert page.evaluate(clashes) == [], f"flyout {i}"
        page.mouse.move(5, 5)
        page.wait_for_timeout(350)
        assert page.locator(".fly:visible").count() == 0
    for tool in page.evaluate(
        "[...document.querySelectorAll('[aria-controls^=panel-]')].map((b) => b.id)"
    ):
        press(page, f"#{tool}")
        settle(page)
        assert page.locator(".panel:visible").count() == 1
        assert page.evaluate(clashes) == [], tool
        press(page, ".panel:not([hidden]) [data-close-panel]")
    press(page, "#open-parts")
    assert page.evaluate(clashes) == []


@pytest.mark.still
def test_all_labels_name_every_visible_part_without_overlap(page) -> None:
    page.keyboard.press("l")
    page.keyboard.press("4")
    settle(page)
    labels = page.evaluate(LABELS)
    texts = [label["text"] for label in labels]
    assert len(labels) > 20 and len(set(texts)) == len(texts)
    assert {"Sync board", "Pod plug", "Sensor plugs", "Resistor R5", "ESP32-S3"} <= set(texts)
    for i, a in enumerate(labels):
        for b in labels[i + 1 :]:
            assert a["r"] <= b["x"] or b["r"] <= a["x"] or a["b"] <= b["y"] or b["b"] <= a["y"]
    # Every part whose centre is in plain view has its name on the screen.
    missing = page.evaluate(
        """async () => {
          const A = window.__AMH5__, { COMPONENT_DB } = await import('./js/components.js');
          const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
          const f = A.freeArea(), ray = new A.THREE.Raycaster(), named = [...document.querySelectorAll('.label:not([hidden])')].map((e) => e.textContent);
          const targets = A.interactables.filter(shown), out = {};
          for (let x = f.x + 30; x < f.x + f.w - 30; x += 12) for (let y = f.y + 30; y < f.y + f.h - 30; y += 12) {
            ray.setFromCamera(new A.THREE.Vector2(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2), A.camera);
            const { compId: id, net } = ray.intersectObjects(targets, false)[0]?.object.userData ?? {};
            if (id && !net && !named.includes(id === 'esp32_5v' ? "5V: don't use" : COMPONENT_DB[id].label)) out[id] = (out[id] ?? 0) + 1;
          }
          return Object.keys(out).filter((id) => out[id] >= 10);   // more than a sliver
        }"""
    )
    assert missing == []
    page.keyboard.press("l")
    assert page.evaluate("window.__AMH5__.state.labels") == "off"


def test_all_labels_leave_small_parts_out_from_far_away(page) -> None:
    press(page, "[data-labels=all]")
    page.keyboard.press("1")
    settle(page)
    texts = {label["text"] for label in page.evaluate(LABELS)}
    assert {"Phone cradle", "Electronics base", "Button pod"} <= texts
    assert not {"Resistor R5", "Fuse F1", "Vents"} & texts


def build_hub(page, build) -> set[str]:
    """Show the hub on its trial breadboard or on the soldered board; return the parts drawn."""
    page.evaluate("b => document.querySelector(`[data-hub=${b}]`).click()", build)
    settle(page)
    return set(page.evaluate(IN_SCENE)["parts"])


# What identifies a build in the scene.
SPECIAL = [
    "umc202hd",
    "uca222",
    "umc404hd",
    "mixer_board",
    "mixer_sync_jack",
    "soundcard",
    "trs_plug",
]
SPECIAL += [
    "cap_1uf",
    "pathc_circuit",
    "pathc_plug",
    "r1",
    "d3",
    "mixer_tray",
    "card_tray",
    "path_c_tray",
]
BUILD_PARTS = {
    "umc202hd": {"umc202hd", "mixer_board", "mixer_sync_jack", "r1", "d3", "mixer_tray"},
    "uca222-esp32": {
        "uca222",
        "mixer_board",
        "pathc_circuit",
        "pathc_plug",
        "mixer_tray",
        "path_c_tray",
    },
    "uca222-card": {
        "uca222",
        "mixer_board",
        "soundcard",
        "trs_plug",
        "cap_1uf",
        "r1",
        "d3",
        "mixer_tray",
        "card_tray",
    },
    "umc404hd": {"umc404hd", "r1", "d3"},
}
STATE_OF_BUILD = """() => {
  const { audio, hubBuild, paths } = window.__AMH5__.state;
  return { audio, hubBuild, paths: Object.keys(paths).filter((p) => paths[p]).sort().join(''), tag: document.getElementById('build-tag').textContent,
    pressed: [...document.querySelectorAll('[data-build][aria-pressed=true]')].map((b) => b.dataset.build) };
}"""


def reload(page) -> None:
    """Load the page again from its own address, once that has been written."""
    settle(
        page
    )  # the first section or print can hold the page for a second while the GPU prepares it
    page.wait_for_timeout(250)
    page.reload()
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)


@pytest.mark.still
def test_a_build_sets_everything_together(page) -> None:
    settle(page)
    first = page.evaluate(STATE_OF_BUILD)
    assert first["pressed"] == ["umc202hd"] and first["tag"] == "Build: UMC202HD"
    assert "build=" not in page.url
    for key, build in zip(BUILD_KEYS, BUILDS.values(), strict=True):
        use_build(page, key)
        found = page.evaluate(STATE_OF_BUILD)
        assert found == {
            "audio": build.audio.value,
            "hubBuild": "breadboard",
            "paths": "".join(sorted(build.paths)),
            "tag": f"Build: {build.title}",
            "pressed": [key],
        }
        assert set(page.evaluate(SHOWN, SPECIAL)) == BUILD_PARTS[key], key
        # One plug for the piezo, in one place.
        plugs = page.evaluate(
            "() => [...new Set(window.__AMH5__.wires.filter((w) => w.mesh.visible).flatMap((w) => [w.from, w.to]).filter((e) => /^hub_[bc]/.test(e)).map((e) => e[4]))]"
        )
        assert plugs == [build.piezo_path.lower()]
        prints = page.evaluate(
            "() => [...window.__AMH5__.printOf].filter(([g]) => g.visible).map(([, id]) => id)"
        )
        wanted = {
            "cradle_shell" if p == "phone_cradle" else "cradle_hatch" if "hatch" in p else p
            for p in build.prints
        }
        assert set(prints) == wanted - {"sensor_jig"}, key


@pytest.mark.still
def test_only_build_two_is_marked_not_recommended(page) -> None:
    page.click("#build-tag")
    for key, build in zip(BUILD_KEYS, BUILDS.values(), strict=True):
        against = key == "uca222-esp32"
        assert bool(build.not_recommended) == against
        button = page.locator(f"[data-build={key}]")
        assert ("Not recommended" in button.inner_text()) == against, key
        button.click()  # it can still be chosen
        tag = page.locator("#build-tag")
        assert tag.inner_text() == f"Build: {build.title}"
        assert ("Not recommended" in tag.get_attribute("data-tip")) == against, key


@pytest.mark.still
def test_only_a_mix_of_paths_is_custom_and_a_build_or_reset_ends_it(page) -> None:
    press(page, "[data-hub=soldered]")  # the hub's board and the ESP32 board belong to every build
    press(page, "[data-esp=devkitc]")
    settle(page)
    assert page.evaluate(STATE_OF_BUILD)["pressed"] == ["umc202hd"]
    use_build(page, "uca222-card")
    assert page.evaluate(STATE_OF_BUILD)["hubBuild"] == "soldered"  # and stay as they were chosen
    for path, on in (("S", False), ("C", True)):
        press(page, "#reset")
        settle(page)
        assert page.evaluate(STATE_OF_BUILD)["hubBuild"] == "breadboard"
        set_path(page, path, on)
        found = page.evaluate(STATE_OF_BUILD)
        assert found["pressed"] == [] and found["tag"] == "Build: Custom", path
        use_build(page, "umc202hd")  # the same build again: whole
        assert page.evaluate(STATE_OF_BUILD)["tag"] == "Build: UMC202HD"
    use_build(page, "umc404hd")
    press(page, "#reset")
    settle(page)
    assert page.evaluate(STATE_OF_BUILD)["pressed"] == ["umc202hd"]
    # The tag opens the menu it belongs to.
    page.click("#build-tag")
    assert page.locator("#menu-wiring").is_visible()


@pytest.mark.still
def test_every_build_and_a_custom_mix_survive_a_reload(page) -> None:
    for key in BUILD_KEYS:
        use_build(page, key)
        before = page.evaluate(STATE_OF_BUILD)
        reload(page)
        assert page.evaluate(STATE_OF_BUILD) == before, key
        assert ("build=" in page.url) == (key != BUILD_KEYS[0])
    use_build(page, "umc202hd")
    show_path_c(page, True)
    press(page, "[data-hub=soldered]")
    set_path(page, "P", False)
    before = page.evaluate(STATE_OF_BUILD)
    assert before["tag"] == "Build: Custom"
    reload(page)
    assert page.evaluate(STATE_OF_BUILD) == before
    # Written out in full, so that it does not lean on today's defaults.
    assert all(part in page.url for part in ("audio=two", "hub=soldered", "paths=ac", "hide=p"))


@pytest.mark.still
@pytest.mark.parametrize(
    ("link", "audio", "hub", "paths"),
    [
        ("audio=one", "one_box", "breadboard", "ABPS"),
        ("audio=small&hub=breadboard", "small_box", "breadboard", "ABPS"),
        ("audio=small&hub=soldered&paths=ac", "small_box", "soldered", "ACPS"),
        ("audio=one&hub=soldered&paths=ab&hide=s", "one_box", "soldered", "ABP"),
        ("build=uca222-esp32&hub=soldered", "small_box", "soldered", "ACPS"),
        ("build=__proto__&audio=constructor&hub=x", "two_input", "breadboard", "ABPS"),
    ],
)
def test_explicit_links_keep_their_meaning(page, link, audio, hub, paths) -> None:
    page.goto(f"{page.url.split('?')[0]}?debug=1&{link}")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    found = page.evaluate(STATE_OF_BUILD)
    assert (found["audio"], found["hubBuild"], found["paths"]) == (
        audio,
        hub,
        "".join(sorted(paths)),
    )


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_no_build_has_a_wire_through_a_part(page, rig) -> None:
    use_rig(page, rig)
    for key in BUILD_KEYS:
        use_build(page, key)
        assert page.evaluate(WIRE_COLLISIONS)["bad"] == [], key
        assert page.evaluate(TIGHT_BENDS, [MIN_WIRE_BEND_MM, MIN_CABLE_BEND_MM]) == [], key
        assert page.evaluate(WIRE_GAPS)["worst"] < 0.1, key
        if rig == "cradle":
            assert page.evaluate("window.__AMH5__.checkClearance().contacts") == [], key


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam"])
@pytest.mark.parametrize("setup", ["two_input", "one_box", "small_box"])
def test_hub_can_be_a_breadboard_or_a_soldered_board(page, rig, setup) -> None:
    use_rig(page, rig)
    use_audio(page, setup)
    trial = {"hub_breadboard", "hub_jumpers"}
    assert not trial & build_hub(page, "soldered")
    parts = build_hub(page, "breadboard")
    assert trial | {"f1", "r10", "sensor_connector"} <= parts
    # The thicker board lifts everything on it, and every wire still meets its pin.
    assert page.evaluate(WIRE_GAPS)["worst"] < 0.1
    assert page.evaluate(WIRE_COLLISIONS)["bad"] == []
    reload(page)
    assert trial <= set(page.evaluate(IN_SCENE)["parts"])


PRINT_BOXES = """() => {
  const A = window.__AMH5__, V = new A.THREE.Vector3(), feet = {}, box = {}, one = new A.THREE.Box3();
  A.world.updateMatrixWorld(true);
  const scale = A.world.getWorldScale(V).x;
  // A small part counts with the print it belongs to.
  const NAMES = ['cradle_shell', 'cradle_arm', 'cradle_hatch', 'electronics_base', 'hub_tray', 'esp32_tray', 'path_c_tray', 'button_pod', 'mixer_tray', 'card_tray', 'sensor_jig'];
  A.interactables.forEach((o) => {
    let owner = o; while (owner && !A.printOf.has(owner)) owner = owner.parent;
    if (!owner || !['ExtrudeGeometry', 'BoxGeometry', 'CylinderGeometry'].includes(o.geometry.type)) return;
    const id = A.printOf.get(owner);
    if (o.userData.compId === 'cradle_feet') feet[id] = (feet[id] ?? 0) + 1;
    one.setFromObject(o); one.min.divideScalar(scale); one.max.divideScalar(scale);
    (box[id] ??= new A.THREE.Box3()).union(one);
  });
  return { feet, box: Object.fromEntries(NAMES.map((n) => [n, [box[n].min.toArray(), box[n].max.toArray()]])) };
}"""


def gap_between(a, b) -> float:
    """Distance between two boxes given as [min, max]."""
    return math.hypot(*(max(b[0][k] - a[1][k], a[0][k] - b[1][k], 0) for k in range(3)))


def test_every_print_stands_clear_of_the_cradle_on_its_own_feet(page) -> None:
    seen = page.evaluate(PRINT_BOXES)
    assert seen["feet"] == {
        "cradle_shell": 4,
        "electronics_base": 4,
        "button_pod": 4,
        "mixer_tray": 4,
        "card_tray": 4,
    }
    boxes = seen["box"]
    standing = ("electronics_base", "button_pod", "mixer_tray", "card_tray")
    for a, b in itertools.combinations(standing, 2):
        assert gap_between(boxes[a], boxes[b]) >= 10, (a, b)
    for name in (*standing, "hub_tray", "esp32_tray", "path_c_tray"):
        assert gap_between(boxes["cradle_shell"], boxes[name]) >= 10, name
    base = gap_between(boxes["cradle_shell"], boxes["electronics_base"])
    assert base == pytest.approx(CRADLE.cradle_gap_mm - CRADLE.wire_rail_mm[1], abs=0.05)
    # Each print is drawn at the size the parts list and the print bed check use.
    names = dict.fromkeys(standing, 0) | {"cradle_arm": 0, "sensor_jig": 0.6}
    for name, slack in names.items():
        low, high = boxes[name]
        long, wide = CRADLE.modules_mm[name]
        assert [high[2] - low[2], high[0] - low[0]] == pytest.approx([long, wide], abs=slack + 0.05)
    long = boxes["cradle_shell"][1][2] - boxes["cradle_shell"][0][2]
    assert long == pytest.approx(CRADLE.modules_mm["phone_cradle"][0], abs=0.05)


def test_explode_moves_every_print_apart(page) -> None:
    before = page.evaluate(PRINT_BOXES)["box"]
    set_explode(page, 100)
    after = page.evaluate(PRINT_BOXES)["box"]
    for name, (low, _) in before.items():
        assert math.dist(low, after[name][0]) > 10, name
    names = list(after)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            assert gap_between(after[a], after[b]) > 3, (a, b)
    set_explode(page, 0)
    for name, ends in page.evaluate(PRINT_BOXES)["box"].items():
        for end, start in zip(ends, before[name], strict=True):
            assert end == pytest.approx(start, abs=0.2), name


@pytest.mark.parametrize("setup", ["two_input", "one_box"])
def test_nothing_of_the_sound_card_stays_behind(page, setup) -> None:
    use_audio(page, setup)
    left_over = """() => { const A = window.__AMH5__; return A.interactables.filter((o) => {
      let inCard = false, shown = true;
      for (let p = o; p; p = p.parent) { shown &&= p.visible; inCard ||= p.children.some((c) => c.userData.compId === 'soundcard'); if (p.parent === A.world) break; }
      return inCard && shown; }).length; }"""
    assert page.evaluate(left_over) == 0


def test_shell_off_hides_every_print(page) -> None:
    use_build(page, "uca222-card")
    prints = "() => [...window.__AMH5__.printOf.keys()].filter((g) => g.visible).length"
    assert page.evaluate(prints) == 9  # the jig is away
    press(page, "[data-shell='0']")
    settle(page)
    assert page.evaluate(prints) == 0


def test_hatch_lies_in_its_sloped_seat_and_the_slot_is_open(page) -> None:
    found = page.evaluate(
        """() => {
          const A = window.__AMH5__, { solids, channel, outerX, hatch, shell } = A.cradle;
          // Anything of the shell in the slot, from the top of the rail upwards.
          const inSlot = solids.filter(({ box: b }) => b.min.x < -outerX + 1 && b.max.x > -outerX - 9 && b.max.y > A.cradle.railTop + 0.01 && b.min.z < channel.zMax - 0.1 && b.max.z > channel.zMin + 0.1);
          const shapes = (group) => { const out = []; group.traverse((o) => { if (o.userData.solid) out.push(o.userData.solid); }); return out; };
          return { inSlot: inSlot.length, hatch: shapes(hatch), floor: shapes(shell).filter((s) => s.y1 <= 6.01) };
        }"""
    )
    assert found["inSlot"] == 0
    seat, plate, hook = found["hatch"]
    slope = CRADLE.hatch_ledge_mm
    # Three sides narrow upwards at 45°, so that the hatch cannot be pushed in; it is flush above and below.
    assert seat["y1"] - seat["y0"] == pytest.approx(slope)
    for i, way in ((0, 1), (1, -1), (3, -1)):
        assert (seat["top"][i] - seat["bottom"][i]) * way == pytest.approx(slope)
    assert (seat["y0"], plate["y1"]) == (CRADLE.foot_mm, CRADLE.foot_mm + CRADLE.floor_mm)
    # At the fourth it hooks over the floor, and cannot fall out there.
    assert hook["bottom"][2] - hook["top"][2] == pytest.approx(slope)
    under = [f for f in found["floor"] if f["top"][3] - f["bottom"][3] == pytest.approx(-slope)]
    assert len(under) == 1 and under[0]["bottom"][3] - hook["top"][2] > 1.5
    flange = [[0, seat["y0"], seat["bottom"][2]], [0, seat["y1"], seat["bottom"][3]]]
    # At the other end the two buttons, each held by its own screw to the cradle and not to the hatch.
    buttons = """(open) => {
      const A = window.__AMH5__, V = A.THREE.Vector3;
      A.cradle.turnButtons(open); A.scene.updateMatrixWorld(true);
      return A.cradle.hatchButtons.map((turn) => {
        const b = new A.THREE.Box3().setFromObject(turn.children[0], true), onShell = turn.parent === A.cradle.shell;   // without its screw
        return { min: b.min.divideScalar(A.MM).toArray(), max: b.max.divideScalar(A.MM).toArray(), onShell, x: turn.position.x };
      });
    }"""
    shut, turned = page.evaluate(buttons, 0), page.evaluate(buttons, 1)
    assert len(shut) == 2 and shut[0]["x"] * shut[1]["x"] < 0
    for closed, opened in zip(shut, turned, strict=True):
        assert closed["onShell"]
        assert min(closed["min"][1], opened["min"][1]) >= 0.9  # clear of the desk
        assert 0 <= flange[0][1] - closed["max"][1] < 0.2
        assert flange[1][2] - closed["min"][2] > 5  # well under the hatch
        assert opened["min"][2] > flange[1][2] + 0.5  # and quite clear of it
        # Open or shut, each stays under the cradle and away from its rubber feet.
        for b in (closed, opened):
            assert (
                b["max"][2] < PHONE.length_mm / 2 and max(map(abs, (b["min"][0], b["max"][0]))) < 34
            )


@pytest.mark.still
def test_cables_are_loose_and_far_from_the_buttons(page) -> None:
    for setup in ("two_input", "small_box", "one_box"):
        use_audio(page, setup)
        found = page.evaluate(
            """() => {
              const A = window.__AMH5__, V = A.THREE.Vector3, at = (o) => A.world.worldToLocal(o.getWorldPosition(new V()));
              A.scene.updateMatrixWorld(true);
              const caps = A.interactables.filter((o) => /^button_(sync|mark)$/.test(o.userData.compId)).map(at);
              const piezo = A.wires.filter((w) => w.mesh.visible && /^(PIEZO|MIC)/.test(w.net.name));
              let near = Infinity;
              piezo.forEach((w) => { for (let i = 0; i <= 300; i++) { const p = w.curve.getPoint(i / 300); caps.forEach((c) => { near = Math.min(near, p.distanceTo(c)); }); } });
              return { near, lead: A.cableLength('pod_lead') };
            }"""
        )
        assert found["near"] - 6 >= 20, setup  # from the edge of the cap
        low, high = CRADLE.button_pod_lead_mm
        assert low <= found["lead"] <= high


# The adapter as drawn: its pieces along its own length, how far the cable has to reach, and the
# nearest hard thing to the plug housing and to the bendy cable. *longer* stretches the cable, for
# adapters of another length, and moves the socket to where the hand would set it.
ADAPTER_AS_DRAWN = """async (longer) => {
  const A = window.__AMH5__, V = A.THREE.Vector3, size = (o) => { const b = new A.THREE.Box3().setFromObject(o); return b.getSize(new V()).divideScalar(A.MM).toArray(); };
  const socket = A.bench.adapterSocket, way = Math.sign(socket.position.z), rest = socket.position.z, cable = A.rig.adapter.cable_mm;
  A.rig.adapter.cable_mm = cable + longer; socket.position.z = rest + way * longer;
  A.invalidate();
  for (let i = 0; i < 3; i++) await new Promise(requestAnimationFrame);
  A.scene.updateMatrixWorld(true);
  const wire = A.wires.find((w) => w.net.name === 'AUDIO_OUT'), points = Array.from({ length: 121 }, (_, i) => wire.curve.getPoint(i / 120));
  const housing = new A.THREE.Box3().setFromObject(A.adapterHousing); housing.min.divideScalar(A.MM); housing.max.divideScalar(A.MM);
  const cradled = A.state.rig === 'cradle', hard = cradled ? A.cradle.solids.filter((s) => s.name !== 'pad') : [];
  const between = (a, b) => Math.hypot(...['x', 'y', 'z'].map((k) => Math.max(a.min[k] - b.max[k], b.min[k] - a.max[k], 0)));
  const out = {
    housing: size(A.adapterHousing), body: size(A.bench.adapterBody), cable: wire.curve.len.at(-1), across: 2 * wire.radius, gap: points[0].distanceTo(points.at(-1)),
    toCable: Math.min(...hard.flatMap((s) => points.map((p) => s.box.distanceToPoint(p) - wire.radius))), toHousing: Math.min(...hard.map((s) => between(s.box, housing))),
    socketY: A.world.worldToLocal(socket.getWorldPosition(new V())).y, bodyZ: Math.abs(socket.position.z), lowest: Math.min(...points.map((p) => p.y)) - wire.radius
  };
  A.rig.adapter.cable_mm = cable; socket.position.z = rest; A.invalidate();
  return out;
}"""


@pytest.mark.still
def test_the_adapter_is_drawn_as_measured_and_never_pulls(page) -> None:
    for rig in ("cradle", "foam", "desk"):
        use_rig(page, rig)
        for overall in (*ADAPTER.overall_range_mm, ADAPTER.overall_mm):
            longer = overall - ADAPTER.overall_mm
            seen = page.evaluate(ADAPTER_AS_DRAWN, longer)
            assert seen["cable"] == pytest.approx(ADAPTER.cable_mm + longer, abs=0.1), rig
            assert seen["across"] == ADAPTER.cable_diameter_mm
            low, high = ADAPTER.slack_range_mm
            assert low <= seen["cable"] - seen["gap"] <= high, (rig, overall)
            assert seen["lowest"] > 0, rig  # above the desk
            if rig == "cradle":
                # Only foam is near the adapter, and the socket lies level with the settled port.
                assert seen["toCable"] > 2 and seen["toHousing"] > 2, overall
                assert seen["socketY"] == pytest.approx(CRADLE.port_height_mm, abs=0.01)
        long, wide, thick = ADAPTER.housing_mm, ADAPTER.housing_width_mm, ADAPTER.housing_thick_mm
        assert seen["housing"] == pytest.approx([wide, thick, long], abs=0.1), rig
        assert seen["body"] == pytest.approx([7, 7, ADAPTER.body_mm], abs=0.1), rig
        middle = PHONE.length_mm / 2 + sum(ADAPTER.body_span_mm()) / 2
        assert seen["bodyZ"] == pytest.approx(middle, abs=0.1), rig
    use_rig(page, "cradle")
    assert page.evaluate(WIRE_COLLISIONS)["bad"] == []


def test_old_links_open_the_prints_that_replaced_them(page) -> None:
    address = page.url
    for old, new in (("bay_module", "electronics_base"), ("audio_tray", "mixer_tray")):
        page.goto(f"{address}&part={old}")
        page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
        assert page.evaluate("window.__AMH5__.state.selected") == new


@pytest.mark.still
def test_everything_visible_has_an_explanation(page) -> None:
    """Nothing in the scene may be left without a part of its own, and its full text."""
    seen = set()
    for rig in ("cradle", "foam", "desk"):
        use_rig(page, rig)
        for setup, path_c in SETUPS:
            use_audio(page, setup)
            show_path_c(page, path_c)
            nameless = page.evaluate(
                """() => {
                  const A = window.__AMH5__, bad = [];
                  A.world.traverseVisible((o) => {
                    const helper = o.isLine || o.parent?.type === 'ArrowHelper' || o.geometry?.type === 'SphereGeometry';
                    if (o.isMesh && !o.userData.compId && !helper) bad.push(o.geometry.type);
                  });
                  return bad;
                }"""
            )
            assert nameless == [], (rig, setup)
            seen |= set(page.evaluate(IN_SCENE)["parts"])
    seen |= build_hub(page, "breadboard")
    use_rig(page, "cradle")
    set_explode(page, 50)  # brings out the jig
    seen |= set(page.evaluate(IN_SCENE)["parts"])
    texts = page.evaluate(
        """async () => Object.fromEntries(Object.entries((await import('./js/components.js')).COMPONENT_DB)
              .map(([id, m]) => [id, [m.label, m.name, m.role, m.spec, m.buy, m.safety]]))"""
    )
    assert set(texts) - seen <= {"taptic", "magsafe", "keep_outs"}  # overlays, off by default
    assert [part for part, text in texts.items() if not all(text)] == []


def test_details_window_shows_wiring_and_leads_to_related_parts(page) -> None:
    page.evaluate("window.__AMH5__.select('button_sync')")
    page.click("#open-details")
    assert page.locator("#details").is_visible()
    wiring = page.locator("#details-wires").inner_text()
    assert "R14 → Pod pin 2 → SYNC button" in wiring
    for part in ("#details-role", "#details-spec", "#details-buy", "#details-check"):
        assert page.locator(part).inner_text()
    page.keyboard.press("5")  # shortcuts do nothing behind the window
    assert page.evaluate("window.__AMH5__.state.selected") == "button_sync"
    page.click("#details-links [data-part=pod_board]")
    assert page.locator("#details").is_hidden()
    assert page.locator("#card-name").inner_text() == "Pod board"
    page.click("#open-details")
    page.keyboard.press("Escape")
    assert page.locator("#details").is_hidden() and page.locator("#card").is_visible()


@pytest.mark.still
@pytest.mark.parametrize("width", [390, 1366])
def test_details_fit_the_screen_for_every_part(page, width) -> None:
    page.set_viewport_size({"width": width, "height": 700})
    problems = page.evaluate(
        """async () => {
          const { COMPONENT_DB } = await import('./js/components.js'), out = [], least = matchMedia('(pointer: coarse), (max-width: 899px)').matches ? 40 : 30, box = document.getElementById('details');
          const ids = [...Object.keys(COMPONENT_DB).filter((id) => !id.startsWith('wire')), 'net:SCK', 'net:PHONE_GND_ONE'];
          for (const id of ids) {
            window.__AMH5__.select(id);
            document.getElementById('open-details').click();
            const r = box.getBoundingClientRect();
            if (r.left < 0 || r.right > innerWidth || r.bottom > innerHeight || box.scrollWidth > box.clientWidth) out.push(id);
            box.querySelectorAll('button').forEach((b) => { const q = b.getBoundingClientRect(); if (q.width && (q.height < least || q.width < least)) out.push(`${id} small`); });
            box.close();
          }
          return out;
        }"""
    )
    assert problems == []


@pytest.mark.still
def test_audio_switch_swaps_the_boxes(page) -> None:
    one = ["jack_plugs", "umc404hd"]
    two = ["jack_plugs", "mixer_board", "mixer_sync_jack", "mixer_tray", "umc202hd"]
    card = ["cap_1uf", "card_holder", "card_tray", "soundcard", "trs_plug"]
    small = sorted([*card, "mixer_board", "mixer_tray", "rca_plugs", "uca222"])
    every = sorted({*one, *two, *small})
    for setup, parts in (("small_box", small), ("two_input", two), ("one_box", one)):
        use_audio(page, setup)
        assert page.evaluate(SHOWN, every) == parts, setup
    assert page.evaluate("window.__AMH5__.state.view") == "overview"
    use_audio(page, "small_box")
    page.evaluate("window.__AMH5__.select('umc404hd')")  # choosing a part brings its setup back
    settle(page)
    assert page.evaluate(SHOWN, every) == one
    # A part that two setups share leaves the setup as it is.
    use_audio(page, "small_box")
    page.evaluate("window.__AMH5__.select('mixer_board')")
    assert page.evaluate("window.__AMH5__.state.audio") == "small_box"
    page.evaluate("window.__AMH5__.select('umc404hd')")
    # A card for a part that the other setup lacks closes.
    use_audio(page, "small_box")
    assert page.locator("#card").is_hidden()


@pytest.mark.still
@pytest.mark.parametrize("part_of", range(4))
def test_keyboard_reaches_every_part(page, part_of) -> None:
    """Split in four, so that the quarters can run side by side."""
    page.locator("#open-mine").focus()
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    listed = page.evaluate(
        "[...document.querySelectorAll('[data-part]')].map((b) => b.dataset.part)"
    )
    clickable = page.evaluate(
        """[...new Set(window.__AMH5__.interactables.map(({ userData: u }) =>
              u.net && u.compId.startsWith('wire') ? `net:${u.net}` : u.compId))]"""
    )
    assert set(listed) == set(clickable)
    names = page.locator("#parts [data-part]").all_text_contents()
    assert len(set(names)) == len(names)
    assert page.evaluate("document.activeElement.id") == "parts-find"
    page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.dataset.part") == listed[0]
    for part in listed[part_of::4]:  # including parts of other rigs and of Path C
        press(page, f'#parts [data-part="{part}"]')
        assert page.evaluate("window.__AMH5__.state.selected") == part
        settle(page)
        name = part if not part.startswith("net:") else None
        if name:
            assert page.evaluate(SHOWN, [name]) == [name]


def test_every_control_has_a_name_and_a_state(page) -> None:
    problems = page.evaluate(
        """() => [...document.querySelectorAll('button')].filter((b) => {
          const name = (b.getAttribute('aria-label') ?? b.textContent).trim();
          const stateful = b.matches('[data-rig], [data-view], [data-path], [data-toggle], [data-shell], [data-audio], [data-labels], #sound');
          return !/\\w/.test(name) || (stateful && !['true', 'false'].includes(b.getAttribute('aria-pressed')));
        }).map((b) => b.outerHTML)"""
    )
    assert problems == []


def test_peak_is_held_and_live_value_returns_to_zero(page) -> None:
    page.click("#dock-toggle")
    page.click("[data-trigger=click]")
    page.wait_for_function("document.getElementById('event-name').textContent === 'Idle'")
    settle(page)
    peak = page.locator("#peak-value").inner_text()
    assert 1.5 < float(peak.split()[0]) < 2.2
    assert page.locator("#live-value").inner_text() == "0.0 g"
    page.wait_for_timeout(500)
    assert page.locator("#peak-value").inner_text() == peak
    use_rig(page, "desk")  # a cradle trace must not pass for a desk one
    assert page.locator("#peak-value").inner_text() == "0.00 g"
    assert page.evaluate("Math.max(...window.__AMH5__.recorder.mems[0].map(Math.abs))") < 0.05


def test_nothing_is_drawn_while_idle(page) -> None:
    frames = "window.__AMH5__.frames"
    settle(page)
    before = page.evaluate(frames)
    page.wait_for_timeout(500)
    assert page.evaluate(frames) == before
    page.keyboard.press("Space")
    settle(page)
    assert page.evaluate(frames) > before + 1
    after = page.evaluate(frames)
    page.wait_for_timeout(400)
    assert page.evaluate(frames) == after


def test_rounding_in_the_camera_target_does_not_redraw(page) -> None:
    settle(page)
    before = page.evaluate("window.__AMH5__.frames")
    page.evaluate(
        """() => { const { controls } = window.__AMH5__;
          controls.target.x += 1e-14; controls.dispatchEvent({ type: 'change' }); }"""
    )
    page.wait_for_timeout(300)
    assert page.evaluate("window.__AMH5__.frames") == before


def test_dragging_stops_a_camera_move_and_clears_the_view(page) -> None:
    page.keyboard.press("3")
    page.wait_for_timeout(100)
    page.mouse.move(300, 400)
    page.mouse.down()
    page.wait_for_timeout(50)
    held = "() => window.__AMH5__.controls.target.toArray()"
    first = page.evaluate(held)
    page.wait_for_timeout(250)
    assert page.evaluate(held) == pytest.approx(first, abs=1e-6)
    page.mouse.move(360, 420, steps=4)
    page.mouse.up()
    assert page.locator("[data-view][aria-pressed=true]").count() == 0


def test_address_restores_the_view(page) -> None:
    use_rig(page, "foam")
    use_audio(page, "one_box")
    set_path(page, "C", True)
    set_path(page, "S", False)
    press(page, "[data-labels=all]")
    press(page, "[data-toggle=showKeepOuts]")
    set_explode(page, 40)
    page.click("#dock-toggle")
    page.evaluate("window.__AMH5__.select('net:ADC')")
    page.wait_for_function("location.search.includes('part=')")
    page.reload()
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    state = page.evaluate("window.__AMH5__.state")
    assert (state["rig"], state["selected"], state["explodeTarget"]) == ("foam", "net:ADC", 0.4)
    assert state["paths"] == {"A": True, "B": False, "C": True, "P": True, "S": False}
    assert (state["audio"], state["labels"]) == ("one_box", "all")
    assert state["showKeepOuts"] and state["dockOpen"]
    assert page.locator("#card-name").inner_text() == "ADC wire"
    press(page, "#reset")
    page.wait_for_function("location.search === '?debug=1'")


def test_bad_address_values_are_ignored(page) -> None:
    page.goto(page.url + "&rig=__proto__&part=constructor&view=x&shell=9&explode=-4&paths=")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    state = page.evaluate("window.__AMH5__.state")
    assert (state["rig"], state["selected"], state["shellOpacity"]) == ("cradle", None, 1)


# --- The build tour ---

# The parts that are drawn, and whether the phone is turned over.
IN_SCENE = """() => {
  const A = window.__AMH5__, shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  A.scene.updateMatrixWorld(true);
  const parts = new Set(A.interactables.filter(shown).map((o) => o.userData.compId));
  const wires = A.wires.filter((w) => shown(w.mesh)).map((w) => `${w.from}>${w.to}`);
  const up = new A.THREE.Vector3(0, 1, 0).transformDirection(A.phone.matrixWorld).y;
  return { parts: [...parts], wires, rig: A.state.rig, faceDown: up < 0 };
}"""

# The steps of the chosen build, as data.
STEPS = """async () => { const { stepsOf, textOf } = await import('./js/build-tour.js'), S = window.__AMH5__.state;
  return stepsOf(S).map((s) => ({ ...s, adds: s.adds.flat(), alone: s.alone ?? null, look: null, text: textOf(s.text, S), check: textOf(s.check, S) ?? null })); }"""

# Prints that a part goes through on its way in, looked up in thirty moments of the step's animation. What touches
# at the end as well, such as a peg in its hole, does not count.
ARRIVALS = """async () => {
  const A = window.__AMH5__, V = A.THREE.Vector3, S = A.state, bad = {};
  const { sceneOfStep, thingsOf } = await import('./js/arrive.js'), { placeMovingParts } = await import('./js/rig.js'), { stepsOf } = await import('./js/build-tour.js');
  const step = stepsOf(S).find((s) => s.id === S.step), scene = sceneOfStep(step), last = scene.fx(scene.seconds), leaving = step.takes.length && !step.adds.length;
  if ((last.arrive ?? []).some(([, left]) => left !== (leaving ? 1 : 0)) || (step.swing && last[step.swing] !== 0)) bad['does not end on the still'] = 1;
  if (leaving) return bad;
  const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  const frame = (fx) => { S.fx = fx; placeMovingParts({ x: 0, y: 0, z: 0 }); A.scene.updateMatrixWorld(true); };
  const inside = (s, { x, y, z }) => {
    const e = 0.06, t = (y - s.y0) / (s.y1 - s.y0), m = e / (s.y1 - s.y0);
    if (t <= m || t >= 1 - m) return false;
    if (s.round) return Math.hypot(x - s.round.x, z - s.round.z) < s.round.radius - e;
    const [x0, x1, z0, z1] = s.bottom.map((v, i) => v + (s.top[i] - v) * t);
    return x > x0 + e && x < x1 - e && z > z0 + e && z < z1 - e && !s.holes.some((h) => (h.r ? Math.hypot(x - h.x, z - h.z) < h.r + e : Math.abs(x - h.x) < h.w / 2 + e && Math.abs(z - h.z) < h.d / 2 + e));
  };
  const roots = new Set([...step.adds.flat(), ...(step.moves ?? [])].flatMap((key) => thingsOf(key).solids));
  const moves = (o) => { for (let p = o; p; p = p.parent) if (roots.has(p)) return true; return false; };
  frame({});
  const solids = [], pieces = [];
  A.printOf.forEach((id, group) => group.traverse((o) => { if (o.userData.solid && shown(o)) solids.push({ id, s: o.userData.solid, group: o.parent, moving: moves(o) }); }));
  A.interactables.forEach((o) => {
    if (!o.isMesh || o.isInstancedMesh || !shown(o) || /Plane|Tube/.test(o.geometry.type) || o.userData.nameOf || o.userData.link) return;
    const moving = moves(o), at = o.geometry.attributes.position, index = o.geometry.index, points = [];
    if (!moving && !o.userData.solid) return;
    for (let i = 0; i < at.count; i += Math.max(1, Math.floor(at.count / 260))) points.push(new V().fromBufferAttribute(at, i));
    if (index) for (let i = 0; i < index.count; i += 3 * Math.max(1, Math.floor(index.count / 900))) {
      const [a, b, c] = [0, 1, 2].map((k) => new V().fromBufferAttribute(at, index.getX(i + k)));
      points.push(a.clone().add(b).multiplyScalar(0.5), b.clone().add(c).multiplyScalar(0.5), a.clone().add(b).add(c).divideScalar(3));
    }
    pieces.push({ o, points, moving, own: o.userData.compId });
  });
  const look = () => {
    const seen = new Set(), v = new V(), b = new A.THREE.Box3(), c = new A.THREE.Box3();
    pieces.forEach(({ o, points, moving, own }) => {
      b.setFromObject(o);
      solids.forEach(({ id, s, group, moving: other }) => {
        if (moving === other || own === id) return;
        c.min.set(Math.min(s.bottom[0], s.top[0]), s.y0, Math.min(s.bottom[2], s.top[2])); c.max.set(Math.max(s.bottom[1], s.top[1]), s.y1, Math.max(s.bottom[3], s.top[3]));
        if (!c.applyMatrix4(group.matrixWorld).intersectsBox(b)) return;
        const into = group.matrixWorld.clone().invert().multiply(o.matrixWorld);
        if (points.some((p) => inside(s, v.copy(p).applyMatrix4(into)))) seen.add(`${own} in ${id}`);
      });
    });
    return seen;
  };
  const rest = look();
  for (let i = 0; i <= 30; i++) { frame(scene.fx(scene.seconds * i / 30)); look().forEach((what) => { if (!rest.has(what)) (bad[what] ??= []).push(+(scene.seconds * i / 30).toFixed(2)); }); }
  frame({});
  return bad;
}"""

# How much of what a step adds lies outside the free part of the window, and how large it is there, in pixels.
FRAMED = """async () => {
  const A = window.__AMH5__, V = A.THREE.Vector3, S = A.state, { thingsOf } = await import('./js/arrive.js'), { stepsOf } = await import('./js/build-tour.js');
  const step = stepsOf(S).find((s) => s.id === S.step), f = A.freeArea(), out = {}, v = new V(), px = [Infinity, Infinity, -Infinity, -Infinity];
  const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  A.camera.updateMatrixWorld();
  [...step.adds.flat(), ...(step.moves ?? [])].filter((key) => !/laptop/.test(key)).forEach((key) => {   // the laptop's cables lead out of the picture
    const { solids, tubes } = thingsOf(key);
    [...solids, ...tubes].forEach((root) => root.traverse((o) => {
      if (!o.isMesh || !shown(o)) return;
      const at = o.geometry.attributes.position; let far = 0, all = 0;
      for (let i = 0; i < at.count; i += Math.max(1, Math.floor(at.count / 60))) {
        o.localToWorld(v.fromBufferAttribute(at, i)).project(A.camera);
        const x = (v.x * 0.5 + 0.5) * innerWidth, y = (-v.y * 0.5 + 0.5) * innerHeight;
        all++; if (x < f.x - 3 || x > f.x + f.w + 3 || y < f.y - 3 || y > f.y + f.h + 3) far++;
        px[0] = Math.min(px[0], x); px[1] = Math.min(px[1], y); px[2] = Math.max(px[2], x); px[3] = Math.max(px[3], y);
      }
      if (far / all > 0.02) out[key] = +(far / all).toFixed(2);
    }));
  });
  return { out, size: px[2] > px[0] ? Math.max(px[2] - px[0], px[3] - px[1]) : null };
}"""

# Parts that come in more than once: the hub is built on the breadboard and then soldered, and the USB cable goes in for each test.
AGAIN = {"usb_cable", "esp32.USB>laptop.USB_1", "sensor_hub", "sensor_connector", "r1", "d3", "d4"}
AGAIN |= {"cap_1uf", "f1", "c2", "c3", "r10", "r11", "r12", "r13"}


def open_step(page, step: str) -> None:
    """Open the tour at this step, as a link to it does."""
    page.evaluate("(id) => import('./js/ui.js').then((ui) => ui.openTour(id))", step)
    settle(page)


def go_to(page, index: int) -> None:
    """The step with this number, counted from 0."""
    page.evaluate("(i) => import('./js/ui.js').then((ui) => ui.showStep(i))", index)
    settle(page)


@pytest.mark.still
@pytest.mark.parametrize("build", BUILD_KEYS)
def test_the_tour_brings_in_everything_and_ends_on_the_whole_rig(page, build) -> None:
    use_build(page, build)
    build_hub(page, "soldered")
    whole = page.evaluate(IN_SCENE)
    steps = page.evaluate(STEPS)
    # In the data: every part, piece and wire once, but for those that are taken away and come back.
    added = [key for step in steps for key in step["adds"]]
    twice = {key.removeprefix("wire:") for key in added if added.count(key) > 1}
    hub_wires = {key for key in twice if key.startswith("esp32.") or ">esp32." in key}
    assert twice - hub_wires <= AGAIN, twice
    there: set[str] = set()
    for step in steps:
        assert not there & set(step["adds"]), step["id"]  # nothing comes in that is there already
        assert set(step["takes"]) <= there, step["id"]
        there = (there - set(step["takes"])) | set(step["adds"])
    # In the scene: nothing before its time, and the whole rig at the end.
    seen: set[str] = set()
    for i, step in enumerate(steps):
        go_to(page, i)
        scene = page.evaluate(IN_SCENE)
        assert scene["rig"] == "cradle"
        assert scene["faceDown"] == bool(step.get("aside")), step["id"]
        now = set(scene["parts"]) | set(scene["wires"])
        if step.get("finished") or step["alone"] is not None:
            continue
        gone = seen - now - {"desk"}
        left = {key.removeprefix("wire:") for key in step["takes"]}
        assert not gone or left, (step["id"], gone)
        seen = now
    assert set(scene["parts"]) == set(whole["parts"]) and set(scene["wires"]) == set(whole["wires"])
    # Every print of the build is among the parts that were added.
    prints = next(b.prints for name, b in BUILDS.items() if name.value == build)
    needed = {PRINTS[key].part for key in prints}
    assert needed <= set(added)


@pytest.mark.still
@pytest.mark.parametrize("half", range(2))
@pytest.mark.parametrize("build", BUILD_KEYS)
def test_every_step_is_clean_and_in_sight(page, build, half) -> None:
    """In halves, so that they can run side by side. The two halves also use the two other boards."""
    use_build(page, build)
    use_board(page, list(ESP32_BOARDS)[half + 1])
    steps = page.evaluate(STEPS)
    middle = len(steps) // 2
    for i in range(middle) if half == 0 else range(middle, len(steps)):
        go_to(page, i)
        name = steps[i]["id"]
        through = page.evaluate(ARRIVALS)
        if name == "esp32":  # it clicks past the two hooks that hold it
            assert set(through) <= {"esp32 in esp32_tray"} and len(sum(through.values(), [])) <= 2
        else:
            assert through == {}, name
        framed = page.evaluate(FRAMED)
        assert framed["out"] == {}, name
        assert framed["size"] is None or framed["size"] > 40, name
        assert page.evaluate(WIRE_COLLISIONS)["bad"] == [], name
        assert page.evaluate(WIRE_GAPS)["worst"] is None or page.evaluate(WIRE_GAPS)["worst"] < 0.1
        clear = page.evaluate("window.__AMH5__.checkClearance()")
        assert clear is None or clear["contacts"] == [], name


@pytest.mark.still
@pytest.mark.parametrize("build", BUILD_KEYS)
def test_every_step_says_one_thing_and_opens_a_drawing(page, build) -> None:
    use_build(page, build)
    steps = page.evaluate(STEPS)
    assert 60 <= len(steps) <= 90
    assert len({step["id"] for step in steps}) == len(steps)
    files = {name.removesuffix(".svg") for name in schematic_files()}
    for step in steps:
        assert len(step["title"]) <= 26, step["title"]
        assert len(step["text"].split()) <= 45, step["id"]
        assert step["check"] is None or len(step["check"].split()) <= 18, step["id"]
        assert step["drawing"] in files, (step["id"], step["drawing"])
        assert not [word for word in ("undefined", "NaN", "null") if word in step["text"]], step[
            "id"
        ]
    # The holes and pins that it names are those of the layouts and the netlist.
    by_id = {step["id"]: step["text"] for step in steps}
    layout = BOARD_LAYOUTS["hub"]
    for part in layout.parts:
        if part.name in by_id and part.part == "resistor":
            assert " and ".join(part.legs.values()) in by_id[part.name]
    assert "orange wire to GPIO 12 (J1-18)" in by_id["wire-sck"]
    assert "hole i3" in by_id["wire-sck"]
    # Build 2 opens with a word of warning.
    assert ("not recommended" in by_id["meet"]) == (build == "uca222-esp32")


def pose_of(page) -> list[float]:
    """Where the camera is."""
    return page.evaluate(POSE)


def moves_on(page, read) -> bool:
    """Whether what *read* gives changes soon. A busy computer draws only a few pictures a second."""
    first = read(page)
    for _ in range(12):
        page.wait_for_timeout(250)
        if math.dist(first, read(page)) > 0.05:
            return True
    return False


def places(page) -> list[float]:
    """Where every part is."""
    return page.evaluate(
        "() => { const A = window.__AMH5__; A.scene.updateMatrixWorld(true); return A.interactables.flatMap((o) => [...o.matrixWorld.elements.slice(12, 15), o.geometry?.drawRange.count === Infinity ? 1 : 0]); }"
    )


@pytest.mark.parametrize(
    "names",
    [
        ("feet", "trays", "r12", "jumpers-a", "sync-in"),
        ("wire-sck", "power", "unplug", "solder-parts", "jig-off"),
        ("hatch", "lower", "plugs", "phone-lead", "usb"),
    ],
)
def test_a_step_plays_and_ends_exactly_on_its_still(page, names) -> None:
    still = {}
    page.emulate_media(reduced_motion="reduce")
    for name in names:
        open_step(page, name)
        still[name] = [places(page), page.evaluate(POSE), page.evaluate(IN_SCENE)]
    page.emulate_media(reduced_motion="no-preference")
    with_scenes(page)
    for name in names:
        page.evaluate("(id) => import('./js/ui.js').then((ui) => { ui.openTour(id); })", name)
        page.wait_for_function(
            "document.getElementById('view-play').getAttribute('aria-label') === 'Stop'"
        )
        assert moves_on(page, places), name
        page.wait_for_function(
            "document.getElementById('view-play').getAttribute('aria-label') === 'Play'"
        )
        settle(page)
        where, pose, scene = still[name]
        assert places(page) == pytest.approx(where, abs=1e-3), name
        assert page.evaluate(POSE) == pytest.approx(pose, abs=1e-2), name
        assert page.evaluate(IN_SCENE) == scene, name


def test_play_all_runs_the_tour_and_a_touch_stops_it(page) -> None:
    with_scenes(page)
    page.evaluate("import('./js/ui.js').then((ui) => { ui.openTour('r12'); })")
    page.wait_for_function("window.__AMH5__.state.step === 'r12'")
    page.click("#guide-play")
    assert page.locator("#guide-play").get_attribute("aria-pressed") == "true"
    page.wait_for_function("window.__AMH5__.state.step === 'r11'", timeout=30000)
    assert page.locator("#guide-title").inner_text().startswith("R11")
    page.click("#guide-play")
    settle(page)
    page.wait_for_timeout(2500)
    assert page.evaluate("window.__AMH5__.state.step") == "r11"
    assert page.locator("#guide-play").get_attribute("aria-pressed") == "false"
    # A step that is left halfway is complete at once, and so is one whose scene is stopped.
    page.evaluate("import('./js/ui.js').then((ui) => { ui.openTour('unplug'); })")
    page.wait_for_timeout(900)
    assert "hub_breadboard" in page.evaluate(IN_SCENE)["parts"]
    page.click("#guide-play")  # it runs on from there...
    page.click("#guide-play")  # ...and stops at once
    settle(page)
    assert "hub_breadboard" not in page.evaluate(IN_SCENE)["parts"]
    assert page.evaluate("window.__AMH5__.state.fx") == {}
    page.evaluate("import('./js/ui.js').then((ui) => { ui.openTour('unplug'); })")
    page.wait_for_timeout(900)
    page.click("#guide-next")
    settle(page)
    parts = page.evaluate(IN_SCENE)["parts"]
    assert "sensor_hub" in parts and "hub_breadboard" not in parts


@pytest.mark.still
def test_the_tour_is_still_for_those_who_ask_for_it(page) -> None:
    with_scenes(page)
    press(page, "#open-guide")
    for button in ("#guide-replay", "#guide-play"):
        assert page.locator(button).get_attribute("aria-disabled") == "true"
    page.click("#guide-next")
    assert page.evaluate("window.__AMH5__.state.fx") == {}


@pytest.mark.still
def test_the_tour_counts_the_prints_and_gives_way_to_a_card(page) -> None:
    # The first step counts the prints, also for a mix that is no build.
    counted = page.evaluate(
        """async () => { const { printsNow } = await import('./js/build-tour.js'), { rig } = window.__AMH5__;
          const of = (audio, C) => printsNow({ audio, paths: { C } });
          return { builds: Object.values(rig.builds).map((b) => [of(b.audio, b.piezo_path === 'C'), b.prints.length]), mix: of('two_input', true) }; }"""
    )
    assert all(shown == real for shown, real in counted["builds"]) and counted["mix"] == 11
    press(page, "#open-guide")
    assert "10 different prints" in page.locator("#guide-text").inner_text()
    page.locator("#guide-done").check()
    page.click("#guide-next")
    assert not page.locator("#guide-done").is_checked()
    page.click("#guide-back")
    assert page.locator("#guide-done").is_checked()
    # A part opened during the tour gives way to the tour again.
    page.evaluate("window.__AMH5__.select('piezo')")
    assert page.locator("#guide").is_hidden()
    page.keyboard.press("Escape")
    assert page.locator("#guide").is_visible() and page.locator("#card").is_hidden()
    # The last step finishes it, and everything is back.
    open_step(page, "sign")
    assert page.locator("#guide-next").inner_text() == "Finish"
    page.click("#guide-next")
    assert page.locator("#guide").is_hidden()
    assert page.evaluate("window.__AMH5__.state.focus") is None


@pytest.mark.still
def test_sensor_wires_come_with_their_plugs(page) -> None:
    drawn = """() => window.__AMH5__.wires.filter((w) => w.mesh.visible
      && /^(mems|piezo)/.test(/^(mems|piezo)/.test(w.from) ? w.from : w.to)).length"""
    for step, count in (("solder-wires", 0), ("jig-off", 0), ("lower", 0), ("plugs", 8)):
        open_step(page, step)
        assert page.evaluate(drawn) == count, step
    assert page.evaluate(WIRE_GAPS)["worst"] < 0.1


@pytest.mark.still
def test_the_tour_follows_the_build_and_opens_its_drawing(page) -> None:
    use_audio(page, "one_box")
    open_step(page, "piezo-lead")
    assert "input 3" in page.locator("#guide-text").inner_text()
    page.click("#guide-drawing")
    assert page.locator("#diagram-name").inner_text() == "Leads, build 4"
    page.keyboard.press("Escape")
    assert page.locator("#guide").is_visible()
    use_audio(page, "small_box")  # the same step, in the other build's words
    assert page.locator("#guide-title").inner_text() == "The piezo's lead"
    assert "sound card" in page.locator("#guide-text").inner_text()
    use_build(
        page, "uca222-esp32"
    )  # it has no such step: the tour goes to the start of its chapter
    assert page.evaluate("window.__AMH5__.state.step") == "unplug"
    # Closing the tour while the phone lies on its face puts it back in the cradle.
    open_step(page, "jig")
    assert page.evaluate(IN_SCENE)["faceDown"] is True
    press(page, "#guide [data-close]")
    settle(page)
    assert page.evaluate(IN_SCENE)["faceDown"] is False
    assert page.evaluate("window.__AMH5__.checkClearance().contacts") == []


@pytest.mark.still
@pytest.mark.parametrize("size", [(1366, 768), (1366, 560), (820, 1100), (390, 800)])
def test_tour_buttons_never_move(page, size) -> None:
    """Fast clicking must hit the same button on every step."""
    page.set_viewport_size({"width": size[0], "height": size[1]})
    press(page, "#open-guide")
    places = """() => ['guide-drawing', 'guide-back', 'guide-next', 'guide-replay', 'guide-play'].concat('close').map((id) => {
      const el = id === 'close' ? document.querySelector('#guide [data-close]') : document.getElementById(id), r = el.getBoundingClientRect();
      return [r.x, r.y, r.width, r.height].map(Math.round);
    })"""
    first = page.evaluate(places)
    drawing, back, next_, replay, play, close = first
    assert drawing[0] + drawing[2] <= back[0] and back[0] + back[2] <= next_[0]
    assert replay[0] + replay[2] <= play[0]
    assert close[0] - (next_[0] + next_[2]) >= 6  # room for a hasty click
    assert len({box[1] for box in (drawing, back, next_, close)}) == 1  # one row
    header = page.locator("#guide header")
    assert header.evaluate("e => e.scrollWidth <= e.clientWidth")
    count = int(page.locator("#guide-count").inner_text().split("/")[1])
    fits = """() => { const g = document.getElementById('guide'), r = g.getBoundingClientRect();
      return r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight && g.scrollWidth <= g.clientWidth; }"""
    for step in range(2, count + 1):
        page.mouse.click(next_[0] + next_[2] / 2, next_[1] + next_[3] / 2)
        assert page.locator("#guide-count").inner_text() == f"{step}/{count}"
        assert page.evaluate(places) == first, step
        assert page.evaluate(fits), step
    assert page.locator("#guide-next").inner_text() == "Finish"
    # Scrolling a long step leaves the buttons where they are.
    page.locator("#guide").evaluate("e => { e.scrollTop = 1000; }")
    assert page.evaluate(places)[:3] == first[:3]


def test_tour_header_fits_a_touch_laptop(touch_page) -> None:
    """Fingers get larger buttons there, but the panel is still at the side."""
    press(touch_page, "#open-guide")
    header = touch_page.locator("#guide header")
    assert header.evaluate("e => e.scrollWidth <= e.clientWidth")
    small = (
        "[...document.querySelectorAll('#guide button')].filter((b) => b.offsetHeight < 40).length"
    )
    assert touch_page.evaluate(small) == 0


@pytest.mark.still
def test_arrow_keys_step_through_the_tour(page) -> None:
    press(page, "#open-guide")
    count = page.locator("#guide-count")
    page.keyboard.press("ArrowLeft")
    assert count.inner_text() == "1/83"
    for step in range(2, 8):
        page.keyboard.press("ArrowRight")
        assert count.inner_text() == f"{step}/83"
    open_step(page, "sign")
    page.keyboard.press("ArrowRight")  # the end: the tour stays open
    assert count.inner_text() == "83/83" and page.locator("#guide").is_visible()
    page.keyboard.press("ArrowLeft")
    assert count.inner_text() == "82/83"
    page.evaluate("window.__AMH5__.select('esp32')")  # a card is open on top of the tour
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Escape")
    assert count.inner_text() == "82/83"


def test_the_tour_lowers_the_phone_and_gives_back_the_rig(page) -> None:
    use_rig(page, "desk")
    page.evaluate("window.__AMH5__.setPath('C', true)")
    open_step(page, "hatch")
    assert page.evaluate("window.__AMH5__.state.rig") == "cradle"
    heights = page.evaluate(
        """async () => {
          const A = window.__AMH5__, seen = [];
          document.getElementById('guide-next').click();
          for (let i = 0; i < 2000 && (i < 3 || !A.idle); i++) {
            await new Promise(requestAnimationFrame);
            seen.push(A.phone.parent.position.y);
          }
          return seen;
        }"""
    )
    assert heights[0] - heights[-1] > 40  # it starts well above the pads
    assert all(b <= a + 1e-6 for a, b in zip(heights, heights[1:], strict=False))
    assert page.evaluate("window.__AMH5__.checkClearance().contacts") == []
    press(page, "#guide [data-close]")
    settle(page)
    state = page.evaluate("window.__AMH5__.state")
    assert (state["rig"], state["hubBuild"], state["step"]) == ("desk", "breadboard", None)
    assert state["paths"] == {"A": True, "B": False, "C": True, "P": True, "S": True}
    # The tour builds the cradle rig, so choosing another one closes it.
    press(page, "[data-rig=cradle]")
    open_step(page, "solder-wires")
    assert page.evaluate("window.__AMH5__.state.hubBuild") == "soldered"
    assert page.locator("[data-hub=breadboard]").get_attribute("aria-disabled") == "true"
    press(page, "[data-rig=foam]")
    settle(page)
    state = page.evaluate("window.__AMH5__.state")
    assert (state["rig"], state["step"], state["missing"]) == ("foam", None, None)
    assert page.locator("#guide").is_hidden() and page.locator("#rail").is_hidden()


@pytest.mark.still
def test_a_link_opens_one_step_and_the_tour_reopens_where_it_was(page) -> None:
    open_step(page, "wire-btn-sync")
    before = [page.evaluate(what) for what in (POSE, IN_SCENE)]
    reload(page)
    assert "step=wire-btn-sync" in page.url and "cam=" not in page.url
    assert page.locator("#guide-title").inner_text() == "Yellow: GPIO 5"
    assert page.evaluate(POSE) == pytest.approx(before[0], abs=1e-3)
    assert page.evaluate(IN_SCENE) == before[1]
    page.keyboard.press("Escape")
    settle(page)
    assert "step=" not in page.url
    press(page, "#open-guide")
    assert page.evaluate("window.__AMH5__.state.step") == "wire-btn-sync"
    # Another build has a place of its own, and a step that nobody knows is the first.
    use_build(page, "umc404hd")
    press(page, "#guide [data-close]")
    open_step(page, "nonsense")
    assert page.locator("#guide-count").inner_text() == "1/79"


def test_breadboard_has_830_holes(page) -> None:
    rails = page.evaluate(
        """() => { const A = window.__AMH5__, m = new A.THREE.Matrix4(), by = {};
          for (let i = 0; i < A.bench.holeMesh.count; i++) {
            A.bench.holeMesh.getMatrixAt(i, m);
            const x = m.elements[12].toFixed(2); by[x] = (by[x] ?? 0) + 1;
          }
          return Object.values(by); }"""
    )
    assert sum(rails) == 830
    assert sorted(rails) == [50] * 4 + [63] * 10


def test_engine_pads_and_sensors_respond_on_one_clock(page) -> None:
    settle(page)  # a slow first frame after loading would swallow the short click
    seen = page.evaluate(
        """async () => {
          const A = window.__AMH5__, pad = A.cradle.pads[4], rest = pad.position.x, engine = A.lraMesh.position.x;
          A.triggerPulse('click');
          const most = { pad: 0, engine: 0, sensor: 0, shown: false, against: true };
          for (let i = 0; i < 30 && (i < 3 || A.recorder.event); i++) {
            await new Promise(requestAnimationFrame);
            const p = pad.position.x - rest, e = A.lraMesh.position.x - engine;
            if (Math.abs(p) > 0.02 && p * e > 0) most.against = false;
            most.pad = Math.max(most.pad, Math.abs(p)); most.engine = Math.max(most.engine, Math.abs(e));
            most.sensor = Math.max(most.sensor, A.memsBoard.material.emissiveIntensity);
            most.shown ||= A.lraMesh.visible;
          }
          return most;
        }"""
    )
    assert seen["pad"] > 0.1 and seen["engine"] > 0.5 and seen["sensor"] > 0.3
    assert seen["shown"] and seen["against"]
    page.wait_for_function("document.getElementById('event-name').textContent === 'Idle'")
    settle(page)
    assert page.evaluate("window.__AMH5__.lraMesh.visible") is False


# Fires an event and reads which wires carry it, once its signals are on their way.
FIRE = """async (type) => {
  const A = window.__AMH5__;
  A.triggerPulse(type);
  for (let i = 0; i < 600 && !A.flowing().some((f) => f.active); i++) await new Promise(requestAnimationFrame);
  const seen = A.flowing().map((f) => ({ ...f, least: f.dots ? f.least : null }));
  while (A.flowing().some((f) => f.active)) await new Promise(requestAnimationFrame);
  return seen;
}"""
#: The USB cable of an audio box also carries the piezo, where that box records it.
BOX_USB = {"two_input": "USB_UMC202", "small_box": "USB_UCA", "one_box": "USB_UMC"}


def phone_sound(seen) -> list[dict]:
    """The wires that the phone's sound travels along."""
    return [f for f in seen if "P" in f["carries"]]


@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_music_runs_from_the_phone_to_the_laptop(page, rig) -> None:
    use_rig(page, rig)
    for setup, path_c in SETUPS:
        use_audio(page, setup)
        show_path_c(page, path_c)
        seen = page.evaluate(FIRE, "music")
        chain = phone_sound(seen)
        assert all(f["active"] and f["dots"] for f in chain), (setup, chain)
        nets = {f["net"] for f in chain}
        mixer = {"PHONE_L", "PHONE_R", "MIX_L", "MIX_R", "R8", "R9"}
        after = {
            "two_input": mixer | {"PHONE_MIX_TWO", "USB_UMC202"},
            "small_box": mixer | {"PHONE_MIX", "USB_UCA"},
            "one_box": {"PHONE_L_ONE", "PHONE_R_ONE", "USB_UMC"},
        }
        assert nets == {"AUDIO_OUT"} | after[setup]
        # Dots stand clear of whatever they run along, jackets included, and grounds have none.
        assert min(f["least"] for f in seen if f["dots"]) > 0.8
        assert not [f for f in seen if "GND" in f["net"] and (f["active"] or f["dots"])]
        # The motion and the piezo are recorded too. Nobody presses a button.
        active = {f["net"] for f in seen if f["active"]}
        assert {"MISO", "USB_DATA", "NODE_A" if path_c else "PIEZO+"} <= {
            n.removesuffix("_ONE").removesuffix("_TWO") for n in active
        }
        assert not active & {"BTN_SYNC", "BTN_MARK", "PULSE", "LED", "3V3"}


def test_events_light_only_the_wires_that_carry_them(page) -> None:
    for setup, path_c in SETUPS:
        use_audio(page, setup)
        show_path_c(page, path_c)
        for event in ("click", "typing"):
            seen = page.evaluate(FIRE, event)
            lit = {f["net"] for f in phone_sound(seen) if f["active"]}
            piezo_in_box = setup != "small_box" and not path_c
            assert lit == ({BOX_USB[setup]} if piezo_in_box else set()), (setup, event)
            assert "MISO" in {f["net"] for f in seen if f["active"]}
        active = {f["net"] for f in page.evaluate(FIRE, "sync") if f["active"]}
        # Sync is a tap on the phone and a press of the button, together.
        lead = {"two_input": "SYNC_TWO", "one_box": "SYNC_ONE", "small_box": "SYNC_SMALL"}[setup]
        assert {"BTN_SYNC", "BTN_SYNC_S", "PULSE", "SYNC", lead, "MISO", "USB_DATA"} <= active
        assert ("PHONE_MIX_TWO" in active) == (setup == "two_input")
        assert BOX_USB[setup] in active
        assert not active & {"BTN_MARK", "AUDIO_OUT", "LED"}
    for setup in BOX_USB:
        use_audio(page, setup)
        set_path(page, "P", False)
        seen = page.evaluate(FIRE, "music")
        assert not [f for f in phone_sound(seen) if f["active"] and f["net"] != BOX_USB[setup]]
        # Input 1 of the UMC202HD still hears the sync lead, but no music.
        loudest = "window.__AMH5__.recorder.phone.reduce((a, v) => Math.max(a, Math.abs(v)), 0)"
        assert page.evaluate(loudest) < (0.01 if setup == "two_input" else 1e-9)


def test_the_sync_pulse_shows_where_it_shares_the_phones_input(page) -> None:
    page.click("#dock-toggle")
    top = "window.__AMH5__.recorder.phone.reduce((a, v) => Math.max(a, v), 0)"
    long = "window.__AMH5__.recorder.phone.reduce((n, v) => n + (v > 0.05), 0) / 48"
    for setup, volts in (("two_input", MIXER.sync_volts), ("small_box", 0), ("one_box", 0)):
        use_audio(page, setup)
        page.evaluate("window.__AMH5__.recorder.clear()")
        page.evaluate(FIRE, "sync")
        assert page.evaluate(top) == pytest.approx(volts, abs=0.005), setup
        assert page.evaluate(long) == pytest.approx(CONTROLS.sync_pulse_ms if volts else 0, abs=0.1)
        assert ("sync" in page.locator("#phone-note").inner_text()) == (setup == "two_input")


def test_phone_audio_has_its_own_trace(page) -> None:
    use_audio(page, "small_box")
    page.click("#dock-toggle")
    settle(page)
    assert page.locator("#phone-note").inner_text() == "Simulated"
    result = page.evaluate(
        """() => {
          const { signals, rig } = window.__AMH5__, rate = 48000;
          const crossings = (type, from, to) => { let n = 0, was = 0; for (let t = from; t < to; t += 1 / rate) { const v = type(t); if (v && was && v < 0 !== was < 0) n++; if (v) was = v; } return n / 2 / (to - from); };
          const phone = crossings((t) => signals.phoneSoundAt('music', t), 0.3, 0.4), haptic = crossings((t) => signals.eventAt('music', t, rig.simulation)[0], 0.3, 0.4);
          let level = 0; for (let t = 0; t < 1; t += 1 / rate) level = Math.max(level, Math.abs(signals.phoneSoundAt('music', t)));
          return { phone, haptic, level, quiet: ['click', 'typing', 'sync'].map((type) => signals.phoneSoundAt(type, 0.05)) };
        }"""
    )
    assert result["haptic"] == pytest.approx(SIMULATION.click_hz, rel=0.1)
    assert result["phone"] > 3 * result["haptic"]
    assert 0.2 < result["level"] < 0.5 and result["quiet"] == [0, 0, 0]
    set_path(page, "P", False)
    assert page.locator("#phone-note").inner_text() == "Not connected"


def test_a_take_lights_its_parts_one_by_one(page) -> None:
    lit = page.evaluate(
        "() => [0.1, 0.3, 0.8, 1.5, 2.1, 3.5].map((t) => window.__AMH5__.signals.signalsAt('take', t))"
    )
    assert lit == ["", "ABCS", "ABCP", "ABCP", "ABCS", ""]


def test_reduced_motion_lights_the_cables_without_dots(browser, page_url) -> None:
    context = browser.new_context(reduced_motion="reduce")
    page = context.new_page()
    page.goto(page_url)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    seen = page.evaluate(FIRE, "music")
    assert not [f for f in seen if f["dots"]]
    chain = [f for f in phone_sound(seen) if f["net"] not in ("R8", "R9")]
    assert chain and all(f["active"] and f["lit"] for f in chain)
    settle(page)
    glow = "Math.max(...window.__AMH5__.wires.map((w) => w.mesh.material.emissiveIntensity))"
    assert page.evaluate(glow) == 0
    context.close()


def test_reduced_motion_skips_moves_and_pulses(browser, page_url) -> None:
    context = browser.new_context(reduced_motion="reduce")
    page = context.new_page()
    page.goto(page_url)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    page.wait_for_timeout(200)
    moved = page.evaluate(
        """async () => {
          const A = window.__AMH5__, next = () => new Promise(requestAnimationFrame), out = [];
          A.select('esp32'); await next(); await next(); await next();
          const settled = A.camera.position.clone();
          for (let i = 0; i < 10; i++) await next();
          out.push(A.camera.position.distanceTo(settled));
          const x = A.phoneAssembly.position.x;
          A.triggerPulse('click');
          let shake = 0;
          for (let i = 0; i < 8; i++) { await next(); shake = Math.max(shake, Math.abs(A.phoneAssembly.position.x - x)); }
          return [...out, shake, A.recorder.peak()];
        }"""
    )
    assert moved[0] < 1e-3 and moved[1] == 0
    assert moved[2] > 1  # the trace itself is still recorded
    context.close()


def test_first_visit_moves_in_and_offers_three_ways_to_begin(browser, page_url) -> None:
    context = browser.new_context()
    page = context.new_page()
    outside = []
    page.on(
        "request",
        lambda r: (
            None if r.url.startswith(("http://127.0.0.1", "data:")) else outside.append(r.url)
        ),
    )
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(page_url.split("?")[0])
    page.wait_for_function("getComputedStyle(boot).display === 'none'")
    start = page.locator("#start")
    assert start.is_visible() and page.locator("#hint").inner_text() == ""
    assert page.locator(".side:visible, .menu:visible").count() == 0
    page.click("#start-look")
    assert start.is_hidden() and page.locator("#hint").inner_text() == "Tap a part"
    page.wait_for_timeout(300)
    page.reload()  # the second visit knows it
    page.wait_for_function("getComputedStyle(boot).display === 'none'")
    assert start.is_hidden() and page.locator("#hint").inner_text() == "Tap a part"
    page.click("#menu-more-button")
    page.click("#open-start")
    assert start.is_visible()
    page.click("#start-build")
    assert start.is_hidden() and page.locator("#guide").is_visible()
    assert outside == [] and errors == []  # everything is served from this site
    context.close()


@pytest.mark.parametrize("blocked", ["**/rig.json", "**/three.module.min.js", "**/js/ui.js"])
def test_missing_files_show_a_message_instead_of_spinning(browser, page_url, blocked) -> None:
    context = browser.new_context()
    page = context.new_page()
    page.route(blocked, lambda route: route.abort())
    page.goto(page_url)
    page.wait_for_selector("#boot.error", timeout=10_000)
    assert "load" in page.locator("#boot-msg").inner_text().lower()
    context.close()


POSE = """() => {
  const { camera, controls } = window.__AMH5__;
  return [...camera.position.toArray(), ...controls.target.toArray()];
}"""


def drag(page) -> None:
    """Turn the camera by hand."""
    page.mouse.move(300, 400)
    page.mouse.down()
    page.mouse.move(420, 380, steps=5)
    page.mouse.up()
    settle(page)


def test_closing_a_panel_returns_the_camera(page) -> None:
    page.keyboard.press("4")
    settle(page)
    named = page.evaluate(POSE)
    drag(page)
    moved = page.evaluate(POSE)
    assert moved != pytest.approx(named, abs=0.1)
    for opened in ("select('piezo')", "select('net:SCK')"):
        page.evaluate(f"window.__AMH5__.{opened}")
        settle(page)
        assert page.evaluate(POSE) != pytest.approx(moved, abs=0.1)
        page.evaluate("window.__AMH5__.select('laptop')")  # a second part, straight from the first
        settle(page)
        page.keyboard.press("Escape")
        settle(page)
        assert page.evaluate(POSE) == pytest.approx(moved, abs=1e-3)
    page.keyboard.press("3")  # a named view comes back with its highlight and its button
    settle(page)
    sensors = page.evaluate(POSE)
    page.evaluate("window.__AMH5__.select('esp32')")
    settle(page)
    page.keyboard.press("Escape")
    settle(page)
    assert page.evaluate(POSE) == pytest.approx(sensors, abs=1e-3)
    assert page.locator("[data-view=sensors]").get_attribute("aria-pressed") == "true"
    assert page.evaluate("window.__AMH5__.state.phoneOnly") is True


def test_tapping_the_desk_opens_nothing(page) -> None:
    settle(page)
    before = page.evaluate(POSE)
    bare = page.evaluate(
        """() => {   // a point on the desk with nothing in front of it
          const A = window.__AMH5__, ray = new A.THREE.Raycaster(), f = A.freeArea();
          const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
          const targets = A.interactables.filter(shown);
          for (let x = 60; x < innerWidth; x += 40) for (let y = f.y + 60; y < f.y + f.h - 60; y += 40) {
            ray.setFromCamera(new A.THREE.Vector2(x / innerWidth * 2 - 1, 1 - y / innerHeight * 2), A.camera);
            if (ray.intersectObjects(targets, false)[0]?.object.userData.compId === 'desk') return [x, y];
          }
        }"""
    )
    page.mouse.click(*bare)
    settle(page)
    assert page.evaluate("window.__AMH5__.state.selected") is None
    assert page.evaluate(POSE) == pytest.approx(before, abs=1e-3)
    press(page, "[data-part=desk]")  # still in the parts list
    assert page.locator("#card-name").inner_text() == "Desk"


def test_a_menu_stays_open_while_its_switches_are_used(page) -> None:
    page.click("[aria-controls=menu-wiring]")
    page.click("#menu-wiring [data-hub=soldered]")
    assert page.locator("#menu-wiring .switch, [data-path], [data-audio]").count() == 0
    # Each build names its paths, in the colours of the signals that run along them.
    paths = page.locator("#menu-wiring .paths")
    assert paths.all_inner_texts() == [
        f"Path A motion + Path {b.piezo_path} piezo" for b in BUILDS.values()
    ]
    colours = page.evaluate(
        """async () => { const { signalColours } = await import('./js/flow.js'), { THREE } = window.__AMH5__;
          return [...document.querySelectorAll('.paths b')].map((b) => [getComputedStyle(b).color, new THREE.Color(signalColours[b.textContent.at(-1)]).getStyle()]); }"""
    )
    assert len(colours) == 8
    assert all(a.replace(" ", "") == b.replace(" ", "") for a, b in colours)
    assert page.locator("#menu-wiring").is_visible()
    page.keyboard.press("Escape")
    assert page.locator("#menu-wiring").is_hidden()


def test_piezo_card_names_the_path_in_use(page) -> None:
    facts = page.locator("#card-facts")
    page.evaluate("window.__AMH5__.select('piezo')")
    assert "Path B" in facts.inner_text()
    show_path_c(page, True)  # while the card is open
    assert "Path C" in facts.inner_text() and "Path B" not in facts.inner_text()
    page.click("#open-details")
    assert "GPIO 4" in page.locator("#details-role").text_content()


def test_last_step_of_the_tour_shows_a_whole_take(page) -> None:
    page.evaluate("import('./js/ui.js').then((ui) => ui.openTour('sign'))")
    assert page.locator("#event-name").text_content() == "Sync, music, sync"
    settle(page)
    seen = page.evaluate(
        """() => {
          const r = window.__AMH5__.recorder, ring = r.mems[2], n = Math.round(r.window * r.memsRate);
          const taps = [];   // seconds before now at which Z jumps, in the part of the ring on screen
          for (let i = Math.max(0, r.memsCount - n); i < r.memsCount; i++) {
            const age = (r.memsCount - i) / r.memsRate;
            if (Math.abs(ring[i % ring.length]) > 1 && !(taps.at(-1) - age < 0.3)) taps.push(age);
          }
          const x = Math.max(...r.mems[0].map(Math.abs));
          return { taps, x, held: r.held };
        }"""
    )
    assert len(seen["taps"]) == 2
    assert seen["taps"][0] - seen["taps"][1] == pytest.approx(1.8, abs=0.05)
    assert seen["x"] > 1  # the haptics between the taps


def test_slow_machine_still_moves_the_camera_in_time(browser, page_url) -> None:
    context = browser.new_context(viewport={"width": 1366, "height": 768})
    page = context.new_page()
    page.add_init_script(  # 8 frames per second
        "window.requestAnimationFrame = (f) => setTimeout(() => f(performance.now()), 125);"
    )
    page.goto(page_url)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    took = page.evaluate(
        """async () => {
          const A = window.__AMH5__, next = () => new Promise(requestAnimationFrame);
          const from = A.camera.position.clone();
          const start = performance.now();
          window.dispatchEvent(new KeyboardEvent('keydown', { key: '4' }));
          let last = null, t = start;
          for (let same = 0; same < 4;) {
            await next();
            if (last && A.camera.position.distanceTo(last) < 1e-6) same++; else { same = 0; t = performance.now(); }
            last = A.camera.position.clone();
          }
          return { ms: t - start, moved: last.distanceTo(from) };
        }"""
    )
    assert took["moved"] > 1
    assert took["ms"] < 1500
    context.close()


def test_restored_graphics_look_the_same(page) -> None:
    settle(page)
    before = canvas_shot(page)
    page.evaluate(
        """async () => {
          const { renderer } = window.__AMH5__, canvas = renderer.domElement;
          const once = (name) => new Promise((done) => canvas.addEventListener(name, done, { once: true }));
          const lost = once('webglcontextlost'); renderer.forceContextLoss(); await lost;
          await new Promise((done) => setTimeout(done, 100));
          const back = once('webglcontextrestored'); renderer.forceContextRestore(); await back;
        }"""
    )
    settle(page)
    page.amh5_errors.clear()  # Three.js logs the loss itself
    assert changed_fraction(page, before, canvas_shot(page)) < 0.005


# The way the camera looks, and where it stands from its target, along the phone's own axes.
CAMERA_FROM = """() => {
  const A = window.__AMH5__, q = A.phone.getWorldQuaternion(new A.THREE.Quaternion()).invert();
  const v = A.camera.position.clone().sub(A.controls.target).normalize().applyQuaternion(q);
  return [v.x, v.z, -v.y];
}"""


def click_axis(page, name: str) -> None:
    """Press one ball of the orb where it is drawn."""
    x, y = page.evaluate(
        """(name) => {
          const text = [...document.querySelectorAll('#orb text')].find((t) => t.textContent === name);
          const r = text.getBoundingClientRect();
          return [r.x + r.width / 2, r.y + r.height / 2];
        }""",
        name,
    )
    page.mouse.click(x, y)
    settle(page)


@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_orb_looks_along_the_axes_of_the_phone(page, rig) -> None:
    use_rig(page, rig)
    page.keyboard.press("1")
    settle(page)
    up = "−Z" if rig == "cradle" else "Z"  # the phone lies the other way up on the foam
    near = ("Y", 1, 1) if rig == "cradle" else ("−Y", 1, -1)  # the one that faces the camera
    for name, axis, sign in [("X", 0, 1), near, (up, 2, -1 if rig == "cradle" else 1)]:
        page.keyboard.press("1")
        settle(page)
        click_axis(page, name)
        expected = [0, 0, 0]
        expected[axis] = sign
        assert page.evaluate(CAMERA_FROM) == pytest.approx(expected, abs=0.002), name
    # A second press on the same ball looks from the other side.
    click_axis(page, up)
    expected[2] *= -1
    assert page.evaluate(CAMERA_FROM) == pytest.approx(expected, abs=0.002)
    assert page.evaluate("window.__AMH5__.state.below") is True


def test_dragging_the_orb_turns_the_camera(page) -> None:
    before = page.evaluate(CAMERA_FROM)
    distance = "() => window.__AMH5__.camera.position.distanceTo(window.__AMH5__.controls.target)"
    far = page.evaluate(distance)
    box = page.locator("#orb").bounding_box()
    x, y = box["x"] + 46, box["y"] + 46
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 60, y, steps=6)
    page.mouse.up()
    settle(page)
    after = page.evaluate(CAMERA_FROM)
    assert math.dist(before, after) > 0.3
    assert after[2] == pytest.approx(before[2], abs=0.01)  # sideways only
    assert page.evaluate(distance) == pytest.approx(far, rel=0.01)
    assert page.locator("[data-view][aria-pressed=true]").count() == 0


def test_flat_view_has_no_perspective_and_can_be_undone(page) -> None:
    size = """() => {
      const A = window.__AMH5__, V = A.THREE.Vector3, at = A.controls.target;
      const right = new V().setFromMatrixColumn(A.camera.matrixWorld, 0), back = new V().setFromMatrixColumn(A.camera.matrixWorld, 2);
      const width = (depth) => { const p = at.clone().addScaledVector(back, depth); return p.clone().add(right).project(A.camera).x - p.project(A.camera).x; };
      return [width(5) / width(-5), width(0), A.camera.position.distanceTo(at)];
    }"""
    ratio, scale, distance = page.evaluate(size)
    assert ratio > 1.2  # nearer things look bigger
    page.keyboard.press("p")
    settle(page)
    flat_ratio, flat_scale, _ = page.evaluate(size)
    assert flat_ratio == pytest.approx(1, abs=0.03)
    assert flat_scale == pytest.approx(scale, rel=0.05)  # the subject nearly keeps its size
    page.evaluate("window.__AMH5__.select('button_sync')")  # framing and labels still work
    settle(page)
    assert "Sync button" in [label["text"] for label in page.evaluate(LABELS)]
    page.wait_for_function("location.search.includes('flat=1')")
    page.keyboard.press("Escape")
    page.keyboard.press("1")
    page.keyboard.press("p")
    settle(page)
    assert page.evaluate(size) == pytest.approx([ratio, scale, distance], rel=0.01)


@pytest.mark.parametrize("flat", [False, True])
def test_measuring_gives_the_real_distance(page, flat) -> None:
    page.keyboard.press("7")
    if flat:
        page.keyboard.press("p")
    page.keyboard.press("n")
    settle(page)
    # Two points on the glass, 40 mm apart across the phone and 100 mm along it.
    clicked = []
    for across, along in ((-20, -50), (20, 50)):
        x, y = page.evaluate(
            """([across, along]) => {
              const A = window.__AMH5__, V = A.THREE.Vector3;
              A.frontScreen.geometry.computeBoundingBox();
              const top = new A.THREE.Box3().setFromObject(A.frontScreen).max.y;
              const v = A.phone.localToWorld(new V(across, 0, along)); v.y = top; v.project(A.camera);
              return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight];
            }""",
            [across, along],
        )
        page.mouse.click(x, y)
        clicked.append((x, y))
    m = page.evaluate("window.__AMH5__.measured()")
    assert (abs(m["x"]), abs(m["y"])) == pytest.approx((40, 100), abs=0.6)
    assert abs(m["z"]) < 0.6
    assert m["total"] == pytest.approx(math.hypot(40, 100), abs=0.6)
    settle(page)
    assert f"{m['total']:.1f} mm" in page.locator("#measure-readout").inner_text()
    box = page.locator("#measure-readout").bounding_box()
    for x, y in clicked:  # the figure never covers the points it belongs to
        beside = max(box["x"] - x, x - box["x"] - box["width"])
        above = max(box["y"] - y, y - box["y"] - box["height"])
        assert max(beside, above) > 10
    assert page.locator("#card").is_hidden()  # a tap measures, and selects nothing
    page.keyboard.press("Escape")
    settle(page)
    assert page.locator("#measure-readout").is_hidden()
    assert page.evaluate("window.__AMH5__.measured()") is None


DRAWN = """() => [...new Set(window.__AMH5__.interactables.filter((o) => {
  if (![o.material].flat()[0].visible) return false;
  while (o) { if (!o.visible) return false; o = o.parent; }
  return true;
}).map((o) => o.userData.compId))].sort()"""


def test_show_only_hides_everything_else(page) -> None:
    settle(page)
    before = page.evaluate(DRAWN)
    page.evaluate("window.__AMH5__.select('mems')")
    page.click("#show-only")
    settle(page)
    assert page.evaluate(DRAWN) == ["mems"]
    assert page.locator("#show-only").get_attribute("aria-pressed") == "true"
    # What is hidden cannot be clicked: the corner shows the desk normally.
    page.mouse.click(200, 700)
    assert page.locator("#card-name").inner_text() != "Desk"
    page.keyboard.press("Escape")
    settle(page)
    assert page.evaluate(DRAWN) == before
    page.keyboard.press("i")
    assert page.locator("#hint").inner_text() == "Tap a part first"


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_every_view_keeps_the_phone_or_its_subject_in_frame(page, rig) -> None:
    use_rig(page, rig)
    subject = {
        "audio": "umc202hd",
        "buttons": "button_sync",
        "electronics": "esp32",
        "esp32": "esp32",
        "hub": "sensor_hub",
        "wires": "sensor_connector",
        "adapter": "lightning_adapter",
        "sensors": "mems",
        "taptic": "taptic",
        "cut": "mems",
        "laptop": "laptop",
    }
    names = page.evaluate("async () => (await import('./js/views.js')).VIEW_NAMES")
    assert len(names) == 20  # thirteen in the list, and seven with a number key or an old link only
    for name in names:
        page.evaluate("async (name) => (await import('./js/ui.js')).showView(name)", name)
        settle(page)
        assert page.evaluate("window.__AMH5__.state.view") == name
        x, y, free = page.evaluate(
            """(part) => {
              const A = window.__AMH5__, box = new A.THREE.Box3();
              A.interactables.filter((o) => o.userData.compId === part).forEach((o) => box.expandByObject(o));
              const v = box.getCenter(new A.THREE.Vector3()).project(A.camera);
              return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight, A.freeArea()];
            }""",
            subject.get(name, "phone"),
        )
        assert free["x"] < x < free["x"] + free["w"], name
        assert free["y"] < y < free["y"] + free["h"], name


def test_wiring_view_keeps_wires_solid_and_fades_parts(page) -> None:
    press(page, "[data-view=wiring]")
    settle(page)
    assert page.evaluate(OPACITY, "esp32") == pytest.approx(0.3)  # pale, but still to be told
    solid = page.evaluate(
        "window.__AMH5__.wires.filter((w) => w.mesh.visible).every((w) => w.mesh.material.opacity > 0.5)"
    )
    assert solid
    page.keyboard.press("1")
    settle(page)
    assert page.evaluate(OPACITY, "esp32") == 1


def test_zoom_and_fit(page) -> None:
    distance = "() => window.__AMH5__.camera.position.distanceTo(window.__AMH5__.controls.target)"
    far = page.evaluate(distance)
    page.click("#tool-in")
    settle(page)
    assert page.evaluate(distance) == pytest.approx(0.75 * far, rel=0.01)
    page.keyboard.press("-")
    settle(page)
    assert page.evaluate(distance) == pytest.approx(far, rel=0.01)
    page.evaluate("window.__AMH5__.lookAlong('X')")
    settle(page)
    page.click("#tool-fit")
    settle(page)
    assert page.evaluate(CAMERA_FROM)[0] == pytest.approx(
        1, abs=0.002
    )  # fitting keeps the direction


# --- The Phone panel ---

STOPS = """async () => { const { STOPS } = await import('./js/phone-tour.js'); return Object.keys(STOPS); }"""
IN_SIGHT = """() => { const A = window.__AMH5__, shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  return [...new Set(A.interactables.filter((o) => shown(o) && [o.material].flat()[0].visible).map((o) => o.userData.compId))]; }"""
SENSORS = {"mems", "piezo", "mount_tape"}


def phone_mode(page) -> list[str]:
    """Which of In rig, Alone and Lifted is lit."""
    return page.evaluate(
        "[...document.querySelectorAll('[data-phone-mode][aria-pressed=true]')].map((b) => b.dataset.phoneMode)"
    )


@pytest.mark.still
def test_phone_panel_holds_everything_about_the_phone(page) -> None:
    assert page.locator("#panel-phone").is_hidden()
    page.click("#tool-phone")
    names = page.locator("#panel-phone .switch").all_inner_texts()
    assert [n.split("\n")[0] for n in names] == [
        "Sensors",
        "Sensor arrows",
        "X-Ray",
        "Taptic Engine",
        "MagSafe ring",
        "Keep-outs",
        "Dimensions",
    ]
    assert page.locator("#tool-strip [data-toggle]").count() == 0
    # You can go on working in the scene, and see each switch at once.
    page.mouse.move(300, 400)
    page.mouse.down()
    page.mouse.move(340, 410, steps=4)
    page.mouse.up()
    settle(page)
    assert page.locator("#panel-phone").is_visible()
    shown = "() => { const A = window.__AMH5__; return [A.lraMesh, A.magsafe, A.keepOutGroup, A.sizeLines].map((o) => o.visible); }"
    for option in ("showTaptic", "showMagsafe", "showKeepOuts", "showSizes"):
        before = page.evaluate(shown)
        page.click(f"[data-toggle={option}]")
        settle(page)
        assert page.locator("#tool-phone").get_attribute("aria-pressed") == "true"
        assert page.evaluate(shown) != before, option
        page.click(f"[data-toggle={option}]")
        settle(page)
        assert page.evaluate(shown) == before, option
    page.click("#panel-phone [data-close-panel]")
    assert page.locator("#panel-phone").is_hidden()
    assert page.locator("#tool-phone").get_attribute("aria-pressed") == "false"


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_the_phone_alone_is_bare_at_every_stop(page, rig) -> None:
    use_rig(page, rig)
    before = page.evaluate(POSE)
    page.click("#tool-phone")
    settle(page)
    assert phone_mode(page) == ["rig"]
    stops = page.evaluate(STOPS)
    assert len(stops) == 13
    look = """() => { const A = window.__AMH5__, V = A.THREE.Vector3, q = A.phone.getWorldQuaternion(new A.THREE.Quaternion());
      A.camera.updateMatrixWorld();
      return { up: new V().setFromMatrixColumn(A.camera.matrixWorld, 1).dot(new V(0, 0, -1).applyQuaternion(q)), stop: A.state.stop,
        name: document.getElementById('view-name').textContent, count: document.getElementById('view-count').textContent }; }"""
    for i, name in enumerate(stops, start=1):
        page.click("#stop-next")  # the first press shows the place that the panel names
        settle(page)
        seen = page.evaluate(look)
        assert (seen["stop"], seen["count"]) == (name, f"{i}/13")
        assert seen["name"] == page.locator("#stop-name").inner_text()
        assert phone_mode(page) == ["alone"]
        left = set(page.evaluate(IN_SIGHT))
        assert "phone" in left and not left & SENSORS, name
        assert not left & {"desk", "cradle_shell", "foam", "esp32", "laptop", "lightning_adapter"}
        if name not in ("volume", "power", "ports"):  # an edge lies on its side
            assert seen["up"] > 0.3, name  # the top edge is up
    # The switch puts them back on, at any stop.
    page.click("[data-toggle=showSensors]")
    settle(page)
    assert set(page.evaluate(IN_SIGHT)) >= SENSORS
    page.click("[data-toggle=showSensors]")
    # Closing the panel brings back the rig, and the camera to where it was.
    page.click("#tool-phone")
    settle(page)
    assert {"phone", "mems", "esp32"} <= set(page.evaluate(IN_SIGHT))
    assert page.evaluate(POSE) == pytest.approx(before, abs=1e-3)


@pytest.mark.still
def test_the_tour_shows_every_row_of_the_reference_tables(page) -> None:
    tables = json.loads(PHONE_DATA_PATH.read_text(encoding="utf-8"))
    page.click("#tool-phone")
    seen = ""
    for _ in range(13):
        page.click("#stop-next")
        seen += page.locator("#stop-rows").inner_text() + "\n"
        assert page.locator("#stop-line").inner_text()
        page.click("#stop-drawing")
        assert page.evaluate("document.getElementById('diagram-image').src").endswith(".svg")
        page.keyboard.press("Escape")
    for section, rows in tables["sections"].items():
        for row in rows:
            assert row["what"] in seen and row["value"] in seen, (section, row["what"])
            assert row["tolerance"].replace("—", "") in seen, (section, row["what"])
    for rule in tables["rules"]:
        assert rule["rule"] in seen and rule["means"] in seen, rule["rule"]
    for size, tolerance in tables["general"]:
        assert f"General tolerance, {size}\n{tolerance}" in seen
    for a, b in tables["corner"]:
        assert f"from the side {a:.2f}, from the end {b:.2f}" in seen
    for a, b in tables["wall"]:
        assert f"from mid-depth {a:.2f}, in {b:.2f}" in seen


@pytest.mark.still
def test_the_drawn_sizes_belong_to_their_stop_and_stay_in_sight(page) -> None:
    for name in page.evaluate(STOPS):
        page.evaluate("async (name) => (await import('./js/ui.js')).showStop(name)", name)
        settle(page)
        seen = page.evaluate(
            """() => { const A = window.__AMH5__, f = A.freeArea(), v = new A.THREE.Vector3();
              A.camera.updateMatrixWorld();
              const groups = A.phone.children.find((o) => o.userData.compId === 'phone_sizes').children.filter((o) => o.visible);
              const at = groups.flatMap((g) => g.children).filter((o) => o.isSprite).map((o) => { o.getWorldPosition(v).project(A.camera); return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight]; });
              return { groups: groups.length, at, out: at.filter(([x, y]) => x < f.x || x > f.x + f.w || y < f.y || y > f.y + f.h).length }; }"""
        )
        assert seen["groups"] == 1 and seen["out"] == 0, name
        assert len(seen["at"]) >= 3 or name in ("whole", "corner"), name


@pytest.mark.still
def test_a_stop_survives_a_reload_and_any_part_can_still_be_chosen(page) -> None:
    page.evaluate("import('./js/ui.js').then((ui) => ui.showStop('cameras'))")
    settle(page)
    pose = page.evaluate(POSE)
    reload(page)
    assert "stop=cameras" in page.url and "phone=1" not in page.url
    assert page.evaluate("window.__AMH5__.state.stop") == "cameras"
    assert page.evaluate(POSE) == pytest.approx(pose, abs=1e-2)
    pose = page.evaluate(POSE)
    page.evaluate("window.__AMH5__.select('esp32')")
    assert "esp32" in page.evaluate(IN_SIGHT)
    page.keyboard.press("Escape")
    settle(page)
    assert not set(page.evaluate(IN_SIGHT)) & {"esp32", "mems"}
    assert page.evaluate(POSE) == pytest.approx(pose, abs=1e-3)
    page.evaluate("window.__AMH5__.select('mems')")  # chosen by name, a sensor does show
    assert "mems" in page.evaluate(IN_SIGHT)
    page.keyboard.press("Escape")
    page.keyboard.press("v")  # a view of the rig needs the rig
    assert page.evaluate("[window.__AMH5__.state.phoneOnly, window.__AMH5__.state.stop]") == [
        False,
        None,
    ]


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_phone_lifts_out_bare_and_comes_back(page, rig) -> None:
    use_rig(page, rig)
    where = """() => { const A = window.__AMH5__, y = (o) => new A.THREE.Box3().setFromObject(o).min.y / A.MM;
      return { phone: A.phoneAssembly.position.y, mems: y(A.memsGroup), piezo: y(A.piezoGroup), seen: A.memsGroup.visible,
        wires: A.wires.filter((w) => w.mesh.visible && /^(mems|piezo)/.test(w.from + w.to)).length }; }"""
    before = page.evaluate(where)
    page.click("#tool-phone")
    page.click("[data-phone-mode=lifted]")
    settle(page)
    lift = 60 if rig == "cradle" else 25
    after = page.evaluate(where)
    assert phone_mode(page) == ["lifted"]
    assert after["phone"] - before["phone"] == pytest.approx(lift, abs=0.01)
    if rig == "cradle":  # the sensors and their wires stay where they were
        assert after == before | {
            "phone": after["phone"],
            "mems": after["mems"],
            "piezo": after["piezo"],
        }
        assert [after["mems"], after["piezo"]] == pytest.approx(
            [before["mems"], before["piezo"]], abs=0.01
        )
        assert page.evaluate(WIRE_GAPS)["worst"] < 0.1
    else:  # there they lie on top of it, so they are away
        assert not after["seen"] and after["wires"] == 0
    page.click("[data-toggle=showSensors]")  # with the switch they go along
    settle(page)
    along = page.evaluate(where)
    assert along["seen"] and along["mems"] - before["mems"] == pytest.approx(lift, abs=0.01)
    reload(page)
    assert "out=1" in page.url and "sensors=1" in page.url
    assert page.evaluate(where)["phone"] == pytest.approx(after["phone"], abs=0.01)
    press(page, "#open-guide")  # the guide starts with the rig as it is
    settle(page)
    if rig == "cradle":
        assert page.evaluate("window.__AMH5__.phoneAssembly.position.y") == pytest.approx(
            before["phone"], abs=0.01
        )


# --- The Prints panel ---

VIEWER = """() => {
  const A = window.__AMH5__, V = A.THREE.Vector3, t = A.turning(), box = new A.THREE.Box3().setFromObject(t.group), f = A.freeArea();
  A.camera.updateMatrixWorld();
  const mid = box.getCenter(new V()).project(A.camera), size = box.getSize(new V()).divideScalar(A.MM).toArray();
  return { key: A.state.viewing, onBed: A.state.onBed, world: A.world.visible, copies: t.copies, size, low: box.min.y / A.MM, focus: A.state.printFocus,
    modes: [...document.querySelectorAll('[data-print-mode][aria-pressed=true]')].map((b) => b.dataset.printMode),
    off: [(mid.x * 0.5 + 0.5) * innerWidth - (f.x + f.w / 2), (-mid.y * 0.5 + 0.5) * innerHeight - (f.y + f.h / 2)],
    q: t.quaternion.toArray(), name: document.getElementById('print-name').textContent, count: document.getElementById('print-count').textContent, facts: document.getElementById('print-facts').textContent };
}"""


@pytest.mark.still
@pytest.mark.parametrize("build", ["umc202hd", "uca222-esp32"])
def test_viewer_shows_every_print_alone_in_the_middle(page, build) -> None:
    use_build(page, build)
    before = page.evaluate(POSE)
    page.click("#tool-prints")
    page.click("[data-print-mode=alone]")
    settle(page)
    # Those of this build first, then the others.
    wanted = list(BUILDS[build].prints)
    wanted += [key for key in PRINTS if key not in wanted]
    places = set()
    for i, key in enumerate(wanted, start=1):
        seen = page.evaluate(VIEWER)
        assert (seen["key"], seen["count"]) == (key, f"{i}/12")
        assert seen["name"] == PRINTS[key].name and seen["modes"] == ["alone"]
        assert seen["world"] is False and seen["copies"] > 0  # nothing else is drawn
        assert max(map(abs, seen["off"])) < 45, key  # in the middle of the free part of the screen
        other = key not in BUILDS[build].prints
        assert ("Not in this build" in page.locator("#print-line").inner_text()) == other, key
        long, wide = CRADLE.modules_mm[key]
        rail = CRADLE.wire_rail_mm[1] if key == "phone_cradle" else 0
        assert seen["size"][0] == pytest.approx(wide + rail, abs=0.6), key
        assert seen["size"][2] == pytest.approx(long, abs=0.6), key
        assert (
            f"{int(wide + 0.5)} × {int(long + 0.5)} ×" in seen["facts"]
            and PRINTS[key].on_bed in seen["facts"]
        )
        places.add(page.locator("[data-toggle=printColours]").bounding_box()["y"])
        page.click("#print-next")
        settle(page)
    assert len(places) == 1  # the buttons stay where they are, however long the text above is
    assert page.evaluate(VIEWER)["key"] == wanted[0]  # round to the first
    page.keyboard.press("ArrowLeft")
    assert page.evaluate(VIEWER)["key"] == wanted[-1]
    page.keyboard.press("Escape")  # one press: the whole rig again, and the camera where it was
    settle(page)
    after = page.evaluate(VIEWER)
    assert after["key"] is None and after["world"] is True and after["copies"] == 0
    assert page.locator("#panel-prints").is_hidden()
    assert page.evaluate(POSE) == pytest.approx(before, abs=1e-3)


@pytest.mark.still
def test_in_the_rig_the_print_stands_out_and_the_arrows_keep_the_mode(page) -> None:
    page.click("#tool-prints")
    solid = """() => { const A = window.__AMH5__, out = new Set();
      A.printOf.forEach((id, group) => group.traverse((o) => { if (o.userData.solid && o.material.opacity > 0.9 && group.visible) out.add(o.userData.compId); })); return [...out]; }"""
    names = list(BUILDS["umc202hd"].prints)
    for key in names:
        settle(page)
        seen = page.evaluate(VIEWER)
        part = PRINTS[key].part
        assert (seen["modes"], seen["focus"], seen["world"]) == (["rig"], part, True), key
        if key != "hatch_button":  # the buttons are no solid block of their own
            assert part in page.evaluate(solid), key
        assert not {"hub_tray", "mixer_tray", "button_pod"} - {part} & set(page.evaluate(solid))
        assert page.evaluate(SPREAD, [part])["inside"], key
        page.click("#print-next")
    assert page.evaluate(VIEWER)["focus"] == PRINTS[names[0]].part
    page.click("[data-print-mode=bed]")
    page.click("#print-next")
    page.click("#rail [data-print=hub_tray]")  # nor does the list change it
    assert page.evaluate(VIEWER)["modes"] == ["bed"]
    page.click("[data-print-mode=rig]")
    assert page.evaluate(VIEWER)["focus"] == "hub_tray"
    page.click("#rail [data-print=card_tray]")  # it is not in this rig, so it is shown alone
    assert page.evaluate(VIEWER)["modes"] == ["alone"]
    in_rig = page.locator("[data-print-mode=rig]")
    assert in_rig.get_attribute("aria-disabled") == "true"
    assert in_rig.get_attribute("data-tip") == "Not in this build"


@pytest.mark.still
def test_viewer_turns_a_print_and_lays_it_on_the_printer(page) -> None:
    page.click("#tool-prints")
    page.click("[data-print-mode=alone]")
    settle(page)
    start = page.evaluate(VIEWER)["q"]
    drag_by(page, middle_of_view(page), (70, 30))
    assert page.evaluate(VIEWER)["q"] != pytest.approx(start, abs=0.05)
    page.click("[data-print-mode=bed]")
    order = [*BUILDS["umc202hd"].prints]
    for key in [*order, *(k for k in PRINTS if k not in order)]:
        settle(page)
        seen = page.evaluate(VIEWER)
        assert seen["key"] == key and seen["onBed"]
        assert seen["low"] == pytest.approx(0, abs=0.1), key  # it lies on the bed
        assert max(seen["size"][0], seen["size"][2]) <= PRINT_BED_MM
        upside_down = abs(seen["q"][0]) > 0.99
        assert upside_down == PRINTS[key].flipped, key
        # There it lies still: a drag takes the camera round the bed.
        drag_by(page, middle_of_view(page), (20, 5))
        assert page.evaluate(VIEWER)["q"] == pytest.approx(seen["q"], abs=1e-9)
        page.click("#print-next")
    page.click("[data-print-mode=alone]")
    assert page.evaluate(VIEWER)["key"] and not page.evaluate(VIEWER)["onBed"]
    page.click("[data-print-mode=rig]")
    settle(page)
    assert page.evaluate(VIEWER)["world"] is True


@pytest.mark.still
@pytest.mark.parametrize("mode", ["rig", "alone", "bed"])
def test_every_way_out_of_the_prints_brings_back_the_rig_and_the_camera(page, mode) -> None:
    ways = {
        "cross": lambda: page.click("#panel-prints [data-close-panel]"),
        "its button": lambda: page.click("#tool-prints"),
        "Escape": lambda: page.keyboard.press("Escape"),
        "Show rig": lambda: page.click("#show-rig"),
    }
    drag(page)  # a place of one's own
    before = page.evaluate(POSE)
    for name, leave in ways.items():
        page.click("#tool-prints")
        page.click(f"[data-print-mode={mode}]")
        page.click("#print-next")
        settle(page)
        assert page.evaluate(VIEWER)["modes"] == [mode]
        leave()
        settle(page)
        seen = page.evaluate(VIEWER)
        assert seen["key"] is None and seen["focus"] is None and seen["world"] is True, name
        assert page.evaluate(POSE) == pytest.approx(before, abs=1e-3), name
        assert page.locator("#panel-prints").is_hidden() and page.locator("#show-rig").is_hidden()
        faded = "window.__AMH5__.interactables.filter((o) => [o.material].flat()[0].opacity < [o.material].flat()[0].userData.baseOpacity).length"
        assert page.evaluate(faded) == 0, name


@pytest.mark.still
def test_viewer_ends_when_something_else_is_wanted(page) -> None:
    ways = {
        "part": lambda: page.evaluate("window.__AMH5__.select('esp32')"),
        "view": lambda: page.keyboard.press("v"),
        "rig": lambda: press(page, "[data-rig=foam]"),
        "guide": lambda: press(page, "#open-guide"),
        "phone panel": lambda: press(page, "#tool-phone"),
        "previous view": lambda: page.keyboard.press("z"),
        "reset": lambda: press(page, "#reset"),
    }
    for name, leave in ways.items():
        press(page, "#reset")
        page.click("#tool-prints")
        page.click("[data-print-mode=alone]")
        assert page.evaluate(VIEWER)["world"] is False
        leave()
        settle(page)
        seen = page.evaluate(VIEWER)
        assert seen["key"] is None and seen["world"] is True, name


@pytest.mark.still
def test_print_colours_and_links(page) -> None:
    colours = """() => { const A = window.__AMH5__, out = {};
      A.printOf.forEach((id, group) => { const seen = new Set(); group.traverse((o) => { if (o.userData.solid) seen.add(o.material.color.getHexString()); }); out[id] = [...seen]; });
      return out; }"""
    before = page.evaluate(colours)
    page.click("#tool-prints")
    page.click("[data-toggle=printColours]")
    after = page.evaluate(colours)
    assert all(len(seen) == 1 for seen in after.values())
    assert len({seen[0] for seen in after.values()}) == len(after)  # no two prints alike
    page.click("#print-next")
    page.click("[data-print-mode=bed]")
    settle(page)
    reload(page)
    assert "print=cradle_arm" in page.url and "bed=1" in page.url
    seen = page.evaluate(VIEWER)
    assert (seen["key"], seen["onBed"], seen["world"]) == ("cradle_arm", True, False)
    page.click("[data-toggle=printColours]")
    page.keyboard.press("Escape")
    assert page.evaluate(colours) == before


@pytest.mark.still
def test_labels_have_a_button_of_their_own(page) -> None:
    labels = "window.__AMH5__.state.labels"
    for wanted in ("all", "off", "main"):
        page.keyboard.press("l")
        assert page.evaluate(labels) == wanted
    page.hover("#tool-labels")
    page.click(".fly [data-labels=all]")
    assert page.evaluate(labels) == "all"
    assert page.locator("#tool-labels").get_attribute("aria-pressed") == "true"


# --- The left side ---


@pytest.mark.still
def test_chapters_on_the_left_jump_and_remember_ticks(page) -> None:
    press(page, "#open-guide")
    chapters, steps = page.locator("#rail-steps .chapter"), page.locator("#rail-steps .step")
    assert chapters.count() == 12 and steps.count() == 0
    assert (
        page.locator("#rail-steps .bits i").count() == 5
    )  # one piece for each step of the open one
    page.click("[data-chapter=ready]")  # a press on the open chapter lists its steps
    assert steps.count() == 5 and page.evaluate("window.__AMH5__.state.step") == "meet"
    page.click("[data-chapter=wires]")
    assert page.evaluate("window.__AMH5__.state.step") == "esp32"
    assert steps.count() == 15 and "0/15" in page.locator("[data-chapter=wires]").inner_text()
    steps.nth(3).click()
    assert page.locator("#guide-title").inner_text() == "Black: GND"
    assert page.locator("#rail [aria-current=step]").count() == 1
    page.locator("#guide-done").check()
    assert "done" in steps.nth(3).get_attribute("class")
    assert "1/15" in page.locator("[data-chapter=wires]").inner_text()
    assert page.locator("#rail-steps .bits .done").count() == 0  # you are there, which counts more
    reload(page)  # the ticks are still there on the next visit
    page.click("[data-chapter=wires]")
    done = "[...document.querySelectorAll('#rail-steps .step')].map((b) => b.classList.contains('done'))"
    assert page.evaluate(done) == [i == 3 for i in range(15)]
    # Each build has ticks of its own.
    use_build(page, "umc404hd")
    assert True not in page.evaluate(done)
    page.keyboard.press("Escape")
    assert page.locator("#rail").is_hidden()  # nothing to list


@pytest.mark.still
def test_print_checklist_follows_the_build_and_shows_a_print(page) -> None:
    page.click("#tool-prints")
    rows = page.locator("#rail-prints button")
    for key, build in zip(BUILD_KEYS, BUILDS.values(), strict=True):
        use_build(page, key)
        keys = page.evaluate(
            "[...document.querySelectorAll('#rail-prints [data-print]')].map((b) => b.dataset.print)"
        )
        assert tuple(keys[: len(build.prints)]) == build.prints, key  # the others follow
    use_build(page, BUILD_KEYS[0])
    assert page.locator("#rail-prints .caption").first.inner_text() == "Printed 0/10"
    assert "Hatch button ×2" in rows.all_inner_texts()[3]
    page.locator("[data-printed=hub_tray]").check()
    assert page.locator("#rail-prints .caption").first.inner_text() == "Printed 1/10"
    page.click("#rail [data-print=hub_tray]")
    settle(page)
    assert page.evaluate(VIEWER)["focus"] == "hub_tray"
    assert page.evaluate("document.activeElement.dataset.print") == "hub_tray"
    assert page.locator("#rail [data-print=hub_tray]").get_attribute("aria-current") == "true"
    reload(page)
    assert page.locator("[data-printed=hub_tray]").is_checked()
    page.evaluate(
        "localStorage.setItem('amh5.prints', '{broken')"
    )  # nothing that it cannot read stops the page
    page.reload()
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")


@pytest.mark.still
def test_left_side_shrinks_and_hides(page) -> None:
    rail = page.locator("#rail")
    assert rail.is_hidden()
    page.click("#tool-prints")
    wide = rail.bounding_box()["width"]
    page.set_viewport_size({"width": 1000, "height": 700})
    assert rail.bounding_box()["width"] < 70 < wide
    assert (
        page.locator("#rail [data-print=hub_tray]").get_attribute("data-tip") == "Show the hub tray"
    )
    page.set_viewport_size({"width": 800, "height": 700})
    assert rail.is_hidden()
    # However low the window, it scrolls and never leaves the screen.
    page.set_viewport_size({"width": 1366, "height": 420})
    press(page, "#open-guide")
    box = rail.bounding_box()
    assert box["y"] + box["height"] <= 420


# --- Link, full screen and hidden panels ---


@pytest.mark.still
def test_copied_link_opens_what_is_on_the_screen(browser, page_url) -> None:
    context = browser.new_context(
        viewport={"width": 1366, "height": 768},
        reduced_motion="reduce",
        permissions=["clipboard-read", "clipboard-write"],
    )
    page = context.new_page()
    page.goto(page_url)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    press(page, "[data-build=umc404hd]")
    press(page, "[data-toggle=showKeepOuts]")
    page.click("#tool-link")  # at once: the address is brought up to date first
    page.wait_for_function("document.getElementById('hint').textContent === 'Link copied'")
    link = page.evaluate("navigator.clipboard.readText()")
    assert "build=umc404hd" in link and "keepouts=1" in link
    page.goto(link)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    state = page.evaluate("window.__AMH5__.state")
    assert state["audio"] == "one_box" and state["showKeepOuts"]
    context.close()


@pytest.mark.still
def test_hidden_panels_leave_the_scene_and_a_way_back(page) -> None:
    showing = "() => [...document.querySelectorAll('#top-bar, #notes, #tools, #dock, .side, .panel')].filter((e) => e.getClientRects().length).map((e) => e.id)"
    before, corner = page.evaluate(POSE), page.locator("#tool-hide").bounding_box()
    page.click("#tool-hide")
    settle(page)
    assert page.evaluate(showing) == []
    eye = page.locator("#tool-hide")
    assert eye.is_visible() and eye.bounding_box() == corner  # it stays where it is
    assert corner["x"] < 20 and corner["y"] > 700  # bottom left
    assert page.evaluate("window.__AMH5__.freeArea()") == {"x": 0, "y": 0, "w": 1366, "h": 768}
    page.keyboard.press("v")  # views and the other keys still work
    settle(page)
    assert page.evaluate("window.__AMH5__.state.view") == "exploded"
    page.keyboard.press("1")
    page.click("#tool-hide")
    settle(page)
    assert {"top-bar", "notes", "tools", "dock"} <= set(page.evaluate(showing))
    assert page.evaluate(POSE) == pytest.approx(before, abs=1e-3)
    page.keyboard.press("h")
    page.keyboard.press("Escape")
    assert page.locator("#top-bar").is_visible()
    page.keyboard.press("h")
    page.evaluate("window.__AMH5__.select('esp32')")  # a card is of no use when it is hidden
    assert page.locator("#card").is_visible()


@pytest.mark.still
def test_every_shortcut_in_the_list_does_something(page) -> None:
    listed = page.evaluate(
        "[...document.querySelectorAll('#shortcuts dt')].map((e) => e.textContent.trim())"
    )
    assert len(listed) == len(set(listed))
    handled = set("gtbmefpndoixslrzvh?") | {"Space", "Esc", "1–9", "⇧ V", "← →", "+ −"}
    assert {k if len(k) > 1 else k.lower() for k in listed} == handled


# --- The views ---

VIEW_ORDER = "overview exploded wiring underside sensors taptic cut adapter hub esp32 buttons audio laptop".split()
OPTIONS = """() => { const s = window.__AMH5__.state;
  return { flat: s.flat, xray: s.xrayMode, motor: s.motorOpen, shell: s.shellOpacity, explode: s.explodeTarget, cut: s.sectionCut, at: s.cutAt, axis: s.cutAxis }; }"""


@pytest.mark.still
def test_v_goes_through_every_view_and_back(page) -> None:
    view = "window.__AMH5__.state.view"
    poses = [page.evaluate(POSE)]
    for i, name in enumerate(VIEW_ORDER[1:], start=2):
        page.keyboard.press("v")
        settle(page)
        assert page.evaluate(view) == name
        assert page.locator("#view-count").inner_text() == f"{i}/13"
        assert page.locator(f"[data-view={name}]").get_attribute("aria-pressed") == "true"
        poses.append(page.evaluate(POSE))
    # No two of them look alike.
    for a, b in itertools.combinations(poses, 2):
        assert math.dist(a, b) > 1
    page.keyboard.press("v")
    assert page.evaluate(view) == "overview"
    page.keyboard.press("Shift+V")
    assert page.evaluate(view) == "laptop"
    page.keyboard.press("Shift+V")
    assert page.evaluate(view) == "audio"
    page.keyboard.press("v")
    assert page.evaluate(view) == "laptop"
    # After a drag it goes on from the last view, not from the start.
    page.keyboard.press("Shift+V")
    settle(page)
    page.mouse.move(400, 400)
    drag(page)
    assert page.evaluate(view) is None
    page.keyboard.press("v")
    assert page.evaluate(view) == "laptop"


@pytest.mark.still
def test_views_list_opens_on_hover_and_skips_what_a_rig_lacks(page) -> None:
    page.hover("#tool-views")
    names = page.evaluate(
        "[...document.querySelectorAll('#fly-views [data-view]')].map((b) => b.dataset.view)"
    )
    assert names == VIEW_ORDER
    page.click("#fly-views [data-view=hub]")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.view") == "hub"
    assert page.locator("#fly-views").is_visible()  # to try another one
    use_rig(page, "foam")
    assert page.locator("[data-view=underside]").get_attribute("aria-disabled") == "true"
    seen = set()
    for _ in range(12):
        page.keyboard.press("v")
        seen.add(page.evaluate("window.__AMH5__.state.view"))
    assert seen == set(VIEW_ORDER) - {"underside"}


@pytest.mark.still
def test_a_view_brings_its_settings_and_gives_yours_back(page) -> None:
    press(page, "[data-shell='0.3']")
    page.keyboard.press("p")  # flat
    mine = page.evaluate(OPTIONS)
    assert mine["flat"] and mine["shell"] == 0.3
    brings = {
        "taptic": {"motor": True},
        "exploded": {"explode": 1},
        "cut": {"cut": True},
    }
    for name, extra in brings.items():
        press(page, f"[data-view={name}]")
        settle(page)
        assert page.evaluate(OPTIONS) == mine | extra, name
    page.keyboard.press("1")
    settle(page)
    assert page.evaluate(OPTIONS) == mine
    # Turning the camera keeps what the view switched on; a setting that you change yourself stays changed.
    press(page, "[data-view=taptic]")
    settle(page)
    drag(page)
    assert page.evaluate(OPTIONS)["motor"]
    press(page, "[data-toggle=motorOpen]")
    press(page, "[data-toggle=motorOpen]")
    page.keyboard.press("1")
    assert page.evaluate(OPTIONS) == mine | {"motor": True}
    # The guide starts from your own settings too.
    press(page, "[data-view=exploded]")
    press(page, "#open-guide")
    assert page.evaluate(OPTIONS)["explode"] == 0


@pytest.mark.still
def test_links_to_a_view_carry_the_view_and_not_its_settings(page) -> None:
    press(page, "[data-toggle=xrayMode]")
    press(page, "[data-view=cut]")
    before = page.evaluate(OPTIONS)
    reload(page)
    assert "view=cut" in page.url and "section" not in page.url and "xray=1" in page.url
    assert page.evaluate(OPTIONS) == before
    page.keyboard.press("1")
    assert page.evaluate(OPTIONS) == before | {"cut": False}
    # Away from the named view, a link has to carry everything itself.
    press(page, "[data-view=exploded]")
    settle(page)
    drag(page)
    page.wait_for_function("location.search.includes('explode=100')")
    for old in ("plan", "phone", "wires", "top", "front", "side", "electronics"):
        page.goto(f"{page.url.split('?')[0]}?debug=1&view={old}")
        page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
        assert page.evaluate("window.__AMH5__.state.view") == old


# --- The section ---

CUT = """() => { const A = window.__AMH5__, { cutAxis, cutAt, cutFlip, sectionCut } = A.state;
  return { on: sectionCut, axis: cutAxis, at: cutAt, flip: cutFlip, faces: A.section.cutFaces }; }"""
# Every solid part that still shows on the side that was cut away, apart from the desk and the laptop.
LEFT_OVER = """() => {
  const A = window.__AMH5__, shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  return [...new Set(A.interactables.filter((o) => shown(o) && ![o.material].flat().every((m) => m.clippingPlanes?.length)).map((o) => o.userData.compId))];
}"""


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_section_cuts_everything_and_fills_the_faces(page, rig) -> None:
    use_rig(page, rig)
    page.click("#tool-section")
    settle(page)
    cut = page.evaluate(CUT)
    assert cut["on"] and cut["axis"] == "y"
    # Boards, wires and cables are cut with the prints, so that nothing is left floating.
    assert set(page.evaluate(LEFT_OVER)) == {"desk", "laptop"}
    faces = {}
    for face in cut["faces"]:
        faces[face["id"]] = faces.get(face["id"], 0) + face["area"]
    # The body is a plate 78.07 mm wide and 7.80 mm thick. Its glass is a layer of its own that overlaps it a little.
    assert faces["phone"] == pytest.approx(PHONE.width_mm * PHONE.depth_mm, rel=0.15)
    chip = BREAKOUT.chip.size_mm
    exact = sorted((f["area"] for f in cut["faces"] if f["id"] == "mems"), reverse=True)[:2]
    assert exact == pytest.approx(
        [BREAKOUT.outline_mm[1] * BREAKOUT.pcb_mm, chip[1] * chip[2]], rel=1e-3
    )
    assert ("cradle_shell" in faces) == (rig == "cradle") and ("foam" in faces) == (rig == "foam")
    assert any(id.startswith("wire") for id in faces)
    # The camera looks at the cut from the side that is gone.
    towards = page.evaluate(
        "() => { const A = window.__AMH5__; return A.camera.position.clone().sub(A.controls.target).normalize().dot(A.section.cutDirection()); }"
    )
    assert towards > 0.7


@pytest.mark.still
def test_section_moves_flips_and_stops_at_useful_places(page) -> None:
    page.click("#tool-section")
    slider = page.locator("#cut-at")
    low, high = (float(slider.get_attribute(k)) for k in ("min", "max"))
    assert low < -80 and high > 200  # from the top of the cradle to the end of its arm
    slider.fill("60")
    settle(page)
    assert page.evaluate(CUT)["at"] == 60 and page.locator("#cut-value").inner_text() == "60.0 mm"
    before = {f["id"] for f in page.evaluate(CUT)["faces"]}
    assert "cradle_pads" not in before
    slider.fill("70")
    settle(page)
    assert {f["id"] for f in page.evaluate(CUT)["faces"]} >= {"cradle_pads", "cradle_shell"}
    normal = "window.__AMH5__.section.cutPlane.normal.toArray()"
    kept = page.evaluate(normal)
    page.click("#cut-flip")
    settle(page)
    assert page.evaluate(normal) == pytest.approx([-v for v in kept])
    wanted = {
        "sensors": ("y", {"mems", "piezo", "cradle_hatch"}),
        "adapter": ("x", {"lightning_adapter", "adapter_saddle", "cradle_arm", "arm_foot"}),
        "hatch": ("x", {"hatch_buttons", "cradle_hatch", "cradle_shell"}),
        "esp32": ("x", {"esp32", "board_hooks", "esp32_tray", "electronics_base"}),
    }
    for stop, (axis, parts) in wanted.items():
        page.click(f"[data-cut-stop={stop}]")
        settle(page)
        cut = page.evaluate(CUT)
        assert cut["axis"] == axis and not cut["flip"], stop
        assert parts <= {f["id"] for f in cut["faces"]}, stop
    page.click("[data-cut-axis=z]")
    settle(page)
    assert {"phone", "cradle_shell"} & {f["id"] for f in page.evaluate(CUT)["faces"]}


@pytest.mark.still
def test_section_button_puts_everything_back(page) -> None:
    page.keyboard.press("2")
    settle(page)
    before, shot = page.evaluate(POSE), canvas_shot(page)
    page.keyboard.press("s")
    settle(page)
    assert page.locator("#panel-section").is_visible()
    assert changed_fraction(page, shot, canvas_shot(page)) > 0.05
    press(page, "#panel-section [data-close-panel]")  # the cross keeps the cut
    settle(page)
    assert page.evaluate(CUT)["on"] and page.locator("#panel-section").is_hidden()
    assert page.locator("#tool-section").get_attribute("aria-pressed") == "true"
    page.keyboard.press("s")  # opens it again
    assert page.locator("#panel-section").is_visible() and page.evaluate(CUT)["on"]
    page.keyboard.press("s")
    settle(page)
    assert not page.evaluate(CUT)["on"] and page.locator("#panel-section").is_hidden()
    assert page.evaluate(POSE) == pytest.approx(before, abs=1e-3)
    assert changed_fraction(page, shot, canvas_shot(page)) < 0.005
    assert set(page.evaluate(LEFT_OVER)) > {"desk", "laptop"}


@pytest.mark.still
def test_section_survives_a_reload_and_hides_nothing_from_a_click(page) -> None:
    page.click("#tool-section")
    page.click("[data-cut-stop=esp32]")
    page.click("#cut-flip")
    settle(page)
    before = page.evaluate(CUT)
    reload(page)
    assert "section=x" in page.url and page.url.count("section=") == 1
    after = page.evaluate(CUT)
    assert [after[k] for k in ("on", "axis", "at", "flip")] == [
        before[k] for k in ("on", "axis", "at", "flip")
    ]
    page.goto(
        f"{page.url.split('?')[0]}?debug=1&section=1"
    )  # a link from before there was a choice
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    cut = page.evaluate(CUT)
    assert cut["on"] and cut["axis"] == "y" and cut["at"] == pytest.approx(44.6, abs=1)
    # Where the front was cut off, a click goes through to what now shows.
    hit = page.evaluate(
        """() => {
          const A = window.__AMH5__, v = new A.THREE.Vector3(0, 8 * A.MM, 150 * A.MM).project(A.camera);   // the arm
          return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight];
        }"""
    )
    page.mouse.click(*hit)
    settle(page)
    assert page.evaluate("window.__AMH5__.state.selected") not in ("cradle_arm", "adapter_saddle")


@pytest.mark.still
def test_explode_slider_opens_to_the_left_of_its_button(page) -> None:
    slider = page.locator("#explode")
    assert slider.is_hidden()
    page.hover("#tool-explode")
    assert slider.is_visible()
    button, panel = (
        page.locator(s).bounding_box() for s in ("#tool-explode", ".fly:has(#explode)")
    )
    assert panel["x"] + panel["width"] <= button["x"]
    assert panel["y"] <= button["y"] + button["height"] / 2 <= panel["y"] + panel["height"]
    # It stays open on the way to it and while it is used.
    box = slider.bounding_box()
    page.mouse.move(box["x"] + 4, box["y"] + box["height"] / 2, steps=8)
    page.mouse.down()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=8)
    page.mouse.up()
    page.wait_for_timeout(400)
    assert slider.is_visible()
    assert page.evaluate("window.__AMH5__.state.explodeTarget") == pytest.approx(0.5, abs=0.06)
    page.mouse.move(400, 400)
    slider.blur()
    page.wait_for_timeout(400)
    assert slider.is_visible() is False
    # A press keeps it open, with a button for each end of the slider.
    page.click("#tool-explode")
    page.click("[data-explode='0']")
    assert page.evaluate("window.__AMH5__.state.explodeTarget") == 0
    page.click("[data-explode='100']")
    assert page.locator("#explode-value").inner_text() == "100%"
    page.keyboard.press("Escape")
    assert slider.is_hidden()


@pytest.mark.still
def test_keyboard_and_touch_reach_the_explode_slider(page, touch_page) -> None:
    page.locator("#tool-explode").focus()
    page.keyboard.press("Shift+Tab")
    page.keyboard.press("Tab")
    assert page.locator("#explode").is_visible()
    for _ in range(5):  # the cross and the three buttons come first
        page.keyboard.press("Tab")
    assert page.evaluate("document.activeElement.id") == "explode"
    page.keyboard.press("ArrowRight")
    assert page.evaluate("window.__AMH5__.state.explodeTarget") == pytest.approx(0.01)
    touch_page.tap("#tool-explode")
    assert touch_page.locator("#explode").is_visible()
    assert touch_page.evaluate("window.__AMH5__.state.explodeTarget") == 0
    touch_page.wait_for_timeout(500)
    assert touch_page.locator("#explode").is_visible()
    touch_page.touchscreen.tap(300, 500)
    assert touch_page.locator("#explode").is_hidden()


def test_camera_buttons_sit_under_the_orbit_ball(page) -> None:
    for width, height in ((1366, 768), (1366, 560), (900, 700)):
        page.set_viewport_size({"width": width, "height": height})
        settle(page)
        boxes = page.evaluate(
            "['orb', 'tool-out', 'tool-in', 'tool-fit', 'tool-back', 'tool-strip', 'dock'].map((id) => { const r = document.getElementById(id).getBoundingClientRect(); return [r.x, r.y, r.right, r.bottom]; })"
        )
        orb, out, in_, fit_, back, strip, dock = boxes
        assert out[1] >= orb[3] - 1 and out[2] <= in_[0] + 1 and in_[1] == out[1]
        assert fit_[1] == back[1] >= out[3] - 1
        assert strip[1] >= back[3] and strip[3] <= dock[1]  # the toolbar follows below
    assert page.locator("#tool-strip #tool-in").count() == 0


@pytest.mark.still
def test_previous_view_goes_back_step_by_step(page) -> None:
    back = page.locator("#tool-back")
    settle(page)
    assert back.get_attribute("aria-disabled") == "true"
    press(page, "#tool-back")
    assert page.locator("#hint").inner_text() == "Nothing to go back to"
    first = page.evaluate(POSE)
    page.keyboard.press("3")
    settle(page)
    sensors = page.evaluate(POSE)
    drag(page)
    dragged = page.evaluate(POSE)
    page.wait_for_timeout(750)
    for _ in range(3):  # quick steps count as one
        page.keyboard.press("+")
    settle(page)
    page.click("#tool-back")
    settle(page)
    assert page.evaluate(POSE) == pytest.approx(dragged, abs=0.01)  # it glides on a little
    page.keyboard.press("z")
    settle(page)
    assert page.evaluate(POSE) == pytest.approx(sensors, abs=1e-3)
    assert page.evaluate("window.__AMH5__.state.view") == "sensors"
    assert page.evaluate("window.__AMH5__.state.phoneOnly") is True
    page.keyboard.press("z")
    settle(page)
    assert page.evaluate(POSE) == pytest.approx(first, abs=1e-3)
    assert back.get_attribute("aria-disabled") == "true"
    # What the camera did for a card is forgotten once the card closes.
    page.evaluate("window.__AMH5__.select('esp32')")
    settle(page)
    assert back.get_attribute("aria-disabled") == "false"
    page.keyboard.press("Escape")
    settle(page)
    assert back.get_attribute("aria-disabled") == "true"
    # Another rig stands elsewhere, so there is no way back into it.
    page.keyboard.press("2")
    use_rig(page, "foam")
    page.keyboard.press("z")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.rig") == "foam"


def test_saved_picture_shows_the_scene_and_its_labels(page) -> None:
    press(page, "[data-labels=main]")
    settle(page)
    colours, label = page.evaluate(
        """() => {
          const canvas = window.__AMH5__.drawPicture(), g = canvas.getContext('2d'), k = canvas.width / innerWidth;
          const data = g.getImageData(0, 0, canvas.width, canvas.height).data, seen = new Set();
          for (let i = 0; i < data.length; i += 4004) seen.add(`${data[i] >> 4},${data[i + 1] >> 4},${data[i + 2] >> 4}`);
          const r = document.querySelector('.label:not([hidden])').getBoundingClientRect();
          const text = g.getImageData(r.x * k, r.y * k, r.width * k, r.height * k).data;
          let light = 0;
          for (let i = 0; i < text.length; i += 4) if (text[i] > 180 && text[i + 1] > 180) light++;
          return [seen.size, light];
        }"""
    )
    assert colours > 20
    assert label > 20
    with page.expect_download() as download:
        page.click("#tool-save")
    assert download.value.suggested_filename == "amh5-cradle-overview.png"


def test_diagrams_open_on_the_page(page) -> None:
    page.click("#open-diagrams")
    tabs = page.locator("#diagram-tabs button")
    assert tabs.count() == len(schematic_files())
    for i in range(tabs.count()):
        tabs.nth(i).click()
        page.wait_for_function(
            "(() => { const i = document.getElementById('diagram-image'); return i.complete && i.naturalWidth > 300; })()"
        )
    page.keyboard.press("Escape")
    assert page.locator("#diagrams").is_hidden()
    # A part leads to the drawing with its own sizes, and to its circuit.
    for part, drawing, circuit in [
        ("control_board", "Sync board", "Buttons"),
        ("sensor_hub", "Hub, breadboard", "Accelerometer"),
        ("mems", "Sensor board", "Accelerometer"),
        ("mixer_board", "Mixer, UMC202HD", "UMC202HD"),
        ("umc404hd", "UMC404HD front", "UMC404HD"),
        ("umc202hd", "UMC202HD front", "UMC202HD"),
        ("uca222", "UCA222 top", "UCA222"),
        ("phone_cameras", "Phone rear", None),
        ("esp32", "YD-ESP32-S3", "Accelerometer"),
        ("esp32_tray", "ESP32 tray, YD-ESP32-S3", None),
        ("cradle_shell", "Phone cradle", None),
        ("lightning_adapter", "Lightning adapter", "UCA222"),
    ]:
        page.evaluate(f"window.__AMH5__.select('{part}')")
        page.click("#open-details")
        page.click("#details-drawing")
        chosen = page.locator("#diagram-tabs [aria-pressed=true]")
        assert chosen.inner_text() == drawing == page.locator("#diagram-name").inner_text()
        page.keyboard.press("Escape")
        page.click("#open-details")
        assert page.locator("#details-circuit").is_visible() == bool(circuit), part
        if circuit:
            page.click("#details-circuit")
            assert chosen.inner_text() == circuit
        page.keyboard.press("Escape")


def test_every_part_has_a_drawing_that_exists(page) -> None:
    found = page.evaluate(
        """async () => {
          const { drawingFor, circuitFor } = await import('./js/diagrams.js'), { COMPONENT_DB } = await import('./js/components.js');
          const A = window.__AMH5__, all = {};
          for (const build of Object.keys(A.rig.builds)) {
            document.querySelector(`[data-build="${build}"]`).click();
            for (const hub of ['breadboard', 'soldered']) {
              document.querySelector(`[data-hub=${hub}]`).click();
              all[`${build} ${hub}`] = Object.keys(COMPONENT_DB).map((id) => [id, drawingFor(id), circuitFor(id)]);
            }
          }
          return all;
        }"""
    )
    files = {name.removesuffix(".svg") for name in schematic_files()}
    for choice, parts in found.items():
        assert [p for p, own, _ in parts if own is None] == ["desk", "cloth", "laptop"], choice
        assert {d for _, own, circuit in parts for d in (own, circuit) if d} <= files, choice


def test_drawings_can_be_searched_zoomed_and_moved(page) -> None:
    page.click("#open-diagrams")
    names = "[...document.querySelectorAll('#diagram-tabs button')].map((b) => b.dataset.drawing)"
    captions = "[...document.querySelectorAll('#diagram-tabs .caption')].map((c) => c.textContent)"
    # Those of the other builds come last, under a heading of their own.
    assert page.evaluate(captions)[-1] == "Other builds and boards"
    order = page.evaluate(names)
    assert order.index("rig-umc202hd") < order.index("true-size-foam") < order.index("rig-umc404hd")
    page.fill("#diagram-find", "mixer")
    assert page.evaluate(names) == [
        "board-mixer-umc202hd",
        "print-mixer-tray",
        "board-mixer-uca222",
    ]
    page.fill("#diagram-find", "nothing like this")
    assert page.evaluate(names) == []
    page.fill("#diagram-find", "")
    page.click("[data-drawing=print-hub-tray]")
    place = """() => { const i = document.getElementById('diagram-image').getBoundingClientRect(), f = document.getElementById('diagram-frame').getBoundingClientRect();
      return { left: i.left - f.left, top: i.top - f.top, width: i.width, height: i.height, fw: f.width, fh: f.height }; }"""
    page.wait_for_function("document.getElementById('diagram-image').complete")
    page.click("#diagram-fit")
    whole = page.evaluate(place)
    assert whole["width"] <= whole["fw"] + 1 and whole["height"] <= whole["fh"] + 1
    page.click("#diagram-in")
    page.click("#diagram-in")
    page.click("#diagram-in")
    large = page.evaluate(place)
    assert large["width"] == pytest.approx(whole["width"] * 1.35**3, rel=0.01)
    box = page.locator("#diagram-frame").bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x, y - 60, steps=4)
    page.mouse.up()
    assert page.evaluate(place)["top"] == pytest.approx(large["top"] - 60, abs=1)
    page.mouse.wheel(0, -300)
    assert page.evaluate(place)["width"] > large["width"]
    page.keyboard.press("0")
    assert page.evaluate(place) == pytest.approx(whole, abs=1)
    page.keyboard.press("ArrowRight")
    assert page.get_attribute("#diagram-image", "src") != "diagrams/print-hub-tray.svg"


def test_the_drawings_window_works_on_a_phone(page) -> None:
    page.set_viewport_size({"width": 390, "height": 800})
    press(page, "#open-diagrams")
    assert page.locator("#diagram-frame").is_visible() and page.locator("#diagram-find").is_hidden()
    page.click("#diagram-pick")
    assert page.locator("#diagram-frame").is_hidden() and page.locator("#diagram-find").is_visible()
    page.click("[data-drawing=board-sync]")
    assert page.locator("#diagram-frame").is_visible() and page.locator("#diagram-find").is_hidden()
    assert page.locator("#diagram-name").inner_text() == "Sync board"


# Text that runs into other text, or off the sheet.
CROWDED = """() => {
  const sheet = document.querySelector('svg'), edge = sheet.getBoundingClientRect(), bad = [];
  const texts = [...sheet.querySelectorAll('text')].filter((t) => t.textContent.trim()).map((t) => [t.textContent.slice(0, 30), t.getBoundingClientRect()]);
  texts.forEach(([a, p], i) => {
    if (p.left < edge.left - 1 || p.right > edge.right + 1 || p.top < edge.top - 1 || p.bottom > edge.bottom + 1) bad.push(`${a} leaves the sheet`);
    texts.slice(i + 1).forEach(([b, q]) => {
      const wide = Math.min(p.right, q.right) - Math.max(p.left, q.left), high = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
      if (wide > 1.5 && high > 4.2) bad.push(`${a} / ${b}`);
    });
  });
  return bad;
}"""


@pytest.mark.parametrize("part", range(4))
def test_no_text_on_any_drawing_is_crowded_or_cut_off(browser, part) -> None:
    page = browser.new_page(viewport={"width": 2400, "height": 1200})
    for name, text in sorted(schematic_files().items())[part::4]:
        page.set_content(f'<body style="margin:0">{text}</body>')
        assert page.evaluate(CROWDED) == [], name
    page.close()


def test_the_exported_shapes_are_those_of_the_page(browser, page_url) -> None:
    """Fails when a print, a route or a place changed without scripts/export_shapes.py."""
    path = PROJECT_ROOT / "scripts" / "export_shapes.py"
    spec = importlib.util.spec_from_file_location("export_shapes", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    assert script.as_text(script.read_shapes(page_url, browser)) == SHAPES_PATH.read_text("utf-8")


def test_small_screen_menu_reaches_everything(page) -> None:
    page.set_viewport_size({"width": 390, "height": 800})
    page.click("#menu-main-button")
    page.click("[data-menu=menu-more]")
    assert page.locator("#menu-more").is_visible()
    page.keyboard.press("Escape")
    page.click("#tools-toggle")
    for menu in ("menu-wiring",):
        page.click(f"[aria-controls={menu}]")
        assert page.locator(f"#{menu}").is_visible()
        page.keyboard.press("Escape")
        assert page.evaluate("document.activeElement.getAttribute('aria-controls')") == menu
    page.evaluate("document.getElementById('tools').classList.contains('open')") or page.click(
        "#tools-toggle"
    )
    page.hover("#tool-views")
    page.click("[data-view=sensors]")  # the tools make way for the view
    assert page.locator("#tool-strip").is_hidden()
    assert page.evaluate("document.activeElement.id") == "tools-toggle"
    for name, panel in (("guide", "#guide"), ("parts", "#parts"), ("diagrams", "#diagrams")):
        page.click("#menu-main-button")
        page.click(f"#menu-main [data-open={name}]")
        assert page.locator(panel).is_visible()
        page.keyboard.press("Escape")
        assert page.locator(panel).is_hidden()


# --- Rotating one part on its own ---

# Everything that turning a part must leave alone: where every mesh is, the wires' paths, what is
# shown and how solid it is, the clearance check and the measuring points.
UNTOUCHED = """() => {
  const A = window.__AMH5__, round = (v) => +v.toFixed(4);
  A.scene.updateMatrixWorld(true);
  const { turning, ...state } = A.state;
  return JSON.stringify({
    meshes: A.interactables.map((o) => [o.visible, o.layers.mask, o.matrixWorld.elements.map(round)]),
    solid: A.interactables.map((o) => [o.material].flat().map((m) => [m.opacity, m.visible, m.transparent])),
    wires: A.wires.map((w) => [w.mesh.visible, w.curve.len.at(-1), w.curve.getPoint(0.4).toArray().map(round)]),
    clearance: A.checkClearance(), measured: A.measured(), state: { ...state, focus: null, missing: null }
  });
}"""
TURN = """() => { const t = window.__AMH5__.turning(), A = window.__AMH5__;
  return { id: t.id, copies: t.copies, q: t.quaternion.toArray(), at: t.position.toArray(), radius: t.radius, camera: A.camera.position.toArray(), target: A.controls.target.toArray(), distance: A.camera.position.distanceTo(A.controls.target) }; }"""


def start_turning(page, part: str) -> dict:
    """Select a part and open its Rotate mode."""
    page.evaluate("id => window.__AMH5__.select(id)", part)
    settle(page)
    page.click("#turn-open")
    settle(page)
    return page.evaluate(TURN)


def middle_of_view(page) -> list[float]:
    """The middle of the free part of the window, where the turning part is."""
    return page.evaluate(
        "(() => { const f = window.__AMH5__.freeArea(); return [f.x + f.w / 2, f.y + f.h / 2]; })()"
    )


def drag_by(page, start, by) -> None:
    """Drag with the mouse, in small steps."""
    page.mouse.move(*start)
    page.mouse.down()
    page.mouse.move(start[0] + by[0], start[1] + by[1], steps=8)
    page.mouse.up()
    settle(page)


@pytest.mark.still
def test_turning_a_part_changes_nothing_else(page) -> None:
    address = None
    for part in ("phone", "cradle_shell", "sensor_hub", "umc202hd"):
        page.evaluate("id => window.__AMH5__.select(id)", part)
        settle(page)
        page.wait_for_timeout(200)
        before, address = page.evaluate(UNTOUCHED), page.url
        page.click("#turn-open")
        settle(page)
        assert page.evaluate(TURN)["id"] == part
        assert page.locator("#turn").is_visible() and page.locator("#card").is_hidden()
        page.click("[data-face=back]")
        page.keyboard.press("ArrowLeft")
        settle(page)
        # The original stays put while it is out of sight, and so does everything around it.
        during = page.evaluate(UNTOUCHED)
        for key in ("wires", "clearance", "measured", "state"):
            assert json.loads(during)[key] == json.loads(before)[key], (part, key)
        moved = [
            i
            for i, (a, b) in enumerate(
                zip(json.loads(before)["meshes"], json.loads(during)["meshes"], strict=True)
            )
            if (a[0], a[2]) != (b[0], b[2])
        ]
        assert moved == [], part
        page.click("#turn-done")
        settle(page)
        page.wait_for_timeout(200)
        assert page.evaluate(UNTOUCHED) == before, part
        assert page.url == address, part
        assert page.locator("#card").is_visible() and page.locator("#turn").is_hidden()
        assert page.evaluate(TURN)["copies"] == 0


@pytest.mark.still
def test_dragging_turns_the_part_and_beside_it_the_camera(page) -> None:
    start = start_turning(page, "phone")
    centre = middle_of_view(page)
    drag_by(page, centre, (80, 30))
    after = page.evaluate(TURN)
    assert after["q"] != pytest.approx(start["q"], abs=0.05)
    assert after["camera"] == pytest.approx(start["camera"], abs=1e-6)
    assert after["id"] == "phone"  # the drag selects nothing
    # Beside the part the camera orbits, and the part keeps its attitude.
    drag_by(page, (60, 400), (70, 20))
    orbited = page.evaluate(TURN)
    assert orbited["q"] == pytest.approx(after["q"], abs=1e-9)
    assert math.dist(orbited["camera"], after["camera"]) > 0.1
    page.mouse.move(*centre)
    page.mouse.wheel(0, -400)
    settle(page)
    assert page.evaluate(TURN)["distance"] < orbited["distance"] * 0.97


@pytest.mark.still
def test_rotate_panel_sliders_views_and_keys(page) -> None:
    start_turning(page, "umc202hd")
    for axis, degrees in (("x", 35), ("y", -20), ("z", 110)):
        page.evaluate(
            "([a, v]) => { const s = document.querySelector(`[data-angle=${a}]`); s.value = v; s.dispatchEvent(new Event('input')); }",
            [axis, degrees],
        )
        assert page.locator(f"[data-angle={axis}] + output").inner_text() == f"{degrees}°"
    values = "[...document.querySelectorAll('[data-angle]')].map((s) => Number(s.value))"
    assert page.evaluate(values) == [35, -20, 110]
    # Each quick view shows another side, squarely to the camera.
    facing = """(own) => { const A = window.__AMH5__, t = A.turning(), way = A.camera.position.clone().sub(t.group.position).normalize();
      return new A.THREE.Vector3(...own).applyQuaternion(t.quaternion).dot(way); }"""
    sides = {"front": (0, 0, 1), "back": (0, 0, -1), "right": (1, 0, 0), "left": (-1, 0, 0)}
    for face, own in (sides | {"top": (0, 1, 0), "bottom": (0, -1, 0)}).items():
        page.click(f"[data-face={face}]")
        settle(page)
        assert page.evaluate(facing, list(own)) == pytest.approx(1, abs=1e-6), face
    page.click("#turn-reset")
    settle(page)
    assert page.evaluate(values) == [0, 0, 0]
    page.keyboard.press("ArrowRight")
    page.keyboard.press("ArrowRight")
    turned = 2 * math.degrees(math.acos(min(1, abs(page.evaluate(TURN)["q"][3]))))
    assert turned == pytest.approx(10, abs=0.01)
    page.keyboard.press("Escape")
    settle(page)
    assert page.evaluate(TURN)["id"] is None and page.locator("#card").is_visible()
    page.keyboard.press("o")
    assert page.evaluate(TURN)["id"] == "umc202hd"
    page.keyboard.press("o")
    assert page.evaluate(TURN)["id"] is None


@pytest.mark.still
def test_the_phone_turns_with_its_sensors_clear_of_everything(page) -> None:
    for rig in ("cradle", "foam", "desk"):
        use_rig(page, rig)
        start_turning(page, "phone")
        page.click("[data-face=back]")
        settle(page)
        seen = page.evaluate(
            """() => {
              const A = window.__AMH5__, t = A.turning(), box = new A.THREE.Box3(), others = A.interactables.filter((o) => { if (!(o.layers.mask & 1)) return false; for (let p = o; p; p = p.parent) if (!p.visible) return false; return o.userData.compId !== 'desk'; });
              const c = t.position, r = t.radius;
              const under = others.map((o) => { const b = box.setFromObject(o).clone(); b.min.divideScalar(A.MM); b.max.divideScalar(A.MM); return b.distanceToPoint(c); });
              const glass = new A.THREE.Vector3(0, -1, 0).applyQuaternion(A.phone.getWorldQuaternion(new A.THREE.Quaternion())).applyQuaternion(t.quaternion);
              return { parts: [...new Set(t.group.children.map((o) => o.userData.compId))], nearest: Math.min(...under) - r, desk: c.y - r,
                rear: glass.dot(A.camera.position.clone().sub(t.group.position).normalize()),
                faded: Math.max(...others.map((o) => [o.material].flat()[0].opacity)), solid: Math.min(...t.group.children.filter((o) => o.userData.compId === 'mems').map((o) => [o.material].flat()[0].opacity)) };
            }"""
        )
        assert {"phone", "mems", "piezo", "mount_tape", "phone_cameras"} <= set(seen["parts"])
        assert not {"lightning_adapter", "taptic", "cradle_pads"} & set(seen["parts"])
        assert seen["nearest"] > 0 and seen["desk"] > 0, rig  # it can turn any way without touching
        assert seen["rear"] == pytest.approx(1, abs=1e-6), rig
        assert seen["faded"] <= 0.11 and seen["solid"] == 1, rig
        page.keyboard.press("Escape")
        page.keyboard.press("Escape")
        settle(page)


@pytest.mark.still
def test_turning_ends_when_the_part_the_rig_or_the_build_changes(page) -> None:
    changes = {
        "part": lambda: page.evaluate("window.__AMH5__.select('button_pod')"),
        "rig": lambda: press(page, "[data-rig=foam]"),
        "build": lambda: press(page, "[data-build=umc404hd]"),
        "path": lambda: show_path_c(page, True),
        "explode": lambda: page.keyboard.press("e"),
        "reset": lambda: press(page, "#reset"),
    }
    for name, change in changes.items():
        press(page, "#reset")
        settle(page)
        start_turning(page, "phone")
        assert page.evaluate(TURN)["copies"] > 0
        change()
        settle(page)
        assert page.evaluate(TURN)["id"] is None and page.evaluate(TURN)["copies"] == 0, name
        assert page.locator("#turn").is_hidden(), name
        hidden = "window.__AMH5__.interactables.filter((o) => !(o.layers.mask & 1)).length"
        assert page.evaluate(hidden) == 0, name


@pytest.mark.still
def test_only_solid_parts_offer_to_turn(page) -> None:
    turnable = ["phone", "mems", "esp32", "sensor_hub", "control_board", "pod_board", "mixer_board"]
    turnable += ["umc202hd", "cradle_shell", "cradle_arm", "cradle_hatch", "electronics_base"]
    turnable += ["hub_tray", "esp32_tray", "button_pod", "mixer_tray", "sensor_jig", "r10"]
    for part in turnable:
        page.evaluate("id => window.__AMH5__.select(id)", part)
        assert page.locator("#turn-open").is_visible(), part
    for part in ("usb_cable", "pod_lead", "net:SCK", "laptop", "desk"):
        page.evaluate("id => window.__AMH5__.select(id)", part)
        assert page.locator("#turn-open").is_hidden(), part
    page.keyboard.press("o")
    assert "does not turn" in page.locator("#hint").inner_text()
    page.keyboard.press("Escape")
    page.keyboard.press("o")
    assert page.locator("#hint").inner_text() == "Tap a part first"
    # Measuring waits until the part is back in its place.
    start_turning(page, "phone")
    page.keyboard.press("n")
    assert page.evaluate("window.__AMH5__.state.measuring") is False
    assert "rotating" in page.locator("#hint").inner_text()


def test_quick_views_glide_unless_motion_is_unwanted(page) -> None:
    start_turning(page, "phone")
    steps = page.evaluate(
        """async () => {
          const A = window.__AMH5__, seen = new Set();
          document.querySelector('[data-face=back]').click();
          for (let i = 0; i < 12; i++) { await new Promise(requestAnimationFrame); seen.add(A.turning().quaternion.toArray().map((v) => v.toFixed(4)).join()); }
          return seen.size;
        }"""
    )
    assert steps > 2


@pytest.mark.parametrize("size", [(390, 800), (820, 1100)])
def test_rotate_works_with_a_finger_on_a_small_screen(browser, page_url, size) -> None:
    context = browser.new_context(
        viewport={"width": size[0], "height": size[1]}, has_touch=True, reduced_motion="reduce"
    )
    page = context.new_page()
    page.goto(page_url)
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    start = start_turning(page, "phone")
    layout = page.evaluate(
        """() => {
          const box = document.getElementById('turn').getBoundingClientRect(), f = window.__AMH5__.freeArea();
          const small = [...document.querySelectorAll('#turn button, #turn input')].filter((el) => el.getBoundingClientRect().height < 40).length;
          return { inside: box.left >= 0 && box.right <= innerWidth && box.bottom <= innerHeight, small, room: f.h, scrolls: document.getElementById('turn').scrollHeight > document.getElementById('turn').clientHeight + 1 };
        }"""
    )
    assert layout["inside"] and layout["small"] == 0 and layout["room"] > 200
    assert not layout["scrolls"]
    x, y = middle_of_view(page)
    session = context.new_cdp_session(page)

    def touch(kind: str, *points: tuple[float, float]) -> None:
        session.send(
            "Input.dispatchTouchEvent",
            {
                "type": kind,
                "touchPoints": [{"x": a, "y": b, "id": i} for i, (a, b) in enumerate(points)],
            },
        )

    touch("touchStart", (x, y))
    for i in range(1, 7):
        touch("touchMove", (x + 10 * i, y + 4 * i))
    touch("touchEnd")
    settle(page)
    after = page.evaluate(TURN)
    assert after["q"] != pytest.approx(start["q"], abs=0.05)
    assert after["camera"] == pytest.approx(start["camera"], abs=1e-6)
    # Two fingers apart: closer.
    touch("touchStart", (x - 20, y), (x + 20, y))
    for i in range(1, 7):
        touch("touchMove", (x - 20 - 8 * i, y), (x + 20 + 8 * i, y))
    touch("touchEnd")
    settle(page)
    assert page.evaluate(TURN)["distance"] < after["distance"] * 0.95
    assert page.evaluate("window.__AMH5__.controls.enabled") is True
    context.close()


# --- The printed pieces ---

# Fills each print with cells of 0.4 × 0.4 × 0.25 mm and looks at it as a slicer would. The piece lies as it is drawn.
PRINT_CHECK = """() => {
  const A = window.__AMH5__, H = 0.4, V = 0.25, out = {};
  const inside = (s, x, y, z) => {
    const t = (y - s.y0) / (s.y1 - s.y0);
    if (t <= 0 || t >= 1) return false;
    if (s.round) return Math.hypot(x - s.round.x, z - s.round.z) < s.round.radius;
    const [x0, x1, z0, z1] = s.bottom.map((v, i) => v + (s.top[i] - v) * t);
    return x > x0 && x < x1 && z > z0 && z < z1 && !s.holes.some((h) => (h.r ? Math.hypot(x - h.x, z - h.z) < h.r : Math.abs(x - h.x) < h.w / 2 && Math.abs(z - h.z) < h.d / 2));
  };
  const isWedge = (s) => s.bottom.some((v, i) => Math.abs(v - s.top[i]) > 0.01);
  A.printOf.forEach((id, group) => {
    const pieces = [];
    group.traverse((o) => { if (o.userData.solid) pieces.push(o.userData.solid); });
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    pieces.forEach((s) => [[0, Math.min(s.bottom[0], s.top[0]), Math.max(s.bottom[1], s.top[1])], [1, s.y0, s.y1], [2, Math.min(s.bottom[2], s.top[2]), Math.max(s.bottom[3], s.top[3])]]
      .forEach(([k, a, b]) => { lo[k] = Math.min(lo[k], a); hi[k] = Math.max(hi[k], b); }));
    const nx = Math.ceil((hi[0] - lo[0]) / H), ny = Math.ceil((hi[1] - lo[1]) / V), nz = Math.ceil((hi[2] - lo[2]) / H), at = (i, j, k) => (j * nz + k) * nx + i;
    const cell = new Uint8Array(nx * ny * nz);   // 1: a block, 2: a sloped or round piece only
    pieces.forEach((s) => {
      const kind = isWedge(s) || s.round ? 2 : 1, from = (v, k, size) => Math.max(0, Math.floor((v - lo[k]) / size)), upTo = (v, k, size, n) => Math.min(n, Math.ceil((v - lo[k]) / size));
      for (let j = from(s.y0, 1, V); j < upTo(s.y1, 1, V, ny); j++) for (let k = from(Math.min(s.bottom[2], s.top[2]), 2, H); k < upTo(Math.max(s.bottom[3], s.top[3]), 2, H, nz); k++)
        for (let i = from(Math.min(s.bottom[0], s.top[0]), 0, H); i < upTo(Math.max(s.bottom[1], s.top[1]), 0, H, nx); i++)
          if (cell[at(i, j, k)] !== 1 && inside(s, lo[0] + (i + 0.5) * H, lo[1] + (j + 0.5) * V, lo[2] + (k + 0.5) * H)) cell[at(i, j, k)] = kind;
    });
    // One piece?
    const seen = new Uint8Array(cell.length), sizes = [];
    for (let start = 0; start < cell.length; start++) {
      if (!cell[start] || seen[start]) continue;
      const stack = [start]; let size = 0; seen[start] = 1;
      while (stack.length) {
        const c = stack.pop(), i = c % nx, k = Math.floor(c / nx) % nz, j = Math.floor(c / nx / nz); size++;
        [[i > 0, -1], [i < nx - 1, 1], [k > 0, -nx], [k < nz - 1, nx], [j > 0, -nx * nz], [j < ny - 1, nx * nz]].forEach(([ok, step]) => { if (ok && cell[c + step] && !seen[c + step]) { seen[c + step] = 1; stack.push(c + step); } });
      }
      sizes.push(size);
    }
    // How far anything reaches out over nothing, and the thinnest wall in any layer.
    let overhang = 0, where = null, thinnest = Infinity, thinAt = null;
    const spot = (i, j, k) => [lo[0] + (i + 0.5) * H, lo[1] + j * V, lo[2] + (k + 0.5) * H].map((v) => +v.toFixed(1));
    const run = (i, j, k, di, dk) => { let n = 1; for (const way of [-1, 1]) for (let a = i + way * di, b = k + way * dk; a >= 0 && a < nx && b >= 0 && b < nz && cell[at(a, j, b)]; a += way * di, b += way * dk) { if (++n > 6) return n; } return n; };
    for (let j = 0; j < ny; j++) for (let k = 0; k < nz; k++) for (let i = 0; i < nx; i++) {
      const c = at(i, j, k);
      if (!cell[c]) continue;
      if (j > 0 && !cell[c - nx * nz]) {
        let best = 99;
        for (let b = -8; b <= 8; b++) for (let a = -8; a <= 8; a++) {
          if (i + a < 0 || i + a >= nx || k + b < 0 || k + b >= nz) continue;
          const n = at(i + a, j, k + b), d = Math.hypot(a, b) * H;
          if (d < best && cell[n] && cell[n - nx * nz]) best = d;
        }
        if (best > overhang) { overhang = best; where = spot(i, j, k); }
      }
      if (cell[c] === 1) { const thin = Math.min(run(i, j, k, 1, 0), run(i, j, k, 0, 1)) * H; if (thin < thinnest) { thinnest = thin; thinAt = spot(i, j, k); } }
    }
    // A rubber foot must not cover a slot or the end of a screw.
    const feet = [], holes = pieces.flatMap((s) => s.holes); let blocked = 0;
    group.traverse((o) => { if (o.userData.compId === 'cradle_feet') feet.push(o.position); });
    feet.forEach((f) => holes.forEach((h) => { const dx = Math.max(0, Math.abs(f.x - h.x) - (h.w ?? 2 * h.r) / 2), dz = Math.max(0, Math.abs(f.z - h.z) - (h.d ?? 2 * h.r) / 2); if (Math.hypot(dx, dz) < 4) blocked++; }));
    const marks = [];
    group.traverse((o) => { if (o.userData.nameOf) marks.push(o.userData.nameOf); });
    out[id] = { pieces: pieces.length, parts: sizes.length, sizes: sizes.sort((a, b) => b - a).slice(0, 4), overhang: +overhang.toFixed(2), where, thinnest: +thinnest.toFixed(2), thinAt, marks: [...new Set(marks)], blocked, feet: feet.length, holes: holes.length, size: hi.map((v, k) => +(v - lo[k]).toFixed(1)) };
  });
  return out;
}"""

# Pairs of prints that would have to be in the same place, sampled on a 0.4 mm grid.
PRINT_CLASHES = """() => {
  const A = window.__AMH5__, H = 0.4, bad = {};
  A.world.updateMatrixWorld(true);
  const all = [];
  A.printOf.forEach((id, group) => { if (group.visible) group.traverse((o) => { if (o.userData.solid) { const p = A.world.worldToLocal(group.getWorldPosition(new A.THREE.Vector3())); all.push({ id, s: o.userData.solid, p }); } }); });
  const span = ({ s, p }) => [[Math.min(s.bottom[0], s.top[0]) + p.x, Math.max(s.bottom[1], s.top[1]) + p.x], [s.y0 + p.y, s.y1 + p.y], [Math.min(s.bottom[2], s.top[2]) + p.z, Math.max(s.bottom[3], s.top[3]) + p.z]];
  const inside = ({ s, p }, X, Y, Z) => {
    const x = X - p.x, y = Y - p.y, z = Z - p.z, t = (y - s.y0) / (s.y1 - s.y0);
    if (t <= 0 || t >= 1) return false;
    if (s.round) return Math.hypot(x - s.round.x, z - s.round.z) < s.round.radius;
    const [x0, x1, z0, z1] = s.bottom.map((v, i) => v + (s.top[i] - v) * t);
    return x > x0 && x < x1 && z > z0 && z < z1 && !s.holes.some((h) => (h.r ? Math.hypot(x - h.x, z - h.z) < h.r : Math.abs(x - h.x) < h.w / 2 && Math.abs(z - h.z) < h.d / 2));
  };
  all.forEach((a, i) => all.slice(i + 1).forEach((b) => {
    if (a.id === b.id) return;
    const [p, q] = [span(a), span(b)], both = [0, 1, 2].map((k) => [Math.max(p[k][0], q[k][0]), Math.min(p[k][1], q[k][1])]);
    if (both.some(([from, to]) => to - from < 0.02)) return;
    const steps = both.map(([from, to]) => Math.max(1, Math.ceil((to - from) / H)));
    for (let i = 0; i < steps[0]; i++) for (let j = 0; j < steps[1]; j++) for (let k = 0; k < steps[2]; k++) {
      const [x, y, z] = [i, j, k].map((n, axis) => both[axis][0] + (n + 0.5) * (both[axis][1] - both[axis][0]) / steps[axis]);
      if (inside(a, x, y, z) && inside(b, x, y, z)) { bad[`${a.id} / ${b.id}`] = [x, y, z].map((v) => +v.toFixed(1)); return; }
    }
  }));
  return bad;
}"""

# How far each board can be pushed along the desk before a printed stop holds it. 9: nothing does.
BOARD_PLAY = """async () => {
  const A = window.__AMH5__, T = A.THREE, { hub } = await import('./js/hub.js'), { mixer } = await import('./js/audio.js'), { controlBoard, podBoard } = await import('./js/controls.js');
  A.world.updateMatrixWorld(true);
  const shown = (o) => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
  const boxOf = (o) => { const b = new T.Box3().setFromObject(o); b.min.divideScalar(A.MM); b.max.divideScalar(A.MM); return b; };
  const flattest = (group) => { let best = null, area = 0; group.traverse((o) => { if (!shown(o) || o.geometry?.type !== 'BoxGeometry') return; const { width, height, depth } = o.geometry.parameters; if (height < 9 && width * depth > area) { area = width * depth; best = o; } }); return best; };
  const stops = [];
  A.printOf.forEach((id, group) => group.traverse((o) => { if (shown(o) && o.userData.solid) stops.push(boxOf(o)); }));
  const boards = { esp32: A.bench.espPcb, hub: flattest(hub), path_c: flattest(A.bench.pathCBoard), sync: flattest(controlBoard), pod: flattest(podBoard), mixer: flattest(mixer), card: A.bench.scBody };
  return Object.fromEntries(Object.entries(boards).filter(([, o]) => o && shown(o)).map(([name, o]) => {
    const b = boxOf(o).expandByScalar(-0.02), free = (dx, dz) => { for (let d = 0; d < 9; d += 0.1) { const moved = b.clone().translate(new T.Vector3(dx * d, 0, dz * d)); if (stops.some((s) => s.intersectsBox(moved))) return +d.toFixed(1); } return 9; };
    return [name, { 'x+': free(1, 0), 'x-': free(-1, 0), 'z+': free(0, 1), 'z-': free(0, -1) }];
  }));
}"""


@pytest.mark.still
def test_every_print_is_one_sound_piece_that_needs_no_supports(page) -> None:
    use_build(page, "uca222-card")
    found = page.evaluate(PRINT_CHECK)
    names = {spec.part: key for key, spec in PRINTS.items()}
    assert set(found) | {"hatch_buttons"} == set(names)  # the buttons are drawn on the cradle
    for part, seen in found.items():
        assert seen["parts"] == 1, (part, seen["sizes"])
        # A lip may reach out by a millimetre. The floor also bridges the two holes under the bosses.
        assert seen["overhang"] <= 1.25, (part, seen["where"])
        assert seen["thinnest"] >= 1.2, (part, seen["thinAt"])
        assert seen["blocked"] == 0, part
        # It carries its own name, and is drawn at the size that the print list gives.
        assert names[part] in seen["marks"], part
        long, wide = CRADLE.modules_mm[names[part]]
        assert [seen["size"][2], seen["size"][0]] == pytest.approx(
            [long, wide + (CRADLE.wire_rail_mm[1] if part == "cradle_shell" else 0)], abs=0.6
        ), part
        assert max(seen["size"]) <= PRINT_BED_MM
    assert "hatch_button" in found["cradle_shell"]["marks"]
    # The page calls each print by that same name, and nothing says that it cannot be printed yet.
    texts = page.evaluate(
        """async () => { const { COMPONENT_DB } = await import('./js/components.js');
          return Object.fromEntries(Object.entries(COMPONENT_DB).map(([id, m]) => [id, [m.label, JSON.stringify(m)]])); }"""
    )
    for spec in PRINTS.values():
        assert texts[spec.part][0].rstrip("s") == spec.name, spec.name
        assert "no supports" in texts[spec.part][1].lower() or spec.part == "hatch_buttons"
    assert not [
        part for part, (_, text) in texts.items() if "print-ready" in text or "print files" in text
    ]


@pytest.mark.still
def test_no_print_runs_into_another_and_no_board_can_slide(page) -> None:
    """Pulling a plug out of a board must not drag the board along."""
    for key, build in zip(BUILD_KEYS, BUILDS.values(), strict=True):
        use_build(page, key)
        for hub in ("breadboard", "soldered"):
            build_hub(page, hub)
            assert page.evaluate(PRINT_CLASHES) == {}, (key, hub)
            play = page.evaluate(BOARD_PLAY)
            wanted = {"esp32", "hub", "sync", "pod"}
            wanted |= {"mixer"} if "mixer_tray" in build.prints else set()
            wanted |= {"path_c"} if "path_c_tray" in build.prints else set()
            wanted |= {"card"} if "card_tray" in build.prints else set()
            assert set(play) == wanted, key
            for board, ways in play.items():
                assert all(0.1 <= gap <= 2 for gap in ways.values()), (key, hub, board, ways)
    # The USB cable is pulled away from the laptop side, which is where the ESP32-S3's end stop is.
    assert play["esp32"]["z-"] <= 0.5


@pytest.mark.still
def test_print_checks_notice_bad_prints(page) -> None:
    """A tray without its end stop, and a post that hangs in the air, must not pass."""
    page.evaluate("async () => { (await import('./js/prints.js')).espStop.visible = false; }")
    assert page.evaluate(BOARD_PLAY)["esp32"]["z-"] > 2
    page.evaluate(
        """async () => {
          const { hubTray } = await import('./js/prints.js'), { post, shellMat } = await import('./js/cradle.js');
          post(hubTray, shellMat, -95, 50, 3, 12, 20, 'print');
        }"""
    )
    seen = page.evaluate(PRINT_CHECK)["hub_tray"]
    assert seen["parts"] == 2 and seen["overhang"] > 2


# --- Buttons that move the camera to what they switch on ---

# Where the shown parts that *wanted* names end up on the screen, against the free area, in pixels.
SPREAD = """(wanted) => {
  const A = window.__AMH5__, f = A.freeArea(), menu = document.querySelector('#menu-wiring:not([hidden])')?.getBoundingClientRect(), box = new A.THREE.Box3(), v = new A.THREE.Vector3();
  const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  const right = menu && innerWidth > 899 ? Math.min(f.x + f.w, menu.left) : f.x + f.w;
  A.camera.updateMatrixWorld(); A.scene.updateMatrixWorld(true);
  const xs = [], ys = [];
  A.interactables.filter((o) => shown(o) && !o.userData.net && (wanted ? wanted.includes(o.userData.compId) : !/^(desk|laptop|usb_)/.test(o.userData.compId))).forEach((o) => {
    box.setFromObject(o);
    for (let i = 0; i < 8; i++) {
      v.set(i & 1 ? box.max.x : box.min.x, i & 2 ? box.max.y : box.min.y, i & 4 ? box.max.z : box.min.z).project(A.camera);
      xs.push((v.x * 0.5 + 0.5) * innerWidth); ys.push((-v.y * 0.5 + 0.5) * innerHeight);
    }
  });
  const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
  return { inside: x0 >= f.x - 1 && x1 <= right + 1 && y0 >= f.y - 1 && y1 <= f.y + f.h + 1, fills: Math.max((x1 - x0) / (right - f.x), (y1 - y0) / f.h) };
}"""


@pytest.mark.still
@pytest.mark.parametrize("width", [390, 1000, 1366, 1920])
@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_a_build_is_shown_whole_and_as_large_as_it_fits(page, rig, width) -> None:
    page.set_viewport_size({"width": width, "height": 800})
    use_rig(page, rig)
    if width >= 900:
        page.click("[aria-controls=menu-wiring]")
    poses = []
    for key in BUILD_KEYS:
        use_build(page, key)
        seen = page.evaluate(SPREAD, None)
        assert seen["inside"], key
        assert seen["fills"] > 0.85, key
        poses.append(page.evaluate(POSE))
    assert all(math.dist(a, b) > 0.05 for a, b in itertools.pairwise(poses[:2]))
    # In the flat view it fits just as well.
    page.keyboard.press("p")
    use_build(page, BUILD_KEYS[0])
    seen = page.evaluate(SPREAD, None)
    assert seen["inside"] and seen["fills"] > 0.85


@pytest.mark.still
def test_sensor_board_comes_into_sight(page) -> None:
    for board in ("soldered", "breadboard"):
        press(page, "[data-view=overview]")
        press(page, f"[data-hub={board}]")
        settle(page)
        assert page.evaluate("window.__AMH5__.state.view") == "hub"
        assert page.evaluate(SPREAD, ["sensor_hub", "hub_breadboard"])["fills"] > 0.4


@pytest.mark.still
def test_switching_something_on_shows_it_but_never_takes_a_held_camera(page) -> None:
    keys = (
        "xrayMode",
        "showTaptic",
        "showMagsafe",
        "showKeepOuts",
        "showSizes",
        "printColours",
    )
    for key in keys:
        press(page, "#reset")
        settle(page)
        before = page.evaluate(POSE)
        press(page, f"[data-toggle={key}]")
        settle(page)
        now = page.evaluate(POSE)
        assert now != pytest.approx(before, abs=0.01), key
        press(page, f"[data-toggle={key}]")
        settle(page)
        assert page.evaluate(POSE) == pytest.approx(now, abs=1e-6), key
        assert page.evaluate("window.__AMH5__.state.phoneOnly") is False, key
    press(page, "#reset")
    page.evaluate("window.__AMH5__.select('esp32')")
    settle(page)
    held = page.evaluate(POSE)
    for key in keys:
        press(page, f"[data-toggle={key}]")
    press(page, "[data-hub=soldered]")
    press(page, "[data-build=umc202hd]")
    settle(page)
    assert page.evaluate(POSE) == pytest.approx(held, abs=1e-6)


# --- Prints: the list and a print on its own ---


@pytest.mark.still
def test_the_printed_list_holds_all_twelve_with_the_needless_ones_apart(page) -> None:
    page.click("#tool-prints")
    listed = (
        "[...document.querySelectorAll('#rail-prints [data-print]')].map((b) => b.dataset.print)"
    )
    for key, build in BUILDS.items():
        use_build(page, key.value)
        others = [p for p in PRINTS if p not in build.prints]
        assert page.evaluate(listed) == [*build.prints, *others]
        apart = "[...document.querySelectorAll('#rail-prints .other [data-print]')].map((b) => b.dataset.print)"
        assert page.evaluate(apart) == others
        captions = page.locator("#rail-prints .caption").all_inner_texts()
        assert captions == [f"Printed 0/{len(build.prints)}", "Not in this build"]


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_colours_and_shell_work_on_a_print_alone(page, rig) -> None:
    use_rig(page, rig)
    page.click("#tool-prints")
    if rig == "foam":  # the prints belong to the cradle rig, so there one is shown alone at once
        assert page.evaluate(VIEWER)["modes"] == ["alone"]
    page.click("[data-print-mode=alone]")
    look = """() => { const m = []; window.__AMH5__.turning().group.traverse((o) => { if (o.isMesh && o.userData.solid) m.push(o.material); });
      return { colours: [...new Set(m.map((x) => x.color.getHexString()))], opacity: Math.min(...m.map((x) => x.opacity)) }; }"""
    plastic = page.evaluate("""async () => { const { plastic } = await import('./js/cradle.js'), { PRINT_COLOURS: c } = await import('./js/visual.js');
      return Object.fromEntries(Object.entries(c).map(([key, hex]) => [key, plastic(hex).getHexString()])); }""")
    plain = page.evaluate(look)
    page.click("[data-toggle=printColours]")
    assert page.evaluate(look)["colours"] == [plastic["phone_cradle"]] != plain["colours"]
    page.click("[data-shell='0.3']")
    assert page.evaluate(look)["opacity"] == pytest.approx(0.3)
    page.click("#print-next")  # the next one looks the same way
    seen = page.evaluate(look)
    assert seen["opacity"] == pytest.approx(0.3) and seen["colours"] == [plastic["cradle_arm"]]
    off = page.locator("[data-shell='0']")
    assert off.is_hidden()  # it would leave nothing to look at
    page.click("[data-shell='1']")
    page.click("[data-toggle=printColours]")
    assert page.evaluate(look)["opacity"] == 1
    page.keyboard.press("Escape")
    page.evaluate("document.getElementById('panel-prints').hidden = false")
    assert off.is_visible() and (off.get_attribute("aria-disabled") == "true") == (rig == "foam")


# --- The bar, the way back, and the scenes ---

SCENES = """async () => { const { SCENES } = await import('./js/scenes.js'), { VIEW_LABELS } = await import('./js/views.js');
  return [Object.keys(SCENES), Object.keys(VIEW_LABELS), Object.values(SCENES).map((s) => s.seconds)]; }"""
CLOCK = "() => window.__AMH5__.idle"


def with_scenes(page, extra: str = "") -> None:
    """Load the page again with its animations, which most checks leave out."""
    page.goto(f"{page.url.split('?')[0]}?debug=1&scenes=1{extra}")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)


def test_every_view_has_a_scene_of_five_to_nine_seconds(page) -> None:
    scenes, views, seconds = page.evaluate(SCENES)
    assert scenes == views and all(5 <= s <= 9 for s in seconds)


@pytest.mark.parametrize("rig", ["cradle", "foam"])
@pytest.mark.parametrize("part_of", range(3))
def test_a_scene_moves_and_ends_exactly_on_the_still_view(page, rig, part_of) -> None:
    """In thirds, so that they can run side by side."""
    state = """() => { const { explodeCurrent, below, focus, ...s } = window.__AMH5__.state; return JSON.stringify(s); }"""
    places = """() => { const A = window.__AMH5__; A.scene.updateMatrixWorld(true); return A.interactables.flatMap((o) => o.matrixWorld.elements.slice(12, 15)); }"""
    use_rig(page, rig)
    names = [n for n in VIEW_ORDER if rig == "cradle" or n != "underside"][part_of::3]
    still = {}
    for name in names:
        press(page, f"[data-view={name}]")
        settle(page)
        still[name] = [page.evaluate(what) for what in (POSE, state, places)]
    with_scenes(page, f"&rig={rig}")
    for name in names:
        press(page, f"[data-view={name}]")
        page.wait_for_function(
            "document.getElementById('view-play').getAttribute('aria-label') === 'Stop'"
        )
        assert moves_on(page, pose_of), name
        assert f"view={name}" in page.url or name == "overview"  # nothing half-finished in the link
        assert "explode=" not in page.url and "section=" not in page.url
        page.wait_for_function(
            "document.getElementById('view-play').getAttribute('aria-label') === 'Play'"
        )
        settle(page)  # and the page stops drawing
        pose, settings, where = still[name]
        assert page.evaluate(POSE) == pytest.approx(pose, abs=1e-3), name
        assert json.loads(page.evaluate(state)) == json.loads(settings), name
        assert page.evaluate(places) == pytest.approx(where, abs=1e-3), name


def test_a_touch_stops_the_scene_and_the_parts_find_their_places(page) -> None:
    with_scenes(page)
    explode = "window.__AMH5__.state.explodeCurrent"
    press(page, "[data-view=exploded]")
    page.wait_for_timeout(2500)
    page.mouse.move(400, 450)
    page.mouse.down()
    page.wait_for_timeout(60)
    held = page.evaluate(POSE)
    page.wait_for_timeout(700)
    assert page.evaluate(POSE) == pytest.approx(held, abs=1e-3)  # the camera is the visitor's
    page.mouse.up()
    settle(page)
    assert page.evaluate(explode) == 1 and page.evaluate("window.__AMH5__.state.fx") == {}
    assert page.evaluate("window.__AMH5__.state.view") is None
    # Its own button stops it too, and goes on to the still view.
    press(page, "[data-view=buttons]")
    page.wait_for_timeout(1200)
    page.click("#view-play")
    settle(page)
    stopped = page.evaluate(POSE)
    page.goto(f"{page.url.split('?')[0]}?debug=1&view=buttons")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    assert page.evaluate(POSE) == pytest.approx(stopped, abs=1e-3)


def test_anything_else_ends_a_scene_and_a_link_starts_none(page) -> None:
    with_scenes(page, "&view=exploded")
    playing = "document.getElementById('view-play').getAttribute('aria-label') === 'Stop'"
    assert page.evaluate(playing) is False
    ways = {
        "part": lambda: page.evaluate("window.__AMH5__.select('esp32')"),
        "build": lambda: press(page, "[data-build=umc404hd]"),
        "rig": lambda: press(page, "[data-rig=foam]"),
        "print": lambda: press(page, "#tool-prints"),
        "reset": lambda: press(page, "#reset"),
        "zoom": lambda: page.keyboard.press("+"),
        "another view, then back": lambda: (page.keyboard.press("1"), page.keyboard.press("z")),
    }
    for name, leave in ways.items():
        press(page, "#reset")
        press(page, "[data-view=esp32]")
        page.wait_for_timeout(600)
        assert page.evaluate(playing), name
        leave()
        page.wait_for_timeout(600)
        assert page.evaluate(playing) is False, name
        assert page.evaluate("window.__AMH5__.state.fx") == {}, name
    # The build tour ends it too, and plays its own step.
    press(page, "[data-view=esp32]")
    press(page, "#open-guide")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.step") == "meet"


def test_the_tour_goes_on_by_itself_until_it_is_stopped(page) -> None:
    with_scenes(page)
    tour = page.locator("#view-tour")
    tour.click()
    assert tour.get_attribute("aria-pressed") == "true"
    page.wait_for_function("window.__AMH5__.state.view === 'exploded'", timeout=20000)
    tour.click()
    settle(page)
    page.wait_for_timeout(1500)
    assert page.evaluate("window.__AMH5__.state.view") == "exploded"
    assert tour.get_attribute("aria-pressed") == "false"
    # On the phone it goes round the phone.
    page.click("#tool-phone")
    page.click("[data-phone-mode=alone]")
    page.click("#view-tour")
    page.wait_for_function("window.__AMH5__.state.stop === 'screen'", timeout=20000)
    page.keyboard.press("Escape")
    page.wait_for_timeout(1500)
    assert page.evaluate("window.__AMH5__.state.stop") is None


@pytest.mark.still
def test_with_reduced_motion_the_views_are_still_and_the_bar_says_why(page) -> None:
    with_scenes(page)
    press(page, "[data-view=exploded]")
    settle(page)
    assert page.evaluate("window.__AMH5__.explode") == 1
    for button in ("#view-play", "#view-tour"):
        assert page.locator(button).get_attribute("aria-disabled") == "true"
        assert (
            page.locator(button).get_attribute("data-tip") == "Your computer asks for less motion"
        )
    page.click("#view-next")
    assert page.evaluate("window.__AMH5__.state.view") == "wiring"
    page.click("#view-back")
    assert page.locator("#view-name").inner_text() == "Exploded"


@pytest.mark.still
def test_show_rig_brings_everything_back(page) -> None:
    whole = page.evaluate(IN_SIGHT)
    back = page.locator("#show-rig")
    assert back.is_hidden()
    hide = {
        "sensors view": lambda: press(page, "[data-view=sensors]"),
        "cut": lambda: page.keyboard.press("s"),
        "phone alone": lambda: press(page, "[data-phone-mode=alone]"),
        "phone lifted": lambda: press(page, "[data-phone-mode=lifted]"),
        "print": lambda: page.evaluate(
            "import('./js/ui.js').then((ui) => ui.viewPrint('hub_tray', true))"
        ),
        "show only": lambda: (
            page.evaluate("window.__AMH5__.select('esp32')"),
            page.keyboard.press("i"),
        ),
        "rotate": lambda: (
            page.evaluate("window.__AMH5__.select('hub_tray')"),
            page.keyboard.press("o"),
        ),
        "no prints": lambda: press(page, "[data-shell='0']"),
    }
    for name, away in hide.items():
        away()
        settle(page)
        assert back.is_visible(), name
        back.click()
        settle(page)
        assert back.is_hidden(), name
        assert set(page.evaluate(IN_SIGHT)) == set(whole), name
        now = page.evaluate(
            "(({ sectionCut, turning, viewing, selected }) => [sectionCut, turning, viewing, selected])(window.__AMH5__.state)"
        )
        assert now == [False, None, None, None], name


SUBJECT = {
    "overview": None, "exploded": None, "wiring": None, "underside": ["cradle_shell", "cradle_hatch"],
    "sensors": ["mems", "piezo"], "taptic": ["taptic"], "cut": ["mems", "piezo"], "adapter": ["lightning_adapter"],
    "hub": ["sensor_hub", "hub_breadboard"], "esp32": ["esp32"], "buttons": ["button_pod", "pod_board"],
    "audio": ["umc202hd", "umc404hd", "uca222"], "laptop": ["laptop"],
}  # fmt: skip


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
@pytest.mark.parametrize("build", ["umc202hd", "uca222-card"])
def test_every_view_is_filled_by_its_subject(page, rig, build) -> None:
    use_rig(page, rig)
    use_build(page, build)
    for name in VIEW_ORDER:
        if rig != "cradle" and name == "underside":
            continue
        press(page, f"[data-view={name}]")
        settle(page)
        seen = page.evaluate(SPREAD, SUBJECT[name])
        least = {"taptic": 0.2, "adapter": 0.25, "cut": 0.25}.get(name, 0.4)
        if rig != "cradle" and name == "exploded":
            continue  # only the phone and its foam come apart there, and they are framed
        assert seen["fills"] > least, (name, seen)
        assert seen["inside"] or name == "adapter", (name, seen)


@pytest.mark.still
@pytest.mark.parametrize("board", list(ESP32_BOARDS))
def test_nothing_covers_the_sync_board_when_exploded(page, board) -> None:
    use_board(page, board)
    for view in ("exploded", "plan"):
        page.evaluate("async (name) => (await import('./js/ui.js')).showView(name)", view)
        set_explode(page, 100)
        settle(page)
        covered = page.evaluate(
            """() => { const A = window.__AMH5__, V = A.THREE.Vector3, ray = new A.THREE.Raycaster(), box = new A.THREE.Box3(), board = A.interactables.filter((o) => o.userData.compId === 'control_board');
              A.scene.updateMatrixWorld(true); A.camera.updateMatrixWorld();
              const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
              board.forEach((o) => box.expandByObject(o));
              const others = A.interactables.filter((o) => shown(o) && /^(esp32|esp32_tray|board_hooks|electronics_base|hub_tray|esp32_usb|esp32_uart)$/.test(o.userData.compId));
              let hit = 0, all = 0;
              for (let i = 1; i < 8; i++) for (let k = 1; k < 20; k++) {
                const at = new V(box.min.x + (box.max.x - box.min.x) * i / 8, box.max.y, box.min.z + (box.max.z - box.min.z) * k / 20), from = A.camera.position;
                ray.set(from, at.clone().sub(from).normalize()); ray.far = from.distanceTo(at) - 0.05; all++;
                if (ray.intersectObjects(others, false).length) hit++;
              }
              return hit / all; }"""
        )
        assert covered == 0, view


@pytest.mark.still
def test_a_ticked_hold_makes_a_drag_slide_the_scene(page) -> None:
    where = "() => { const A = window.__AMH5__; return [...A.controls.target.toArray(), ...A.camera.position.toArray()]; }"
    hold = page.locator("#pan-hold")
    settle(page)
    start = page.evaluate(where)
    hold.check()
    drag(page)
    moved = [b - a for a, b in zip(start, page.evaluate(where), strict=True)]
    assert moved[:3] == pytest.approx(moved[3:], abs=1e-6) and math.dist(moved[:3], [0] * 3) > 0.3
    page.keyboard.press("1")
    settle(page)
    at = page.evaluate(
        "() => { const A = window.__AMH5__, v = new A.THREE.Box3().setFromObject(A.boxes.umc202hd).getCenter(new A.THREE.Vector3()).project(A.camera); return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight]; }"
    )
    page.mouse.click(*at)  # a click still chooses a part
    assert page.evaluate("window.__AMH5__.state.selected") == "umc202hd"
    page.keyboard.press("Escape")
    settle(page)
    hold.uncheck()
    start = page.evaluate(where)
    drag(page)
    assert page.evaluate(where)[:3] == pytest.approx(start[:3], abs=1e-3)  # it turns again
    hold.check()
    press(page, "#reset")
    assert hold.is_checked() is False


def test_a_ticked_hold_slides_with_one_finger(touch_page) -> None:
    page = touch_page
    settle(page)
    page.locator("#pan-hold").check()
    one = "(({ controls }) => [controls.touches.ONE, controls.mouseButtons.LEFT])(window.__AMH5__)"
    assert page.evaluate(one) == page.evaluate(
        "[window.__AMH5__.THREE.TOUCH.PAN, window.__AMH5__.THREE.MOUSE.PAN]"
    )
    target = "() => window.__AMH5__.controls.target.toArray()"
    start = page.evaluate(target)
    client = page.context.new_cdp_session(page)

    def touch(kind: str, *at: tuple[int, int]) -> None:
        points = [{"x": x, "y": y} for x, y in at]
        client.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

    touch("touchStart", (400, 400))
    for step in range(1, 7):
        touch("touchMove", (400 + 15 * step, 400 + 5 * step))
    touch("touchEnd")
    settle(page)
    assert math.dist(page.evaluate(target), start) > 0.3


# --- Every menu closes the same way ---


@pytest.mark.still
def test_every_menu_has_a_cross_and_closes_when_its_button_is_pressed_again(page) -> None:
    pairs = {
        "[aria-controls=menu-wiring]": "#menu-wiring",
        "#build-tag": "#menu-wiring",
        "#menu-more-button": "#menu-more",
        "#tool-views": "#fly-views",
        "#tool-labels": ".fly:has([data-labels])",
        "#tool-explode": ".fly:has(#explode)",
        "#tool-phone": "#panel-phone",
        "#tool-prints": "#panel-prints",
        "#tool-section": "#panel-section",
        "#open-guide": "#guide",
        "#open-parts": "#parts",
    }
    for button, panel in pairs.items():
        for close in ("press", "cross"):
            page.mouse.move(400, 400)
            page.click(button)
            assert page.locator(panel).is_visible(), button
            assert page.locator(button).get_attribute("aria-expanded") == "true", button
            page.wait_for_timeout(350)
            if close == "press":
                page.click(button)
            else:
                page.locator(panel).get_by_text("✕").click()
            assert page.locator(panel).is_hidden(), (button, close)
            assert page.locator(button).get_attribute("aria-expanded") == "false", button
            page.wait_for_timeout(50)
            assert page.locator(panel).is_hidden(), (button, close)
        if button == "#tool-section":  # its cross keeps the cut
            page.keyboard.press("s")
            page.keyboard.press("s")
    page.set_viewport_size({"width": 390, "height": 800})
    page.click("#menu-main-button")
    page.click("#menu-main [data-close-menu]")
    assert page.locator("#menu-main").is_hidden()


@pytest.mark.still
def test_a_pinned_list_stays_and_a_setting_left_on_shows_a_dot(page) -> None:
    page.click("#tool-labels")
    page.mouse.move(400, 400)
    page.wait_for_timeout(400)
    assert page.locator("[data-labels=all]").is_visible()
    page.click("[data-labels=all]")
    page.click("#tool-labels")
    dot = "getComputedStyle(document.getElementById('tool-labels'), '::after').width"
    assert page.evaluate(dot) == "5px"
    page.keyboard.press("l")
    assert page.evaluate(dot) != "5px"
    page.wait_for_function("location.search.includes('labels=off')")  # for "Main" is the usual one


# --- The link ---


@pytest.mark.still
@pytest.mark.parametrize("flat", [False, True])
def test_a_link_brings_back_a_camera_moved_by_hand(page, flat) -> None:
    if flat:
        page.keyboard.press("p")
    drag(page)
    page.click("#tool-in")
    settle(page)
    before = page.evaluate(POSE)
    page.wait_for_function("location.search.includes('cam=')")
    reload(page)
    after = page.evaluate(POSE)
    assert after == pytest.approx(before, rel=2e-3, abs=0.02)
    page.keyboard.press("1")
    page.wait_for_function("!location.search.includes('cam=')")
    for bad in ("1_2_3", "a_b_c_d_e_f", "1_2_3_4_5_6_7", "9999999_0_0_0_0_0"):
        page.goto(page.url.split("?")[0] + f"?debug=1&cam={bad}")
        page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
        assert page.evaluate("window.__AMH5__.state.view") == "overview", bad


@pytest.mark.still
def test_the_link_is_copied_without_the_clipboard_or_offered_to_copy(page) -> None:
    # As on a plain http address: there is no clipboard at all.
    page.evaluate(
        "Object.defineProperty(navigator, 'clipboard', { value: undefined, configurable: true })"
    )
    page.evaluate(
        "document.addEventListener('copy', () => { window.copied = String(document.activeElement.value); })"
    )
    page.click("#tool-link")
    page.wait_for_function("document.getElementById('hint').textContent === 'Link copied'")
    assert page.evaluate("window.copied") == page.url
    # As in an embedded view that never answers and refuses the older way too.
    page.evaluate(
        "Object.defineProperty(navigator, 'clipboard', { value: { writeText: () => new Promise(() => {}) }, configurable: true })"
    )
    page.evaluate("document.execCommand = () => false")
    page.click("#tool-link")
    page.locator("#link-box").wait_for(state="visible")
    assert page.locator("#link-text").input_value() == page.url
    assert page.evaluate(
        "(() => { const f = document.getElementById('link-text'); return f.selectionEnd - f.selectionStart; })()"
    ) == len(page.url)
    page.keyboard.press("Escape")
    assert page.locator("#link-box").is_hidden()


# --- The pan pad ---


@pytest.mark.still
def test_pan_pad_slides_the_scene_as_shift_and_a_drag_do(page) -> None:
    pad = page.locator("#pan-pad")
    box = pad.bounding_box()
    assert box["width"] == box["height"] >= 80
    assert box["x"] > 1366 / 2 and box["y"] < 768 / 2  # top right
    where = "() => { const A = window.__AMH5__; return [...A.controls.target.toArray(), ...A.camera.position.toArray()]; }"
    start = page.evaluate(where)
    page.mouse.move(box["x"] + 40, box["y"] + 40)
    page.mouse.down()
    page.mouse.move(box["x"] - 40, box["y"] + 90, steps=6)  # on past its edge
    page.mouse.up()
    settle(page)
    by_pad = page.evaluate(where)
    page.mouse.move(box["x"] - 90, box["y"] + 20)  # released: nothing follows the mouse
    assert page.evaluate(where) == pytest.approx(by_pad)
    moved = [b - a for a, b in zip(start, by_pad, strict=True)]
    assert moved[:3] == pytest.approx(moved[3:], abs=1e-6)  # it slides, and never turns
    assert math.dist(start[:3], by_pad[:3]) > 0.5
    page.click("#tool-back")
    settle(page)
    assert page.evaluate(where) == pytest.approx(start, abs=1e-3)
    page.keyboard.down("Shift")
    page.mouse.move(500, 400)
    page.mouse.down()
    page.mouse.move(420, 450, steps=6)
    page.mouse.up()
    page.keyboard.up("Shift")
    settle(page)
    assert page.evaluate(where) == pytest.approx(by_pad, abs=0.05)
    pad.focus()
    before = page.evaluate(where)
    page.keyboard.press("ArrowRight")
    settle(page)
    assert page.evaluate(where) != pytest.approx(before, abs=0.01)


# --- Tooltips ---


def test_every_button_explains_itself(page) -> None:
    bare = page.evaluate(
        """() => [...document.querySelectorAll('button')].filter((b) => !b.dataset.tip && !b.matches('[data-build], [data-part], [data-drawing], [data-face], [data-cut-axis], #menu-main *, .primary, dialog *'))
          .map((b) => b.id || b.outerHTML)"""
    )
    assert bare == []
    tips = page.evaluate("[...document.querySelectorAll('[data-tip]')].map((b) => b.dataset.tip)")
    assert len(tips) > 80 and all(len(t.split()) <= 10 for t in tips)
    assert page.locator("[title]").count() == 0  # one style, never two at once


@pytest.mark.still
def test_a_tooltip_shows_on_hover_and_focus_inside_the_window(page) -> None:
    tip = page.locator("#tip")
    for selector in (
        "[data-rig=foam]",
        "#tool-fit",
        "#tool-measure",
        "#pan-pad",
        "[data-trigger=music]",
        "#view-next",
    ):
        page.mouse.move(500, 400)
        assert tip.is_hidden() if tip.count() else True
        page.hover(selector)
        tip.wait_for(state="visible")
        assert page.locator(selector).get_attribute("data-tip") in tip.inner_text()
        a, b = tip.bounding_box(), page.locator(selector).bounding_box()
        assert (
            a["x"] >= 0
            and a["y"] >= 0
            and a["x"] + a["width"] <= 1366
            and a["y"] + a["height"] <= 768
        )
        assert (
            a["x"] + a["width"] <= b["x"]
            or b["x"] + b["width"] <= a["x"]
            or a["y"] + a["height"] <= b["y"]
            or b["y"] + b["height"] <= a["y"]
        ), selector
    page.mouse.move(500, 400)
    page.locator("#open-mine").focus()
    page.keyboard.press("Tab")
    tip.wait_for(state="visible")
    assert tip.inner_text().startswith("Every part and wire")
    page.keyboard.press("Escape")
    assert tip.is_hidden()


# --- Audio boxes, as measured ---

BOX_OF = {"umc202hd": "two_input", "umc404hd": "one_box", "uca222": "small_box"}
# Every named mesh of a box, by its face: middle and size in millimetres, in the box's own frame.
BOX_PARTS = """(id) => {
  const A = window.__AMH5__, T = A.THREE, found = {};
  A.scene.updateMatrixWorld(true);
  const root = A.boxes[id], own = root.matrixWorld.clone().invert();
  root.traverse((o) => {
    if (!o.isMesh || !o.name || o.name === 'print') return;
    const at = o.geometry.attributes.position, b = new T.Box3(), p = new T.Vector3();
    for (let i = 0; i < at.count; i++) b.expandByPoint(p.fromBufferAttribute(at, i).applyMatrix4(o.matrixWorld).applyMatrix4(own));
    (found[`${o.parent.name}/${o.name}`] ??= []).push([...b.getCenter(new T.Vector3()).toArray(), ...b.getSize(new T.Vector3()).toArray()]);
  });
  return found;
}"""


@pytest.mark.still
@pytest.mark.parametrize("key", sorted(AUDIO_BOXES))
def test_audio_boxes_are_drawn_as_measured(page, key) -> None:
    use_audio(page, BOX_OF[key])
    box, found = AUDIO_BOXES[key], page.evaluate(BOX_PARTS, key)
    wide, deep, high = box.size_mm
    ((_, body_y, body_z, *body),) = found["/body"]
    assert body[:2] == pytest.approx([wide, box.body_high_mm], abs=0.05)
    assert body_y + body[1] / 2 == pytest.approx(high, abs=0.05)
    named = {f"{face}/{i.name}" for face, items in box.faces.items() for i in items}
    assert named <= set(found)
    for face, items in box.faces.items():
        for item in items:
            ((x, y, z, *size),) = found[f"{face}/{item.name}"]
            if key != "uca222":
                # The rear is seen from behind, so there x runs the other way.
                along = x + wide / 2 if face == "front" else wide / 2 - x
                expected = (item.x_mm, high - item.y_mm)
                assert (z > 0) == (face == "front"), item.name
                across = size[0]
            elif face in ("rear", "front"):
                along, expected = wide / 2 - x, (item.x_mm, high - item.y_mm)
                assert (z > 0) == (face == "rear"), item.name
                across = size[0]
            elif face == "left":
                along, expected = body_z + box.body_deep_mm / 2 - z, (item.x_mm, high - item.y_mm)
                assert x > wide / 2, "the cable leaves from a short side"
                across = None
            else:
                along, expected = wide / 2 - x, (item.x_mm, None)
                assert body_z + box.body_deep_mm / 2 - z == pytest.approx(item.y_mm, abs=0.05)
                across = size[0]
            assert along == pytest.approx(expected[0], abs=0.05), item.name
            if expected[1] is not None and item.kind != "wheel":
                # The flange of a combo socket and the frame of a button reach past the size given.
                assert y == pytest.approx(expected[1], abs=0.25), item.name
            if across is not None and item.kind not in ("combo", "xlr"):
                assert across == pytest.approx(item.wide_mm, abs=1.05), item.name
    if key == "uca222":
        # The sockets are part of the 60 mm.
        ((_, _, z, *size),) = found["rear/input_l"]
        assert z + size[2] / 2 - (body_z - body[2] / 2) == pytest.approx(deep, abs=0.15)
    else:
        assert len(found["/foot"]) == 4
        for x, y, _, *size in found["/foot"]:
            left, right = box.foot_mm
            assert min(abs(x + wide / 2 - left), abs(wide / 2 - x - right)) < 0.05
            assert y - size[1] / 2 == pytest.approx(0, abs=0.01)


@pytest.mark.still
@pytest.mark.parametrize("key", sorted(AUDIO_BOXES))
def test_audio_plugs_have_a_real_size_and_do_not_touch(page, key) -> None:
    use_audio(page, BOX_OF[key])
    plugs = page.evaluate(
        """(id) => {
          const A = window.__AMH5__, T = A.THREE, part = id === 'uca222' ? 'rca_plugs' : 'jack_plugs';
          A.scene.updateMatrixWorld(true);
          return A.interactables.filter((o) => { let r = o; while (r && r !== A.boxes[id]) r = r.parent; return r && o.userData.compId === part; }).map((o) => {
            const b = new T.Box3().setFromObject(o);
            return [...b.min.toArray(), ...b.max.toArray()].map((v) => v / A.MM);
          }).sort((a, b) => a[0] - b[0]);
        }""",
        key,
    )
    spec = AUDIO_PLUGS["rca" if key == "uca222" else "jack"]
    assert len(plugs) == {"umc202hd": 2, "umc404hd": 4, "uca222": 2}[key]
    for x0, y0, z0, x1, y1, z1 in plugs:
        assert [x1 - x0, y1 - y0, z1 - z0] == pytest.approx(
            [spec.diameter_mm, spec.diameter_mm, spec.outside_mm], abs=0.2
        )
        assert y0 > 0, "above the desk"
    for a, b in itertools.pairwise(plugs):
        assert b[0] - a[3] > 2


# --- Sensors, as measured ---


@pytest.mark.still
def test_the_accelerometer_board_is_drawn_as_measured(page) -> None:
    found = page.evaluate(
        """() => {
          const A = window.__AMH5__, V = A.THREE.Vector3;
          A.scene.updateMatrixWorld(true);
          const onPhone = (o) => A.phone.worldToLocal(o.getWorldPosition(new V())).toArray();
          const box = new A.THREE.Box3();
          A.memsSolids.forEach((m) => { m.geometry.computeBoundingBox(); m.updateMatrix(); box.union(m.geometry.boundingBox.clone().applyMatrix4(m.matrix)); });
          return { size: box.getSize(new V()).toArray(), low: box.min.z,
            pins: Object.fromEntries(['VIN', 'GND', 'SCL', 'SDA', 'SDO', 'CS'].map((n) => [`mems.${n}`, onPhone(A.pins[`mems.${n}`])])) };
        }"""
    )
    long, wide = BREAKOUT.outline_mm
    assert found["size"] == pytest.approx([long, wide, BREAKOUT.height_mm], abs=0.05)
    assert found["low"] == pytest.approx(0, abs=0.03)  # nothing stands out towards the glass
    wired = {p.wire: to_scene(*on_phone(p.x_mm, p.y_mm)) for p in BREAKOUT.pads if p.wire}
    assert wired.keys() == found["pins"].keys()
    for end, (x, y, z) in found["pins"].items():
        assert (x, z) == pytest.approx(wired[end], abs=0.01), end
        assert y < -PHONE.depth_mm / 2 - BREAKOUT.pcb_mm  # on the side of the chip


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_the_sensors_arrows_follow_the_matrix(page, rig) -> None:
    use_rig(page, rig)
    # Each arrow's direction in the phone's axes: X right, Y towards the top edge, Z out of the screen.
    arrows = page.evaluate(
        """() => {
          const A = window.__AMH5__, V = A.THREE.Vector3;
          A.scene.updateMatrixWorld(true);
          return A.sensorAxes.children.filter((o) => o.type === 'ArrowHelper').map((o) => {
            const from = A.phone.worldToLocal(o.localToWorld(new V(0, 0, 0))), to = A.phone.worldToLocal(o.localToWorld(new V(0, 1, 0)));
            const d = to.sub(from).normalize();
            return [d.x, -d.z, d.y];
          });
        }"""
    )
    for arrow, column in zip(arrows, zip(*PLACEMENT_A.sensor_to_phone, strict=True), strict=True):
        assert arrow == pytest.approx(column, abs=1e-6)


@pytest.mark.still
def test_the_piezo_is_drawn_layer_by_layer(page) -> None:
    layers = page.evaluate(
        """() => ['brassDisc', 'ceramicDisc', 'electrodeDisc'].map((name) => {
          const { radiusTop, height } = window.__AMH5__[name].geometry.parameters, y = window.__AMH5__[name].position.y;
          return [2 * radiusTop, y + height / 2, y - height / 2];
        })"""
    )
    disc = PIEZO_DISCS[0]
    plate, ceramic, silver = layers
    assert [plate[0], ceramic[0], silver[0]] == pytest.approx(
        [disc.plate_mm[0], disc.ceramic_mm, disc.electrode_mm]
    )
    assert plate[1:] == pytest.approx([0, -disc.plate_mm[1]])  # the brass lies on the tape
    assert ceramic[1] == pytest.approx(plate[2]) and silver[1] == pytest.approx(ceramic[2])
    assert silver[2] == pytest.approx(-disc.total_mm)


@pytest.mark.still
def test_the_plugs_are_as_long_as_joined(page) -> None:
    # Along the wires, which is the scene's X. The 6-way and the 2-way pair stand side by side.
    long, high = page.evaluate(
        """() => { const A = window.__AMH5__, box = new A.THREE.Box3(), one = new A.THREE.Box3();
          A.scene.updateMatrixWorld(true);
          A.interactables.filter((o) => o.visible && o.userData.compId === 'sensor_connector' && A.world.worldToLocal(o.getWorldPosition(new A.THREE.Vector3())).z > 0).forEach((o) => box.union(one.setFromObject(o)));
          const size = box.getSize(new A.THREE.Vector3()).divideScalar(A.MM); return [size.x, size.y]; }"""
    )
    assert long == pytest.approx(PARTS["sensor_connector"].size_mm[1], abs=0.01)
    assert high == pytest.approx(PARTS["sensor_connector"].size_mm[2], abs=0.2)


def test_details_open_the_sensors_own_drawings(page) -> None:
    for part, drawing in (("mems", "sensor-board"), ("piezo", "sensor-piezo")):
        page.evaluate("(id) => window.__AMH5__.select(id)", part)
        page.click("#open-details")
        page.click("#details-drawing")
        assert page.get_attribute("#diagram-image", "src") == f"diagrams/{drawing}.svg"
        page.keyboard.press("Escape")


# --- ESP32-S3 boards ---

OTHER_BOARDS = [name for name in ESP32_BOARDS if name != DEFAULT_ESP32_BOARD]

# The chosen board as drawn, in its own frame: x to the right and y from the USB end, antenna at the top.
BOARD_AS_DRAWN = """() => {
  const A = window.__AMH5__, { esp, espPcb } = A.bench, T = A.THREE, half = espPcb.geometry;
  half.computeBoundingBox();
  const long = half.boundingBox.max.z - half.boundingBox.min.z, back = esp.matrixWorld.clone().invert();
  A.scene.updateMatrixWorld(true);
  const inBoard = (o) => { const b = new T.Box3().setFromObject(o).applyMatrix4(back); return { x: [b.min.x, b.max.x], y: [long / 2 - b.max.z, long / 2 - b.min.z], h: [b.min.y, b.max.y] }; };
  const all = []; esp.traverse((o) => { if (o.isMesh) all.push(o); });
  const own = all.filter((o) => o.userData.compId === 'esp32').map(inBoard), size = (b) => [b.x[1] - b.x[0], b.y[1] - b.y[0]];
  const biggest = (list) => list.sort((p, q) => size(q)[0] * size(q)[1] - size(p)[0] * size(p)[1])[0];
  const of = (id) => all.filter((o) => o.userData.compId === id).map(inBoard);
  const socket = (id) => biggest(of(id)), top = inBoard(espPcb).h[1];
  const pads = own.filter((b) => b.h[1] - b.h[0] < 0.55 && Math.abs(size(b)[0] - 1.55) < 0.06 && Math.abs(size(b)[1] - 1.55) < 0.06).map((b) => [(b.x[0] + b.x[1]) / 2, (b.y[0] + b.y[1]) / 2]);
  const capped = of('esp32_5v').map((b) => [(b.x[0] + b.x[1]) / 2, (b.y[0] + b.y[1]) / 2]);
  return { pcb: inBoard(espPcb), module: own.find((b) => Math.abs(size(b)[0] - 18) < 0.05 && Math.abs(size(b)[1] - 25.5) < 0.05), usb: socket('esp32_usb'), uart: of('esp32_uart').length ? socket('esp32_uart') : null,
    plug: socket('usb_cable'), pads: [...pads, ...capped], capped, top, models: esp.children.filter((o) => o.children.length > 20).length };
}"""


@pytest.mark.still
@pytest.mark.parametrize("name", list(ESP32_BOARDS))
def test_every_board_is_drawn_at_its_makers_sizes(page, name) -> None:
    board = ESP32_BOARDS[name]
    use_board(page, name)
    near = lambda value, tol=0.03: pytest.approx(value, abs=tol)  # noqa: E731
    middle = lambda span: sum(span) / 2  # noqa: E731
    for rig in ("cradle", "foam"):
        use_rig(page, rig)
        drawn = page.evaluate(BOARD_AS_DRAWN)
        assert drawn["models"] == 1  # the others are not in the scene
        long, wide, thick = board.size_mm
        assert drawn["pcb"]["x"] == near([-wide / 2, wide / 2])
        assert drawn["pcb"]["y"] == near([0, long])
        assert drawn["pcb"]["h"][1] - drawn["pcb"]["h"][0] == near(thick)
        tip = long + board.antenna_overhang_mm
        assert drawn["module"]["y"] == near([tip - WROOM.size_mm[0], tip])
        assert middle(drawn["module"]["x"]) == near(0)
        # The socket in use, the empty one, and the plug in the right one.
        for key, socket in (
            ("usb", board.native),
            ("uart", next((s for s in board.sockets if not s.native), None)),
        ):
            if socket is None:
                assert drawn[key] is None
                continue
            assert middle(drawn[key]["x"]) == near(socket.x_mm)
            assert drawn[key]["x"][1] - drawn[key]["x"][0] == near(board.socket_mm[0])
            assert drawn[key]["y"][0] == near(-board.socket_lip_mm, 0.2)
        assert middle(drawn["plug"]["x"]) == near(board.native.x_mm)
        assert drawn["plug"]["y"][1] == near(-board.socket_lip_mm)
        # All 44 pins, with a cap on the one that carries 5 V.
        wanted = [board.pin_at(f"{h}-{n}") for h in ("J1", "J3") for n in range(1, 23)]
        assert len(drawn["pads"]) == 44
        for pin in wanted:
            assert min(math.dist(pin, pad) for pad in drawn["pads"]) < 0.05, pin
        assert drawn["capped"] == [near(list(board.pin_at("J1-21")))]


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
@pytest.mark.parametrize("name", OTHER_BOARDS)
def test_wires_follow_every_board(page, name, rig) -> None:
    """As for the first board: attached, clear of everything and gently bent, in every setup."""
    use_board(page, name)
    use_rig(page, rig)
    for setup, path_c in SETUPS:
        use_audio(page, setup)
        show_path_c(page, path_c)
        where = f"{setup}, path {'C' if path_c else 'B'}"
        gaps = page.evaluate(WIRE_GAPS)
        assert gaps["count"] >= 25 and gaps["worst"] < 0.05, where
        assert page.evaluate(WIRE_COLLISIONS)["bad"] == [], where
        assert page.evaluate(TIGHT_BENDS, [MIN_WIRE_BEND_MM, MIN_CABLE_BEND_MM]) == [], where
        assert page.evaluate(WIRES_IN_KEEP_OUTS) == [], where


# The electronics base's own pieces, and the gap between the tray in use and the board's module and sockets.
BASE_PIECES = """() => { const A = window.__AMH5__, base = [...A.printOf].find(([, id]) => id === 'electronics_base')[0], out = [];
  base.traverse((o) => { if (o.userData.solid) out.push(o.userData.solid); }); return JSON.stringify(out); }"""
TRAY_IN_BOARD = """() => {
  const A = window.__AMH5__, T = A.THREE, bad = [];
  A.scene.updateMatrixWorld(true);
  const box = (o) => new T.Box3().setFromObject(o).expandByScalar(-0.05 * A.MM);
  const board = []; A.bench.esp.traverse((o) => { if (o.isMesh && !o.material.map) board.push(o); });
  const tray = [...A.printOf].find(([, id]) => id === 'esp32_tray')[0];
  tray.traverse((o) => { if (o.userData.solid) board.forEach((b) => { if (box(o).intersectsBox(box(b))) bad.push(b.userData.compId); }); });
  return bad;
}"""


@pytest.mark.still
@pytest.mark.parametrize("name", list(ESP32_BOARDS))
def test_every_tray_prints_well_and_holds_its_board(page, name) -> None:
    base = page.evaluate(BASE_PIECES)
    use_board(page, name)
    assert page.evaluate(BASE_PIECES) == base  # one base for all of them
    seen = page.evaluate(PRINT_CHECK)["esp32_tray"]
    assert seen["parts"] == 1 and seen["blocked"] == 0
    assert seen["overhang"] <= 1.25, seen["where"]
    assert seen["thinnest"] >= 1.2, seen["thinAt"]
    long, wide = ESP32_TRAY.size_mm(ESP32_BOARDS[name])
    assert [seen["size"][2], seen["size"][0]] == pytest.approx([long, wide], abs=0.6)
    assert seen["marks"] == ["esp32_tray"]
    assert page.evaluate(TRAY_IN_BOARD) == []  # no hook in the antenna, no stop in the plug
    for key in BUILD_KEYS:
        use_build(page, key)
        assert page.evaluate(PRINT_CLASHES) == {}, key
        play = page.evaluate(BOARD_PLAY)["esp32"]
        assert all(0.1 <= gap <= 0.6 for gap in play.values()), (key, play)


@pytest.mark.still
def test_the_board_is_in_the_link_and_leaves_the_build_alone(page) -> None:
    now = "() => [window.__AMH5__.state.espBoard, [...document.querySelectorAll('[data-esp][aria-pressed=true]')].map((b) => b.dataset.esp)]"
    settle(page)
    assert page.evaluate(now) == [DEFAULT_ESP32_BOARD, [DEFAULT_ESP32_BOARD]]
    for name in ESP32_BOARDS:
        use_board(page, name)
        assert page.locator("#build-tag").inner_text() == "Build: UMC202HD"
        reload(page)
        assert page.evaluate(now) == [name, [name]]
        assert ("board=" in page.url) == (name != DEFAULT_ESP32_BOARD)
    use_build(page, "uca222-esp32")  # another build keeps the board
    assert page.evaluate(now)[0] == OTHER_BOARDS[-1]
    press(page, "#reset")
    page.wait_for_function("!window.location.search.includes('board=')")
    assert page.evaluate(now)[0] == DEFAULT_ESP32_BOARD
    page.goto(f"{page.url.split('?')[0]}?debug=1&board=__proto__")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    assert page.evaluate(now)[0] == DEFAULT_ESP32_BOARD


@pytest.mark.still
def test_switching_the_board_shows_it_and_changes_every_text(page) -> None:
    settle(page)
    for name in OTHER_BOARDS:
        use_board(page, name)
        assert page.evaluate("window.__AMH5__.state.view") == "esp32"  # it comes into sight
    texts = """(id) => import('./js/components.js').then(({ cardFor, detailsFor }) => JSON.stringify([cardFor(id), detailsFor(id)]))"""
    for name, board in ESP32_BOARDS.items():
        use_board(page, name)
        assert board.name in page.evaluate(texts, "esp32")
        assert f"{board.size_mm[0]:.2f} × {board.size_mm[1]:.2f}" in page.evaluate(texts, "esp32")
        assert board.connector in page.evaluate(texts, "esp32_usb")
        assert ("Micro-USB" in page.evaluate(texts, "usb_cable")) == (board.connector == "Micro-B")
        long, wide = ESP32_TRAY.size_mm(board)
        assert f"{wide:.0f} × {int(long + 0.5)} mm" in page.evaluate(texts, "esp32_tray")
        assert ("jumpers" in page.evaluate(texts, "breadboard")) == (not board.free_holes[1])
        # The empty socket is there only where the board has one.
        shown = page.evaluate(IN_SCENE)["parts"]
        assert ("esp32_uart" in shown) == (len(board.sockets) > 1)
        for part in page.evaluate("Object.keys(window.__AMH5__.rig.esp32_boards)"):
            card = page.evaluate(texts, "esp32")
            assert (ESP32_BOARDS[part].name in card) == (part == name)
    # With a card open the camera stays, and the card changes with the board. Its drawing is the board's own.
    use_board(page, "devkitc")
    page.evaluate("window.__AMH5__.select('esp32')")
    settle(page)
    use_board(page, "waveshare")
    assert "ESP32-S3-DEV-KIT" in page.locator("#card").inner_text()
    page.click("#open-details")
    page.click("#details-drawing")
    assert page.locator("#diagram-image").get_attribute("src") == "diagrams/esp32-waveshare.svg"
    page.keyboard.press("Escape")
    # The socket that this board lacks brings back one that has it.
    page.evaluate("window.__AMH5__.select('esp32_uart')")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.espBoard") == DEFAULT_ESP32_BOARD


@pytest.mark.still
def test_viewer_section_and_rotate_follow_the_board(page) -> None:
    page.click("#tool-prints")
    page.evaluate("import('./js/ui.js').then((ui) => ui.viewPrint('esp32_tray', false))")
    for name, board in ESP32_BOARDS.items():
        use_board(page, name)
        for button in ("[data-print-mode=bed]", "[data-print-mode=alone]"):
            page.click(button)
            settle(page)
            seen = page.evaluate(VIEWER)
            long, wide = ESP32_TRAY.size_mm(board)
            assert seen["key"] == "esp32_tray"
            assert [seen["size"][0], seen["size"][2]] == pytest.approx([wide, long], abs=0.1)
            assert f"{wide:.0f} × {int(long + 0.5)} ×" in seen["facts"]
            assert board.name in page.locator("#print-line").inner_text()
    page.keyboard.press("Escape")
    page.keyboard.press("Escape")
    page.click("#tool-section")
    for name in ESP32_BOARDS:
        use_board(page, name)
        page.click("[data-cut-stop=esp32]")
        settle(page)
        cut = {f["id"] for f in page.evaluate("window.__AMH5__.section.cutFaces")}
        assert {"esp32", "esp32_usb", "board_hooks", "esp32_tray", "electronics_base"} <= cut, name
    press(page, "#tool-section")
    page.evaluate("window.__AMH5__.select('esp32')")
    settle(page)
    page.click("#turn-open")
    settle(page)
    first = page.evaluate("window.__AMH5__.turning().radius")
    use_board(page, "yd")  # another board ends the turning
    assert page.evaluate("window.__AMH5__.turning().id") is None
    page.click("#turn-open")
    settle(page)
    assert page.evaluate("window.__AMH5__.turning().radius") != first


@pytest.mark.still
@pytest.mark.parametrize("name", OTHER_BOARDS)
def test_the_tour_goes_on_with_another_board(page, name) -> None:
    open_step(page, "esp32")
    use_board(page, name)
    assert page.evaluate("window.__AMH5__.state.step") == "esp32"
    assert page.evaluate("window.__AMH5__.state.espBoard") == name
    page.click("#guide-drawing")
    page.keyboard.press("Escape")
    assert page.locator("#guide-drawing").get_attribute("data-drawing") == f"esp32-tray-{name}"
    open_step(page, "power")
    marked = "marked USB" in page.locator("#guide-text").inner_text()
    assert marked == (len(ESP32_BOARDS[name].sockets) > 1)


# --- Drawing: joined shapes, soft shading and colours ---

BOTH_WAYS = """async () => {
  const A = window.__AMH5__, gl = A.renderer.getContext(), { drawingBufferWidth: w, drawingBufferHeight: h } = gl, pictures = [], calls = [];
  for (const on of [true, false]) {
    A.joined.on = on; A.renderer.shadowMap.needsUpdate = true;
    A.drawScene(); calls.push(A.renderer.info.render.calls);
    const pixels = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, pixels); pictures.push(pixels);
  }
  A.joined.on = true;
  let off = 0, light = 0;
  for (let i = 0; i < pictures[0].length; i += 4) {
    if (Math.max(...[0, 1, 2].map((k) => Math.abs(pictures[0][i + k] - pictures[1][i + k]))) > 40) off++;
    light = Math.max(light, pictures[0][i]);
  }
  return { calls, off: off / (w * h), light, skins: A.joined.count() };
}"""


@pytest.mark.still
@pytest.mark.parametrize(
    "link",
    [
        "view=overview",
        "view=exploded",
        "view=wiring",
        "view=cut",
        "view=taptic",
        "view=overview&colours=1",
        "shell=30",
        "part=esp32",
        "step=mems",
        "rig=foam",
        "build=uca222-card&hub=soldered&board=devkitc",
    ],
)
def test_joined_shapes_look_the_same_and_cost_less(page, link) -> None:
    page.goto(f"{page.url.split('?')[0]}?debug=1&labels=off&{link}")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    found = page.evaluate(BOTH_WAYS)
    joined, single = found["calls"]
    assert found["light"] > 100 and found["skins"] > 50  # there is a picture, and there are skins
    assert found["off"] < 0.002, found
    assert joined <= 400 and joined < single * 0.7


@pytest.mark.still
def test_shapes_are_all_back_after_a_picture(page) -> None:
    """Tapping, cutting and turning work with the shapes, so a drawing must leave no trace."""
    look = """() => { const A = window.__AMH5__, m = []; A.scene.traverse((o) => m.push([o.id, o.layers.mask, o.visible, o.parent?.id ?? 0])); return m; }"""
    before = page.evaluate(look)
    page.evaluate("window.__AMH5__.drawScene()")
    assert page.evaluate(look) == before
    # A piece that moves on its own is drawn where it is, not where its skin was made: one by one.
    calls = page.evaluate(
        """async () => {
          const A = window.__AMH5__, { pads } = await import('./js/cradle.js'), draw = () => { A.drawScene(); return A.renderer.info.render.calls; };
          const together = draw();
          pads[0].position.x += 1;
          const apart = draw();
          pads[0].position.x -= 1;
          return [together, apart, draw()];
        }"""
    )
    assert calls[1] > calls[0] == calls[2]


@pytest.mark.still
def test_soft_shading_darkens_corners_and_can_be_switched_off(page) -> None:
    page.goto(f"{page.url.split('?')[0]}?debug=1&shade=1&labels=off&view=hub")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    light = """() => { const A = window.__AMH5__, gl = A.renderer.getContext(), { drawingBufferWidth: w, drawingBufferHeight: h } = gl, p = new Uint8Array(w * h * 4);
      A.drawScene(); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, p); let sum = 0; for (let i = 0; i < p.length; i += 4) sum += p[i]; return sum / (w * h); }"""
    shaded = page.evaluate(light)
    assert page.evaluate(light) == shaded  # the same picture every time
    press(page, "[data-toggle=softShade]")
    settle(page)
    plain = page.evaluate(light)
    assert plain * 0.8 < shaded < plain * 0.995
    press(page, "[data-toggle=softShade]")
    press(page, "#tool-section")  # in a cut it would darken faces that are only drawn
    settle(page)
    cut = page.evaluate(light)
    page.evaluate("window.__AMH5__.state.softShade = false")
    assert page.evaluate(light) == pytest.approx(cut, abs=1e-4)  # a pixel may round the other way
    # Too slow: it goes, and its switch says why.
    page.evaluate("window.__AMH5__.slow.off = true")
    page.evaluate("import('./js/ui.js').then((ui) => ui.refresh())")
    settle(page)
    assert "slow" in page.locator("[data-toggle=softShade]").get_attribute("data-tip")


def test_every_painted_picture_has_the_colours_it_was_painted_in(page) -> None:
    wrong = page.evaluate(
        """() => { const A = window.__AMH5__, bad = []; A.scene.traverse((o) => [o.material].flat().forEach((m) => { if (m?.map && m.map.colorSpace !== 'srgb') bad.push(o.userData.compId ?? o.name); })); return bad; }"""
    )
    assert wrong == []


@pytest.mark.still
def test_the_phones_screen_follows_what_happens(page) -> None:
    screen = "import('./js/phone.js').then((p) => p.display.material.map.id)"
    keys = page.evaluate(screen)
    press(page, "[data-trigger=music]")
    assert page.evaluate(screen) != keys
    press(page, "[data-trigger=typing]")
    assert page.evaluate(screen) == keys


# --- The controls ---

BESIDE = """async () => {
  const A = window.__AMH5__, { familyOf, OVERLAYS } = await import('./js/state.js'), free = A.freeArea(), covered = [];
  const shown = (o) => { while (o) { if (!o.visible) return false; o = o.parent; } return true; };
  document.querySelectorAll('.label:not([hidden])').forEach((el) => {
    const { id } = el.dataset, r = el.getBoundingClientRect();
    if (id.startsWith('net:')) return;
    const family = familyOf(id).filter((part) => part === id || !OVERLAYS.includes(part)), v = new A.THREE.Vector3(), spots = [];
    A.interactables.filter((o) => family.includes(o.userData.compId) && !o.userData.net && !o.isInstancedMesh && shown(o)).forEach((o) => {
      const p = o.geometry.attributes.position;
      for (let i = 0; i < p.count; i += Math.max(1, Math.floor(p.count / 400))) { v.fromBufferAttribute(p, i).applyMatrix4(o.matrixWorld).project(A.camera); spots.push([(v.x * 0.5 + 0.5) * innerWidth, (0.5 - v.y * 0.5) * innerHeight]); }
    });
    const wide = Math.max(...spots.map((s) => s[0])) - Math.min(...spots.map((s) => s[0])), high = Math.max(...spots.map((s) => s[1])) - Math.min(...spots.map((s) => s[1]));
    const fills = wide > free.w * 0.8 || high > free.h * 0.8;
    if (!fills && spots.some(([x, y]) => x > r.left + 1 && x < r.right - 1 && y > r.top + 1 && y < r.bottom - 1)) covered.push(el.textContent);
  });
  return covered;
}"""


@pytest.mark.still
@pytest.mark.parametrize("size", [(1366, 768), (390, 844)])
def test_names_stand_beside_their_parts(page, size) -> None:
    page.set_viewport_size({"width": size[0], "height": size[1]})
    shown = 0
    for view in VIEW_ORDER:
        page.evaluate("async (name) => (await import('./js/ui.js')).showView(name)", view)
        settle(page)
        shown += len(page.evaluate(LABELS))
        assert page.evaluate(BESIDE) == [], view
    assert shown > 20
    for step in ("mems", "piezo", "c2", "esp32", "adapter", "sockets"):
        open_step(page, step)
        assert page.evaluate(LABELS), step
        assert page.evaluate(BESIDE) == [], step


@pytest.mark.still
@pytest.mark.parametrize("build", BUILD_KEYS)
def test_the_tour_is_calm(page, build) -> None:
    """One set of step buttons and at most forty controls, at every step."""
    page.set_viewport_size({"width": 1440, "height": 900})
    use_build(page, build)
    press(page, "#open-guide")
    count = int(page.locator("#guide-count").inner_text().split("/")[1])
    seen = page.evaluate(
        """async (count) => {
          const ui = await import('./js/ui.js'), out = [];
          for (let i = 0; i < count; i++) {
            ui.showStep(i);
            const shown = [...document.querySelectorAll('button, a, input, select')].filter((e) => !e.closest('dialog') && e.checkVisibility() && e.getBoundingClientRect().width);
            out.push([shown.length, ['view-bar', 'view-next'].some((id) => document.getElementById(id).getClientRects().length)]);
          }
          return out;
        }""",
        count,
    )
    assert max(n for n, _ in seen) <= 40 and not any(bar for _, bar in seen)
    # Whatever is hidden can still be brought back from there.
    press(page, "#tool-section")
    settle(page)
    assert page.locator("#show-rig").is_visible() and page.locator("#view-next").is_hidden()


@pytest.mark.still
def test_the_parts_list_can_be_searched(page) -> None:
    press(page, "#open-parts")
    names = page.locator("#parts-list button")
    everything = names.count()
    page.keyboard.type("resistor r1")  # letters, not shortcuts
    found = names.all_inner_texts()
    assert 5 <= len(found) < 12 and "Resistor R10" in found
    assert page.evaluate("window.__AMH5__.state.rig") == "cradle"
    page.locator("#parts-find").fill("zzz")
    assert page.locator("#parts-list").inner_text() == "Nothing found"
    page.locator("#parts-find").fill("")
    assert names.count() == everything
    page.keyboard.press("Escape")
    assert page.locator("#parts").is_hidden()


@pytest.mark.still
def test_tools_have_names_where_there_is_room(page) -> None:
    page.set_viewport_size({"width": 1366, "height": 768})
    strip = page.locator("#tool-strip")
    assert strip.inner_text().split() == (
        "Views Wiring Labels Phone Vibration Prints Section Explode Measure Picture Link".split()
    )
    assert strip.bounding_box()["width"] == page.locator("#pan-box").bounding_box()["width"]
    page.set_viewport_size({"width": 1100, "height": 768})
    assert strip.inner_text().strip() == ""


def test_icons_and_share_images_exist_at_their_stated_size(page) -> None:
    found = page.evaluate(
        """async () => {
          const home = document.querySelector('link[rel=canonical]').href, here = location.href.replace(/[^/]*$/, ''), out = [];
          const size = async (url) => { const image = new Image(); image.src = url; await image.decode(); return [image.naturalWidth, image.naturalHeight]; };
          const metas = [...document.querySelectorAll('meta[property^="og:image"]')].map((m) => [m.getAttribute('property'), m.content]);
          metas.forEach(([name, value], i) => { if (name === 'og:image') out.push([value, metas.slice(i + 1, i + 4).filter(([n]) => /width|height/.test(n)).map(([, v]) => Number(v))]); });
          for (const row of out) { if (!row[0].startsWith(home)) throw new Error(row[0]); row.push(await size(row[0].replace(home, here))); }
          const manifest = await (await fetch('site.webmanifest')).json();
          for (const { src, sizes } of manifest.icons) out.push([src, sizes === 'any' ? null : sizes.split('x').map(Number), await size(src)]);
          for (const link of document.querySelectorAll('link[rel*=icon]')) out.push([link.getAttribute('href'), null, await size(link.href)]);
          const card = document.querySelector('meta[name="twitter:image"]').content;
          return { out, card: out.some(([url]) => url === card) };
        }"""
    )
    assert len(found["out"]) == 9 and found["card"]
    for name, stated, real in found["out"]:
        assert real[0] > 0 and stated in (None, real), name
    # The page behind the QR code has a button that copies its link, so that link shows a picture too.
    small = page.evaluate(
        """async () => {
          const d = new DOMParser().parseFromString(await (await fetch('ar/index.html')).text(), 'text/html'), of = (n) => d.querySelector(`meta[property="og:${n}"]`)?.content;
          return [of('title'), of('description'), of('image'), Number(of('image:width')), Number(of('image:height'))];
        }"""
    )
    assert small[0] and small[1] and small[2:] == [found["out"][0][0], *found["out"][0][1]]
    # The logo has no background, and neither has the icon in the tab. An iPhone's home screen needs one.
    seen = page.evaluate(
        """() => Promise.all(['favicon.ico', 'favicon.svg', 'brand/icon-192.png', 'brand/icon-512.png', 'apple-touch-icon.png'].map(async (src) => {
          const image = new Image(); image.src = src; await image.decode();
          const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'); x.drawImage(image, 0, 0, 64, 64);
          const d = x.getImageData(0, 0, 64, 64).data, see = (i) => d[i * 4 + 3]; let none = 0; for (let i = 0; i < 4096; i++) none += see(i) === 0;
          return [src, none / 4096];
        }))"""
    )
    for name, clear in seen:
        assert clear == 0 if "apple" in name else clear > 0.5, (name, clear)


# --- The vibration ---

ACTS = "motor swing map axes piezo record".split()
MOVED = """() => {
  const A = window.__AMH5__, V = A.THREE.Vector3, { rig, phone } = A, half = [rig.phone.width_mm / 2, rig.phone.length_mm / 2];
  A.scene.updateMatrixWorld(true);
  const home = phone.parent.position.clone(), own = phone.matrixWorld.clone(), back = A.world.matrixWorld.clone().invert().multiply(own);
  // Where places of the phone, given in Apple's frame, are now, measured from the middle of the cradle: X from the camera's side, Y towards the port.
  const at = ([x, y]) => { const p = new V(half[0] - x, 0, y - half[1]).applyMatrix4(back); return [-p.x - (x - half[0]), p.z - (y - half[1])]; };
  const m = rig.placement.mems, [sx, sy] = rig.vibration.still_point_mm;
  return { mems: at([(m.x_min_mm + m.x_max_mm) / 2, (m.y_min_mm + m.y_max_mm) / 2]), still: at([sx, sy]), bottom: at([half[0], 2 * half[1]]), middle: at(half), home: home.toArray() };
}"""


@pytest.mark.still
def test_the_phone_swings_as_it_was_calculated(page) -> None:
    """Without motion the page shows the widest point of the swing, so it can be measured."""
    still = page.evaluate(MOVED)
    assert still["mems"] == pytest.approx([0, 0], abs=1e-6)
    press(page, "#tool-vibration")
    press(page, "#act-next")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.act") == "swing"
    seen, data = page.evaluate(MOVED), vibration_data()
    drawn = page.evaluate("window.__AMH5__.vibration.SWING")
    assert seen["mems"][0] == pytest.approx(drawn, rel=0.01)
    assert seen["still"] == pytest.approx([0, 0], abs=0.03)
    for place in ("bottom", "mems"):
        assert seen[place][0] / seen["middle"][0] == pytest.approx(
            data["compared"][place], rel=0.02
        )
    # It never reaches the wall of the cradle, and its sensors stay clear.
    assert max(abs(v) for v in seen["bottom"]) < CRADLE.wall_gap_mm
    # What the visitor reads is what is drawn.
    text = page.locator("#act-scale").inner_text()
    larger = drawn / (data["mm_per_g"] * 1.5)
    assert f"{round(larger / 10) * 10}× larger" in text and "not measured" in text
    press(page, "#panel-vibration [data-close-panel]")
    settle(page)
    assert page.evaluate(MOVED)["mems"] == pytest.approx([0, 0], abs=1e-6)


@pytest.mark.still
@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_see_it_work_goes_through_six_places_and_leaves_no_trace(page, rig) -> None:
    use_rig(page, rig)
    before = page.evaluate("JSON.stringify({ ...window.__AMH5__.state, focus: null })")
    pose = page.evaluate(POSE)
    page.click("#tool-vibration")
    settle(page)
    for i, name in enumerate(ACTS, start=1):
        assert page.evaluate("window.__AMH5__.state.act") == name
        assert page.locator("#act-count").inner_text() == f"{i}/6"
        assert page.locator("#view-name").inner_text() == page.locator("#act-name").inner_text()
        assert len(page.locator("#act-line").inner_text().split()) <= 14
        assert 1 <= page.locator("#act-facts li").count() <= 3
        shown = page.evaluate(
            "() => { const s = window.__AMH5__.state; return [s.motorOpen, s.motionMap, s.slowMotion]; }"
        )
        assert shown == [name == "motor", name == "map", name != "record"]
        assert page.locator("#map-legend").is_visible() == (name == "map")
        page.click("#act-next")
        settle(page)
    assert page.evaluate("window.__AMH5__.state.act") == "motor"  # round again
    page.keyboard.press("Escape")
    settle(page)
    assert page.locator("#panel-vibration").is_hidden()
    assert page.evaluate("JSON.stringify({ ...window.__AMH5__.state, focus: null })") == before
    assert page.evaluate(POSE) == pytest.approx(pose, abs=1e-3)


def test_slow_motion_moves_until_it_is_switched_off(page) -> None:
    press(page, "#tool-vibration")
    press(page, "[data-view=overview]")  # another view ends the place
    page.wait_for_timeout(200)
    assert page.evaluate("window.__AMH5__.state.act") is None
    settle(page)
    press(page, "[data-toggle=slowMotion]")
    seen = []
    for _ in range(14):
        page.wait_for_timeout(120)
        seen.append(page.evaluate(MOVED)["mems"][0])
    assert max(seen) > 1 and min(seen) < -1  # to both sides
    press(page, "[data-toggle=slowMotion]")
    settle(page)
    assert page.evaluate(MOVED)["mems"] == pytest.approx([0, 0], abs=1e-6)


@pytest.mark.still
def test_the_three_rigs_are_compared_on_a_stage_of_their_own(page) -> None:
    before = page.evaluate(IN_SCENE)
    press(page, "#tool-vibration")
    press(page, "[data-vib=three]")
    settle(page)
    seen = page.evaluate("window.__AMH5__.comparing()")
    assert [one["kind"] for one in seen] == ["cradle", "foam", "desk"]
    assert all(one["copies"] > 40 for one in seen)
    ways = [math.hypot(one["moved"]["x"], one["moved"]["z"]) for one in seen]
    turns = [one["turned"] for one in seen]
    assert ways[0] == pytest.approx(ways[1], rel=0.02)
    assert turns[0] == pytest.approx(turns[1], rel=0.02)
    assert turns[0] > 0.02 > turns[2]  # on the desk it only slides and rattles
    facts = page.locator("#act-facts li").all_inner_texts()
    assert len(facts) == 3 and "%" in facts[0] and "%" in facts[1] and "rattles" in facts[2]
    assert not page.evaluate("window.__AMH5__.world.visible")
    assert "compare=1" in page.url
    reload(page)
    assert page.evaluate("window.__AMH5__.state.compare")
    press(page, "#show-rig")
    settle(page)
    assert page.evaluate("window.__AMH5__.world.visible") and page.evaluate(IN_SCENE) == before


@pytest.mark.still
def test_a_link_opens_a_place_of_the_vibration(page) -> None:
    page.goto(f"{page.url.split('?')[0]}?debug=1&act=map")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    assert page.evaluate("[window.__AMH5__.state.act, window.__AMH5__.state.motionMap]") == [
        "map",
        True,
    ]
    # The colours say what the calculation says: nothing at the still point, one at the accelerometer.
    dark, light = page.evaluate(
        """async () => {
          const { motionMaps } = await import('./js/vibration.js'), { rig } = window.__AMH5__, c = motionMaps[1].mesh.material.map.image, g = c.getContext('2d');
          const light = (x, y) => { const p = g.getImageData(x / rig.phone.width_mm * c.width, y / rig.phone.length_mm * c.height, 1, 1).data; return p[0] + p[1] + p[2]; };
          const [x, y] = rig.vibration.still_point_mm;
          return [light(x + 4, y + 3), light(x + 4, rig.phone.length_mm - 3)];
        }"""
    )
    assert dark < 200 < 500 < light
    press(page, "[data-build=umc404hd]")  # it goes on with another build
    settle(page)
    page.evaluate("window.__AMH5__.select('mems')")  # a part ends it
    assert page.evaluate("window.__AMH5__.state.act") is None


# --- My build ---


def mine_shows(page) -> dict:
    """The four counts and what comes next."""
    counts = page.locator("[data-mine] span").all_inner_texts()
    return dict(zip("buy measure print build".split(), counts, strict=True)) | {
        "next": page.locator("#mine-next").inner_text()
    }


@pytest.mark.still
@pytest.mark.parametrize("build", BUILD_KEYS)
def test_my_build_lists_what_this_build_needs(page, build) -> None:
    use_build(page, build)
    page.click("#open-mine")
    name = next(n for n in BUILDS if n.value == build)
    rows = page.evaluate(
        "[...document.querySelectorAll('[data-item]')].map((r) => [r.dataset.item, r.querySelector('.amount').textContent])"
    )
    listed = {i.key: needs(i, name) for i in ITEMS if needs(i, name)}
    assert [key for key, _ in rows] == [
        i.key for g in GROUPS for i in ITEMS if i.group == g and i.key in listed
    ]
    for key, amount in rows:
        if amount[0].isdigit() and " " not in amount:
            assert int(amount) == listed[key], key
    page.click("[data-mine=measure]")
    keys = page.evaluate(
        "[...document.querySelectorAll('[data-measure]')].map((r) => r.dataset.measure)"
    )
    assert keys == [
        m.key
        for m in MEASURES
        if (not m.builds or build in m.builds) and m.board in ("", DEFAULT_ESP32_BOARD.value)
    ]
    # A part leads to its place in the rig.
    page.click("[data-mine=buy]")
    page.locator("[data-item=adxl345] button").click()
    assert page.locator("#mine").is_hidden()
    assert page.evaluate("window.__AMH5__.state.selected") == "mems"


@pytest.mark.still
def test_sizes_are_judged_at_once(page) -> None:
    page.click("#open-mine")
    page.click("[data-mine=measure]")
    judge = page.evaluate_handle("import('./js/my-build.js')")
    judged = []
    for m in MEASURES:
        for size in m.sizes:
            limits = {"assumed": size.assumed, "low": size.low, "high": size.high}
            judged.append((limits, size.assumed, ("ok", "")))
            if size.high is not None:
                judged += [(limits, size.high, ("ok",)), (limits, size.high + 0.02, ("bad",))]
            if size.low is not None:
                judged += [(limits, size.low, ("ok",)), (limits, size.low - 0.02, ("bad",))]
    kinds = judge.evaluate(
        "(m, all) => all.map(([size, v]) => m.verdictOf(size, v).kind)", [row[:2] for row in judged]
    )
    assert len(judged) > 60
    for (limits, value, wanted), kind in zip(judged, kinds, strict=True):
        assert kind in wanted, (limits, value, kind)
    # Inches or centimetres by mistake.
    assert (
        judge.evaluate("(m) => m.verdictOf({ assumed: 57.15, low: 56, high: 58 }, 5.7).kind")
        == "odd"
    )
    row = page.locator("[data-measure=hub_breadboard]")
    for i, value in enumerate(("48.2", "35.1", "8.6")):
        row.locator("input").nth(i).fill(value)
    assert row.locator(".result").inner_text() == "The hub tray must change"
    assert row.locator(".verdict").first.inner_text() == "0.50 mm too large"
    row.locator("input").first.fill("47.1")
    assert row.locator(".result").inner_text() == "Fits the hub tray"
    assert mine_shows(page)["measure"].startswith("1/")
    text = judge.evaluate("(m) => m.sizesAsText()")
    assert (
        "hub_breadboard: length 47.1 (assumed 47), width 35.1 (assumed 35), height 8.6 (assumed 8.5). Fits the hub tray"
        in text
    )


@pytest.mark.still
def test_ticks_and_sizes_stay_and_travel_in_a_link(browser, page_url, page) -> None:
    page.click("#open-mine")
    first = mine_shows(page)
    assert first["buy"].startswith("4/") and "ESP32" in first["next"]
    page.locator("#have-esp32").check()
    page.click("[data-mine=measure]")
    page.locator("[data-measure=piezo] input").first.fill("26.9")
    page.locator("[data-measure=piezo] input").nth(1).fill("0.55")
    page.evaluate(
        "import('./js/rail.js').then((r) => { r.printsDone.put('hub_tray', true); r.stepsDone.put('umc202hd/feet', true); })"
    )
    page.reload()
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    page.click("#open-mine")
    now = mine_shows(page)
    assert (now["buy"][:2], now["measure"][:2], now["print"][:2], now["build"][:2]) == (
        "5/",
        "1/",
        "1/",
        "1/",
    )
    link = page.evaluate("import('./js/my-build.js').then((m) => m.linkOfMine())")
    assert (
        "#mine=" in link and "mine" not in link.split("#")[0]
    )  # nothing of it is sent to the server
    # Another device: it asks first, and then has the same.
    other = browser.new_context(viewport={"width": 390, "height": 844})
    there = other.new_page()
    errors = []
    there.on("pageerror", lambda e: errors.append(str(e)))
    there.goto(link)
    there.wait_for_function("getComputedStyle(boot).display === 'none'")
    assert there.locator("#mine-asks").is_visible() and "#" not in there.url
    there.click("#mine-take")
    assert mine_shows(there) == now
    # A link that somebody has spoilt changes nothing.
    broken = (
        "eyJib3VnaHQiOnsiX19wcm90b19fIjp0cnVlLCJ4IjoxfSwic2l6ZXMiOnsicGllem8iOlsiPGI-IiwtNV19fQ"
    )
    for bad in ("%%%", "AAAA", broken):
        there.goto("about:blank")
        there.goto(f"{page_url.split('?')[0]}#mine={bad}")
        there.wait_for_function("getComputedStyle(boot).display === 'none'")
        if there.locator("#mine-asks").is_visible():
            there.locator("#mine-asks form button").first.click()
        there.click("#menu-main-button")
        there.click("#menu-main [data-open=mine]")
        assert mine_shows(there) == now, bad
    assert errors == []
    other.close()


@pytest.mark.still
def test_my_build_leads_on_through_every_stage(page) -> None:
    page.evaluate(
        """async () => {
          const { shopping } = await import('./js/data.js'), bought = Object.fromEntries(shopping.items.map((i) => [i.key, true]));
          localStorage.setItem('amh5.mine', JSON.stringify({ bought, sizes: Object.fromEntries(shopping.measures.map((m) => [m.key, m.sizes.map((s) => s.assumed)])) }));
        }"""
    )
    page.reload()
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    page.click("#open-mine")
    assert mine_shows(page)["next"] == "Next, print: Phone cradle"
    page.click("#mine-next")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.printFocus") == "cradle_shell"
    page.evaluate(
        "import('./js/rail.js').then((r) => Object.keys(window.__AMH5__.rig.prints).forEach((p) => r.printsDone.put(p, true)))"
    )
    page.click("#open-mine")
    assert mine_shows(page)["next"] == "Next, build: What you will build"
    page.click("#mine-next")
    settle(page)
    assert page.evaluate("window.__AMH5__.state.step") == "meet"
    page.click("#guide-mine")  # and the tour leads back
    assert page.locator("[data-mine=buy]").get_attribute("aria-pressed") == "true"
    page.keyboard.press("Escape")
    page.evaluate(
        "import('./js/build-tour.js').then(async (t) => { const r = await import('./js/rail.js'); t.stepsOf(window.__AMH5__.state).forEach((s) => r.stepsDone.put(`umc202hd/${s.id}`, true)); })"
    )
    page.click("#open-mine")
    done = mine_shows(page)
    assert done["build"] == "83/83" and "sign the bench checks" in done["next"]
    assert page.locator(
        "#mine-next"
    ).is_disabled()  # the approval is a signature on paper, not a button


@pytest.mark.still
@pytest.mark.parametrize("size", [(390, 844), (820, 1100), (1366, 768)])
def test_my_build_fits_the_screen(page, size) -> None:
    page.set_viewport_size({"width": size[0], "height": size[1]})
    press(page, "#open-mine")
    for tab in ("buy", "measure"):
        page.click(f"[data-mine={tab}]")
        bad = page.evaluate(
            """() => {
              const box = document.getElementById('mine').getBoundingClientRect(), least = matchMedia('(pointer: coarse), (max-width: 899px)').matches ? 40 : 30, out = [];
              if (box.left < 0 || box.right > innerWidth || box.bottom > innerHeight) out.push('window');
              const body = document.getElementById('mine-body');
              if (body.scrollWidth > body.clientWidth) out.push('too wide');
              document.querySelectorAll('#mine button').forEach((b) => { const r = b.getBoundingClientRect(); if (r.width && r.height < least) out.push(b.textContent); });
              return out;
            }"""
        )
        assert bad == [], (size, tab)


# --- On your desk ---


IPHONE = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko)"
#: Safari on an iPhone says that it can show such files. Chrome, Firefox and Edge there say no.
SAYS_AR = "const own = DOMTokenList.prototype.supports; DOMTokenList.prototype.supports = function (t) { return t === 'ar' || own.call(this, t); };"


@pytest.mark.still
def test_a_computer_shows_a_code(page) -> None:
    use_build(page, "umc404hd")
    page.click("#menu-more-button")
    page.click("#open-ar")
    assert page.locator("#ar-code").is_visible()
    assert page.locator("#ar-code").get_attribute("src") == "ar/umc404hd.svg"


@pytest.mark.still
@pytest.mark.parametrize("browser_says_ar", [True, False])
def test_an_iphone_never_gets_a_code(page, browser_says_ar) -> None:
    """The code once led to a page that showed the phone the same code again."""
    use_build(page, "umc404hd")
    phone = SAYS_AR if browser_says_ar else f"Object.defineProperty(navigator, 'userAgent', {{ value: '{IPHONE}' }});"  # fmt: skip
    page.evaluate(f"() => {{ {phone} }}")
    page.add_init_script(phone)  # the page that it goes to has to see an iPhone too
    page.click("#menu-more-button")
    page.click("#open-ar")
    page.wait_for_url("**/ar/?build=umc404hd")
    assert page.locator("#open").get_attribute("href") == "umc404hd.usdz#allowsContentScaling=0"


@pytest.mark.parametrize("build", [*BUILD_KEYS, "nonsense"])
@pytest.mark.parametrize("device", ["safari", "other", "computer"])
def test_the_page_behind_the_code(browser, page_url, build, device) -> None:
    context = browser.new_context(
        viewport={"width": 428, "height": 746},
        **({} if device == "computer" else {"user_agent": IPHONE}),
    )
    if device == "safari":
        context.add_init_script(SAYS_AR)
    page, errors = context.new_page(), []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(f"{page_url.split('index.html')[0]}ar/?build={build}")
    page.wait_for_function("document.getElementById('check').textContent.includes('68 × 46 mm')")
    key = build if build in BUILD_KEYS else "umc202hd"
    link = page.locator("#open")
    if device == "computer":
        assert link.get_attribute("href") is None and not page.locator("#safari").is_visible()
    else:
        # Safari opens the camera view only from rel="ar" with a picture as its one child.
        assert link.get_attribute("rel") == "ar"
        assert link.get_attribute("href") == f"{key}.usdz#allowsContentScaling=0"
        assert link.evaluate("a => a.children.length === 1 && a.firstElementChild.tagName") == "IMG"
        above = page.locator("#safari").bounding_box()["y"] < link.bounding_box()["y"]
        assert above == (device == "other")  # a browser that may fail says so first
        reply = page.request.get(f"{page_url.split('index.html')[0]}ar/{key}.usdz")
        assert reply.ok and reply.body()[:2] == b"PK"
    assert page.locator("#picture").evaluate("i => i.decode().then(() => i.naturalWidth)") == 900
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not [url for url in asked if "three" in url]  # no 3D, so it opens at once
    assert errors == []
    context.close()


@pytest.mark.still
@pytest.mark.parametrize("build", BUILD_KEYS)
def test_the_files_for_the_iphone_match_the_page(page, build) -> None:
    """If this fails after a change of a shape or a place: run scripts/export_ar.py."""
    folder = PROJECT_ROOT / "docs" / "ar"
    made = json.loads((folder / "index.json").read_text(encoding="utf-8"))[build]
    assert made["triangles"] <= 100_000
    assert (folder / f"{build}.usdz").stat().st_size < 6_000_000
    page.goto(f"{page.url.split('?')[0]}?debug=1&labels=off&arrows=0&hub=soldered&build={build}")
    page.wait_for_function("window.__AMH5__ && getComputedStyle(boot).display === 'none'")
    settle(page)
    seen = page.evaluate(
        """() => {
          const A = window.__AMH5__, out = {}, back = A.world.matrixWorld.clone().invert(), box = new A.THREE.Box3(), at = new A.THREE.Matrix4();
          const shown = (o) => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
          A.interactables.forEach((o) => {
            if (!shown(o) || o.userData.net || o.isInstancedMesh || o.geometry.type === 'TubeGeometry') return;
            o.geometry.computeBoundingBox(); box.copy(o.geometry.boundingBox).applyMatrix4(at.multiplyMatrices(back, o.matrixWorld));
            (out[o.userData.compId] ??= new A.THREE.Box3()).union(box);
          });
          return Object.fromEntries(Object.entries(out).map(([k, b]) => [k, [...b.min.toArray(), ...b.max.toArray()]]));
        }"""
    )
    checked = 0
    for part, box in made["parts"].items():
        if part in seen and part in {p.part for p in PRINTS.values()} | {
            "phone",
            "umc202hd",
            "umc404hd",
            "uca222",
            "esp32",
            "pod_board",
        }:
            assert box == pytest.approx(seen[part], abs=0.7), part
            checked += 1
    assert checked >= 10
