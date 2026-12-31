// Camera views and framing. Every move keeps its subject in the area that no panel covers.
import * as THREE from 'three';
import { MM } from './units.js';
import { reducedMotion, state } from './state.js';
import { camera, controls, invalidate, scene } from './stage.js';
import { interactables, objectVisible } from './registry.js';
import { VIEWS } from './views.js';
import { DESK_THINGS } from './state.js';
import { atRest } from './rig.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const one = new THREE.Box3();
// The corners of every part that *wanted* accepts, in scene units: what a camera has to keep in sight. Wires follow their parts, but for
// those in *tubes*.
export function cornersOf(wanted, tubes = []) {
  const points = [];
  scene.updateMatrixWorld(true);   // parts may have been moved since the last frame
  interactables.forEach((o) => {
    if ((o.userData.net ? !tubes.includes(o) : !wanted(o.userData.compId)) || !objectVisible(o)) return;
    one.setFromObject(o);
    if (one.isEmpty()) return;
    for (let i = 0; i < 8; i++) points.push(V(i & 1 ? one.max.x : one.min.x, i & 2 ? one.max.y : one.min.y, i & 4 ? one.max.z : one.min.z));
  });
  return points;
}
// The rig itself: the desk, the laptop and the cables that run to it would make it tiny.
export const ofTheRig = (id) => !DESK_THINGS.test(id);
// A view as [target, from, radius], or as [,from,, points]. One that names parts is measured now, because each build puts them
// elsewhere, and with every part where it will come to rest.
function placeOf(name) {
  const view = VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'][name];
  if (Array.isArray(view)) return view;
  const find = (wanted) => atRest(() => cornersOf(wanted));
  let points = find(view.fit ? ofTheRig : (id) => view.parts.includes(id));
  if (!points.length) points = find(ofTheRig);   // all of it is switched off
  if (!points.length) return [V(0, 20, 0), view.from, 100];
  if (view.room) {
    const middle = new THREE.Box3().setFromPoints(points).getCenter(V(0, 0, 0));
    points.forEach((p) => p.sub(middle).multiplyScalar(view.room).add(middle));
  }
  return [V(0, 0, 0), view.from, 200, points];
}
// The same framing without the view's name, for a control that brings its own subject into sight.
export function lookAtView(name, seconds = 0.6) { note(); state.view = null; framing = placeOf(name); flyTo(seconds); }

// Where the camera stood before each move, for 'Previous view'. A run of small steps counts as one.
const history = [], KEPT = 40, ONE_RUN = 700;   // milliseconds
let noted = -Infinity, quiet = true;   // quiet at first: the page's own opening move is not one of the visitor's
export const onHistory = { callback: () => {} };
const poseNow = () => {
  const arm = camera.position.clone().sub(controls.target);
  return tween && !tween.path ? tween.end : { target: controls.target.clone(), distance: arm.length(), from: arm.normalize() };
};
const standing = () => ({ rig: state.rig, view: state.view, stop: state.stop, framing, pose: poseNow(), moves: history.length });
function note(place = standing(), step = false) {
  if (quiet) return;
  const now = performance.now(), sameRun = step && now - noted < ONE_RUN;
  noted = step ? now : -Infinity;
  if (sameRun) return;
  if (history.length && history.at(-1).rig !== state.rig) history.length = 0;   // the other rig stands elsewhere
  history.push(place);
  if (history.length > KEPT) history.shift();
  onHistory.callback(true);
}
// Goes back one move. *show* brings back a named view with all that belongs to it. Returns false when there is none.
export function goBack(show) {
  while (history.length && history.at(-1).rig !== state.rig) history.pop();
  const back = history.pop();
  onHistory.callback(history.length > 0);
  if (!back) return false;
  quiet = true; noted = -Infinity;
  if (back.view || back.stop) show(back.view, back.stop);
  else { state.view = null; framing = back.framing; flyTo(0.6, framing ? undefined : back.pose); }
  quiet = false;
  return true;
}

