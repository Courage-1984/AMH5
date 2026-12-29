// Every wire and cable, drawn from the netlist between named pins. Millimetres throughout.
import * as THREE from 'three';
import { netlist } from './data.js';
import { state } from './state.js';
import { world } from './units.js';
import { group, mat, pinPosition } from './parts.js';
import { objectVisible, registerComp, signalPulses } from './registry.js';
import { pathBBoard, pathCBoard, soundcard } from './bench.js';
import { channel } from './cradle.js';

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

// Round the corners of a polyline.
function fillet(corners, radius) {
  const c = corners.filter((p, i) => i === 0 || p.distanceTo(corners[i - 1]) > 0.01);
  const out = [c[0]];
  for (let i = 1; i < c.length - 1; i++) {
    const back = c[i - 1].clone().sub(c[i]), on = c[i + 1].clone().sub(c[i]);
    const r = Math.min(radius, back.length() / 2, on.length() / 2);
    const a = c[i].clone().addScaledVector(back.normalize(), r), b = c[i].clone().addScaledVector(on.normalize(), r);
    for (let k = 0; k <= 8; k++) {
      const t = k / 8;
      const p = a.clone().multiplyScalar((1 - t) ** 2).addScaledVector(c[i], 2 * t * (1 - t)).addScaledVector(b, t * t);
      if (p.distanceTo(out.at(-1)) > 1e-4) out.push(p);
    }
  }
  out.push(c.at(-1));
  return out;
}

const boardOf = (end) => (/^[rcd]\d\./.test(end) ? (/^(r1|c1)\./.test(end) ? pathBBoard : pathCBoard) : null);
const isSensor = (end) => /^(mems|piezo)\./.test(end);
const PIEZO_EXIT_Z = { 'piezo.ceramic': 56.5, 'piezo.brass': 54 };

// Corner points and bend radius of the wire from pin a to pin b in the current rig.
function route(w, a, b) {
  const cradled = state.rig === 'cradle';
  if (w.net.name === 'USB_DATA') {
    const over = cradled ? a.z - 10 : -148;   // clear the breadboard before dropping to the desk
    return [[a, V(a.x, a.y, over), V(a.x, 2.3, over - 25), V(-125, 2.3, b.z + 60), V(-125, 2.3, b.z), V(-105, b.y, b.z), b], 14];
  }
  if (w.net.name === 'USB_AUDIO') {
    const side = Math.sign(a.x), x = a.x + side * 30;
    return [[a, V(x, a.y, a.z), V(x, 2.3, a.z - 30), V(x, 2.3, b.z), V(b.x + side * 20, b.y, b.z), b], 14];
  }
  if (w.net.name === 'AUDIO_OUT') {
    const out = Math.sign(a.z);
    return [[a, V(a.x, a.y, a.z + out * 12), V(b.x, b.y, a.z + out * 24), b], 8];
  }
  // Joints on the same board are linked on its solder side.
  const board = boardOf(w.from);
  if (board && board === boardOf(w.to)) return [[a, V(a.x, a.y - 2.6, a.z), V(b.x, b.y - 2.6, b.z), b], 1];
  // C1 covers its own pads, so its output leaves underneath and comes up beside the board.
  if (w.from === 'c1.2') {
    const x = board.position.x + Math.sign(b.x - a.x) * 17, h = 22;
    return [[a, V(a.x, a.y - 2.6, a.z), V(x, a.y - 2.6, a.z), V(x, h, a.z), V(b.x, h, b.z), b], 4];
  }
  const sensor = isSensor(w.from) ? a : isSensor(w.to) ? b : null;
  if (cradled && sensor) {
    // Down into the cavity, out through the wall channel, along the bay in its own lane, then over to the pin.
    const other = sensor === a ? b : a, low = 10, lane = 15, over = 20;
    const z = PIEZO_EXIT_Z[sensor === a ? w.from : w.to] ?? sensor.z;
    const x = channel.x - 1.6 - w.lane * 1.15;
    const points = [sensor, V(sensor.x, low, sensor.z), V(sensor.x, low, z), V(x, low, z), V(x, lane, z), V(x, lane, other.z),
      V(x, over, other.z), V(other.x, over, other.z), other];
    return [sensor === a ? points : points.reverse(), 3];
  }
  const h = Math.max(a.y, b.y, cradled ? 14 : 0) + 9 + w.lane * 2.4;
  return [[a, V(a.x, h, a.z), V(b.x, h, b.z), b], cradled ? 4 : 22];
}

