// Clickable parts, callouts and signal pulses, plus small shared part builders.
import * as THREE from 'three';
import { COMPONENT_DB } from './components.js';
import { scene } from './stage.js';

export const interactables = [];
export const calloutAnchors = [];
export const signalPulses = [];

// Give every registered mesh its own material, so fading one part never fades
// another that happened to share it, and remember its designed opacity.
const ownedMaterials = new Set();
function ownMaterial(mat) {
  const own = ownedMaterials.has(mat) ? mat.clone() : mat;
  ownedMaterials.add(own);
  own.userData.baseOpacity = mat.userData.baseOpacity ?? mat.opacity;
  return own;
}
export function ownMaterials(mesh) {
  mesh.material = Array.isArray(mesh.material) ? mesh.material.map(ownMaterial) : ownMaterial(mesh.material);
}

export function registerComp(obj, compId) {
  const meta = COMPONENT_DB[compId];
  if (!meta) return;
  obj.traverse((child) => {
    if (child.isMesh) {
      child.userData.compId = compId;
      child.userData.path = meta.path;
      ownMaterials(child);
      child.castShadow = true;
      child.receiveShadow = true;
      interactables.push(child);
    }
  });
}

export function addCallout(id, label, pathClass, obj, offset) {
  calloutAnchors.push({ id, label, pathClass, obj, offset });
}

export const metalMat = (color, m = 0.85, r = 0.25) => new THREE.MeshStandardMaterial({ color, metalness: m, roughness: r });
export const goldMat = metalMat(0xf9e2af, 0.9, 0.2);
export const screwMat = metalMat(0xcdd6f4, 0.9, 0.25);

export function createAxialResistor(bandColours, length = 1.2, radius = 0.11) {
  const grp = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, length * 0.55, 16),
    new THREE.MeshStandardMaterial({ color: 0xd9b98b, roughness: 0.45 }));
  body.rotation.z = Math.PI / 2; grp.add(body);
  bandColours.forEach((col, idx) => {
    const band = new THREE.Mesh(new THREE.CylinderGeometry(radius * 1.04, radius * 1.04, 0.06, 16),
      new THREE.MeshStandardMaterial({ color: col, roughness: 0.4 }));
    band.rotation.z = Math.PI / 2; band.position.x = -length * 0.18 + idx * 0.12; grp.add(band);
  });
  const lead = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, length, 8), metalMat(0xc0c5ce, 0.85, 0.25));
  lead.rotation.z = Math.PI / 2; grp.add(lead);
  return grp;
}

// A small axial diode (glass body + cathode band). Used for Path C 1N5819 Schottky.
export function createDiode(bodyColour, length = 0.6, radius = 0.1) {
  const grp = new THREE.Group();
  const body = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius, length * 0.6, 16),
    new THREE.MeshStandardMaterial({ color: bodyColour, roughness: 0.3, metalness: 0.1 }));
  body.rotation.z = Math.PI / 2; grp.add(body);
  const band = new THREE.Mesh(new THREE.CylinderGeometry(radius * 1.05, radius * 1.05, 0.08, 16),
    new THREE.MeshStandardMaterial({ color: 0xe6e9ef, roughness: 0.4 }));
  band.rotation.z = Math.PI / 2; band.position.x = length * 0.18; grp.add(band);
  const lead = new THREE.Mesh(new THREE.CylinderGeometry(0.028, 0.028, length, 8), metalMat(0xc0c5ce, 0.85, 0.25));
  lead.rotation.z = Math.PI / 2; grp.add(lead);
  return grp;
}

export function makePulse(color, r) {
  const m = new THREE.Mesh(new THREE.SphereGeometry(r, 10, 10), new THREE.MeshBasicMaterial({ color }));
  scene.add(m); return m;
}

// True when the object and all its ancestors are shown.
export function objectVisible(obj) {
  let o = obj;
  while (o) { if (!o.visible) return false; o = o.parent; }
  return true;
}
