// The static bench: desk, breadboard, ESP32-S3, Path B and C parts, sound card and laptop.
import * as THREE from 'three';
import { scene } from './stage.js';
import { createBreadboardTexture, createDeskGridTexture, laptopScreenTex } from './textures.js';
import { addCallout, createAxialResistor, createDiode, makePulse, metalMat, registerComp, screwMat, signalPulses } from './registry.js';

// --- 5.1 Desk ---
const deskMesh = new THREE.Mesh(
  new THREE.BoxGeometry(46, 0.8, 34),
  new THREE.MeshStandardMaterial({ map: createDeskGridTexture(), roughness: 0.78, metalness: 0.12 })
);
deskMesh.position.set(0, -0.4, 0);
deskMesh.receiveShadow = true;
scene.add(deskMesh);
registerComp(deskMesh, 'desk');
export const DESK_TOP = 0;

// --- 5.2 Breadboard ---
const bbGroup = new THREE.Group();
bbGroup.position.set(-8.6, 0.28, 1.4);
scene.add(bbGroup);
const bbMat = new THREE.MeshStandardMaterial({ map: createBreadboardTexture(), roughness: 0.6 });
const bbSideMat = new THREE.MeshStandardMaterial({ color: 0xdce0e8, roughness: 0.65 });
const bbMesh = new THREE.Mesh(new THREE.BoxGeometry(5.2, 0.56, 11.2), [bbSideMat, bbSideMat, bbMat, bbSideMat, bbSideMat, bbSideMat]);
bbGroup.add(bbMesh);
registerComp(bbGroup, 'breadboard');

// --- 5.3 ESP32-S3 Dev Board ---
const espGroup = new THREE.Group();
espGroup.position.set(-8.6, 0.88, 2.4);
scene.add(espGroup);
const espPcb = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.14, 5.4), new THREE.MeshStandardMaterial({ color: 0x1a1c26, roughness: 0.45 }));
espGroup.add(espPcb);
const rfShield = new THREE.Mesh(new THREE.BoxGeometry(1.5, 0.24, 1.6), metalMat(0xbac2de));
rfShield.position.set(0, 0.18, -1.2); espGroup.add(rfShield);
const usbPortMat = metalMat(0x9399b2, 0.9, 0.2);
const usbNative = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.22, 0.5), usbPortMat); usbNative.position.set(-0.5, 0.16, 2.6); espGroup.add(usbNative);
const usbUart = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.22, 0.5), usbPortMat); usbUart.position.set(0.5, 0.16, 2.6); espGroup.add(usbUart);
const statusLed = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.1, 0.16), new THREE.MeshStandardMaterial({ color: 0xa6e3a1, emissive: 0xa6e3a1, emissiveIntensity: 1.5 }));
statusLed.position.set(0.6, 0.12, 1.5); espGroup.add(statusLed);
const warn5v = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.24, 0.24), new THREE.MeshStandardMaterial({ color: 0xf38ba8, emissive: 0xf38ba8, emissiveIntensity: 0.7 }));
warn5v.position.set(-1.1, 0.16, 2.0); espGroup.add(warn5v);
registerComp(espGroup, 'esp32');
addCallout('esp32', 'ESP32-S3 (SPI2 / USB-CDC)', 'path-a', rfShield, new THREE.Vector3(-0.8, 1.1, 0));
addCallout('esp32_5v', '5V — DO NOT USE!', 'warn', warn5v, new THREE.Vector3(-1.4, 0.7, 0.6));
// ESP32 header pin world positions for the 6 SPI wires (right edge).
export const espPinWorld = [];
[-1.8, -1.4, -1.0, -0.6, -0.2, 0.2].forEach((z) => {
  espPinWorld.push(new THREE.Vector3(espGroup.position.x + 1.1, espGroup.position.y + 0.1, espGroup.position.z + z));
});

