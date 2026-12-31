// The pan pad under the orbit ball: hold and drag on it to slide the scene, as Shift and a drag in the scene do. Its tick holds it
// for you: then a drag in the scene itself, or one finger, slides it as well.
import * as THREE from 'three';
import { panBy } from './camera.js';
import { controls } from './stage.js';

const hold = document.getElementById('pan-hold');
export function holdPan(on) {
  hold.checked = on;
  controls.mouseButtons.LEFT = on ? THREE.MOUSE.PAN : THREE.MOUSE.ROTATE;
  controls.touches.ONE = on ? THREE.TOUCH.PAN : THREE.TOUCH.ROTATE;
  document.body.classList.toggle('panning', on);
}
hold.addEventListener('change', () => holdPan(hold.checked));

const pad = document.getElementById('pan-pad'), STEP = 40;   // pixels for one press of an arrow key
let drag = null;
pad.addEventListener('pointerdown', (e) => {
  if (e.button !== 0) return;
  drag = { x: e.clientX, y: e.clientY, moved: false };
  pad.setPointerCapture(e.pointerId);   // the drag may go on outside the pad
});
pad.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (!dx && !dy) return;
  panBy(dx, dy, !drag.moved);
  drag = { x: e.clientX, y: e.clientY, moved: true };
});
['pointerup', 'pointercancel', 'lostpointercapture'].forEach((type) => pad.addEventListener(type, () => { drag = null; }));
// The scene moves the way the arrow points. Stopped here, or the guide and the print viewer would take a step as well.
const WAYS = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
pad.addEventListener('keydown', (e) => {
  const way = WAYS[e.key];
  if (!way || e.ctrlKey || e.metaKey || e.altKey) return;
  e.preventDefault(); e.stopPropagation();
  panBy(way[0] * STEP, way[1] * STEP);
});
