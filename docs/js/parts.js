// Small builders for meshes and named connection points, all in millimetres.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { rig } from './data.js';
import { world } from './units.js';

export const mat = (color, roughness = 0.55, metalness = 0.05, extra = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness, metalness, ...extra });
export const metal = (color) => mat(color, 0.3, 0.85);

export function add(parent, geometry, material, x = 0, y = 0, z = 0) {
  const mesh = new THREE.Mesh(geometry, material);
  mesh.position.set(x, y, z);
  parent.add(mesh);
  return mesh;
}
export const box = (parent, w, h, d, material, x, y, z) => add(parent, new THREE.BoxGeometry(w, h, d), material, x, y, z);
export const rounded = (parent, w, h, d, radius, material, x, y, z) =>
  add(parent, new RoundedBoxGeometry(w, h, d, 3, radius), material, x, y, z);
export const cylinder = (parent, radius, height, material, x, y, z, segments = 24) =>
  add(parent, new THREE.CylinderGeometry(radius, radius, height, segments), material, x, y, z);
export function group(parent, x = 0, y = 0, z = 0) {
  const g = new THREE.Group();
  g.position.set(x, y, z);
  parent.add(g);
  return g;
}

// Printed text on a flat label that faces +Y (silkscreen, part values, pin names).
export function label(parent, text, width, depth, x, y, z, colour = '#e6e9ef') {
  const canvas = document.createElement('canvas');
  canvas.width = Math.max(32, Math.round(width * 24)); canvas.height = Math.max(32, Math.round(depth * 24));
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = colour; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  let size = canvas.height * 0.8;
  ctx.font = `bold ${size}px monospace`;
  size = Math.min(size, size * canvas.width / ctx.measureText(text).width);
  ctx.font = `bold ${size}px monospace`;
  ctx.fillText(text, canvas.width / 2, canvas.height / 2);
  const texture = new THREE.CanvasTexture(canvas); texture.anisotropy = 8;
  const mesh = add(parent, new THREE.PlaneGeometry(width, depth),
    new THREE.MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false }), x, y, z);
  mesh.rotation.x = -Math.PI / 2;
  return mesh;
}

// Passives: 1/4 W resistors with real bands and DO-41 diodes, lying between two holes at (x1, z) and (x2, z).
function lead(parent, from, to) {
  const a = new THREE.Vector3(...from), b = new THREE.Vector3(...to);
  const mesh = cylinder(parent, 0.3, a.distanceTo(b), metal(0xc0c5ce), 0, 0, 0, 8);
  mesh.position.copy(a).add(b).multiplyScalar(0.5);
  mesh.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), b.clone().sub(a).normalize());
}
// *shift* slides the body along its leads.
export function axial(parent, x1, x2, z, bodyLength, radius, bodyColour, bands, shift = 0) {
  const part = group(parent), mid = (x1 + x2) / 2 + shift, y = radius + 0.3;
  lead(part, [x1, 0, z], [x1, y, z]); lead(part, [x1, y, z], [x2, y, z]); lead(part, [x2, y, z], [x2, 0, z]);
  cylinder(part, radius, bodyLength, mat(bodyColour, 0.45), mid, y, z, 16).rotation.z = Math.PI / 2;
  bands.forEach(([offset, colour]) => { cylinder(part, radius * 1.05, 0.5, mat(colour), mid + offset, y, z, 16).rotation.z = Math.PI / 2; });
  return part;
}
// Resistors read their colour bands off their value, such as '220 Ω' or '10 kΩ'.
const BAND = [0x11111b, 0x8b4513, 0xd32f2f, 0xfab387, 0xf9e2af, 0x22c55e];
function bandsOf(value) {
  const [number, unit] = value.split(' '), ohms = Number(number) * { Ω: 1, 'kΩ': 1e3, 'MΩ': 1e6 }[unit];
  const zeros = Math.floor(Math.log10(ohms) + 1e-9) - 1, digits = String(Math.round(ohms / 10 ** zeros));
  return [[-1.6, BAND[digits[0]]], [-0.6, BAND[digits[1]]], [0.4, BAND[zeros]], [1.9, 0xd4af37]];
}
// A JST XH pair, from its maker's drawing. The pins stand at x = 0 and the wires leave towards +X. The side-entry header
// reaches 2.3 behind its pins, where it is low, and 9.2 in front of them. The plug, 7.75 long, goes into its front.
export const XH = { behind: 2.3, front: 9.2, low: 2.4, plug: 7.75 };
export function xhPair(socket, plug, width, joined, high) {
  const shroud = mat(0xe6e9ef, 0.5), end = joined - XH.behind;
  box(socket, XH.front - 1.2, high, width, shroud, (XH.front + 1.2) / 2, high / 2, 0);
  box(socket, XH.behind + 1.2, XH.low, width, shroud, (1.2 - XH.behind) / 2, XH.low / 2, 0);
  box(plug, XH.plug, high - 1.4, width - 1.4, mat(0xbac2de, 0.5), end - XH.plug / 2, high / 2, 0);
  box(plug, 2.4, 0.9, width * 0.4, mat(0xf9e2af, 0.5), end - 1.2, high - 0.3, 0);   // the key
}

