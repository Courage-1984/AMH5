// The Sync and Mark buttons, status light and sync socket on their own strip of perfboard. Millimetres.
// Wires from the ESP32-S3 arrive on the +X edge; the sync plug goes in on the -X edge.
import * as THREE from 'three';
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, add, box, cylinder, group, label, leg, mat, metal, perfboard, resistor, rounded } from './parts.js';
import { plug35, PAIR } from './audio.js';
import { strip } from './cradle.js';
import { addAnchor, registerComp } from './registry.js';

export const controlBoard = group(world);
perfboard(controlBoard, 18, 108);
const on = group(controlBoard, 0, BOARD_TOP, 0);
const [side, , tall] = rig.parts.button.size_mm;
export const caps = {};
[['sw1', 'button_sync', 'SYNC', 41, 0x89b4fa], ['sw2', 'button_mark', 'MARK', 21, 0xf9e2af]].forEach(([name, part, text, z, colour]) => {
  const button = group(on, 0, 0, z);
  rounded(button, side, tall - 2.5, side, 0.8, mat(0x11111b, 0.6), 0, (tall - 2.5) / 2, 0);
  caps[name] = cylinder(button, 5.6, 6, mat(colour, 0.55), 0, tall, 0, 32);
  label(button, text, 9.5, 3, 0, tall + 3.05, 0, '#11111b');
  registerComp(button, part);
  addAnchor(part, caps[name], 0, 3, 0);
  leg(`${name}.1`, controlBoard, 7.4, z); leg(`${name}.2`, controlBoard, -7.4, z);
});
// Status light: the short leg goes to GND.
const led = group(on, -6.13, 0, 6), glow = mat(0xa6e3a1, 0.3, 0, { emissive: 0xa6e3a1, emissiveIntensity: 1 });
cylinder(led, 1.5, 4, glow, 0, 3, 0, 16);
add(led, new THREE.SphereGeometry(1.5, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), glow, 0, 5, 0);
[-1.27, 1.27].forEach((x) => cylinder(led, 0.25, 1.4, metal(0xc0c5ce), x * 0.8, 0.6, 0, 8));
registerComp(led, 'status_led');
leg('led1.cathode', controlBoard, -8.4, 6); leg('led1.anode', controlBoard, -4.86, 6);
[['r14', 50.5, 2, 1], ['r15', 11.5, 2, 1], ['r5', 6, 2, 1], ['r6', -8, 3, 1], ['r7', -14, 2, 2]].forEach(([name, z, zeros, outer]) => {
  registerComp(resistor(on, -2.54, 7.62, z, zeros), name);
  label(on, name.toUpperCase(), 4, 2, 2.54, 0.1, z + (name === 'r5' ? -2.6 : 2.4));
  leg(`${name}.${outer}`, controlBoard, 7.62, z); leg(`${name}.${3 - outer}`, controlBoard, -2.54, z);
});
// r7.1 is the end that joins R6; r7.2 goes to GND.
const socketZ = strip.socketZ - strip.z;
const socket = group(on, -3, 0, socketZ);
box(socket, 11, 9, 10, mat(0x181825, 0.6), 0, 4.5, 0);
cylinder(socket, 3.6, 4, metal(0xc0c5ce), -7.2, 4.5, 0, 20).rotation.z = Math.PI / 2;
label(on, 'SYNC OUT', 12, 2.4, 0, 0.1, socketZ - 7.5);
registerComp(socket, 'sync_socket');
leg('sync.tip', controlBoard, -2.54, socketZ + 6); leg('sync.sleeve', controlBoard, 5.08, socketZ + 6);
export const syncPlug = group(controlBoard, -12.5, BOARD_TOP + 4.5, socketZ);
syncPlug.rotation.y = -Math.PI / 2;   // its cable leaves towards -X
plug35(syncPlug, 'sync_plug', 'sync_lead', [['tip', 0, PAIR], ['sleeve', 0, -PAIR]]);
registerComp(controlBoard, 'control_board');
addAnchor('sync_socket', socket, 0, 9, 0);
