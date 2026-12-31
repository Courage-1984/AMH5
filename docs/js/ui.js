// Everything the visitor operates. Each control changes the state, then refresh() redraws them all from it.
import * as THREE from 'three';
import { COMPONENT_DB, cardFor, detailsFor, measureFirst, netAvailable, partOfNet, relatedTo, wiringOf } from './components.js';
import { BUILD_OF, DEFAULTS, OVERLAYS, applyBuild, buildNow, PARENT, RIG_OF, SETUPS_OF, espBoard, onBoard, familyOf, giveBack, inSetup, inShell, lend, SENSOR_PARTS, sensorsHidden, partShown, pathKey, pathsOf, reducedMotion, resetState, setPathState, sensorsAway, state, takeOver } from './state.js';
import { camera, container, controls, invalidate, renderer } from './stage.js';
import { interactables, objectVisible } from './registry.js';
import { netlist, rig } from './data.js';
import { MM, ax } from './units.js';
import { clearances } from './cradle.js';
import { brassDisc, memsSolids } from './phone.js';
import { applyLayout, atRest } from './rig.js';
import { clearTrace, sound, triggerPulse } from './scope.js';
import { updateWiring, wires } from './wiring.js';
import { applyVisualState, focusOn, focusOnWires, isFaded, isHidden, withPhone } from './visual.js';
import { cutAway, cutBox, cutDirection, cutRange, drawCut } from './cut.js';
import { boardSeat, espSeat } from './prints.js';
import { addPoint, clearMeasure } from './measure.js';
import { angles, onTurn, outdated, overPart, repaint, resetTurn, setAngle, pieceBox, showFace, showPrint, startTurning, stopTurning, turnBy, turnsWith } from './turn.js';
import { savePicture } from './picture.js';
import { slow } from './shade.js';
import { ACTS, ACT_NAMES, FACTS, MOST, actScene, legendColours, placeOfAct } from './vibration.js';
import { APART, KINDS, closeStage, openStage } from './compare.js';
import { CRADLE_VIEWS, NUMBER_KEYS, OTHER_LABELS, SPOTLIGHTS, VIEWS, VIEW_GROUPS, VIEW_LABELS, VIEW_SETS, VIEW_TIPS, viewsHere } from './views.js';
import { SCENES, dropScene, haltScene, onScene, pathOf, playing, startScene, stopScene } from './scenes.js';
import { STOPS, STOP_NAMES, placeOfStop } from './phone-tour.js';
import { holdPan } from './pan.js';
import { onAxis } from './orb.js';
import { drawRail, onRail, stepsDone, tourPlace } from './rail.js';
import { closeFlyout, flyout, flyoutOpen } from './flyout.js';
import { circuitFor, drawingFor, openDiagram } from './diagrams.js';
import { onMine, openMine } from './my-build.js';
import { openAr } from './ar.js';
import { applyLens, endScene, flyBack, frameBox, goBack, goToView, here, lookAtParts, lookAtPlace, lookAtPoints, lookAtView, ofTheRig, onHistory, onUserMove, refit, rememberPose, resizeCamera, returnToPose, zoomBy } from './camera.js';
import { hover } from './labels.js';
import { CHAPTERS, hubAt, missingAt, printKeys, stepsOf, textOf } from './build-tour.js';
import { isPiece, sceneOfStep, thingsOf } from './arrive.js';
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
const PATHS = { A: 'motion', B: 'piezo', C: 'piezo' };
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
  // Its paths, in the colours of the signals that run along them.
  const paths = document.createElement('small');
  paths.className = 'paths';
  [...build.paths].filter((path) => PATHS[path]).forEach((path, i) => {
    const mark = document.createElement('b');
    mark.className = `path-${path.toLowerCase()}`; mark.textContent = `Path ${path}`;
    paths.append(i ? ' + ' : '', mark, ` ${PATHS[path]}`);
  });
  button.append(line, paths);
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
  if (playing() && playing() !== stageKey()) { dropScene(); endTour(); }   // something else took the stage
  if (outdated()) {   // another part, rig or build: the original comes back first, and the panel closes
    if (state.viewing) { endViewing(); return; }
    stopTurning();
    if (!$('turn').hidden) showSide(state.selected ? 'card' : guideStep >= 0 ? 'guide' : null);
  }
  all('[data-rig]').forEach((b) => press(b, b.dataset.rig === state.rig));
  all('[data-view]').forEach((b) => press(b, b.dataset.view === state.view));
  all('[data-toggle]').forEach((b) => press(b, state[b.dataset.toggle]));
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
  // For one print alone any rig will do, but 'Off' would leave nothing to look at.
  all('[data-cradle-only]').forEach((b) => setOff(b, state.rig !== 'cradle' && !(b.dataset.shell && state.viewing) ? CRADLE_ONLY : ''));
  document.querySelector('[data-shell="0"]').hidden = Boolean(state.viewing);
  $('explode').value = Math.round(state.explodeTarget * 100);
  $('explode-value').textContent = `${$('explode').value}%`;
  $('desk-warning').hidden = state.rig !== 'desk';
  $('keepout-legend').hidden = !state.showKeepOuts;
  $('dock-more').hidden = !state.dockOpen;
  $('dock-toggle').setAttribute('aria-expanded', String(state.dockOpen));
  document.body.classList.toggle('traces', state.dockOpen);
  setOff(document.querySelector('[data-toggle=softShade]'), slow.off ? 'Too slow on this device' : '');
  press($('sound'), sound.on);
  press($('tool-explode'), state.explodeTarget > 0);
  press($('tool-measure'), state.measuring);
  showCut();
  press($('tool-phone'), PHONE_OPTIONS.some((key) => state[key]));
  press($('tool-prints'), Boolean(state.viewing) || state.printColours || state.shellOpacity < 1);
  press($('tool-labels'), state.labels !== 'off');
  if (!$('panel-prints').hidden) showPrintInfo();
  if (!$('panel-phone').hidden) showStopInfo();
  press($('tool-vibration'), vibrationOn());
  if (!$('panel-vibration').hidden) showActInfo();
  drawBar();
  press($('show-only'), state.isolate);
  document.body.classList.toggle('measuring', state.measuring);
  document.body.classList.toggle('turning', Boolean(state.turning));
  setOff($('tool-measure'), state.turning ? 'Finish rotating first' : '');
  $('turn-open').hidden = !turnsWith(state.selected);
  all('[data-hub]').forEach((b) => setOff(b, guideStep >= 0 ? 'The tour sets the board' : ''));
  drawRail(guideStep >= 0 ? { steps, at: guideStep, build: tourKey() } : null, $('panel-prints').hidden ? null : { ...printsHere(), at: printAt });
  applyLens();
  applyVisualState();
  repaint();
  writeUrl();
  invalidate();
}

