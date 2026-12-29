// Every wire and cable, drawn from the netlist between named pins. Millimetres throughout.
import * as THREE from 'three';
import { netlist } from './data.js';
import { state } from './state.js';
import { partOfNet, wireShown } from './components.js';
import { world } from './units.js';
import { group, mat, pinPosition } from './parts.js';
import { registerComp, signalPulses } from './registry.js';
import { SHEATHS, boardOf, route } from './routes.js';

const COLOURS = { red: 0xf38ba8, black: 0x3a3b4d, orange: 0xfab387, blue: 0x89b4fa, green: 0xa6e3a1, purple: 0xcba6f7, white: 0xe6e9ef, yellow: 0xf9e2af, cable: 0x2a2b3a };
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const wireGroup = group(world);

// A polyline measured by arc length, so tube rings are evenly spaced and end exactly on the pins.
class Path extends THREE.Curve {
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
const laneCount = {};
netlist.nets.forEach((net) => {
  const cable = net.colour === 'cable';
  for (let i = 1; i < net.ends.length; i++) {
    const [from, to] = [net.ends[net.star ? 0 : i - 1], net.ends[i]];
    const curve = new Path();
    const lead = net.path === 'audio' || from.startsWith('sync_plug');   // one conductor of a shielded lead
    const radius = net.name === 'AUDIO_OUT' ? 1.3 : cable ? 2.2 : lead ? 0.9 : 0.4;   // 30 AWG silicone is about 0.8 mm across
    const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, cable || lead ? 240 : 180, radius, 8, false), mat(COLOURS[net.colour], 0.55));
    wireGroup.add(mesh);
    registerComp(mesh, partOfNet(net));
    mesh.userData.net = net.name;
    const wire = { net, from, to, curve, mesh, radius, a: V(Infinity, 0, 0), b: V(Infinity, 0, 0), lane: 0 };
    if (!cable && !(boardOf(from) && boardOf(from) === boardOf(to))) {
      laneCount[net.path] = (laneCount[net.path] ?? 0) + 1;
      wire.lane = laneCount[net.path] - 1;
    }
    wires.push(wire);
    if (net.path !== 'audio' && !(boardOf(from) && boardOf(from) === boardOf(to))) {
      const dot = new THREE.Mesh(new THREE.SphereGeometry(cable ? 3 : 1.3, 10, 10), new THREE.MeshBasicMaterial({ color: cable ? 0x89b4fa : COLOURS[net.colour] }));
      wireGroup.add(dot);
      signalPulses.push({ curve, mesh: dot, wire: mesh, speed: 160, t: (wires.length * 0.17) % 1 });
    }
  }
});

// The outer jacket of a cable whose conductors are wires of the netlist. They show where they leave it at each end.
const sheaths = SHEATHS.map(({ part, colour, radius, holds, centre }) => {
  const curve = new Path(), mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, 240, radius, 10, false), mat(colour, 0.6));
  wireGroup.add(mesh);
  registerComp(mesh, part);
  return { mesh, curve, centre, wires: wires.filter(holds) };
});
// Where each jacket that shows starts and ends, and the wires inside it.
export const jackets = () => sheaths.filter((s) => s.mesh.visible).map((s) => ({ part: s.mesh.userData.compId, curve: s.curve, wires: s.wires.filter((w) => w.mesh.visible) }));
export const cableLength = (part) => sheaths.find((s) => s.mesh.userData.compId === part).curve.len.at(-1);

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
    const a = pinPosition(w.from), b = pinPosition(w.to);
    if (w.rig === state.rig && a.distanceTo(w.a) < 0.02 && b.distanceTo(w.b) < 0.02) return;
    w.a.copy(a); w.b.copy(b); w.rig = state.rig; moved.add(w);
    w.curve.set(route(w, a, b));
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
    updateTube(s.mesh.geometry, s.curve);
  });
  return moved.size > 0;
}

// Dots run along the connected wires while a simulated event is being recorded.
export function movePulses(dt, running) {
  signalPulses.forEach((p) => {
    p.mesh.visible = running && p.wire.visible && !state.isolate;
    if (!p.mesh.visible) return;
    p.t = (p.t + dt * p.speed / p.curve.len.at(-1)) % 1;
    p.curve.getPoint(p.t, p.mesh.position);
  });
}
