// The sensor hub: where the sensor wires plug in, with the parts that protect the sensors. Millimetres.
// It is laid out like a 170-point mini breadboard, 17 rows of a–e and f–j, so that the soldered board
// can copy the breadboard hole for hole. Column a faces the phone, column j the ESP32-S3. Which hole holds what is in BOARD_LAYOUTS.
import * as THREE from 'three';
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, OVER, XH, boardPins, boardSpec, box, cylinder, group, label, layDiode, layResistor, mat, metal, perfboard, rounded, stand, xhOnBoard } from './parts.js';
import { addAnchor, registerComp } from './registry.js';

const PITCH = rig.breadboard_pitch_mm;
const COLUMN = Object.fromEntries([...'jihgfedcba'].map((letter, i) => [letter, (i < 5 ? -13.97 : -8.89) + i * PITCH]));
export const rowZ = (row) => (row - 9) * PITCH;

export const hub = group(world);
const [long, wide] = rig.hub.board_mm;
// Two boards to choose from, with their top surfaces at the same local height.
export const soldered = group(hub), breadboardBuild = group(hub);
perfboard(soldered, 'hub');
boardPins(hub, 'hub');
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
boardSpec('hub').breadboard_jumpers.forEach(([a, b], i) => {
  const jumper = group(i < 2 ? jumpers : piezoJumpers), ink = mat(i === 2 ? 0xe64553 : 0x181825, 0.5);
  jumper.name = String(i);
  const high = i === 1 ? OVER : 1.2;   // the long one passes over the back of the 6-way socket
  box(jumper, Math.abs(a[0] - b[0]) + 0.7, 0.7, Math.abs(a[1] - b[1]) + 0.7, ink, (a[0] + b[0]) / 2, high, (a[1] + b[1]) / 2);
  [a, b].forEach(([x, z]) => box(jumper, 0.6, high, 0.6, ink, x, high / 2, z));
});
registerComp(jumpers, 'hub_jumpers');
const sign = label(breadboardBuild, 'SENSOR HUB', 9.6, 2.2, 0, BOARD_TOP + 0.15, rowZ(11.5), '#45475a');   // a paper strip in the middle gap
sign.rotation.z = Math.PI / 2;
registerComp(sign, 'sensor_hub');
registerComp(breadboardBuild, 'hub_breadboard');
label(soldered, 'SENSOR HUB', 16, 2.4, -5, BOARD_TOP + 0.1, rowZ(16.2));

// Accelerometer half, rows 1 to 7. Each signal crosses the middle through its own resistor.
['r12', 'r10', 'r11', 'r13'].forEach((name) => registerComp(layResistor(on, 'hub', name), name));
const legs = (at, half, reach, high = 1.6) => [-1, 1].forEach((side) => {   // from the holes up to the body
  const from = new THREE.Vector3(side * half, 0, -at.position.z), to = new THREE.Vector3(side * reach, high, 0), wire = cylinder(at, 0.25, from.distanceTo(to), metal(0xc0c5ce), 0, 0, 0, 8);
  wire.position.copy(from).add(to).multiplyScalar(0.5); wire.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), to.sub(from).normalize());
});
const [fuseW, fuseT, fuseH] = rig.parts.fuse.size_mm;
registerComp(stand(on, 'hub', 'f1', (at, half) => { rounded(at, fuseW, fuseH - 1, fuseT, 1, mat(0xf9c74f, 0.5), 0, fuseH / 2 + 0.6, 0); legs(at, half, 2.55); }), 'f1');
[['c2', 0x89b4fa], ['c3', 0xfab387]].forEach(([name, colour]) => {
  const [across, thick, high] = rig.parts[name].size_mm;
  registerComp(stand(on, 'hub', name, (at, half) => { rounded(at, across, high, thick, 0.7, mat(colour, 0.5), 0, high / 2 + 1.6, 0); legs(at, half, half, 2); }), name);
});

// Piezo half, rows 9 to 14. The two diodes face opposite ways.
registerComp(layResistor(on, 'hub', 'r1'), 'r1');
['d3', 'd4'].forEach((name) => registerComp(layDiode(on, 'hub', name, 0xc8553d, 0x11111b), name));
const [capLong, capWide, capHigh] = rig.parts.c1.size_mm, [capFrom, capTo] = boardSpec('hub').parts.c1.body_mm, capX = (capFrom + capTo) / 2;
export const capBody = rounded(on, capWide, capHigh, capLong, 0.8, mat(0xc0392b, 0.5), capX, capHigh / 2 + 0.2, rowZ(10));
registerComp(label(on, '1µF', 4.6, 3, capX, 10.3, rowZ(10)), 'cap_1uf');
registerComp(capBody, 'cap_1uf');

// The keyed plugs: 6-way for the accelerometer and 2-way for the piezo, so neither fits the other's socket.
// The sockets stay on the hub; the plugs stay on the sensors' wires.
const [, plugLong, plugH] = rig.parts.sensor_connector.size_mm;
export const PLUG = { rise: 3.2, back: plugLong - XH.behind + 0.15 };   // from a contact: up to the wires' level, out to the plug's back
export const connector = group(hub);
export const plugs = {}, sockets = {};
[['A', 'hub_a'], ['B', 'hub_b']].forEach(([path, name]) => { ({ socket: sockets[path], plug: plugs[path] } = xhOnBoard(connector, connector, 'hub', name, plugLong, plugH)); });
registerComp(connector, 'sensor_connector');
registerComp(hub, 'sensor_hub');
addAnchor('cap_1uf', capBody, 0, 5, 0);
addAnchor('sensor_hub', on, -4, 1, rowZ(16));
addAnchor('sensor_connector', connector, COLUMN.a + 4, BOARD_TOP + plugH, rowZ(3.5));
