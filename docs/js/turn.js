// Turns one part about its own middle, to look at it from every side. For viewing only: a temporary copy turns, and
// the original is merely hidden from the camera. So the layout, the wire routes, the clearance check and links never notice.
import * as THREE from 'three';
import { PARENT, OVERLAYS, reducedMotion, state } from './state.js';
import { camera, container, controls, invalidate, scene } from './stage.js';
import { interactables, objectVisible } from './registry.js';
import { rig } from './data.js';
import { MM, world } from './units.js';
import { box, label, pins } from './parts.js';
import { createMatTexture, finish } from './textures.js';
import { hatchButtons } from './cradle.js';
import { printOf } from './prints.js';
import { breadboard, esp, pathCBoard, soundcard } from './bench.js';
import { mixer, uca, umc, umc202 } from './audio.js';
import { controlBoard, podBoard } from './controls.js';
import { hub } from './hub.js';
import { memsGroup, phone, phoneAssembly, piezoGroup } from './phone.js';
import { jackets, wires } from './wiring.js';
import { dollyBy } from './camera.js';

// The phone, the boards and the boxes, each with the group that holds it. The prints come from printOf.
const GROUPS = new Map([['phone', phoneAssembly], ['mems', memsGroup], ['piezo', piezoGroup], ['esp32', esp], ['breadboard', breadboard], ['sensor_hub', hub], ['pathc_circuit', pathCBoard],
  ['control_board', controlBoard], ['pod_board', podBoard], ['mixer_board', mixer], ['umc202hd', umc202], ['umc404hd', umc], ['uca222', uca], ['soundcard', soundcard],
  ...[...printOf].map(([group, id]) => [id, group])]);
// Plugs belong to their leads, which stay behind.
const LEFT_BEHIND = new Set(['lightning_adapter', 'jack_plugs', 'rca_plugs', 'usb_audio', 'usb_cable', 'phone_lead', 'sync_lead', 'trs_plug', 'phone_sizes', ...OVERLAYS]);
// What turns when a part is selected: itself, or the bigger part that a small one sits on. Null for wires, cables and the desk.
export function turnsWith(id) {
  if (!id || id.startsWith('net:')) return null;
  const root = GROUPS.has(id) ? id : PARENT[id];
  return GROUPS.has(root) ? root : null;
}

const pivot = new THREE.Group();
let copies = [], originals = [], hidden = [], radius = 0, began = '', glide = null;
const situation = () => JSON.stringify([state.rig, state.audio, state.hubBuild, state.espBoard, state.paths, state.selected, state.explodeTarget, state.missing && [...state.missing].length, state.aside]);
// True once the part, the rig, the build or the layout is no longer what it was when the turning began.
export const outdated = () => Boolean(state.turning) && situation() !== began;

export const plainCopy = (material) => {
  const copy = material.clone();
  Object.assign(copy, { opacity: material.userData.baseOpacity ?? material.opacity, transparent: material.userData.baseTransparent ?? material.transparent, visible: true, clippingPlanes: null });
  return finish(copy);
};
// Copies of these meshes on the pivot, around *middle*.
function copyAll(meshes, middle) {
  originals = meshes;
  copies = meshes.map((o) => {
    const copy = o.clone(false);
    copy.material = Array.isArray(o.material) ? o.material.map(plainCopy) : plainCopy(o.material);
    copy.matrixAutoUpdate = false;
    copy.matrix.makeTranslation(-middle.x, -middle.y, -middle.z).multiply(o.matrixWorld);
    pivot.add(copy);
    return copy;
  });
}

// The copies take on what has changed since: the colour of each print, and for a print on its own how solid the shell is.
export function repaint() {
  const solid = state.viewing && state.shellOpacity > 0 ? state.shellOpacity : 1;   // 'Off' would leave nothing to look at
  copies.forEach((copy, i) => {
    const from = [originals[i].material].flat();
    [copy.material].flat().forEach((m, k) => {
      if (m.color) m.color.copy(from[k].color);
      const opacity = (from[k].userData.baseOpacity ?? 1) * solid, transparent = Boolean(from[k].userData.baseTransparent) || opacity < 1;
      if (m.opacity === opacity && m.transparent === transparent) return;
      Object.assign(m, { opacity, transparent, needsUpdate: true });
    });
  });
}

