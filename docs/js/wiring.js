// Every wire and cable, drawn from the netlist between named pins. Millimetres throughout.
import * as THREE from 'three';
import { netlist, rig } from './data.js';
import { state } from './state.js';
import { partOfNet, wireShown } from './components.js';
import { world } from './units.js';
import { group, mat, pinPosition, pins } from './parts.js';
import { registerComp } from './registry.js';
import { SHEATHS, boardOf, route } from './routes.js';

const COLOURS = { red: 0xf38ba8, black: 0x3a3b4d, orange: 0xfab387, blue: 0x89b4fa, green: 0xa6e3a1, purple: 0xcba6f7, white: 0xe6e9ef, yellow: 0xf9e2af, cable: 0x2a2b3a };
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const wireGroup = group(world);

// A polyline measured by arc length, so tube rings are evenly spaced and end exactly on the pins.
export class Path extends THREE.Curve {
  constructor() { super(); this.pts = [V(0, 0, 0), V(0, 1, 0)]; this.len = [0, 1]; }
  set(points) {
    this.pts = points; this.len = [0];
    for (let i = 1; i < points.length; i++) this.len.push(this.len[i - 1] + points[i].distanceTo(points[i - 1]));
  }
  getPoint(t, out = new THREE.Vector3()) {
    const d = t * this.len.at(-1);
    let i = 1;
    while (i < this.len.length - 1 && this.len[i] < d) i++;
    return out.lerpVectors(this.pts[i - 1], this.pts[i], (d - this.len[i - 1]) / (this.len[i] - this.len[i - 1]));
  }
  getUtoTmapping(u) { return u; }
}

export const wires = [];
netlist.nets.forEach((net) => {
  const cable = net.colour === 'cable';
  for (let i = 1; i < net.ends.length; i++) {
    const [from, to] = [net.ends[net.star ? 0 : i - 1], net.ends[i]];
    const curve = new Path(), outside = !boardOf(from) || boardOf(from) !== boardOf(to);   // a link on one board is a thin bare wire
    const lead = outside && (net.path === 'audio' || from.startsWith('sync_plug'));   // one conductor of a shielded lead
    const radius = net.name === 'AUDIO_OUT' ? rig.adapter.cable_diameter_mm / 2 : cable ? 2.2 : lead ? 0.9 : outside ? 0.4 : 0.25;   // 30 AWG silicone is about 0.8 mm across, a bare link 0.5 mm
    const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, cable || lead ? 240 : 180, radius, 8, false), mat(net.name === 'AUDIO_OUT' ? 0xe4e4ea : COLOURS[net.colour], 0.55));
    wireGroup.add(mesh);
    registerComp(mesh, partOfNet(net));
    mesh.userData.net = net.name;
    // A wire from elsewhere has a hole of its own beside the leg that it belongs to.
    const at = [from, to].map((end) => (outside && pins[`@${end}`] ? `@${end}` : end));
    const wire = { net, from, to, at, curve, mesh, radius, a: V(Infinity, 0, 0), b: V(Infinity, 0, 0) };
    wires.push(wire);
  }
});

// The outer jacket of a cable whose conductors are wires of the netlist. They show where they leave it at each end.
const sheaths = SHEATHS.map(({ part, colour, radius, holds, centre }) => {
  const curve = new Path(), mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 240, radius, 10, false), mat(colour, 0.6));
  wireGroup.add(mesh);
  registerComp(mesh, part);
  return { mesh, curve, centre, radius, wires: wires.filter(holds) };
});
// Where each jacket that shows starts and ends, and the wires inside it.
export const jackets = () => sheaths.filter((s) => s.mesh.visible).map((s) => ({ part: s.mesh.userData.compId, mesh: s.mesh, curve: s.curve, radius: s.radius, wires: s.wires.filter((w) => w.mesh.visible) }));
export const cableLength = (part) => sheaths.find((s) => s.mesh.userData.compId === part).curve.len.at(-1);

// A ring every 1.3 mm keeps the tightest bend round. A short wire needs far fewer of them than a long cable.
const RINGS = [48, 96, 144, 240], EACH = 1.3;
function sized(mesh, curve) {
  const { tubularSegments, radius, radialSegments } = mesh.geometry.parameters, need = curve.len.at(-1) / EACH, rings = RINGS.find((n) => n >= need) ?? RINGS.at(-1);
  if (rings === tubularSegments) return;
  const { count } = mesh.geometry.drawRange;   // a wire that the tour is drawing stays drawn as far as it was
  mesh.geometry.dispose();
  mesh.geometry = new THREE.TubeGeometry(FLAT, rings, radius, radialSegments, false);   // its shape is written right after this
  if (count < Infinity) mesh.geometry.setDrawRange(0, Math.floor(count / tubularSegments / radialSegments / 6 * rings) * radialSegments * 6);
}
const FLAT = new Path();
// Rewrite an existing TubeGeometry in place so it follows *curve*.
const tubePoint = new THREE.Vector3(), tubeNormal = new THREE.Vector3();
function updateTube(geometry, curve) {
  const { tubularSegments, radialSegments, radius } = geometry.parameters;
  const { position, normal } = geometry.attributes;
  const frames = curve.computeFrenetFrames(tubularSegments, false);
  let v = 0;
  for (let i = 0; i <= tubularSegments; i++) {
    curve.getPoint(i / tubularSegments, tubePoint);
    for (let j = 0; j <= radialSegments; j++, v++) {
      const angle = (j / radialSegments) * Math.PI * 2;
      tubeNormal.set(0, 0, 0)
        .addScaledVector(frames.normals[i], -Math.cos(angle))
        .addScaledVector(frames.binormals[i], Math.sin(angle)).normalize();
      normal.setXYZ(v, tubeNormal.x, tubeNormal.y, tubeNormal.z);
      position.setXYZ(v, tubePoint.x + radius * tubeNormal.x, tubePoint.y + radius * tubeNormal.y, tubePoint.z + radius * tubeNormal.z);
    }
  }
  position.needsUpdate = true; normal.needsUpdate = true;
  geometry.computeBoundingSphere();   // used for picking and culling
}

// Redraw the wires whose ends moved. Returns whether any did.
export function updateWiring() {
  world.updateWorldMatrix(true, true);
  const moved = new Set();
  wires.forEach((w) => {
    w.mesh.visible = wireShown(w);
    if (!w.mesh.visible) return;
    const [a, b] = w.at.map(pinPosition);
    if (w.rig === state.rig && w.board === state.espBoard && a.distanceTo(w.a) < 0.02 && b.distanceTo(w.b) < 0.02) return;
    w.a.copy(a); w.b.copy(b); w.rig = state.rig; w.board = state.espBoard; moved.add(w);
    w.curve.set(route(w, a, b));
    sized(w.mesh, w.curve);
    updateTube(w.mesh.geometry, w.curve);
  });
  sheaths.forEach((s) => {
    const inside = s.wires.filter((w) => w.mesh.visible);
    s.mesh.visible = inside.length > 0;
    if (!s.mesh.visible) return;
    // Another audio box brings other wires, which may not have moved since they were last drawn.
    const key = [state.rig, state.audio, state.hubBuild, ...inside.map((w) => w.mesh.id)].join();
    if (key === s.key && !inside.some((w) => moved.has(w))) return;
    s.key = key;
    s.curve.set(s.centre(inside[0]));
    sized(s.mesh, s.curve);
    updateTube(s.mesh.geometry, s.curve);
  });
  return moved.size > 0;
}
