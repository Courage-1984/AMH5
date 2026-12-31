// The short animation of each view, and of each stop of the phone tour. A scene only moves things for as long as it plays: it writes
// to state.fx, never to a setting, and it ends exactly on the still view. So links, tests and reduced motion know nothing about it.
import * as THREE from 'three';
import { state } from './state.js';
import { triggerPulse } from './scope.js';

const { smoothstep, lerp } = THREE.MathUtils;
const rise = (t, from, to) => smoothstep(t, from, to);                                   // 0 before, 1 after
const pulse = (t, a, b, c, d) => rise(t, a, b) * (1 - rise(t, c, d));                    // up, held, and down again
const during = (t, spans) => spans.find(([from, to]) => t >= from && t < to)?.[2] ?? '';

const towards = () => (state.rig === 'cradle' ? 1 : -1);   // on the foam and the desk the phone's lower end points away from you

// *path*: the camera at some moments, as { turn, tilt, zoom, shift } away from the still view (see flyTo in camera.js). It passes
// through them without stopping and ends on the view. *fx*: what moves, at *t* seconds. *events*: simulated events. *says*: one line each.
export const SCENES = {
  overview: { seconds: 7, path: [[0, { turn: -62, tilt: 14, zoom: 0.72 }], [3.4, { turn: -26, tilt: -16, zoom: 0.86 }]], events: [[1.6, 'take']] },
  exploded: { seconds: 7.5, path: [[0, { turn: -34, tilt: 14, zoom: 0.6, shift: [70, 0, 0] }], [3.6, { turn: 14, tilt: 6, zoom: 0.78, shift: [30, 0, 0] }]],
    fx: (t) => ({ explode: [[0.9, 2.6], [2.2, 3.7], [3.1, 4.8], [4.4, 6]].map(([from, to]) => rise(t, from, to)) }),
    says: [[0.9, 'The cradle'], [2.4, 'The electronics base'], [3.5, 'Its trays and boards'], [4.8, 'What stands apart']] },
  wiring: { seconds: 8.6, path: [[0, { turn: 34, zoom: 0.55, shift: [90, 0, 10] }], [3, { turn: 14, zoom: 0.55, shift: [30, 0, 0] }], [5.6, { turn: -14, zoom: 0.7, shift: [0, 0, 20] }]],
    fx: (t) => ({ signals: during(t, [[1, 2.8, 'A'], [2.8, 4.6, 'BC'], [4.6, 6.2, 'S'], [6.2, 8.2, 'P']]) }),
    says: [[1, 'Motion'], [2.8, 'Piezo'], [4.6, 'Buttons and sync pulse'], [6.2, 'Phone audio']] },
  underside: { seconds: 7.5, path: [[0, { turn: -40, tilt: -72, zoom: 1.5 }], [2.2, { turn: -18, tilt: -8, zoom: 1.15 }], [5, { turn: 16, tilt: 4, zoom: 0.85 }]],
    fx: (t) => ({ hatch: pulse(t, 2.2, 4, 5, 6.6) }), says: [[2.2, 'Both buttons turn, then the hatch comes out']] },
  sensors: { seconds: 6.5, path: [[0, { turn: 58, tilt: -22, zoom: 2 }], [3.2, { turn: 18, tilt: 4, zoom: 1.15 }]],
    fx: (t) => ({ sensorDrop: { mems: 26 * (1 - rise(t, 1, 2.5)), piezo: 26 * (1 - rise(t, 2, 3.5)) }, arrows: rise(t, 3.7, 4.6) }), events: [[5, 'click']],
    says: [[1, 'Accelerometer'], [2.4, 'Piezo disc'], [3.7, 'The directions it measures']] },
  taptic: { seconds: 6.5, path: [[0, { turn: -56, tilt: -18, zoom: 1.9 }], [3, { turn: -18, tilt: 6, zoom: 1.1 }]],
    fx: (t) => ({ engine: { level: pulse(t, 1.4, 2.2, 5, 6.2), turn: t * 11 } }), says: [[1.4, 'Slowed down: the weight swings, both sensors feel it']] },
  cut: { seconds: 7, path: () => [[0, { turn: -48, tilt: -14, zoom: 1.7 }], [3.5, { turn: 26, tilt: -14, zoom: 1.1, shift: [0, 4, -70 * towards()] }]],
    fx: (t) => ({ cutAt: t < 3.6 ? lerp(100, -34, rise(t, 0.6, 3.6)) : lerp(-34, state.cutAt, rise(t, 3.8, 6)) }) },
  adapter: { seconds: 7, path: () => [[0, { turn: -40, zoom: 1.15, shift: [0, 14, -46 * towards()] }], [3.4, { turn: 26, zoom: 0.75, shift: [0, 4, -30 * towards()] }], [5.2, { turn: 14, zoom: 0.72, shift: [0, 0, 26 * towards()] }]],
    fx: (t) => ({ out: 0.42 * pulse(t, 0, 1, 1.4, 3.4) }), events: [[4.3, 'music']] },
  hub: { seconds: 7, path: [[0, { turn: 42, tilt: 8, zoom: 0.95, shift: [68, 0, 0] }], [3.2, { turn: 20, zoom: 0.62, shift: [26, 0, 0] }]], fx: (t) => ({ signals: during(t, [[0.8, 6, 'ABC']]) }) },
  esp32: { seconds: 7.5, path: [[0, { turn: 150, tilt: 6, zoom: 1.5 }], [3.4, { turn: 48, tilt: 10, zoom: 0.95 }]],
    fx: (t) => ({ espLift: 26 * pulse(t, 0, 0.9, 1.4, 2.7), usbOut: 7 * pulse(t, 0, 0.9, 2.8, 3.9), signals: during(t, [[4.2, 6.8, 'A']]) }), says: [[1.2, 'Onto its rests'], [2.8, 'The socket marked USB']] },
  buttons: { seconds: 6.8, path: [[0, { turn: 70, tilt: 12, zoom: 1.6 }], [3, { turn: 22, tilt: 2, zoom: 0.95 }]],
    fx: (t) => {
      const press = { sw1: pulse(t, 1.6, 1.8, 2.6, 2.8), sw2: pulse(t, 3.7, 3.9, 4.6, 4.8) };
      return { press, light: Math.max(1 - rise(t, 0, 0.7), press.sw1, press.sw2, rise(t, 5.6, 6.4)), signals: during(t, [[1.7, 3.1, 'S'], [3.8, 5.1, 'S']]) };
    }, says: [[1.6, 'SYNC'], [3.7, 'MARK']] },
  audio: { seconds: 8, path: [[0, { turn: -360, zoom: 0.8 }], [2, { turn: -330, zoom: 0.8 }], [5, { turn: -150, tilt: 4, zoom: 1.05 }]], events: [[1, 'music'], [5.6, 'music']] },
  // Along the cables, as the signals go, and up to the screen that draws them.
  laptop: { seconds: 7, path: () => [[0, { turn: -30, tilt: -10, zoom: 0.9, shift: [-90, -60, 330] }], [2.6, { turn: -14, tilt: 0, zoom: 1.1, shift: [-50, -30, 130] }]], events: [[1.2, 'take']] }
};
// The stops of the phone tour share one movement; *lean* is the side it comes from. What moves besides is the stop's own.
export const stopScene = (lean = 1, fx = null) => ({
  seconds: 3.6, path: [[0, { turn: 46 * lean, tilt: 10, zoom: 1.45 }]], fx: (t) => ({ draw: rise(t, 1.5, 2.9), ...fx?.(t) })
});

