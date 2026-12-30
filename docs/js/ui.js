// Everything the visitor operates. Each control changes the state, then refresh() redraws them all from it.
import * as THREE from 'three';
import { COMPONENT_DB, cardFor, detailsFor, netAvailable, partOfNet, relatedTo, wiringOf } from './components.js';
import { BUILD_OF, DEFAULTS, OVERLAYS, applyBuild, buildNow, PARENT, RIG_OF, SETUPS_OF, espBoard, onBoard, familyOf, giveBack, inSetup, inShell, lend, partShown, pathKey, pathsOf, reducedMotion, resetState, setPathState, sensorsAway, state, takeOver } from './state.js';
import { camera, container, controls, invalidate, renderer } from './stage.js';
import { interactables, objectVisible } from './registry.js';
import { netlist, rig } from './data.js';
import { MM, ax } from './units.js';
import { clearances } from './cradle.js';
import { brassDisc, memsSolids, phoneAssembly } from './phone.js';
import { applyLayout } from './rig.js';
import { clearTrace, sound, triggerPulse } from './scope.js';
import { updateWiring, wires } from './wiring.js';
import { applyVisualState, focusOn, focusOnWires, isFaded, isHidden, withPhone } from './visual.js';
import { cutAway, cutBox, cutDirection, cutRange, drawCut } from './cut.js';
import { boardSeat, espSeat } from './prints.js';
import { addPoint, clearMeasure } from './measure.js';
import { angles, onTurn, outdated, overPart, repaint, resetTurn, setAngle, pieceBox, showFace, showPrint, startTurning, stopTurning, turnBy, turnsWith } from './turn.js';
import { savePicture } from './picture.js';
import { CRADLE_VIEWS, NUMBER_KEYS, SPOTLIGHTS, VIEWS, VIEW_GROUPS, VIEW_LABELS, VIEW_SETS, VIEW_TIPS, viewsHere } from './views.js';
import { onAxis } from './orb.js';
import { drawRail, onRail, stepsDone } from './rail.js';
import { closeFlyout, flyout, flyoutOpen } from './flyout.js';
import { drawingFor, openDiagram, showsSizes } from './diagrams.js';
import { applyLens, flyBack, frameBox, goBack, goToView, here, lookAtParts, lookAtPlace, ofTheRig, onHistory, onUserMove, refit, rememberPose, resizeCamera, returnToPose, zoomBy } from './camera.js';
import { hover } from './labels.js';
import { STEPS, chosen as textFor, missingAt, printKeys } from './guide.js';
import { writeNow, writeUrl } from './url.js';

const $ = (id) => document.getElementById(id);
const all = (selector) => [...document.querySelectorAll(selector)];
const narrow = window.matchMedia('(max-width: 899px)');
const press = (el, on) => el.setAttribute('aria-pressed', String(on));

// --- One line of feedback above the dock ---
let hintTimer = 0;
export function hint(text, seconds = 4) {
  clearTimeout(hintTimer);
  $('hint').textContent = text;
  hintTimer = setTimeout(() => { $('hint').textContent = ''; }, seconds * 1000);
}

// --- The builds, at the top of the Wiring menu ---
$('build-list').append(...Object.entries(rig.builds).map(([name, build]) => {
  const button = document.createElement('button'), line = document.createElement('small');
  button.className = 'build'; button.dataset.build = name;
  line.textContent = build.line;
  button.append(build.title);
  if (build.not_recommended) {   // it stays available, but says so before it is chosen
    const flag = document.createElement('span');
    flag.className = 'flag'; flag.textContent = 'Not recommended';
    button.append(flag); button.dataset.tip = build.not_recommended;
  }
  button.append(line);
  return button;
}));
// --- The views, listed beside their button ---
$('fly-views').append(...VIEW_GROUPS.map(([title, views]) => {
  const column = document.createElement('div'), heading = document.createElement('p');
  heading.className = 'caption'; heading.textContent = title;
  column.append(heading, ...Object.entries(views).map(([name, label]) => {
    const button = document.createElement('button');
    button.dataset.view = name; button.textContent = label; button.dataset.tip = VIEW_TIPS[name];
    const key = NUMBER_KEYS.indexOf(name) + 1;
    if (key) button.dataset.key = String(key);
    if (CRADLE_VIEWS.includes(name)) button.dataset.cradleOnly = '';
    return button;
  }));
  return column;
}));
// --- Draw every control from the state ---
const CRADLE_ONLY = 'Cradle rig only';
// A control that does not apply says why in its tooltip. Its own words come back with it.
const ownTips = new Map();
function setOff(b, why) {
  if (!ownTips.has(b)) ownTips.set(b, b.dataset.tip);
  b.setAttribute('aria-disabled', String(Boolean(why)));
  if (why || ownTips.get(b)) b.dataset.tip = why || ownTips.get(b); else delete b.dataset.tip;
}
export function refresh() {
  if (outdated()) {   // another part, rig or build: the original comes back first, and the panel closes
    if (state.viewing) { endViewing(); return; }
    stopTurning();
    if (!$('turn').hidden) showSide(state.selected ? 'card' : guideStep >= 0 ? 'guide' : null);
  }
  all('[data-rig]').forEach((b) => press(b, b.dataset.rig === state.rig));
  all('[data-view]').forEach((b) => press(b, b.dataset.view === state.view));
  all('[data-path]').forEach((b) => press(b, state.paths[b.dataset.path]));
  all('[data-toggle]').forEach((b) => press(b, state[b.dataset.toggle]));
  all('[data-audio]').forEach((b) => press(b, b.dataset.audio === state.audio));
  const build = buildNow();
  all('[data-build]').forEach((b) => press(b, b.dataset.build === build));
  $('build-tag').textContent = `Build: ${build ? rig.builds[build].title : 'Custom'}`;
  const against = Boolean(rig.builds[build]?.not_recommended);
  $('build-tag').classList.toggle('against', against);
  $('build-tag').dataset.tip = against ? 'Not recommended. Change the build' : 'Change the build';
  all('[data-hub]').forEach((b) => press(b, b.dataset.hub === state.hubBuild));
  all('[data-esp]').forEach((b) => press(b, b.dataset.esp === state.espBoard));
  all('[data-labels]').forEach((b) => press(b, b.dataset.labels === state.labels));
  all('[data-shell]').forEach((b) => press(b, Number(b.dataset.shell) === state.shellOpacity));
  all('[data-explode]').forEach((b) => press(b, Number(b.dataset.explode) === Math.round(state.explodeTarget * 100)));
  all('[data-cradle-only]').forEach((b) => {
    if (b.dataset.shell && state.viewing) setOff(b, b.dataset.shell === '0' ? 'Not for one print alone' : '');   // any rig: the print is what counts
    else setOff(b, state.rig !== 'cradle' ? CRADLE_ONLY : '');
  });
  $('explode').value = Math.round(state.explodeTarget * 100);
  $('explode-value').textContent = `${$('explode').value}%`;
  $('desk-warning').hidden = state.rig !== 'desk';
  $('keepout-legend').hidden = !state.showKeepOuts;
  $('dock-more').hidden = !state.dockOpen;
  $('dock-toggle').setAttribute('aria-expanded', String(state.dockOpen));
  press($('sound'), sound.on);
  press($('tool-explode'), state.explodeTarget > 0);
  press($('tool-measure'), state.measuring);
  showCut();
  press($('tool-phone'), PHONE_OPTIONS.some((key) => state[key]));
  press($('tool-prints'), Boolean(state.viewing) || state.printColours || state.shellOpacity < 1);
  press($('tool-labels'), state.labels !== 'off');
  if (!$('panel-prints').hidden) showPrintInfo();
  press($('show-only'), state.isolate);
  document.body.classList.toggle('measuring', state.measuring);
  document.body.classList.toggle('turning', Boolean(state.turning));
  setOff($('tool-measure'), state.turning ? 'Finish rotating first' : '');
  $('turn-open').hidden = !turnsWith(state.selected);
  drawRail(STEPS, guideStep, $('panel-prints').hidden ? null : printsHere());
  applyLens();
  applyVisualState();
  repaint();
  writeUrl();
  invalidate();
}

