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