const compFor = (net) => ({ USB_DATA: 'usb_cable', USB_AUDIO: 'soundcard', AUDIO_OUT: 'lightning_adapter' })[net.name]
  ?? (net.path === 'A' ? `wire_${net.name.toLowerCase()}` : `wires_${net.path.toLowerCase()}`);

export const wires = [];
const laneCount = {};
netlist.nets.forEach((net) => {
  const cable = net.colour === 'cable';
  for (let i = 1; i < net.ends.length; i++) {
    const [from, to] = [net.ends[i - 1], net.ends[i]];
    const curve = new Path();
    const radius = net.name === 'AUDIO_OUT' ? 1.3 : cable ? 2.2 : 0.4;   // 30 AWG silicone is about 0.8 mm across
    const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, cable ? 160 : 140, radius, 8, false), mat(COLOURS[net.colour], 0.55));
    wireGroup.add(mesh);
    registerComp(mesh, compFor(net));
    const wire = { net, from, to, curve, mesh, radius, a: V(Infinity, 0, 0), b: V(Infinity, 0, 0), lane: 0 };
    // SPI wires take lanes 2 to 7; piezo and board wires reuse 0 and 1 and upwards on their own path.
    if (!cable && !(boardOf(from) && boardOf(from) === boardOf(to))) {
      laneCount[net.path] = (laneCount[net.path] ?? (net.path === 'A' ? 2 : 0)) + 1;
      wire.lane = laneCount[net.path] - 1;
    }
    wires.push(wire);
    if (net.path !== 'audio' && !(boardOf(from) && boardOf(from) === boardOf(to))) {
      const dot = new THREE.Mesh(new THREE.SphereGeometry(cable ? 3 : 1.3, 10, 10), new THREE.MeshBasicMaterial({ color: cable ? 0x89b4fa : COLOURS[net.colour] }));
      wireGroup.add(dot);
      signalPulses.push({ curve, mesh: dot, wire: mesh, speed: 60, t: (wires.length * 0.17) % 1, path: net.path });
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

// Path B and Path C share one piezo, so only one of them is ever connected.
export function updateWiring() {
  pathCBoard.visible = state.pathCVisible;
  pathBBoard.visible = soundcard.visible = !state.pathCVisible;
  world.updateWorldMatrix(true, true);
  let changed = false;
  wires.forEach((w) => {
    w.mesh.visible = w.net.path === 'C' ? state.pathCVisible : w.net.path === 'B' ? !state.pathCVisible : true;
    if (!w.mesh.visible) return;
    const a = pinPosition(w.from), b = pinPosition(w.to);
    if (w.rig === state.rig && a.distanceTo(w.a) < 0.02 && b.distanceTo(w.b) < 0.02) return;
    w.a.copy(a); w.b.copy(b); w.rig = state.rig; changed = true;
    w.curve.set(fillet(...route(w, a, b)));
    updateTube(w.mesh.geometry, w.curve);
  });
  return changed;
}

export function movePulses(dt) {
  signalPulses.forEach((p) => {
    p.mesh.visible = objectVisible(p.wire) && (state.activePath === 'all' || state.activePath === p.path);
    if (!p.mesh.visible) return;
    p.t = (p.t + dt * p.speed / p.curve.len.at(-1)) % 1;
    p.curve.getPoint(p.t, p.mesh.position);
  });
}
