// Entry point: render loop and boot.
import * as THREE from 'three';
import { rig, netlist } from './data.js';
import { MM, toScene, world } from './units.js';
import { state } from './state.js';
import { camera, controls, renderer, scene } from './stage.js';
import { interactables } from './registry.js';
import { pins, pinPosition } from './parts.js';
import * as bench from './bench.js';
import * as cradle from './cradle.js';
import * as phoneParts from './phone.js';
import { cloth, fingerGroup, foam1, placeMovingParts } from './rig.js';
import { movePulses, updateWiring, wires } from './wiring.js';
import { drawScopes, isActive, recorder, stepSimulation, triggerPulse } from './scope.js';
import * as signals from './signals.js';
import { checkClearance, selectComponent, setPathFilter, setRig, showClearance, updateCallouts } from './ui.js';

const clock = new THREE.Clock();
let restless = true;   // the clearance figure is refreshed once things come to rest

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  if (state.camAnim) {
    const cam = state.camAnim;
    cam.t = Math.min(1, cam.t + dt * 2.4);
    const ease = 1 - Math.pow(1 - cam.t, 3);
    camera.position.lerpVectors(cam.startPos, cam.endPos, ease);
    controls.target.lerpVectors(cam.startTarget, cam.endTarget, ease);
    if (cam.t >= 1) state.camAnim = null;
  }

  state.explodeCurrent += (state.explodeTarget - state.explodeCurrent) * Math.min(1, dt * 8);
  if (Math.abs(state.explodeTarget - state.explodeCurrent) < 5e-4) state.explodeCurrent = state.explodeTarget;
  placeMovingParts(stepSimulation(dt));
  if (updateWiring()) restless = true;
  else if (restless && !isActive()) { restless = false; showClearance(); }
  movePulses(dt);
  drawScopes();
  controls.update();
  renderer.render(scene, camera);
  updateCallouts();
}

// Internals for the browser checks in tests/e2e; exposed only with ?debug=1.
if (new URLSearchParams(window.location.search).get('debug') === '1') {
  window.__AMH5__ = {
    THREE, MM, toScene, rig, netlist, scene, world, camera, controls, interactables, wires, pins, pinPosition, state,
    foam1, cloth, fingerGroup, recorder, signals, triggerPulse, checkClearance, setRig, bench, cradle, ...phoneParts,
    get explode() { return state.explodeCurrent; }
  };
}

try {
  setRig('cradle');
  setPathFilter('all');
  selectComponent('phone');
  document.getElementById('boot').style.display = 'none';
  animate();
  window.dispatchEvent(new Event('amh5:ready'));   // boot is over: stop treating errors as fatal
} catch (err) {
  window.showBootError('Scene init failed: ' + err.message);
  throw err;
}