// --- One print by itself: only the printed piece, without its screws, feet and foam, and nothing else in the scene ---
const bed = new THREE.Group(), BED = rig.printer_bed_mm;
bed.scale.setScalar(MM);
const bedTexture = createMatTexture(BED, BED);
box(bed, BED, 2, BED, new THREE.MeshStandardMaterial({ map: bedTexture, roughness: 0.9 }), 0, -1.05, 0).receiveShadow = true;
label(bed, `BAMBU LAB A1  ${BED} × ${BED} mm`, 110, 7, 0, 0.1, BED / 2 - 8, '#a6adc8');
bed.visible = false; scene.add(bed);
const groupOfPrint = (key) => (key === 'hatch_button' ? hatchButtons[0] : [...printOf].find(([, id]) => id === rig.prints[key].part)[0]);
export function pieceOf(key) {
  const meshes = [];
  groupOfPrint(key).traverse((o) => { if (o.isMesh && (o.userData.solid || o.userData.printed === key || o.userData.nameOf === key)) meshes.push(o); });
  return meshes.filter((o) => !o.userData.printed || o.userData.printed === key);
}
// Its size as it is printed, in millimetres: across, along and high.
export function pieceBox(key) {
  scene.updateMatrixWorld(true);
  const box3 = new THREE.Box3(), one = new THREE.Box3();
  pieceOf(key).filter((o) => !o.userData.nameOf).forEach((o) => box3.union(one.setFromObject(o)));
  return box3;
}
// Shows the print *key* alone. Returns its radius in millimetres, and the height of its middle.
export function showPrint(key, onBed) {
  const turnedSoFar = state.viewing === key && !onBed && !bed.visible ? pivot.quaternion.clone() : null;
  stopTurning();
  const around = pieceBox(key), size = around.getSize(new THREE.Vector3());
  copyAll(pieceOf(key), around.getCenter(new THREE.Vector3()));
  radius = size.length() / 2;
  pivot.position.set(0, onBed ? size.y / 2 : radius, 0);
  pivot.quaternion.identity();
  if (onBed && rig.prints[key].flipped) pivot.quaternion.setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI);
  if (turnedSoFar) pivot.quaternion.copy(turnedSoFar);
  bed.visible = onBed; world.visible = false;
  scene.add(pivot);
  Object.assign(state, { turning: rig.prints[key].part, viewing: key, onBed });
  began = situation();
  return { radius: (onBed ? Math.max(radius, BED * MM * 0.62) : radius) / MM, height: pivot.position.y / MM };
}
export function startTurning(id) {
  stopTurning();
  const group = GROUPS.get(id), shown = [];
  scene.updateMatrixWorld(true);
  (function walk(o) {
    if (!o.visible || LEFT_BEHIND.has(o.userData.compId)) return;
    if (o.isMesh || o.isLine) shown.push(o);
    o.children.forEach(walk);
  })(group);
  const around = new THREE.Box3(), one = new THREE.Box3();
  shown.forEach((o) => around.union(one.setFromObject(o)));
  const middle = around.getCenter(new THREE.Vector3());
  radius = around.getSize(new THREE.Vector3()).length() / 2;
  copyAll(shown, middle);
  // Out of the camera's sight, with the wires that end on it. Nothing else about them changes.
  const inside = (name) => { let o = pins[name]; while (o && o !== group) o = o.parent; return Boolean(o); };
  const cut = new Set(wires.filter((w) => inside(w.from) || inside(w.to)));
  group.traverse((o) => hidden.push(o));
  cut.forEach((w) => hidden.push(w.mesh));
  jackets().filter((j) => j.wires.some((w) => cut.has(w))).forEach((j) => hidden.push(j.mesh));
  hidden.forEach((o) => o.layers.disable(0));
  // Raised until the ball it sweeps through is clear of the desk and of everything under or beside it.
  let top = 0;
  interactables.forEach((o) => {
    if (!objectVisible(o) || !(o.layers.mask & 1) || o.userData.compId === 'desk') return;
    one.setFromObject(o);
    const dx = Math.max(one.min.x - middle.x, middle.x - one.max.x, 0), dz = Math.max(one.min.z - middle.z, middle.z - one.max.z, 0);
    if (Math.hypot(dx, dz) < radius) top = Math.max(top, one.max.y);
  });
  pivot.position.set(middle.x, Math.max(middle.y, top + radius + 4 * MM), middle.z);
  pivot.quaternion.identity();
  scene.add(pivot);
  state.turning = id;
  began = situation();
  return new THREE.Box3().setFromCenterAndSize(pivot.position.clone().divideScalar(MM), new THREE.Vector3().setScalar(2 * radius / MM / Math.sqrt(3)));
}
export function stopTurning() {
  if (!state.turning) return;
  scene.remove(pivot);
  copies.forEach((o) => { pivot.remove(o); [o.material].flat().forEach((m) => m.dispose()); });
  hidden.forEach((o) => o.layers.enable(0));
  copies = []; originals = []; hidden = []; glide = null; pointers.clear();
  world.visible = true; bed.visible = false; state.viewing = null;
  controls.enabled = true;
  state.turning = null;
  invalidate();
}