const FIELDS = { turn: 0, tilt: 0, zoom: 1, shift: [0, 0, 0] };
const mix = (a, b, k) => (typeof b === 'string' || typeof b === 'function' ? b : Array.isArray(b) ? b.map((v, i) => mix(a[i], v, k)) : typeof b === 'object' ? Object.fromEntries(Object.keys(b).map((key) => [key, mix(a[key], b[key], k)])) : lerp(a, b, k));
const slope = (a, b, dt) => (Array.isArray(a) ? a.map((v, i) => (b[i] - v) / dt) : (b - a) / dt);
// A smooth curve through the keys: at rest at both ends, and at each key in between as fast as its neighbours ask for.
export function pathOf({ seconds, path }) {
  const keys = [...(typeof path === 'function' ? path() : path).map(([t, at]) => [t, { ...FIELDS, ...at }]), [seconds, FIELDS]];
  const speeds = keys.map(([t], i) => (i === 0 || i === keys.length - 1 ? null : Object.fromEntries(Object.keys(FIELDS).map((f) => [f, slope(keys[i - 1][1][f], keys[i + 1][1][f], keys[i + 1][0] - keys[i - 1][0])]))));
  const between = (a, b, va, vb, k, dt) => {
    const k2 = k * k, k3 = k2 * k;
    return (2 * k3 - 3 * k2 + 1) * a + (k3 - 2 * k2 + k) * dt * va + (3 * k2 - 2 * k3) * b + (k3 - k2) * dt * vb;
  };
  return (t) => {
    const i = Math.max(1, keys.findIndex(([at]) => at >= t)), [t0, a] = keys[i - 1], [t1, b] = keys[i], dt = t1 - t0, k = THREE.MathUtils.clamp((t - t0) / dt, 0, 1);
    return Object.fromEntries(Object.keys(FIELDS).map((f) => {
      const va = speeds[i - 1]?.[f], vb = speeds[i]?.[f];
      return [f, Array.isArray(a[f]) ? a[f].map((v, n) => between(v, b[f][n], va?.[n] ?? 0, vb?.[n] ?? 0, k, dt)) : between(a[f], b[f], va ?? 0, vb ?? 0, k, dt)];
    }));
  };
}

