// Small builders for meshes and named connection points, all in millimetres.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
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
export function axial(parent, x1, x2, z, bodyLength, radius, bodyColour, bands) {
  const part = group(parent), mid = (x1 + x2) / 2, y = radius + 0.3;
  lead(part, [x1, 0, z], [x1, y, z]); lead(part, [x1, y, z], [x2, y, z]); lead(part, [x2, y, z], [x2, 0, z]);
  cylinder(part, radius, bodyLength, mat(bodyColour, 0.45), mid, y, z, 16).rotation.z = Math.PI / 2;
  bands.forEach(([offset, colour]) => { cylinder(part, radius * 1.05, 0.5, mat(colour), mid + offset, y, z, 16).rotation.z = Math.PI / 2; });
  return part;
}
const BAND = [0x11111b, 0x8b4513, 0xd32f2f, 0xfab387, 0xf9e2af, 0x22c55e];
// *zeros* is the third band: 2 for 1 kΩ, 3 for 10 kΩ, 5 for 1 MΩ. *digits* are the first two.
export const resistor = (parent, x1, x2, z, zeros, digits = [1, 0]) =>
  axial(parent, x1, x2, z, 6.3, 1.15, 0xd9b98b, [[-1.6, BAND[digits[0]]], [-0.6, BAND[digits[1]]], [0.4, BAND[zeros]], [1.9, 0xd4af37]]);

// Perfboard on 3 mm nylon feet: its top surface is BOARD_TOP above whatever it stands on.
export const BOARD_TOP = 4.6;
export function perfboard(parent, width = 32, length = 28, foot = 1.5, inset = 2) {
  box(parent, width, 1.6, length, mat(0x6b4f2a, 0.7), 0, BOARD_TOP - 0.8, 0);
  [-1, 1].forEach((sx) => [-1, 1].forEach((sz) => cylinder(parent, foot, 3, mat(0xe6e9ef), sx * (width / 2 - inset), 1.5, sz * (length / 2 - inset), 12)));
}
export const leg = (name, parent, x, z) => pin(name, parent, x, BOARD_TOP, z);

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
