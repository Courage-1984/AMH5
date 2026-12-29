// Everything the visitor operates. Each control changes the state, then refresh() redraws them all from it.
import * as THREE from 'three';
import { COMPONENT_DB, cardFor, detailsFor } from './components.js';
import { DEFAULTS, partShown, reducedMotion, resetState, setPathState, state } from './state.js';
import { camera, container, invalidate, renderer } from './stage.js';
import { interactables, objectVisible } from './registry.js';
import { rig } from './data.js';
import { MM } from './units.js';
import { clearances } from './cradle.js';
import { brassDisc, memsGroup } from './phone.js';
import { applyLayout } from './rig.js';
import { clearTrace, sound, triggerPulse } from './scope.js';
import { updateWiring, wires } from './wiring.js';
import { applyVisualState, cutAway, focusOn, isFaded } from './visual.js';
import { VIEW_NAMES, frameBox, goToView, onUserMove, refit, rememberPose, resizeCamera, returnToPose } from './camera.js';
import { hover } from './labels.js';
import { STEPS, missingAt } from './guide.js';
import { writeUrl } from './url.js';

const $ = (id) => document.getElementById(id);
const all = (selector) => [...document.querySelectorAll(selector)];
const press = (el, on) => el.setAttribute('aria-pressed', String(on));

// --- One line of feedback above the dock ---
let hintTimer = 0;
export function hint(text, seconds = 4) {
  clearTimeout(hintTimer);
  $('hint').textContent = text;
  hintTimer = setTimeout(() => { $('hint').textContent = ''; }, seconds * 1000);
}

// --- Draw every control from the state ---
const CRADLE_ONLY = 'Cradle rig only';
export function refresh() {
  all('[data-rig]').forEach((b) => press(b, b.dataset.rig === state.rig));
  all('[data-view]').forEach((b) => press(b, b.dataset.view === state.view));
  all('[data-path]').forEach((b) => press(b, state.paths[b.dataset.path]));
  all('[data-toggle]').forEach((b) => press(b, state[b.dataset.toggle]));
  all('[data-shell]').forEach((b) => press(b, Number(b.dataset.shell) === state.shellOpacity));
  all('[data-cradle-only]').forEach((b) => {
    const off = state.rig !== 'cradle';
    b.setAttribute('aria-disabled', String(off));
    b.title = off ? CRADLE_ONLY : '';
  });
  $('explode').value = Math.round(state.explodeTarget * 100);
  $('explode-value').textContent = `${$('explode').value}%`;
  $('desk-warning').hidden = state.rig !== 'desk';
  $('keepout-legend').hidden = !state.showKeepOuts;
  $('dock-more').hidden = !state.dockOpen;
  $('dock-toggle').setAttribute('aria-expanded', String(state.dockOpen));
  press($('sound'), sound.on);
  applyVisualState();
  writeUrl();
  invalidate();
}

function changeRig(name) {
  if (name !== state.rig) clearTrace();
  state.rig = name;
  applyLayout();
}
export function setRig(name) {
  if (guideStep >= 0) guideRig = before.rig = name;
  changeRig(name);
  if (state.selected && !partAvailable(state.selected)) closeCard();
  refocus();
  refresh();
  if (state.selected || guideStep >= 0) frameFocus(); else goToView(state.view ?? 'overview');
}
export function setPath(path, on) {
  setPathState(path, on);
  if (state.selected && !partAvailable(state.selected)) closeCard();
  if (state.selected) fillCard();   // the piezo's text depends on the path
  refocus();
  refresh();
}
export function setOption(key, value) { state[key] = value; refresh(); }
const cycleRig = () => { const names = ['cradle', 'foam', 'desk']; setRig(names[(names.indexOf(state.rig) + 1) % 3]); };

// --- Side panel: the part card, the build guide or the parts list, one at a time ---
let guideStep = -1;   // the open step, or -1 when the guide is closed
let guideRig = null;  // the rig the visitor chose during the guide
let before = null;    // the rig and paths from before the guide
let opener = null;    // where keyboard focus returns when a panel closes
const sideOpen = () => ['card', 'guide', 'parts'].some((id) => !$(id).hidden);
function showSide(name) {
  ['card', 'guide', 'parts'].forEach((id) => { $(id).hidden = id !== name; });
  refit();
}