function changeRig(name) {
  if (name !== state.rig) { clearTrace(); clearMeasure(); }
  state.rig = name;
  applyLayout();
}
export function setRig(name) {
  if (guideStep >= 0) guideRig = before.rig = name;
  changeRig(name);
  if (state.selected && !partAvailable(state.selected)) closeCard();
  refocus();
  refresh();
  if (state.selected || guideStep >= 0) { frameFocus(); return; }
  enterView(viewsHere().includes(state.view) || !VIEW_LABELS[state.view] ? state.view ?? 'overview' : 'overview');
  refresh();
}
export function setPath(path, on) {
  setPathState(path, on);
  if (state.selected && !partAvailable(state.selected)) closeCard();
  if (state.selected) fillCard();   // the piezo's text depends on the path
  refocus();
  refresh();
}
// Switch the audio box, the paths and the hub's board together. The build guide goes on with the new build.
export function setBuild(name) {
  applyBuild(name);
  applyLayout();
  if (guideStep >= 0) before.paths = { ...state.paths };
  if (guideStep >= 0 && !state.selected) { showStep(guideStep); return; }
  if (state.selected && !partAvailable(state.selected)) closeCard();
  if (state.selected) fillCard();
  refocus();
  if (!sideOpen()) enterView('overview');   // all of it, as large as it fits
  refresh();
  if (!$('parts').hidden) fillParts();
}
export function setHub(name) {
  state.hubBuild = name;
  if (state.selected && !partAvailable(state.selected)) closeCard();
  applyLayout();
  refocus();
  if (!sideOpen()) enterView('hub');
  refresh();
}
// Another ESP32-S3 board brings its own tray, plug and wires. No build depends on it. A print on show gives way to the new one.
export function setEspBoard(name) {
  const free = cameraFree();
  state.espBoard = name;
  if (state.selected && !partAvailable(state.selected)) closeCard();
  applyLayout();
  if (state.viewing) { viewPrint(printAt); return; }
  if (guideStep >= 0 && !state.selected) { showStep(guideStep); return; }
  if (state.selected) fillCard();
  refocus();
  if (free) enterView('esp32');
  refresh();
  if (state.selected) frameFocus();
}
// Switch between the ways to record sound, and show the box in question.
export function setAudio(name) {
  state.audio = name;
  if (guideStep >= 0 && !state.selected) { showStep(guideStep); return; }
  if (state.selected && !partAvailable(state.selected)) closeCard();
  if (state.selected) fillCard();
  refocus();
  if (!sideOpen()) enterView('audio');
  refresh();
}
export function setOption(key, value) { takeOver(key); state[key] = value; refresh(); }
const cycleRig = () => { const names = ['cradle', 'foam', 'desk']; setRig(names[(names.indexOf(state.rig) + 1) % 3]); };

// --- Side panel: the part card, the build guide or the parts list, one at a time ---
let guideStep = -1;   // the open step, or -1 when the guide is closed
let guideRig = null;  // the rig the visitor chose during the guide
let before = null;    // the rig and paths from before the guide
let opener = null;    // where keyboard focus returns when a panel closes
const sideOpen = () => ['card', 'guide', 'parts', 'turn'].some((id) => !$(id).hidden);
function toggleTools(open) {
  $('tools').classList.toggle('open', open);
  $('tools-toggle').setAttribute('aria-expanded', String(open));
}
function showSide(name) {
  if (name) hidePanels(false);   // a card or the guide is asked for
  if (name) closeFlyout();   // the tools move aside for a side panel
  ['card', 'guide', 'parts', 'turn'].forEach((id) => { $(id).hidden = id !== name; });
  document.body.classList.toggle('side-open', Boolean(name));
  if (name) toggleTools(false);   // on a small screen both do not fit
  if (name && !roomy.matches && openPanel()) showPanel(null);
  all('[data-open=guide]').forEach((b) => b.setAttribute('aria-expanded', String(guideStep >= 0)));
  all('[data-open=parts]').forEach((b) => b.setAttribute('aria-expanded', String(name === 'parts')));
  refit();
}

const netNamed = (id) => netlist.nets.find((n) => `net:${n.name}` === id);
const partOfSelection = (id) => (id.startsWith('net:') ? partOfNet(netNamed(id)) : id);
const partAvailable = (id) => (id.startsWith('net:') ? netAvailable(netNamed(id)) : partShown(id));
// Switch to the rig, audio setup and path that a part belongs to.
function bringIn(id) {
  const net = netNamed(id), part = partOfSelection(id), root = PARENT[part] ?? part;
  const setups = net ? net.setups : SETUPS_OF[part] ?? SETUPS_OF[root];
  if (!inSetup(setups)) state.audio = setups[0];
  if (!onBoard(part)) { state.espBoard = DEFAULTS.espBoard; applyLayout(); }
  if (BUILD_OF[part]) { state.hubBuild = BUILD_OF[part]; applyLayout(); }
  if (RIG_OF[root] && RIG_OF[root] !== state.rig) changeRig(RIG_OF[root] === 'bench' ? 'foam' : RIG_OF[root]);
  if (partAvailable(id)) return;
  const paths = net ? [pathKey(net)] : [...pathsOf(root)].slice(0, 1);
  if (net && pathKey(net) === 'S') paths.unshift('P');
  paths.forEach((path) => setPathState(path, true));
}
function refocus() {
  const ids = state.selected ? [state.selected] : guideStep >= 0 ? STEPS[guideStep].ids : state.spotlight;
  state.focus = ids && (ids === 'wires' ? focusOnWires() : focusOn(ids));
  // The guide fades nothing: only the parts fitted so far are in the scene.
  if (guideStep >= 0 && !state.selected) Object.keys(COMPONENT_DB).filter((id) => !OVERLAYS.includes(id)).forEach((id) => state.focus.parts.add(id));
}

