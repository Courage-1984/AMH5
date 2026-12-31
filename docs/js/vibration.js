// How the phone moves while its motor swings: slowly enough to follow, and many times larger than it is. The way it moves is
// calculated by isolation.py and comes with the page's data (rig.vibration). Nothing of it is typed here, and none of it is measured.
//
// The phone is one stiff piece. The motor sits near its lower end and pushes sideways, so the phone shifts and turns at once: it swings
// about one point near its top edge, which stays still, and the further from that point, the more a place moves.
import * as THREE from 'three';
import { rig } from './data.js';
import { reducedMotion, state } from './state.js';
import { PD, PL, PW, ax, az } from './units.js';
import { add, box, group, mat, metal } from './parts.js';
import { phoneLoop, plate, roundRect, inset } from './outline.js';
import { phone, sensorAxes } from './phone.js';
import { registerComp } from './registry.js';
import { painted } from './textures.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const data = rig.vibration;
export const SWING = 2.5;            // millimetres that the accelerometer moves to either side in slow motion
const SHOWN_HZ = 0.75;
// What the visitor is told about it: for the 1.5 g of the simulated music.
export const LEVEL_G = 1.5;
export const FACTS = {
  real: data.mm_per_g * LEVEL_G, larger: Math.round(SWING / (data.mm_per_g * LEVEL_G) / 10) * 10, slower: Math.round(data.hz / SHOWN_HZ),
  hz: data.hz, still: data.still_point_mm, compared: data.compared, passed: Object.fromEntries(Object.entries(data.rigs).map(([name, { passed }]) => [name, passed]))
};

// --- The movement of the whole phone, in its own directions, for each millimetre that the accelerometer moves sideways ---
// isolation.py counts X from the camera's side, Y towards the port and Z out of the screen; the page's phone has −X, +Z and +Y there.
const turned = ([x, y, z]) => V(-x, z, y);
const MOTIONS = Object.fromEntries(Object.entries(data.rigs).map(([name, { shift, turn }]) => {
  const about = turned(turn);
  return [name, { shift: turned(shift), angle: about.length(), axis: about.clone().normalize(), about }];
}));
// Sets *shift* and *quaternion* for a swing of *mm*. The bare desk has no calculation: there the phone only slides.
export function swingOf(name, mm, shift, quaternion) {
  const m = MOTIONS[name];
  if (!m) { shift.set(-mm, 0, 0); quaternion.identity(); return; }
  shift.copy(m.shift).multiplyScalar(mm);
  quaternion.setFromAxisAngle(m.axis, m.angle * mm);
}
// How far a place on the phone moves, given in the phone's own directions.
export function movedAt(name, mm, at, out = V(0, 0, 0)) {
  const m = MOTIONS[name];
  return m ? out.crossVectors(m.about, at).add(m.shift).multiplyScalar(mm) : out.set(-mm, 0, 0);
}

// --- Its clock ---
let phase = 0;
export const vibrating = () => state.slowMotion || state.compare;
// Moves on by *dt* seconds. Returns how far out the swing is, from -1 to 1. Without motion it stands at its widest.
export function stepVibration(dt) {
  if (!vibrating()) { phase = 0; return 0; }
  if (reducedMotion()) return 1;
  phase += dt * SHOWN_HZ * Math.PI * 2;
  return Math.sin(phase);
}

