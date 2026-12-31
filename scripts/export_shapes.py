"""Read the shapes of the prints and the places of everything in the rig from the 3D page.

    uv run python scripts/export_shapes.py

Needs the ``e2e`` extra. Run it after changing a print, a route or where something stands, and then
``scripts/export_site_data.py``, which draws from the file that this one writes.
"""

from __future__ import annotations

import functools
import http.server
import json
import threading

from playwright.sync_api import sync_playwright

from amh5.config import PROJECT_ROOT
from amh5.drawings import SHAPES_PATH
from amh5.geometry import write_site_data

#: Runs in the page. Millimetres, rounded to a hundredth.
READ = """async () => {
  const A = window.__AMH5__, T = A.THREE, r = (v) => Math.round(v * 100) / 100 + 0, all = (list) => list.map(r);
  const { hatchButtons } = await import('./js/cradle.js'), { espTrays, pod } = await import('./js/prints.js');
  const { PARENT } = await import('./js/state.js');
  const shown = (o) => { for (; o; o = o.parent) if (!o.visible) return false; return true; };
  const rest = () => new Promise((done) => { const wait = () => (A.idle ? done() : requestAnimationFrame(wait)); requestAnimationFrame(wait); });
  const blocksOf = (group, skip = []) => {
    const found = [];
    group.traverse((o) => {
      const s = o.userData.solid;
      if (!s || skip.some((g) => { let p = o; while (p && p !== g) p = p.parent; return p === g; })) return;
      const b = { y: all([s.y0, s.y1]), bottom: all(s.bottom), top: all(s.top) };
      if (s.holes?.length) b.holes = s.holes.map((h) => Object.fromEntries(Object.entries(h).map(([k, v]) => [k, r(v)])));
      if (s.round) b.round = all([s.round.x, s.round.z, s.round.radius]);
      found.push(b);
    });
    return found;
  };
  // What is stuck on underneath or inside: rubber feet, foam tape and the arm's foam foot.
  const stuckOn = (group) => {
    const found = {}, box = new T.Box3(), back = group.matrixWorld.clone().invert();
    group.traverse((o) => {
      const { compId } = o.userData;
      if (!o.isMesh || !['cradle_feet', 'module_foam', 'arm_foot', 'adapter_saddle'].includes(compId)) return;
      o.geometry.computeBoundingBox();
      box.copy(o.geometry.boundingBox).applyMatrix4(back.clone().multiply(o.matrixWorld));
      (found[compId] ??= []).push(all([box.min.x, box.max.x, box.min.y, box.max.y, box.min.z, box.max.z]));
    });
    return found;
  };
  const prints = {}, extras = {};
  A.world.updateMatrixWorld(true);
  const keyOf = Object.fromEntries(Object.entries(A.rig.prints).map(([key, p]) => [p.part, key]));
  A.printOf.forEach((part, group) => { if (part !== 'esp32_tray') prints[keyOf[part]] = blocksOf(group, part === 'cradle_shell' ? hatchButtons : []); extras[keyOf[part]] = stuckOn(group); });
  Object.entries(espTrays).forEach(([name, group]) => { prints[`esp32_tray:${name}`] = blocksOf(group); });
  // Where everything stands, for each build in the cradle and for the first build in the other two rigs.
  const place = async (rigName, build) => {
    document.querySelector(`[data-rig=${rigName}]`).click(); document.querySelector(`[data-build="${build}"]`).click();
    await rest();
    A.world.updateMatrixWorld(true);
    const boxes = {}, box = new T.Box3(), plugs = [], PLUGS = /^(phone_lead|sync_lead|jack_plugs|rca_plugs|usb_audio|usb_cable|trs_plug)$/;
    const flat = (b) => all([b.min.x, b.max.x, b.min.y, b.max.y, b.min.z, b.max.z].map((v) => v / A.MM));
    A.interactables.forEach((o) => {
      const { compId, net } = o.userData;
      if (net || !shown(o) || compId === 'desk' || /^(pod_lead|piezo_lead)$/.test(compId)) return;
      box.setFromObject(o);
      if (compId === 'cradle_feet') return;   // they belong to each print, see extras
      if (PLUGS.test(compId)) { plugs.push([compId, ...flat(box)]); return; }
      const root = PARENT[compId] ?? compId;
      (boxes[root] ??= new T.Box3()).union(box);
    });
    const cables = [];
    const add = (name, part, radius, curve, from, to) => {
      const pts = curve.pts.map((p) => all([p.x, p.y, p.z]));
      cables.push({ name, part, from, to, radius: r(radius), length: r(curve.len.at(-1)), points: radius > 0.8 || /^(hub\\.(inst|mic|shield)|pod\\.)/.test(from) ? thin(pts) : [] });
    };
    // Points that lie on the line between their neighbours are left out.
    const thin = (pts) => pts.filter((p, i) => {
      if (!i || i === pts.length - 1) return true;
      const [a, b] = [new T.Vector3(...pts[i - 1]), new T.Vector3(...pts[i + 1])], q = new T.Vector3(...p);
      return new T.Line3(a, b).closestPointToPoint(q, true, new T.Vector3()).distanceTo(q) > 0.02;
    });
    A.wires.filter((w) => shown(w.mesh) && w.radius > 0.3).forEach((w) => add(w.net.name, w.mesh.userData.compId, w.radius, w.curve, w.from, w.to));
    A.jackets().forEach((j) => add(j.part, j.part, j.radius, j.curve, '', ''));
    return { boxes: Object.fromEntries(Object.entries(boxes).map(([k, b]) => [k, flat(b)])), plugs, cables, pod: all(['x', 'z'].map((axis) => pod.position[axis])) };
  };
  const rigs = {};
  for (const build of Object.keys(A.rig.builds)) rigs[build] = await place('cradle', build);
  const first = A.rig.default_build;
  for (const name of ['foam', 'desk']) rigs[name] = await place(name, first);
  return { prints, extras, rigs };
}"""


