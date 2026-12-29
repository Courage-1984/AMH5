// The sensor hub: where the sensor wires plug in, with the parts that protect the sensors. Millimetres.
// It is laid out like a 170-point mini breadboard, 17 rows of a–e and f–j, so that the soldered board
// can copy the breadboard hole for hole. Column a faces the phone, column j the ESP32-S3.
import * as THREE from 'three';
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, axial, box, cylinder, group, label, leg, mat, metal, perfboard, resistor, rounded } from './parts.js';
import { addAnchor, registerComp } from './registry.js';

const PITCH = rig.breadboard_pitch_mm;
const COLUMN = Object.fromEntries([...'jihgfedcba'].map((letter, i) => [letter, (i < 5 ? -13.97 : -8.89) + i * PITCH]));
export const rowZ = (row) => (row - 9) * PITCH;
const hole = (name, at) => leg(name, hub, COLUMN[at[0]], rowZ(Number(at.slice(1))));

export const hub = group(world);
const [long, wide] = rig.hub.board_mm;
// Two boards to choose from, with their top surfaces at the same local height.
export const soldered = group(hub), breadboardBuild = group(hub);
perfboard(soldered, wide, long, 1.25, 1.4);
const on = group(hub, 0, BOARD_TOP, 0);
const breadboardHigh = rig.parts.hub_breadboard.size_mm[2];
export const BREADBOARD_LIFT = breadboardHigh - BOARD_TOP;   // it is thicker, so everything on it sits higher
box(breadboardBuild, wide, breadboardHigh, long, mat(0xe6e9ef, 0.6), 0, BOARD_TOP - breadboardHigh / 2, 0);
const xs = Object.values(COLUMN), holes = new THREE.InstancedMesh(new THREE.BoxGeometry(1.1, 0.2, 1.1), mat(0x2b2d3a), 17 * xs.length);
for (let row = 0; row < 17; row++) xs.forEach((x, i) => holes.setMatrixAt(row * xs.length + i, new THREE.Matrix4().makeTranslation(x, BOARD_TOP + 0.02, rowZ(row + 1))));
breadboardBuild.add(holes);
box(breadboardBuild, 3, 0.2, long - 4, mat(0xccd0da), 0, BOARD_TOP + 0.02, 0);
// The links that the soldered board has underneath. Holes in one half-row are already joined inside the breadboard.
const jumpers = group(breadboardBuild, 0, BOARD_TOP, 0);
export const piezoJumpers = group(jumpers);   // not needed when the piezo goes to the Path C board
[['f1', 'e1', 0x181825], ['b1', 'b7', 0x181825], ['d9', 'f9', 0xe64553], ['d10', 'd14', 0x181825], ['e14', 'f14', 0x181825]].forEach(([from, to, colour], i) => {
  const jumper = i < 2 ? jumpers : piezoJumpers, [a, b] = [from, to].map((at) => [COLUMN[at[0]], rowZ(Number(at.slice(1)))]), ink = mat(colour, 0.5);
  box(jumper, Math.abs(a[0] - b[0]) + 0.7, 0.7, Math.abs(a[1] - b[1]) + 0.7, ink, (a[0] + b[0]) / 2, 1.2, (a[1] + b[1]) / 2);
  [a, b].forEach(([x, z]) => box(jumper, 0.6, 1.2, 0.6, ink, x, 0.5, z));
});
registerComp(jumpers, 'hub_jumpers');
const sign = label(breadboardBuild, 'SENSOR HUB', 9.6, 2.2, 0, BOARD_TOP + 0.15, rowZ(11.5), '#45475a');   // a paper strip in the middle gap
sign.rotation.z = Math.PI / 2;
registerComp(sign, 'sensor_hub');
registerComp(breadboardBuild, 'hub_breadboard');
label(soldered, 'SENSOR HUB', 16, 2.4, -5, BOARD_TOP + 0.1, rowZ(16.2));

