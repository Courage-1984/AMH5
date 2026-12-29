// What the phone rests on: foam and cloth, or the bare desk.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import { FOAM_MM } from './components.js';
import { MM } from './units.js';
import { state } from './state.js';
import { scene } from './stage.js';
import { createFoamTexture } from './textures.js';
import { addCallout, registerComp } from './registry.js';
import { DESK_TOP } from './bench.js';
import { PD, PL, PW, phoneAssembly } from './phone.js';

const rigGroup = new THREE.Group();   // foam and cloth
scene.add(rigGroup);
const foamMat = new THREE.MeshStandardMaterial({ map: createFoamTexture(), roughness: 0.96, metalness: 0.02 });
const clothMat = new THREE.MeshStandardMaterial({ color: 0x74c7ec, roughness: 0.9, metalness: 0.0 });

const FOAM_H = FOAM_MM * MM;
// Single foam block + microfibre cloth
export const foam1 = new THREE.Mesh(new RoundedBoxGeometry(PW + 2.0, FOAM_H, PL + 2.0, 3, 0.2), foamMat);
foam1.position.set(0, DESK_TOP + FOAM_H / 2, 0);
registerComp(foam1, 'foam');
export const cloth = new THREE.Mesh(new THREE.BoxGeometry(PW + 1.2, 0.06, PL + 1.2), clothMat);
cloth.position.set(0, DESK_TOP + FOAM_H + 0.03, 0);
export const clothRestY = cloth.position.y;
registerComp(cloth, 'cloth');
addCallout('foam', `${FOAM_MM} mm Open-Cell Foam`, 'mech', foam1, new THREE.Vector3(-PW - 0.5, 0.2, 3.5));

rigGroup.add(foam1, cloth);

// Typing finger: hidden until the screen-up cradle rig exists to type on.
export const fingerGroup = new THREE.Group();
scene.add(fingerGroup);
const skinMat = new THREE.MeshStandardMaterial({ color: 0xf2c6a0, roughness: 0.6 });
const finger = new THREE.Mesh(new THREE.CapsuleGeometry(0.26, 1.15, 8, 16), skinMat);
finger.rotation.x = Math.PI * 0.12;
fingerGroup.add(finger);
fingerGroup.visible = false;

// The split-foam cradle (Mode 2) is hidden: a printed screen-up cradle replaces it.
export const baseLayout = new THREE.Vector3();   // resting phone position for the current rig

export function applyLayout() {
  // Both rigs hold the phone screen-down with the sensors on top, so the
  // comparison changes one thing only: whether there is foam underneath.
  rigGroup.visible = state.foamEnabled;
  phoneAssembly.rotation.set(Math.PI, 0, 0);
  baseLayout.set(0, DESK_TOP + PD / 2 + (state.foamEnabled ? FOAM_H + 0.06 : 0.02), 0);
  phoneAssembly.position.copy(baseLayout);
  updateModeUI();
}

function updateModeUI() {
  const btn = document.getElementById('btn-foam');
  btn.textContent = state.foamEnabled ? `Foam ON (${FOAM_MM} mm)` : 'Direct on Desk (Bad)';
  btn.classList.toggle('active-green', state.foamEnabled);
  btn.classList.toggle('active-red', !state.foamEnabled);
  document.getElementById('btn-mode1').classList.toggle('active-green', state.foamEnabled);
  document.getElementById('mode-caption').innerHTML = state.foamEnabled
    ? `<b>Mode 1:</b> screen-down on microfibre over ${FOAM_MM} mm foam — Audio / Video / Apple Music Haptics.`
    : '<b>Direct on Desk (Bad):</b> same phone and sensors, foam removed — desk chatter and damping corrupt the trace. Comparison only.';
}
