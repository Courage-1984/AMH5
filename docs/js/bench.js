// Desk, breadboard, ESP32-S3, Path B and C parts, sound card and laptop, in millimetres.
import * as THREE from 'three';
import { rig, netlist } from './data.js';
import { world } from './units.js';
import { add, box, cylinder, group, label, mat, metal, pin, rounded } from './parts.js';
import { createDeskGridTexture, laptopScreenTex } from './textures.js';
import { addCallout, registerComp } from './registry.js';

const PITCH = rig.breadboard_pitch_mm;

// --- Desk ---
export const deskSize = [900, 14, 760];
export const desk = box(world, ...deskSize, mat(0xffffff, 0.78, 0.12, { map: createDeskGridTexture(deskSize[0], deskSize[2]) }), 0, -deskSize[1] / 2, -80);
registerComp(desk, 'desk');

// --- 830-point breadboard: 63 rows, a–j either side of a 7.62 mm gap, four rails ---
const [bbLength, bbWidth, bbHeight] = rig.parts.breadboard.size_mm;
export const rowZ = (row) => (row - 31) * PITCH;
export const columnX = [-13.97, -11.43, -8.89, -6.35, -3.81, 3.81, 6.35, 8.89, 11.43, 13.97];   // a to j
const railX = [-22.86, -20.32, 20.32, 22.86];
export const breadboard = group(world);
export const bbBody = box(breadboard, bbWidth, bbHeight, bbLength, mat(0xe6e9ef, 0.6), 0, bbHeight / 2, 0);
const holes = [];
for (let row = 0; row < 63; row++) {
  columnX.forEach((x) => holes.push([x, rowZ(row)]));
  if (row % 6 !== 5) railX.forEach((x) => holes.push([x, rowZ(row)]));
}
const holeMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1.1, 0.2, 1.1), mat(0x2b2d3a), holes.length);
holes.forEach(([x, z], i) => holeMesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, bbHeight + 0.02, z)));
breadboard.add(holeMesh);
box(breadboard, 3, 0.2, bbLength - 4, mat(0xccd0da), 0, bbHeight + 0.02, 0);
[[-24.8, 0xe64553], [-18.4, 0x1e66f5], [18.4, 0xe64553], [24.8, 0x1e66f5]].forEach(([x, colour]) =>
  box(breadboard, 0.7, 0.2, bbLength - 10, mat(colour), x, bbHeight + 0.04, 0));
for (let row = 0; row < 63; row += 5) label(breadboard, String(row + 1), 3.4, 1.8, -16.6, bbHeight + 0.15, rowZ(row), '#45475a');
[...'abcdefghij'].forEach((letter, i) => label(breadboard, letter, 2, 2, columnX[i], bbHeight + 0.15, rowZ(0) - 2.6, '#45475a'));
registerComp(breadboard, 'breadboard');

// --- ESP32-S3 board: both 22-pin headers labelled; antenna −Z, USB sockets +Z ---
const [espLength, espWidth, espThick] = rig.parts.esp32.size_mm;
export const esp = group(world);
export const espPcb = box(esp, espWidth, espThick, espLength, mat(0x15161e, 0.45), 0, 0, 0);
const top = espThick / 2;
box(esp, 18, 0.8, 25.5, mat(0x20222e, 0.5), 0, top + 0.4, -espLength / 2 + 12.75);          // WROOM module
box(esp, 16, 2.4, 17, metal(0xbac2de), 0, top + 2.0, -espLength / 2 + 15.5);                // RF shield
label(esp, 'ESP32-S3-N16R8', 15, 3, 0, top + 3.25, -espLength / 2 + 15.5, '#1e1e2e');
const usbX = 6.5;
[[usbX, 'USB'], [-usbX, 'UART']].forEach(([x, name]) => {
  rounded(esp, 8.9, 3.2, 7.3, 1.2, metal(0x9399b2), x, top + 1.6, espLength / 2 - 2.6);     // USB-C socket
  label(esp, name, 7, 2.2, x, top + 0.15, espLength / 2 - 8);
});
[[-6, 'BOOT'], [6, 'RST']].forEach(([x, name]) => {
  box(esp, 3.5, 1.6, 4, metal(0xc0c5ce), x, top + 0.8, 16);
  label(esp, name, 4.5, 1.6, x, top + 0.15, 12.8);
});
box(esp, 3, 1, 3, mat(0xa6e3a1, 0.4, 0, { emissive: 0xa6e3a1, emissiveIntensity: 1.4 }), 0, top + 0.5, 6);

