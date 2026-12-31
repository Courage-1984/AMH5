// Parts on their way in, for the build tour. While a step plays, state.fx.arrive lists what moves: [key, how far it still is from its place
// (1 to 0), the direction it comes from, millimetres, its group]. Those of one group move as one. Everything is put back before the next frame, so nothing here is ever a setting.
import * as THREE from 'three';
import { state } from './state.js';
import { pathCPlug } from './bench.js';
import { plugs } from './hub.js';
import { roots } from './registry.js';
import { wires } from './wiring.js';

// One of several alike, by its name: a jumper, or a plug at one end of a lead.
const pieces = new Map();
export function pieceOf(key) {
  if (pieces.has(key)) return pieces.get(key);
  const [id, name] = key.split(':'), found = [];
  (roots.get(id) ?? []).forEach((root) => root.traverse((o) => { if (o.name === name) found.push(o); }));
  if (!found.length) throw new Error(`no piece ${key}`);
  pieces.set(key, found);
  return found;
}
export const isPiece = (key) => key.includes(':') && !key.startsWith('wire:') && !key.startsWith('plug:');
const isTube = (o) => o.geometry?.type === 'TubeGeometry';
// The things in the scene behind a key. *tubes* are drawn from one end to the other instead of being moved.
export function thingsOf(key) {
  if (key.startsWith('wire:')) { const [from, to] = key.slice(5).split('>'); return { tubes: wires.filter((w) => w.from === from && w.to === to).map((w) => w.mesh), solids: [] }; }
  if (key.startsWith('plug:')) return { tubes: [], solids: [state.paths.C && key === 'plug:B' ? pathCPlug : plugs[key.slice(5)]] };
  if (isPiece(key)) return { tubes: [], solids: pieceOf(key) };
  const all = (roots.get(key) ?? []).filter((o) => !o.userData.net), solids = all.filter((o) => !isTube(o));
  const inside = (o) => { for (let p = o.parent; p; p = p.parent) if (solids.includes(p)) return true; return false; };
  return { tubes: all.filter(isTube), solids: solids.filter((o) => !inside(o)) };
}

const held = new Map(), cut = new Set();   // what was moved, with its own place, and the tubes that are drawn in part
const turn = new THREE.Quaternion(), away = new THREE.Vector3();
export function restArrivals() {
  held.forEach((at, o) => o.position.copy(at)); held.clear();
  cut.forEach((mesh) => mesh.geometry.setDrawRange(0, Infinity)); cut.clear();
}
const soft = (t) => t * t * (3 - 2 * t);
export function placeArrivals() {
  const moved = new Map();   // what moves in this frame, with its group
  const carried = (o, group) => { for (let p = o.parent; p; p = p.parent) if (moved.get(p) === group) return true; return false; };
  const coming = (state.fx.arrive ?? []).filter(([, left]) => left > 0).map((item) => [...item, thingsOf(item[0])]);
  coming.forEach(([,,,, group, { solids }]) => solids.forEach((o) => moved.set(o, group)));
  coming.forEach(([key, left, from, far, group, { tubes, solids }]) => {
    tubes.forEach((mesh) => {
      const { tubularSegments, radialSegments } = mesh.geometry.parameters;
      mesh.geometry.setDrawRange(0, Math.floor((1 - left) * tubularSegments) * radialSegments * 6); cut.add(mesh);
    });
    solids.forEach((o) => {
      if (!o.parent || carried(o, group)) return;   // it sits on something that moves already
      if (!held.has(o)) held.set(o, o.position.clone());
      // A plug comes out of its socket along its own axis, everything else from the side that the step names.
      if (typeof from === 'function') { o.position.add(away.set(...from(left)).applyQuaternion(o.parent.getWorldQuaternion(turn).invert())); return; }
      if (key.startsWith('plug:')) away.set(1, 0, 0).applyQuaternion(o.quaternion);
      else if (/^(jack_plugs|rca_plugs|phone_lead|sync_lead):/.test(key)) away.set(0, 0, 1).applyQuaternion(o.quaternion);
      else { away.set(...from).normalize(); o.parent.getWorldQuaternion(turn); away.applyQuaternion(turn.invert()); }
      o.position.addScaledVector(away, soft(left) * far);
    });
  });
}

// --- A step as a scene: first the camera flies there, then its parts come one after the other ---
const START = 0.75, EACH = 0.95;
// The USB cable's plug comes down in front of its tie, and only then slides in.
const rise = THREE.MathUtils.smoothstep, usbWay = (left) => [0, 22 * rise(left, 0.42, 1), -7 * rise(left, 0, 0.45)];
const OWN_WAY = { usb_cable: usbWay, usb_audio: [0, 0, -1], trs_plug: (left) => [0, 20 * rise(left, 0.42, 1), 16 * rise(left, 0, 0.45)] };   // plugs that belong to no lead
export function sceneOfStep(step) {
  if (step.swing) return { seconds: 3.6, fx: (t) => ({ [step.swing]: 1 - rise(t, START, 3.2) }) };   // a part with a movement of its own, in rig.js
  const coming = step.adds.length ? step.adds : step.moves ? step.moves.map((id) => [id]) : [], going = step.takes?.length && !step.adds.length ? [step.takes] : [];
  const groups = [...coming.map((keys) => [keys, 1]), ...(step.adds.length && step.moves ? step.moves.map((id) => [[id], 1]) : []), ...going.map((keys) => [keys, -1])];
  const apart = Math.min(0.6, 3.2 / Math.max(1, groups.length)), far = step.far ?? 24;
  return {
    seconds: Math.max(2, START + apart * Math.max(0, groups.length - 1) + EACH + 0.25),
    fx: (t) => ({ arrive: groups.flatMap(([keys, way], i) => {
      const k = THREE.MathUtils.clamp((t - START - i * apart) / EACH, 0, 1), left = way > 0 ? 1 - k : k;
      return keys.map((key) => [key, left, step.ways?.[key] ?? OWN_WAY[key] ?? step.from ?? [0, 1, 0], far, i]);
    }) }),
    events: step.demo ? [[1.1, step.demo]] : []
  };
}
