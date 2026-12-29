// The bare iPhone 14 Plus and the sensors on its rear glass.
// Canonical build: screen up (+Y), rear glass down (-Y), bottom edge +Z.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { rig } from './data.js';
import { PHONE_SIZE } from './components.js';
import { MM, toScene } from './units.js';
import { scene } from './stage.js';
import { addCallout, goldMat, metalMat, registerComp } from './registry.js';

export const PW = rig.phone.width_mm * MM;    // width  (X)
export const PL = rig.phone.length_mm * MM;   // length (Z)
export const PD = rig.phone.depth_mm * MM;    // depth  (Y)

// phoneAssembly holds the phone + sensors and vibrates / re-orients per mode.
export const phoneAssembly = new THREE.Group();
scene.add(phoneAssembly);
export const phone = new THREE.Group();
phoneAssembly.add(phone);

const frameMat = new THREE.MeshStandardMaterial({ color: 0x3a3d4a, metalness: 0.85, roughness: 0.3 });
const rearGlassMat = new THREE.MeshStandardMaterial({ color: 0x20222e, metalness: 0.5, roughness: 0.25 });
const screenMat = new THREE.MeshStandardMaterial({ color: 0x0d0e15, metalness: 0.2, roughness: 0.12 });

// Aluminium frame (rounded)
export const frame = new THREE.Mesh(new RoundedBoxGeometry(PW, PD, PL, 4, PD * 0.48), frameMat);
phone.add(frame);
// Flat rear glass (−Y), slightly inset
export const rearGlass = new THREE.Mesh(new RoundedBoxGeometry(PW * 0.94, PD * 0.14, PL * 0.96, 3, 0.05), rearGlassMat);
rearGlass.position.y = -PD * 0.5 + 0.01;
phone.add(rearGlass);
// Ceramic Shield front screen (+Y)
export const frontScreen = new THREE.Mesh(new RoundedBoxGeometry(PW * 0.92, PD * 0.1, PL * 0.95, 3, 0.05), screenMat);
frontScreen.position.y = PD * 0.5 - 0.005;
phone.add(frontScreen);

// Side buttons (volume + power) on the frame
const btnMat = metalMat(0x4a4d5e, 0.8, 0.3);
const pwrBtn = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.1, 0.8), btnMat); pwrBtn.position.set(PW / 2 + 0.01, 0, -PL * 0.18); phone.add(pwrBtn);
const volBtn = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.1, 1.2), btnMat); volBtn.position.set(-PW / 2 - 0.01, 0, -PL * 0.12); phone.add(volBtn);

// Rear: central MagSafe ring (torus) + Apple-ish dot
const magSafe = new THREE.Mesh(new THREE.TorusGeometry(PW * 0.26, 0.03, 12, 40),
  new THREE.MeshStandardMaterial({ color: 0x9399b2, metalness: 0.4, roughness: 0.5, transparent: true, opacity: 0.55 }));
magSafe.rotation.x = Math.PI / 2; magSafe.position.set(0, -PD * 0.5 - 0.02, 0); phone.add(magSafe);

// Rear: top-left dual camera bump (top = −Z; left when viewing the rear = +X)
export const camBump = new THREE.Mesh(new RoundedBoxGeometry(1.5, 0.14, 1.5, 3, 0.18),
  new THREE.MeshStandardMaterial({ color: 0x2a2c38, metalness: 0.7, roughness: 0.35 }));
camBump.position.set(PW * 0.26, -PD * 0.5 - 0.08, -PL * 0.34); phone.add(camBump);
const lensMat = new THREE.MeshStandardMaterial({ color: 0x0b0b12, metalness: 0.6, roughness: 0.2 });
[[0.3, -0.3], [-0.3, 0.3]].forEach(([dx, dz]) => {
  const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.33, 0.33, 0.12, 20), lensMat);
  lens.position.set(camBump.position.x + dx, -PD * 0.5 - 0.16, camBump.position.z + dz); phone.add(lens);
});

// Bottom edge (+Z): Lightning port slot + loudspeaker grille
const lightning = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.14, 0.12), new THREE.MeshStandardMaterial({ color: 0x0b0b12, roughness: 0.6 }));
lightning.position.set(0, 0, PL / 2 - 0.01); phone.add(lightning);
const speakerMat = new THREE.MeshStandardMaterial({ color: 0x0b0b12, roughness: 0.7 });
for (let i = 0; i < 4; i++) {
  const hole = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.12, 8), speakerMat);
  hole.rotation.x = Math.PI / 2; hole.position.set(0.7 + i * 0.12, 0, PL / 2 - 0.02); phone.add(hole);
}

// Internal Taptic Engine (LRA): lower right viewed from the rear, centre ~30 mm above the
// bottom edge. Scaled from Apple's repair photo, ±2 mm. Visible in X-Ray; glows during pulses.
const lra = rig.phone.taptic_engine;
export const lraMat = new THREE.MeshStandardMaterial({ color: 0x89b4fa, emissive: 0x89b4fa, emissiveIntensity: 0.3, metalness: 0.5, roughness: 0.3 });
export const lraMesh = new THREE.Mesh(new THREE.BoxGeometry((lra.x_max_mm - lra.x_min_mm) * MM, PD * 0.5, (lra.y_max_mm - lra.y_min_mm) * MM), lraMat);
const lraCentre = toScene((lra.x_min_mm + lra.x_max_mm) / 2, (lra.y_min_mm + lra.y_max_mm) / 2);
lraMesh.position.set(lraCentre.x, 0, lraCentre.z);
lraMesh.visible = false;
phone.add(lraMesh);
addCallout('taptic', 'Taptic Engine (LRA, lateral X)', 'mech', lraMesh, new THREE.Vector3(0, 0.6, 0.8));

