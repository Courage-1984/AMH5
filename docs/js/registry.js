// Clickable parts and label anchors.
import * as THREE from 'three';
import { COMPONENT_DB } from './components.js';
import { finish } from './textures.js';
import { MM } from './units.js';

export const interactables = [];
export const registered = { changes: 0 };   // counts up whenever that list changes, see skins.js
export const anchors = new Map();
export const roots = new Map();   // part ID: everything that was registered under it, for the build tour to move

// Give every registered mesh its own material, so fading one part never fades
// another that happened to share it, and remember its designed opacity.
const ownedMaterials = new Set();
function ownMaterial(material) {
  const own = ownedMaterials.has(material) ? material.clone() : material;
  ownedMaterials.add(own);
  own.userData.baseOpacity = material.userData.baseOpacity ?? material.opacity;
  own.userData.baseSide = material.userData.baseSide ?? material.side;
  own.userData.baseTransparent = material.userData.baseTransparent ?? material.transparent;
  return finish(own);
}
export function ownMaterials(mesh) {
  mesh.material = Array.isArray(mesh.material) ? mesh.material.map(ownMaterial) : ownMaterial(mesh.material);
}

export function registerComp(obj, compId) {
  registered.changes++;
  if (!COMPONENT_DB[compId]) throw new Error(`no inspector entry for ${compId}`);
  roots.set(compId, [...(roots.get(compId) ?? []), obj]);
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

// Shows one of several builds of the same thing. The others leave the scene and the list above, so nothing picks, frames,
// measures, turns or cuts them.
export function showOnly(parent, groups, name) {
  Object.entries(groups).forEach(([key, g]) => {
    const wanted = key === name;
    if (g.visible === wanted && (g.parent === parent) === wanted) return;
    g.visible = wanted; registered.changes++;
    if (wanted) parent.add(g); else parent.remove(g);
    const own = new Set();
    g.traverse((o) => { if (o.userData.compId && o.isMesh) own.add(o); });
    const others = interactables.filter((o) => !own.has(o));
    interactables.length = 0;
    interactables.push(...others, ...(wanted ? own : []));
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
