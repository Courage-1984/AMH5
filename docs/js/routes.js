// The path of every wire and cable in each rig, as corner points in millimetres.
import * as THREE from 'three';
import { state } from './state.js';
import { esp, pathCBoard } from './bench.js';
import { mixer } from './audio.js';
import { controlBoard } from './controls.js';
import { anchorZ, lanes, usbX } from './cradle.js';
import { PLUG, hub } from './hub.js';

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

const BOARDS = [[/^(hub|hub_[ab]|r1|r1[0-3]|f1|c[1-3]|d[34])\./, hub], [/^(r[2-4]|d[12])\./, pathCBoard], [/^(r[5-7]|r1[45]|sw\d|led1|sync)\./, controlBoard], [/^r[89]\./, mixer]];
export const boardOf = (end) => BOARDS.find(([pattern]) => pattern.test(end))?.[1] ?? null;
export const isSensor = (end) => /^(mems|piezo)\./.test(end);

// Heights of the sensor wires inside the cavity, measured from the plug: wires that swap places pass at different levels.
const CAVITY_LEVEL = { 'mems.SDO': 0, 'mems.VIN': -1.35, 'piezo.ceramic': -1.35, 'piezo.brass': -1.35 };
// The piezo's wires keep above the no-metal zone in the phone's corner until they are past its edge.
const pastCorner = (end) => (end === 'piezo.brass' ? 49.1 : 46.5);
const cavityStart = (end, s, level, z) => (end.startsWith('piezo')
  ? [s, V(s.x - 0.5, level, s.z), V(-22, level, pastCorner(end)), V(-41, level, pastCorner(end))]
  : [s, V(s.x - 1, level, s.z - 0.6), V(-44, level, z)]);
// Out of the sensor, across the cavity and through the plug to its contact on the hub.
function throughCavity(end, s, contact) {
  const y = contact.y + PLUG.rise, back = contact.x + PLUG.back, z = contact.z;
  return [[...cavityStart(end, s, y + (CAVITY_LEVEL[end] ?? 1.35), z), V(back + 1, y, z), V(contact.x + 6, y, z), contact], 5];
}
// On Path C the piezo's wires pass over the hub to their own board, the brass one above the other.
function overHub(end, s, pin) {
  const brass = end === 'piezo.brass', z = hub.position.z + (brass ? 2.6 : 0), y = brass ? 29 : 26;
  return [[...cavityStart(end, s, 12.4, z), V(-49, 12.4, z), V(-66, y, z), V(-98, y, z), V(pin.x, y, pin.z), pin], 5];
}
// From a sensor on the upturned phone, over its edge and down to the hub. Each wire crosses the phone at its own height.
const OVER_LEVEL = { 'mems.GND': 0, 'mems.SDO': 1, 'mems.SCL': 2, 'mems.SDA': 3, 'mems.CS': 4, 'mems.VIN': 5 };
// The piezo's two pass below the ring of magnets, the brass one above the other.
const belowMagnets = (end, s) => {
  const brass = end === 'piezo.brass', over = s.y + (brass ? 13.4 : 11.4), z = brass ? -30.2 : -32.7;
  return [s, V(s.x - 0.5, over, s.z), V(-14, over, z), V(-41, over, z)];
};
function overPhone(end, s, contact) {
  const y = contact.y + PLUG.rise, back = contact.x + PLUG.back, z = contact.z;
  const over = s.y + 1.3 + 1.3 * OVER_LEVEL[end];
  const start = end.startsWith('piezo') ? belowMagnets(end, s) : [s, V(s.x - 1, over, s.z), V(-46, over, z), V(-54, over, z)];
  return [[...start, V(back + 1, y, z), V(contact.x + 6, y, z), contact], 5];
}
// The same on Path C, to the board in front of the hub.
function overPhoneC(end, s, pin) {
  const lead = end === 'piezo.brass' ? 1 : 0, y = pin.y + (lead ? 15 : 10);
  return [[...belowMagnets(end, s), V(-60, y + 8, 2 + 3 * lead), V(pin.x + 9, y, pin.z), V(pin.x, y, pin.z), pin], 5];
}
// From the ESP32-S3 to the hub: in lanes past the board in the cradle, straight across on the bench.
// Ground passes above the others, and 3.3 V below them.
const HUB_LANE = { GND: 0, MISO: 1, SCK: 2, MOSI: 3, CS: 4 };
function toHub(name, a, b, cradled) {
  const y = a.y + ({ GND: 9.2, '3V3': 3.4 }[name] ?? 6.2), up = V(a.x, y, a.z), down = V(b.x, y, b.z);
  if (!cradled || !(name in HUB_LANE)) return [[a, up, down, b], 5];
  const x = lanes.x - HUB_LANE[name] * lanes.pitch;
  return [[a, up, V(x, y, a.z + 11), V(x, y, b.z - (name === 'GND' ? 11 : 0)), down, b], 5];
}