const partOfSelection = (id) => (id.startsWith('net:') ? wires.find((w) => w.net.name === id.slice(4)).mesh.userData.compId : id);
const RIG_PARTS = { cradle_shell: 'cradle', cradle_pads: 'cradle', cradle_hatch: 'cradle', sensor_connector: 'cradle', foam: 'foam', cloth: 'foam' };
function partAvailable(id) {
  const part = partOfSelection(id);
  return partShown(part) && (RIG_PARTS[part] ?? state.rig) === state.rig && !(part === 'breadboard' && state.rig === 'cradle');
}
function refocus() {
  const ids = state.selected ? [state.selected] : guideStep >= 0 ? STEPS[guideStep].ids : state.spotlight;
  state.focus = ids && focusOn(ids);
  // The guide fades nothing: only the parts fitted so far are in the scene.
  if (guideStep >= 0 && !state.selected) Object.keys(COMPONENT_DB).filter((id) => id !== 'taptic').forEach((id) => state.focus.parts.add(id));
}

const focusBox = new THREE.Box3(), meshBox = new THREE.Box3();
function frameFocus() {
  updateWiring();
  const ids = state.selected ? [state.selected] : STEPS[guideStep].ids;
  focusBox.makeEmpty();
  interactables.forEach((mesh) => {
    const { compId, net } = mesh.userData;
    if (!mesh.visible || !ids.some((id) => (id.startsWith('net:') ? net === id.slice(4) : compId === id && (!net || compId === 'usb_cable')))) return;
    focusBox.union(meshBox.setFromObject(mesh));
  });
  if (focusBox.isEmpty()) return;
  focusBox.min.divideScalar(MM); focusBox.max.divideScalar(MM);
  frameBox(focusBox);
}

// Shows a part, or one wire as 'net:SCK': its card, its label, its wires, and a closer view.
export function select(id) {
  if (!sideOpen()) rememberPose();
  const part = partOfSelection(id);
  if (!partAvailable(id)) {   // chosen from the list: bring it into the scene first
    if (RIG_PARTS[part]) changeRig(RIG_PARTS[part]);
    else if (part === 'breadboard' && state.rig === 'cradle') changeRig('foam');
    if (!partShown(part)) setPathState(['wires_c', 'pathc_circuit'].includes(part) ? 'C' : COMPONENT_DB[part].path === 'B' ? 'B' : 'A', true);
  }
  state.selected = id;
  state.spotlight = null;
  refocus();
  fillCard();
  $('card-more').open = false;
  showClearance();
  $('hint').textContent = '';
  showSide('card');
  refresh();
  frameFocus();
}
function fillCard() {
  const text = cardFor(state.selected), full = detailsFor(partOfSelection(state.selected));
  $('card-name').textContent = text.name;
  $('card-line').textContent = text.line;
  $('card-facts').replaceChildren(...text.facts.map((fact) => { const li = document.createElement('li'); li.textContent = fact; return li; }));
  $('card-warn').textContent = text.warn;
  $('card-warn').hidden = !text.warn;
  $('more-name').textContent = full.name;
  $('more-role').textContent = full.role;
  $('more-spec').textContent = full.spec;
  $('more-safety').textContent = full.safety;
}
// Leaves the part, back to the guide if one is running.
function closeCard() {
  state.selected = null;
  refocus();
  showSide(guideStep >= 0 ? 'guide' : null);
}

function showStep(index) {
  if (!sideOpen()) rememberPose();
  if (guideStep < 0) { before = { rig: state.rig, paths: { ...state.paths } }; guideRig = null; }
  guideStep = index;
  const step = STEPS[index], stepRig = step.rig === 'cradle' ? guideRig ?? 'cradle' : step.rig;
  state.selected = null;
  state.missing = missingAt(index);
  if (state.rig !== stepRig) changeRig(stepRig);
  state.lowering = step.lower && state.rig === 'cradle' && !reducedMotion() ? 1 : 0;
  ['A', 'B'].forEach((path) => setPathState(path, true));
  $('guide-count').textContent = `Step ${index + 1} of ${STEPS.length}`;
  $('guide-title').textContent = step.title;
  $('guide-text').textContent = step.text;
  $('guide-check').textContent = step.check;
  $('guide-done').checked = done.has(index);
  $('guide-back').disabled = index === 0;
  $('guide-next').textContent = index === STEPS.length - 1 ? 'Finish' : 'Next';
  refocus();
  showSide('guide');
  refresh();
  frameFocus();
  if (step.demo) triggerPulse(step.demo);
}
// Brings back every part, and the rig and paths from before the guide.
function endGuide() {
  if (guideStep < 0) return;
  guideStep = -1;
  state.missing = null;
  state.lowering = 0;
  state.paths = before.paths;
  if (state.rig !== before.rig) changeRig(before.rig);
}
const done = new Set();   // checks ticked during this visit
$('guide-done').addEventListener('change', (e) => { if (e.target.checked) done.add(guideStep); else done.delete(guideStep); });
$('guide-back').addEventListener('click', () => showStep(guideStep - 1));
$('guide-next').addEventListener('click', () => { if (guideStep < STEPS.length - 1) showStep(guideStep + 1); else closeSide(); });