// --- 5.4 Path B: TRS screw-terminal + 1 MΩ + 1 µF cap ---
export const trsGroup = new THREE.Group();
trsGroup.position.set(6.2, 0.45, 3.6);
scene.add(trsGroup);
const termBlock = new THREE.Mesh(new THREE.BoxGeometry(1.1, 0.72, 1.35), new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.45 }));
trsGroup.add(termBlock);
[-0.4, 0, 0.4].forEach((zOff) => {
  const screw = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.12, 0.08, 12), screwMat);
  screw.position.set(0, 0.38, zOff); trsGroup.add(screw);
});
const plugBase = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.3, 0.7, 16), new THREE.MeshStandardMaterial({ color: 0x181825, roughness: 0.6 }));
plugBase.rotation.z = Math.PI / 2; plugBase.position.set(0.85, 0, 0); trsGroup.add(plugBase);
const trsShaft = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.11, 1.3, 16), screwMat);
trsShaft.rotation.z = Math.PI / 2; trsShaft.position.set(1.8, 0, 0); trsGroup.add(trsShaft);
[1.65, 2.05].forEach((xOff) => {
  const ring = new THREE.Mesh(new THREE.CylinderGeometry(0.115, 0.115, 0.07, 16), new THREE.MeshStandardMaterial({ color: 0x11111b }));
  ring.rotation.z = Math.PI / 2; ring.position.set(xOff, 0, 0); trsGroup.add(ring);
});
// 1 MΩ parallel load (Brown-Black-Green-Gold) bridged across Tip & Sleeve.
const r1m = createAxialResistor([0x8b4513, 0x11111b, 0x22c55e, 0xd4af37], 0.95, 0.11);
r1m.rotation.y = Math.PI / 2; r1m.position.set(-0.68, 0.12, -0.28); trsGroup.add(r1m);
registerComp(trsGroup, 'trs_plug');
addCallout('trs_plug', '1 MΩ + 1 µF + TRS (Ring N/C)', 'path-b', termBlock, new THREE.Vector3(0, 1.0, 0.6));

// 1 µF non-polarised film capacitor (yellow box) in series with the Tip.
export const capGroup = new THREE.Group();
capGroup.position.set(5.0, 0.6, 3.25);
scene.add(capGroup);
const capBody = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.62, 0.3), new THREE.MeshStandardMaterial({ color: 0xf2c14e, roughness: 0.5 }));
capGroup.add(capBody);
[-0.14, 0.14].forEach((xOff) => {
  const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 0.6, 8), metalMat(0xc0c5ce, 0.85, 0.25));
  leg.position.set(xOff, -0.45, 0); capGroup.add(leg);
});
registerComp(capGroup, 'cap_1uf');
addCallout('cap_1uf', '1 µF Film Cap (DC-block)', 'path-b', capBody, new THREE.Vector3(0, 0.7, 0.3));

// --- 5.5 USB Sound Card Dongle ---
const scGroup = new THREE.Group();
scGroup.position.set(9.8, 0.45, 3.6);
scene.add(scGroup);
const scBody = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.72, 1.5), new THREE.MeshStandardMaterial({ color: 0x1e1e2e, roughness: 0.5, metalness: 0.2 }));
scGroup.add(scBody);
const pinkJack = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.16, 16), new THREE.MeshStandardMaterial({ color: 0xf38ba8, roughness: 0.4 }));
pinkJack.rotation.z = Math.PI / 2; pinkJack.position.set(-1.22, 0, 0); scGroup.add(pinkJack);
const greenJack = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.24, 0.16, 16), new THREE.MeshStandardMaterial({ color: 0xa6e3a1, roughness: 0.4 }));
greenJack.rotation.z = Math.PI / 2; greenJack.position.set(-1.22, 0, 0.45); scGroup.add(greenJack);
registerComp(scGroup, 'soundcard');
addCallout('soundcard', 'USB Sound Card (Pink Mic)', 'path-b', scBody, new THREE.Vector3(0, 0.9, 0.5));

// --- 5.6 Path C sub-circuit (optional, toggled) ---
export const pathCGroup = new THREE.Group();
pathCGroup.position.set(-8.6, 0.78, -2.2);
pathCGroup.visible = false;
scene.add(pathCGroup);
// R2 = 1 MΩ, R3 = 1 MΩ (Brown-Black-Green-Gold) bias divider.
const r2 = createAxialResistor([0x8b4513, 0x11111b, 0x22c55e, 0xd4af37], 1.2, 0.1); r2.position.set(-0.9, 0.08, -0.7); pathCGroup.add(r2);
const r3 = createAxialResistor([0x8b4513, 0x11111b, 0x22c55e, 0xd4af37], 1.2, 0.1); r3.position.set(-0.9, 0.08, 0.0); pathCGroup.add(r3);
// R4 = 10 kΩ series protection (Brown-Black-Orange-Gold).
const r4 = createAxialResistor([0x8b4513, 0x11111b, 0xfab387, 0xd4af37], 1.2, 0.1); r4.position.set(-0.9, 0.08, 0.7); pathCGroup.add(r4);
// Dual 1N5819 Schottky clamp diodes (dark bodies, cathode band toward node).
const d1 = createDiode(0x2b2d3a, 0.6, 0.1); d1.position.set(0.75, 0.12, -0.25); pathCGroup.add(d1);
const d2 = createDiode(0x2b2d3a, 0.6, 0.1); d2.position.set(0.75, 0.12, 0.35); pathCGroup.add(d2);
registerComp(pathCGroup, 'pathc_circuit');
addCallout('pathc_circuit', 'Path C: dual 1N5819 Schottky clamp', 'path-c', d1, new THREE.Vector3(0.2, 1.0, -0.4));
// ADC jumper node A -> GPIO 4
const adcWireCurve = new THREE.CatmullRomCurve3([
  new THREE.Vector3(-8.5, 0.95, -2.2),
  new THREE.Vector3(-8.5, 1.9, -0.6),
  new THREE.Vector3(-9.5, 1.0, 1.0)
]);
export const adcWireMesh = new THREE.Mesh(new THREE.TubeGeometry(adcWireCurve, 24, 0.05, 8, false), new THREE.MeshStandardMaterial({ color: 0xcba6f7, roughness: 0.5 }));
adcWireMesh.visible = false;
scene.add(adcWireMesh);
registerComp(adcWireMesh, 'pathc_circuit');

