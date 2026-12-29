// Everything the visitor operates: callouts, picking, camera, filters and shortcuts.
import * as THREE from 'three';
import { COMPONENT_DB } from './components.js';
import { state } from './state.js';
import { camera, container, controls, renderer } from './stage.js';
import { calloutAnchors, interactables, objectVisible } from './registry.js';
import { adcWireMesh, pathCGroup } from './bench.js';
import { frame, frontScreen, lraMesh, rearGlass, sensorsGroup } from './phone.js';
import { applyLayout } from './rig.js';
import { triggerPulse } from './scope.js';

// --- Callouts ---
const calloutLayer = document.getElementById('callout-layer');
calloutAnchors.forEach((item) => {
  const el = document.createElement('div');
  el.className = `callout-pin ${item.pathClass}`;
  el.textContent = item.label;
  el.addEventListener('click', (e) => { e.stopPropagation(); selectComponent(item.id === 'esp32_5v' ? 'esp32' : item.id); });
  calloutLayer.appendChild(el);
  item.el = el;
});
const tempV = new THREE.Vector3();
export function updateCallouts() {
  const w = window.innerWidth, h = window.innerHeight;
  calloutAnchors.forEach((item) => {
    const hiddenC = item.id === 'pathc_circuit' && !state.pathCVisible;
    const hiddenAdapter = item.id === 'lightning_adapter' && !state.foamEnabled;
    if (!state.showCallouts || hiddenC || hiddenAdapter || (item.obj.parent && !objectVisible(item.obj))) { item.el.style.display = 'none'; return; }
    item.obj.getWorldPosition(tempV); tempV.add(item.offset); tempV.project(camera);
    if (tempV.z > 1) { item.el.style.display = 'none'; return; }
    item.el.style.display = 'block';
    item.el.style.left = `${(tempV.x * 0.5 + 0.5) * w}px`;
    item.el.style.top = `${(tempV.y * -0.5 + 0.5) * h}px`;
  });
}

// --- Picking and inspector ---
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

export function selectComponent(compId) {
  const meta = COMPONENT_DB[compId];
  if (!meta) return;
  document.getElementById('insp-name').textContent = meta.name;
  document.getElementById('insp-role').textContent = meta.role;
  document.getElementById('insp-spec').textContent = meta.spec;
  document.getElementById('insp-safety').innerHTML = `<strong>Safety / Spec Note:</strong> ${meta.safety}`;
  const badge = document.getElementById('insp-badge');
  badge.textContent = meta.badge;
  badge.className = 'badge ' + (meta.path === 'A' ? 'badge-a' : meta.path === 'B' ? 'badge-b' : meta.path === 'C' ? 'badge-c' : 'badge-mech');
}

// Pick at the event's own position: touch has no earlier pointermove to rely on.
function pick(e) {
  pointer.x = (e.clientX / window.innerWidth) * 2 - 1;
  pointer.y = -(e.clientY / window.innerHeight) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(interactables, false).filter((h) => objectVisible(h.object));
  return hits.length ? hits[0].object.userData.compId : null;
}
renderer.domElement.addEventListener('pointermove', (e) => {
  container.style.cursor = pick(e) ? 'pointer' : 'grab';
});
let downPos = { x: 0, y: 0 };
renderer.domElement.addEventListener('pointerdown', (e) => { downPos = { x: e.clientX, y: e.clientY }; });
renderer.domElement.addEventListener('pointerup', (e) => {
  if (Math.hypot(e.clientX - downPos.x, e.clientY - downPos.y) >= 6) return;
  const compId = pick(e);
  if (compId) selectComponent(compId);
});

// --- Camera presets, path filter, explode and toggles ---
const CAM_PRESETS = {
  overview: { pos: new THREE.Vector3(14, 15, 20), target: new THREE.Vector3(0, 1.8, 0) },
  pathA:    { pos: new THREE.Vector3(-4, 9.5, 9.5), target: new THREE.Vector3(-5.0, 1.2, 1.6) },
  pathB:    { pos: new THREE.Vector3(6.5, 7.5, 11.5), target: new THREE.Vector3(6.0, 0.8, 3.0) },
  pathC:    { pos: new THREE.Vector3(-6.0, 7.0, 2.2), target: new THREE.Vector3(-8.6, 0.9, -1.8) },
  device:   { pos: new THREE.Vector3(5.5, 6.0, 7.5), target: new THREE.Vector3(0, 1.9, 0.5) }
};
function goToCamera(presetKey) {
  const p = CAM_PRESETS[presetKey]; if (!p) return;
  state.camAnim = { startPos: camera.position.clone(), endPos: p.pos.clone(), startTarget: controls.target.clone(), endTarget: p.target.clone(), t: 0 };
  document.querySelectorAll('[data-cam]').forEach(b => b.classList.toggle('active', b.dataset.cam === presetKey));
  if (presetKey === 'pathC' && !state.pathCVisible) togglePathC(true);
}
document.querySelectorAll('[data-cam]').forEach(btn => btn.addEventListener('click', () => goToCamera(btn.dataset.cam)));

