// Everything the visitor operates: callouts, picking, camera, filters and shortcuts.
import * as THREE from 'three';
import { COMPONENT_DB, FOAM_MM } from './components.js';
import { state } from './state.js';
import { camera, container, controls, renderer } from './stage.js';
import { calloutAnchors, interactables, objectVisible } from './registry.js';
import { rig } from './data.js';
import { MM } from './units.js';
import { clearances, shell } from './cradle.js';
import { brassDisc, camBump, display, frame, frontScreen, keepOutGroup, lraMesh, memsGroup, phone, rearGlass, sensorsGroup } from './phone.js';
import { applyLayout } from './rig.js';
import { triggerPulse } from './scope.js';
import { updateWiring, wires } from './wiring.js';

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
    if (!state.showCallouts || !objectVisible(item.obj)) { item.el.style.display = 'none'; return; }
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
  const hits = raycaster.intersectObjects(interactables, false).filter((h) => objectVisible(h.object) && !cutAway(h.point));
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

// --- Rigs ---
const RIGS = {
  cradle: { button: 'btn-cradle', on: 'active-green', caption: '<b>Printed cradle:</b> screen-up on soft pads, for every stimulus including typing. Starting dimensions only.' },
  foam: { button: 'btn-foam', on: 'active-green', caption: `<b>Mode 1:</b> screen-down on microfibre over ${FOAM_MM} mm foam. The measurement reference.` },
  desk: { button: 'btn-desk', on: 'active-red', caption: '<b>Direct on desk (bad):</b> desk chatter and damping corrupt the trace. Comparison only.' }
};
export function setRig(name) {
  state.rig = name;
  applyLayout();
  Object.entries(RIGS).forEach(([key, r]) => document.getElementById(r.button).classList.toggle(r.on, key === name));
  document.getElementById('mode-caption').innerHTML = RIGS[name].caption;
  const cradled = name === 'cradle';
  document.getElementById('btn-typing').disabled = !cradled;
  document.getElementById('typing-note').textContent = cradled
    ? 'Typing Tap: the strike starts when the fingertip meets the glass.' : 'Typing Tap needs the screen-up cradle.';
  document.querySelectorAll('.cradle-only').forEach((el) => { el.disabled = !cradled; });
  applyVisualState();
}
Object.entries(RIGS).forEach(([key, r]) => document.getElementById(r.button).addEventListener('click', () => { setRig(key); goToCamera(currentCam); }));

// --- Clearance of the sensors and their wires from the cradle ---
function sampleItems() {
  const items = [], size = new THREE.Vector3();
  updateWiring();
  [...memsGroup.children.filter((o) => o.isMesh && !o.material.map), brassDisc].forEach((mesh) => {
    const box = new THREE.Box3().setFromObject(mesh);
    box.min.divideScalar(MM); box.max.divideScalar(MM);
    if (box.getSize(size).length() > 0) items.push({ name: mesh === brassDisc ? 'piezo' : 'MEMS', box });
  });
  // Wires count until they leave the phone bay through the channel.
  wires.filter((w) => w.mesh.visible && [w.from, w.to].some((end) => /^(mems|piezo)\./.test(end))).forEach((w) => {
    for (let k = 0; k <= 200; k++) {
      const point = w.curve.getPoint(k / 200);
      if (point.x > shellEdge) items.push({ name: `${w.net.name} wire`, point, radius: w.radius });
    }
  });
  return items;
}
const shellEdge = -(rig.cradle.bay_outside_mm[1] / 2);
export const checkClearance = () => (state.rig === 'cradle' ? clearances(sampleItems()) : null);
export function showClearance() {
  const el = document.getElementById('clearance'), result = checkClearance();
  el.hidden = !result || state.explodeCurrent > 0;
  if (el.hidden) return;
  const ok = result.contacts.length === 0;
  el.classList.toggle('bad', !ok);
  el.textContent = ok
    ? `Cradle clearance: ${result.min.toFixed(1)} mm (needs ${result.limit} mm)`
    : `Too close to the cradle: ${result.contacts.join(', ')}`;
}

// --- Camera presets, path filter, explode and toggles ---
// Positions and targets in millimetres; the parts sit elsewhere in the cradle than on the bench.
const CAM_PRESETS = {
  cradle: {
    overview: [[130, 330, 400], [-20, 0, -45]], pathA: [[-175, 150, 90], [-50, 10, 15]], pathB: [[-150, 150, 190], [-85, 8, 62]],
    pathC: [[-120, 110, 150], [-66, 10, 62]], device: [[70, 150, 190], [0, 18, 15]]
  },
  bench: {
    overview: [[150, 350, 400], [10, 0, -75]], pathA: [[-60, 190, 140], [-85, 20, -45]], pathB: [[130, 160, 130], [110, 10, -45]],
    pathC: [[-60, 110, 140], [-95, 10, 10]], device: [[110, 130, 60], [0, 30, -20]]
  }
};
let currentCam = 'overview';
function goToCamera(key) {
  currentCam = key;
  const [pos, target] = CAM_PRESETS[state.rig === 'cradle' ? 'cradle' : 'bench'][key];
  state.camAnim = {
    startPos: camera.position.clone(), endPos: new THREE.Vector3(...pos).multiplyScalar(MM),
    startTarget: controls.target.clone(), endTarget: new THREE.Vector3(...target).multiplyScalar(MM), t: 0
  };
  document.querySelectorAll('[data-cam]').forEach((b) => b.classList.toggle('active', b.dataset.cam === key));
  if (key === 'pathC') togglePathC(true);
  if (key === 'pathB') togglePathC(false);
}
document.querySelectorAll('[data-cam]').forEach((btn) => btn.addEventListener('click', () => goToCamera(btn.dataset.cam)));

