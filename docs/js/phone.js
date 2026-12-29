// The bare iPhone 14 Plus and the sensors on its rear glass, built in millimetres.
// Canonical build: screen up (+Y), rear glass down (-Y), bottom edge +Z.
import * as THREE from 'three';
import { rig } from './data.js';
import { PHONE_SIZE } from './components.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { add, box, cylinder, group, label, mat, metal, pin, rounded } from './parts.js';
import { addCallout, registerComp } from './registry.js';

const spec = rig.phone;
const rear = -PD / 2;

// phoneAssembly holds the phone and sensors; it vibrates and turns over between rigs.
export const phoneAssembly = group(world);
export const phone = group(phoneAssembly);

export const frame = rounded(phone, PW, PD, PL, 3.6, mat(0x3a3d4a, 0.3, 0.85));
export const rearGlass = rounded(phone, spec.glass_mm[0], 0.5, spec.glass_mm[1], 0.2, mat(0x20222e, 0.25, 0.5), 0, rear + 0.1, 0);
export const frontScreen = rounded(phone, spec.glass_mm[0], 0.5, spec.glass_mm[1], 0.2, mat(0x0d0e15, 0.12, 0.2), 0, PD / 2 - 0.15, 0);

// A lit home screen with a keyboard, so typing has something to hit.
function screenTexture() {
  const c = document.createElement('canvas'); c.width = 360; c.height = 778;
  const g = c.getContext('2d');
  g.fillStyle = '#181825'; g.fillRect(0, 0, 360, 778);
  g.fillStyle = '#313244'; g.fillRect(20, 90, 300, 56); g.fillRect(70, 170, 270, 56);
  g.fillStyle = '#cdd6f4'; g.font = '20px sans-serif';
  g.fillText('AMH5 typing capture', 34, 125); g.fillText('tap, tap, tap…', 84, 205);
  g.fillStyle = '#313244'; g.fillRect(0, 500, 360, 278);
  g.textAlign = 'center'; g.textBaseline = 'middle';
  ['QWERTYUIOP', 'ASDFGHJKL', 'ZXCVBNM'].forEach((row, r) => [...row].forEach((letter, i) => {
    const x = 18 + r * 17 + i * 36, y = 538 + r * 56;
    g.fillStyle = '#585b70'; g.fillRect(x - 15, y - 22, 30, 44);
    g.fillStyle = '#ffffff'; g.fillText(letter, x, y);
  }));
  g.fillStyle = '#585b70'; g.fillRect(84, 690, 190, 42);
  const t = new THREE.CanvasTexture(c); t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace; return t;
}
export const display = add(phone, new THREE.PlaneGeometry(...spec.display_mm),
  new THREE.MeshBasicMaterial({ map: screenTexture() }), 0, PD / 2 + 0.12, 0);
display.rotation.x = -Math.PI / 2;
// Where the typing finger lands (the "H" key), in phone coordinates.
export const keyPoint = new THREE.Vector3(spec.display_mm[0] * (18 + 17 + 5 * 36 - 180) / 360,
  PD / 2 + 0.12, spec.display_mm[1] * (594 - 389) / 778);

// Buttons, switch and SIM tray on the long edges.
const buttonMat = mat(0x4a4d5e, 0.3, 0.8);
export const edgeFeatures = {};
spec.edge_features.forEach((f) => {
  const proud = f.name === 'sim_tray' ? 0.1 : 0.45;
  edgeFeatures[f.name] = box(phone, proud * 2, 2.6, f.length_mm, buttonMat, ax(f.x_mm) + (f.x_mm === 0 ? 1 : -1) * 0.02, 0, az(f.y_mm));
});

// Camera plateau, both lenses, flash and rear microphone.
const plateau = spec.camera_plateau;
const plateauHeight = spec.camera_plateau_height_mm;
export const camBump = rounded(phone, plateau.x_max_mm - plateau.x_min_mm, plateauHeight, plateau.y_max_mm - plateau.y_min_mm, 0.8,
  mat(0x2a2c38, 0.35, 0.7), ax((plateau.x_min_mm + plateau.x_max_mm) / 2), rear - plateauHeight / 2,
  az((plateau.y_min_mm + plateau.y_max_mm) / 2));
export const lenses = spec.cameras.map((c) => cylinder(phone, c.diameter_mm / 2, spec.camera_lens_height_mm,
  mat(0x0b0b12, 0.2, 0.6), ax(c.x_mm), rear - spec.camera_lens_height_mm / 2, az(c.y_mm), 32));
