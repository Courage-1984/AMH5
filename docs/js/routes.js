// The path of every wire and cable in each rig, as corner points in millimetres.
import * as THREE from 'three';
import { state } from './state.js';
import { esp, pathCBoard } from './bench.js';
import { controlBoard, podBoard } from './controls.js';
import { rig } from './data.js';
import { cradle, floorTop, outerX } from './cradle.js';
import { arm, base, holds, hubSeat, leadClamp, lanes, mixHold, mixerTray } from './prints.js';
import { PLUG, hub } from './hub.js';
import { PAIR, mixer } from './audio.js';
import { BOARD_TOP, OVER, UNDER, pinPosition } from './parts.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// Every cable with a jacket is drawn with this radius, so that it keeps above MIN_CABLE_BEND_MM also where a corner is short of room.
const CABLE = 17;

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

const BOARDS = [[/^(hub|hub_[ab]|r1|r1[0-3]|f1|c[1-3]|d[34])\./, hub], [/^(hub_c|r[2-4]|d[12])\./, pathCBoard], [/^(r[89]|mixer|mixer_in|mixer_sync)\./, mixer], [/^(r[5-7]|r1[45]|sync|base|pod)\./, controlBoard], [/^(sw\d|led1)\./, podBoard]];
export const boardOf = (end) => BOARDS.find(([pattern]) => pattern.test(end))?.[1] ?? null;
// Between two legs on the same board: along the bare wires on its solder side, and over the parts where a jumper crosses them.
const WAYS = Object.assign({}, ...Object.values(rig.boards).map(({ ways }) => ways));
function onOneBoard(w, a, b) {
  const board = boardOf(w.from), level = [BOARD_TOP - 1.6 - UNDER, BOARD_TOP + OVER], points = [a];
  board.updateMatrix();
  WAYS[`${w.from}>${w.to}`].forEach(([x, z, side], i, all) => {
    const before = i ? all[i - 1][2] : side;
    [before, ...(before === side ? [] : [side])].forEach((s) => points.push(V(x, level[s], z).applyMatrix4(board.matrix)));
  });
  return fillet([...points, b], 0.6);
}
export const isSensor = (end) => /^(mems|piezo)\./.test(end);

// Heights of the sensor wires inside the cavity, measured from the wire level there: wires that swap places pass at different levels.
// The three of the row beside the piezo run under the board, and the 3.3 V one under them all.
const CAVITY_LEVEL = { 'mems.SCL': 0, 'mems.SDA': 0, 'mems.VIN': -1.35, 'piezo.ceramic': -1.35, 'piezo.brass': -1.35 };
// The piezo's wires keep above the no-metal zone in the phone's corner until they are past its edge.
const pastCorner = (end) => (end === 'piezo.brass' ? 49.1 : 46.5);
const cavityStart = (end, s, level, z) => (end.startsWith('piezo')
  ? [s, V(s.x - 0.5, level, s.z), V(-22, level, pastCorner(end)), V(-41, level, pastCorner(end))]
  : [s, V(s.x - 1, level, s.z - 0.6), V(-44, level, z)]);
