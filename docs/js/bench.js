// Desk, breadboard, ESP32-S3 boards, Path C parts, sound card and laptop, in millimetres.
import * as THREE from 'three';
import { rig, netlist } from './data.js';
import { BACKGROUND } from './stage.js';
import { world } from './units.js';
import { BOARD_TOP, add, boardPins, boardSpec, box, cylinder, group, label, layDiode, layResistor, mat, metal, perfboard, pin, rounded, xhOnBoard } from './parts.js';
import { createMatTexture, finish, keyboardTexture, laptopScreenTex } from './textures.js';
import { addAnchor, registerComp, showOnly } from './registry.js';

const PITCH = rig.breadboard_pitch_mm;

// --- Desk ---
export const deskSize = [1140, 14, 840];
const deskTop = mat(0xffffff, 0.92, 0, { envMapIntensity: 0.15, map: createMatTexture(deskSize[0], deskSize[2]), userData: { finish: ['fading', { half: [deskSize[0] / 2, deskSize[2] / 2], over: 130, into: BACKGROUND }] } });
export const desk = box(world, ...deskSize, finish(deskTop), 0, -deskSize[1] / 2, -120);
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
}
// Each rail has ten groups of five holes, one row apart, centred on the board.
for (let i = 0; i < 50; i++) railX.forEach((x) => holes.push([x, rowZ(2 + i + Math.floor(i / 5))]));
export const holeMesh = new THREE.InstancedMesh(new THREE.BoxGeometry(1.1, 0.2, 1.1), mat(0x2b2d3a), holes.length);
holes.forEach(([x, z], i) => holeMesh.setMatrixAt(i, new THREE.Matrix4().makeTranslation(x, bbHeight + 0.02, z)));
breadboard.add(holeMesh);
box(breadboard, 3, 0.2, bbLength - 4, mat(0xccd0da), 0, bbHeight + 0.02, 0);
[[-24.8, 0xe64553], [-18.4, 0x1e66f5], [18.4, 0xe64553], [24.8, 0x1e66f5]].forEach(([x, colour]) =>
  box(breadboard, 0.7, 0.2, bbLength - 10, mat(colour), x, bbHeight + 0.04, 0));
for (let row = 0; row < 63; row += 5) label(breadboard, String(row + 1), 3.4, 1.8, -16.6, bbHeight + 0.15, rowZ(row), '#45475a');
[...'abcdefghij'].forEach((letter, i) => label(breadboard, letter, 2, 2, columnX[i], bbHeight + 0.15, rowZ(0) - 2.6, '#45475a'));
registerComp(breadboard, 'breadboard');

