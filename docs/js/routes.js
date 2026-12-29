// The path of every wire and cable in each rig, as corner points in millimetres.
import * as THREE from 'three';
import { state } from './state.js';
import { pathBBoard, pathCBoard } from './bench.js';
import { anchorZ, lanes, plug, usbX } from './cradle.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);

// Round the corners of a polyline with true arcs of *radius*, or less where a segment is too short.
export function fillet(corners, radius) {
  const c = corners.filter((p, i) => i === 0 || p.distanceTo(corners[i - 1]) > 0.01);
  const out = [c[0]], length = c.map((p, i) => (i ? p.distanceTo(c[i - 1]) : 0));
  // Each corner needs radius × tan(half its turn) of both segments; the two corners of a segment share it.
  const need = c.map((p, i) => {
    if (i === 0 || i === c.length - 1) return 0;
    const turn = p.clone().sub(c[i - 1]).angleTo(c[i + 1].clone().sub(p));
    return radius * Math.tan(turn / 2);
  });
  for (let i = 1; i < c.length - 1; i++) {
    const cut = need[i] * Math.min(1, length[i] / (need[i - 1] + need[i]), length[i + 1] / (need[i] + need[i + 1]));
    if (!(cut > 1e-3)) { out.push(c[i]); continue; }
    const back = c[i - 1].clone().sub(c[i]).normalize(), on = c[i + 1].clone().sub(c[i]).normalize();
    const start = c[i].clone().addScaledVector(back, cut), end = c[i].clone().addScaledVector(on, cut);
    const turn = Math.PI - back.angleTo(on), r = cut / Math.tan(turn / 2);
    const centre = c[i].clone().addScaledVector(back.clone().add(on).normalize(), r / Math.cos(turn / 2));
    const from = start.clone().sub(centre), to = end.clone().sub(centre), steps = Math.max(2, Math.ceil(turn / 0.12));
    for (let k = 0; k <= steps; k++) {
      const a = k / steps * turn;
      const p = centre.clone().addScaledVector(from, Math.sin(turn - a) / Math.sin(turn)).addScaledVector(to, Math.sin(a) / Math.sin(turn));
      if (p.distanceTo(out.at(-1)) > 1e-4) out.push(p);
    }
  }
  if (c.at(-1).distanceTo(out.at(-1)) > 1e-4) out.push(c.at(-1)); else out[out.length - 1] = c.at(-1);
  return out;
}
// How high each jumper of Path C rises, so that they pass over each other.
const JUMPER_HEIGHT = { '3V3_C': 18, ADC: 27, GND_C: 36 };
// A short jumper wire: up out of one joint and down into the other in a single arch.
function arch(a, b, height) {
  const span = Math.hypot(a.x - b.x, a.z - b.z), lift = Math.min(height / 0.75, 0.019 * span * span);
  const top = Math.max(a.y, b.y) + lift;
  return new THREE.CubicBezierCurve3(a, V(a.x, top, a.z), V(b.x, top, b.z), b).getPoints(48);
}

export const boardOf = (end) => (/^[rcd]\d\./.test(end) ? (/^(r1|c1)\./.test(end) ? pathBBoard : pathCBoard) : null);
const isSensor = (end) => /^(mems|piezo)\./.test(end);

