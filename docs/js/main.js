// Entry point: draws a frame when something changes, and starts the page.
import { phoneLoop } from './outline.js';
import * as THREE from 'three';
import { rig, netlist } from './data.js';
import { MM, toScene, world } from './units.js';
import { DEFAULTS, partShown, reducedMotion, state } from './state.js';
import { camera, controls, framePending, invalidate, renderer, scene, setFrame } from './stage.js';
import { interactables } from './registry.js';
import { pins, pinPosition } from './parts.js';
import { uca, umc, umc202 } from './audio.js';
import * as bench from './bench.js';
import * as cradle from './cradle.js';
import * as phoneParts from './phone.js';
import { adapterRest, applyLayout, cloth, fingerGroup, foam1, placeMovingParts } from './rig.js';
import { arm, leadClamp, printOf } from './prints.js';
import { cableLength, jackets, updateWiring, wires } from './wiring.js';
import { flowing, showSignals } from './flow.js';
import { drawScopes, isActive, isLit, recorder, signalsNow, stepSimulation, triggerPulse } from './scope.js';
import * as signals from './signals.js';
import { applyVisualState, onVisualChange } from './visual.js';
import { freeArea, goToView, goToWords, introMove, resizeCamera, startHistory, stepCamera } from './camera.js';
import { updateLabels } from './labels.js';
import { drawOrb, lookAlong } from './orb.js';
import { drawMeasure, measured } from './measure.js';
import { stepTurn, turning } from './turn.js';
import * as section from './cut.js';
import { drawPicture } from './picture.js';
import { drawScene, joined } from './skins.js';
import { slow, watchPace } from './shade.js';
import { stepScene } from './scenes.js';
import { fadeStopSizes } from './phone-tour.js';
import { takeFromLink } from './my-build.js';
import { openAr } from './ar.js';
import * as vibration from './vibration.js';
import { vibrating } from './vibration.js';
import { comparing, moveStage } from './compare.js';
import { readUrl, writeUrl } from './url.js';
import './tips.js';
import './pan.js';
import { checkClearance, hint, openTour, showAct, showCompare, pointOut, refresh, select, setPath, setRig, showClearance, showStart, showStop, showView, viewPrint } from './ui.js';

let last = 0, frames = 0;
let running = false;   // the last frame asked for this one, so the time between them counts
let redrawCut = true;  // the filled faces of the section are out of date
onVisualChange.callback = () => { redrawCut = true; };
let restless = true;   // the clearance figure is refreshed once things come to rest

function frame(now) {
  // After a rest there is no meaningful time since the last frame. The cap covers a hidden tab.
  const dt = running ? THREE.MathUtils.clamp((now - last) / 1000, 0.001, 0.25) : 1 / 60;
  last = now; frames++;
  watchPace(dt, running);

  const acting = stepScene(dt), cameraMoving = stepCamera(dt);
  controls.update();   // asks for another frame itself while it is still gliding
  if (state.below !== camera.position.y < 0) { state.below = !state.below; applyVisualState(); }

  const exploding = state.explodeCurrent !== state.explodeTarget;
  if (exploding) {
    state.explodeCurrent += (state.explodeTarget - state.explodeCurrent) * (reducedMotion() ? 1 : Math.min(1, dt * 8));
    if (Math.abs(state.explodeTarget - state.explodeCurrent) < 5e-4) state.explodeCurrent = state.explodeTarget;
  }
  const lowering = state.lowering > 0;
  if (lowering) state.lowering = Math.max(0, state.lowering - dt / 1.6);
  const lifting = state.outCurrent !== Number(state.phoneOut);
  if (lifting) {
    const step = reducedMotion() ? 1 : dt / 0.8;
    state.outCurrent = state.phoneOut ? Math.min(1, state.outCurrent + step) : Math.max(0, state.outCurrent - step);
  }
  const playing = isActive() || isLit() || (vibrating() && !reducedMotion()), shake = stepSimulation(dt);
  placeMovingParts(shake);
  moveStage(shake.swinging ?? 0);
  if (acting) { section.placeCut(); fadeStopSizes(); }
  const wiresMoved = updateWiring();
  if (redrawCut || wiresMoved || exploding || lowering || lifting || playing || acting) { redrawCut = false; section.drawCut(); }
  if (wiresMoved) restless = true;
  else if (restless && !playing && !exploding && !lowering && !lifting && !acting) { restless = false; showClearance(); }
  showSignals(dt, state.fx.signals ?? signalsNow());
  const gliding = stepTurn(dt);
  drawScopes();
  drawMeasure(freeArea());
  drawScene();
  drawOrb();
  updateLabels();
  if (playing || exploding || lowering || lifting || restless || gliding || acting) invalidate(); else if (cameraMoving) invalidate(false);
  running = framePending();
  if (!running) writeUrl();   // at rest: the address follows the camera
}

// Internals for the browser checks in tests/e2e; exposed only with ?debug=1.
const query = new URLSearchParams(window.location.search);
if (query.get('debug') === '1') {
  if (query.get('shade') !== '1') DEFAULTS.softShade = state.softShade = false;   // the checks of places and sizes run faster without it
  window.__AMH5__ = {
    THREE, MM, toScene, cableLength, jackets, vibration, comparing, joined, drawScene, slow, flowing, turning, printOf, rig, netlist, scene, world, camera, controls, interactables, wires, pins, pinPosition, state,
    adapterRest, arm, leadClamp, foam1, cloth, fingerGroup, recorder, signals, triggerPulse, boxes: { umc202hd: umc202, umc404hd: umc, uca222: uca }, checkClearance, setRig, setPath, select, invalidate, freeArea, lookAlong, measured, section, drawPicture, bench, cradle, phoneLoop, ...phoneParts,
    renderer, get idle() { return !framePending(); },
    get explode() { return state.explodeCurrent; }, get frames() { return frames; }
  };
}

try {
  const restored = readUrl();
  applyLayout();
  setFrame(frame);
  resizeCamera();
  refresh();
  const { viewing: print, onBed, stop, act, compare, step, printFocus } = state;
  Object.assign(state, { viewing: null, stop: null, act: null, compare: false, step: null, printFocus: null });
  if (state.selected) { goToView('overview', 0); stepCamera(0); select(state.selected); }
  else if (step) { goToView('overview', 0); stepCamera(0); openTour(step, { play: false, seconds: 0 }); }
  else if (act || compare) { goToView('overview', 0); stepCamera(0); if (act) showAct(act, { play: false, seconds: 0 }); else showCompare(0); }
  else if (stop) { goToView('overview', 0); stepCamera(0); showStop(stop, { play: false, seconds: 0 }); }
  else if (restored || query.get('debug') === '1') showView(state.view, { play: false, seconds: 0, keep: true });
  else { introMove(); if (!showStart()) hint('Tap a part', 8); }
  if (query.get('cam')) goToWords(query.get('cam'));
  startHistory();
  if (print && printFocus && state.rig === 'cradle' && partShown(printFocus)) pointOut(print); else if (print) viewPrint(print, onBed);
  document.getElementById('boot').style.display = 'none';
  takeFromLink();
  if (query.get('ar') === '1') openAr();   // the QR code leads here
  window.dispatchEvent(new Event('amh5:ready'));   // boot is over: stop treating errors as fatal
} catch (err) {
  window.showBootError('Scene init failed: ' + err.message);
  throw err;
}