let framing = null;   // [target, from, radius] being held, or [,from,, points] to keep in sight, or null once the visitor moves the camera
let tween = null;
const offset = { x: 0, y: 0 };

const narrow = window.matchMedia('(max-width: 899px)');
const shownRect = (el) => (el ? el.getBoundingClientRect() : null);
const sidePanel = () => [...document.querySelectorAll('.side')].find((el) => el.getClientRects().length > 0);
// The part of the window that the bars and the open side panel leave free, in pixels.
export function freeArea() {
  if (document.body.classList.contains('bare')) return { x: 0, y: 0, w: window.innerWidth, h: window.innerHeight };
  const w = window.innerWidth;
  const top = document.getElementById('top-bar').getBoundingClientRect().bottom;
  const dock = document.getElementById('dock').getBoundingClientRect();
  let bottom = dock.height ? dock.top : window.innerHeight - 8, right = narrow.matches ? w : document.getElementById('tools').getBoundingClientRect().left;
  const panel = document.querySelector('.panel:not([hidden])');
  if (panel && !narrow.matches) right = panel.getBoundingClientRect().left - 8;
  const rail = document.getElementById('rail').getBoundingClientRect().right;   // 0 while it is hidden
  const side = shownRect((narrow.matches && document.querySelector('.menu:not([hidden])')) || sidePanel() || (narrow.matches && panel));
  if (side?.width) { if (narrow.matches) bottom = side.top; }
  return { x: rail, y: top, w: right - rail, h: Math.max(80, bottom - top) };
}
function targetOffset() {
  const f = freeArea();
  return { x: window.innerWidth / 2 - (f.x + f.w / 2), y: window.innerHeight / 2 - (f.y + f.h / 2) };
}
function applyOffset() {
  const w = window.innerWidth, h = window.innerHeight;
  camera.setViewOffset(w, h, offset.x, offset.y, w, h);   // also updates the projection
}
function distanceFor(radius) {
  // Worked out for the normal lens, then moved back for the flat one, so both show the same size.
  const f = freeArea(), half = Math.tan(THREE.MathUtils.degToRad(LENS / 2));
  const reach = Math.min(half * f.h, half * f.w) / window.innerHeight;
  return THREE.MathUtils.clamp(radius * MM / Math.sin(Math.atan(reach)), limits.min, limits.max) * (camera.fov === LENS ? 1 : REACH);
}

