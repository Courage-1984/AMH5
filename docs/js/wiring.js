// Every wire and cable, drawn from the netlist between named pins. Millimetres throughout.
import * as THREE from 'three';
import { netlist } from './data.js';
import { sensorsAway, state } from './state.js';
import { partOfNet, wireShown } from './components.js';
import { world } from './units.js';
import { group, mat, pinPosition } from './parts.js';
import { registerComp, signalPulses } from './registry.js';
import { boardOf, isSensor, route } from './routes.js';
import { cradlePhoneY, plug } from './cradle.js';
import { phoneAssembly } from './phone.js';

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

// Where a sensor's pin will be once the phone lies in the cradle.
const pinInCradle = (end) => {
  const p = phoneAssembly.worldToLocal(world.localToWorld(pinPosition(end)));
  p.y += cradlePhoneY;
  return p;
};
// The bay's side of a sensor wire, up to where the connector parts.
function bayPart(points, fromSensor) {
  const out = fromSensor ? points : [...points].reverse();
  const i = out.findLastIndex((p) => p.x > plug.xSplit);
  const cut = out[i].clone().lerp(out[i + 1], (out[i].x - plug.xSplit) / (out[i].x - out[i + 1].x));
  const rest = [cut, ...out.slice(i + 1)];
  return fromSensor ? rest : rest.reverse();
}

// Redraw the wires whose ends moved. Returns whether any did.
export function updateWiring() {
  world.updateWorldMatrix(true, true);
  let changed = false;
  wires.forEach((w) => {
    w.mesh.visible = wireShown(w);
    if (!w.mesh.visible) return;
    const cut = sensorsAway() && (isSensor(w.from) || isSensor(w.to));
    const at = (end) => (cut && isSensor(end) ? pinInCradle(end) : pinPosition(end));
    const a = at(w.from), b = at(w.to);
    if (w.rig === state.rig && w.cut === cut && a.distanceTo(w.a) < 0.02 && b.distanceTo(w.b) < 0.02) return;
    w.a.copy(a); w.b.copy(b); w.rig = state.rig; w.cut = cut; changed = true;
    const points = route(w, a, b);
    w.curve.set(cut ? bayPart(points, isSensor(w.from)) : points);
    updateTube(w.mesh.geometry, w.curve);
  });
  return changed;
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