// --- ESP32-S3 boards, one model for each in config.py; the chosen one is shown. Antenna −Z, USB sockets +Z, header J1 on −X. ---
const { can_mm: [canLong, canWide], can_from_lower_edge_mm: canFrom, size_mm: [moduleLong, moduleWide, moduleHigh], pcb_mm: modulePcb, antenna_mm: antennaLong } = rig.wroom;
const PINS = 22, gold = metal(0xd4af37);
export const esp = group(world);
export let espPcb = null;   // the chosen board's own plate
const hazards = Object.keys(netlist.hazard_pins);
// A header pin's place on its board: x and z from the middle. Pin 1 is nearest the antenna.
const headerLocal = (b, header, n) => [(header === 'J1' ? -1 : 1) * b.row_spacing_mm / 2, b.size_mm[0] / 2 - b.last_pin_mm - (PINS - n) * PITCH];
function boardPlate(parent, [long, wide, thick], corner, holes) {
  const shape = new THREE.Shape(), [x, z] = [wide / 2, long / 2], r = Math.max(corner, 0.01);
  [[x - r, z - r, 0], [r - x, z - r, 1], [r - x, r - z, 2], [x - r, r - z, 3]].forEach(([cx, cz, turn]) => shape.absarc(cx, cz, r, turn * Math.PI / 2, (turn + 1) * Math.PI / 2, false));
  if (holes) [-1, 1].forEach((sx) => [-1, 1].forEach((sz) => shape.holes.push(new THREE.Path().absarc(sx * (x - holes[1]), sz * (z - holes[1]), holes[0] / 2, 0, Math.PI * 2, true))));
  return add(parent, new THREE.ExtrudeGeometry(shape, { depth: thick, bevelEnabled: false, curveSegments: 6 }).rotateX(Math.PI / 2).translate(0, thick / 2, 0), mat(0x15161e, 0.7, 0.05, { envMapIntensity: 0.4 }));
}
function buildBoard(b) {
  const on = group(esp), [long, wide, thick] = b.size_mm, top = thick / 2, fromUsb = (y) => long / 2 - y;
  const pcb = boardPlate(on, b.size_mm, b.corner_mm, b.holes_mm);
  // The module. Its antenna end sticks out past the board, or lies level with it.
  const far = -long / 2 - b.antenna_overhang_mm;
  box(on, moduleWide, modulePcb, moduleLong, mat(0x20222e, 0.5), 0, top + modulePcb / 2, far + moduleLong / 2);
  box(on, canWide, moduleHigh - modulePcb, canLong, metal(0xbac2de), 0, top + (moduleHigh + modulePcb) / 2, far + moduleLong - canFrom - canLong / 2);
  label(on, 'ESP32-S3-WROOM-1', 14, 2, 0, top + moduleHigh + 0.05, far + moduleLong - canFrom - canLong / 2 - 3, '#1e1e2e');
  label(on, 'N16R8', 6, 2, 0, top + moduleHigh + 0.05, far + moduleLong - canFrom - canLong / 2 + 1, '#1e1e2e');
  for (let i = 0; i < 6; i++) box(on, 0.5, 0.1, antennaLong - 2, gold, -5 + 2 * i, top + modulePcb + 0.05, far + antennaLong / 2);
  for (let i = 0; i < 5; i++) box(on, 2.5, 0.1, 0.5, gold, -4 + 2 * i, top + modulePcb + 0.05, far + (i % 2 ? 1.25 : antennaLong - 1.25));
  // Sockets, buttons, light and regulator, where the maker puts them.
  const [socketWide, socketLong, socketHigh] = b.socket_mm, mouth = long / 2 + b.socket_lip_mm;
  b.sockets.forEach(({ label: name, x_mm: x, native }) => {
    const socket = group(on, x, top + socketHigh / 2, mouth - socketLong / 2), flat = b.connector === 'USB-C';
    rounded(socket, socketWide, socketHigh, socketLong, flat ? socketHigh / 2 - 0.05 : 0.5, metal(0x9399b2), 0, 0, 0);
    rounded(socket, socketWide - 0.8, socketHigh - 0.8, 0.3, 0.1, mat(0x11111b, 0.8), 0, 0, socketLong / 2);
    registerComp(socket, native ? 'esp32_usb' : 'esp32_uart');
    label(on, name, 6, 2, x, top + 0.12, mouth - socketLong - 1.4);
  });
  b.buttons.forEach(({ name, x_mm: x, y_mm: y, size_mm: [w, d] }) => {
    box(on, w, 1.5, d, metal(0xc0c5ce), x, top + 0.75, fromUsb(y));
    cylinder(on, 0.8, 0.6, mat(0x11111b), x, top + 1.7, fromUsb(y), 16);
    label(on, name, 4.4, 1.5, x, top + 0.12, fromUsb(y) - d / 2 - 1);
  });
  const { light, regulator } = b;
  box(on, light.size_mm[0], 1, light.size_mm[1], mat(0xa6e3a1, 0.4, 0, { emissive: 0xa6e3a1, emissiveIntensity: 1.4 }), light.x_mm, top + 0.5, fromUsb(light.y_mm));
  box(on, ...[regulator.size_mm[0], 1.7, regulator.size_mm[1]], mat(0x1b1b22, 0.5), regulator.x_mm, top + 0.85, fromUsb(regulator.y_mm));
  // Header strips with their pins under the board, and the name of every pin beside it.
  const middle = (headerLocal(b, 'J1', 1)[1] + headerLocal(b, 'J1', PINS)[1]) / 2;
  Object.entries(netlist.esp32_headers).forEach(([header, names]) => {
    box(on, 2.5, 2.5, PINS * PITCH, mat(0x11111b, 0.6), headerLocal(b, header, 1)[0], -top - 1.25, middle);
    names.forEach((name, i) => {
      const [x, z] = headerLocal(b, header, i + 1), danger = hazards.includes(`esp32.${header}-${i + 1}`);
      box(on, 0.6, 6, 0.6, gold, x, -top - 5.5, z);
      const pad = cylinder(on, 0.8, 0.5, danger ? mat(0xf38ba8, 0.4, 0, { emissive: 0xf38ba8, emissiveIntensity: 0.9 }) : gold, x, top + 0.1, z, 10);
      if (danger) { pad.scale.set(1.6, 7, 1.6); registerComp(pad, 'esp32_5v'); }   // an insulating cap, so that no wire can touch it
      label(on, name, 2.4, 1.5, x - Math.sign(x) * 2, top + 0.12, z, danger ? '#f38ba8' : '#e6e9ef');
    });
  });
  // The body of the cable's plug.
  const [plugWide, plugLong, plugHigh] = rig.esp32_tray.plug_mm, usb = b.sockets.find((s) => s.native);
  const plug = rounded(on, plugWide, plugHigh, plugLong, 1.4, mat(0x313244, 0.6), usb.x_mm, top + socketHigh / 2, mouth + plugLong / 2);
  registerComp(plug, 'usb_cable');
  registerComp(on, 'esp32');
  return { on, pcb, plug, plugIn: mouth + plugLong / 2, usbAt: [usb.x_mm, top + socketHigh / 2, mouth + plugLong] };
}
const models = Object.fromEntries(Object.entries(rig.esp32_boards).map(([name, b]) => [name, buildBoard(b)]));
// For the animation: the cable's plug, pulled out by so many millimetres.
export function pullUsb(name, out) {
  const { plug, plugIn, usbAt } = models[name];
  plug.position.z = plugIn + out; usbAnchor.position.z = usbAt[2] + out;
}
// Wire anchors for the header pins that the netlist uses.
const usedHeaderPins = [...new Set(netlist.nets.flatMap((n) => n.ends).filter((e) => /^esp32\.J/.test(e)))];
const headerAnchors = usedHeaderPins.map((end) => [end.split('.')[1].split('-'), pin(end, esp, 0, 0, 0)]);
const usbAnchor = pin('esp32.USB', esp, 0, 0, 0), fiveVolt = group(esp), boardAnchor = group(esp);
addAnchor('esp32', boardAnchor);
addAnchor('esp32_5v', fiveVolt);
// On the breadboard pin 1 lands in row 53. J1, which has most of the wires, always has a free column outside it. A board with
// rows 25.40 apart covers both columns on the other side but one: there flat jumpers, laid before the board goes in, bring the three
// used ground pins out from under it. *row* is how many rows past the pin its wire then goes in.
const BESIDE = 13.97, JUMPED = { 21: 4, 22: 2, 1: -2 };
export const espJumpers = group(breadboard);
export function boardPlace(name) {
  const b = rig.esp32_boards[name], half = b.row_spacing_mm / 2;
  return { x: b.free_holes[1] ? 0 : BESIDE - PITCH - half, z: rowZ(53) + headerLocal(b, 'J1', 1)[1] };
}
Object.entries(JUMPED).forEach(([n, rows], i) => {
  const from = rowZ(53 - (Number(n) - 1)), to = from - rows * PITCH, x = columnX[i === 1 ? 2 : 1];   // two columns, so that none crosses another
  box(espJumpers, 0.7, 0.7, Math.abs(to - from) + 0.7, mat(0x181825, 0.5), x, bbHeight + 0.6, (from + to) / 2);
});
registerComp(espJumpers, 'breadboard');
// Puts the chosen board in the scene, and its wire ends where they belong: on the pins in the cradle, in the free holes on the breadboard.
export function seatEspBoard(name, onBreadboard) {
  const b = rig.esp32_boards[name], top = b.size_mm[2] / 2;
  showOnly(esp, Object.fromEntries(Object.entries(models).map(([key, m]) => [key, m.on])), name);
  espPcb = models[name].pcb;
  usbAnchor.position.set(...models[name].usbAt);
  headerAnchors.forEach(([[header, number], anchor]) => {
    const n = Number(number), [x, z] = headerLocal(b, header, n), jumped = header === 'J3' && !b.free_holes[1];
    if (!onBreadboard) anchor.position.set(x, top + 0.4, z);
    else anchor.position.set(jumped ? x : x + Math.sign(x) * (b.free_holes[1] ? BESIDE - b.row_spacing_mm / 2 : PITCH), bbHeight - esp.position.y, z + (jumped ? JUMPED[n] * PITCH : 0));
  });
  const [x5, z5] = headerLocal(b, 'J1', 21);
  fiveVolt.position.set(x5, top + 2, z5);
  boardAnchor.position.set(0, top + 3, -8);
  espJumpers.visible = onBreadboard && !b.free_holes[1];
}