// An open Wiring menu covers part of the scene without moving it, so what is framed meanwhile keeps clear of it.
function clearArea() {
  const f = freeArea(), menu = shownRect(document.querySelector('#menu-wiring:not([hidden])'));
  return !narrow.matches && menu?.width ? { left: f.x, right: Math.min(f.x + f.w, menu.left - 8), f } : { left: f.x, right: f.x + f.w, f };
}
// The closest place, looking along *from*, that keeps every point inside the clear area. Each edge of the picture is a plane
// through the camera, so per direction it comes down to the outermost point on either side.
const MARGIN = 0.94;
function fitPoints(points, from) {
  const { left, right, f } = clearArea(), perPixel = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / window.innerHeight * MARGIN;
  const middle = f.x + f.w / 2, z = from.clone().normalize(), x = V(0, 1, 0).cross(z).normalize(), y = z.clone().cross(x);
  const place = (axis, low, high) => {   // *low* and *high*: how far the picture reaches to either side, per unit of distance
    let far = -Infinity, near = -Infinity;
    points.forEach((p) => { const along = p.dot(axis), depth = p.dot(z); far = Math.max(far, along / high + depth); near = Math.max(near, -along / low + depth); });
    const at = (far - near) / (1 / high + 1 / low);
    return { at, distance: far - at / high };
  };
  const across = place(x, (middle - left) * perPixel, (right - middle) * perPixel), up = place(y, f.h / 2 * perPixel, f.h / 2 * perPixel);
  let depth = 0;
  points.forEach((p) => { depth += p.dot(z) / points.length; });
  const target = x.clone().multiplyScalar(across.at).addScaledVector(y, up.at).addScaledVector(z, depth);
  return { target, from: z, distance: THREE.MathUtils.clamp(Math.max(across.distance, up.distance) - depth, controls.minDistance, controls.maxDistance) };
}
function framedPose() {
  const [target, from, radius, points] = framing;
  if (points) return fitPoints(points, from);
  return { target: target.clone().multiplyScalar(MM), from: from.clone().normalize(), distance: distanceFor(radius) };
}
// What is left of a drag's glide would push the camera off the place it is flying to.
function stopGlide() {
  const at = camera.position.clone(), target = controls.target.clone();
  controls.enableDamping = false; controls.update(); controls.enableDamping = true;
  camera.position.copy(at); controls.target.copy(target);
}
// *path* turns the flight into a scene: it gives the camera's place at each moment, measured from where it will come to rest, as
// { turn, tilt } in degrees, { zoom } as a factor and { shift } in millimetres. See scenes.js.
function flyTo(seconds, end = framedPose(), path = null) {
  stopGlide();
  const arm = camera.position.clone().sub(controls.target);
  tween = { t: 0, seconds: reducedMotion() ? 0 : seconds, end, path: reducedMotion() ? null : path,
    start: { target: controls.target.clone(), distance: arm.length(), from: arm.normalize() } };
  controls.maxPolarAngle = Math.PI;   // free to pass under the desk while moving
  invalidate(false);
}
// Flat drawing without perspective: the same camera, very far away through a very narrow lens.
// So picking, labels and panels work the same in both.
const LENS = camera.fov, FLAT_LENS = 2, REACH = Math.tan(THREE.MathUtils.degToRad(LENS / 2)) / Math.tan(THREE.MathUtils.degToRad(FLAT_LENS / 2));
const limits = { min: controls.minDistance, max: controls.maxDistance, near: camera.near, far: camera.far, fog: scene.fog.density };
export function applyLens() {
  const flat = camera.fov !== LENS;
  if (flat === state.flat) return;
  const k = state.flat ? REACH : 1 / REACH;
  camera.fov = state.flat ? FLAT_LENS : LENS;
  controls.minDistance = limits.min * (state.flat ? REACH : 1); controls.maxDistance = limits.max * (state.flat ? REACH : 1);
  camera.position.sub(controls.target).multiplyScalar(k).add(controls.target);
  if (tween) { tween.start.distance *= k; tween.end.distance *= k; }
  [remembered, ...history].forEach((place) => { if (place) place.pose.distance *= k; });
  if (framing?.[3]) { if (tween) Object.assign(tween.end, framedPose()); else flyTo(0.25); }   // without perspective a little more or less fits
  setDepth(); applyOffset(); invalidate(false);
}
// The flat lens stands far off, so only the depth around the rig is kept: it stays sharp and nothing flickers.
function setDepth() {
  const distance = camera.position.distanceTo(controls.target);
  const near = state.flat ? Math.max(1, distance - 60) : limits.near, far = state.flat ? distance + 90 : limits.far;
  scene.fog.density = state.flat ? 0 : Math.min(limits.fog, 0.45 / distance);   // never so far away that the rig itself fades
  if (near !== camera.near || far !== camera.far) { camera.near = near; camera.far = far; camera.updateProjectionMatrix(); }
}
// How far down the visitor may tilt: to the desk from above, or anywhere below it.
const tiltLimit = () => {
  const arm = camera.position.clone().sub(controls.target);
  return camera.position.y < 0 ? Math.PI - 1e-4 : Math.max(Math.PI / 2 - 0.03, Math.min(Math.PI / 2 + 0.03, arm.angleTo(V(0, 1, 0)) + 1e-6));
};
// Look at the same place from another direction, which the orb gives.
export function lookFrom(direction, seconds = 0.6) {
  note();
  const from = direction.clone();
  if (Math.hypot(from.x, from.z) < 1e-3) from.z = 5e-4;   // straight down: the phone's top edge points up
  state.view = null;
  const end = { target: controls.target.clone(), from: from.normalize(), distance: camera.position.distanceTo(controls.target) };
  if (framing) framing = [framing[0], end.from, framing[2], framing[3]];
  flyTo(seconds, framing ? undefined : end);
  onUserMove.callback();
}
function letGo() {
  tween = null;
  if (framing) { framing = null; state.view = null; onUserMove.callback(); }
}
export function orbitBy(turn, tilt) {
  note(standing(), true);
  letGo();
  const arm = camera.position.clone().sub(controls.target), s = new THREE.Spherical().setFromVector3(arm);
  s.theta += turn; s.phi = THREE.MathUtils.clamp(s.phi + tilt, 1e-3, Math.PI - 1e-3);
  controls.maxPolarAngle = Math.PI;
  camera.position.copy(controls.target).add(arm.setFromSpherical(s));
  controls.maxPolarAngle = tiltLimit();
  controls.update();
  invalidate(false);
}
// The same without gliding there, for two fingers.
export function dollyBy(k) {
  note(standing(), true);
  letGo();
  const arm = camera.position.clone().sub(controls.target);
  camera.position.copy(controls.target).add(arm.setLength(THREE.MathUtils.clamp(arm.length() * k, controls.minDistance, controls.maxDistance)));
  controls.update();
  invalidate(false);
}
// Slides the scene by so many pixels, as dragging with Shift held does. *begins* is true for the first step of a drag.
export function panBy(right, down, begins = true) {
  if (begins) note(standing(), true);
  letGo();
  const k = 2 * camera.position.distanceTo(controls.target) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) / window.innerHeight;
  const way = V(-right * k, down * k, 0).applyQuaternion(camera.quaternion);
  camera.position.add(way); controls.target.add(way);
  controls.update();
  invalidate(false);
}
// *k* below 1 moves closer.
export function zoomBy(k) {
  const from = poseNow();
  note(standing(), true);
  letGo();
  flyTo(0.25, { ...from, distance: THREE.MathUtils.clamp(from.distance * k, controls.minDistance, controls.maxDistance) });
}
// Looks at one place from one side, held like a named view. All in millimetres.
export function lookAtPlace(target, from, radius, seconds = 0.6) {
  note();
  state.view = null;
  framing = [target, from, radius];
  flyTo(seconds);
}
// Keeps all of these parts in sight, from one side.
// *room* above 1 leaves that much around them, and *least* is the smallest radius in millimetres that a tiny part is shown in.
export function lookAtParts(wanted, from, { seconds = 0.6, room = 1, least = 0, tubes } = {}) {
  const points = atRest(() => cornersOf(wanted, tubes));
  if (!points.length) return;
  const around = new THREE.Box3().setFromPoints(points), middle = around.getCenter(V(0, 0, 0)), grow = Math.max(room, least * MM * 2 / around.getSize(V(0, 0, 0)).length());
  points.forEach((p) => p.sub(middle).multiplyScalar(grow).add(middle));
  note();
  state.view = null;
  framing = [V(0, 0, 0), from, 200, points];
  flyTo(seconds);
}
// The camera's place for a link: target, turn, tilt and distance, in millimetres and degrees. Empty where the link already says it
// in another way: a named view, or a part or print that will be framed again.
export function poseInWords() {
  if (state.view || (framing && (state.selected || state.viewing))) return '';
  const { target, from, distance } = poseNow(), s = new THREE.Spherical().setFromVector3(from);
  const round = (v, k = 10) => String(Math.round(v * k) / k || 0);
  return [...target.toArray().map((v) => round(v / MM)), round(THREE.MathUtils.radToDeg(s.theta)), round(THREE.MathUtils.radToDeg(s.phi)), round(distance / MM / (state.flat ? REACH : 1))].join('_');
}
export const framed = () => framing !== null;   // the camera still holds what it was sent to
export function goToWords(words) {
  if (!/^(-?\d{1,4}(\.\d)?(_|$)){6}$/.test(words)) return false;
  const [x, y, z, turn, tilt, distance] = words.split('_').map(Number);
  state.view = null; framing = null;
  const from = V(0, 0, 0).setFromSphericalCoords(1, THREE.MathUtils.degToRad(THREE.MathUtils.clamp(tilt, 0.05, 179.95)), THREE.MathUtils.degToRad(turn));
  flyTo(0, { target: V(x, y, z).multiplyScalar(MM), from, distance: THREE.MathUtils.clamp(distance * MM * (state.flat ? REACH : 1), controls.minDistance, controls.maxDistance) });
  onUserMove.callback();
  return true;
}
// Where the camera is now, to come back to later.
export const here = standing;
export function flyBack(place) {
  if (place.rig !== state.rig) return;
  history.length = Math.min(history.length, place.moves);   // what the camera did since then is over
  onHistory.callback(history.length > 0);
  state.view = place.view; framing = place.framing;
  flyTo(0.6, framing ? undefined : place.pose);
}
export function goToView(name, seconds = 0.7, path = null) {
  if (state.view !== name || !framing) note();
  state.view = name;
  framing = placeOf(name);
  flyTo(seconds, undefined, path);
}
// Looks at these points of the scene, in scene units, from one side: a stop of the phone tour.
export function lookAtPoints(points, from, seconds = 0.7, path = null) {
  note();
  state.view = null;
  framing = [V(0, 0, 0), from, 200, points];
  flyTo(seconds, undefined, path);
}
// A scene was stopped by its own button: the camera goes on to where it would have ended.
export function endScene() { if (framing && tween?.path) flyTo(0.6); }