// --- The motor, opened: drawn to explain how such a motor works. Apple does not show the inside of this one. ---
const motor = rig.phone.taptic_engine, wide = motor.x_max_mm - motor.x_min_mm, long = motor.y_max_mm - motor.y_min_mm, high = PD * 0.5, SHEET = 0.35;
export const motorOpen = group(phone, ax((motor.x_min_mm + motor.x_max_mm) / 2), 0, az((motor.y_min_mm + motor.y_max_mm) / 2));
const steel = metal(0x9399b2);
box(motorOpen, wide, SHEET, long, steel, 0, high / 2 - SHEET / 2, 0);   // the lid towards the screen; the side of the rear glass is open
[-1, 1].forEach((side) => { box(motorOpen, SHEET, high, long, steel, side * (wide - SHEET) / 2, 0, 0); box(motorOpen, wide, high, SHEET, steel, 0, 0, side * (long - SHEET) / 2); });
const TRAVEL = 1.5, WEIGHT = [wide * 0.5, high * 0.52, long * 0.78];
const weight = group(motorOpen, 0, -0.35, 0);
box(weight, ...WEIGHT, mat(0xe5c890, 0.45, 0.3), 0, 0, 0);
[-1, 1].forEach((side) => box(weight, WEIGHT[0] * 0.26, 0.3, WEIGHT[2] * 0.7, mat(side < 0 ? 0xf38ba8 : 0x89b4fa, 0.4, 0.3), side * WEIGHT[0] * 0.2, -WEIGHT[1] / 2 - 0.1, 0));   // its magnets
// The coil lies between the lid and the weight, and stays where it is.
const turns = roundRect(WEIGHT[0] * 0.86, WEIGHT[2] * 0.62, 1.6).map(([x, z]) => V(x, 0, z));
[0, 1, 2].forEach((i) => add(motorOpen, new THREE.TubeGeometry(new THREE.CatmullRomCurve3(turns.map((p) => p.clone().multiplyScalar(1 - i * 0.16)), true), 60, 0.2, 6, true), metal(0xfab387), 0, high / 2 - 0.7, 0));
// A folded spring on each side pushes the weight back to the middle.
const gap = (wide - WEIGHT[0]) / 2 - SHEET, fold = [0, 1, 2, 3, 4, 5].map((i) => V((i / 5 - 0.5) * gap, 0, (i % 2 ? 1 : -1) * WEIGHT[2] * 0.4));
const springs = [-1, 1].map((side) => {
  const g = group(motorOpen, 0, -0.35, 0);
  fold.slice(1).forEach((to, i) => {
    const from = fold[i], leaf = box(g, 0.22, WEIGHT[1] * 0.8, from.distanceTo(to), metal(0xcdd6f4), (from.x + to.x) / 2, 0, (from.z + to.z) / 2);
    leaf.rotation.y = Math.atan2(to.x - from.x, to.z - from.z);
  });
  return { g, side };
});
registerComp(motorOpen, 'taptic');
motorOpen.traverse((o) => { o.castShadow = o.receiveShadow = false; });   // leaves this thin only throw stripes
motorOpen.visible = false;
// *k* from -1 to 1: the weight goes one way while the phone goes the other.
export function moveWeight(k) {
  weight.position.x = k * TRAVEL;
  springs.forEach(({ g, side }) => {
    const wall = side * (wide / 2 - SHEET), edge = weight.position.x + side * WEIGHT[0] / 2;
    g.position.x = (wall + edge) / 2; g.scale.x = Math.abs(wall - edge) / gap;
  });
}
moveWeight(0);