// --- Path C board, the alternative to Path B. Its socket for the piezo's plug faces the phone. ---
export const pathCBoard = group(world);
perfboard(pathCBoard, 'path_c');
boardPins(pathCBoard, 'path_c');
const cParts = group(pathCBoard, 0, BOARD_TOP, 0), cLegs = boardSpec('path_c').legs;
['r2', 'r3', 'r4'].forEach((name) => registerComp(layResistor(cParts, 'path_c', name), name));
['d1', 'd2'].forEach((name) => registerComp(layDiode(cParts, 'path_c', name, 0x1b1b22, 0xe6e9ef), name));
Object.entries({ r2: 'r2.1', r3: 'r3.2', r4: 'r4.1', d1: 'd1.cathode', d2: 'd2.anode' }).forEach(([name, end]) => label(cParts, name.toUpperCase(), 3, 1.6, cLegs[end][0] - 2.4, 0.1, cLegs[end][1]));
// The same 2-way plug as on the hub: it moves here.
const [, pcLong, pcHigh] = rig.parts.sensor_connector.size_mm;
export const { socket: pcSocket, plug: pathCPlug } = xhOnBoard(pathCBoard, pathCBoard, 'path_c', 'hub_c', pcLong, pcHigh);
registerComp(pcSocket, 'pathc_plug');
registerComp(pathCPlug, 'sensor_connector');
registerComp(pathCBoard, 'pathc_circuit');
addAnchor('pathc_plug', pcSocket, 0, pcHigh, 0);