// Frame a box given in millimetres from the side the camera is already on.
export function frameBox(box, seconds = 0.6, keepDirection = false) {
  note();
  const sphere = box.getBoundingSphere(new THREE.Sphere());
  const from = camera.position.clone().sub(controls.target).normalize();
  if (from.y > 0 && !keepDirection) from.y = Math.max(from.y, 0.6);
  state.view = null;
  framing = [sphere.center, from, THREE.MathUtils.clamp(sphere.radius * 1.25, 24, 270)];
  flyTo(seconds);
}
// Opening a panel moves the camera; closing it brings back what the visitor was looking at.
let remembered = null;
export function rememberPose() { remembered = standing(); }
export function returnToPose(seconds = 0.6) {
  const back = remembered;
  remembered = null;
  if (!back || back.rig !== state.rig) { goToView(back?.view ?? 'overview', seconds); return; }
  history.length = Math.min(history.length, back.moves);   // what happened while the panel was open is over
  onHistory.callback(history.length > 0);
  state.view = back.view;
  framing = back.framing;
  flyTo(seconds, framing ? undefined : back.pose);
}
// Panels opened, closed or resized: hold the same subject in the new free area.
export function refit() {
  if (framing && !tween) flyTo(0.35); else if (framing && tween) Object.assign(tween.end, framedPose());
  invalidate(false);
}
// First view: a slow approach from further away.
export function introMove() {
  goToView('overview', 0);
  stepCamera(0);
  if (reducedMotion()) return;
  const arm = camera.position.clone().sub(controls.target);
  camera.position.copy(controls.target).add(arm.applyAxisAngle(V(0, 1, 0), 0.5).multiplyScalar(1.7));
  flyTo(2.4);
}