// Out of the sensor, across the cavity, over the rail outside the slot, then in a loose loop to the plug on the hub.
function throughCavity(end, s, contact) {
  const y = contact.y + PLUG.rise, back = contact.x + PLUG.back, z = contact.z, level = cradle.position.y + floorTop + 7.8 + (CAVITY_LEVEL[end] ?? 1.35);
  const over = Math.max(level, y - 2) + 8;
  return [[...cavityStart(end, s, level, z), V(-outerX - 4, level, z), V(-outerX - 10, over, z), V(back + 7, over, z), V(back + 1.5, y, z), V(contact.x + 6, y, z), contact], 5];
}
// On Path C the piezo's wires turn along the gap beside the cradle, below the accelerometer's, to the plug on their own board.
function alongGap(end, s, contact) {
  const brass = end === 'piezo.brass', level = cradle.position.y + floorTop + 6.45, y = contact.y + PLUG.rise, back = contact.x + PLUG.back, z = contact.z, x = brass ? -outerX - 13 : -outerX - 10.4;
  return [[...cavityStart(end, s, level, z), V(x, level, pastCorner(end)), V(x, level, z + 14), V(x, y, z), V(back + 1.5, y, z), V(contact.x + 6, y, z), contact], 5];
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
// The same on Path C, to the plug on the board in front of the hub.
function overPhoneC(end, s, contact) {
  const y = contact.y + PLUG.rise, back = contact.x + PLUG.back, z = contact.z, start = belowMagnets(end, s), out = start.at(-1), x = end === 'piezo.brass' ? -59 : -61.6;
  return [[...start, V(x, out.y, out.z), V(x, y, z), V(back + 1.5, y, z), V(contact.x + 6, y, z), contact], 5];
}
// From the ESP32-S3 to the hub: in lanes past the board in the cradle, straight across on the bench.
// Ground passes above the others, and 3.3 V below them.
const HUB_LANE = { GND: 0, MISO: 1, SCK: 2, MOSI: 3, CS: 4 };
function toHub(name, a, b, cradled) {
  const y = a.y + ({ GND: 9.2, '3V3': 3.4 }[name] ?? 6.2), up = V(a.x, y, a.z), down = V(b.x, y, b.z);
  if (name === '3V3' && !cradled) return [[a, up, V(b.x - 8.4, y, b.z), down, b], 5];   // round the piezo's way out
  if (!cradled || !(name in HUB_LANE)) return [[a, up, down, b], 5];
  // The boards are not equally long, so the slanting stretches take their share of what lies between the two ends.
  const x = lanes.x + (hub.position.x - hubSeat.x) - HUB_LANE[name] * lanes.pitch, slant = Math.min(11, 0.38 * (b.z - a.z));
  return [[a, up, V(x, y, a.z + slant), V(x, y, b.z - (name === 'GND' ? slant : 0)), down, b], 5];
}

// From the ESP32-S3 over its board to the sync board. Each wire has its own height, so none touch.
const BUTTON_LEVEL = { GND_BTN: 0, GND_SYNC: 1, PULSE: 0, LED: 1, BTN_MARK: 2, BTN_SYNC: 3 };
function toButtons(name, a, b) {
  const y = esp.position.y + 6.8 + 1.5 * BUTTON_LEVEL[name];
  if (name.startsWith('GND')) return [[a, V(a.x, y, a.z), V(b.x, y, name === 'GND_BTN' ? a.z : b.z), V(b.x, y, b.z), b], 5];
  return [[a, V(a.x - 1.5, y, a.z), V(b.x + 5, y, a.z), V(b.x, y, b.z), b], 5];
}

// --- Cables with a jacket ---
// One conductor beside the middle line of its cable: *across* to the side and *up*, in millimetres.
function strand(middle, across, up) {
  const Y = V(0, 1, 0), way = middle.slice(1).map((p, i) => p.clone().sub(middle[i]).normalize());
  let last = V(1, 0, 0);
  const sides = way.map((d) => { const side = d.clone().cross(Y); if (side.length() > 0.2) last = side.normalize(); return last; });
  const ups = way.map((d, i) => sides[i].clone().cross(d));
  const between = (list, i) => {
    const [p, q] = [list[Math.max(0, i - 1)], list[Math.min(list.length - 1, i)]], m = p.clone().add(q).normalize();
    return m.divideScalar(Math.max(0.4, m.dot(q)));
  };
  return middle.map((p, i) => p.clone().addScaledVector(between(sides, i), across).addScaledVector(between(ups, i), up));
}
// The pod's lead: over the front of the base, down to the desk and round to the left side of the pod, with length to spare.
// In this order no two wires cross at either end.
const POD_WIRES = { 1: [0.6, 0.6], 2: [0.6, -0.6], 3: [-0.6, 0.6], 4: [-0.6, -0.6] };
function podMiddle(cradled) {
  const { x, y, z } = controlBoard.position, end = podBoard.position, level = y + 7.8, desk = 2.3;
  const into = [V(end.x - (cradled ? 40 : 36), end.y + 13, end.z - 13), V(end.x - 24, end.y + 13, end.z - 13)];
  if (cradled) {
    const left = end.x - 112;
    return [V(x, level, z + 47), V(x, level, z + 78), V(x, desk, z + 98), V(x, desk, 134), V(left, desk, 134), V(left, desk, into[0].z), V(end.x - 60, desk, into[0].z), ...into];
  }
  const left = end.x - 56;
  return [V(x, level, z + 47), V(x, level, z + 50), V(x, desk, z + 72), V(left, desk, z + 72), V(left, desk + 1, into[0].z), ...into];
}
function podLead(w, a, b, cradled) {
  const [across, up] = POD_WIRES[w.from.at(-1)], path = strand(podMiddle(cradled), across, up), end = path.at(-1);
  return [[a, V(a.x, a.y + 3.2, a.z), V(a.x, path[0].y, a.z + 13), ...path, V(b.x, end.y, end.z), b], CABLE];
}
const LANE = { piezo: 112, sync: 130 };   // on the bench, the two leads that pass in front of the phone
const intoBox = (end) => /^(umc|umc202)\./.test(end);
// The recorded piezo signal leaves the hub in one shielded cable, on the side away from the button pod.
function piezoMiddle(w, cradled) {
  const { x, y, z } = hub.position, toBox = intoBox(w.to), end = pinPosition(w.to);
  if (toBox) end.y += w.to.endsWith('sleeve') ? PAIR : -PAIR;   // the middle of the plug, for both wires
  if (cradled) {
    // Off the hub, down into its block on the base, and on over the sync board.
    const hold = new THREE.Vector3(holds.piezo.x, holds.piezo.y, holds.piezo.z).add(base.position), level = Math.max(hold.y, pinPosition(w.from).y + 10), edge = controlBoard.position.x - 24;
    // The first point lies on the straight line that the two wires already follow from the board.
    const between = z + 6.35, start = [V(x - 23, level, between + 0.75 * (hold.z - between)), V(x - 26, level, hold.z), V(hold.x + 7, hold.y, hold.z), V(hold.x - 9, hold.y, hold.z), V(edge, hold.y, hold.z)];
    // Down behind the mixer's tray and under the sync lead, to the input beside it.
    if (w.to.startsWith('umc202')) return [...start, V(edge - 8, 2.3, 26), V(end.x, 2.3, 26), V(end.x, end.y, end.z + 16)];
    if (toBox) return [...start, V(edge - 44, 2.3, z + 34), V(end.x, 2.3, z + 34), V(end.x, end.y, end.z + 16)];
    return [...start, V(edge, hold.y, end.z + 9), V(edge - 16, hold.y, end.z + 9)];   // to the front of the screw plug
  }
  // Round the front of the phone, along the desk.
  const far = x - 10.5, level = Math.max(y + 14, pinPosition(w.from).y + 12);
  if (!toBox) end.x = (pinPosition('trs.tip').x + pinPosition('trs.sleeve').x) / 2;   // the middle of the plug
  const last = [V(end.x, end.y, end.z + 16)];
  return [V(far, level, z + 23), V(far, level, z + 34), V(far, 2.3, z + 62), V(far, 2.3, LANE.piezo), V(last[0].x, 2.3, LANE.piezo), ...last];
}
function piezoOut(w, a, b, cradled) {
  const ground = w.from === 'hub.shield', toBox = intoBox(w.to);
  const path = strand(piezoMiddle(w, cradled), 0, ground ? -0.6 : 0.6), first = path[0], end = path.at(-1);
  const out = [V(a.x, first.y, a.z)];
  const into = [V(b.x, b.y, b.z + (toBox ? 12 : 9))];
  return [[a, ...out, ...path, ...into, b], CABLE];
}
// In the cradle the two bare wires turn the tight corner beside the hub, and the jacket begins at its block, where it runs straight.
function piezoJacket(w) {
  const cradled = state.rig === 'cradle', path = fillet(piezoMiddle(w, cradled), CABLE);
  if (!cradled) return path;
  const from = holds.piezo.x + base.position.x + 4, first = path.findIndex((p) => p.x < from), { y, z } = path[first];
  return [V(from, y, z), ...path.slice(first)];
}
export const SHEATHS = [
  { part: 'pod_lead', colour: 0x45475a, radius: 2, holds: (w) => boardOf(w.from) === controlBoard && boardOf(w.to) === podBoard, centre: () => fillet(podMiddle(state.rig === 'cradle'), CABLE) },
  { part: 'piezo_lead', colour: 0x3b4a63, radius: 1.5, holds: (w) => boardOf(w.from) === hub && /^(trs|umc|umc202)\./.test(w.to), centre: piezoJacket }
];

// The two conductors of a lead run one above the other: signal on top, ground below.
const levelOf = (end) => (/sleeve|gnd/.test(end) ? 1 : 3.4);
// The adapter's own short cable. It is longer than the gap it spans, so it bows: down, or to the side where the desk is in the way.
function adapterCable(a, b) {
  const long = rig.adapter.cable_mm, way = state.rig === 'desk' ? V(1, 0, 0) : V(0, -1, 0), n = 60;
  const bowed = (bow) => Array.from({ length: n + 1 }, (_, i) => {
    const t = i / n, p = a.clone().lerp(b, t), ease = t * t * (3 - 2 * t);
    p.x = a.x + (b.x - a.x) * ease; p.y = a.y + (b.y - a.y) * ease;   // level at both ends, as the sleeves hold it
    return p.addScaledVector(way, bow * (1 - Math.cos(2 * Math.PI * t)) / 2);
  });
  const length = (points) => points.reduce((sum, p, i) => sum + (i ? p.distanceTo(points[i - 1]) : 0), 0);
  let low = 0, high = 20;
  for (let i = 0; i < 24; i++) { const middle = (low + high) / 2; if (length(bowed(middle)) < long) low = middle; else high = middle; }
  return bowed(low);
}
// Phone sound, from the 3.5 mm plug to the audio box (or by way of the mixer board).
function phoneLead(w, a, b, cradled) {
  const y = levelOf(w.to), axis = pinPosition('phone_plug.sleeve').x, beside = a.x - axis;
  // In the cradle the lead is held at the end of the arm, so that a tug on it stops there. On the foam it comes down to the desk.
  const held = leadClamp.y + arm.position.y + (y < 2 ? -PAIR : PAIR), clampZ = leadClamp.z + arm.position.z;
  const out = cradled ? [a, V(a.x, a.y, a.z + 4), V(a.x, held, clampZ - 5), V(a.x, held, clampZ + 8), V(a.x, y, clampZ + 30)]
    : a.y > 12 ? [a, V(a.x, a.y, a.z - 10), V(a.x, y, a.z - 34)] : [a];
  const far = cradled ? clampZ + 38 : a.z - (a.y > 12 ? 42 : 0);
  if (w.to.startsWith('umc.')) {
    const second = w.to.includes('in2'), run = second ? 0 : 8;
    if (cradled) return [[...out, V(a.x, y, far + run), V(b.x, y, far + run), V(b.x, y, b.z + 45), V(b.x, b.y, b.z + 12), b], 8];
    // Round the near side of the box to its front, the left channel outside the right one.
    const x = second ? 66 : 74;
    return [[...out, V(a.x, y, far - 9 - run), V(x, y, far - 9 - run), V(x, y, b.z + (second ? 24 : 15)), V(b.x, b.y, b.z + (second ? 24 : 15)), b], 8];
  }
  if (w.to.startsWith('mixer_plug')) {   // the three conductors stay side by side all the way
    if (!cradled) {
      const z = far - 14 + beside;   // the outer one in the first bend is the outer one in the second
      return [[...out, V(a.x, y, z), V(b.x, y, z), V(b.x, b.y, b.z - 16), b], 8];
    }
    const run = far + beside, x = b.x - 30 - beside;
    return [[...out, V(a.x, y, run), V(x, y, run), V(x, y, b.z), V(b.x - 8, b.y, b.z), b], 8];
  }
  // From the mixer to its box. In the cradle rig it goes over the low side of the tray, otherwise it hangs clear of the desk.
  const ground = y < 2;
  if (cradled) {
    const hx = mixHold.x + mixerTray.position.x, hy = mixHold.y + mixerTray.position.y + (ground ? -PAIR : PAIR), hz = mixHold.z + mixerTray.position.z;
    return [[a, V(a.x, Math.max(hy, a.y + (ground ? 1.9 : 4)), a.z - 2), V(hx, hy, hz + 1), V(hx, hy, hz - 6), V(b.x, b.y, b.z + 14), b], 5];
  }
  const over = ground ? 9.5 : 12.5, x = 150;
  return [[a, V(a.x, over, a.z), V(x, over, a.z), V(x, over, b.z + 34), V(b.x, over, b.z + 34), V(b.x, b.y, b.z + 12), b], 5];
}
function syncLead(w, a, b, cradled) {
  // To the UCA222 it steps over the mixer's lead, whose socket is the nearer one.
  if (cradled && w.to.startsWith('uca')) return [[a, V(a.x - 16, a.y, a.z), V(a.x - 34, a.y + 9, a.z), V(b.x, a.y + 9, a.z), V(b.x, b.y, b.z + 14), b], 8];
  if (cradled && w.to.startsWith('mixer')) return [[a, V(a.x - 12, a.y, a.z), V(a.x - 12, b.y, b.z), b], 8];
  if (cradled) return [[a, V(a.x - 20, a.y, a.z), V(a.x - 36, b.y, 48), V(b.x, b.y, 48), b], 8];
  const y = levelOf(w.to), x = a.x - 20;   // round the front of the phone, outside the piezo's lead
  const start = [a, V(x, a.y, a.z), V(x, y, a.z + 50), V(x, y, LANE.sync), V(b.x, y, LANE.sync)];
  // To the mixer it steps over the piezo's lead, and to the UCA222 it passes under the mixer's.
  return [[...start, ...(w.to.startsWith('mixer') ? [V(b.x, b.y + 1, LANE.piezo + 9), V(b.x, b.y, b.z + 16)] : w.to.startsWith('uca') ? [V(b.x, y, b.z + 30), V(b.x, b.y, b.z + 12)] : [V(b.x, b.y, b.z + 16)]), b], 8];
}
const USB_RUN = { USB_UMC: 40, USB_UMC202: 40, USB_AUDIO: 36, USB_UCA: 64 };   // on the bench, how far past the laptop's side each turns

// Points of the wire from pin a to pin b in the current rig, already rounded.
export function route(w, a, b) {
  const cradled = state.rig === 'cradle', { name } = w.net;
  if (w.net.colour === 'cable' && name !== 'AUDIO_OUT') {
    // The UCA222's cable leaves from its short side, away from the other boxes.
    if (name === 'USB_UCA') {
      const x = cradled ? a.x + 26 : Math.max(a.x + 26, b.x + USB_RUN[name]);
      return fillet([a, V(x, a.y, a.z), V(x, 2.3, a.z - 44), V(x, 2.3, b.z), V(b.x + (cradled ? -24 : 14), b.y, b.z), b], CABLE);
    }
    // The sound card's cable goes down at once, under the sync lead.
    if (cradled && name === 'USB_AUDIO') return fillet([a, V(a.x, a.y, a.z - 10), V(a.x, 2.3, a.z - 32), V(a.x, 2.3, b.z), V(b.x - 24, b.y, b.z), b], CABLE);
    // In the cradle rig every other USB socket faces the laptop: straight back, then in from its left side.
    if (cradled) return fillet([a, V(a.x, a.y, a.z - 24), V(a.x, 2.3, a.z - 54), V(a.x, 2.3, b.z), V(b.x - 24, b.y, b.z), b], CABLE);
    if (name === 'USB_DATA') return fillet([a, V(a.x, a.y, -152), V(a.x, 2.3, -184), V(-135, 2.3, b.z), V(b.x - 24, b.y, b.z), b], CABLE);
    const run = Math.max(a.x, b.x + USB_RUN[name]);
    return fillet([a, V(a.x, a.y, a.z - 28), V(run, 2.3, a.z - 72), V(run, 2.3, b.z), V(b.x + 14, b.y, b.z), b], CABLE);
  }
  if (name === 'AUDIO_OUT') return adapterCable(a, b);
  // Joints on the same board are linked on its solder side.
  const board = boardOf(w.from);
  if (board && board === boardOf(w.to)) return onOneBoard(w, a, b);
  if (w.from.startsWith('esp32') && boardOf(w.to) === hub) return fillet(...toHub(name, a, b, cradled));
  if (w.from.startsWith('esp32') && boardOf(w.to) === controlBoard) return fillet(...toButtons(name, a, b));
  if (boardOf(w.to) === podBoard) return fillet(...podLead(w, a, b, cradled));
  if (w.net.path === 'audio') return fillet(...phoneLead(w, a, b, cradled));
  if (w.from.startsWith('sync_plug')) return fillet(...syncLead(w, a, b, cradled));
  if (board === hub && !isSensor(w.to)) return fillet(...piezoOut(w, a, b, cradled));
  const end = [w.from, w.to].find(isSensor);
  if (end) {
    const [s, pin] = end === w.from ? [a, b] : [b, a];
    const toHubBoard = [w.from, w.to].some((e) => boardOf(e) === hub);
    const way = toHubBoard ? (cradled ? throughCavity : overPhone) : (cradled ? alongGap : overPhoneC);
    const points = fillet(...way(end, s, pin));
    return end === w.from ? points : points.reverse();
  }
  // The other three wires of Path C pass high over the ESP32-S3, each at its own height.
  if (cradled) {
    const y = esp.position.y + { '3V3_C': 12.6, ADC: 15.5, GND_C: 17.5 }[name];
    return fillet([a, V(a.x, y, a.z), V(b.x, y, b.z), b], 5);
  }
  return arch(a, b, JUMPER_HEIGHT[name] ?? 12);
}
