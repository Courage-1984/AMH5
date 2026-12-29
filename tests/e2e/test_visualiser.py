"""Browser checks of the 3D workbench visualiser."""

from __future__ import annotations

import pytest

from amh5.config import (
    CRADLE,
    DEFAULT_MEMS,
    DEVICE,
    ESP32_PINS,
    MEMS_PRESETS,
    NETLIST,
    PARTS,
    PHONE,
    PLACEMENT_A,
    SIMULATION,
    SensorModel,
)
from amh5.geometry import to_scene

pytestmark = pytest.mark.e2e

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
  const gaps = shown.flatMap((w) => [[false, w.from], [true, w.to]].map(([last, end]) =>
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
  const solids = A.interactables.filter((o) => shown(o) && !own.has(o) && !o.isInstancedMesh && o.parent.type !== 'ArrowHelper'
    && !flat.includes(o.geometry.type)).map((o) => {
    o.geometry.computeBoundingBox();
    return { part: o.userData.compId, box: o.geometry.boundingBox, inverse: o.matrixWorld.clone().invert() };
  });
  const tested = { wires: wires.length, solids: solids.length };
  wires.forEach((w, i) => {
    paths[i].forEach(({ p, end }) => {
      if (p.y - w.radius < -0.01) bad.push(`${w.net.name} below the desk`);
      if (end < 3) return;
      solids.forEach((s) => {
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


def set_explode(page, percent: int) -> None:
    """Move the Explode slider and wait for the animation to settle."""
    page.locator("#explode-slider").fill(str(percent))
    page.wait_for_function(f"Math.abs(window.__AMH5__.explode - {percent / 100}) < 0.002")


def use_rig(page, rig: str) -> None:
    """Switch rig and let the wires settle."""
    page.click(f"#btn-{rig}")
    page.wait_for_timeout(120)


def show_path_c(page, on: bool) -> None:
    page.evaluate(f"window.__AMH5__.state.pathCVisible = {str(on).lower()}")
    page.wait_for_timeout(80)


def canvas_shot(page) -> bytes:
    """The 3D view with every overlay hidden, so only the scene is compared."""
    page.add_style_tag(content="body > :not(#canvas-container) { display: none !important; }")
    page.wait_for_timeout(100)
    return page.locator("canvas").first.screenshot()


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


@pytest.mark.parametrize("path_c", [False, True])
def test_wires_stay_attached_through_explode_and_rig_changes(page, path_c) -> None:
    show_path_c(page, path_c)

    def check(label: str) -> None:
        page.wait_for_timeout(60)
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


@pytest.mark.parametrize("rig", ["cradle", "foam", "desk"])
def test_wires_clear_every_part_and_each_other(page, rig) -> None:
    use_rig(page, rig)
    for path_c in (False, True):
        show_path_c(page, path_c)
        result = page.evaluate(WIRE_COLLISIONS)
        assert result["tested"]["wires"] >= 14 and result["tested"]["solids"] > 60
        assert result["bad"] == [], f"path {'C' if path_c else 'B'}"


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
    expected = [[n.name, a, b] for n in NETLIST for a, b in zip(n.ends, n.ends[1:], strict=False)]
    assert drawn == expected


@pytest.mark.parametrize("rig", ["cradle", "foam"])
def test_header_wires_land_on_the_right_physical_pin(page, rig) -> None:
    # Pin 1 is nearest the antenna; the USB sockets are at the other end of the board.
    use_rig(page, rig)
    points = page.evaluate(
        """() => { const A = window.__AMH5__, at = (n) => A.pinPosition(n).toArray();
          return { ...Object.fromEntries(Object.keys(A.pins).filter((n) => n.startsWith('esp32.')).map((n) => [n, at(n)])) }; }"""
    )
    usb = points.pop("esp32.USB")
    first = points["esp32.J1-1"]
    side = 1 if usb[2] > first[2] else -1
    for name, (x, _, z) in points.items():
        header, number = name.removeprefix("esp32.").split("-")
        assert z == pytest.approx(first[2] + side * (int(number) - 1) * 2.54, abs=0.05), name
        assert (abs(x - first[0]) < 0.05) == (header == "J1"), name
    if rig == "foam":  # in the free breadboard column, on the 2.54 mm grid
        board = page.evaluate("window.__AMH5__.bench.breadboard.position.toArray()")
        for x, y, z in points.values():
            assert abs(x - board[0]) == pytest.approx(13.97, abs=0.05)
            assert y == pytest.approx(PARTS["breadboard"].size_mm[2], abs=0.05)
            row = (z - board[2]) / 2.54
            assert row == pytest.approx(round(row), abs=0.02)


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


def test_clearance_check_reports_a_sensor_that_is_too_low(page) -> None:
    page.evaluate("window.__AMH5__.sensorsGroup.children[0].position.y -= 8")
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


def test_xray_and_path_filters_visibly_change_the_scene(page) -> None:
    page.click("[data-cam=device]")
    page.wait_for_timeout(900)
    normal = canvas_shot(page)
    noise = changed_fraction(page, normal, canvas_shot(page))
    page.locator("#btn-xray").dispatch_event("click")
    page.wait_for_timeout(150)
    xray = canvas_shot(page)
    page.locator("#btn-xray").dispatch_event("click")
    page.locator("[data-path=B]").dispatch_event("click")
    page.wait_for_timeout(150)
    path_b = canvas_shot(page)
    assert changed_fraction(page, normal, xray) > max(0.01, 5 * noise)
    assert changed_fraction(page, normal, path_b) > max(0.01, 5 * noise)


def test_visual_state_survives_any_toggle_order(page) -> None:
    rear = "() => window.__AMH5__.rearGlass.material.opacity"
    page.click("#btn-xray")
    page.click("[data-path=A]")
    assert page.evaluate(rear) == pytest.approx(0.3)  # filter no longer cancels X-Ray
    use_rig(page, "foam")
    assert page.evaluate(OPACITY, "soundcard") == pytest.approx(0.2)
    page.click("#btn-xray")
    assert page.evaluate(rear) == 1
    page.click("[data-path=all]")
    opacities = page.evaluate(
        """() => window.__AMH5__.interactables.flatMap((m) => [m.material].flat())
              .filter((m) => m.opacity !== m.userData.baseOpacity).length"""
    )
    assert opacities == 0


def test_path_membership_covers_shared_parts(page) -> None:
    page.click("[data-path=C]")
    for part in ("esp32", "piezo", "breadboard", "pathc_circuit"):
        assert page.evaluate(OPACITY, part) == 1, part
    assert page.evaluate(OPACITY, "wire_sck") == pytest.approx(0.2)
    page.click("[data-path=B]")
    assert page.evaluate(OPACITY, "breadboard") == pytest.approx(0.2)
    # The MEMS and piezo putty used to share one material.
    putty = page.evaluate(
        """() => ['memsGroup', 'piezoGroup'].map((g) => [...new Set(window.__AMH5__[g].children
              .filter((c) => c.isMesh).map((c) => c.material.opacity))])"""
    )
    assert putty == [[pytest.approx(0.2)], [1]]


def test_shortcuts_work_after_using_the_slider(page) -> None:
    set_explode(page, 30)
    page.locator("#explode-slider").focus()
    page.keyboard.press("2")
    assert "active" in page.locator("[data-cam=pathA]").get_attribute("class").split()


def test_space_presses_a_focused_button_and_otherwise_fires_a_click(page) -> None:
    page.locator("#btn-xray").focus()
    page.keyboard.press("Space")
    assert "active-yellow" in page.locator("#btn-xray").get_attribute("class")
    assert page.locator("#piezo-readout").inner_text() == "Idle"
    page.evaluate("document.activeElement.blur()")
    page.keyboard.press("Space")
    assert "Taptic click" in page.locator("#piezo-readout").inner_text()
    page.wait_for_function("document.getElementById('piezo-readout').textContent === 'Idle'")


def test_touch_selects_the_part_under_the_finger(touch_page) -> None:
    page = touch_page
    page.add_style_tag(content=".hud-panel, #callout-layer { display: none !important; }")
    x, y = page.evaluate(
        """() => {
          const A = window.__AMH5__;
          const v = A.interactables
            .find((o) => o.userData.compId === 'soundcard').getWorldPosition(new A.THREE.Vector3()).project(A.camera);
          return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight];
        }"""
    )
    page.touchscreen.tap(x, y)
    assert "Sound Card" in page.locator("#insp-name").text_content()


def test_simulator_controls_state_their_real_status(page) -> None:
    assert page.locator("#btn-typing").is_enabled()
    use_rig(page, "foam")
    assert page.locator("#btn-typing").is_disabled()
    assert "cradle" in page.locator("#typing-note").inner_text()
    assert page.locator("#btn-section").is_disabled()
    assert page.locator("#btn-click").get_attribute("class").split() == ["btn"]
    assert page.locator("#btn-mode2").count() == 0
    assert "simulated" in page.locator("#sim-panel").inner_text().lower()


def test_cradle_views_visibly_change_the_scene(page) -> None:
    page.click("[data-cam=device]")
    page.wait_for_timeout(900)
    normal = canvas_shot(page)
    for button in ("section", "keepouts", "shell"):
        page.locator(f"#btn-{button}").dispatch_event("click")
        page.wait_for_timeout(150)
        assert changed_fraction(page, normal, canvas_shot(page)) > 0.01, button
        for _ in range(2 if button == "shell" else 1):
            page.locator(f"#btn-{button}").dispatch_event("click")
        page.wait_for_timeout(150)
        assert changed_fraction(page, normal, canvas_shot(page)) < 0.005, f"{button} restored"


def test_path_b_and_path_c_are_never_connected_together(page) -> None:
    connected = """() => { const s = window.__AMH5__.wires.filter((w) => w.mesh.visible && w.from.startsWith('piezo.'));
      return [...new Set(s.map((w) => w.net.path))]; }"""
    assert page.evaluate(connected) == ["B"]
    page.click("[data-path=C]")
    page.wait_for_timeout(80)
    assert page.evaluate(connected) == ["C"]
    page.click("[data-path=B]")
    page.wait_for_timeout(80)
    assert page.evaluate(connected) == ["B"]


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
    assert [size["mems"][0], size["mems"][2]] == pytest.approx([board[1], board[0]], abs=0.2)
    assert [size["piezo"][0], size["piezo"][2]] == pytest.approx(piezo[:2], abs=0.2)
    assert size["esp"] == pytest.approx([esp[1], esp[2], esp[0]], abs=0.2)
    assert size["breadboard"] == pytest.approx([bb[1], bb[2], bb[0]], abs=0.2)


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
          A.triggerPulse('typing');
          let low = Infinity, seen = 0;
          for (let i = 0; i < 40 && (i < 3 || A.recorder.event); i++) {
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


def test_inspector_numbers_come_from_config(page) -> None:
    def spec_of(part: str) -> str:
        page.locator(".callout-pin", has_text=part).first.dispatch_event("click")
        return page.locator("#insp-spec").text_content()

    phone = spec_of("iPhone")
    assert f"{DEVICE.length_mm} × {DEVICE.width_mm}" in phone and f"{DEVICE.mass_g:g} g" in phone
    lis = MEMS_PRESETS[SensorModel.LIS3DH]
    mems = spec_of("MEMS")
    assert f"±{lis.full_scale_g} g at {lis.sensitivity_mg_per_lsb:g} mg/LSB" in mems
    assert f"~{lis.bandwidth_hz:.0f} Hz" in mems
    assert f"SCK={ESP32_PINS.sck}" in spec_of("ESP32-S3 (")


@pytest.mark.parametrize("blocked", ["**/rig.json", "**/three.module.js", "**/js/ui.js"])
def test_missing_files_show_a_message_instead_of_spinning(browser, page_url, blocked) -> None:
    context = browser.new_context()
    page = context.new_page()
    page.route(blocked, lambda route: route.abort())
    page.goto(page_url)
    page.wait_for_selector("#boot.error", timeout=10_000)
    assert "load" in page.locator("#boot-msg").inner_text().lower()
    context.close()