class _Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args: object) -> None:
        """Keep request logs out of the way."""


class _Server(http.server.ThreadingHTTPServer):
    request_queue_size = 128  # the page asks for some forty files at once


def read_shapes(url: str, browser) -> dict:
    """The shapes, from a page that is served at *url*."""
    page = browser.new_page(viewport={"width": 1200, "height": 800}, reduced_motion="reduce")
    page.goto(url)
    page.wait_for_function("window.__AMH5__?.idle")
    found = page.evaluate(READ)
    page.close()
    return found


def as_text(found: dict) -> str:
    """One block, box or cable on each line, so that a change is easy to see."""
    line = lambda value: json.dumps(value, ensure_ascii=False)  # noqa: E731
    out = ["{", '  "prints": {']
    prints = list(found["prints"].items())
    for i, (key, blocks) in enumerate(prints):
        rows = ",\n".join(f"      {line(b)}" for b in blocks)
        out.append(f"    {line(key)}: [\n{rows}\n    ]{',' if i < len(prints) - 1 else ''}")
    out += ["  },", '  "extras": {']
    extras = list(found["extras"].items())
    out += [
        f"    {line(k)}: {line(v)}{',' if i < len(extras) - 1 else ''}"
        for i, (k, v) in enumerate(extras)
    ]
    out += ["  },", '  "rigs": {']
    rigs = list(found["rigs"].items())
    for i, (key, rig) in enumerate(rigs):
        boxes = ",\n".join(f"        {line(k)}: {line(v)}" for k, v in sorted(rig["boxes"].items()))
        plugs = ",\n".join(f"        {line(p)}" for p in rig["plugs"])
        cables = ",\n".join(f"        {line(c)}" for c in rig["cables"])
        out.append(
            f'    {line(key)}: {{\n      "boxes": {{\n{boxes}\n      }},\n      "plugs": [\n{plugs}\n      ],\n      "pod": {line(rig["pod"])},\n      "cables": [\n{cables}\n      ]\n'
            f"    }}{',' if i < len(rigs) - 1 else ''}"
        )
    return "\n".join([*out, "  }", "}", ""])


def main() -> None:
    write_site_data()  # the page builds everything from this
    handler = functools.partial(_Quiet, directory=PROJECT_ROOT / "docs")
    server = _Server(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        browser = p.chromium.launch()
        text = as_text(read_shapes(f"http://127.0.0.1:{server.server_port}/?debug=1", browser))
        browser.close()
    server.shutdown()
    SHAPES_PATH.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {SHAPES_PATH}")


if __name__ == "__main__":
    main()