[[spec.flash, 0xf9e2af], [spec.rear_mic, 0x0b0b12]].forEach(([c, colour]) =>
  cylinder(phone, c.diameter_mm / 2, 0.4, mat(colour), ax(c.x_mm), rear - plateauHeight - 0.1, az(c.y_mm)));

// Bottom edge: Lightning opening, both port groups and screws.
const dark = mat(0x08080c, 0.7);
box(phone, spec.lightning_x_mm[1] - spec.lightning_x_mm[0], 2.6, 0.4, dark, ax((spec.lightning_x_mm[0] + spec.lightning_x_mm[1]) / 2), 0, PL / 2);
export const ports = [];
[spec.bottom_ports_mic_x_mm, spec.bottom_ports_speaker_x_mm].forEach(([first, last, count]) => {
  for (let i = 0; i < count; i++) {
    const port = cylinder(phone, spec.bottom_port_diameter_mm / 2, 0.4, dark, ax(first + (last - first) * i / (count - 1)), 0, PL / 2, 12);
    port.rotation.x = Math.PI / 2; ports.push(port);
  }
});
spec.bottom_screws_x_mm.forEach((x) => { cylinder(phone, 0.75, 0.4, metal(0x9399b2), ax(x), 0, PL / 2, 12).rotation.x = Math.PI / 2; });

// MagSafe ring, drawn inside Apple's 57.5 mm keep-out circle.
const magsafe = add(phone, new THREE.RingGeometry(23, 27.5, 64), mat(0x9399b2, 0.5, 0.4, { transparent: true, opacity: 0.45 }),
  0, rear - 0.17, 0);
magsafe.rotation.x = Math.PI / 2;

// Taptic Engine: scaled from Apple's repair photo, ±2 mm. Shown in X-Ray; glows during pulses.
const lra = spec.taptic_engine;
export const lraMat = mat(0x89b4fa, 0.3, 0.5, { emissive: 0x89b4fa, emissiveIntensity: 0.8 });
export const lraMesh = box(phone, lra.x_max_mm - lra.x_min_mm, PD * 0.5, lra.y_max_mm - lra.y_min_mm, lraMat,
  ax((lra.x_min_mm + lra.x_max_mm) / 2), 0, az((lra.y_min_mm + lra.y_max_mm) / 2));
lraMesh.visible = false;

registerComp(lraMesh, 'taptic');
registerComp(phone, 'phone');
addCallout('taptic', 'Taptic Engine (LRA, lateral X)', 'mech', lraMesh, 0, 12, 14);
addCallout('phone', `Bare ${rig.device.name} (${PHONE_SIZE} mm)`, 'mech', frame, 0, 20, -45);

// Lightning plug of the 3.5 mm adapter: it keeps the bottom loudspeaker silent.
export const adapterPlug = group(phone, 0, 0, PL / 2);
rounded(adapterPlug, 8, 5.5, 14, 1.5, mat(0xe8e8ee, 0.5), 0, 0, 7.2);
box(adapterPlug, 6.6, 1.5, 4, metal(0xcdd6f4), 0, 0, -1.8);
pin('phone.lightning', adapterPlug, 0, 0, 14);
registerComp(adapterPlug, 'lightning_adapter');

// --- Sensors: Placement A, on thin Prestik on the rear glass ---
export const sensorsGroup = group(phone);
const mountLayer = rig.mount_layer_mm;
const under = rear - mountLayer;   // the sensors' glass-side face
const putty = mat(0xf9e2af, 0.85);
const placement = rig.placement;

