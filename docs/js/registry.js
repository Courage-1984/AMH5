// Clickable parts, callouts and signal pulses.
import * as THREE from 'three';
import { COMPONENT_DB } from './components.js';
import { MM } from './units.js';

export const interactables = [];
export const calloutAnchors = [];
export const signalPulses = [];

// Give every registered mesh its own material, so fading one part never fades
// another that happened to share it, and remember its designed opacity.
const ownedMaterials = new Set();
function ownMaterial(material) {
  const own = ownedMaterials.has(material) ? material.clone() : material;
  ownedMaterials.add(own);
  own.userData.baseOpacity = material.userData.baseOpacity ?? material.opacity;
  own.userData.baseTransparent = material.userData.baseTransparent ?? material.transparent;
  return own;
}
export function ownMaterials(mesh) {
  mesh.material = Array.isArray(mesh.material) ? mesh.material.map(ownMaterial) : ownMaterial(mesh.material);
}

export function registerComp(obj, compId) {
  const meta = COMPONENT_DB[compId];
  if (!meta) throw new Error(`no inspector entry for ${compId}`);
  obj.traverse((child) => {
    if (child.isMesh && !child.userData.compId) {
      child.userData.compId = compId;
      child.userData.path = meta.path;
      ownMaterials(child);
      child.castShadow = !child.material.transparent;
      child.receiveShadow = true;
      interactables.push(child);
    }
  });
}

// *offset* is in millimetres above the object's origin.
export function addCallout(id, label, pathClass, obj, x = 0, y = 0, z = 0) {
  calloutAnchors.push({ id, label, pathClass, obj, offset: new THREE.Vector3(x, y, z).multiplyScalar(MM) });
}

// True when the object and all its ancestors are shown.
export function objectVisible(obj) {
  let o = obj;
  while (o) { if (!o.visible) return false; o = o.parent; }
  return true;
}