// --- The colour map: how much each place moves, with the accelerometer's own movement as 1 ---
const still = data.still_point_mm, perMm = MOTIONS.cradle.angle;   // the movement grows with the distance from the still point
const howMuch = (x, y) => Math.hypot(x - still[0], y - still[1]) * perMm;
export const MOST = Math.max(...[[0, 0], [PW, 0], [0, PL], [PW, PL]].map(([x, y]) => howMuch(x, y)));
// One hue from dark to light: the more, the lighter.
export const RAMP = ['#1e1e2e', '#4a3440', '#8a5450', '#c98468', '#fab387', '#fde4cf'];
const PX = 8, MARGIN = 0.4;
function mapFace(front) {
  const c = document.createElement('canvas'); c.width = Math.round(PW * PX); c.height = Math.round(PL * PX);
  const g = c.getContext('2d'), X = (x) => (front ? PW - x : x);
  g.scale(PX, PX);
  const shade = g.createRadialGradient(X(still[0]), still[1], 0, X(still[0]), still[1], MOST / perMm);
  RAMP.forEach((colour, i) => shade.addColorStop(i / (RAMP.length - 1), colour));
  g.fillStyle = shade; g.fillRect(0, 0, PW, PL);
  const text = (words, x, y, size = 3.6, ink = '#cdd6f4', align = 'center') => {
    g.font = `600 ${size}px Inter, sans-serif`; g.textAlign = align; g.textBaseline = 'middle';
    g.lineWidth = size * 0.28; g.strokeStyle = 'rgba(17, 17, 27, 0.85)'; g.lineJoin = 'round'; g.strokeText(words, x, y); g.fillStyle = ink; g.fillText(words, x, y);
  };
  g.strokeStyle = 'rgba(205, 214, 244, 0.6)'; g.lineWidth = 0.35;
  [0.25, 0.5, 0.75, 1, 1.25].forEach((v) => {
    g.setLineDash(v === 1 ? [] : [2, 1.6]); g.beginPath(); g.arc(X(still[0]), still[1], v / perMm, 0, Math.PI * 2); g.stroke();
    text(`${v}×`, X(still[0]), still[1] + v / perMm, v === 1 ? 4.2 : 3.4);
  });
  g.setLineDash([]);
  // Where nothing moves, and where the sensors sit.
  g.fillStyle = '#a6e3a1'; g.beginPath(); g.arc(X(still[0]), still[1], 1.5, 0, 7); g.fill();
  text('Stays still', X(still[0]), still[1] - 5.2, 4.2, '#a6e3a1');
  const { mems, piezo } = rig.placement;
  g.lineWidth = 0.6; g.strokeStyle = '#11111b';
  g.strokeRect(Math.min(X(mems.x_min_mm), X(mems.x_max_mm)), mems.y_min_mm, mems.x_max_mm - mems.x_min_mm, mems.y_max_mm - mems.y_min_mm);
  g.beginPath(); g.arc(X(piezo.x_mm), piezo.y_mm, piezo.diameter_mm / 2, 0, 7); g.stroke();
  if (front) { text('Accelerometer', X((mems.x_min_mm + mems.x_max_mm) / 2), mems.y_min_mm - 3.4, 3.2); text('Piezo', X(piezo.x_mm), piezo.y_mm - piezo.diameter_mm / 2 - 3.4, 3.2); }
  return painted(c);
}
export const motionMaps = [1, -1].map((side) => {
  const face = plate(inset(phoneLoop, MARGIN), 0.02), { position } = face.attributes, uv = new Float32Array(position.count * 2);
  for (let i = 0; i < position.count; i++) { uv[i * 2] = (side > 0 ? position.getX(i) + PW / 2 : PW / 2 - position.getX(i)) / PW; uv[i * 2 + 1] = 0.5 - position.getZ(i) / PL; }
  face.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  const mesh = add(phone, face, new THREE.MeshBasicMaterial({ toneMapped: false }), 0, side * (PD / 2 + 0.06), 0);
  mesh.userData.compId = 'phone_map'; mesh.visible = false;
  return { mesh, front: side > 0 };
});
// Painted when it is first shown.
export function showMap(on) {
  motionMaps.forEach(({ mesh, front }) => { if (on && !mesh.material.map) { mesh.material.map = mapFace(front); mesh.material.needsUpdate = true; } mesh.visible = on; });
}
export const legendColours = `linear-gradient(90deg, ${RAMP.join(', ')})`;

// --- What the accelerometer feels, on its own three arrows ---
const arrows = sensorAxes.children.filter((o) => o.setLength), signs = sensorAxes.children.filter((o) => o.isSprite), LONG = 12;
const across = rig.placement.sensor_to_phone[0].map(Math.abs);   // how much of a sideways push each of its axes takes
export function feelArrows(k) {
  arrows.forEach((arrow, i) => {
    const length = k === null ? LONG : 5 + 13 * across[i] * Math.abs(k);
    arrow.setLength(length, 3, 2); signs[i].position.setLength(length + 2);
  });
}

