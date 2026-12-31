// Part names over the scene: for the part under the pointer, the selection, or the main parts.
import * as THREE from 'three';
import { COMPONENT_DB, netCard, partOfEnd } from './components.js';
import { netlist } from './data.js';
import { MM } from './units.js';
import { OVERLAYS, PARENT, familyOf, partShown, state } from './state.js';
import { camera, controls, renderer } from './stage.js';
import { anchors, interactables, objectVisible } from './registry.js';
import { freeArea, isMoving } from './camera.js';
import { cutAway } from './cut.js';
import { isFaded, isHidden } from './visual.js';
import { wires } from './wiring.js';
import { visibleSpots } from './spots.js';
import { playing } from './scenes.js';
import { ACTS, motorOpen } from './vibration.js';

export const MAX_LABELS = 5;
const MAX_ALL = 60;
const MAIN_PARTS = ['phone', 'mems', 'piezo', 'esp32', 'button_pod', 'umc202hd', 'umc404hd', 'uca222', 'soundcard', 'pathc_circuit', 'cradle_pads', 'foam', 'laptop'];
// 'All' names every part that shows, the biggest first. Wires are named when pointed at.
const ALL_PARTS = Object.keys(COMPONENT_DB).filter((id) => !id.startsWith('wire')).sort((a, b) => (a in PARENT) - (b in PARENT));
const layer = document.getElementById('label-layer'), lines = document.getElementById('label-lines');
export const hover = { id: null, point: new THREE.Vector3() };

const slots = Array.from({ length: MAX_ALL }, () => {
  const el = document.createElement('div');   // a caption only: the parts list and the scene do the selecting
  el.className = 'label'; el.hidden = true; layer.append(el);
  const line = document.createElementNS('http://www.w3.org/2000/svg', 'line');
  lines.append(line);
  return { el, line };
});

const textOf = (id) => (id.startsWith('net:') ? netCard(id.slice(4)).name : id === 'esp32_5v' ? "5V: don't use" : COMPONENT_DB[id].label);
const classOf = (id) => (id === 'esp32_5v' ? 'warn'
  : `path-${(id.startsWith('net:') ? netlist.nets.find((n) => n.name === id.slice(4)).path : COMPONENT_DB[id].path).toLowerCase()}`);

const box = new THREE.Box3(), NOWHERE = new THREE.Vector3();
// Where a label points, in scene units, or null when the part is not shown.
function anchorOf(id, out) {
  if (id.startsWith('net:')) {
    const wire = wires.find((w) => w.net.name === id.slice(4) && w.mesh.visible);
    return wire ? wire.curve.getPoint(0.5, out).multiplyScalar(MM) : null;
  }
  const anchor = id === 'taptic' && state.motorOpen ? { obj: motorOpen, offset: NOWHERE } : anchors.get(id);
  if (anchor) return objectVisible(anchor.obj) ? anchor.obj.getWorldPosition(out).add(anchor.offset) : null;
  const mesh = interactables.find((o) => o.userData.compId === id && objectVisible(o));
  return mesh ? box.setFromObject(mesh).getCenter(out) : null;
}

// Small parts are named once the view is close enough to tell them apart: pixels for each millimetre at the target.
const CLOSE = 2.4;
const closeUp = () => {
  const distance = camera.position.distanceTo(controls.target) / MM;
  return renderer.domElement.clientHeight / (2 * distance * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2))) > CLOSE;
};
function wanted() {
  const ids = [];
  if (hover.id && hover.id !== state.selected) ids.push(hover.id);
  if (state.selected) {
    ids.push(state.selected);
    if (state.selected === 'esp32') ids.push('esp32_5v');
    const ends = state.selected.startsWith('net:') ? netlist.nets.find((n) => `net:${n.name}` === state.selected).ends : [];
    if (!state.isolate) ids.push(...ends.map(partOfEnd));
  } else if (state.stepParts) return playing() ? ids : [...new Set([...ids, ...state.stepParts])];   // a step of the build tour names its own parts
  else if (state.act) return [...new Set([...ids, ...(playing() ? [] : ACTS[state.act].names)])];
  else if (state.stop || state.printFocus || playing()) return ids;   // the tour draws its own names, one print is the subject, and in a scene everything moves
  else if (state.labels === 'main') ids.push(...(state.showTaptic || state.motorOpen ? ['taptic'] : []), ...MAIN_PARTS);
  else if (state.labels === 'all') ids.push(...ALL_PARTS.filter((id) => partShown(id) && !OVERLAYS.includes(id) && (!(id in PARENT) || closeUp())));
  return [...new Set(ids)];
}

// Hidden behind something solid? Faded parts do not count.
const ray = new THREE.Raycaster(), seen = new THREE.Vector3();
function occluded(id, point) {
  seen.copy(point).sub(camera.position);
  const distance = seen.length();
  ray.set(camera.position, seen.normalize());
  const hit = ray.intersectObjects(interactables, false).find((h) => objectVisible(h.object) && !isFaded(h.object) && !cutAway(h.point));
  return Boolean(hit) && hit.distance < distance - 6 * MM && hit.object.userData.compId !== id;
}

