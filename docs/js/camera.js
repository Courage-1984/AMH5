// Camera views and framing. Every move keeps its subject in the area that no panel covers.
import * as THREE from 'three';
import { MM } from './units.js';
import { reducedMotion, state } from './state.js';
import { camera, controls, invalidate } from './stage.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// Target and radius in millimetres; *from* is the direction the camera looks from.
const VIEWS = {
  cradle: {
    overview: [V(-30, 8, 5), V(0.32, 0.72, 0.85), 128], phone: [V(0, 20, 0), V(0.25, 0.9, 0.5), 88],
    sensors: [V(0, 14, 45), V(-0.55, 0.65, 0.75), 48], electronics: [V(-67, 10, 35), V(-0.5, 0.85, 0.6), 62],
    underside: [V(0, 10, 0), V(-0.35, -0.85, 0.5), 95], audio: [V(-190, 10, 70), V(0.1, 0.9, 0.6), 240]
  },
  bench: {
    overview: [V(5, 10, -30), V(0.25, 0.8, 0.75), 165], phone: [V(0, 28, 0), V(0.4, 0.9, 0.35), 88],
    sensors: [V(0, 30, -45), V(0.35, 0.85, -0.5), 48], electronics: [V(-150, 12, -50), V(0.45, 0.85, 0.5), 80],
    underside: [V(0, 20, 0), V(-0.35, -0.85, 0.5), 95], audio: [V(190, 10, -80), V(0.1, 0.9, 0.6), 250]
  }
};
export const VIEW_NAMES = Object.keys(VIEWS.cradle);

let framing = null;   // [target, from, radius] being held, or null once the visitor moves the camera
let tween = null;
const offset = { x: 0, y: 0 };

const narrow = window.matchMedia('(max-width: 899px)');
const shownRect = (el) => (el ? el.getBoundingClientRect() : null);
const sidePanel = () => [...document.querySelectorAll('.side')].find((el) => el.getClientRects().length > 0);
// The part of the window that the bars and the open side panel leave free, in pixels.
export function freeArea() {
  const w = window.innerWidth;
  const top = document.getElementById('top-bar').getBoundingClientRect().bottom;
  let bottom = document.getElementById('dock').getBoundingClientRect().top, right = w;
  const side = shownRect((narrow.matches && document.querySelector('.menu:not([hidden])')) || sidePanel());
  if (side?.width) { if (narrow.matches) bottom = side.top; else right = side.left; }
  return { x: 0, y: top, w: right, h: Math.max(80, bottom - top) };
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
  const f = freeArea(), half = Math.tan(THREE.MathUtils.degToRad(camera.fov / 2));
  const reach = Math.min(half * f.h, half * f.w) / window.innerHeight;
  return THREE.MathUtils.clamp(radius * MM / Math.sin(Math.atan(reach)), controls.minDistance, controls.maxDistance);
}

function framedPose() {
  const [target, from, radius] = framing;
  return { target: target.clone().multiplyScalar(MM), from: from.clone().normalize(), distance: distanceFor(radius) };
}
function flyTo(seconds, end = framedPose()) {
  const arm = camera.position.clone().sub(controls.target);
  tween = { t: 0, seconds: reducedMotion() ? 0 : seconds, end,
    start: { target: controls.target.clone(), distance: arm.length(), from: arm.normalize() } };
  controls.maxPolarAngle = Math.PI;   // free to pass under the desk while moving
  invalidate(false);
}
export function goToView(name, seconds = 0.7) {
  state.view = name;
  framing = VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'][name];
  flyTo(seconds);
}
// Frame a box given in millimetres from the side the camera is already on.
export function frameBox(box, seconds = 0.6) {
  const sphere = box.getBoundingSphere(new THREE.Sphere());
  const from = camera.position.clone().sub(controls.target).normalize();
  if (from.y > 0) from.y = Math.max(from.y, 0.6);
  state.view = null;
  framing = [sphere.center, from, THREE.MathUtils.clamp(sphere.radius * 1.25, 24, 270)];
  flyTo(seconds);
}
// Opening a panel moves the camera; closing it brings back what the visitor was looking at.
let remembered = null;
export function rememberPose() {
  const arm = camera.position.clone().sub(controls.target);
  remembered = { rig: state.rig, view: state.view, framing,
    pose: { target: controls.target.clone(), distance: arm.length(), from: arm.normalize() } };
}
export function returnToPose(seconds = 0.6) {
  const back = remembered;
  remembered = null;
  if (!back || back.rig !== state.rig) { goToView(back?.view ?? 'overview', seconds); return; }
  state.view = back.view;
  framing = back.framing;
  flyTo(seconds, framing ? undefined : back.pose);
}
// Panels opened, closed or resized: hold the same subject in the new free area.
export function refit() {
  if (framing && !tween) flyTo(0.35); else if (framing && tween) tween.end.distance = distanceFor(framing[2]);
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

// Advance the move and the panel offset. Returns true while either is still going.
export function stepCamera(dt) {
  if (tween) {
    const { start, end } = tween;
    tween.t = tween.seconds > 0 ? Math.min(1, tween.t + dt / tween.seconds) : 1;
    const ease = 1 - (1 - tween.t) ** 3;
    const from = start.from.clone().lerp(end.from, ease);
    if (from.lengthSq() < 1e-4) from.set(0.01, 0, 1);   // exactly opposite directions
    controls.target.lerpVectors(start.target, end.target, ease);
    camera.position.copy(controls.target).addScaledVector(from.normalize(), THREE.MathUtils.lerp(start.distance, end.distance, ease));
    if (tween.t >= 1) {
      tween = null;
      controls.maxPolarAngle = camera.position.y < 0 ? Math.PI - 0.05 : Math.PI / 2 - 0.03;
    }
  }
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
let held = false;
export const onUserMove = { callback: () => {} };
controls.addEventListener('start', () => {
  held = true;
  if (tween) { tween = null; if (camera.position.y > 0) controls.maxPolarAngle = Math.PI / 2 - 0.03; }
});
controls.addEventListener('end', () => { held = false; });
// OrbitControls can round its target differently on every update and report that as a change,
// which would redraw a still scene for ever. So only real movement counts.
const lastPosition = new THREE.Vector3(Infinity), lastTarget = new THREE.Vector3(Infinity);
controls.addEventListener('change', () => {
  if (lastPosition.distanceTo(camera.position) < 1e-6 && lastTarget.distanceTo(controls.target) < 1e-6) return;
  lastPosition.copy(camera.position); lastTarget.copy(controls.target);
  invalidate(false);
  if (held && framing) { framing = null; state.view = null; onUserMove.callback(); }
});
export const isMoving = () => tween !== null;