// One moment of a scene. In its first second it takes over smoothly from wherever the camera was. Turn and tilt are blended as
// angles, so that the picture never rolls over on its way past the top.
const LEAD = 1.2, ball = new THREE.Spherical(), begun = new THREE.Spherical(), mid = V(0, 0, 0);
function alongPath(flight) {
  const { start, end, path, t, seconds } = flight;
  if (t >= 1) {   // exactly the still view
    controls.target.copy(end.target);
    camera.position.copy(end.target).addScaledVector(end.from, end.distance);
    return;
  }
  const { turn = 0, tilt = 0, zoom = 1, shift = [0, 0, 0] } = path(t * seconds), k = THREE.MathUtils.smootherstep(t * seconds, 0, LEAD);
  ball.setFromVector3(end.from); begun.setFromVector3(start.from);
  ball.theta += THREE.MathUtils.degToRad(turn);
  ball.phi = THREE.MathUtils.clamp(ball.phi + THREE.MathUtils.degToRad(tilt), 0.03, Math.PI - 0.03);
  const round = Math.PI * 2, way = ball.theta - begun.theta;
  flight.wind ??= ((way % round) + round * 1.5) % round - Math.PI - way;   // the short way round, chosen once
  ball.theta = begun.theta + (way + flight.wind) * k; ball.phi = THREE.MathUtils.lerp(begun.phi, ball.phi, k); ball.radius = 1;
  mid.set(...shift).multiplyScalar(MM).add(end.target);
  controls.target.lerpVectors(start.target, mid, k);
  const distance = THREE.MathUtils.clamp(THREE.MathUtils.lerp(start.distance, end.distance * zoom, k), controls.minDistance, controls.maxDistance);
  camera.position.copy(controls.target).addScaledVector(V(0, 0, 0).setFromSpherical(ball), distance);
}