// Header strips and pins under the board.
[-11.43, 11.43].forEach((x) => {
  box(esp, 2.5, 2.5, 22 * PITCH, mat(0x11111b, 0.6), x, -top - 1.25, 2);
  for (let i = 0; i < 22; i++) box(esp, 0.6, 6, 0.6, metal(0xd4af37), x, -top - 5.5, -24.67 + i * PITCH);
});

// Header pin n (1 is nearest the antenna) sits at these local X/Z.
const headerLocal = (header, n) => [header === 'J1' ? -11.43 : 11.43, -24.67 + (n - 1) * PITCH];
const hazards = Object.keys(netlist.hazard_pins);
export let hazardMarker = null;
Object.entries(netlist.esp32_headers).forEach(([header, names]) => names.forEach((name, i) => {
  const [x, z] = headerLocal(header, i + 1);
  const danger = hazards.includes(`esp32.${header}-${i + 1}`);
  const pad = cylinder(esp, 0.8, 0.5, danger ? mat(0xf38ba8, 0.4, 0, { emissive: 0xf38ba8, emissiveIntensity: 0.9 }) : metal(0xd4af37), x, top + 0.1, z, 10);
  label(esp, name, 3.4, 1.7, x * 0.73, top + 0.12, z, danger ? '#f38ba8' : '#e6e9ef');
  if (danger) hazardMarker = pad;
}));
// Wire anchors for the header pins that the netlist uses.
const usedHeaderPins = [...new Set(netlist.nets.flatMap((n) => n.ends).filter((e) => /^esp32\.J/.test(e)))];
const headerAnchors = usedHeaderPins.map((end) => [end.split('.')[1].split('-'), pin(end, esp, 0, 0, 0)]);
// On a breadboard a wire plugs into the free column beside the pin; in the cradle it is soldered on.
export function seatEspPins(onBreadboard) {
  headerAnchors.forEach(([[header, n], anchor]) => {
    const [x, z] = headerLocal(header, Number(n));
    anchor.position.set(onBreadboard ? Math.sign(x) * 13.97 : x, onBreadboard ? bbHeight - esp.position.y : top + 0.4, z);
  });
}
pin('esp32.USB', esp, usbX, top + 1.6, espLength / 2 + 8);
rounded(esp, 8.4, 4.4, 8, 1.4, mat(0x313244, 0.6), usbX, top + 1.6, espLength / 2 + 4.5);   // plug overmould
registerComp(esp, 'esp32');
addCallout('esp32', 'ESP32-S3 (SPI2 / USB-CDC)', 'path-a', espPcb, 0, 22, -20);
addCallout('esp32_5v', '5V — DO NOT USE', 'warn', hazardMarker, -14, 10, 8);