registerComp(phone, 'phone');
addCallout('phone', `Bare ${rig.device.name} (${PHONE_SIZE} mm)`, 'mech', frame, new THREE.Vector3(0, PD + 0.6, -PL * 0.3));

// Lightning → 3.5 mm isolation adapter near the bottom edge (isolation callout)
const adapterGroup = new THREE.Group();
phone.add(adapterGroup);
const adapterBody = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.16, 0.5), new THREE.MeshStandardMaterial({ color: 0xe8e8ee, roughness: 0.5 }));
adapterBody.position.set(0, 0, PL / 2 + 0.3); adapterGroup.add(adapterBody);
const adapterPin = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.08, 0.2), metalMat(0xcdd6f4, 0.9, 0.3));
adapterPin.position.set(0, 0, PL / 2 + 0.06); adapterGroup.add(adapterPin);
registerComp(adapterGroup, 'lightning_adapter');
addCallout('lightning_adapter', 'Lightning→3.5 mm (kill speaker bleed)', 'mech', adapterBody, new THREE.Vector3(1.2, 0.5, 0.6));

// --- Sensors mounted on the lower rear glass (−Y), over the Taptic Engine ---
export const sensorsGroup = new THREE.Group();
phone.add(sensorsGroup);
const prestikMat = new THREE.MeshStandardMaterial({ color: 0xf9e2af, roughness: 0.85 });
const sensorY = -PD * 0.5 - 0.14;       // just under the rear glass
const sensorZ = PL / 2 - 1.3;           // near the bottom edge / Taptic

// MEMS breakout (Path A)
export const memsGroup = new THREE.Group();
memsGroup.position.set(-0.95, sensorY, sensorZ);
sensorsGroup.add(memsGroup);
const memsPcb = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.1, 1.3), new THREE.MeshStandardMaterial({ color: 0x0f766e, roughness: 0.4, metalness: 0.15 }));
memsGroup.add(memsPcb);
const qfn = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.08, 0.4), new THREE.MeshStandardMaterial({ color: 0x181825, roughness: 0.35 }));
qfn.position.set(0.1, -0.09, 0); memsGroup.add(qfn);
// 6 gold header pins along the outward edge (−X), facing down from the rear.
export const memsPinLocal = [];
for (let i = 0; i < 6; i++) {
  const pz = -0.5 + i * 0.2;
  const pin = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.2, 8), goldMat);
  pin.position.set(-0.6, -0.12, pz); pin.name = `mems_pin_${i}`; memsGroup.add(pin);
  memsPinLocal.push(new THREE.Vector3(-0.6, -0.12, pz));
}
// XYZ gizmo (on the MEMS): X lateral (red), Y length (green), Z normal (blue)
const gizmo = new THREE.Group(); memsGroup.add(gizmo);
const mkAxis = (dir, col) => gizmo.add(new THREE.ArrowHelper(dir, new THREE.Vector3(0.45, -0.12, -0.4), 0.75, col, 0.2, 0.11));
mkAxis(new THREE.Vector3(1, 0, 0), 0xf38ba8);   // X width
mkAxis(new THREE.Vector3(0, 0, 1), 0xa6e3a1);   // Y length
mkAxis(new THREE.Vector3(0, -1, 0), 0x89b4fa);  // Z normal (points away from rear glass)
// Prestik under the MEMS
[[-0.5, -0.4], [0.5, -0.4], [-0.5, 0.4], [0.5, 0.4]].forEach(([dx, dz]) => {
  const p = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.16, 0.1, 12), prestikMat);
  p.position.set(dx, 0.08, dz); memsGroup.add(p);
});
registerComp(memsGroup, 'lis3dh');
addCallout('lis3dh', 'LIS3DH / ADXL345 MEMS (SPI, 3.3 V)', 'path-a', memsPcb, new THREE.Vector3(-0.4, -0.9, -0.3));

// Piezo disc (Path B)
export const piezoGroup = new THREE.Group();
piezoGroup.position.set(0.95, sensorY, sensorZ + 0.2);
sensorsGroup.add(piezoGroup);
const brassDisc = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.95, 0.06, 36), metalMat(0xd4af37, 0.85, 0.25));
piezoGroup.add(brassDisc);
const ceramicDisc = new THREE.Mesh(new THREE.CylinderGeometry(0.6, 0.6, 0.08, 32), new THREE.MeshStandardMaterial({ color: 0xf5f5f5, roughness: 0.35 }));
ceramicDisc.position.y = -0.02; piezoGroup.add(ceramicDisc);
// Prestik under the brass rim only
for (let i = 0; i < 4; i++) {
  const ang = (i * Math.PI) / 2 + Math.PI / 4;
  const p = new THREE.Mesh(new THREE.CylinderGeometry(0.13, 0.15, 0.1, 12), prestikMat);
  p.position.set(Math.cos(ang) * 0.82, 0.07, Math.sin(ang) * 0.82); piezoGroup.add(p);
}
export const piezoRedLocal = new THREE.Vector3(0.5, -0.05, 0.3);   // solder joint on the ceramic
export const piezoBlackLocal = new THREE.Vector3(0.75, -0.03, 0.1); // solder joint on the brass rim
registerComp(piezoGroup, 'piezo');
addCallout('piezo', 'Passive Piezo Disc (brass rim only)', 'path-b', brassDisc, new THREE.Vector3(0.5, -0.7, 0.6));
