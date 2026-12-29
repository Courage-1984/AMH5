// Clickable parts, label anchors and signal pulses.
import * as THREE from 'three';
import { COMPONENT_DB } from './components.js';
import { MM } from './units.js';

export const interactables = [];
export const anchors = new Map();
export const signalPulses = [];

// Give every registered mesh its own material, so fading one part never fades
// another that happened to share it, and remember its designed opacity.
const ownedMaterials = new Set();
function ownMaterial(material) {
  const own = ownedMaterials.has(material) ? material.clone() : material;
  ownedMaterials.add(own);
  own.userData.baseOpacity = material.userData.baseOpacity ?? material.opacity;
  own.userData.baseSide = material.userData.baseSide ?? material.side;
  own.userData.baseTransparent = material.userData.baseTransparent ?? material.transparent;
  return own;
}
export function ownMaterials(mesh) {
  mesh.material = Array.isArray(mesh.material) ? mesh.material.map(ownMaterial) : ownMaterial(mesh.material);
}

export function registerComp(obj, compId) {
  if (!COMPONENT_DB[compId]) throw new Error(`no inspector entry for ${compId}`);
  obj.traverse((child) => {
    if (child.isMesh && !child.userData.compId) {
      child.userData.compId = compId;
      ownMaterials(child);
      child.castShadow = !child.material.transparent;
      child.receiveShadow = true;
      interactables.push(child);
    }
  });
}

// The point a part's label points at: *x, y, z* millimetres from the object's origin.
export function addAnchor(id, obj, x = 0, y = 0, z = 0) {
  anchors.set(id, { obj, offset: new THREE.Vector3(x, y, z).multiplyScalar(MM) });
}

// True when the object and all its ancestors are shown.
export function objectVisible(obj) {
  let o = obj;
  while (o) { if (!o.visible) return false; o = o.parent; }
  return true;
}
