// The sync board, which stays on the electronics base, and the button pod with its lead. Millimetres.
// Wires from the ESP32-S3 arrive on the +X edge; the sync plug goes in on the -X edge, the pod's plug on the +Z end.
import * as THREE from 'three';
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, add, box, cylinder, group, label, leg, mat, metal, perfboard, resistor, rounded, xhPair } from './parts.js';
import { plug35, PAIR } from './audio.js';

import { addAnchor, registerComp } from './registry.js';

// --- Sync board: the resistors, the sync socket and the socket for the pod ---
export const controlBoard = group(world);
perfboard(controlBoard, 18, 77);
const on = group(controlBoard, 0, BOARD_TOP, 0);
[['r14', 24, 2, 1], ['r15', 19.5, 2, 1], ['r5', 15, 2, 1], ['r6', 9, 3, 1], ['r7', 3, 2, 2]].forEach(([name, z, zeros, outer]) => {
  registerComp(resistor(on, -2.54, 7.62, z, zeros), name);
  label(on, name.toUpperCase(), 4, 2, -5.6, 0.1, z);
  leg(`${name}.${outer}`, controlBoard, 7.62, z); leg(`${name}.${3 - outer}`, controlBoard, -2.54, z);
});
// r7.1 is the end that joins R6; r7.2 goes to GND.
const socketZ = -13;
const socket = group(on, -3, 0, socketZ);
box(socket, 11, 9, 10, mat(0x181825, 0.6), 0, 4.5, 0);
cylinder(socket, 3.6, 4, metal(0xc0c5ce), -7.2, 4.5, 0, 20).rotation.z = Math.PI / 2;
label(on, 'SYNC OUT', 12, 2.4, 0, 0.1, socketZ - 7.5);
registerComp(socket, 'sync_socket');
leg('sync.tip', controlBoard, -2.54, socketZ + 6); leg('sync.sleeve', controlBoard, 5.08, socketZ + 6);
export const syncPlug = group(controlBoard, -12.5, BOARD_TOP + 4.5, socketZ);
syncPlug.rotation.y = -Math.PI / 2;   // its cable leaves towards -X
plug35(syncPlug, 'sync_plug', 'sync_lead', [['tip', 0, PAIR], ['sleeve', 0, -PAIR]]);
// The 4-way plug: keyed like the hub's two, and of another width, so it fits neither of them.
const [fourWide, plugLong, plugH] = rig.parts.pod_connector.size_mm, plugZ = 30;
export const podPlug = group(controlBoard, 0, BOARD_TOP, plugZ);
const housing = group(controlBoard, 0, BOARD_TOP, plugZ);
housing.rotation.y = podPlug.rotation.y = -Math.PI / 2;   // its wires leave towards +Z
xhPair(housing, podPlug, fourWide, plugLong, plugH);
[-3.75, -1.25, 1.25, 3.75].forEach((x, i) => leg(`pod.${i + 1}`, controlBoard, x, plugZ));
leg('base.gnd', controlBoard, -7.62, 27);
registerComp(housing, 'pod_plug'); registerComp(podPlug, 'pod_plug');
registerComp(controlBoard, 'control_board');
addAnchor('sync_socket', socket, 0, 9, 0);
addAnchor('pod_plug', housing, 3, plugH, 0);
addAnchor('control_board', on, 0, 0, -33);

// --- The pod's own small board: two buttons and the light. The lead arrives on its -X side. ---
export const podBoard = group(world);
perfboard(podBoard, 54, 36);
const top = group(podBoard, 0, BOARD_TOP, 0);
const [side, , tall] = rig.parts.button.size_mm;
export const caps = {};
const signs = {}, TRAVEL = 1.6;   // millimetres that a cap goes down
[['sw1', 'button_sync', 'SYNC', -13, 0x89b4fa], ['sw2', 'button_mark', 'MARK', 13, 0xf9e2af]].forEach(([name, part, text, x, colour]) => {
  const button = group(top, x, 0, 4);
  rounded(button, side, tall - 2.5, side, 0.8, mat(0x11111b, 0.6), 0, (tall - 2.5) / 2, 0);
  caps[name] = cylinder(button, 5.6, 6, mat(colour, 0.55), 0, tall, 0, 32);
  signs[name] = label(button, text, 9.5, 3, 0, tall + 3.05, 0, '#11111b');
  registerComp(button, part);
  addAnchor(part, caps[name], 0, 3, 0);
  leg(`${name}.2`, podBoard, x, 14);
});
// The four wires land in one row behind the buttons, on copper that runs to each part.
leg('sw1.1', podBoard, -17, -13); leg('led1.cathode', podBoard, -8, -13); leg('led1.anode', podBoard, -3, -13); leg('sw2.1', podBoard, 5, -13);
// Status light: the short leg goes to GND.
const led = group(top, -5.5, 0, -8), glow = mat(0xa6e3a1, 0.3, 0, { emissive: 0xa6e3a1, emissiveIntensity: 1 });
cylinder(led, 1.5, 4, glow, 0, 3, 0, 16);
add(led, new THREE.SphereGeometry(1.5, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), glow, 0, 5, 0);
[-1.27, 1.27].forEach((x) => cylinder(led, 0.25, 1.4, metal(0xc0c5ce), x * 0.8, 0.6, 0, 8));
registerComp(led, 'status_led');
const lit = led.children.filter((o) => o.material.emissiveIntensity === 1);
// For the animation: *k* from 0, up or dark, to 1, pressed or lit.
export const setLight = (k) => lit.forEach((o) => { o.material.emissiveIntensity = k; });
export function pressCap(name, k) { caps[name].position.y = tall - TRAVEL * k; signs[name].position.y = tall + 3.05 - TRAVEL * k; }
registerComp(podBoard, 'pod_board');
addAnchor('pod_board', top, 22, 0, -12);