function closeSide() {
  if (state.selected) closeCard();
  else { endGuide(); refocus(); showSide(null); }
  if (guideStep >= 0) frameFocus();
  else {
    returnToPose();
    if (state.view === 'sensors') spotlightSensors();
  }
  refresh();
  if (opener?.isConnected && $('card').hidden && $('guide').hidden) opener.focus();
}
all('[data-close]').forEach((b) => b.addEventListener('click', closeSide));

// The parts list lets the keyboard reach every part and wire.
function fillParts() {
  const ids = [...Object.keys(COMPONENT_DB).filter((id) => !id.startsWith('wire')),
    ...new Set(wires.filter((w) => /^wire/.test(w.mesh.userData.compId)).map((w) => `net:${w.net.name}`))];
  const names = ids.map((id) => cardFor(id).name);
  $('parts-list').replaceChildren(...ids.map((id, i) => {
    const button = document.createElement('button');
    // Path A and Path C both have a 3V3 and a GND wire.
    button.textContent = names.indexOf(names[i]) === i ? names[i] : `${names[i]} (Path C)`;
    button.dataset.part = id;
    button.addEventListener('click', () => { select(id); $('card-close').focus(); });
    const li = document.createElement('li'); li.append(button); return li;
  }));
}
fillParts();

// --- Clearance of the sensors and their wires from the cradle ---
const shellEdge = -(rig.cradle.bay_outside_mm[1] / 2);
function sampleItems() {
  const items = [], size = new THREE.Vector3();
  updateWiring();
  [...memsGroup.children.filter((o) => o.isMesh && !o.material.map), brassDisc].filter(objectVisible).forEach((mesh) => {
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
export const checkClearance = () => (state.rig === 'cradle' ? clearances(sampleItems()) : null);
const CLEARANCE_PARTS = ['mems', 'piezo', 'cradle_shell', 'cradle_pads', 'cradle_hatch'];
export function showClearance() {
  const el = $('clearance');
  const result = CLEARANCE_PARTS.includes(state.selected) && state.explodeCurrent === 0 ? checkClearance() : null;
  el.hidden = !result || result.min === Infinity;
  if (el.hidden) return;
  const ok = result.contacts.length === 0;
  el.classList.toggle('bad', !ok);
  el.textContent = ok ? `Sensor gap to cradle: ${result.min.toFixed(1)} mm (needs ${result.limit} mm)` : `Too close to the cradle: ${result.contacts.join(', ')}`;
}

// --- Picking in the scene ---
const raycaster = new THREE.Raycaster(), pointer = new THREE.Vector2();
// Pick at the event's own position: touch has no earlier pointermove to rely on.
function pick(e) {
  pointer.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
  raycaster.setFromCamera(pointer, camera);
  const hits = raycaster.intersectObjects(interactables, false).filter((h) => objectVisible(h.object) && !cutAway(h.point));
  // Look through whatever is faded, unless there is nothing but the desk behind it.
  const hit = hits.find((h) => !isFaded(h.object) && h.object.userData.compId !== 'desk') ?? hits[0];
  if (!hit) return null;
  const { compId, net } = hit.object.userData;
  return { id: net && compId.startsWith('wire') ? `net:${net}` : compId, point: hit.point };
}
function setHover(hit) {
  const id = hit && hit.id !== 'desk' ? hit.id : null;
  container.style.cursor = id ? 'pointer' : '';
  if (id) hover.point.copy(hit.point);
  if (id !== hover.id) { hover.id = id; invalidate(false); }
}
let down = null;
const canvas = renderer.domElement;
canvas.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse' && e.buttons === 0) setHover(pick(e)); });
canvas.addEventListener('pointerleave', () => setHover(null));
canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY }; closeMenus(); });
canvas.addEventListener('pointerup', (e) => {
  if (!down || Math.hypot(e.clientX - down.x, e.clientY - down.y) >= 6) return;
  const hit = pick(e);
  // The desk is too easily hit by accident, so it opens from the parts list only.
  if (!hit || hit.id === 'desk') { if (state.selected) closeSide(); return; }
  opener = null;
  select(hit.id);
});
onUserMove.callback = () => { all('[data-view]').forEach((b) => press(b, false)); writeUrl(); };

