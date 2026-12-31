// The section: one flat cut through everything but the desk and the laptop. What it cuts is filled in and hatched, as in a
// technical drawing, so a cut part looks solid. The faces are worked out from the shapes themselves.
import * as THREE from 'three';
import { interactables, objectVisible } from './registry.js';
import { scene } from './stage.js';
import { state } from './state.js';
import { MM } from './units.js';

// The cut moves along one of the phone's axes: X across it, Y towards its Lightning port, or Z as the height above the desk.
// *cutAt* is in millimetres, from the middle of the phone or from the desk. The far side of the axis is taken away; Flip keeps that one.
const towards = new THREE.Vector3();
export function cutDirection(axis = state.cutAxis, out = towards) {
  if (axis === 'x') return out.set(1, 0, 0);
  if (axis === 'z') return out.set(0, 1, 0);
  return out.set(0, 0, state.rig === 'cradle' ? 1 : -1);   // on the foam and the desk the phone lies the other way up
}
const NUDGE = 0.013;   // no part has a face just there, so the cut never runs along one
export const cutPlane = new THREE.Plane();
const planes = [cutPlane];
export const cutOn = () => state.sectionCut;
// Drawn things that are no part of the rig, such as the running dots, end at the cut as well.
const alsoCut = new Set();
export const cutToo = (material) => alsoCut.add(material);
export const spared = (id) => id === 'desk' || id === 'laptop';
export function placeCut() {
  const side = state.cutFlip ? 1 : -1;
  cutPlane.normal.copy(cutDirection()).multiplyScalar(side);
  cutPlane.constant = -side * ((state.fx.cutAt ?? state.cutAt) + NUDGE) * MM;
  alsoCut.forEach((m) => {
    const wanted = cutOn() ? planes : null;
    if (m.clippingPlanes !== wanted) { m.clippingPlanes = wanted; m.needsUpdate = true; }
  });
}
export const planesFor = (id) => (cutOn() && !spared(id) ? planes : null);
export const cutAway = (point) => cutOn() && cutPlane.distanceToPoint(point) < 0;

// --- The filled faces ---
// They are drawn after everything solid, the largest first, so that a screw shows in its boss. Then their depth is set, for
// whatever is see-through and drawn later.
const geometry = new THREE.BufferGeometry();
const hatched = new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.DoubleSide, transparent: true, depthWrite: false });
hatched.onBeforeCompile = (shader) => {
  shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>',
    'float stripe = step(0.72, fract((gl_FragCoord.x + gl_FragCoord.y) / 9.0));\n  outgoingLight *= 1.0 - 0.38 * stripe;\n  #include <opaque_fragment>');
};
const depthOnly = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide, transparent: true, colorWrite: false });
const faces = [new THREE.Mesh(geometry, hatched), new THREE.Mesh(geometry, depthOnly)];
faces.forEach((mesh, i) => { mesh.renderOrder = i - 2; mesh.frustumCulled = false; mesh.visible = false; scene.add(mesh); });

const areaOf = (loop) => { let sum = 0; for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) sum += loop[j].x * loop[i].y - loop[i].x * loop[j].y; return sum / 2; };
function holds(loop, p) {
  let inside = false;
  for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
    const a = loop[i], b = loop[j];
    if (a.y > p.y !== b.y > p.y && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y) + a.x) inside = !inside;
  }
  return inside;
}
// The closed outlines in which *flat* cuts a mesh, as points in the plane, in millimetres. *u* and *v* span the plane.
const local = new THREE.Plane(), inverse = new THREE.Matrix4(), point = new THREE.Vector3();
let depth = new Float32Array(0);
function outlines(mesh, u, v) {
  const { position } = mesh.geometry.attributes, index = mesh.geometry.index?.array, at = position.array, count = position.count;
  local.copy(cutPlane).applyMatrix4(inverse.copy(mesh.matrixWorld).invert());
  const { x: nx, y: ny, z: nz } = local.normal, c = local.constant;
  if (depth.length < count) depth = new Float32Array(count * 2);
  let above = false, below = false;
  for (let i = 0, k = 0; i < count; i++, k += 3) { const d = nx * at[k] + ny * at[k + 1] + nz * at[k + 2] + c; depth[i] = d; if (d >= 0) above = true; else below = true; }
  if (!above || !below) return [];
  const ids = new Map(), points = [], links = [];
  // A point on the edge between a vertex above the cut and one below it. Always worked out in that order, so that the
  // two triangles that share an edge agree on it.
  const crossing = (a, b) => {
    const t = depth[a] / (depth[a] - depth[b]), i = a * 3, j = b * 3;
    point.set(at[i] + (at[j] - at[i]) * t, at[i + 1] + (at[j + 1] - at[i + 1]) * t, at[i + 2] + (at[j + 2] - at[i + 2]) * t).applyMatrix4(mesh.matrixWorld);
    const x = point.dot(u) / MM, y = point.dot(v) / MM, key = Math.round(x * 500) * 4194304 + Math.round(y * 500);
    let id = ids.get(key);
    if (id === undefined) { id = points.length; ids.set(key, id); points.push(new THREE.Vector2(x, y)); links.push([]); }
    return id;
  };
  const corners = index ? index.length : count;
  for (let k = 0; k < corners; k += 3) {
    const a = index ? index[k] : k, b = index ? index[k + 1] : k + 1, d = index ? index[k + 2] : k + 2;
    const pa = depth[a] >= 0, pb = depth[b] >= 0, pd = depth[d] >= 0;
    if (pa === pb && pb === pd) continue;
    const alone = pa === pb ? d : pa === pd ? b : a, [one, two] = alone === a ? [b, d] : alone === b ? [a, d] : [a, b], up = depth[alone] >= 0;
    const p = up ? crossing(alone, one) : crossing(one, alone), q = up ? crossing(alone, two) : crossing(two, alone);
    if (p !== q) { links[p].push(q); links[q].push(p); }
  }
  // Follow the links round. A surface that is not closed, such as printed text, gives no loop and is left out.
  const loops = [];
  for (let start = 0; start < points.length; start++) {
    if (!links[start].length) continue;
    const loop = [];
    let here = start, next;
    while ((next = links[here].pop()) !== undefined) {
      const back = links[next].indexOf(here);
      if (back >= 0) links[next].splice(back, 1);
      loop.push(points[here]);
      here = next;
      if (here === start) break;
    }
    if (here === start && loop.length > 2) loops.push(loop);
  }
  return loops;
}

