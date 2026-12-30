// The X/Y/Z ball at the top right. Its axes are the phone's, not those printed on the sensor. Y and Z point the other way from
// those of sensor_to_phone in config.py:
// X across the phone, Y towards its bottom edge, Z out of the rear glass.
import * as THREE from 'three';
import { camera } from './stage.js';
import { lookFrom, orbitBy } from './camera.js';
import { phone } from './phone.js';

const SVG = 'http://www.w3.org/2000/svg', SIZE = 92, ARM = 32, BALL = 10;
const AXES = [
  { name: 'X', colour: '#f38ba8', dir: [1, 0, 0], faces: ['camera side', 'far side'] },
  { name: 'Y', colour: '#a6e3a1', dir: [0, 0, 1], faces: ['bottom edge', 'top edge'] },
  { name: 'Z', colour: '#89b4fa', dir: [0, -1, 0], faces: ['rear glass', 'screen'] }
];
const svg = document.getElementById('orb');
const make = (tag, attributes) => {
  const el = document.createElementNS(SVG, tag);
  Object.entries(attributes).forEach(([k, v]) => el.setAttribute(k, v));
  return el;
};
const balls = AXES.flatMap((axis) => [1, -1].map((sign) => {
  const g = make('g', {}), solid = sign > 0;
  const line = make('line', { x1: 0, y1: 0, stroke: axis.colour, 'stroke-width': 2, visibility: solid ? 'visible' : 'hidden' });
  const disc = make('circle', { r: BALL, fill: solid ? axis.colour : '#1e1e2e', stroke: axis.colour, 'stroke-width': 1.5 });
  const text = make('text', { 'text-anchor': 'middle', 'dominant-baseline': 'central', 'font-size': 12, 'font-weight': 700, fill: solid ? '#11111b' : axis.colour });
  text.textContent = solid ? axis.name : `−${axis.name}`;
  g.append(line, disc, text); svg.append(g);
  return { axis, sign, g, line, disc, text, dir: new THREE.Vector3(...axis.dir).multiplyScalar(sign), at: new THREE.Vector3() };
}));

// Directions in the scene turn with the phone, which lies the other way up on the foam.
const turn = new THREE.Quaternion(), toCamera = new THREE.Quaternion();
const sceneDirection = (ball, out) => out.copy(ball.dir).applyQuaternion(phone.getWorldQuaternion(turn));
let drawn = '';
export function drawOrb() {
  toCamera.copy(camera.quaternion).invert();
  balls.forEach((ball) => sceneDirection(ball, ball.at).applyQuaternion(toCamera));
  const key = balls.map(({ at }) => `${at.x.toFixed(3)},${at.y.toFixed(3)},${at.z.toFixed(3)}`).join();
  if (key === drawn) return;
  drawn = key;
  [...balls].sort((a, b) => a.at.z - b.at.z).forEach((ball) => {
    const x = (ball.at.x * ARM).toFixed(1), y = (-ball.at.y * ARM).toFixed(1);
    ball.line.setAttribute('x2', x); ball.line.setAttribute('y2', y);
    ball.disc.setAttribute('cx', x); ball.disc.setAttribute('cy', y);
    ball.text.setAttribute('x', x); ball.text.setAttribute('y', y);
    ball.g.setAttribute('opacity', ball.at.z < -0.2 ? 0.6 : 1);
    svg.append(ball.g);   // nearest last, so that it is on top
  });
}

export const onAxis = { callback: () => {} };
// Look along an axis; a second press on the same one looks from the other side.
export function lookAlong(name, sign = 1) {
  const ball = balls.find((b) => b.axis.name === name && b.sign === sign);
  const facing = ball.at.z > 0.999;
  const seen = facing ? balls.find((b) => b.axis === ball.axis && b.sign === -sign) : ball;
  lookFrom(sceneDirection(seen, new THREE.Vector3()));
  onAxis.callback(`From the ${seen.axis.faces[seen.sign > 0 ? 0 : 1]}`);
}

let drag = null;
svg.addEventListener('pointerdown', (e) => {
  drag = { x: e.clientX, y: e.clientY, moved: false };
  svg.setPointerCapture(e.pointerId);
});
svg.addEventListener('pointermove', (e) => {
  if (!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if (!drag.moved && Math.hypot(dx, dy) < 4) return;
  drag = { x: e.clientX, y: e.clientY, moved: true };
  orbitBy(-dx * 0.018, -dy * 0.018);
});
svg.addEventListener('pointercancel', () => { drag = null; });
svg.addEventListener('pointerup', (e) => {
  const click = drag && !drag.moved;
  drag = null;
  if (!click) return;
  const r = svg.getBoundingClientRect(), x = (e.clientX - r.left - r.width / 2) * SIZE / r.width, y = (e.clientY - r.top - r.height / 2) * SIZE / r.height;
  const hit = balls.filter((b) => Math.hypot(b.at.x * ARM - x, -b.at.y * ARM - y) < BALL + 4).sort((a, b) => b.at.z - a.at.z)[0];
  if (hit) lookAlong(hit.axis.name, hit.sign);
});