// --- USB sound card with the screw-terminal plug pushed into its pink jack (−X end). The maker prints its outside only: that the
// length includes the USB plug, and where the two jacks are, is assumed. ---
export const soundcard = group(world);
const [cardLong, cardWide, cardHigh] = rig.parts.soundcard.size_mm, USB_A = [12, 12, 4.5], caseLong = cardLong - USB_A[0], JACK = 6.5;
export const scBody = rounded(soundcard, caseLong, cardHigh, cardWide, 3, mat(0x363a52, 0.5, 0.1), 0, cardHigh / 2, 0);
const jack = (z, colour) => { cylinder(soundcard, 4, 1.5, mat(colour, 0.4), 0.4 - caseLong / 2, cardHigh / 2, z, 20).rotation.z = Math.PI / 2; };
jack(-JACK, 0xf38ba8); jack(JACK, 0xa6e3a1);
registerComp(box(soundcard, USB_A[0], USB_A[2], USB_A[1], metal(0x9399b2), cardLong / 2, cardHigh / 2, 0), 'usb_audio');
registerComp(soundcard, 'soundcard');
// The plug, piece by piece. Its origin is the mouth of the jack and it runs towards −X, with its screws up.
const SCREW = rig.audio_plugs.screw, [finger, collar, grip, housing, block] = SCREW.pieces, pitch = rig.screw_pitch_mm;
export const trsPlug = group(soundcard, -caseLong / 2 - 0.35, cardHigh / 2, -JACK);
const lying = (r0, r1, long, x, material) => { const m = add(trsPlug, new THREE.CylinderGeometry(r0, r1, long, 24), material, x, 0, 0); m.rotation.z = Math.PI / 2; return m; };
lying(finger.across_mm[0] / 2, finger.across_mm[0] / 2, finger.long_mm, finger.long_mm / 2, metal(0xcdd6f4));
lying(collar.across_mm[0] / 2, collar.across_mm[0] / 2, collar.long_mm, -collar.long_mm / 2, metal(0xcdd6f4));
let back = collar.long_mm + grip.long_mm;
lying(grip.across_mm[1] / 2, grip.across_mm[0] / 2, grip.long_mm, -back + grip.long_mm / 2, mat(0x181825, 0.6)).scale.x = housing.high_mm / grip.across_mm[1];   // flat, as the housing is. Assumed
rounded(trsPlug, housing.long_mm, housing.high_mm, housing.across_mm[0], 1, mat(0x181825, 0.6), -back - housing.long_mm / 2, 0, 0);
back += housing.long_mm;
const blockTop = housing.high_mm / 2 + 0.4;
rounded(trsPlug, block.long_mm, block.high_mm, block.across_mm[0], 0.5, mat(0x22c55e, 0.45), -back - block.long_mm / 2, blockTop - block.high_mm / 2, 0);
back += block.long_mm;
// Seen from above with the finger pointing away from the cable: tip, ring, ground, as the maker marks them.
[['L', -pitch], ['R', 0], ['⏚', pitch]].forEach(([name, z]) => {
  cylinder(trsPlug, 1.9, 0.3, metal(0xcdd6f4), -back + block.long_mm / 2, blockTop, z, 16);
  box(trsPlug, 0.1, 2, 2.4, mat(0x08080c), -back, blockTop - 7.4, z);
  label(trsPlug, name, 2.6, 2.6, -back + block.long_mm + 2.6, housing.high_mm / 2 + 0.05, z, '#e6e9ef');
});
pin('trs.sleeve', trsPlug, -back, blockTop - 7.4, pitch);
pin('trs.tip', trsPlug, -back, blockTop - 7.4, -pitch);
pin('soundcard.USB', soundcard, cardLong / 2 + USB_A[0] / 2, cardHigh / 2, 0);
registerComp(trsPlug, 'trs_plug');
addAnchor('trs_plug', trsPlug, -20, 6, 0);
addAnchor('soundcard', scBody, 0, 6, 0);