const u = new THREE.Vector3(), v = new THREE.Vector3(), base = new THREE.Vector3(), sphere = new THREE.Sphere();
export const cutBox = new THREE.Box3();   // around the faces, in millimetres
export let cutFaces = [];                 // { id, area } of each, for the browser checks
export function drawCut() {
  const on = cutOn();
  faces.forEach((mesh) => { mesh.visible = on; });
  if (!on) { cutFaces = []; return; }
  const n = cutPlane.normal;
  u.set(n.y, n.z, n.x); v.crossVectors(n, u);
  base.copy(n).multiplyScalar(-cutPlane.constant);
  const found = [];
  interactables.forEach((mesh) => {
    const { compId } = mesh.userData, material = [mesh.material].flat()[0];
    if (spared(compId) || mesh.isInstancedMesh || !material.visible || material.opacity < 0.5 || !(mesh.layers.mask & 1) || !objectVisible(mesh)) return;
    if (!mesh.geometry.boundingSphere) mesh.geometry.computeBoundingSphere();
    sphere.copy(mesh.geometry.boundingSphere).applyMatrix4(mesh.matrixWorld);
    if (Math.abs(cutPlane.distanceToPoint(sphere.center)) > sphere.radius) return;   // most parts are nowhere near it
    const loops = outlines(mesh, u, v).map((loop) => ({ loop, area: Math.abs(areaOf(loop)) })).filter(({ area }) => area > 1e-3).sort((a, b) => b.area - a.area);
    // A loop inside another one is a hole in it, and one inside a hole is solid again.
    loops.forEach((entry, i) => {
      const around = loops.slice(0, i).filter((other) => holds(other.loop, entry.loop[0]));
      if (around.length % 2) { around.at(-1).holes?.push(entry.loop); around.at(-1).area -= entry.area; } else entry.holes = [];
    });
    loops.filter(({ holes }) => holes).forEach((entry) => found.push({ ...entry, id: compId, colour: material.color }));
  });
  found.sort((a, b) => b.area - a.area);
  const position = [], colour = [];
  cutBox.makeEmpty();
  found.forEach(({ loop, holes, colour: c }) => {
    const all = [loop, ...holes].flat();
    THREE.ShapeUtils.triangulateShape(loop, holes).flat().forEach((i) => {
      point.copy(base).addScaledVector(u, all[i].x * MM).addScaledVector(v, all[i].y * MM);
      position.push(point.x, point.y, point.z);
      colour.push(c.r, c.g, c.b);
      cutBox.expandByPoint(point);
    });
  });
  cutBox.min.divideScalar(MM); cutBox.max.divideScalar(MM);
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  geometry.setAttribute('color', new THREE.Float32BufferAttribute(colour, 3));
  cutFaces = found.map(({ id, area }) => ({ id, area }));
}

// How far the cut can move: from one end of the rig to the other, without the boxes and cables beyond it.
const reach = new THREE.Box3(), one = new THREE.Box3();
export function cutRange() {
  reach.makeEmpty();
  interactables.forEach((o) => { if (objectVisible(o) && !/^(desk|laptop|usb_|umc|uca|jack_|rca_|phone_lead|sync_lead|wires_)/.test(o.userData.compId)) reach.union(one.setFromObject(o)); });
  const d = cutDirection(), ends = [reach.min.dot(d), reach.max.dot(d)].map((value) => value / MM).sort((a, b) => a - b);
  return [Math.ceil(ends[0]), Math.floor(ends[1])];
}
