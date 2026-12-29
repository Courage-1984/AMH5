// Entry point: render loop and boot.
import * as THREE from 'three';
import { rig, netlist } from './data.js';
import { MM, toScene } from './units.js';
import { state } from './state.js';
import { camera, controls, renderer, scene } from './stage.js';
import { interactables, signalPulses } from './registry.js';
import { DESK_TOP, espPinWorld } from './bench.js';
import { camBump, frame, lraMesh, memsGroup, phone, phoneAssembly, piezoBlackLocal, piezoGroup, piezoRedLocal, rearGlass, sensorsGroup } from './phone.js';
import { applyLayout, baseLayout, cloth, clothRestY, fingerGroup, foam1 } from './rig.js';
import { updateWiring, wires } from './wiring.js';
import { drawScopes, stepHapticPhysics, vibBase } from './scope.js';
import { selectComponent, setPathFilter, updateCallouts } from './ui.js';

const clock = new THREE.Clock();

function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  if (state.camAnim) {
    state.camAnim.t = Math.min(1, state.camAnim.t + dt * 2.4);
    const ease = 1 - Math.pow(1 - state.camAnim.t, 3);
    camera.position.lerpVectors(state.camAnim.startPos, state.camAnim.endPos, ease);
    controls.target.lerpVectors(state.camAnim.startTarget, state.camAnim.endTarget, ease);
    if (state.camAnim.t >= 1) state.camAnim = null;
  }

  state.explodeCurrent += (state.explodeTarget - state.explodeCurrent) * Math.min(1, dt * 8);
  sensorsGroup.position.y = -state.explodeCurrent * 1.4;   // sensors drop away from the rear glass
  cloth.position.y = clothRestY + state.explodeCurrent * 0.7;   // foam stays on the desk; cloth lifts off it

  stepHapticPhysics(dt);

  // Apply vibration on top of the layout position.
  phoneAssembly.position.x = baseLayout.x + vibBase.x;
  phoneAssembly.position.y = baseLayout.y + state.explodeCurrent * 1.4 + vibBase.y;
  phoneAssembly.position.z = baseLayout.z + vibBase.z;
  updateWiring();

  // Typing finger animation (press down, brief contact, lift).
  if (state.fingerAnim) {
    state.fingerAnim.age += dt;
    const ft = state.fingerAnim.age;
    const drop = ft < 0.12 ? (ft / 0.12) : (ft < 0.3 ? 1 - (ft - 0.12) / 0.18 : 0);
    fingerGroup.position.y = state.fingerBaseY - drop * 1.25;
    if (ft > 0.35) state.fingerAnim = null;
  }

  signalPulses.forEach((p) => {
    const visible = (state.activePath === 'all' || state.activePath === p.path) && objectVisible3(p);
    p.mesh.visible = visible;
    if (visible) { p.t = (p.t + dt * p.speed * (state.activePulse ? 2.2 : 1.0)) % 1; p.curve.getPointAt(p.t, p.mesh.position); }
  });

  drawScopes();
  controls.update();
  renderer.render(scene, camera);
  updateCallouts();
}
function objectVisible3(p) {
  if (p.path === 'C') return state.pathCVisible;
  return true;
}

// Internals for the browser checks in tests/e2e; exposed only with ?debug=1.
if (new URLSearchParams(window.location.search).get('debug') === '1') {
  window.__AMH5__ = {
    THREE, MM, toScene, rig, netlist, DESK_TOP, scene, camera, controls, interactables, wires, phone, phoneAssembly, sensorsGroup,
    memsGroup, piezoGroup, foam1, cloth, camBump, lraMesh, frame, rearGlass, espPinWorld, piezoRedLocal, piezoBlackLocal,
    get explode() { return state.explodeCurrent; }
  };
}

try {
  applyLayout();
  setPathFilter('all');
  selectComponent('phone');
  document.getElementById('boot').style.display = 'none';
  animate();
  window.dispatchEvent(new Event('amh5:ready'));   // boot is over: stop treating errors as fatal
} catch (err) {
  window.showBootError('Scene init failed: ' + err.message);
  throw err;
}
