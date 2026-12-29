"""Browser checks of the 3D workbench visualiser (Phase 1 behaviour)."""

from __future__ import annotations

import pytest

from amh5.config import DEVICE, ESP32_PINS, MEMS_PRESETS, PHONE, SensorModel
from amh5.geometry import to_scene

pytestmark = pytest.mark.e2e

# Largest gap, in millimetres, between each wire's drawn ends and the points it joins.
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
  const spi = A.wires.filter((w) => w.compId.startsWith('wire_'));
  const gaps = spi.flatMap((w, i) => [
    ringCentre(w.mesh, false).distanceTo(A.scene.getObjectByName(`mems_pin_${i}`).getWorldPosition(new V())),
    ringCentre(w.mesh, true).distanceTo(A.espPinWorld[i]),
  ]);
  const [red, black] = A.wires.filter((w) => w.compId === 'piezo');
  gaps.push(ringCentre(red.mesh, false).distanceTo(A.piezoGroup.localToWorld(A.piezoRedLocal.clone())));
  gaps.push(ringCentre(black.mesh, false).distanceTo(A.piezoGroup.localToWorld(A.piezoBlackLocal.clone())));
  return { count: gaps.length, worst: Math.max(...gaps) / A.MM };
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
    foam, cloth = page.evaluate(BOX_Y, "foam1"), page.evaluate(BOX_Y, "cloth")
    frame = page.evaluate(BOX_Y, "frame")
    assert foam[0] == pytest.approx(0, abs=0.5)
    assert cloth[0] == pytest.approx(foam[1], abs=0.5)
    assert frame[0] == pytest.approx(cloth[1], abs=0.5)


def test_explode_keeps_foam_on_the_desk_and_separates_upwards(page) -> None:
    set_explode(page, 100)
    foam, cloth = page.evaluate(BOX_Y, "foam1"), page.evaluate(BOX_Y, "cloth")
    frame, sensors = page.evaluate(BOX_Y, "frame"), page.evaluate(BOX_Y, "memsGroup")
    assert foam[0] == pytest.approx(0, abs=0.5)
    assert foam[1] < cloth[0] < cloth[1] < frame[0] < frame[1] < sensors[0]


def test_desk_rig_only_removes_the_foam(page) -> None:
    page.click("#btn-foam")
    page.wait_for_timeout(100)
    assert page.evaluate("window.__AMH5__.foam1.parent.visible") is False
    assert page.evaluate(BOX_Y, "sensorsGroup")[0] > 0
    assert page.evaluate(BOX_Y, "frame")[0] == pytest.approx(0, abs=0.5)


def test_wires_stay_attached_through_explode_and_rig_changes(page) -> None:
    def check(label: str) -> None:
        page.wait_for_timeout(60)
        gaps = page.evaluate(WIRE_GAPS)
        assert gaps["count"] == 14
        assert gaps["worst"] < 0.5, label

    for percent in (0, 50, 100):
        set_explode(page, percent)
        check(f"foam, explode {percent}%")
    page.click("#btn-foam")
    check("desk, switched while exploded")
    for percent in (50, 0):
        set_explode(page, percent)
        check(f"desk, explode {percent}%")
    page.click("#btn-foam")
    check("foam again")


def test_camera_and_taptic_engine_are_on_the_correct_sides(page) -> None:
    # Canonical phone frame: +X is the left edge when viewing the rear, +Z the bottom.
    pos = page.evaluate(
        "() => { const A = window.__AMH5__; return [A.camBump, A.lraMesh].map((m) => m.position.toArray().map((v) => v / A.MM)); }"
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
    page.click("#btn-foam")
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
          const v = A.scene.getObjectByName('mems_pin_0') && A.interactables
            .find((o) => o.userData.compId === 'soundcard').getWorldPosition(new A.THREE.Vector3()).project(A.camera);
          return [(v.x * 0.5 + 0.5) * innerWidth, (-v.y * 0.5 + 0.5) * innerHeight];
        }"""
    )
    page.touchscreen.tap(x, y)
    assert "Sound Card" in page.locator("#insp-name").text_content()


def test_simulator_controls_state_their_real_status(page) -> None:
    assert page.locator("#btn-typing").is_disabled()
    assert "cradle" in page.locator("#typing-note").inner_text()
    assert page.locator("#btn-click").get_attribute("class").split() == ["btn"]
    assert page.locator("#btn-mode2").count() == 0
    assert "simulated" in page.locator("#sim-panel").inner_text().lower()


def test_late_script_error_does_not_cover_the_scene(page) -> None:
    page.evaluate("setTimeout(() => { throw new Error('unrelated'); }, 0)")
    page.wait_for_timeout(100)
    assert page.evaluate("getComputedStyle(boot).display") == "none"
    assert page.amh5_errors == ["unrelated"]
    page.amh5_errors.clear()


def test_phone_is_modelled_at_its_configured_size(page) -> None:
    size = page.evaluate(
        """() => {
          const { THREE, frame, MM } = window.__AMH5__;
          frame.geometry.computeBoundingBox();
          return frame.geometry.boundingBox.getSize(new THREE.Vector3()).toArray().map((v) => v / MM);
        }"""
    )
    assert size == pytest.approx([PHONE.width_mm, PHONE.depth_mm, PHONE.length_mm], abs=0.2)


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
