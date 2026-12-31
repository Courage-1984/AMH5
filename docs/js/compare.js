// The same phone three times, side by side: in the printed cradle, on the foam and on the bare desk, all with the same push of the motor.
// Each is a set of copies on a stage of its own; the rig itself is only hidden, so nothing about it changes.
import * as THREE from 'three';
import { interactables, objectVisible } from './registry.js';
import { invalidate, scene } from './stage.js';
import { state } from './state.js';
import { MM, world } from './units.js';
import { group } from './parts.js';
import { painted } from './textures.js';
import { applyLayout } from './rig.js';
import { applyVisualState } from './visual.js';
import { desk } from './bench.js';
import { cradle } from './cradle.js';
import { phoneAssembly } from './phone.js';
import { plainCopy } from './turn.js';
import { FACTS, SWING, swingOf } from './vibration.js';

export const APART = 135;   // millimetres from one phone to the next
const PHONE = /^(phone|phone_(cameras|port|speaker|mics|buttons)|sim_tray|mems|piezo|mount_tape)$/;
const within = (group) => (o) => { for (; o; o = o.parent) if (o === group) return true; return false; };
const UNDER = { cradle: within(cradle), foam: (o) => /^(foam|cloth)$/.test(o.userData.compId), desk: () => false };   // what it lies on
const percent = ([low, high]) => { const [a, b] = [low, high].map((v) => Math.max(0.1, v * 100)); return a.toFixed(a < 1 ? 1 : 0) === b.toFixed(b < 1 ? 1 : 0) ? `${b.toFixed(0)} %` : `${a.toFixed(a < 1 ? 1 : 0)} to ${b.toFixed(b < 1 ? 1 : 0)} %`; };
export const KINDS = {
  cradle: { name: 'Cradle', line: `${percent(FACTS.passed.cradle)} of the push gets through`, mark: 'Calculated' },
  foam: { name: 'Foam', line: `${percent(FACTS.passed.foam)} of the push gets through`, mark: 'Calculated' },
  desk: { name: 'Desk', line: 'It rubs and rattles', mark: 'Cannot be calculated: made up' }
};

const stage = group(new THREE.Scene());
stage.scale.setScalar(MM);
let phones = [];   // { kind, mover, home, turn }
// A sign that lies on the desk in front of each one.
function sign({ name, line, mark }, warn) {
  const c = document.createElement('canvas'); c.width = 1040; c.height = 330;
  const g = c.getContext('2d');
  g.textAlign = 'center'; g.textBaseline = 'middle';
  [[name, 78, 'bold 92px Inter, sans-serif', '#cdd6f4'], [line, 186, '500 54px Inter, sans-serif', '#cdd6f4'], [mark, 268, '500 48px Inter, sans-serif', warn ? '#f9e2af' : '#a6adc8']].forEach(([text, y, font, ink]) => { g.font = font; g.fillStyle = ink; g.fillText(text, 520, y, 1030); });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(130, 41), new THREE.MeshBasicMaterial({ map: painted(c), transparent: true, depthWrite: false, toneMapped: false }));
  mesh.rotation.x = -Math.PI / 2;
  return mesh;
}
function copyOf(o, parent, back) {
  const copy = o.clone(false);
  copy.material = Array.isArray(o.material) ? o.material.map(plainCopy) : plainCopy(o.material);
  copy.layers.set(0); copy.matrixAutoUpdate = false;
  copy.matrix.multiplyMatrices(back, o.matrixWorld);
  parent.add(copy);
}
// Lays out each rig in turn, copies what belongs to it, and puts everything back. Nothing is drawn meanwhile.
function build() {
  const { rig: own, focus, missing, shellOpacity, showArrows } = state;
  Object.assign(state, { focus: null, missing: null, shellOpacity: 1, showArrows: false });
  phones = Object.keys(KINDS).map((kind, i) => {
    state.rig = kind; applyLayout(); applyVisualState(); world.updateMatrixWorld(true);
    const place = group(stage, (i - 1) * APART), mover = group(place), back = new THREE.Matrix4().copy(world.matrixWorld).invert(), home = phoneAssembly.position.clone(), turn = phoneAssembly.quaternion.clone();
    const phoneBack = new THREE.Matrix4().copy(phoneAssembly.matrixWorld).invert();
    mover.position.copy(home); mover.quaternion.copy(turn);
    interactables.filter((o) => !o.userData.net && objectVisible(o)).forEach((o) => {
      const { compId } = o.userData;
      if (PHONE.test(compId)) copyOf(o, mover, phoneBack); else if (UNDER[kind](o)) copyOf(o, place, back);
    });
    const board = sign(KINDS[kind], kind === 'desk');
    board.position.set(0, 0.6, 132); place.add(board);
    return { kind, mover, home, turn };
  });
  Object.assign(state, { rig: own, focus, missing, shellOpacity, showArrows });
  applyLayout(); applyVisualState();
  const mat = desk.clone(false); mat.position.copy(desk.position); mat.visible = true; stage.add(mat);   // the desk itself is hidden while the camera is below it
}
export function openStage() {
  if (state.compare) return;
  if (!phones.length) build();
  state.compare = true;
  world.visible = false; scene.add(stage);
  invalidate();
}
export function closeStage() {
  if (!state.compare) return;
  state.compare = false;
  world.visible = true; scene.remove(stage);
  invalidate();
}
// *swing* runs from -1 to 1. On the desk the push is partly held back, and a rattle, which is made up, comes on top.
const away = new THREE.Vector3(), tilt = new THREE.Quaternion();
export function moveStage(swing) {
  if (!state.compare) return;
  phones.forEach(({ kind, mover, home, turn }) => {
    const jitter = kind === 'desk' ? 0.22 * Math.sin(swing * 23) * (1 - swing * swing) : 0;
    swingOf(kind, SWING * (kind === 'desk' ? 0.55 * swing + jitter : swing), away, tilt);
    mover.position.copy(home).add(away.applyQuaternion(turn)); mover.position.y += Math.abs(jitter);
    mover.quaternion.copy(turn).multiply(tilt);
  });
}
export const comparing = () => phones.map(({ kind, mover, home, turn }) => ({ kind, moved: mover.position.clone().sub(home), turned: turn.angleTo(mover.quaternion), copies: mover.children.length }));   // for the browser checks