// --- The three angles, about the axes of the orb: X across the phone, Y along it and Z upright. ---
const euler = new THREE.Euler(0, 0, 0, 'YZX'), AXIS = { x: 'x', y: 'z', z: 'y' };
export const onTurn = { callback: () => {} };
const turned = () => { onTurn.callback(); invalidate(); };
export function angles() {
  euler.setFromQuaternion(pivot.quaternion, 'YZX');
  return Object.fromEntries(Object.entries(AXIS).map(([name, key]) => [name, Math.round(THREE.MathUtils.radToDeg(euler[key])) || 0]));
}
export function setAngle(name, degrees) {
  glide = null;
  euler.setFromQuaternion(pivot.quaternion, 'YZX');
  euler[AXIS[name]] = THREE.MathUtils.degToRad(degrees);
  pivot.quaternion.setFromEuler(euler);
  turned();
}
function turnTo(quaternion) {
  if (reducedMotion()) { pivot.quaternion.copy(quaternion); turned(); return; }
  glide = { from: pivot.quaternion.clone(), to: quaternion, t: 0 };
  invalidate();
}
export const resetTurn = () => turnTo(new THREE.Quaternion());
// Turns it as a hand would, seen from the camera: *right* and *down* in radians.
const step = new THREE.Quaternion(), way = new THREE.Vector3();
export function turnBy(right, down) {
  glide = null;
  pivot.quaternion.premultiply(step.setFromAxisAngle(way.set(0, 1, 0).applyQuaternion(camera.quaternion), right));
  pivot.quaternion.premultiply(step.setFromAxisAngle(way.set(1, 0, 0).applyQuaternion(camera.quaternion), down)).normalize();
  turned();
}
// Shows one side of the part squarely to the camera. The phone's front is its screen; every other part's front faces the user.
const V = (x, y, z) => new THREE.Vector3(x, y, z);
export function showFace(name) {
  const own = state.turning === 'phone' ? phone.getWorldQuaternion(new THREE.Quaternion()) : new THREE.Quaternion();
  const [front, up] = (state.turning === 'phone' ? [V(0, 1, 0), V(0, 0, -1)] : [V(0, 0, 1), V(0, 1, 0)]).map((v) => v.applyQuaternion(own));
  const right = up.clone().cross(front), back = front.clone().negate();
  const [out, above] = { front: [front, up], back: [back, up], right: [right, up], left: [right.clone().negate(), up], top: [up, back], bottom: [up.clone().negate(), front] }[name];
  const frame = (z, y) => new THREE.Matrix4().makeBasis(y.clone().cross(z), y, z);
  const toCamera = camera.position.clone().sub(pivot.position).normalize();
  const y = V(0, 1, 0).applyQuaternion(camera.quaternion), x = y.clone().cross(toCamera).normalize();
  const goal = new THREE.Matrix4().makeBasis(x, toCamera.clone().cross(x), toCamera).multiply(frame(out, above).transpose());
  turnTo(new THREE.Quaternion().setFromRotationMatrix(goal));
}
// Moves a quick view along. Returns whether it is still going.
export function stepTurn(dt) {
  if (!glide) return false;
  glide.t = Math.min(1, glide.t + dt / 0.35);
  pivot.quaternion.slerpQuaternions(glide.from, glide.to, 1 - (1 - glide.t) ** 3);
  if (glide.t === 1) glide = null;
  onTurn.callback();
  return true;
}

// --- Dragging: on the part it turns the part, beside it the camera orbits as always. Two fingers zoom. ---
const ray = new THREE.Raycaster(), at = new THREE.Vector2(), pointers = new Map();
export function overPart(e) {
  if (!state.turning || (state.viewing && state.onBed)) return false;   // on the printer it lies still, and the camera goes round it
  ray.setFromCamera(at.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1), camera);
  return ray.intersectObjects(copies.filter((o) => o.isMesh), false).length > 0;
}
const spread = () => { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
// Heard before the camera's own controls, which are switched off for as long as the part is held.
container.addEventListener('pointerdown', (e) => {
  if (!state.turning || (!pointers.size && !overPart(e))) return;
  controls.enabled = false;
  pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
  e.target.setPointerCapture?.(e.pointerId);
}, true);
container.addEventListener('pointermove', (e) => {
  const held = pointers.get(e.pointerId);
  if (!held) return;
  const before = pointers.size > 1 ? spread() : 0, dx = e.clientX - held.x, dy = e.clientY - held.y;
  Object.assign(held, { x: e.clientX, y: e.clientY });
  if (pointers.size > 1) dollyBy(THREE.MathUtils.clamp(before / Math.max(1, spread()), 0.8, 1.25)); else turnBy(dx * 0.01, dy * 0.01);
}, true);
['pointerup', 'pointercancel'].forEach((type) => container.addEventListener(type, (e) => {
  if (pointers.delete(e.pointerId) && !pointers.size) controls.enabled = true;
}, true));
// For the browser checks.
export const turning = () => ({ id: state.turning, copies: copies.length, hidden: hidden.length, radius: radius / MM, position: pivot.position.clone().divideScalar(MM), quaternion: pivot.quaternion.clone(), group: pivot });