const focusBox = new THREE.Box3(), meshBox = new THREE.Box3();
function frameFocus() {
  updateWiring();
  const ids = (state.selected ? [state.selected] : STEPS[guideStep].ids).flatMap(familyOf);
  focusBox.makeEmpty();
  interactables.forEach((mesh) => {
    const { compId, net } = mesh.userData;
    if (!mesh.visible || !ids.some((id) => (id.startsWith('net:') ? net === id.slice(4) : compId === id && (!net || compId.startsWith('usb_'))))) return;
    focusBox.union(meshBox.setFromObject(mesh));
  });
  if (focusBox.isEmpty()) return;
  focusBox.min.divideScalar(MM); focusBox.max.divideScalar(MM);
  frameBox(focusBox);
}

// Shows a part, or one wire as 'net:SCK': its card, its label, its wires, and a closer view.
export function select(id) {
  endViewing(false);
  if (!sideOpen()) rememberPose();
  if (!partAvailable(id)) bringIn(id);   // chosen from the list: bring it into the scene first
  if (state.shellOpacity === 0 && inShell(id)) { takeOver('shellOpacity'); state.shellOpacity = 1; }
  if (state.phoneOnly && !withPhone(partOfSelection(id))) state.phoneOnly = false;   // or the part would not show
  state.selected = id;
  state.spotlight = null;
  refocus();
  fillCard();
  showClearance();
  $('hint').textContent = '';
  showSide('card');
  refresh();
  frameFocus();
}
function fillCard() {
  const text = cardFor(state.selected);
  $('card-name').textContent = text.name;
  $('card-line').textContent = text.line;
  $('card-facts').replaceChildren(...text.facts.map((fact) => { const li = document.createElement('li'); li.textContent = fact; return li; }));
  $('card-warn').textContent = text.warn;
  $('card-warn').hidden = !text.warn;
}
// The full window: purpose, wiring, size, what to buy, one check, and the parts beside it.
function openDetails() {
  const id = state.selected, full = detailsFor(partOfSelection(id)), wiring = wiringOf(id);
  $('details-name').textContent = id.startsWith('net:') ? cardFor(id).name : full.name;
  $('details-role').textContent = full.role;
  $('details-wiring').hidden = !wiring.length;
  $('details-wires').replaceChildren(...wiring.flatMap(([name, path]) => {
    const dt = document.createElement('dt'), dd = document.createElement('dd');
    dt.textContent = name; dd.textContent = path; return [dt, dd];
  }));
  $('details-spec').textContent = full.spec;
  $('details-buy').textContent = full.buy;
  $('details-check').textContent = full.safety;
  const drawing = drawingFor(partOfSelection(id), state.audio);
  $('details-drawing').hidden = !drawing;
  $('details-drawing').dataset.drawing = drawing ?? '';
  $('details-drawing').textContent = drawing && showsSizes(drawing) ? 'Drawing with sizes' : 'Circuit drawing';
  const related = relatedTo(id);
  $('details-related').hidden = !related.length;
  $('details-links').replaceChildren(...related.map((other) => {
    const button = document.createElement('button');
    button.textContent = COMPONENT_DB[other].label;
    button.dataset.part = other;
    button.addEventListener('click', () => { $('details').close(); select(other); });
    return button;
  }));
  $('details').showModal();
  $('details').scrollTop = 0;
}
// --- Turning one part on its own ---
function openTurn() {
  const id = turnsWith(state.selected);
  if (!id) { hint(state.selected ? 'This part does not turn' : 'Tap a part first'); return; }
  if (state.measuring) setMeasuring(false);
  clearMeasure();
  const around = startTurning(id);
  $('turn-title').textContent = `Rotate: ${COMPONENT_DB[id].label}`;
  showSide('turn');
  refresh();
  onTurn.callback();
  frameBox(around, 0.6, true);
  $('turn-done').focus({ preventScroll: true });
}
// Everything is back in its place, and so is the card.
function closeTurn() {
  if (state.viewing) { endViewing(); return; }
  if (!state.turning) return;
  stopTurning();
  showSide('card');
  refresh();
  frameFocus();
  $('turn-open').focus({ preventScroll: true });
}
onTurn.callback = () => Object.entries(angles()).forEach(([axis, degrees]) => {
  const slider = document.querySelector(`[data-angle=${axis}]`);
  if (Number(slider.value) !== degrees) slider.value = degrees;
  slider.nextElementSibling.textContent = `${degrees}°`;
});
// Leaves the part, back to the guide if one is running.
function closeCard() {
  stopTurning();
  state.selected = null;
  state.isolate = false;
  refocus();
  showSide(guideStep >= 0 ? 'guide' : null);
}

function setAside(aside) {
  if (state.aside === aside) return;
  state.aside = aside;
  applyLayout();
}
function showStep(index) {
  endViewing(false);
  if (!sideOpen()) rememberPose();
  if (guideStep < 0) { giveBack(); Object.assign(state, { phoneOnly: false, phoneOut: false }); before = { rig: state.rig, paths: { ...state.paths } }; guideRig = null; }
  guideStep = index;
  const step = STEPS[index], stepRig = guideRig ?? 'cradle', chosen = (value) => textFor(value, state);
  state.selected = null;
  state.missing = missingAt(index);
  setAside(Boolean(step.aside));
  if (state.rig !== stepRig) changeRig(stepRig);
  state.lowering = step.lower && state.rig === 'cradle' && !reducedMotion() ? 1 : 0;
  // The guide builds the whole rig, so nothing stays switched off.
  ['A', 'P', 'S', state.paths.C ? 'C' : 'B'].forEach((path) => setPathState(path, true));
  $('guide-count').textContent = `${index + 1}/${STEPS.length}`;
  $('guide-count').setAttribute('aria-label', `Step ${index + 1} of ${STEPS.length}`);
  $('guide-title').textContent = step.title;
  $('guide-text').textContent = chosen(step.text);
  $('guide-check').textContent = chosen(step.check);
  $('guide-drawing').disabled = !step.drawing;   // it keeps its place, so that nothing beside it moves
  $('guide-drawing').dataset.tip = step.drawing ? 'Circuit drawing for this step' : 'This step has no drawing';
  $('guide-drawing').dataset.drawing = chosen(step.drawing) ?? '';
  $('guide-done').checked = stepsDone.has(step.title);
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
  setAside(false);
  state.paths = before.paths;
  if (state.rig !== before.rig) changeRig(before.rig);
}
$('guide-done').addEventListener('change', (e) => { stepsDone.put(STEPS[guideStep].title, e.target.checked); refresh(); });
onRail.step = (index) => showStep(index);
$('guide-back').addEventListener('click', () => showStep(guideStep - 1));
$('guide-next').addEventListener('click', () => { if (guideStep < STEPS.length - 1) showStep(guideStep + 1); else closeSide(); });