// --- The small boards, from BOARD_LAYOUTS in config.py ---
// Perfboard on 3 mm nylon feet: its top surface is BOARD_TOP above whatever it stands on.
export const BOARD_TOP = 4.6;
const PITCH = rig.breadboard_pitch_mm;
export const UNDER = 0.7, OVER = 3.2;   // to the middle of a wire: from the solder side down, and from the top up, clear of the back of a socket
export const boardSpec = (key) => rig.boards[key];
export function perfboard(parent, key) {
  const { size_mm: [width, length], foot_mm: [foot, inset], columns, rows } = boardSpec(key);
  box(parent, width, 1.6, length, mat(0x6b4f2a, 0.7), 0, BOARD_TOP - 0.8, 0).userData.plate = true;
  [-1, 1].forEach((sx) => [-1, 1].forEach((sz) => cylinder(parent, foot, 3, mat(0xe6e9ef), sx * (width / 2 - inset), 1.5, sz * (length / 2 - inset), 12)));
  // Every hole, with its ring of copper.
  const along = (count, side) => { const more = Math.floor((side / 2 - (count - 1) / 2 * PITCH - 0.6) / PITCH), n = count + 2 * more; return Array.from({ length: n }, (_, i) => (i - (n - 1) / 2) * PITCH); };
  const places = along(rows, length).flatMap((z) => along(columns.length, width).map((x) => new THREE.Matrix4().makeTranslation(x, BOARD_TOP, z)));
  [[0.85, 0.06, mat(0xc58b4e, 0.45, 0.4)], [0.5, 0.07, mat(0x2b2016, 0.9)]].forEach(([r, high, material]) => {
    const dots = new THREE.InstancedMesh(new THREE.CylinderGeometry(r, r, high, 10), material, places.length);
    places.forEach((at, i) => dots.setMatrixAt(i, at));
    parent.add(dots);
  });
  // On the solder side a short bare wire joins each leg to the hole beside it, where a wire from elsewhere comes in.
  const { legs, wire_holes: holes } = boardSpec(key);
  Object.entries(holes).filter(([end]) => legs[end]).forEach(([end, [x, z]]) => {
    const [lx, lz] = legs[end], y = BOARD_TOP - 1.6 - UNDER;
    box(parent, Math.abs(x - lx) + 0.6, 0.6, Math.abs(z - lz) + 0.6, metal(0xc0c5ce), (x + lx) / 2, y, (z + lz) / 2).userData.link = true;
  });
}
// The points that wires start and end on: every leg, and every hole where a wire from elsewhere is soldered in ('@' and its end).
export function boardPins(parent, key) {
  const { pins: here, wire_holes: holes } = boardSpec(key);
  Object.entries(here).forEach(([end, [x, z]]) => pin(end, parent, x, BOARD_TOP, z));
  Object.entries(holes).forEach(([end, [x, z]]) => pin(`@${end}`, parent, x, BOARD_TOP, z));
}
export const facingTurn = { 'x+': 0, 'x-': Math.PI, 'z+': -Math.PI / 2, 'z-': Math.PI / 2 };   // from a part built towards +X
// A group for a part that lies between two of its legs. Its X runs from the first to the second, and it is *half* long either way.
function between(parent, key, name, first, second) {
  const { legs, parts } = boardSpec(key), [a, b] = [legs[`${name}.${first}`], legs[`${name}.${second}`]], { lean_mm: lean } = parts[name];
  const turned = group(parent, (a[0] + b[0]) / 2, 0, (a[1] + b[1]) / 2), dx = b[0] - a[0], dz = b[1] - a[1], half = Math.hypot(dx, dz) / 2;
  turned.rotation.y = -Math.atan2(dz, dx);
  return { turned, half, shift: (lean[0] * dx + lean[1] * dz) / (2 * half) };
}
const sizeOf = (part) => rig.parts[part].size_mm;
export function layResistor(parent, key, name) {
  const { turned, half, shift } = between(parent, key, name, 1, 2), [long, wide] = sizeOf('resistor');
  axial(turned, -half, half, 0, long, wide / 2, 0xd9b98b, bandsOf(boardSpec(key).parts[name].value), shift);
  return turned;
}
// The band marks the cathode.
export function layDiode(parent, key, name, colour, band) {
  const { turned, half, shift } = between(parent, key, name, 'anode', 'cathode'), [long, wide] = sizeOf(boardSpec(key).parts[name].part);
  axial(turned, -half, half, 0, long, wide / 2, colour, [[long * 0.33, band]], shift);
  return turned;
}
// Something that stands on two legs: a capacitor or the fuse. *build* gets the group at the middle of its body.
export function stand(parent, key, name, build, first = 1, second = 2) {
  const { turned, half } = between(parent, key, name, first, second), { lean_mm: [x, z] } = boardSpec(key).parts[name];
  const at = group(turned), back = turned.rotation.y;
  at.position.set(x * Math.cos(back) - z * Math.sin(back), 0, x * Math.sin(back) + z * Math.cos(back));   // the lean is given along the board
  build(at, half);
  return turned;
}
// The 3.5 mm socket. Its origin is the sleeve's pin; its nose points towards +X before it is turned.
const MINI = rig.mini_socket;
export function miniSocket(parent, key, name, colour = 0x181825) {
  const { legs, parts } = boardSpec(key), [x, z] = legs[`${name}.sleeve`], socket = group(parent, x, 0, z), [wide, deep, high] = MINI.body_mm, front = MINI.pin_rows_mm[0];
  socket.rotation.y = facingTurn[parts[name].facing];
  box(socket, deep, high, wide, mat(colour, 0.6), front - deep / 2, high / 2, 0);
  const [across, out] = MINI.nose_mm, nose = (r, long, at, material) => { cylinder(socket, r, long, material, at, MINI.axis_mm, 0, 24).rotation.z = Math.PI / 2; };
  nose(across / 2, out, front + out / 2, metal(0xc0c5ce));
  nose(MINI.hole_mm / 2, 0.1, front + out, mat(0x08080c));
  return socket;
}
// Where a plug that is pushed into that socket starts, and which way it points.
export function mouthOf(key, name) {
  const { legs, parts } = boardSpec(key), [x, z] = legs[`${name}.sleeve`], { facing } = parts[name], out = MINI.pin_rows_mm[0] + MINI.nose_mm[1], sign = facing[1] === '+' ? 1 : -1;
  return { at: facing[0] === 'x' ? [x + sign * out, BOARD_TOP + MINI.axis_mm, z] : [x, BOARD_TOP + MINI.axis_mm, z + sign * out], turn: facingTurn[facing] + Math.PI / 2 };
}
// A pair of XH parts on its pins, opening the way that the layout says.
export function xhOnBoard(socketParent, plugParent, key, name, joined, high) {
  const { parts } = boardSpec(key), { body_mm: [x0, x1, z0, z1], facing } = parts[name], along = facing[0] === 'x', wide = along ? z1 - z0 : x1 - x0, sign = facing[1] === '+' ? 1 : -1;
  const x = along ? (sign > 0 ? x0 + XH.behind : x1 - XH.behind) : (x0 + x1) / 2, z = along ? (z0 + z1) / 2 : (sign > 0 ? z0 + XH.behind : z1 - XH.behind);
  const [socket, plug] = [socketParent, plugParent].map((parent) => { const g = group(parent, x, BOARD_TOP, z); g.rotation.y = facingTurn[facing]; return g; });
  xhPair(socket, plug, wide, joined, high);
  return { socket, plug, x, z };
}

// Named points that wires start and end on. Each moves with the part that owns it.
export const pins = {};
export function pin(name, parent, x, y, z) {
  const anchor = group(parent, x, y, z);
  anchor.name = `pin:${name}`;
  pins[name] = anchor;
  return anchor;
}
// A pin's position in the millimetre frame of the root.
export const pinPosition = (name) => world.worldToLocal(pins[name].getWorldPosition(new THREE.Vector3()));