// --- Menus: one open at a time; bottom sheets on small screens ---
const menuButtons = all('[aria-controls^="menu-"]');
function closeMenus(returnFocus = false) {
  menuButtons.forEach((button) => {
    if (button.getAttribute('aria-expanded') !== 'true') return;
    button.setAttribute('aria-expanded', 'false');
    $(button.getAttribute('aria-controls')).hidden = true;
    if (returnFocus) button.focus();
  });
  if (document.body.classList.contains('menu-open')) { document.body.classList.remove('menu-open'); refit(); }   // on small screens a menu covers the scene
}
menuButtons.forEach((button) => button.addEventListener('click', () => {
  const open = button.getAttribute('aria-expanded') !== 'true';
  closeMenus();
  if (!open) return;
  const menu = $(button.getAttribute('aria-controls'));
  button.setAttribute('aria-expanded', 'true');
  menu.hidden = false;
  menu.style.setProperty('--from-right', `${Math.max(8, window.innerWidth - button.getBoundingClientRect().right)}px`);
  document.body.classList.add('menu-open');
  refit();
}));
document.addEventListener('pointerdown', (e) => { if (!e.target.closest('.menu, [aria-controls^="menu-"]')) closeMenus(); });

// --- Controls ---
// A control that does not apply stays in place, and says why when pressed.
const onPress = (selector, action) => all(selector).forEach((b) => b.addEventListener('click', () => {
  if (b.getAttribute('aria-disabled') === 'true') hint(b.title); else action(b);
}));
const leavePart = () => { state.selected = null; state.spotlight = null; endGuide(); refocus(); showSide(null); };
// The sensors sit under the phone, so their view fades everything else.
function spotlightSensors() { state.spotlight = ['mems', 'piezo']; refocus(); }
export function showView(name, seconds) {
  leavePart();
  if (name === 'sensors') spotlightSensors();
  goToView(name, seconds);
  refresh();
}
onPress('[data-rig]', (b) => setRig(b.dataset.rig));
onPress('[data-view]', (b) => { closeMenus(true); showView(b.dataset.view); });
onPress('[data-path]', (b) => setPath(b.dataset.path, !state.paths[b.dataset.path]));
onPress('[data-toggle]', (b) => setOption(b.dataset.toggle, !state[b.dataset.toggle]));
onPress('[data-shell]', (b) => setOption('shellOpacity', Number(b.dataset.shell)));
onPress('[data-trigger]', (b) => triggerPulse(b.dataset.trigger));
onPress('#sound', () => { sound.on = !sound.on; refresh(); });
onPress('#dock-toggle', () => setOption('dockOpen', !state.dockOpen));
onPress('#open-guide', () => { opener = $('menu-more-button'); closeMenus(); showStep(0); $('guide-next').focus(); });
onPress('#open-parts', () => {
  opener = $('menu-more-button'); closeMenus();
  if (!sideOpen()) rememberPose();
  leavePart(); refresh(); showSide('parts');
  $('parts-list').querySelector('button').focus();
});
onPress('#open-shortcuts', () => { closeMenus(); $('shortcuts').showModal(); });
onPress('#reset', () => { closeMenus(true); reset(); });
$('explode').addEventListener('input', (e) => setOption('explodeTarget', Number(e.target.value) / 100));
function reset() {
  leavePart();
  resetState();
  sound.on = false;
  setRig(DEFAULTS.rig);
}

// --- Keyboard ---
const trigger = (type) => { if (!triggerPulse(type)) hint(`Type: ${CRADLE_ONLY.toLowerCase()}`); };
const onlyInCradle = (key) => { if (state.rig === 'cradle') setOption(key, !state[key]); else hint(CRADLE_ONLY); };
const KEYS = {
  g: () => trigger('typing'), t: () => trigger('sync'), b: () => trigger('music'), m: cycleRig,
  e: () => setOption('explodeTarget', state.explodeTarget > 0.5 ? 0 : 1),
  x: () => setOption('xrayMode', !state.xrayMode), s: () => onlyInCradle('sectionCut'),
  l: () => setOption('showLabels', !state.showLabels), c: () => setPath('C', !state.paths.C),
  r: reset, '?': () => $('shortcuts').showModal()
};
VIEW_NAMES.forEach((name, i) => { KEYS[i + 1] = () => showView(name); });
window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || $('shortcuts').open) return;
  if (e.key === 'Escape') {
    if (document.body.classList.contains('menu-open')) closeMenus(true);
    else if (all('.side').some((el) => !el.hidden)) closeSide();
    return;
  }
  if (e.code === 'Space') {   // let Space press the focused control
    if (!e.target.closest('button, a, input, summary')) { e.preventDefault(); trigger('click'); }
    return;
  }
  KEYS[e.key.toLowerCase()]?.();
});

// --- Size changes ---
window.addEventListener('resize', () => {
  renderer.setSize(window.innerWidth, window.innerHeight);
  resizeCamera();
});
new ResizeObserver(() => {
  document.documentElement.style.setProperty('--dock-height', `${$('dock').offsetHeight}px`);
  refit();
}).observe($('dock'));
new ResizeObserver(() => refit()).observe($('card'));