// --- Playing ---
const SETTLE = 0.45;   // seconds for the parts to find their places when a scene is stopped
let now = null;        // { key, scene, t, fired, from }: *from* is where the parts were when it was stopped
export const onScene = { end: () => {}, say: () => {} };
export const playing = () => (now && !now.from ? now.key : null);
export function startScene(key, scene) {
  dropScene();
  now = { key, scene, t: 0, fired: 0, said: 0, from: null };
  state.explodeCurrent = state.explodeTarget;   // from here on the scene moves the parts
  state.fx = scene.fx?.(0) ?? {};
}
// Everything back at once: something else takes the stage.
export function dropScene() {
  if (!now) return;
  if (state.fx.explode) state.explodeCurrent = state.fx.explode.reduce((sum, v) => sum + v, 0) / state.fx.explode.length;
  now = null; state.fx = {};
}
// The parts go to their places from wherever they are.
export function haltScene() { if (now && !now.from) { now.from = state.fx; now.t = 0; } }
// Moves the scene on. Returns whether anything still moves.
export function stepScene(dt) {
  if (!now) return false;
  const { scene } = now;
  now.t += dt;
  if (now.from) {
    const k = Math.min(1, now.t / SETTLE), rest = scene.fx?.(scene.seconds) ?? {};
    const { signals, ...parts } = rest;
    state.fx = k < 1 ? mix(now.from, parts, k * k * (3 - 2 * k)) : {};
    if (k >= 1) now = null;
    return true;
  }
  const { events = [], says = [] } = scene;
  while (events[now.fired]?.[0] <= now.t) triggerPulse(events[now.fired++][1]);
  while (says[now.said]?.[0] <= now.t) onScene.say(says[now.said++][1]);
  if (now.t < scene.seconds) { state.fx = scene.fx?.(now.t) ?? {}; return true; }
  const { key } = now;
  now = null; state.fx = {};
  onScene.end(key);
  return true;
}