function closeSide() {
  if (state.selected) closeCard();
  else { endGuide(); refocus(); showSide(null); }
  if (guideStep >= 0) frameFocus();
  else {
    returnToPose();
    spotlight(state.view);
  }
  refresh();
  if (opener?.isConnected && $('card').hidden && $('guide').hidden) opener.focus();
}
all('[data-close]').forEach((b) => b.addEventListener('click', closeSide));

// The parts list lets the keyboard reach every part and wire, grouped by what they belong to.
const OTHER = 'Other builds';
const GROUPS = ['Phone', 'Cradle', 'Accelerometer', 'Piezo', 'Path C', 'Buttons', 'Audio', 'Bench', OTHER];
const PATH_GROUP = { A: 'Accelerometer', B: 'Piezo', C: 'Path C', S: 'Buttons', P: 'Audio' };
// Whether the chosen audio box and piezo path use a part or wire, whatever the rig and the switches.
function inThisBuild(id) {
  const net = netNamed(id), piezo = state.paths.C ? 'C' : 'B', other = piezo === 'C' ? 'B' : 'C';
  if (net) return inSetup(net.setups) && net.path !== other;
  const setups = SETUPS_OF[id] ?? SETUPS_OF[PARENT[id]], paths = pathsOf(id);
  return inSetup(setups) && onBoard(id) && (!paths || paths !== other) && !(PARENT[id] && pathsOf(PARENT[id]) === other);
}
function groupOf(id) {
  if (!inThisBuild(id)) return OTHER;
  if (id.startsWith('net:')) return PATH_GROUP[pathKey(netNamed(id))];
  if (id === 'phone' || PARENT[id] === 'phone') return 'Phone';
  if (RIG_OF[id] === 'cradle' || inShell(id)) return 'Cradle';
  if (id === 'lightning_adapter') return 'Audio';
  return id === 'breadboard' ? 'Bench' : PATH_GROUP[COMPONENT_DB[id].path] ?? 'Bench';
}
function fillParts() {
  const ids = [...Object.keys(COMPONENT_DB).filter((id) => !id.startsWith('wire')),
    ...new Set(wires.filter((w) => /^wire/.test(w.mesh.userData.compId)).map((w) => `net:${w.net.name}`))];
  const names = ids.map((id) => cardFor(id).name);
  // Some wires exist once per audio setup, or on Path A and Path C.
  const suffix = (id) => rig.audio_setups[netNamed(id)?.setups[0]]?.model.replace('Behringer ', '') ?? 'Path C';
  $('parts-list').replaceChildren(...GROUPS.flatMap((title) => {
    const heading = document.createElement('h3'), list = document.createElement('ul');
    heading.textContent = title;
    ids.forEach((id, i) => {
      if (groupOf(id) !== title) return;
      const button = document.createElement('button');
      button.textContent = names.indexOf(names[i]) === i ? names[i] : `${names[i]} (${suffix(id)})`;
      button.dataset.part = id;
      button.addEventListener('click', () => { select(id); $('card-close').focus(); });
      const li = document.createElement('li'); li.append(button); list.append(li);
    });
    return [heading, list];
  }));
}
fillParts();