// Accelerometer half, rows 1 to 7. Each signal crosses the middle through its own resistor.
hole('hub.gnd', 'j1');
[['r12', 2], ['r10', 3], ['r11', 4], ['r13', 5]].forEach(([name, row]) => {
  registerComp(resistor(on, COLUMN.g, COLUMN.e, rowZ(row), 1, [2, 2]), name);
  hole(`${name}.1`, `g${row}`); hole(`${name}.2`, `e${row}`);
});
const fuse = group(on, (COLUMN.g + COLUMN.e) / 2, 0, rowZ(6) + 0.5);
const [fuseW, fuseT, fuseH] = rig.parts.fuse.size_mm;
rounded(fuse, fuseW, fuseH - 1, fuseT - 0.3, 1, mat(0xf9c74f, 0.5), 0, fuseH / 2 + 0.6, 0);
[-1, 1].forEach((side) => cylinder(fuse, 0.3, 5.2, metal(0xc0c5ce), side * 3.8, 0.9, -0.5, 8).rotation.z = side * 1.1);
registerComp(fuse, 'f1');
hole('f1.1', 'g6'); hole('f1.2', 'e6');
[['c2', 'd', 4.6, 0x89b4fa], ['c3', 'c', 3.6, 0xfab387]].forEach(([name, column, size, colour]) => {
  const cap = rounded(on, 2.2, size, size, 0.7, mat(colour, 0.5), COLUMN[column], size / 2 + 0.8, rowZ(6.5));
  registerComp(cap, name);
  hole(`${name}.1`, `${column}6`); hole(`${name}.2`, `${column}7`);
});

// Piezo half, rows 9 to 14. Parts that lie along the board sit in a turned group.
function along(column, from, to, build) {
  const turned = group(on, COLUMN[column], 0, (rowZ(from) + rowZ(to)) / 2), half = (rowZ(to) - rowZ(from)) / 2;
  turned.rotation.y = -Math.PI / 2;   // its X runs towards higher rows
  return build(turned, -half, half);
}
registerComp(along('b', 9, 14, (g, a, b) => resistor(g, a, b, 0, 5)), 'r1');
hole('r1.1', 'b9'); hole('r1.2', 'b14');
// The band marks the cathode; the two diodes face opposite ways.
const clamp = (band) => (g, a, b) => axial(g, a, b, 0, 4, 0.95, 0xc8553d, [[band, 0x11111b]]);
registerComp(along('c', 9, 14, clamp(1.4)), 'd3');
hole('d3.anode', 'c9'); hole('d3.cathode', 'c14');
registerComp(along('i', 9, 14, clamp(-1.4)), 'd4');
hole('d4.cathode', 'i9'); hole('d4.anode', 'i14');
export const capBody = rounded(on, 5.0, 10, 7.2, 0.8, mat(0xc0392b, 0.5), COLUMN.g, 5.2, rowZ(10));
registerComp(label(on, '1µF', 4.6, 3, COLUMN.g, 10.3, rowZ(10)), 'cap_1uf');
registerComp(capBody, 'cap_1uf');
hole('c1.1', 'g9'); hole('c1.2', 'g11');
// Where the recorded signal leaves: from C1 for a sound card, straight from the piezo for an instrument input.
hole('hub.mic', 'j11'); hole('hub.inst', 'j9'); hole('hub.shield', 'j14');

// The keyed plugs: 6-way for the accelerometer and 2-way for the piezo, so neither fits the other's socket.
// The sockets stay on the hub; the plugs stay on the sensors' wires.
const [sixWide, , plugH] = rig.parts.sensor_connector.size_mm;
export const PLUG = { rise: 3.2, back: 13 };   // from a contact: up to the wires' level, out to the plug's back
export const connector = group(hub);
export const plugs = {}, sockets = {};
[['A', 'hub_a', 1, 6], ['B', 'hub_b', 9, 2]].forEach(([path, name, first, count]) => {
  const z = (rowZ(first) + rowZ(first + count - 1)) / 2, width = sixWide - 2.5 * (6 - count);
  const socket = group(connector, COLUMN.a, BOARD_TOP, z), plug = group(connector, COLUMN.a, BOARD_TOP, z);
  box(socket, 9, plugH, width, mat(0xe6e9ef, 0.5), 3, plugH / 2, 0);
  box(plug, 6.5, plugH - 1.4, width - 1.4, mat(0xbac2de, 0.5), 9.6, plugH / 2, 0);
  box(plug, 4, 0.9, width * 0.4, mat(0xf9e2af, 0.5), 10, plugH - 0.3, 0);   // the key
  for (let i = 0; i < count; i++) hole(`${name}.${i + 1}`, `a${first + i}`);
  plugs[path] = plug; sockets[path] = socket;
});
registerComp(connector, 'sensor_connector');
registerComp(hub, 'sensor_hub');
addAnchor('cap_1uf', capBody, 0, 5, 0);
addAnchor('sensor_hub', on, -4, 1, rowZ(16));
addAnchor('sensor_connector', connector, COLUMN.a + 4, BOARD_TOP + plugH, rowZ(3.5));