function changeRig(name) {
  if (name !== state.rig) { clearTrace(); clearMeasure(); if (state.stop) leavePhone(false); }
  state.rig = name;
  applyLayout();
}
export function setRig(name) {
  if (guideStep >= 0 && name !== 'cradle') leavePart();   // the tour builds the cradle rig
  if (state.act || state.compare) leaveVibration(false);
  changeRig(name);
  if (state.selected && !partAvailable(state.selected)) closeCard();
  refocus();
  refresh();
  if (state.selected) { frameFocus(); return; }
  if (guideStep >= 0) { showStep(guideStep, { play: false }); return; }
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
// Switch the audio box, the paths and the hub's board together. The build tour goes on with the new build.
export function setBuild(name) {
  applyBuild(name);
  applyLayout();
  if (guideStep >= 0) { goOnWithBuild(); return; }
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
  if (guideStep >= 0 && !state.selected) { showStep(guideStep, { play: false }); return; }
  if (state.selected) fillCard();
  refocus();
  if (free) enterView('esp32');
  refresh();
  if (state.selected) frameFocus();
}
export function setOption(key, value) { takeOver(key); state[key] = value; refresh(); }
const cycleRig = () => { const names = ['cradle', 'foam', 'desk']; setRig(names[(names.indexOf(state.rig) + 1) % 3]); };

// --- Side panel: the part card, the build tour or the parts list, one at a time ---
let touring = null, tourTimer = 0;   // 'view', 'stop' or 'step' while one of the tours runs by itself
let guideStep = -1;   // the open step of the build tour, or -1 when it is closed
let steps = [];       // the steps of the chosen build
let before = null;    // the rig, paths and board from before the tour
let leaving = false;  // true while a step still shows what it takes away
let opener = null;    // where keyboard focus returns when a panel closes
const sideOpen = () => ['card', 'guide', 'parts', 'turn'].some((id) => !$(id).hidden);
function toggleTools(open) {
  $('tools').classList.toggle('open', open);
  $('tools-toggle').setAttribute('aria-expanded', String(open));
}
function showSide(name) {
  if (name) hidePanels(false);   // a card or the tour is asked for
  if (name) closeFlyout();   // the tools move aside for a side panel
  ['card', 'guide', 'parts', 'turn'].forEach((id) => { $(id).hidden = id !== name; });
  document.body.classList.toggle('side-open', Boolean(name));
  document.body.classList.toggle('in-tour', name === 'guide');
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
  // A part of another build brings the first build that has it, for the paths have no switches of their own.
  const letters = net ? pathKey(net) : pathsOf(part) || pathsOf(root);
  const has = (b) => (!setups?.length || setups.includes(b.audio)) && (!letters || [...letters].some((path) => b.paths.includes(path)));
  const now = { audio: state.audio, paths: Object.keys(state.paths).filter((path) => state.paths[path]) }, fits = Object.values(rig.builds).map((b, i) => [b, i]).filter(([b]) => has(b));
  // With the same box if there is one, and never the build that is advised against while another will do.
  fits.sort(([a, i], [b, j]) => (b.audio === state.audio) - (a.audio === state.audio) || Boolean(a.not_recommended) - Boolean(b.not_recommended) || i - j);
  const build = Object.keys(rig.builds)[fits[0]?.[1]];
  if (!has(now) && build) { applyBuild(build); applyLayout(); }
  if (!onBoard(part)) { state.espBoard = DEFAULTS.espBoard; applyLayout(); }
  if (BUILD_OF[part]) { state.hubBuild = BUILD_OF[part]; applyLayout(); }
  if (RIG_OF[root] && RIG_OF[root] !== state.rig) changeRig(RIG_OF[root] === 'bench' ? 'foam' : RIG_OF[root]);
  if (partAvailable(id)) return;
  const paths = net ? [pathKey(net)] : [...pathsOf(root)].slice(0, 1);
  if (net && pathKey(net) === 'S') paths.unshift('P');
  paths.forEach((path) => setPathState(path, true));
}
function refocus() {
  const inPrints = state.printFocus && !state.printColours && state.shellOpacity > 0;   // with a colour each they are told apart anyway
  const ids = state.selected ? [state.selected] : guideStep >= 0 ? netsOfStep(steps[guideStep]) : inPrints ? [state.printFocus] : state.spotlight;
  state.focus = ids && (ids === 'wires' ? focusOnWires() : focusOn(ids));
  // The tour fades nothing: only the parts fitted so far are in the scene. The wires of the step glow.
  if (guideStep >= 0 && !state.selected) Object.keys(COMPONENT_DB).filter((id) => !OVERLAYS.includes(id)).forEach((id) => state.focus.parts.add(id));
}

const focusBox = new THREE.Box3(), meshBox = new THREE.Box3();
function frameFocus() {
  if (!state.selected) { frameStep(); return; }
  updateWiring();
  const ids = familyOf(state.selected);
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
  endTour(); dropScene();
  endViewing(false);
  if (state.act || state.compare) leaveVibration(false);
  if (!sideOpen()) rememberPose();
  if (!partAvailable(id)) bringIn(id);   // chosen from the list: bring it into the scene first
  if (state.shellOpacity === 0 && inShell(id)) { takeOver('shellOpacity'); state.shellOpacity = 1; }
  if (state.phoneOnly && !withPhone(partOfSelection(id))) state.phoneOnly = false;   // or the part would not show
  if (sensorsHidden() && SENSOR_PARTS.includes(partOfSelection(id))) { takeOver('showSensors'); state.showSensors = true; }
  state.selected = id;
  state.spotlight = null; state.printFocus = null;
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
  [['details-drawing', drawingFor], ['details-circuit', circuitFor]].forEach(([button, find]) => {
    const drawing = find(partOfSelection(id));
    $(button).hidden = !drawing;
    $(button).dataset.drawing = drawing ?? '';
  });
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
// Leaves the part, back to the tour if one is running.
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
// --- The build tour: one action at a time, on the cradle, for the chosen build ---
const tourKey = () => buildNow() ?? 'custom';
const WHOLE_RIG = [0.22, 0.85, 0.8];
// The wires that a step brings in, as net IDs: they glow for as long as it is shown.
const netsOfStep = (step) => (step.nets ?? [...new Set(step.adds.flat().filter((key) => key.startsWith('wire:')).map((key) => wires.find((w) => key === `wire:${w.from}>${w.to}`)?.net.name))]).filter(Boolean).map((name) => `net:${name}`);
function frameStep(seconds = 0.7) {
  updateWiring();   // a wire that has just come in has no shape until then
  const { parts, from = WHOLE_RIG, wires: withWires } = steps[guideStep].look ?? {}, tubes = withWires ? steps[guideStep].adds.flat().flatMap((key) => thingsOf(key).tubes) : [];
  lookAtParts(parts ? (id) => parts.includes(id) : ofTheRig, point3(...from), { seconds, room: 1.1, least: 20, tubes });
}
// What a step takes away goes when its scene is over.
function finishStep() {
  if (!leaving) return;
  leaving = false;
  setScene(guideStep);
  applyVisualState();
}
function setScene(index, beforeIt = false) {
  const board = hubAt(steps, beforeIt ? Math.max(0, index - 1) : index), aside = Boolean(steps[index].aside);
  state.missing = missingAt(steps, index, beforeIt);
  if (board === state.hubBuild && aside === state.aside) return;
  Object.assign(state, { hubBuild: board, aside });
  applyLayout();
}
export function showStep(index, { play = true, seconds } = {}) {
  finishStep(); clearTimeout(tourTimer);
  endViewing(false);
  if (!sideOpen()) rememberPose();
  if (guideStep < 0) {
    endTour(); leavePhone(false); leaveVibration(false); giveBack();
    Object.assign(state, { phoneOnly: false, phoneOut: false, printFocus: null });
    before = { rig: state.rig, paths: { ...state.paths }, hubBuild: state.hubBuild, printColours: state.printColours };
  }
  steps = stepsOf(state); guideStep = THREE.MathUtils.clamp(index, 0, steps.length - 1);
  const step = steps[guideStep], say = (value) => textOf(value, state), scene = play && canPlay() ? sceneOfStep(step) : null;
  dropScene();
  if (state.rig !== 'cradle') changeRig('cradle');
  leaving = Boolean(step.takes.length && !step.adds.length);   // what goes is framed as well
  setScene(guideStep, leaving);
  Object.assign(state, { selected: null, isolate: false, step: step.id, stepParts: namesOfStep(step), printColours: Boolean(step.colours), explodeTarget: 0, lowering: step.lower && !reducedMotion() ? 1 : 0 });
  // The tour builds the whole rig, so nothing stays switched off.
  ['A', 'P', 'S', state.paths.C ? 'C' : 'B'].forEach((path) => setPathState(path, true));
  tourPlace.put(tourKey(), step.id);
  document.body.classList.toggle('demo', Boolean(step.demo));   // the simulated traces belong to the step then
  $('guide-count').textContent = `${guideStep + 1}/${steps.length}`;
  $('guide-count').setAttribute('aria-label', `Step ${guideStep + 1} of ${steps.length}`);
  $('guide-chapter').textContent = CHAPTERS[step.chapter];
  $('guide-title').textContent = step.title;
  $('guide-text').textContent = say(step.text);
  $('guide-tool').textContent = step.tool ? `Tool: ${step.tool}` : '';
  $('guide-mine').hidden = !step.mine; $('guide-mine').textContent = step.mine === 'buy' ? 'Shopping list' : 'Enter sizes'; $('guide-mine').dataset.mineTab = step.mine ?? '';
  $('guide-check').textContent = say(step.check) ?? 'It is in, and it matches the drawing';
  $('guide-drawing').disabled = !step.drawing;   // it keeps its place, so that nothing beside it moves
  $('guide-drawing').dataset.tip = step.drawing ? 'The drawing for this step' : 'This step has no drawing';
  $('guide-drawing').dataset.drawing = step.drawing ?? '';
  $('guide-done').checked = stepsDone.has(`${tourKey()}/${step.id}`);
  $('guide-back').disabled = guideStep === 0;
  $('guide-next').textContent = guideStep === steps.length - 1 ? 'Finish' : 'Next';
  refocus();
  showSide('guide');
  applyVisualState();
  frameStep(seconds);
  if (scene) startScene(`step:${step.id}`, scene); else { finishStep(); if (step.demo) triggerPulse(step.demo); }
  refresh();
}
// The parts that a step is about, for their names in the scene.
function namesOfStep({ adds, moves, takes }) {
  const keys = [...adds.flat(), ...(moves ?? []), ...takes], ids = keys.filter((key) => !key.includes(':')), pieces = keys.filter(isPiece).map((key) => key.split(':')[0]);
  const named = [...new Set([...ids, ...pieces])].filter((id) => COMPONENT_DB[id] && !['laptop', 'module_foam'].includes(id));
  return named.length > 5 ? named.slice(0, 5) : named;
}
// Another build has steps of its own: the tour goes on at the same step, or at the start of its chapter.
function goOnWithBuild() {
  const { id, chapter } = steps[guideStep];
  before.paths = { ...state.paths };
  steps = stepsOf(state);
  const same = steps.findIndex((step) => step.id === id), first = steps.findIndex((step) => step.chapter === chapter);
  showStep(same >= 0 ? same : first, { play: false });
}
// Opens the tour where it was left, or at the step that a link names.
export function openTour(id = tourPlace.get(tourKey()), options) {
  const at = stepsOf(state).findIndex((step) => step.id === id);
  showStep(Math.max(0, at), options);
}
// Brings back every part, and the rig, paths and board from before the tour.
function endGuide() {
  if (guideStep < 0) return;
  if (touring === 'step') endTour();
  dropScene();
  guideStep = -1; leaving = false;
  Object.assign(state, { missing: null, lowering: 0, step: null, stepParts: null, aside: false, paths: before.paths, hubBuild: before.hubBuild, printColours: before.printColours });
  if (state.rig !== before.rig) changeRig(before.rig); else applyLayout();
}
$('guide-done').addEventListener('change', (e) => { stepsDone.put(`${tourKey()}/${steps[guideStep].id}`, e.target.checked); refresh(); });
onRail.step = (index) => { endTour(); showStep(index); };
onRail.redraw = () => refresh();
$('guide-back').addEventListener('click', () => { endTour(); showStep(guideStep - 1); });
$('guide-next').addEventListener('click', () => { endTour(); if (guideStep < steps.length - 1) showStep(guideStep + 1); else closeSide(); });

function closeSide() {
  if (state.selected) closeCard();
  else { endGuide(); refocus(); showSide(null); }
  if (guideStep >= 0) frameStep();
  else {
    returnToPose();
    state.spotlight = SPOTLIGHTS[state.view] ?? null; refocus();
    if (state.stop || VIEW_SETS[state.view]?.phoneOnly) state.phoneOnly = true;   // a part of the rig may have asked for the rest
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
  const words = $('parts-find').value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const rows = GROUPS.flatMap((title) => {
    const heading = document.createElement('h3'), list = document.createElement('ul');
    heading.textContent = title;
    ids.forEach((id, i) => {
      if (groupOf(id) !== title || !words.every((word) => `${title} ${names[i]} ${id} ${cardFor(id).facts.join(' ')}`.toLowerCase().includes(word))) return;
      const button = document.createElement('button');
      button.textContent = names.indexOf(names[i]) === i ? names[i] : `${names[i]} (${suffix(id)})`;
      button.dataset.part = id;
      button.addEventListener('click', () => { select(id); $('card-close').focus(); });
      const li = document.createElement('li'); li.append(button); list.append(li);
    });
    return words.length && !list.children.length ? [] : [heading, list];
  });
  if (!rows.length) { const none = document.createElement('p'); none.className = 'none'; none.textContent = 'Nothing found'; rows.push(none); }
  $('parts-list').replaceChildren(...rows);
}
fillParts();
$('parts-find').addEventListener('input', fillParts);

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
  if (state.compare) return null;   // copies on a stage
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
  opener = null; endStart();
  select(hit.id);
});
// The visitor takes the camera: a scene stops there, and the parts go to their places.
onUserMove.callback = () => { haltScene(); endTour(); finishStep(); all('[data-view]').forEach((b) => press(b, false)); drawBar(); writeUrl(); };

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
  menu.style.setProperty('--from-top', `${strip ? Math.max(8, Math.min(at.height ? at.top : 52, window.innerHeight - menu.offsetHeight - 8)) : at.bottom + 6}px`);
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
// Closes the card, the tour or the list, without moving the camera.
const closeAll = () => { leavePart(); refresh(); };
const leavePart = () => { state.selected = null; state.isolate = false; state.spotlight = null; endGuide(); refocus(); showSide(null); };
// Goes to a view with the settings that belong to it. Those of the view before it are given back.
function enterView(name, { seconds, play = false, keep = false } = {}) {
  endViewing(false); dropScene(); giveBack(); closeStage();
  state.act = null; beforeAct = null;
  if (!keep) Object.assign(state, { phoneOnly: false, phoneOut: false });   // a link may ask for one of them
  Object.assign(state, { stop: null, printFocus: null, spotlight: SPOTLIGHTS[name] ?? null });
  beforePhone = null;
  lend(VIEW_SETS[name]);
  refocus();
  applyVisualState();   // a view that frames parts has to know which of them show
  const scene = play && canPlay() ? SCENES[name] : null;
  goToView(name, scene?.seconds ?? seconds, scene && pathOf(scene));
  if (scene) startScene(`view:${name}`, scene);
}
let lastView = 'overview';   // from where the button goes on, also after the visitor has turned the camera
export function showView(name, { seconds, play = true, keep = false } = {}) {
  leavePart();
  enterView(name, { seconds, play, keep });
  if (VIEW_LABELS[name]) lastView = name;
  refresh();
}
function cycleView(step) {
  const names = viewsHere();
  showView(names[(names.indexOf(lastView) + step + names.length) % names.length]);
}
// --- The bar at the top left: what the scene shows, the ones beside it, its animation, and the way back to the whole rig ---
const debugging = new URLSearchParams(window.location.search);
const canPlay = () => !reducedMotion() && (debugging.get('debug') !== '1' || debugging.get('scenes') === '1');   // most checks look at where things end up
const stageKey = () => (state.viewing || state.turning || state.selected ? null : guideStep >= 0 ? `step:${steps[guideStep].id}` : state.stop ? `stop:${state.stop}` : state.act ? `act:${state.act}` : state.view ? `view:${state.view}` : null);
// A step of the tour hides whatever comes later, and closing it brings everything back, so that is not counted here.
const somethingHidden = () => Boolean(state.viewing || state.turning || state.phoneOnly || state.phoneOut || state.isolate || state.compare || state.sectionCut || state.printFocus || state.shellOpacity === 0);
function endTour() { clearTimeout(tourTimer); touring = null; }
function onStage() {
  if (!$('panel-prints').hidden || state.viewing) {
    const { keys } = printsHere();
    return { name: rig.prints[printAt].name, count: `${keys.indexOf(printAt) + 1}/${keys.length}`, step: stepPrint };
  }
  if (state.turning) return { name: COMPONENT_DB[state.turning].label, count: 'Turning' };
  if (state.stop) return { name: STOPS[state.stop].name, count: `${STOP_NAMES.indexOf(state.stop) + 1}/${STOP_NAMES.length}`, step: stepStop, scene: true };
  if (state.compare) return { name: 'Three rigs', count: 'Compared', step: stepAct };
  if (state.act) return { name: ACTS[state.act].name, count: `${ACT_NAMES.indexOf(state.act) + 1}/${ACT_NAMES.length}`, step: stepAct, scene: true };
  const names = viewsHere(), at = names.indexOf(state.view);
  if (state.selected) return { name: cardFor(state.selected).name, count: state.isolate ? 'Alone' : 'Part', step: cycleView };
  if (guideStep >= 0) return { name: 'Build tour', count: `${guideStep + 1}/${steps.length}`, step: (by) => { if (steps[guideStep + by]) showStep(guideStep + by); }, scene: true };
  if (at >= 0) return { name: VIEW_LABELS[state.view], count: `${at + 1}/${names.length}`, step: cycleView, scene: true };
  if (state.view) return { name: OTHER_LABELS[state.view], count: 'Fixed view', step: cycleView };
  return { name: state.phoneOnly ? 'Phone alone' : state.phoneOut ? 'Phone lifted' : 'Own view', count: state.phoneOnly || state.phoneOut ? 'Phone tool' : 'Set by hand', step: cycleView };
}
function drawBar() {
  const { name, count, step, scene } = onStage(), still = canPlay() ? '' : 'Your computer asks for less motion';
  $('view-name').textContent = name; $('view-count').textContent = count;
  ['view-back', 'view-next'].forEach((id) => setOff($(id), step ? '' : 'Finish rotating first'));
  $('view-play').classList.toggle('on', Boolean(playing()));
  $('view-play').setAttribute('aria-label', playing() ? 'Stop' : 'Play');
  setOff($('view-play'), scene ? still : 'Choose a view first'); setOff($('view-tour'), still);
  press($('view-tour'), Boolean(touring)); press($('guide-play'), touring === 'step');
  $('view-tour').innerHTML = touring ? 'Stop' : `Play<span class="views">${state.stop || state.act || state.compare ? 'all' : 'views'}</span>`;
  $('guide-play').textContent = touring === 'step' ? 'Stop' : 'Play all';
  ['guide-replay', 'guide-play'].forEach((id) => setOff($(id), still));
  $('show-rig').hidden = !somethingHidden();
}
onScene.say = (text) => hint(text, 2.2);
onScene.end = (key) => {
  finishStep(); drawBar();
  if (!touring) return;
  tourTimer = setTimeout(() => {   // a moment to look at each, then on to the next. After the last one it rests
    const names = touring === 'stop' ? STOP_NAMES : touring === 'act' ? ACT_NAMES : touring === 'step' ? steps.map((step) => step.id) : viewsHere(), at = names.indexOf(key.split(':')[1]) + 1;
    if (stageKey() !== key || !names[at]) { endTour(); drawBar(); return; }
    if (touring === 'stop') showStop(names[at]); else if (touring === 'act') showAct(names[at]); else if (touring === 'step') { showStep(at); touring = 'step'; drawBar(); } else showView(names[at]);
  }, touring === 'step' ? 1600 : 1100);
};
onPress('#view-back', () => { endTour(); onStage().step(-1); });
onPress('#view-next', () => { endTour(); onStage().step(1); });
onPress('#view-play', () => {
  if (playing()) { endTour(); haltScene(); endScene(); finishStep(); drawBar(); } else if (guideStep >= 0) showStep(guideStep); else if (state.stop) showStop(state.stop); else if (state.act) showAct(state.act); else showView(state.view);
});
onPress('#view-tour', playOn);
function playOn() {
  if (touring) { endTour(); haltScene(); endScene(); finishStep(); drawBar(); return; }
  const kind = guideStep >= 0 ? 'step' : state.stop ? 'stop' : state.act || state.compare ? 'act' : 'view';
  if (kind === 'step') showStep(guideStep); else if (kind === 'stop') showStop(STOP_NAMES[0]); else if (kind === 'act') showAct(ACT_NAMES[0]); else showView(viewsHere()[0]);
  touring = kind; drawBar();
}
// Back to a place from before, with what belongs to its view.
function comeBack(place) {
  if (!place || place.rig !== state.rig) { enterView('overview'); return; }
  lend(place.view ? VIEW_SETS[place.view] : {});
  if (place.view) { state.spotlight = SPOTLIGHTS[place.view] ?? null; refocus(); applyVisualState(); }
  flyBack(place);
}
// Whatever is hidden, cut or turned comes back, wherever the visitor got to.
function showRig() {
  const place = beforePrint ?? beforePhone ?? beforeAct ?? beforeCut, sets = VIEW_SETS[place?.view] ?? {};
  leavePart(); endTour(); dropScene(); endViewing(false); giveBack(); leaveVibration(false);
  Object.assign(state, { stop: null, phoneOnly: false, phoneOut: false, sectionCut: false, printFocus: null, spotlight: null });
  if (state.shellOpacity === 0) state.shellOpacity = 1;
  beforePrint = beforePhone = beforeCut = null;
  showPanel(null); refocus();
  comeBack(sets.phoneOnly || sets.sectionCut ? null : place);
  refresh();
}
onPress('#show-rig', showRig);
onPress('[data-rig]', (b) => setRig(b.dataset.rig));
onPress('[data-view]', (b) => {
  if (narrow.matches) { closeFlyout(); toggleTools(false); $('tools-toggle').focus(); }   // the tools make way for the view
  showView(b.dataset.view);
});
const freeForFly = () => closeMenus();
flyout($('tool-views'), $('fly-views'), freeForFly);
// What a button switches on comes into sight. The camera stays where it is when something is switched off, when a card or the
// guide holds it, and when the visitor looks at one print, at a cut or straight at the phone.
const cameraFree = () => !sideOpen() && !state.viewing && !state.printFocus && !state.phoneOnly && !state.sectionCut;
const FROM_ABOVE = new THREE.Vector3(-0.2, 0.85, 0.65);
const PHONE_FROM = () => VIEWS[state.rig === 'cradle' ? 'cradle' : 'bench'].phone.from;
const showPhone = (room = 1.1) => lookAtParts((id) => id === 'phone', PHONE_FROM(), { room });
// Straight at the rear glass, with the phone's top edge up.
function faceRear() {
  const { points, from } = atRest(() => placeOfStop('rear'));
  lookAtPoints(points, from, 0.6);
}
const SHOWS = {
  xrayMode: () => showPhone(), showKeepOuts: () => showPhone(), showSizes: () => showPhone(1.25),
  showArrows: () => { if (phoneMode() === 'rig') showView('sensors', { play: false }); },
  showTaptic: () => lookAtParts((id) => id === 'taptic', PHONE_FROM(), { least: 45 }),
  // In the cradle the magnets face down into the shell, so the phone is shown on its own from behind for as long as they are on.
  showMagsafe: () => { if (state.rig === 'cradle') { lend({ phoneOnly: true }); refresh(); faceRear(); } else showPhone(); },
  printColours: () => lookAtParts(ofTheRig, FROM_ABOVE), slowMotion: () => showPhone(), motionMap: () => showPhone(), motorOpen: () => lookAtParts((id) => id === 'taptic', PHONE_FROM(), { least: 45 })
};
function toggle(key) {
  const free = cameraFree();
  setOption(key, !state[key]);
  if (key === 'showMagsafe' && !state[key] && Object.hasOwn(state.lent, 'phoneOnly')) { giveBack(); refresh(); }
  if (state[key] && free && SHOWS[key]) { SHOWS[key](); refresh(); }
}
onPress('[data-build]', (b) => setBuild(b.dataset.build));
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
const PANELS = { 'panel-phone': 'tool-phone', 'panel-vibration': 'tool-vibration', 'panel-prints': 'tool-prints', 'panel-section': 'tool-section' };
const roomy = window.matchMedia('(min-width: 1180px)');   // room for a side panel as well
const openPanel = () => Object.keys(PANELS).find((id) => !$(id).hidden) ?? null;
function showPanel(name) {
  if (name && name !== 'panel-prints') leavePrints(false);
  if (name && name !== 'panel-phone') leavePhone(false);
  if (name && name !== 'panel-vibration') leaveVibration(false);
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
  if (name === 'panel-prints') leavePrints();
  if (name === 'panel-phone') leavePhone();
  if (name === 'panel-vibration') leaveVibration();
  refresh();
  if (inside) ($(PANELS[name]).offsetParent ? $(PANELS[name]) : $('tools-toggle')).focus({ preventScroll: true });
}
all('[data-close-panel]').forEach((b) => b.addEventListener('click', closePanel));

const togglePanel = (name) => { if ($(name).hidden) { showPanel(name); refresh(); } else closePanel(); };

const point3 = (...at) => new THREE.Vector3(...at);
// --- The phone ---
const PHONE_OPTIONS = ['xrayMode', 'showTaptic', 'showMagsafe', 'showKeepOuts', 'showSizes', 'phoneOnly', 'phoneOut', 'showSensors'];
onPress('#tool-phone', () => togglePanel('panel-phone'));
// It lies in the rig, or is shown alone, where the tour goes from place to place, or is lifted out. Always one of the three.
let stopAt = STOP_NAMES[0], beforePhone = null;   // the place that the panel is about, and where the camera was before
const phoneMode = () => (state.stop || state.phoneOnly ? 'alone' : state.phoneOut ? 'lifted' : 'rig');
const ownPhoneMode = () => Boolean(state.stop || state.phoneOut || (state.phoneOnly && !Object.hasOwn(state.lent, 'phoneOnly')));   // not one that a view brought
export function showStop(name, { play = true, seconds } = {}) {
  if (!ownPhoneMode()) beforePhone = here();
  if (state.selected || guideStep >= 0 || state.spotlight) leavePart();
  if (state.measuring) setMeasuring(false);
  leavePrints(false); leaveVibration(false); dropScene(); giveBack();
  Object.assign(state, { phoneOnly: false, phoneOut: false });
  lend({ phoneOnly: true, ...STOPS[name].show });
  Object.assign(state, { stop: name, view: null });
  stopAt = name;
  applyVisualState();
  const { points, from } = atRest(() => placeOfStop(name)), scene = play && canPlay() ? stopScene(STOPS[name].lean, STOPS[name].fx) : null;
  lookAtPoints(points, from, scene?.seconds ?? seconds ?? 0.7, scene && pathOf(scene));
  if (scene) startScene(`stop:${name}`, scene);
  refresh();
}
const stepStop = (step) => showStop(STOP_NAMES[(STOP_NAMES.indexOf(stopAt) + step + STOP_NAMES.length) % STOP_NAMES.length]);
function liftPhone() {
  if (phoneMode() === 'rig') beforePhone = here();
  if (state.selected || guideStep >= 0 || state.spotlight) leavePart();
  leaveVibration(false); dropScene(); giveBack();
  Object.assign(state, { stop: null, phoneOnly: false, phoneOut: true });
  applyVisualState();
  lookAtParts((id) => ['phone', 'cradle_shell', 'foam', 'mems', 'piezo'].includes(id), new THREE.Vector3(0.55, 0.5, 0.75), { room: 1.05 });
  refresh();
}
// Back where it lies, and the camera back where it was.
function leavePhone(returns = true) {
  if (!ownPhoneMode()) { beforePhone = null; return; }
  const place = beforePhone;
  endTour(); dropScene(); giveBack();
  Object.assign(state, { stop: null, phoneOnly: false, phoneOut: false });
  beforePhone = null;
  if (returns) comeBack(place);
}
onPress('[data-phone-mode]', (b) => {
  const mode = b.dataset.phoneMode;
  if (mode === 'alone') showStop(stopAt); else if (mode === 'lifted') liftPhone();
  else if (ownPhoneMode()) { leavePhone(); refresh(); } else if (state.phoneOnly) showView('overview', { play: false });
});
onPress('#stop-back', () => { endTour(); stepStop(phoneMode() === 'rig' ? 0 : -1); });
onPress('#stop-next', () => { endTour(); stepStop(phoneMode() === 'rig' ? 0 : 1); });   // the first press shows the place that is named
onPress('#stop-drawing', () => openDiagram(STOPS[stopAt].drawing));
let listedStop = null;
function showStopInfo() {
  const { name, line, rows, rules = [] } = STOPS[stopAt], mode = phoneMode();
  all('[data-phone-mode]').forEach((b) => press(b, b.dataset.phoneMode === mode));
  setOff(document.querySelector('[data-toggle=showSensors]'), mode === 'rig' ? 'They are on it, in the rig' : '');
  setOff(document.querySelector('[data-toggle=showArrows]'), sensorsHidden() ? 'Switch Sensors on first' : '');
  if (listedStop === stopAt) return;
  listedStop = stopAt;
  $('stop-name').textContent = name; $('stop-line').textContent = line;
  $('stop-count').textContent = `${STOP_NAMES.indexOf(stopAt) + 1}/${STOP_NAMES.length}`;
  const put = (tag, text, className = '') => { const el = document.createElement(tag); el.textContent = text; el.className = className; return el; };
  $('stop-rows').replaceChildren(...rows.map(({ what, value, tolerance, sheet }) => {
    const li = document.createElement('li'), about = /read off|assumption/.test(sheet);
    li.append(what, put('b', [value, tolerance.replace('—', '')].filter(Boolean).join('  ')), put('small', /^\d/.test(sheet) ? `Apple's sheet ${sheet}` : sheet, about ? 'about' : ''));
    return li;
  }), ...rules.map(({ rule, applies, means }) => { const li = document.createElement('li'); li.append(put('b', "Apple's rule"), `${rule} (${applies}). `, put('small', means)); return li; }));
  $('stop-rows').scrollTop = 0;
}

// --- The vibration: "See it work", and the three rigs compared ---
let actAt = ACT_NAMES[0], beforeAct = null;   // the place that the panel is about, and where the camera was before
const OF_VIBRATION = ['slowMotion', 'motionMap', 'motorOpen'];
const vibrationOn = () => Boolean(state.act || state.compare || OF_VIBRATION.some((key) => state[key] && !Object.hasOwn(state.lent, key)));
// Everything else makes way for it.
function clearStage() {
  if (!state.act && !state.compare) beforeAct = here();
  if (state.selected || guideStep >= 0 || state.spotlight) leavePart();
  if (state.measuring) setMeasuring(false);
  leavePrints(false); if (ownPhoneMode()) leavePhone(false);
  closeStage(); dropScene(); giveBack();
  if (state.rig === 'desk') changeRig('cradle');   // on the bare desk nothing can be calculated
  Object.assign(state, { act: null, stop: null, view: null, phoneOnly: false, phoneOut: false, printFocus: null });
}
export function showAct(name, { play = true, seconds } = {}) {
  clearStage();
  const { show, view } = ACTS[name], scene = play && canPlay() ? actScene(name) : null, takes = scene?.seconds ?? seconds ?? 0.7, way = scene && pathOf(scene);
  lend(show);
  state.act = actAt = name;
  applyVisualState();
  if (view) { goToView(view, takes, way); state.view = null; } else { const { points, from } = atRest(() => placeOfAct(name)); lookAtPoints(points, from, takes, way); }
  if (scene) startScene(`act:${name}`, scene);
  refresh();
}
const stepAct = (by) => showAct(ACT_NAMES[state.compare ? (by > 0 ? 0 : ACT_NAMES.length - 1) : (ACT_NAMES.indexOf(actAt) + by + ACT_NAMES.length) % ACT_NAMES.length]);
export function showCompare(seconds = 0.7) {
  endTour(); clearStage();
  openStage();
  const wide = APART + rig.cradle.bay_outside_mm[1] / 2 + 12, points = [-wide, wide].flatMap((x) => [[0, -122], [0, 156], [30, 0]].map(([y, z]) => point3(x, y, z).multiplyScalar(MM)));
  lookAtPoints(points, point3(0, 1, 0.62), seconds);
  refresh();
}
function leaveVibration(returns = true) {
  const place = beforeAct, held = state.act || state.compare;
  closeStage(); beforeAct = null;
  if (state.act) { endTour(); dropScene(); giveBack(); state.act = null; }
  OF_VIBRATION.forEach((key) => { if (!Object.hasOwn(state.lent, key)) state[key] = false; });
  if (returns && held) comeBack(place);
}
function showActInfo() {
  const { name, line, facts } = ACTS[actAt], three = state.compare;
  press(document.querySelector('[data-vib=one]'), Boolean(state.act)); press(document.querySelector('[data-vib=three]'), three);
  $('act-name').textContent = three ? 'Three rigs' : name;
  $('act-count').textContent = three ? 'The same push' : `${ACT_NAMES.indexOf(actAt) + 1}/${ACT_NAMES.length}`;
  $('act-line').textContent = three ? 'The cradle and the foam let the phone move alike. The desk does not.' : line;
  const list = three ? Object.values(KINDS).map((kind) => `${kind.name}: ${kind.line.replace('of the push ', '').toLowerCase()}`) : facts();
  $('act-facts').replaceChildren(...list.map((fact) => { const li = document.createElement('li'); li.textContent = fact; return li; }));
  $('map-legend').hidden = !state.motionMap;
  OF_VIBRATION.forEach((key) => setOff(document.querySelector(`[data-toggle=${key}]`), three ? 'One phone only' : ''));
}
$('map-legend').querySelector('.bar').style.background = legendColours;
$('map-one').style.left = `${100 / MOST}%`; $('map-most').textContent = `${MOST.toFixed(1)}×`;
$('act-scale').textContent = `Shown about ${FACTS.larger}× larger and ${FACTS.slower}× slower. Calculated, not measured.`;
onPress('#tool-vibration', () => { if ($('panel-vibration').hidden) { showPanel('panel-vibration'); showAct(actAt); } else closePanel(); });
onPress('[data-vib]', (b) => { if (b.dataset.vib === 'three') showCompare(); else showAct(actAt); });
onPress('#act-back', () => { endTour(); stepAct(-1); });
onPress('#act-next', () => { endTour(); stepAct(1); });

// --- The prints, one at a time ---
// The same print can be pointed out in the rig, shown alone, or laid on the printer. Always one of the three.
let printAt = 'phone_cradle', beforePrint = null;   // the print that the panel is about, and where the camera was before
const printMode = () => (!state.viewing ? 'rig' : state.onBed ? 'bed' : 'alone');
// Every print, those of this build first.
function printsHere() {
  const mine = printKeys(state);
  return { keys: [...mine, ...Object.keys(rig.prints).filter((key) => !mine.includes(key))], mine: mine.length };
}
const needed = (key) => printKeys(state).includes(key);
const whyNotInRig = (key) => (state.rig !== 'cradle' ? CRADLE_ONLY : needed(key) ? '' : 'Not in this build');
function showPrintInfo() {
  const { keys } = printsHere(), print = rig.prints[printAt], tray = printAt === 'esp32_tray', [long, wide] = tray ? espBoard().tray_mm : rig.cradle.modules_mm[printAt], high = pieceBox(printAt).getSize(point3()).y / MM;
  $('print-name').textContent = print.name;
  $('print-count').textContent = `${keys.indexOf(printAt) + 1}/${keys.length}`;
  $('print-line').textContent = `${needed(printAt) ? '' : 'Not in this build. '}${print.holds}${tray ? ` (${espBoard().name})` : ''}.`;
  $('print-facts').replaceChildren(...[`${[wide, long, high].map(Math.round).join(' × ')} mm`, print.quantity > 1 ? `Print ${print.quantity}` : 'Print one', print.on_bed].map((fact) => { const li = document.createElement('li'); li.textContent = fact; return li; }));
  $('print-measure').textContent = measureFirst(printAt);
  all('[data-print-mode]').forEach((b) => press(b, b.dataset.printMode === printMode()));
  setOff(document.querySelector('[data-print-mode=rig]'), whyNotInRig(printAt));
}
function openPrints() {
  const place = ownPhoneMode() ? beforePhone : here();
  if ($('panel-prints').hidden) showPanel('panel-prints');
  if (state.selected || guideStep >= 0) leavePart();
  if (state.measuring) setMeasuring(false);
  leaveVibration(false);
  beforePrint ??= place;
}
// Shows one print in the middle of the screen, with nothing around it.
export function viewPrint(key, onBed = state.onBed) {
  openPrints(); dropScene(); endTour();
  const first = !state.viewing;
  printAt = key; state.printFocus = null;
  const { radius, height } = showPrint(key, onBed);
  refocus(); refresh();
  // Each one is seen from the side that the last one was turned to.
  const from = first ? point3(0.45, 0.8, 0.95) : camera.position.clone().sub(controls.target);
  lookAtPlace(point3(0, onBed ? 6 : height, 0), from, radius * 1.05, first ? 0 : 0.3);
  refresh();
}
// Points it out where it belongs. The rest of the rig fades.
export function pointOut(key) {
  openPrints(); dropScene(); endTour();
  stopTurning(); state.onBed = false;
  const { part } = rig.prints[key];
  printAt = key; state.printFocus = part;
  if (state.shellOpacity === 0) state.shellOpacity = 1;
  refocus(); refresh();
  lookAtParts((id) => (state.printColours ? ofTheRig(id) : id === part), part === 'cradle_hatch' || part === 'hatch_buttons' ? point3(-0.3, -0.85, 0.5) : FROM_ABOVE, { room: 1.25, least: 45 });
  refresh();
}
// Another print, looked at in the same way. One that this build does not need cannot be pointed out, so it is shown alone.
const pickPrint = (key) => { if (printMode() !== 'rig' || whyNotInRig(key)) viewPrint(key); else pointOut(key); };
function stepPrint(step) {
  const { keys, mine } = printsHere(), round = printMode() === 'rig' ? keys.slice(0, mine) : keys;
  pickPrint(round[(Math.max(0, round.indexOf(printAt)) + step + round.length) % round.length]);
}
// One print is no longer on its own. The panel may stay open; the rig is whole again.
function endViewing(returns = true) {
  if (!state.viewing) return;
  stopTurning();
  state.onBed = false;
  if (returns && beforePrint) comeBack(beforePrint);
  beforePrint = null;
  refresh();
}
// The panel closes: the rig as it was, and the camera where it was.
function leavePrints(returns = true) {
  const place = beforePrint, held = Boolean(state.viewing || state.printFocus);
  stopTurning(); state.onBed = false; state.printFocus = null; beforePrint = null;
  if (!held) return;
  refocus();
  if (returns) comeBack(place);
}
onPress('#tool-prints', () => { if ($('panel-prints').hidden) { if (state.rig !== 'cradle') viewPrint(printAt, false); else pointOut(needed(printAt) ? printAt : 'phone_cradle'); } else closePanel(); });
onRail.print = pickPrint;
onPress('#print-back', () => stepPrint(-1));
onPress('#print-next', () => stepPrint(1));
onPress('[data-print-mode]', (b) => { if (b.dataset.printMode === 'rig') pointOut(printAt); else viewPrint(printAt, b.dataset.printMode === 'bed'); });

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
const CUTS = {
  sensors: () => ({ axis: 'y', at: DEFAULTS.cutAt, look: point3(-6, state.rig === 'cradle' ? 13 : 30, alongPhone(DEFAULTS.cutAt)), radius: 50 }),
  adapter: () => ({ axis: 'x', at: 0, look: point3(0, state.rig === 'cradle' ? 16 : 24, alongPhone(112)), radius: 66 }),
  hatch: () => { const [x, y] = rig.cradle.hatch_button_at_mm[0]; return { axis: 'x', at: ax(x), look: point3(ax(x), 9, y - rig.phone.length_mm / 2 - 3), radius: 24 }; },
  // Off the middle, towards the USB cable: through the socket in use, both rests and the module.
  esp32: () => { const x = espSeat.x - espBoard().sockets.find((s) => s.native).x_mm * 0.55; return { axis: 'x', at: x, look: point3(x, 13, boardSeat(state.espBoard)[2] - 8), radius: 52 }; }
};
function cutThrough(name) {
  const { axis, at, look, radius } = CUTS[name]();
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
  if (state.stop) { showStop(state.stop, { play: false }); return; }
  if (state.act) { showAct(state.act, { play: false }); return; }
  if (state.compare) { showCompare(); return; }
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
  if (part > 0 && free) { lookAtView('exploded'); refresh(); }
}
const explode = () => explodeTo(state.explodeTarget > 0 ? 0 : 1);
onPress('[data-explode]', (b) => explodeTo(Number(b.dataset.explode) / 100));
onPress('#tool-in', () => zoomBy(0.75));
onPress('#tool-out', () => zoomBy(1 / 0.75));
onPress('#tool-fit', fit);
// With a panel open only the camera goes back; otherwise a named view comes back as a whole.
const back = () => {
  if (state.viewing) { endViewing(); return; }
  const wasAt = state.stop;
  if (!goBack((view, stop) => { if (stop) showStop(stop, { play: false }); else if (sideOpen()) goToView(view); else showView(view, { play: false }); })) { hint('Nothing to go back to'); return; }
  if (!state.view && state.stop === wasAt) { if (wasAt) leavePhone(false); else giveBack(); }   // a place in the rig, not a stop of the tour
  refresh();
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
  (document.querySelector('dialog[open]') ?? document.body).append(field);   // an open window holds the focus
  field.focus({ preventScroll: true }); field.select();
  let copied = false;
  try { copied = document.execCommand('copy'); } catch { /* not allowed either */ }
  field.remove();
  focused?.focus?.({ preventScroll: true });
  return copied;
}
const bare = () => document.body.classList.contains('bare');
function hidePanels(on) {
  if (on === bare()) return;
  if (on) { closeFlyout(); closeMenus(); }
  document.body.classList.toggle('bare', on);
  press($('tool-hide'), on);
  $('tool-hide').setAttribute('aria-label', on ? 'Show panels' : 'Hide panels'); $('tool-hide').dataset.tip = on ? 'Show the panels' : 'Hide every panel';
  hint(on ? 'H brings the panels back' : '', 2.5);
  refit();
}
onPress('#tool-hide', () => hidePanels(!bare()));
onPress('#tools-toggle', () => toggleTools(!$('tools').classList.contains('open')));
onPress('#show-only', () => { setOption('isolate', !state.isolate); frameFocus(); });
onAxis.callback = (text) => { hint(text, 2.5); refresh(); };

// The same three buttons are in the bar, and in the menu that replaces it on a small screen.
const openerFor = (b) => (b.closest('.menu') ? $('menu-main-button') : b);
onPress('[data-open=diagrams]', () => { closeMenus(); openDiagram(); });
onPress('[data-open=mine]', () => { closeMenus(); openMine(); });
onPress('#guide-mine', (b) => openMine(b.dataset.mineTab));
Object.assign(onMine, {
  show: (id) => { opener = null; select(id); }, say: (text) => hint(text), copy: copyText, tour: (id) => openTour(id),
  prints: (key) => { if (state.rig !== 'cradle') setRig('cradle'); pointOut(key ?? printKeys(state)[0]); }
});
onPress('#guide-drawing', (b) => openDiagram(b.dataset.drawing));
onPress('#guide-replay', () => { endTour(); showStep(guideStep); });
onPress('#guide-play', playOn);
onPress('#details-drawing, #details-circuit', (b) => { $('details').close(); openDiagram(b.dataset.drawing); });
onPress('[data-open=guide]', (b) => {
  opener = openerFor(b); closeMenus();
  if (guideStep >= 0) { if (state.selected) closeCard(); closeSide(); return; }   // pressed again: it closes
  openTour(); $('guide-next').focus();
});
onPress('[data-open=parts]', (b) => {
  opener = openerFor(b); closeMenus();
  if (!$('parts').hidden) { closeSide(); return; }
  if (!sideOpen()) rememberPose();
  $('parts-find').value = '';
  leavePart(); refresh(); fillParts(); showSide('parts');
  $('parts-find').focus({ preventScroll: true });
});
// --- The start card: what this is and where to begin. By itself on the first visit only ---
const seen = { get: () => { try { return window.localStorage.getItem('amh5.seen'); } catch { return null; } }, put: () => { try { window.localStorage.setItem('amh5.seen', '1'); } catch { /* not allowed: it shows again next time */ } } };
export function showStart(asked = false) {
  if (!asked && seen.get()) return false;
  $('start').hidden = false;
  if (asked) $('start-see').focus({ preventScroll: true });
  return true;
}
const endStart = () => { if ($('start').hidden) return false; $('start').hidden = true; seen.put(); return true; };
onPress('#open-start', () => { closeMenus(); closeAll(); showStart(true); });
onPress('#start-close, #start-look', () => { endStart(); hint('Tap a part', 6); });
onPress('#start-see', () => { endStart(); showPanel('panel-vibration'); showAct(ACT_NAMES[0]); if (canPlay()) { touring = 'act'; drawBar(); } });
onPress('#start-build', () => { endStart(); openTour(); });
onPress('#open-ar', () => { closeMenus(); openAr(); });
onPress('#open-shortcuts', () => { closeMenus(); $('shortcuts').showModal(); });
onPress('#reset', () => { closeMenus(true); reset(); });
$('explode').addEventListener('input', (e) => { clearMeasure(); setOption('explodeTarget', Number(e.target.value) / 100); });
function reset() {
  leavePart();
  clearMeasure();
  endTour(); dropScene(); holdPan(false);
  if (openPanel()) showPanel(null);
  leavePrints(false); leavePhone(false); leaveVibration(false); beforeCut = null;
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
  l: cycleLabels,
  r: reset, '?': () => $('shortcuts').showModal()
};
const ARROWS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
NUMBER_KEYS.forEach((name, i) => { KEYS[i + 1] = () => showView(name); });
window.addEventListener('keydown', (e) => {
  if (e.ctrlKey || e.metaKey || e.altKey || document.querySelector('dialog[open]')) return;
  if (e.key === 'Escape') {
    if (bare()) hidePanels(false);
    else if (!$('start').hidden) endStart();
    else if (document.body.classList.contains('menu-open')) closeMenus(true);
    else if (flyoutOpen()) closeFlyout();
    else if (state.viewing) { if (openPanel()) closePanel(); else showRig(); }
    else if (state.turning) closeTurn();
    else if (state.measuring) setMeasuring(false);
    else if (all('.side').some((el) => !el.hidden)) closeSide();
    else if (openPanel()) closePanel();
    else if (somethingHidden()) showRig();
    return;
  }
  if (e.target.matches?.('input[type=search], input[type=text], input[type=number]')) return;   // letters are letters there
  if ((state.viewing || state.printFocus) && /^Arrow(Left|Right)$/.test(e.key) && !e.target.closest('input')) {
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
    const to = guideStep + (e.key === 'ArrowRight' ? 1 : -1);   // it stops at both ends: only Finish closes the tour
    if (to >= 0 && to < steps.length) { endTour(); showStep(to); }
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