// Heights of the sensor wires inside the cavity, measured from the connector: wires that swap places pass at different levels.
const CAVITY_LEVEL = { 'mems.SDO': 0, 'mems.VIN': -1.35, 'piezo.ceramic': -1.35, 'piezo.brass': -1.35 };
const LANE = { 'mems.GND': 0, 'mems.SDO': 1, 'mems.SCL': 2, 'mems.SDA': 3, 'mems.CS': 4 };
// Out of the sensor, across the cavity, through the connector and along the bay to the pin.
function throughCradle(end, s, pin) {
  const z = plug.z[end], level = plug.y + (CAVITY_LEVEL[end] ?? 1.35), piezo = end.startsWith('piezo');
  const points = piezo ? [s, V(s.x - 0.5, level, s.z), V(-30, level, z)] : [s, V(s.x - 1, level, s.z - 0.6), V(plug.xIn + 7, level, z)];
  points.push(V(plug.xIn + 2, plug.y, z), V(plug.xOut - 0.5, plug.y, z));
  if (end in LANE) {
    const x = lanes.x - LANE[end] * lanes.pitch;
    points.push(V(x, plug.y, z), V(x, lanes.y, z - 10), V(x, lanes.y, pin.z + 11), V(pin.x, lanes.y, pin.z));
  } else if (end === 'mems.VIN') points.push(V(plug.xOut - 5.2, plug.y, z), V(plug.xOut - 5.2, pin.y + 8.5, (z + pin.z) / 2), V(pin.x, pin.y + 8.5, pin.z));
  else {   // piezo wires turn towards the small board; on Path C the brass wire passes above the other
    const brass = end === 'piezo.brass', x = plug.xOut - (brass ? 4.6 : 6.6), y = pin.y + (brass && state.paths.C ? 14 : 6);
    points.push(V(x, plug.y, z), V(x, y, z + 8), V(pin.x, y, pin.z));
  }
  return [[...points, pin], 5];
}
// From a sensor on the upturned phone, over its edge, along the desk and up into the breadboard.
const DESK_LEVEL = { 'mems.GND': 0, 'mems.SCL': 1, 'mems.SDO': 1, 'mems.VIN': 0, 'mems.SDA': 2, 'mems.CS': 3 };
function overPhone(end, s, pin) {
  const rear = s.y - 2.9;   // the rear glass
  if (end.startsWith('mems.')) {
    const y = 0.6 + 1.1 * DESK_LEVEL[end], z = s.z + 3;
    return [[s, V(s.x - 1, s.y + 7, s.z + 1.5), V(-54, rear, z), V(-72, y, z), V(-106, y, pin.z), V(-124, pin.y + 8, pin.z), V(pin.x, pin.y + 8, pin.z), pin], 7];
  }
  const lead = end === 'piezo.brass' ? 1 : 0;
  if (pin.x > 0) return [[s, V(s.x + 1, s.y + 7, s.z), V(54, rear, s.z), V(70, 0.6, (s.z + pin.z) / 2), V(76, 0.6, pin.z), V(pin.x - 9, pin.y + 10, pin.z), V(pin.x, pin.y + 10, pin.z), pin], 5];
  // To Path C the leads pass over the accelerometer board, clear of its wires.
  const z = -31 - 2.2 * lead, y = pin.y + 10;
  const last = lead ? [V(-76, 0.6, z + 8), V(pin.x, 0.6, pin.z - 20), V(pin.x, y, pin.z - 9)]
    : [V(-68, 0.6, z + 10), V(pin.x + 14, 0.6, pin.z - 8), V(pin.x + 9, y, pin.z)];
  return [[s, V(s.x - 1, s.y + 7, s.z + 1.5), V(-20, s.y + 7, z), V(-54, rear, z), ...last, V(pin.x, y, pin.z), pin], 5];
}

// Points of the wire from pin a to pin b in the current rig, already rounded.
export function route(w, a, b) {
  const cradled = state.rig === 'cradle', { name } = w.net;
  if (name === 'USB_DATA') {
    const start = cradled ? V(usbX, a.y, -44) : V(a.x, a.y, -152);   // clear the board before dropping to the desk
    return fillet([a, start, V(a.x, 2.3, start.z - 32), V(-135, 2.3, b.z), V(b.x - 24, b.y, b.z), b], 14);
  }
  if (name === 'USB_AUDIO') {
    const side = Math.sign(a.x), x = side * (Math.max(Math.abs(a.x), Math.abs(b.x)) + 42);
    return fillet([a, V(a.x + side * 12, a.y, a.z), V(x, 2.3, a.z), V(x, 2.3, b.z), V(b.x + side * 14, b.y, b.z), b], 14);
  }
  if (name === 'AUDIO_OUT') {
    const out = Math.sign(a.z);
    if (cradled) return fillet([a, V(a.x, a.y, a.z + 12), V(a.x, 10, anchorZ - 4), V(a.x, 8, anchorZ + 10), V(b.x, b.y, anchorZ + 36), b], 12);
    return fillet([a, V(a.x, a.y, a.z + out * 14), V(a.x + 6, 3, a.z + out * 42), V(b.x, b.y, b.z - out * 20), b], 14);
  }
  // Joints on the same board are linked on its solder side.
  const board = boardOf(w.from);
  if (board && board === boardOf(w.to)) return fillet([a, V(a.x, a.y - 2.6, a.z), V(b.x, b.y - 2.6, b.z), b], 1);
  // C1 covers its own pads, so its output leaves underneath and comes up beside the board.
  if (w.from === 'c1.2') {
    const x = board.position.x + Math.sign(b.x - a.x) * 20, h = b.y + 11;
    return fillet([a, V(a.x, a.y - 2.6, a.z), V(x, a.y - 2.6, a.z), V(x + Math.sign(b.x - a.x), h, a.z), V(b.x, h, b.z), b], 5);
  }
  const end = [w.from, w.to].find(isSensor);
  if (end) {
    const [s, pin] = end === w.from ? [a, b] : [b, a];
    const points = fillet(...(cradled ? throughCradle : overPhone)(end, s, pin));
    return end === w.from ? points : points.reverse();
  }
  return arch(a, b, JUMPER_HEIGHT[name] ?? 12);
}