// --- 5.7 Windows Laptop ---
const laptopGroup = new THREE.Group();
laptopGroup.position.set(5.5, 0, -7.8);
laptopGroup.rotation.y = -0.32;
scene.add(laptopGroup);
const laptopBodyMat = new THREE.MeshStandardMaterial({ color: 0x262838, roughness: 0.35, metalness: 0.7 });
const laptopBase = new THREE.Mesh(new THREE.BoxGeometry(11.5, 0.45, 7.6), laptopBodyMat); laptopBase.position.y = 0.225; laptopGroup.add(laptopBase);
const kbMesh = new THREE.Mesh(new THREE.BoxGeometry(9.8, 0.05, 3.6), new THREE.MeshStandardMaterial({ color: 0x161722, roughness: 0.8 })); kbMesh.position.set(0, 0.46, -0.8); laptopGroup.add(kbMesh);
const lidGroup = new THREE.Group(); lidGroup.position.set(0, 0.45, -3.7); lidGroup.rotation.x = -0.22; laptopGroup.add(lidGroup);
const lidBack = new THREE.Mesh(new THREE.BoxGeometry(11.5, 7.2, 0.24), laptopBodyMat); lidBack.position.set(0, 3.6, 0); lidGroup.add(lidBack);
const lidScreen = new THREE.Mesh(new THREE.PlaneGeometry(10.8, 6.5), new THREE.MeshBasicMaterial({ map: laptopScreenTex })); lidScreen.position.set(0, 3.6, 0.13); lidGroup.add(lidScreen);
registerComp(laptopGroup, 'laptop');
addCallout('laptop', 'Windows Laptop (Dual Logger)', 'mech', lidBack, new THREE.Vector3(0, 3.9, 0));

// USB-C cable ESP32 -> laptop (Path A)
const usbCableCurve = new THREE.CatmullRomCurve3([
  new THREE.Vector3(-9.1, 1.0, 5.2), new THREE.Vector3(-9.6, 0.3, 8.2), new THREE.Vector3(-2.5, 0.2, 9.2),
  new THREE.Vector3(10.5, 0.2, 7.0), new THREE.Vector3(11.6, 0.3, -4.5), new THREE.Vector3(9.8, 0.35, -6.5)
]);
const usbCableMesh = new THREE.Mesh(new THREE.TubeGeometry(usbCableCurve, 64, 0.11, 10, false), new THREE.MeshStandardMaterial({ color: 0x1e1e2e, roughness: 0.7 }));
scene.add(usbCableMesh);
registerComp(usbCableMesh, 'usb_cable');
signalPulses.push({ curve: usbCableCurve, mesh: makePulse(0x89b4fa, 0.15), speed: 0.35, t: 0.2, path: 'A' });

// Sound card cable -> laptop (Path B)
const scCableCurve = new THREE.CatmullRomCurve3([
  new THREE.Vector3(11.0, 0.45, 3.6), new THREE.Vector3(12.2, 0.3, 1.0), new THREE.Vector3(11.5, 0.3, -4.2), new THREE.Vector3(10.0, 0.35, -5.8)
]);
const scCableMesh = new THREE.Mesh(new THREE.TubeGeometry(scCableCurve, 40, 0.095, 10, false), new THREE.MeshStandardMaterial({ color: 0x1e1e2e, roughness: 0.7 }));
scene.add(scCableMesh);
registerComp(scCableMesh, 'soundcard');
signalPulses.push({ curve: scCableCurve, mesh: makePulse(0xfab387, 0.14), speed: 0.55, t: 0.5, path: 'B' });