// --- Passives: 1/4 W resistors with real bands, a film capacitor and DO-41 diodes ---
// Holes are chosen so that no two wires come down past each other.
function lead(parent, from, to) {
  const a = new THREE.Vector3(...from), b = new THREE.Vector3(...to);
  const mesh = cylinder(parent, 0.3, a.distanceTo(b), metal(0xc0c5ce), 0, 0, 0, 8);
  mesh.position.copy(a).add(b).multiplyScalar(0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
}
// An axial part lying between two holes at (x1, z) and (x2, z).
function axial(parent, x1, x2, z, bodyLength, radius, bodyColour, bands) {
  const mid = (x1 + x2) / 2, y = radius + 0.3;
  lead(parent, [x1, 0, z], [x1, y, z]); lead(parent, [x1, y, z], [x2, y, z]); lead(parent, [x2, y, z], [x2, 0, z]);
  cylinder(parent, radius, bodyLength, mat(bodyColour, 0.45), mid, y, z, 16).rotation.z = Math.PI / 2;
  bands.forEach(([offset, colour]) => { cylinder(parent, radius * 1.05, 0.5, mat(colour), mid + offset, y, z, 16).rotation.z = Math.PI / 2; });
}
const ONE_MEG = [[-1.6, 0x8b4513], [-0.6, 0x11111b], [0.4, 0x22c55e], [1.9, 0xd4af37]];
const TEN_K = [[-1.6, 0x8b4513], [-0.6, 0x11111b], [0.4, 0xfab387], [1.9, 0xd4af37]];
// Perfboard on 3 mm nylon feet: its top surface is BOARD_TOP above whatever it stands on.
export const BOARD_TOP = 4.6;
function perfboard(parent) {
  box(parent, 32, 1.6, 28, mat(0x6b4f2a, 0.7), 0, BOARD_TOP - 0.8, 0);
  [[-14, -12], [14, -12], [-14, 12], [14, 12]].forEach(([x, z]) => cylinder(parent, 1.5, 3, mat(0xe6e9ef), x, 1.5, z, 12));
}
const leg = (name, parent, x, z) => pin(name, parent, x, BOARD_TOP, z);

// Path B: R1 across the piezo, C1 in series with the Tip.
export const pathBBoard = group(world);
perfboard(pathBBoard);
const bParts = group(pathBBoard, 0, BOARD_TOP, 0);
axial(bParts, -5.08, 5.08, -7.62, 6.3, 1.15, 0xd9b98b, ONE_MEG);
label(bParts, 'R1 1M', 9, 2.4, 0, 0.1, -11.4);
export const capBody = rounded(bParts, 5.0, 10, 7.2, 0.8, mat(0xc0392b, 0.5), -5.08, 5.2, 2.54);
label(bParts, '1µF', 4.6, 3, -5.08, 10.3, 2.54);
registerComp(capBody, 'cap_1uf');
registerComp(pathBBoard, 'passives_b');
leg('r1.1', pathBBoard, -5.08, -7.62); leg('r1.2', pathBBoard, 5.08, -7.62);
leg('c1.1', pathBBoard, -5.08, 0); leg('c1.2', pathBBoard, -5.08, 5.08);
addCallout('cap_1uf', '1 µF film cap (in series with Tip)', 'path-b', capBody, -6, 18, 6);

// Path C: the alternative to Path B, never connected at the same time.
export const pathCBoard = group(world);
perfboard(pathCBoard);
const cParts = group(pathCBoard, 0, BOARD_TOP, 0);
axial(cParts, -11.43, 1.27, -10.16, 6.3, 1.15, 0xd9b98b, ONE_MEG);
axial(cParts, -8.89, 1.27, -5.08, 6.3, 1.15, 0xd9b98b, ONE_MEG);
axial(cParts, 1.27, 11.43, 0, 6.3, 1.15, 0xd9b98b, TEN_K);
// Cathode bands mark the end that faces 3V3.
export const d1 = group(cParts);
axial(d1, 1.27, 11.43, 5.08, 5.2, 1.35, 0x1b1b22, [[-1.8, 0xe6e9ef]]);
axial(cParts, 1.27, 11.43, 10.16, 5.2, 1.35, 0x1b1b22, [[1.8, 0xe6e9ef]]);
[['R2', -13.6, -10.16], ['R3', -13.6, -5.08], ['R4', 14, 0], ['D1', 14, 5.08], ['D2', 14, 10.16]].forEach(([name, x, z]) =>
  label(cParts, name, 4, 2, x, 0.1, z));
[['r2.1', -11.43, -10.16], ['r2.2', 1.27, -10.16], ['r3.2', -8.89, -5.08], ['r3.1', 1.27, -5.08], ['r4.1', 1.27, 0], ['r4.2', 11.43, 0],
  ['d1.cathode', 1.27, 5.08], ['d1.anode', 11.43, 5.08], ['d2.anode', 1.27, 10.16], ['d2.cathode', 11.43, 10.16]]
  .forEach(([name, x, z]) => leg(name, pathCBoard, x, z));
registerComp(pathCBoard, 'pathc_circuit');
pathCBoard.visible = false;
addCallout('pathc_circuit', 'Path C: bias + dual 1N5819 clamp', 'path-c', d1, 6, 14, 5);

// --- USB sound card with the screw-terminal plug pushed into its pink jack (−X end) ---
export const soundcard = group(world);
export const scBody = rounded(soundcard, 52, 12, 24, 3, mat(0x1e1e2e, 0.5, 0.2), 0, 6, 0);
const jack = (z, colour) => { cylinder(soundcard, 4, 1.5, mat(colour, 0.4), -26.4, 6, z, 20).rotation.z = Math.PI / 2; };
jack(-5, 0xf38ba8); jack(6, 0xa6e3a1);
registerComp(soundcard, 'soundcard');
export const trsPlug = group(soundcard, -26.4, 6, -5);
cylinder(trsPlug, 1.75, 8, metal(0xcdd6f4), 2, 0, 0).rotation.z = Math.PI / 2;        // shaft inside the jack
cylinder(trsPlug, 4.2, 14, mat(0x181825, 0.6), -7.5, 0, 0).rotation.z = Math.PI / 2;  // barrel
rounded(trsPlug, 12, 8, 11, 1, mat(0x22c55e, 0.45), -20.5, 0, 0);                     // screw terminals
[['S', -3.6], ['R', 0], ['T', 3.6]].forEach(([name, z]) => {
  cylinder(trsPlug, 1.3, 0.8, metal(0xcdd6f4), -20.5, 4.2, z, 12);
  label(trsPlug, name, 2.6, 2.6, -16.6, 4.15, z, '#11111b');
});
pin('trs.sleeve', trsPlug, -23, 4.2, -3.6);
pin('trs.tip', trsPlug, -23, 4.2, 3.6);
pin('soundcard.USB', soundcard, 30, 6, 0);
box(soundcard, 9, 4.5, 12, metal(0x9399b2), 28, 6, 0);
registerComp(trsPlug, 'trs_plug');
addCallout('trs_plug', '3.5 mm TRS (Ring not connected)', 'path-b', trsPlug, -18, 14, 0);
addCallout('soundcard', 'USB sound card (pink mic jack)', 'path-b', scBody, 14, 14, 0);

// --- Laptop ---
export const laptop = group(world, 80, 0, -310);
laptop.rotation.y = -0.2;
const shell = mat(0x262838, 0.35, 0.7);
rounded(laptop, 320, 16, 220, 5, shell, 0, 8, 0);
box(laptop, 280, 0.6, 105, mat(0x161722, 0.8), 0, 16.2, -28);
const lid = group(laptop, 0, 16, -108); lid.rotation.x = -0.22;
export const lidBack = rounded(lid, 320, 200, 7, 3, shell, 0, 100, 0);
add(lid, new THREE.PlaneGeometry(300, 180), new THREE.MeshBasicMaterial({ map: laptopScreenTex }), 0, 100, 3.7);
pin('laptop.USB_1', laptop, -160, 8, 45);
const audioPort = pin('laptop.USB_2', laptop, -160, 8, 20);
export const setAudioPortSide = (side) => { audioPort.position.x = side * 160; };
registerComp(laptop, 'laptop');
addCallout('laptop', 'Windows laptop (dual logger)', 'mech', lidBack, 0, 110, 0);

// --- The far end of the Lightning adapter ---
export const adapterSocket = group(world);
rounded(adapterSocket, 9, 7, 24, 2, mat(0xe8e8ee, 0.5), 0, 3.5, 0);
cylinder(adapterSocket, 2.2, 1, mat(0x08080c), 0, 3.5, 12.4, 16).rotation.x = Math.PI / 2;
pin('lightning_adapter.plug', adapterSocket, 0, 3.5, -12);
registerComp(adapterSocket, 'lightning_adapter');
addCallout('lightning_adapter', 'Lightning→3.5 mm (kills speaker bleed)', 'mech', adapterSocket, 22, 12, 0);