// From the ESP32-S3 over its board to the button strip. Each wire has its own height, so none touch.
const BUTTON_LEVEL = { GND_BTN: 0, GND_SYNC: 1, PULSE: 0, LED: 1, BTN_MARK: 2, BTN_SYNC: 3 };
function toButtons(name, a, b) {
  const y = esp.position.y + 6.8 + 1.5 * BUTTON_LEVEL[name];
  if (name === 'GND_SYNC') return [[a, V(a.x, y, a.z), V(b.x, y, b.z), b], 5];
  const knee = name === 'GND_BTN' ? b.x : b.x + 5;
  // Past both buttons, low enough to leave them in sight.
  if (name === 'BTN_SYNC') return [[a, V(a.x - 1.5, y, a.z), V(knee, y, a.z), V(knee, b.y + 8, a.z + 24), V(knee, b.y + 8, b.z - 6), V(b.x, b.y + 8, b.z), b], 4.2];
  return [[a, V(a.x - 1.5, y, a.z), V(knee, y, a.z), V(b.x, y, b.z), b], 5];
}
// The two conductors of a lead run one above the other: signal on top, ground below.
const levelOf = (end) => (/sleeve|gnd/.test(end) ? 1 : 3.4);
// Phone sound, from the 3.5 mm plug to the audio box (or by way of the mixer board).
function phoneLead(w, a, b, cradled) {
  const y = levelOf(w.to), toBox = cradled ? 1 : -1, end = [V(b.x + toBox * 12, b.y, b.z), b];
  if (w.to.startsWith('umc')) {
    const second = w.to.includes('in2'), z = a.z + toBox * (second ? 9 : 17);
    const x = toBox * (cradled ? (second ? -173 : -193) : (second ? 135 : 155) * -1) + (cradled ? 0 : 10);
    return [[a, V(a.x, y, z), V(x, y, z), V(x, y, b.z), ...end], 8];
  }
  const corridor = cradled ? -196 : 128;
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
// The recorded piezo signal leaves the hub over the electronics bay and between the two buttons, where no finger goes.
// C1 covers its own holes, so its output leaves under the board.
function piezoOut(w, a, b, cradled) {
  const ground = w.from === 'd4.anode', toBox = w.to.startsWith('umc');
  const beside = w.from === 'c1.2' ? [a, V(a.x, a.y - 2.6, a.z), V(hub.position.x - (cradled ? 22.5 : 20.7), a.y - 2.6, a.z)] : [a];
  if (cradled) {
    const y = ground === toBox ? 22 : 24.4, z = ground ? 61.2 : 59;
    const out = [V(-135, y, z), V(-166, y, z)];
    if (toBox) out.push(V(-208, y - 11, 50), V(b.x + 12, b.y, b.z)); else out.push(V(b.x, b.y + 9, b.z));
    return [[...beside, V(-106, y, a.z + (z - a.z) / 2), ...out, b], 5];
  }
  // Round the front of the phone, along the desk.
  const y = levelOf(w.to), x = ground ? -108 : -113, turn = toBox ? 150 : 118;
  const end = toBox ? [V(turn, y, b.z), V(b.x - 12, b.y, b.z)] : [V(turn, y, b.z), V(b.x - 13, b.y + 9, b.z), V(b.x, b.y + 9, b.z)];
  return [[...(beside.length > 1 ? [...beside, V(hub.position.x - (cradled ? 22.5 : 20.7), 13, a.z + 6)] : [a, V(a.x, 13, a.z)]), V(x, 13, 0), V(x, y, 16), V(x, y, 112), V(turn, y, 112), ...end, b], 4.2];
}
const USB_RUN = { cradle: { USB_UMC: -463, USB_AUDIO: -376, USB_UCA: -358 }, bench: { USB_UMC: 435, USB_AUDIO: 275, USB_UCA: 330 } };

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
  if (board && board === boardOf(w.to)) {
    const under = name === 'GND' ? 3.9 : 2.6;   // the hub's ground passes below its other links
    return fillet([a, V(a.x, a.y - under, a.z), V(b.x, b.y - under, b.z), b], 1);
  }
  if (w.from.startsWith('esp32') && boardOf(w.to) === hub) return fillet(...toHub(name, a, b, cradled));
  if (w.from.startsWith('esp32') && boardOf(w.to) === controlBoard) return fillet(...toButtons(name, a, b));
  if (w.net.path === 'audio') return fillet(...phoneLead(w, a, b, cradled));
  if (w.from.startsWith('sync_plug')) return fillet(...syncLead(w, a, b, cradled));
  if (board === hub && !isSensor(w.to)) return fillet(...piezoOut(w, a, b, cradled));
  const end = [w.from, w.to].find(isSensor);
  if (end) {
    const [s, pin] = end === w.from ? [a, b] : [b, a];
    const toHubBoard = [w.from, w.to].some((e) => boardOf(e) === hub);
    const way = toHubBoard ? (cradled ? throughCavity : overPhone) : (cradled ? overHub : overPhoneC);
    const points = fillet(...way(end, s, pin));
    return end === w.from ? points : points.reverse();
  }
  if (name === '3V3_C' && cradled) return fillet([a, V(a.x, a.y + 8, a.z), V(b.x, a.y + 8, b.z), b], 5);
  return arch(a, b, JUMPER_HEIGHT[name] ?? 12);
}