// A part can belong to several paths. Mechanical parts are never dimmed.
const PATH_MEMBERS = {
  A: ['lis3dh', 'wire_*', 'breadboard', 'esp32', 'usb_cable'],
  B: ['piezo', 'cap_1uf', 'trs_plug', 'soundcard'],
  C: ['piezo', 'pathc_circuit', 'breadboard', 'esp32', 'usb_cable']
};
const inPath = (compId, path) => PATH_MEMBERS[path].some((m) => (m.endsWith('*') ? compId.startsWith(m.slice(0, -1)) : m === compId));
// X-Ray fades the phone shell, and the sensors that would otherwise hide the Taptic Engine.
const XRAY_MESHES = new Map([[frame, 0.3], [rearGlass, 0.3], [frontScreen, 0.22]]);
sensorsGroup.traverse((o) => { if (o.isMesh && o.userData.compId) XRAY_MESHES.set(o, 0.25); });

// The only place that sets opacity: derives it from the path filter and X-Ray together.
function applyVisualState() {
  lraMesh.visible = state.xrayMode;
  interactables.forEach((mesh) => {
    const { compId, path } = mesh.userData;
    const dim = state.activePath !== 'all' && path !== 'mech' && !inPath(compId, state.activePath);
    const factor = Math.min(dim ? 0.2 : 1, (state.xrayMode && XRAY_MESHES.get(mesh)) || 1);
    (Array.isArray(mesh.material) ? mesh.material : [mesh.material]).forEach((mat) => {
      mat.opacity = mat.userData.baseOpacity * factor;
      const transparent = mat.opacity < 1;
      if (mat.transparent !== transparent) { mat.transparent = transparent; mat.needsUpdate = true; }
    });
  });
}

export function setPathFilter(path) {
  state.activePath = path;
  document.querySelectorAll('[data-path]').forEach(b => {
    b.classList.remove('active', 'active-a', 'active-b', 'active-c');
    if (b.dataset.path === path) b.classList.add(path === 'A' ? 'active-a' : path === 'B' ? 'active-b' : path === 'C' ? 'active-c' : 'active');
  });
  if (path === 'C' && !state.pathCVisible) togglePathC(true);
  applyVisualState();
}
document.querySelectorAll('[data-path]').forEach(btn => btn.addEventListener('click', () => setPathFilter(btn.dataset.path)));

const explodeSlider = document.getElementById('explode-slider');
const explodeVal = document.getElementById('explode-val');
explodeSlider.addEventListener('input', (e) => { state.explodeTarget = Number(e.target.value) / 100; explodeVal.textContent = `${e.target.value}%`; });

document.getElementById('btn-labels').addEventListener('click', (e) => { state.showCallouts = !state.showCallouts; e.target.classList.toggle('active', state.showCallouts); });
document.getElementById('btn-xray').addEventListener('click', (e) => {
  state.xrayMode = !state.xrayMode;
  e.target.classList.toggle('active-yellow', state.xrayMode);
  applyVisualState();
});
function togglePathC(forceState) {
  state.pathCVisible = typeof forceState === 'boolean' ? forceState : !state.pathCVisible;
  pathCGroup.visible = state.pathCVisible; adcWireMesh.visible = state.pathCVisible;
  document.getElementById('btn-pathc').classList.toggle('active-c', state.pathCVisible);
}
document.getElementById('btn-pathc').addEventListener('click', () => togglePathC());

document.getElementById('btn-mode1').addEventListener('click', () => { toggleFoam(true); goToCamera('device'); });

function toggleFoam(forceOn) {
  state.foamEnabled = typeof forceOn === 'boolean' ? forceOn : !state.foamEnabled;
  applyLayout();
}
document.getElementById('btn-foam').addEventListener('click', () => toggleFoam());

// --- Keyboard and resize ---
window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey) return;
  if (e.target.matches('input:not([type="range"]), textarea, select')) return;
  if (e.code === 'Space' && e.target.closest('button, a')) return;   // let Space press the focused control
  const k = e.key.toLowerCase();
  if (e.key === '1') goToCamera('overview');
  else if (e.key === '2') goToCamera('pathA');
  else if (e.key === '3') goToCamera('pathB');
  else if (e.key === '4') goToCamera('pathC');
  else if (e.key === '5') goToCamera('device');
  else if (e.code === 'Space') { e.preventDefault(); triggerPulse('click'); }
  else if (k === 'g') triggerPulse('typing');
  else if (k === 't') triggerPulse('sync');
  else if (k === 'b') triggerPulse('music');
  else if (k === 'm') { toggleFoam(); goToCamera('device'); }
  else if (k === 'e') { state.explodeTarget = state.explodeTarget > 0.5 ? 0 : 1; explodeSlider.value = Math.round(state.explodeTarget * 100); explodeVal.textContent = `${explodeSlider.value}%`; }
  else if (k === 'l') { state.showCallouts = !state.showCallouts; document.getElementById('btn-labels').classList.toggle('active', state.showCallouts); }
  else if (k === 'r') goToCamera('overview');
});
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});