// --- Clearance of the sensors and their wires from the cradle ---
const shellEdge = -(rig.cradle.bay_outside_mm[1] / 2);
function sampleItems() {
  const items = [], size = new THREE.Vector3();
  updateWiring();
  [...memsSolids, brassDisc].filter(objectVisible).forEach((mesh) => {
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
export const checkClearance = () => (state.rig === 'cradle' && !sensorsAway() ? clearances(sampleItems()) : null);
const CLEARANCE_PARTS = ['mems', 'piezo', 'cradle_shell', 'cradle_pads', 'cradle_hatch'];
export function showClearance() {
  const el = $('clearance');
  const result = CLEARANCE_PARTS.includes(state.selected) && state.explodeCurrent === 0 && state.outCurrent === 0 ? checkClearance() : null;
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
  const hits = raycaster.intersectObjects(interactables, false).filter((h) => objectVisible(h.object) && !isHidden(h.object) && !cutAway(h.point));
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
canvas.addEventListener('pointermove', (e) => {
  if (e.pointerType !== 'mouse' || e.buttons !== 0) return;
  if (state.turning) { setHover(null); container.style.cursor = overPart(e) ? 'move' : ''; } else setHover(pick(e));
});
canvas.addEventListener('pointerleave', () => setHover(null));
canvas.addEventListener('pointerdown', (e) => { down = { x: e.clientX, y: e.clientY }; closeMenus(false, narrow.matches); });   // the scene stays still under the pointer
canvas.addEventListener('pointerup', (e) => {
  if (state.turning || !down || Math.hypot(e.clientX - down.x, e.clientY - down.y) >= 6) return;
  const hit = pick(e);
  if (state.measuring) {
    if (hit) hint(addPoint(hit.point) === 1 ? 'Tap the second point' : 'Tap again to start over');
    return;
  }
  // The desk is too easily hit by accident, so it opens from the parts list only.
  if (!hit || hit.id === 'desk') { if (state.selected) closeSide(); return; }
  opener = null;
  select(hit.id);
});
onUserMove.callback = () => { all('[data-view]').forEach((b) => press(b, false)); writeUrl(); };

// --- Menus: one open at a time; bottom sheets on small screens ---
const menuButtons = all('[aria-controls^="menu-"]');
function closeMenus(returnFocus = false, moves = true) {
  const wasOpen = document.body.classList.contains('menu-open');
  document.body.classList.remove('menu-open');
  menuButtons.forEach((button) => {
    if (button.getAttribute('aria-expanded') !== 'true') return;
    button.setAttribute('aria-expanded', 'false');
    $(button.getAttribute('aria-controls')).hidden = true;
    if (returnFocus) (button.offsetParent ? button : $(button.closest('#tools') ? 'tools-toggle' : 'menu-main-button')).focus();
  });
  tellMenuLinks();
  if (wasOpen && moves) refit();   // it covered part of the scene
}
// The buttons elsewhere that open a menu light up with it.
const tellMenuLinks = () => all('[data-menu][aria-expanded]').forEach((b) => b.setAttribute('aria-expanded', String(!$(b.dataset.menu).hidden)));
function openMenu(button) {
  closeFlyout();
  const menu = $(button.getAttribute('aria-controls')), at = button.getBoundingClientRect(), strip = button.closest('#tool-strip')?.getBoundingClientRect();
  button.setAttribute('aria-expanded', 'true');
  menu.hidden = false;
  // Below its button in the bar, or beside the tools, clear of the camera's buttons and the pan pad.
  menu.style.setProperty('--from-right', `${Math.max(8, window.innerWidth - (strip ? $('tools').getBoundingClientRect().left - 6 : at.right))}px`);
  menu.style.setProperty('--from-top', `${strip ? Math.max(8, Math.min(at.top, window.innerHeight - menu.offsetHeight - 8)) : at.bottom + 6}px`);
  document.body.classList.add('menu-open');
  tellMenuLinks();
  refit();
}
menuButtons.forEach((button) => button.addEventListener('click', () => {
  const open = button.getAttribute('aria-expanded') !== 'true';
  closeMenus();
  if (open) openMenu(button);
}));
// On a small screen the one menu leads to the others.
all('[data-menu]').forEach((b) => b.addEventListener('click', () => {
  const open = $(b.dataset.menu).hidden;
  closeMenus();
  if (!open) return;
  openMenu(document.querySelector(`[aria-controls=${b.dataset.menu}]`));
  $(b.dataset.menu).querySelector('button:not([data-close-menu])').focus({ preventScroll: true });
}));
all('[data-close-menu]').forEach((b) => b.addEventListener('click', () => closeMenus(true)));
document.addEventListener('pointerdown', (e) => { if (!e.target.closest('.menu, [data-menu], [aria-controls^="menu-"]')) closeMenus(); });

// --- Controls ---
// A control that does not apply stays in place, and says why when pressed.
const onPress = (selector, action) => all(selector).forEach((b) => b.addEventListener('click', () => {
  if (b.getAttribute('aria-disabled') === 'true') hint(b.dataset.tip); else action(b);
}));
// Closes the card, the guide or the list, without moving the camera.
const closeAll = () => { leavePart(); refresh(); };
const leavePart = () => { state.selected = null; state.isolate = false; state.spotlight = null; endGuide(); refocus(); showSide(null); };
function spotlight(view) { if (SPOTLIGHTS[view]) { state.spotlight = SPOTLIGHTS[view]; refocus(); } }
// Goes to a view with the settings that belong to it. Those of the view before it are given back.
function enterView(name, seconds) {
  endViewing(false);
  lend(VIEW_SETS[name]);
  state.phoneOnly = false;
  spotlight(name);
  applyVisualState();   // a view that frames parts has to know which of them show
  goToView(name, seconds);
}
let lastView = 'overview';   // from where the button goes on, also after the visitor has turned the camera
export function showView(name, seconds) {
  leavePart();
  enterView(name, seconds);
  lastView = name;
  refresh();
}
function cycleView(step) {
  const names = viewsHere(), next = (names.indexOf(lastView) + step + names.length) % names.length;
  showView(names[next]);
  hint(`${VIEW_LABELS[names[next]]} · ${next + 1}/${names.length}`, 2.5);
}
onPress('[data-rig]', (b) => setRig(b.dataset.rig));
onPress('[data-view]', (b) => {
  if (narrow.matches) { closeFlyout(); toggleTools(false); $('tools-toggle').focus(); }   // the tools make way for the view
  showView(b.dataset.view);
});
const freeForFly = () => closeMenus();
flyout($('tool-views'), $('fly-views'), freeForFly);
// What a button switches on comes into sight. The camera stays where it is when something is switched off, when a card or the
// guide holds it, and when the visitor looks at one print, at a cut or straight at the phone.
const cameraFree = () => !sideOpen() && !state.viewing && !state.phoneOnly && !state.sectionCut;
const FROM_ABOVE = new THREE.Vector3(-0.2, 0.85, 0.65);
function togglePath(path) {
  const on = !state.paths[path];
  setPath(path, on);
  // A path is seen whole: its own parts and the audio box or board it ends in.
  if (on && cameraFree()) { lookAtParts((id) => ofTheRig(id) && pathsOf(id).includes(path), FROM_ABOVE); refresh(); }
}
function showPhone(room = 88, up = 0) {
  const [target, from] = VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'].phone;
  lookAtPlace(target.clone().add(point3(0, up, 0)), from, room);
}
const SHOWS = {
  xrayMode: () => showPhone(), showKeepOuts: () => showPhone(), showArrows: () => goToPlace('sensors'), showSizes: () => showPhone(104), phoneOut: () => showPhone(125, 35), phoneOnly: () => showPhone(),
  showTaptic: () => { const [target] = VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'].taptic; lookAtPlace(target, VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'].phone[1], 62); },
  // In the cradle the magnets face down into the shell, so the phone is shown on its own from behind for as long as they are on.
  showMagsafe: () => { if (state.rig === 'cradle') { lend({ phoneOnly: true }); facePhone('rear', false); } else showPhone(); },
  printColours: () => lookAtParts(ofTheRig, FROM_ABOVE)
};
const goToPlace = (name) => lookAtPlace(...VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'][name]);
function toggle(key) {
  const free = cameraFree();
  setOption(key, !state[key]);
  if (key === 'showMagsafe' && !state[key] && Object.hasOwn(state.lent, 'phoneOnly')) { giveBack(); refresh(); }
  if (state[key] && free && SHOWS[key]) { SHOWS[key](); refresh(); }
}
onPress('[data-path]', (b) => togglePath(b.dataset.path));
onPress('[data-build]', (b) => setBuild(b.dataset.build));
onPress('[data-audio]', (b) => setAudio(b.dataset.audio));
onPress('[data-hub]', (b) => setHub(b.dataset.hub));
onPress('[data-esp]', (b) => setEspBoard(b.dataset.esp));
onPress('[data-labels]', (b) => setOption('labels', b.dataset.labels));
onPress('#open-details', openDetails);
onPress('[data-toggle]', (b) => toggle(b.dataset.toggle));
onPress('[data-shell]', (b) => setOption('shellOpacity', Number(b.dataset.shell)));
onPress('[data-trigger]', (b) => triggerPulse(b.dataset.trigger));
onPress('#sound', () => { sound.on = !sound.on; refresh(); });
onPress('#dock-toggle', () => setOption('dockOpen', !state.dockOpen));
// --- Panels beside the toolbar: they stay open, one at a time, while you work in the scene ---
const PANELS = { 'panel-phone': 'tool-phone', 'panel-prints': 'tool-prints', 'panel-section': 'tool-section' };
const roomy = window.matchMedia('(min-width: 1180px)');   // room for a side panel as well
const openPanel = () => Object.keys(PANELS).find((id) => !$(id).hidden) ?? null;
function showPanel(name) {
  if (name !== 'panel-prints') endViewing();
  closeFlyout(); closeMenus();
  if (name && !roomy.matches && sideOpen()) closeSide();
  Object.entries(PANELS).forEach(([id, tool]) => { $(id).hidden = id !== name; $(tool).setAttribute('aria-expanded', String(id === name)); });
  document.body.classList.toggle('panel-open', Boolean(name));
  if (name) toggleTools(false);
  refit();
}
function closePanel() {
  const name = openPanel();
  if (!name) return;
  const inside = $(name).contains(document.activeElement);
  showPanel(null);
  refresh();
  if (inside) ($(PANELS[name]).offsetParent ? $(PANELS[name]) : $('tools-toggle')).focus({ preventScroll: true });
}
all('[data-close-panel]').forEach((b) => b.addEventListener('click', closePanel));

const togglePanel = (name) => { if ($(name).hidden) { showPanel(name); refresh(); } else closePanel(); };
onRail.signal = togglePath;

const point3 = (...at) => new THREE.Vector3(...at);
// --- The phone ---
const PHONE_OPTIONS = ['xrayMode', 'showTaptic', 'showMagsafe', 'showKeepOuts', 'showSizes', 'phoneOnly', 'phoneOut'];
onPress('#tool-phone', () => togglePanel('panel-phone'));
// Straight at one side of the phone, with its top edge up. Everything else would be in the way, so it is hidden.
function facePhone(side, keep = true) {
  const up = state.rig === 'cradle', top = up ? -1 : 1, y = phoneAssembly.position.y, ends = { screen: up ? 1 : -1, rear: up ? -1 : 1 };
  if (keep) setOption('phoneOnly', true); else refresh();
  if (side === 'ports') lookAtPlace(point3(0, y, -top * rig.phone.length_mm / 2), point3(0, 0.3, -top), 46);
  else lookAtPlace(point3(0, y, 0), point3(0, ends[side], -top * ends[side] * 5e-4), state.showSizes ? 106 : 90);
  refresh();
}
onPress('[data-phone-face]', (b) => facePhone(b.dataset.phoneFace));

// --- The prints, one at a time ---
let printSet = 'build', printAt = 'phone_cradle';   // which prints to go through, and the one that the panel is about
let beforePrint = null;                             // where the camera was
const printsHere = () => (printSet === 'all' ? Object.keys(rig.prints) : printKeys(state));
function showPrintInfo() {
  const keys = printsHere();
  if (!keys.includes(printAt)) printAt = keys[0];
  const print = rig.prints[printAt], tray = printAt === 'esp32_tray', [long, wide] = tray ? espBoard().tray_mm : rig.cradle.modules_mm[printAt], high = pieceBox(printAt).getSize(point3()).y / MM;
  $('print-name').textContent = print.name;
  $('print-count').textContent = `${keys.indexOf(printAt) + 1}/${keys.length}`;
  $('print-line').textContent = `${print.holds}${tray ? ` (${espBoard().name})` : ''}.`;
  $('print-facts').replaceChildren(...[`${[wide, long, high].map(Math.round).join(' × ')} mm`, print.quantity > 1 ? `Print ${print.quantity}` : 'Print one', print.on_bed].map((fact) => { const li = document.createElement('li'); li.textContent = fact; return li; }));
  press($('print-alone'), Boolean(state.viewing) && !state.onBed); press($('print-bed'), Boolean(state.viewing) && state.onBed);
  all('[data-print-set]').forEach((b) => press(b, b.dataset.printSet === printSet));
  document.querySelector('[data-print-set=all]').textContent = `All ${Object.keys(rig.prints).length}`;
}
// Shows one print in the middle of the screen, with nothing around it.
export function viewPrint(key, onBed = state.onBed) {
  const first = !state.viewing;
  if (!printsHere().includes(key)) printSet = 'all';
  printAt = key;
  if (state.selected || guideStep >= 0) closeAll();
  if (state.measuring) setMeasuring(false);
  if (first) beforePrint = here();
  if ($('panel-prints').hidden) showPanel('panel-prints');
  const { radius, height } = showPrint(key, onBed);
  refresh();
  // Each one is seen from the side that the last one was turned to.
  const from = first ? point3(0.45, 0.8, 0.95) : camera.position.clone().sub(controls.target);
  lookAtPlace(point3(0, onBed ? 6 : height, 0), from, radius * 1.05, first ? 0 : 0.3);
  refresh();
}
function endViewing(returns = true) {
  if (!state.viewing) return;
  stopTurning();
  state.onBed = false;
  if (returns && beforePrint) flyBack(beforePrint);
  beforePrint = null;
  refresh();
}
function stepPrint(step) {
  const keys = printsHere();
  viewPrint(state.viewing ? keys[(keys.indexOf(printAt) + step + keys.length) % keys.length] : printAt);
}
onPress('#tool-prints', () => togglePanel('panel-prints'));
onRail.print = (key) => viewPrint(key);
onPress('#print-back', () => stepPrint(-1));
onPress('#print-next', () => stepPrint(1));
onPress('#print-alone', () => { if (state.viewing && !state.onBed) endViewing(); else viewPrint(printAt, false); });
onPress('#print-bed', () => { if (state.viewing && state.onBed) viewPrint(printAt, false); else viewPrint(printAt, true); });
onPress('[data-print-set]', (b) => { printSet = b.dataset.printSet; refresh(); if (state.viewing && state.viewing !== printAt) viewPrint(printAt); });

// --- The section ---
const LOOK_DOWN = 0.45, NAMES_OF_AXIS = { x: 'across', y: 'along', z: 'height' };
let beforeCut = null;   // where the camera was
function showCut() {
  press($('tool-section'), state.sectionCut);
  all('[data-cut-axis]').forEach((b) => press(b, b.dataset.cutAxis === state.cutAxis));
  press($('cut-flip'), state.cutFlip);
  if (state.sectionCut || !$('panel-section').hidden) {
    const [from, to] = cutRange();
    Object.assign($('cut-at'), { min: from, max: to });
    $('cut-at').value = state.cutAt;
  }
  $('cut-value').textContent = `${state.cutAt.toFixed(1)} mm`;
  $('cut-at').setAttribute('aria-valuetext', `${state.cutAt} millimetres ${NAMES_OF_AXIS[state.cutAxis]}`);
}
function cutAt(at, axis = state.cutAxis, flip = state.cutFlip) {
  takeOver('sectionCut', 'cutAxis', 'cutAt', 'cutFlip');
  Object.assign(state, { sectionCut: true, cutAxis: axis, cutAt: at, cutFlip: flip });
  refresh();
}
// The side the cut is seen from: the one that was taken away, from a little above it (or below, when the lower half is gone).
function cutSide() {
  const from = cutDirection().clone().multiplyScalar(state.cutFlip ? -1 : 1);
  if (state.cutAxis === 'z') return from.add(point3(0.12, 0, 0.5));
  return from.add(state.cutAxis === 'x' ? point3(0, LOOK_DOWN, 0.2) : point3(-0.2, LOOK_DOWN, 0));
}
function faceCut() {
  updateWiring(); drawCut();
  if (cutBox.isEmpty()) { hint('The cut is beside the rig'); return; }
  const sphere = cutBox.getBoundingSphere(new THREE.Sphere());
  lookAtPlace(sphere.center, cutSide(), THREE.MathUtils.clamp(sphere.radius * 1.1, 24, 220));
}
// Useful places: the axis, where on it, which side goes, and what to look at. Along Y the foam and the desk are the other way round.
const alongPhone = (z) => (state.rig === 'cradle' ? z : -z);
const STOPS = {
  sensors: () => ({ axis: 'y', at: DEFAULTS.cutAt, look: point3(-6, state.rig === 'cradle' ? 13 : 30, alongPhone(DEFAULTS.cutAt)), radius: 50 }),
  adapter: () => ({ axis: 'x', at: 0, look: point3(0, state.rig === 'cradle' ? 16 : 24, alongPhone(112)), radius: 66 }),
  hatch: () => { const [x, y] = rig.cradle.hatch_button_at_mm[0]; return { axis: 'x', at: ax(x), look: point3(ax(x), 9, y - rig.phone.length_mm / 2 - 3), radius: 24 }; },
  // Off the middle, towards the USB cable: through the socket in use, both rests and the module.
  esp32: () => { const x = espSeat.x - espBoard().sockets.find((s) => s.native).x_mm * 0.55; return { axis: 'x', at: x, look: point3(x, 13, boardSeat(state.espBoard)[2] - 8), radius: 52 }; }
};
function cutThrough(name) {
  const { axis, at, look, radius } = STOPS[name]();
  cutAt(Math.round(at * 10) / 10, axis, false);
  lookAtPlace(look, cutSide(), radius);
  refresh();
}
// The button opens the panel with a cut, and puts everything back when pressed again. The cross closes the panel only.
function toggleSection() {
  if (state.sectionCut && !$('panel-section').hidden) {
    closePanel();
    takeOver('sectionCut', 'cutAxis', 'cutAt', 'cutFlip');
    state.sectionCut = false;
    if (beforeCut) flyBack(beforeCut);
    beforeCut = null;
    refresh();
    return;
  }
  const fresh = !state.sectionCut;
  if (fresh) beforeCut = here();
  showPanel('panel-section');
  if (fresh) cutThrough('sensors'); else refresh();
}
onPress('#tool-section', toggleSection);
onPress('[data-cut-axis]', (b) => {
  const axis = b.dataset.cutAxis;
  state.cutAxis = axis;
  const [from, to] = cutRange();
  cutAt({ x: 0, y: DEFAULTS.cutAt, z: Math.round((from + to) / 2) }[axis], axis);
  faceCut(); refresh();
});
onPress('[data-cut-stop]', (b) => cutThrough(b.dataset.cutStop));
onPress('#cut-flip', () => { cutAt(state.cutAt, state.cutAxis, !state.cutFlip); faceCut(); refresh(); });
onPress('#cut-face', () => { faceCut(); refresh(); });
$('cut-at').addEventListener('input', (e) => cutAt(Number(e.target.value)));

// --- Tools beside the orb ---
function fit() {
  if (state.viewing) { viewPrint(printAt); return; }
  if (state.selected || guideStep >= 0) { frameFocus(); return; }
  lookAtParts(ofTheRig, camera.position.clone().sub(controls.target).normalize());
  refresh();
}
function setMeasuring(on) {
  state.measuring = on;
  clearMeasure();
  hint(on ? 'Tap two points' : '');
  refresh();
}
const cycleLabels = () => setOption('labels', { off: 'main', main: 'all', all: 'off' }[state.labels]);
flyout($('tool-labels'), $('tool-labels').nextElementSibling, freeForFly);
function explodeTo(part) {
  clearMeasure();
  const free = cameraFree();
  setOption('explodeTarget', part);
  if (part > 0 && free) { goToPlace('exploded'); refresh(); }
}
const explode = () => explodeTo(state.explodeTarget > 0 ? 0 : 1);
onPress('[data-explode]', (b) => explodeTo(Number(b.dataset.explode) / 100));
onPress('#tool-in', () => zoomBy(0.75));
onPress('#tool-out', () => zoomBy(1 / 0.75));
onPress('#tool-fit', fit);
// With a panel open only the camera goes back; otherwise a named view comes back as a whole.
const back = () => {
  if (state.viewing) { endViewing(); return; }
  if (goBack((view) => { if (sideOpen()) goToView(view); else showView(view); })) { if (!state.view) giveBack(); refresh(); } else hint('Nothing to go back to');
};
$('tool-back').addEventListener('click', back);
onHistory.callback = (any) => $('tool-back').setAttribute('aria-disabled', String(!any));
flyout($('tool-explode'), $('explode').closest('.fly'), freeForFly);
onPress('#tool-measure', () => setMeasuring(!state.measuring));
onPress('#turn-open', openTurn);
onPress('#turn-done', closeTurn);
onPress('#turn-reset', resetTurn);
onPress('[data-face]', (b) => showFace(b.dataset.face));
all('[data-angle]').forEach((slider) => slider.addEventListener('input', () => setAngle(slider.dataset.angle, Number(slider.value))));
onPress('#tool-save', () => savePicture().then((name) => hint(`Saved ${name}`)));
// The address already says what is on the screen, so that is the link.
onPress('#tool-link', async () => {
  writeNow();
  const link = window.location.href;
  if (await copyText(link)) { hint('Link copied'); return; }
  $('link-text').value = link;
  $('link-box').showModal();
  $('link-text').focus(); $('link-text').select();
});
// The clipboard exists on https and localhost only, and an embedded page may be refused it or never get an answer.
// The older way needs neither. Returns whether one of them worked.
async function copyText(text) {
  const noAnswer = (written) => Promise.race([written, new Promise((_, reject) => { setTimeout(reject, 1000); })]);
  try { await noAnswer(navigator.clipboard.writeText(text)); return true; } catch { /* the older way, then */ }
  const field = document.createElement('textarea'), focused = document.activeElement;
  field.value = text; field.readOnly = true; field.style.cssText = 'position: fixed; top: 0; opacity: 0;';
  document.body.append(field);
  field.focus({ preventScroll: true }); field.select();
  let copied = false;
  try { copied = document.execCommand('copy'); } catch { /* not allowed either */ }
  field.remove();
  focused?.focus?.({ preventScroll: true });
  return copied;
}
$('tool-full').hidden = !document.fullscreenEnabled;   // an iPhone has no full screen for pages
onPress('#tool-full', () => { if (document.fullscreenElement) document.exitFullscreen(); else document.documentElement.requestFullscreen().catch(() => hint('Not allowed here')); });
document.addEventListener('fullscreenchange', () => press($('tool-full'), Boolean(document.fullscreenElement)));
const bare = () => document.body.classList.contains('bare');
function hidePanels(on) {
  if (on === bare()) return;
  if (on) { closeFlyout(); closeMenus(); }
  document.body.classList.toggle('bare', on);
  $('show-panels').hidden = !on;
  hint(on ? 'H brings the panels back' : '', 2.5);
  refit();
  if (on) $('show-panels').focus({ preventScroll: true }); else if ($('tool-hide').offsetParent) $('tool-hide').focus({ preventScroll: true });
}
onPress('#tool-hide', () => hidePanels(true));
onPress('#show-panels', () => hidePanels(false));
onPress('#tools-toggle', () => toggleTools(!$('tools').classList.contains('open')));
onPress('#show-only', () => { setOption('isolate', !state.isolate); frameFocus(); });
onAxis.callback = (text) => { hint(text, 2.5); refresh(); };

// The same three buttons are in the bar, and in the menu that replaces it on a small screen.
const openerFor = (b) => (b.closest('.menu') ? $('menu-main-button') : b);
onPress('[data-open=diagrams]', () => { closeMenus(); openDiagram(); });
onPress('#guide-drawing', (b) => openDiagram(b.dataset.drawing));
onPress('#details-drawing', () => { $('details').close(); openDiagram($('details-drawing').dataset.drawing); });
onPress('[data-open=guide]', (b) => {
  opener = openerFor(b); closeMenus();
  if (guideStep >= 0) { if (state.selected) closeCard(); closeSide(); return; }   // pressed again: it closes
  showStep(0); $('guide-next').focus();
});
onPress('[data-open=parts]', (b) => {
  opener = openerFor(b); closeMenus();
  if (!$('parts').hidden) { closeSide(); return; }
  if (!sideOpen()) rememberPose();
  leavePart(); refresh(); fillParts(); showSide('parts');
  $('parts-list').querySelector('button').focus();
});
onPress('#open-shortcuts', () => { closeMenus(); $('shortcuts').showModal(); });
onPress('#reset', () => { closeMenus(true); reset(); });
$('explode').addEventListener('input', (e) => { clearMeasure(); setOption('explodeTarget', Number(e.target.value) / 100); });
function reset() {
  leavePart();
  clearMeasure();
  resetState();
  sound.on = false;
  setRig(DEFAULTS.rig);
}

// --- Keyboard ---
const trigger = (type) => { if (!triggerPulse(type)) hint(`Type: ${CRADLE_ONLY.toLowerCase()}`); };
const KEYS = {
  g: () => trigger('typing'), t: () => trigger('sync'), b: () => trigger('music'), m: cycleRig,
  e: explode, f: fit, p: () => setOption('flat', !state.flat), n: () => { if (state.turning) hint('Finish rotating first'); else setMeasuring(!state.measuring); }, o: () => { if (state.turning) closeTurn(); else openTurn(); }, d: () => openDiagram(),
  i: () => { if (state.selected) { setOption('isolate', !state.isolate); frameFocus(); } else hint('Tap a part first'); },
  h: () => hidePanels(!bare()), z: back, v: (e) => cycleView(e.shiftKey ? -1 : 1),
  '+': () => zoomBy(0.75), '=': () => zoomBy(0.75), '-': () => zoomBy(1 / 0.75),
  x: () => toggle('xrayMode'), s: toggleSection,
  l: cycleLabels, c: () => togglePath('C'),
  r: reset, '?': () => $('shortcuts').showModal()
};
const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
NUMBER_KEYS.forEach((name, i) => { KEYS[i + 1] = () => showView(name); });
window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector('dialog[open]')) return;
  if (e.key === 'Escape') {
    if (bare()) hidePanels(false);
    else if (document.body.classList.contains('menu-open')) closeMenus(true);
    else if (flyoutOpen()) closeFlyout();
    else if (state.turning) closeTurn();
    else if (state.measuring) setMeasuring(false);
    else if (all('.side').some((el) => !el.hidden)) closeSide();
    else if (openPanel()) closePanel();
    return;
  }
  if (state.viewing && /^Arrow(Left|Right)$/.test(e.key) && !e.target.closest('input')) {
    e.preventDefault();
    stepPrint(e.key === 'ArrowRight' ? 1 : -1);
    return;
  }
  if (state.turning && !(state.viewing && state.onBed) && ARROWS[e.key] && !e.target.closest('input')) {   // on a slider the arrows move that slider
    e.preventDefault();
    const [right, down] = ARROWS[e.key], by = THREE.MathUtils.degToRad(e.shiftKey ? 1 : 5);
    turnBy(right * by, down * by);
    return;
  }
  if (guideStep >= 0 && !$('guide').hidden && /^Arrow(Left|Right)$/.test(e.key) && !e.target.closest('input[type=range]')) {
    e.preventDefault();
    const to = guideStep + (e.key === 'ArrowRight' ? 1 : -1);   // it stops at both ends: only Finish closes the guide
    if (to >= 0 && to < STEPS.length) showStep(to);
    return;
  }
  if (e.code === 'Space') {   // let Space press the focused control
    if (!e.target.closest('button, a, input, summary')) { e.preventDefault(); trigger('click'); }
    return;
  }
  KEYS[e.key.toLowerCase()]?.(e);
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
['card', 'rail'].forEach((id) => new ResizeObserver(() => refit()).observe($(id)));