// MEMS breakout (ADXL345), chip down, wires soldered to the edge facing the electronics.
const [boardLong, boardShort, boardTotal] = rig.parts.adxl345.size_mm;
const memsRect = placement.mems;
export const memsGroup = group(sensorsGroup, ax((memsRect.x_min_mm + memsRect.x_max_mm) / 2), under, az((memsRect.y_min_mm + memsRect.y_max_mm) / 2));
export const memsBoard = box(memsGroup, boardShort, 1.6, boardLong, mat(0x0f4c9e, 0.4, 0.1), 0, -0.8, 0);
box(memsGroup, 3, boardTotal - 1.6, 5, mat(0x181825, 0.35), 0, -1.6 - (boardTotal - 1.6) / 2, 0);   // ADXL345 chip
box(memsGroup, 1.8, 1.0, 3, mat(0x26262f, 0.4), 4, -2.1, -7);                                          // regulator
[-10, 10].forEach((z) => cylinder(memsGroup, 1.6, 1.7, metal(0xcdd6f4), 6, -0.8, z, 16));              // mounting holes
export const memsPinNames = ['VIN', 'GND', 'SCL', 'SDA', 'SDO', 'CS'];
memsPinNames.forEach((name, i) => {
  const z = (i - 2.5) * rig.breadboard_pitch_mm;
  cylinder(memsGroup, 0.8, 0.4, metal(0xd4af37), -boardShort / 2 + 1.6, -1.75, z, 12);
  pin(`mems.${name}`, memsGroup, -boardShort / 2 + 1.6, -1.9, z);
  label(memsGroup, name, 3.6, 1.5, -boardShort / 2 + 4.6, -1.65, z).rotation.x = Math.PI / 2;
});
[[-6, -8], [6, -8], [-6, 8], [6, 8]].forEach(([dx, dz]) => cylinder(memsGroup, 2.2, mountLayer, putty, dx, mountLayer / 2, dz, 16));
// Sensor axes: X across the width, Y along the length, Z out of the rear glass.
[[[1, 0, 0], 0xf38ba8], [[0, 0, 1], 0xa6e3a1], [[0, -1, 0], 0x89b4fa]].forEach(([dir, colour]) =>
  memsGroup.add(new THREE.ArrowHelper(new THREE.Vector3(...dir), new THREE.Vector3(0, -3.4, 0), 12, colour, 3, 2)));
registerComp(memsGroup, 'mems');
addCallout('mems', `${rig.default_sensor} MEMS (SPI, 3.3 V)`, 'path-a', memsBoard, -8, -16, -4);

// Piezo disc: brass 27 mm, ceramic 20 mm, Prestik under the brass rim only (glass side).
const piezo = rig.parts.piezo.size_mm;
export const piezoGroup = group(sensorsGroup, ax(placement.piezo.x_mm), under, az(placement.piezo.y_mm));
export const brassDisc = cylinder(piezoGroup, piezo[0] / 2, 0.3, metal(0xd4af37), 0, -0.15, 0, 48);
cylinder(piezoGroup, 10, piezo[2] - 0.3, mat(0xf5f5f5, 0.35), 0, -0.3 - (piezo[2] - 0.3) / 2, 0, 48);
for (let i = 0; i < 6; i++) {
  const a = (i * Math.PI) / 3;
  cylinder(piezoGroup, 1.6, mountLayer, putty, Math.cos(a) * 12, mountLayer / 2, Math.sin(a) * 12, 12);
}
[['ceramic', -6, -piezo[2]], ['brass', -11.8, -0.3]].forEach(([name, x, y]) => {
  add(piezoGroup, new THREE.SphereGeometry(1.1, 10, 8), metal(0xc0c5ce), x, y, name === 'brass' ? 3 : 0);
  pin(`piezo.${name}`, piezoGroup, x, y - 0.8, name === 'brass' ? 3 : 0);
});
registerComp(piezoGroup, 'piezo');
addCallout('piezo', 'Piezo disc 27 mm (brass rim on Prestik)', 'path-b', brassDisc, 10, -18, 8);

// Apple's keep-out zones, drawn on the rear glass. Off by default.
export const keepOutGroup = group(phone, 0, rear - 0.25, 0);
rig.keep_outs.forEach((zone, i) => {
  const s = zone.shape, colour = zone.forbids.includes('metal') ? 0xf38ba8 : 0xcba6f7;
  const material = new THREE.MeshBasicMaterial({ color: colour, transparent: true, opacity: 0.3, side: THREE.DoubleSide, depthWrite: false, depthTest: false });
  const circle = 'diameter_mm' in s;
  // The surround is a ring outside the inner circle.
  const geometry = circle
    ? (zone.name === 'magsafe_surround' ? new THREE.RingGeometry(28.75, s.diameter_mm / 2, 72, 1) : new THREE.CircleGeometry(s.diameter_mm / 2, 48))
    : new THREE.PlaneGeometry(s.x_max_mm - s.x_min_mm, s.y_max_mm - s.y_min_mm);
  const mesh = add(keepOutGroup, geometry, material,
    ax(circle ? s.x_mm : (s.x_min_mm + s.x_max_mm) / 2), -0.01 * i, az(circle ? s.y_mm : (s.y_min_mm + s.y_max_mm) / 2));
  mesh.rotation.x = Math.PI / 2;
  mesh.name = zone.name;
  mesh.renderOrder = 5;   // seen through the phone, whichever way up it is
});
keepOutGroup.visible = false;
