// The sync board, which stays on the electronics base, and the button pod with its lead. Millimetres.
// Wires from the ESP32-S3 arrive on the +X edge; the sync plug goes in on the -X edge, the pod's plug on the +Z end.
import * as THREE from 'three';
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, add, boardPins, boardSpec, box, cylinder, group, label, layResistor, mat, metal, miniSocket, mouthOf, perfboard, rounded, stand, xhOnBoard } from './parts.js';
import { plug35, PAIR } from './audio.js';

import { addAnchor, registerComp } from './registry.js';

// --- Sync board: the resistors, the sync socket and the socket for the pod ---
export const controlBoard = group(world);
perfboard(controlBoard, 'sync');
boardPins(controlBoard, 'sync');
const on = group(controlBoard, 0, BOARD_TOP, 0), LEGS = boardSpec('sync').legs;
['r14', 'r15', 'r5', 'r6', 'r7'].forEach((name) => {
  registerComp(layResistor(on, 'sync', name), name);
  label(on, name.toUpperCase(), 3, 1.5, 0, 2.55, LEGS[`${name}.1`][1], '#181825');
});
// r7.1 is the end that joins R6; r7.2 goes to GND.
const socket = miniSocket(on, 'sync', 'sync'), socketZ = LEGS['sync.sleeve'][1];
label(on, 'SYNC OUT', 12, 2.4, 0, 0.1, socketZ - 8);
registerComp(socket, 'sync_socket');
const syncMouth = mouthOf('sync', 'sync');
export const syncPlug = group(controlBoard, ...syncMouth.at);
syncPlug.rotation.y = syncMouth.turn;   // its cable leaves towards -X
plug35(syncPlug, 'sync_plug', 'sync_lead', [['tip', 0, PAIR], ['sleeve', 0, -PAIR]]);
// The 4-way plug: keyed like the hub's two, and of another width, so it fits neither of them.
const [, plugLong, plugH] = rig.parts.pod_connector.size_mm;
export const { socket: housing, plug: podPlug } = xhOnBoard(controlBoard, controlBoard, 'sync', 'pod', plugLong, plugH);   // its wires leave towards +Z
registerComp(housing, 'pod_plug'); registerComp(podPlug, 'pod_plug');
registerComp(controlBoard, 'control_board');
addAnchor('sync_socket', socket, 0, 5, 0);
addAnchor('pod_plug', housing, 3, plugH, 0);
addAnchor('control_board', on, 0, 0, -33);

// --- The pod's own small board: two buttons and the light. The lead arrives on its -X side. ---
export const podBoard = group(world);
perfboard(podBoard, 'pod');
boardPins(podBoard, 'pod');
const top = group(podBoard, 0, BOARD_TOP, 0);
const { body_mm: side, body_high_mm: bodyHigh, plunger_mm: plunger, cap_mm: [capWide, capHigh], cap_top_mm: capTop, pins_mm: [pinsAcross, pinsApart] } = rig.switch;
export const caps = {};
const signs = {}, TRAVEL = 1.2;   // millimetres that a cap goes down in the animation. The real one moves about 0.3
[['sw1', 'button_sync', 'SYNC', 0x89b4fa], ['sw2', 'button_mark', 'MARK', 0xf9e2af]].forEach(([name, part, text, colour]) => {
  const [x0, x1, z0, z1] = boardSpec('pod').parts[name].body_mm, button = group(top, (x0 + x1) / 2, 0, (z0 + z1) / 2);
  rounded(button, side, bodyHigh, side, 0.8, mat(0x11111b, 0.6), 0, bodyHigh / 2, 0);
  box(button, plunger, 3, plunger, mat(0x2b2d3a, 0.6), 0, bodyHigh + 1.5, 0);
  [-1, 1].forEach((sx) => [-1, 1].forEach((sz) => box(button, 0.3, 2.2, 1, metal(0xc0c5ce), sx * pinsAcross / 2, 1.1, sz * pinsApart / 2)));
  caps[name] = rounded(button, capWide, capHigh, capWide, 1, mat(colour, 0.55), 0, capTop - capHigh / 2, 0);
  signs[name] = label(button, text, 9.5, 3, 0, capTop + 0.05, 0, '#11111b');
  registerComp(button, part);
  addAnchor(part, caps[name], 0, capHigh / 2, 0);
});
// Status light: the short leg goes to GND.
const { lens_mm: lens, flange_mm: [flange, flangeHigh], high_mm: ledHigh, leg_mm: legWide } = rig.led, glow = mat(0xa6e3a1, 0.3, 0, { emissive: 0xa6e3a1, emissiveIntensity: 1 });
const led = stand(top, 'pod', 'led1', (at, half) => {
  const dome = lens / 2, foot = 1;
  cylinder(at, flange / 2, flangeHigh, glow, 0, foot + flangeHigh / 2, 0, 20);
  cylinder(at, dome, ledHigh - flangeHigh - dome, glow, 0, foot + (ledHigh + flangeHigh - dome) / 2, 0, 20);
  add(at, new THREE.SphereGeometry(dome, 20, 8, 0, Math.PI * 2, 0, Math.PI / 2), glow, 0, foot + ledHigh - dome, 0);
  [-half, half].forEach((x) => box(at, legWide, foot + 0.4, legWide, metal(0xc0c5ce), x, foot / 2, 0));
}, 'cathode', 'anode');
registerComp(led, 'status_led');
const lit = led.children[0].children.filter((o) => o.material.emissiveIntensity === 1);
// For the animation: *k* from 0, up or dark, to 1, pressed or lit.
export const setLight = (k) => lit.forEach((o) => { o.material.emissiveIntensity = k; });
export function pressCap(name, k) { caps[name].position.y = capTop - capHigh / 2 - TRAVEL * k; signs[name].position.y = capTop + 0.05 - TRAVEL * k; }
registerComp(podBoard, 'pod_board');
addAnchor('pod_board', top, 22, 0, -12);