// A part can belong to several paths. Mechanical parts are never dimmed.
const PATH_MEMBERS = {
  A: ['mems', 'wire_*', 'breadboard', 'esp32', 'usb_cable'],
  B: ['piezo', 'wires_b', 'passives_b', 'cap_1uf', 'trs_plug', 'soundcard'],
  C: ['piezo', 'wires_c', 'pathc_circuit', 'breadboard', 'esp32', 'usb_cable']
};
const inPath = (compId, path) => PATH_MEMBERS[path].some((m) => (m.endsWith('*') ? compId.startsWith(m.slice(0, -1)) : m === compId));
// X-Ray fades the phone, and the sensors that would otherwise hide the Taptic Engine.
const XRAY_MESHES = new Map([[frame, 0.3], [rearGlass, 0.3], [frontScreen, 0.15], [display, 0.12], [camBump, 0.4]]);
sensorsGroup.traverse((o) => { if (o.isMesh && o.userData.compId) XRAY_MESHES.set(o, 0.25); });

// The section keeps everything behind the middle of the sensor cavity.
const SECTION_Z = (rig.placement.mems.y_min_mm + rig.placement.mems.y_max_mm) / 2 - rig.phone.length_mm / 2;
const sectionPlanes = [new THREE.Plane(new THREE.Vector3(0, 0, -1), SECTION_Z * MM)];
renderer.localClippingEnabled = true;
const sectionOn = () => state.sectionCut && state.rig === 'cradle';
function cutAway(point) { return sectionOn() && point.z > SECTION_Z * MM; }
const phoneMeshes = new Set();
phone.traverse((o) => { if (o.isMesh) phoneMeshes.add(o); });
sensorsGroup.traverse((o) => phoneMeshes.delete(o));

// The only place that sets opacity: derives it from every view option together.
function applyVisualState() {
  lraMesh.visible = state.xrayMode;
  keepOutGroup.visible = state.showKeepOuts;
  shell.visible = state.shellOpacity > 0;
  interactables.forEach((mesh) => {
    const { compId, path } = mesh.userData;
    const dim = state.activePath !== 'all' && path !== 'mech' && !inPath(compId, state.activePath);
    const factor = Math.min(dim ? 0.2 : 1, (state.xrayMode && XRAY_MESHES.get(mesh)) || 1, compId === 'cradle_shell' ? state.shellOpacity : 1);
    const cut = sectionOn() && (compId.startsWith('cradle_') || phoneMeshes.has(mesh));
    [mesh.material].flat().forEach((m) => {
      m.opacity = m.userData.baseOpacity * factor;
      const transparent = m.userData.baseTransparent || m.opacity < 1;
      const planes = cut ? sectionPlanes : null, side = cut ? THREE.DoubleSide : THREE.FrontSide;
      if (m.transparent !== transparent || m.clippingPlanes !== planes) {
        m.transparent = transparent; m.clippingPlanes = planes;
        if (!m.map) m.side = side;
        m.needsUpdate = true;
      }
    });
  });
}

export function setPathFilter(path) {
  state.activePath = path;
  document.querySelectorAll('[data-path]').forEach((b) => {
    b.classList.remove('active', 'active-a', 'active-b', 'active-c');
    if (b.dataset.path === path) b.classList.add(path === 'all' ? 'active' : `active-${path.toLowerCase()}`);
  });
  if (path === 'C') togglePathC(true);
  if (path === 'B') togglePathC(false);
  applyVisualState();
}
document.querySelectorAll('[data-path]').forEach((btn) => btn.addEventListener('click', () => setPathFilter(btn.dataset.path)));

const explodeSlider = document.getElementById('explode-slider');
const explodeVal = document.getElementById('explode-val');
explodeSlider.addEventListener('input', (e) => { state.explodeTarget = Number(e.target.value) / 100; explodeVal.textContent = `${e.target.value}%`; });

// Bind a button to an on/off view option.
function toggleButton(id, key, activeClass, after = applyVisualState) {
  const btn = document.getElementById(id);
  btn.addEventListener('click', () => { state[key] = !state[key]; btn.classList.toggle(activeClass, state[key]); after(); });
}
toggleButton('btn-labels', 'showCallouts', 'active', () => {});
toggleButton('btn-xray', 'xrayMode', 'active-yellow');
toggleButton('btn-section', 'sectionCut', 'active');
toggleButton('btn-keepouts', 'showKeepOuts', 'active-red');
document.getElementById('btn-shell').addEventListener('click', (e) => {
  state.shellOpacity = { 1: 0.3, 0.3: 0, 0: 1 }[state.shellOpacity];
  e.target.textContent = `Shell ${state.shellOpacity * 100}%`;
  applyVisualState();
});

// Path C replaces Path B: the two must never share the piezo.
function togglePathC(on = !state.pathCVisible) {
  state.pathCVisible = on;
  document.getElementById('btn-pathc').classList.toggle('active-c', on);
}
document.getElementById('btn-pathc').addEventListener('click', () => togglePathC());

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
  else if (k === 'm') { const names = Object.keys(RIGS); setRig(names[(names.indexOf(state.rig) + 1) % names.length]); goToCamera(currentCam); }
  else if (k === 'e') { state.explodeTarget = state.explodeTarget > 0.5 ? 0 : 1; explodeSlider.value = Math.round(state.explodeTarget * 100); explodeVal.textContent = `${explodeSlider.value}%`; }
  else if (k === 'l') document.getElementById('btn-labels').click();
  else if (k === 'r') goToCamera('overview');
});
window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});