// --- Where a part is on the screen, so that its name can stand beside it ---
const shapes = new Map();   // part ID: the corners of its pieces, in the scene. Read again whenever things have come to rest
function shapeOf(id) {
  if (shapes.has(id)) return shapes.get(id);
  const family = familyOf(id).filter((part) => part === id || !OVERLAYS.includes(part)), corners = [];
  if (!id.startsWith('net:')) interactables.forEach((o) => {
    if (o.userData.net || o.isInstancedMesh || !family.includes(o.userData.compId) || !objectVisible(o) || isHidden(o)) return;
    if (!o.geometry.boundingBox) o.geometry.computeBoundingBox();
    const { min, max } = o.geometry.boundingBox;
    for (let i = 0; i < 8; i++) corners.push(new THREE.Vector3(i & 1 ? max.x : min.x, i & 2 ? max.y : min.y, i & 4 ? max.z : min.z).applyMatrix4(o.matrixWorld));
  });
  shapes.set(id, corners);
  return corners;
}
// Its outline on the screen, as a convex polygon in pixels, or null when part of it is behind the camera.
const flatPoint = new THREE.Vector3();
function outlineOf(id, w, h) {
  const points = [];
  for (const corner of shapeOf(id)) {
    flatPoint.copy(corner).project(camera);
    if (flatPoint.z > 1) return null;
    points.push([(flatPoint.x * 0.5 + 0.5) * w, (flatPoint.y * -0.5 + 0.5) * h]);
  }
  if (points.length < 3) return null;
  points.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const turn = (o, a, b) => (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0]);
  const half = (list) => list.reduce((hull, p) => { while (hull.length > 1 && turn(hull.at(-2), hull.at(-1), p) <= 0) hull.pop(); hull.push(p); return hull; }, []);
  return [...half(points).slice(0, -1), ...half(points.reverse()).slice(0, -1)];
}
// True when a straight line can be drawn between the outline and the box.
function clearOf(outline, { x, y, w, h }) {
  const xs = outline.map((p) => p[0]), ys = outline.map((p) => p[1]);
  if (Math.max(...xs) <= x || Math.min(...xs) >= x + w || Math.max(...ys) <= y || Math.min(...ys) >= y + h) return true;
  const corners = [[x, y], [x + w, y], [x, y + h], [x + w, y + h]];
  return outline.some(([ax, ay], i) => {
    const [bx, by] = outline[(i + 1) % outline.length];
    return corners.every(([px, py]) => (bx - ax) * (py - ay) - (by - ay) * (px - ax) <= 0);
  });
}
const WAYS = [90, 60, 120, 0, 180, 30, 150, 270, 300, 240, 330, 210].map((degrees) => [Math.cos(degrees * Math.PI / 180), -Math.sin(degrees * Math.PI / 180)]);   // up first
const lastWay = new Map();   // the side on which each name stands, which it keeps for as long as that will do
// The nearest place for a box of *size* outside the outline, seen from *x, y*. Names of other parts and their *outlines* stay readable.
function beside(id, outline, outlines, x, y, size, allowed) {
  let best = null;
  WAYS.forEach(([dx, dy], i) => {
    const at = (far) => ({ x: x + dx * far - size.w / 2, y: y + dy * far - size.h / 2, ...size });
    let near = 0, far = 40;
    while (far < 1400 && !clearOf(outline, at(far))) { near = far; far *= 1.5; }
    for (let k = 0; k < 7; k++) { const mid = (near + far) / 2; if (clearOf(outline, at(mid))) far = mid; else near = mid; }
    const rect = at(far + 9);
    if (!allowed(rect)) return;
    const cost = far + i * 4 - (lastWay.get(id) === i ? 50 : 0) + outlines.reduce((sum, [other, shape]) => sum + (other !== id && !clearOf(shape, rect) ? 90 : 0), 0);
    if (!best || cost < best.cost) best = { cost, rect, i };
  });
  if (best) lastWay.set(id, best.i);
  return best?.rect ?? null;
}
// Where the line from the name to *x, y* meets the part: a little inside its outline.
function touch(outline, from, x, y) {
  const [dx, dy] = [x - from.x, y - from.y], long = Math.hypot(dx, dy);
  let t = 1;
  outline.forEach(([ax, ay], i) => {
    const [bx, by] = outline[(i + 1) % outline.length], ex = bx - ax, ey = by - ay, d = dx * ey - dy * ex;
    if (Math.abs(d) < 1e-6) return;
    const along = ((ax - from.x) * ey - (ay - from.y) * ex) / d, edge = ((ax - from.x) * dy - (ay - from.y) * dx) / d;
    if (along > 0 && along < t && edge >= 0 && edge <= 1) t = along;
  });
  t = Math.min(1, t + 16 / Math.max(1, long));
  return [from.x + dx * t, from.y + dy * t];
}