// Advance the move and the panel offset. Returns true while either is still going.
export function stepCamera(dt) {
  if (tween) {
    const { start, end } = tween;
    tween.t = tween.seconds > 0 ? Math.min(1, tween.t + dt / tween.seconds) : 1;
    const ease = 1 - (1 - tween.t) ** 3;
    if (tween.path) alongPath(tween);
    else {
      const from = start.from.clone().lerp(end.from, ease);
      if (from.lengthSq() < 1e-4) from.set(0.01, 0, 1);   // exactly opposite directions
      controls.target.lerpVectors(start.target, end.target, ease);
      camera.position.copy(controls.target).addScaledVector(from.normalize(), THREE.MathUtils.lerp(start.distance, end.distance, ease));
    }
    if (tween.t >= 1) {
      tween = null;
      controls.maxPolarAngle = tiltLimit();
    }
  }
  setDepth();
  const goal = targetOffset(), k = reducedMotion() ? 1 : Math.min(1, dt * 9);
  const dx = goal.x - offset.x, dy = goal.y - offset.y, settled = Math.hypot(dx, dy) < 0.5;
  offset.x += settled ? dx : dx * k; offset.y += settled ? dy : dy * k;
  if (dx || dy) applyOffset();
  return tween !== null || !settled;
}
export function resizeCamera() {
  camera.aspect = window.innerWidth / window.innerHeight;
  Object.assign(offset, targetOffset());
  applyOffset();
  refit();
}

// The visitor always wins: a drag stops the move, and the view is no longer the named one.
let held = false, stoodAt = null;
export const startHistory = () => { quiet = false; };
export const onUserMove = { callback: () => {} };
controls.addEventListener('start', () => {
  held = true;
  stoodAt = standing();   // noted only once the camera really moves
  const scene = tween?.path;
  if (tween) { tween = null; controls.maxPolarAngle = tiltLimit(); }
  if (scene) { framing = null; state.view = null; onUserMove.callback(); }   // a touch ends a scene where it is
});
controls.addEventListener('end', () => { held = false; });
// OrbitControls can round its target differently on every update and report that as a change,
// which would redraw a still scene for ever. So only real movement counts.
const lastPosition = new THREE.Vector3(Infinity), lastTarget = new THREE.Vector3(Infinity);
controls.addEventListener('change', () => {
  if (lastPosition.distanceTo(camera.position) < 1e-6 && lastTarget.distanceTo(controls.target) < 1e-6) return;
  lastPosition.copy(camera.position); lastTarget.copy(controls.target);
  invalidate(false);
  if (held && stoodAt) { note(stoodAt, true); stoodAt = null; }
  if (held && framing) { framing = null; state.view = null; onUserMove.callback(); }
});
export const isMoving = () => tween !== null;
