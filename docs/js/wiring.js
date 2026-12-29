// Sensor wires that follow the sensors wherever they move.
import * as THREE from 'three';
import { scene } from './stage.js';
import { interactables, makePulse, ownMaterials, signalPulses } from './registry.js';
import { capGroup, espPinWorld, trsGroup } from './bench.js';
import { memsGroup, memsPinLocal, phone, piezoBlackLocal, piezoGroup, piezoRedLocal } from './phone.js';

// Sensor wiring: built once, then re-routed whenever the sensors move.
const wiresGroup = new THREE.Group(); scene.add(wiresGroup);
const spiWireSpecs = [
  { id: 'wire_3v3', col: 0xf38ba8 }, { id: 'wire_gnd', col: 0x313244 },
  { id: 'wire_sck', col: 0xf9e2af }, { id: 'wire_mosi', col: 0x89b4fa },
  { id: 'wire_miso', col: 0xa6e3a1 }, { id: 'wire_cs', col: 0xcba6f7 }
];

// Rewrite an existing TubeGeometry in place so it follows *curve*.
const tubePoint = new THREE.Vector3(), tubeNormal = new THREE.Vector3();
function updateTube(geometry, curve) {
  const { tubularSegments, radialSegments, radius } = geometry.parameters;
  const { position, normal } = geometry.attributes;
  const frames = curve.computeFrenetFrames(tubularSegments, false);
  let v = 0;
  for (let i = 0; i <= tubularSegments; i++) {
    curve.getPointAt(i / tubularSegments, tubePoint);
    for (let j = 0; j <= radialSegments; j++, v++) {
      const a = (j / radialSegments) * Math.PI * 2;
      tubeNormal.set(0, 0, 0)
        .addScaledVector(frames.normals[i], -Math.cos(a))
        .addScaledVector(frames.binormals[i], Math.sin(a)).normalize();
      normal.setXYZ(v, tubeNormal.x, tubeNormal.y, tubeNormal.z);
      position.setXYZ(v, tubePoint.x + radius * tubeNormal.x, tubePoint.y + radius * tubeNormal.y, tubePoint.z + radius * tubeNormal.z);
    }
  }
  position.needsUpdate = true; normal.needsUpdate = true;
  geometry.computeBoundingSphere();   // used for picking and culling
}

// *route* returns the curve's points from the sensors' current world positions.
export const wires = [];
function addWire({ compId, path, colour, radius, segments, route, pulse }) {
  const curve = new THREE.CatmullRomCurve3(route());
  const mesh = new THREE.Mesh(new THREE.TubeGeometry(curve, segments, radius, 8, false), new THREE.MeshStandardMaterial({ color: colour, roughness: 0.55 }));
  mesh.castShadow = true;
  mesh.userData.compId = compId; mesh.userData.path = path;
  ownMaterials(mesh);
  wiresGroup.add(mesh);
  interactables.push(mesh);
  wires.push({ compId, curve, mesh, route });
  if (pulse) signalPulses.push({ curve, mesh: makePulse(pulse.colour, 0.1), speed: pulse.speed, t: pulse.t, path });
}

phone.updateWorldMatrix(true, true);

// --- Path A: 6 SPI wires from MEMS pins to ESP32 header ---
spiWireSpecs.forEach((spec, idx) => addWire({
  compId: spec.id, path: 'A', colour: spec.col, radius: 0.05, segments: 36,
  pulse: { colour: spec.col, speed: 0.45 + idx * 0.03, t: idx * 0.15 },
  route: () => {
    const start = memsGroup.localToWorld(memsPinLocal[idx].clone());
    const end = espPinWorld[idx].clone();
    const lift = Math.max(start.y, 2.2) + 1.0 + idx * 0.06;
    return [start, new THREE.Vector3(start.x - 1.4, lift, start.z + 0.1), new THREE.Vector3(end.x + 1.9, end.y + 1.3 + idx * 0.05, end.z - 0.1), end];
  }
}));

// --- Path B: piezo leads -> TRS screw terminal (via the 1 µF cap region) ---
addWire({
  compId: 'piezo', path: 'B', colour: 0xf38ba8, radius: 0.048, segments: 40,
  pulse: { colour: 0xfab387, speed: 0.65, t: 0 },
  route: () => {
    const start = piezoGroup.localToWorld(piezoRedLocal.clone());
    return [start, new THREE.Vector3(start.x + 1.8, Math.max(start.y, 1.6) + 0.4, start.z + 0.2),
      new THREE.Vector3(capGroup.position.x - 0.2, 0.9, capGroup.position.z),
      new THREE.Vector3(trsGroup.position.x - 0.55, 0.5, trsGroup.position.z - 0.4)];
  }
});
addWire({
  compId: 'piezo', path: 'B', colour: 0x262836, radius: 0.048, segments: 40,
  route: () => {
    const start = piezoGroup.localToWorld(piezoBlackLocal.clone());
    return [start, new THREE.Vector3(start.x + 1.9, Math.max(start.y, 1.5) + 0.2, start.z + 0.7),
      new THREE.Vector3(trsGroup.position.x - 1.2, 0.5, trsGroup.position.z + 0.5),
      new THREE.Vector3(trsGroup.position.x - 0.55, 0.45, trsGroup.position.z + 0.4)];
  }
});

// Re-route only when the sensors have moved by more than about 0.02 mm.
const wiredAt = { mems: new THREE.Vector3(Infinity, 0, 0), piezo: new THREE.Vector3(Infinity, 0, 0) };
const sensorPos = new THREE.Vector3();
export function updateWiring() {
  phone.updateWorldMatrix(true, true);
  const moved = [[memsGroup, wiredAt.mems], [piezoGroup, wiredAt.piezo]].map(([group, last]) => {
    group.getWorldPosition(sensorPos);
    if (sensorPos.distanceTo(last) < 0.001) return false;
    last.copy(sensorPos); return true;
  });
  if (!moved.includes(true)) return;
  wires.forEach((w) => {
    w.curve.points = w.route();
    w.curve.updateArcLengths();
    updateTube(w.mesh.geometry, w.curve);
  });
}
