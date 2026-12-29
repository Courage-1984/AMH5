// The path of every wire and cable in each rig, as corner points in millimetres.
import * as THREE from 'three';
import { state } from './state.js';
import { esp, pathBBoard, pathCBoard } from './bench.js';
import { mixer } from './audio.js';
import { controlBoard } from './controls.js';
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

const BOARDS = [[/^(r1|c1)\./, pathBBoard], [/^(r[2-4]|d\d)\./, pathCBoard], [/^(r[5-7]|sw\d|led1|sync)\./, controlBoard], [/^r[89]\./, mixer]];
export const boardOf = (end) => BOARDS.find(([pattern]) => pattern.test(end))?.[1] ?? null;
export const isSensor = (end) => /^(mems|piezo)\./.test(end);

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

// From the ESP32-S3 over its board to the button strip. Each wire has its own height, so none touch.
const BUTTON_LEVEL = { GND_BTN: 0, GND_SYNC: 1, PULSE: 0, LED: 1, BTN_MARK: 2, BTN_SYNC: 3 };
function toButtons(name, a, b) {
  const y = esp.position.y + 6.8 + 1.5 * BUTTON_LEVEL[name];
  if (name === 'GND_SYNC') return [[a, V(a.x, y, a.z), V(b.x, y, b.z), b], 5];
  const knee = name === 'GND_BTN' ? b.x : b.x + 5;
  return [[a, V(a.x - 1.5, y, a.z), V(knee, y, a.z), V(b.x, y, b.z), b], 5];
}
// The two conductors of a lead run one above the other: signal on top, ground below.
const levelOf = (end) => (/sleeve|gnd/.test(end) ? 1 : 3.4);
// Phone sound, from the 3.5 mm plug to the audio box (or by way of the mixer board).
function phoneLead(w, a, b, cradled) {
  const y = levelOf(w.to), toBox = cradled ? 1 : -1, end = [V(b.x + toBox * 12, b.y, b.z), b];
  if (w.to.startsWith('umc')) {
    const second = w.to.includes('in2'), z = a.z + toBox * (second ? 9 : 17);
    const x = toBox * (second ? -135 : -155) + (cradled ? 0 : 10);
    return [[a, V(a.x, y, z), V(x, y, z), V(x, y, b.z), ...end], 8];
  }
  const corridor = cradled ? -158 : 128;
  if (w.to.startsWith('r')) return [[a, V(a.x, y, b.z), V(b.x + toBox * 22, y, b.z), V(b.x + toBox * 9, 11, b.z), V(b.x, 11, b.z), b], 5];
  if (w.from.startsWith('r')) {
    return [[a, V(a.x, 11, a.z), V(a.x - toBox * 9, 11, a.z), V(a.x - toBox * 22, y, a.z), V(corridor, y, a.z), V(corridor, y, b.z), ...end], 5];
  }
  const z = toBox * 258;   // past the mixer board
  return [[a, V(a.x, y, z), V(corridor, y, z), V(corridor, y, b.z), ...end], 8];
}
function syncLead(w, a, b, cradled) {
  if (cradled) return [[a, V(a.x - 12, a.y, a.z), V(b.x + 14, b.y, b.z), b], 8];
  const y = levelOf(w.to), x = a.x - 20;   // round the front of the phone
  return [[a, V(x, a.y, a.z), V(x, y, a.z + 50), V(x, y, 130), V(170, y, 130), V(170, y, b.z), V(b.x - 12, b.y, b.z), b], 8];
}
// Piezo leads leave the bay between the two buttons, where no finger goes.
function overStrip(w, a, b) {
  const ground = w.from === 'r1.2', y = ground === w.to.startsWith('umc') ? 22 : 24.4, z = ground ? 61.2 : 59;
  const out = [V(-97, y, z), V(-128, y, z)];
  if (w.to.startsWith('umc')) out.push(V(-170, y - 11, 50), V(b.x + 12, b.y, b.z)); else out.push(V(b.x, b.y + 9, b.z));
  if (w.from === 'c1.2') return [[a, V(a.x, a.y - 2.6, a.z), V(-92.5, a.y - 2.6, a.z), V(-93.5, y, a.z), ...out, b], 5];
  return [[a, V(a.x - 4, y, a.z), ...out, b], 5];
}
const USB_RUN = { cradle: { USB_UMC: -425, USB_AUDIO: -338, USB_UCA: -320 }, bench: { USB_UMC: 435, USB_AUDIO: 275, USB_UCA: 330 } };

// Points of the wire from pin a to pin b in the current rig, already rounded.
export function route(w, a, b) {
  const cradled = state.rig === 'cradle', { name } = w.net;
  if (name === 'USB_DATA') {
    const start = cradled ? V(usbX, a.y, -44) : V(a.x, a.y, -152);   // clear the board before dropping to the desk
    return fillet([a, start, V(a.x, 2.3, start.z - 32), V(-135, 2.3, b.z), V(b.x - 24, b.y, b.z), b], 14);
  }
  const run = USB_RUN[cradled ? 'cradle' : 'bench'][name];
  if (run) return fillet([a, V(run, a.y, a.z), V(run, 2.3, a.z - 60), V(run, 2.3, b.z), V(b.x + Math.sign(run) * 14, b.y, b.z), b], 14);
  if (name === 'AUDIO_OUT') {
    const out = Math.sign(a.z);
    if (cradled) return fillet([a, V(a.x, a.y, a.z + 12), V(a.x, 10, anchorZ - 4), V(a.x, 8, anchorZ + 10), V(b.x, b.y, anchorZ + 36), b], 12);
    return fillet([a, V(a.x, a.y, a.z + out * 14), V(a.x + 6, 3, a.z + out * 42), V(b.x, b.y, b.z - out * 20), b], 14);
  }
  // Joints on the same board are linked on its solder side.
  const board = boardOf(w.from);
  if (board && board === boardOf(w.to)) return fillet([a, V(a.x, a.y - 2.6, a.z), V(b.x, b.y - 2.6, b.z), b], 1);
  if (w.from.startsWith('esp32') && boardOf(w.to) === controlBoard) return fillet(...toButtons(name, a, b));
  if (w.net.path === 'audio') return fillet(...phoneLead(w, a, b, cradled));
  if (w.from.startsWith('sync_plug')) return fillet(...syncLead(w, a, b, cradled));
  if (board === pathBBoard && cradled) return fillet(...overStrip(w, a, b));
  if (w.to.startsWith('umc')) return fillet([a, V(a.x + 3, a.y + (levelOf(w.to) > 1 ? 19 : 16.6), a.z), V(b.x - 40, b.y - 4, b.z), V(b.x - 12, b.y, b.z), b], 6);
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