const showingAll = () => state.labels === 'all' && !state.selected;
const PLACES = [[0, -34], [46, -30], [-46, -30], [60, 0], [-60, 0], [0, -62], [70, -56], [-70, -56], [0, 34], [60, 34], [-60, 34], [0, -92], [0, 62]];
const overlaps = (a, b) => a.x < b.x + b.w + 4 && b.x < a.x + a.w + 4 && a.y < b.y + b.h + 4 && b.y < a.y + a.h + 4;
const point = new THREE.Vector3(), screen = new THREE.Vector3();
let checked = '', hidden = new Set();
let spots = new Map();   // in 'All', the visible point of each part that its label points at
// Further out on every side, for crowded views.
const FAR_PLACES = [...PLACES, ...[90, 125, 165, 210, 260, 320].flatMap((r) => Array.from({ length: 16 }, (_, i) => [Math.round(1.3 * r * Math.cos(i * Math.PI / 8)), Math.round(r * Math.sin(i * Math.PI / 8))]))];
const tools = [...document.querySelectorAll('#camera-tools, #pan-box, #tools-toggle, #tool-strip, #build-tag, #view-bar, #tool-hide, #start')];
const toolRects = () => tools.map((el) => el.getBoundingClientRect()).filter((r) => r.width).map((r) => ({ x: r.x, y: r.y, w: r.width, h: r.height }));
export function updateLabels() {
  const free = freeArea(), placed = [], taken = toolRects();   // no label over the orb or the tools
  const { clientWidth: w, clientHeight: h } = renderer.domElement;
  const ids = state.turning || state.compare || (!checked && isMoving()) ? [] : wanted();   // names would point at the hidden original
  // Occlusion needs ray casts, so it waits until the camera comes to rest.
  const key = ids.join() + state.rig + state.explodeCurrent + state.shellOpacity + state.xrayMode + [state.sectionCut, state.cutAxis, state.cutAt, state.cutFlip] + camera.position.toArray().map((v) => v.toFixed(2)).join();
  const recheck = !isMoving() && key !== checked;
  if (recheck) { shapes.clear(); checked = key; hidden = new Set(); if (showingAll()) spots = visibleSpots(free, isFaded); }
  const all = showingAll(), most = all ? MAX_ALL : MAX_LABELS, places = all ? FAR_PLACES : PLACES;
  const outlines = all ? [] : ids.filter((id) => id !== hover.id).map((id) => [id, outlineOf(id, w, h)]).filter(([, shape]) => shape);
  ids.forEach((id) => {
    if (placed.length === most) return;
    const at = id === hover.id && !anchors.has(id) ? point.copy(hover.point) : all && id !== hover.id ? spots.get(id) : anchorOf(id, point);
    if (!at) return;
    const important = id === state.selected || id === hover.id || id === 'esp32_5v';
    if (recheck && !all && !important && occluded(id, at)) hidden.add(id);
    if (!important && hidden.has(id)) return;
    screen.copy(at).project(camera);
    if (screen.z > 1) return;
    const x = (screen.x * 0.5 + 0.5) * w, y = (screen.y * -0.5 + 0.5) * h;
    if (x < free.x || x > free.x + free.w || y < free.y || y > free.y + free.h) return;
    const { el, line } = slots[placed.length];
    if (el.dataset.id !== id) { el.dataset.id = id; el.textContent = textOf(id); el.className = `label ${classOf(id)}`; }
    el.hidden = false;
    const size = { w: el.offsetWidth, h: el.offsetHeight };
    const inside = (r) => r.x >= free.x + 4 && r.x + r.w <= free.x + free.w - 4 && r.y >= free.y + 4 && r.y + r.h <= free.y + free.h - 4 && !taken.some((p) => overlaps(p, r));
    const outline = outlines.find(([other]) => other === id)?.[1];
    // Beside the part. One that fills the picture has no room beside it: its name goes to the edge, out of the way.
    const edges = () => [[x, free.y + 22], [x, free.y + free.h - 22], [free.x + free.w - size.w / 2 - 8, y], [free.x + size.w / 2 + 8, y]].map(([cx, cy]) => ({ x: Math.min(Math.max(cx - size.w / 2, free.x + 5), free.x + free.w - size.w - 5), y: cy - size.h / 2, ...size }));
    const rect = (outline && (beside(id, outline, outlines, x, y, size, inside) ?? edges().find(inside))) || places.map(([dx, dy]) => ({ x: x + dx + Math.sign(dx) * size.w / 2 - size.w / 2, y: y + dy - size.h / 2, ...size }))
      .find(inside);
    if (!rect) { el.hidden = true; return; }
    placed.push(rect); taken.push(rect);
    el.style.transform = `translate(${Math.round(rect.x)}px, ${Math.round(rect.y)}px)`;
    const start = { x: Math.min(Math.max(x, rect.x), rect.x + rect.w), y: Math.min(Math.max(y, rect.y), rect.y + rect.h) }, [toX, toY] = outline ? touch(outline, start, x, y) : [x, y];
    const ends = { x1: toX, y1: toY, x2: start.x, y2: start.y };
    Object.entries(ends).forEach(([k, v]) => line.setAttribute(k, v.toFixed(1)));
    line.style.display = '';
  });
  slots.slice(placed.length).forEach(({ el, line }) => { el.hidden = true; line.style.display = 'none'; });
}
