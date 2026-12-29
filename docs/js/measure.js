// Measures between two points that the visitor taps, in millimetres and along the phone's axes.
import * as THREE from 'three';
import { MM, world } from './units.js';
import { camera, invalidate, renderer } from './stage.js';
import { phone } from './phone.js';

const COLOUR = 0xf9e2af;
const group = new THREE.Group();
group.renderOrder = 10;
world.add(group);
const over = { color: COLOUR, depthTest: false, transparent: true };
const dots = [0, 1].map(() => {
  const dot = new THREE.Mesh(new THREE.SphereGeometry(1, 12, 10), new THREE.MeshBasicMaterial(over));
  dot.renderOrder = 10; dot.visible = false; group.add(dot);
  return dot;
});
const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3()]), new THREE.LineBasicMaterial(over));
line.renderOrder = 10; line.visible = false; line.frustumCulled = false; group.add(line);
const readout = document.getElementById('measure-readout');
let points = [];

// The distance, and how far along X (across), Y (towards the bottom edge) and Z (out of the rear glass).
export function measured() {
  if (points.length < 2) return null;
  const along = points[1].clone().sub(points[0]);
  const local = along.clone().applyQuaternion(phone.getWorldQuaternion(new THREE.Quaternion()).invert());
  return { total: along.length(), x: local.x, y: local.z, z: -local.y };
}
export function clearMeasure() {
  points = [];
  [...dots, line].forEach((o) => { o.visible = false; });
  readout.hidden = true;
  invalidate(false);
}
// *point* is in scene units. A third point starts a new measurement. Returns how many are set.
export function addPoint(point) {
  if (points.length === 2) clearMeasure();
  points.push(world.worldToLocal(point.clone()));
  const dot = dots[points.length - 1];
  dot.position.copy(points.at(-1)); dot.visible = true;
  if (points.length === 2) {
    line.geometry.setFromPoints(points); line.visible = true;
    const m = measured(), part = (name, v) => `${name} ${Math.abs(v).toFixed(1)}`;
    readout.querySelector('b').textContent = `${m.total.toFixed(1)} mm`;
    readout.querySelector('span').textContent = [part('X', m.x), part('Y', m.y), part('Z', m.z)].join('  ');
  }
  invalidate(false);
  return points.length;
}
const middle = new THREE.Vector3();
// Keeps the dots the same size on the screen, and the figure near the line but clear of both points.
export function drawMeasure(free) {
  if (!points.length) return;
  dots.forEach((dot) => {
    const distance = dot.getWorldPosition(middle).distanceTo(camera.position);
    dot.scale.setScalar(Math.max(0.05, distance * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * 0.012 / MM));
  });
  if (points.length < 2) return;
  const { clientWidth: w, clientHeight: h } = renderer.domElement, clamp = THREE.MathUtils.clamp;
  const onScreen = (v) => ({ x: (v.x * 0.5 + 0.5) * w, y: (v.y * -0.5 + 0.5) * h });
  const ends = points.map((p) => onScreen(middle.copy(p).multiplyScalar(MM).project(camera)));
  middle.copy(points[0]).add(points[1]).multiplyScalar(0.5 * MM).project(camera);
  readout.hidden = middle.z > 1;
  if (readout.hidden) return;
  const at = onScreen(middle), wide = readout.offsetWidth, high = readout.offsetHeight, CLEAR = 14;
  const place = (x, y) => [clamp(x, free.x + 4, free.x + free.w - wide - 4), clamp(y, free.y + 4, free.y + free.h - high - 4)];
  const covers = ([x, y]) => ends.some((p) => p.x > x - CLEAR && p.x < x + wide + CLEAR && p.y > y - CLEAR && p.y < y + high + CLEAR);
  const [low, top, left, right] = [Math.max(...ends.map((p) => p.y)), Math.min(...ends.map((p) => p.y)), Math.min(...ends.map((p) => p.x)), Math.max(...ends.map((p) => p.x))];
  const places = [[at.x + 14, at.y + 14], [at.x - wide / 2, low + CLEAR + 2], [at.x - wide / 2, top - high - CLEAR - 2], [right + CLEAR + 2, at.y], [left - wide - CLEAR - 2, at.y]].map((p) => place(...p));
  const [x, y] = places.find((p) => !covers(p)) ?? places[0];
  readout.style.transform = `translate(${Math.round(x)}px, ${Math.round(y)}px)`;
}