// --- "See it work": six places, from the motor to the laptop ---
// *names*: the parts that are named in the scene. *show*: the settings that a place brings. *view*: the camera of a named view; otherwise *box* is what has to be in sight, on the phone.
const rear = (x, y, up = 0) => V(ax(x), -PD / 2 - up, az(y)), near = (n) => Number(n.toFixed(n < 0.1 ? 3 : 1));
const path = [[0, { turn: 40, tilt: 8, zoom: 1.5 }]];
const setup = () => rig.audio_setups[state.audio];
export const ACTS = {
  motor: { name: 'The motor', names: ['taptic'], line: 'A weight swings from side to side. Drawn to explain, not Apple’s design.', facts: () => [`About ${wide} × ${long} mm`, `${FACTS.hz} times a second`, `Shown ${FACTS.slower}× slower`],
    show: { phoneOnly: true, xrayMode: true, motorOpen: true, slowMotion: true, showSensors: false }, from: [-0.25, -1, 0.42], box: [rear(motor.x_min_mm - 7, motor.y_min_mm - 7), rear(motor.x_max_mm + 5, motor.y_max_mm + 6)], drawing: 'sensor-placement' },
  swing: { name: 'The phone moves', names: [], line: 'It goes the other way, as one stiff piece. Its foam lets it.', facts: () => [`Really ${near(FACTS.real)} mm`, `Shown ${FACTS.larger}× larger`, 'Calculated'],
    show: { slowMotion: true }, view: 'phone' },
  map: { name: 'Who moves most', names: [], line: 'The lower end moves most. One point near the top stays still.', facts: () => [`Bottom edge ${near(FACTS.compared.bottom)}× the middle`, `Still: ${Math.round(still[1])} mm from the top`],
    show: { slowMotion: true, motionMap: true, showArrows: false }, view: 'phone' },
  axes: { name: 'Three directions', names: ['mems'], line: 'The accelerometer feels it along its Y arrow, across the phone.', facts: () => [`${rig.sensors[rig.default_sensor].odr_hz.toLocaleString('en-GB')} readings a second`, `${near(FACTS.compared.mems)}× the middle`],
    show: { phoneOnly: true, showSensors: true, showArrows: true, slowMotion: true }, view: 'sensors' },
  piezo: { name: 'The piezo disc', names: ['piezo'], line: 'It turns quick shakes into a voltage, and marks each start.', facts: () => [`${(rig.piezo_audio.sample_rate_hz / 1000)} kHz`, state.paths.C || setup().piezo_input_ohms >= 1e6 ? 'Whole haptic band' : 'Starts only'],
    show: { phoneOnly: true, showSensors: true, showArrows: false, slowMotion: true }, from: [0.35, -1, 0.5], box: [rear(10, 106, 4), rear(50, 144)] },
  record: { name: 'To the laptop', names: [], line: 'Motion, piezo and the phone’s sound arrive side by side.', facts: () => ['Simulated here', 'Nothing is recorded yet'],
    show: {}, view: 'laptop', events: [[1.2, 'take']] }
};
export const ACT_NAMES = Object.keys(ACTS);
export const actScene = (name) => ({ seconds: name === 'record' ? 7 : 5, path, events: ACTS[name].events });
// Where the camera goes for a place that has no view of its own: the corners to keep in sight, and the side to look from.
export function placeOfAct(name) {
  const { box: [a, b], from } = ACTS[name], points = [];
  phone.updateWorldMatrix(true, false);
  [a.x, b.x].forEach((x) => [a.y, b.y].forEach((y) => [a.z, b.z].forEach((z) => points.push(phone.localToWorld(V(x, y, z))))));
  const way = V(...from).applyQuaternion(phone.getWorldQuaternion(new THREE.Quaternion()));
  way.z = Math.abs(from[2]) * Math.sign(way.y) * (state.rig === 'cradle' ? 1 : -1);
  return { points, from: way };
}