// --- Laptop ---
export const laptop = group(world, 80, 0, -390);
laptop.rotation.y = -0.2;
const shell = mat(0x8a91a5, 0.42, 0.75);
rounded(laptop, 320, 16, 220, 5, shell, 0, 8, 0);
box(laptop, 286, 0.6, 108, mat(0x181825, 0.8), 0, 16.0, -28);
add(laptop, new THREE.PlaneGeometry(286, 108), mat(0xffffff, 0.75, 0, { map: keyboardTexture(286, 108), transparent: true }), 0, 16.4, -28).rotation.x = -Math.PI / 2;
rounded(laptop, 104, 0.5, 58, 0.2, mat(0x45475a, 0.45, 0.1), 0, 16.1, 68);   // the touchpad
const lid = group(laptop, 0, 16, -108); lid.rotation.x = -0.22;
export const lidBack = rounded(lid, 320, 200, 7, 3, shell, 0, 100, 0);
add(lid, new THREE.PlaneGeometry(300, 180), new THREE.MeshBasicMaterial({ map: laptopScreenTex }), 0, 100, 3.7);
pin('laptop.USB_1', laptop, -160, 8, 45);
const audioPort = pin('laptop.USB_2', laptop, -160, 8, 20);
const thirdPort = pin('laptop.USB_3', laptop, -160, 8, -5);
export function setAudioPortSide(side) {
  audioPort.position.x = thirdPort.position.x = side * 160;
  // On the left side the sound card's cable lies outside the UCA222's, so there it takes the further port.
  [audioPort.position.z, thirdPort.position.z] = side < 0 ? [-5, 20] : [20, -5];
}
registerComp(laptop, 'laptop');
addAnchor('laptop', lidBack);

// --- The far end of the Lightning adapter: the second sleeve and the round socket. Its origin is the middle of the socket. ---
export const adapterSocket = group(world);
const { body_mm: bodyLong, body_diameter_mm: bodyWide, socket_sleeve_mm: sleeveLong, sleeve_diameter_mm: sleeveWide } = rig.adapter;
export const adapterBody = cylinder(adapterSocket, bodyWide / 2, bodyLong, mat(0xe8e8ee, 0.5), 0, 0, 0, 28);
adapterBody.rotation.x = Math.PI / 2;
cylinder(adapterSocket, sleeveWide / 2, sleeveLong, mat(0xe8e8ee, 0.7), 0, 0, -(bodyLong + sleeveLong) / 2, 20).rotation.x = Math.PI / 2;
cylinder(adapterSocket, 2.2, 0.4, mat(0x08080c), 0, 0, bodyLong / 2, 16).rotation.x = Math.PI / 2;
pin('lightning_adapter.plug', adapterSocket, 0, 0, -bodyLong / 2 - sleeveLong);
registerComp(adapterSocket, 'lightning_adapter');
addAnchor('lightning_adapter', adapterSocket, 0, bodyWide / 2, 0);
