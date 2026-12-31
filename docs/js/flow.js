// Signals running along the wires while a simulated event plays: dots that stand clear of each cable, in the
// colours of the traces and the Wiring menu, only stronger. With reduced motion the same cables light up and nothing moves.
import * as THREE from 'three';
import { isHidden, applyVisualState } from './visual.js';
import { cutToo } from './cut.js';
import { group, pinPosition } from './parts.js';
import { mixer } from './audio.js';
import { boardOf } from './routes.js';
import { partShown, reducedMotion, state } from './state.js';
import { world } from './units.js';
import { Path, jackets, wires } from './wiring.js';

export const signalColours = { A: 0x5aa2ff, B: 0xff9a4d, C: 0xb77dff, P: 0x4fe06a, S: 0xffd84a };   // app.css has A, B and C too, for the builds' text
const COLOURS = Object.fromEntries(Object.entries(signalColours).map(([k, hex]) => [k, new THREE.Color(hex)]));
const SPEED = 160, SPACING = 26, MOST = 1200;   // millimetres per second, millimetres, dots
const CLEAR = 1.4;                              // how far a dot stands out of its cable
const dots = new THREE.InstancedMesh(new THREE.SphereGeometry(1, 12, 10), new THREE.MeshBasicMaterial({ toneMapped: false, fog: false }), MOST);
dots.setColorAt(0, COLOURS.A);   // makes room for the colours
dots.count = 0; dots.frustumCulled = false;
group(world).add(dots);
cutToo(dots.material);

// These run from the far end of the net towards its first one: a reading, or a press that pulls a pin low.
const towardsStart = ({ net }) => /^(MISO|BTN_)/.test(net.name);
// On the mixer the joints are hidden under the board, so its dots run over the top, and through R8 and R9.
const onMixer = (w) => boardOf(w.from) === mixer && boardOf(w.to) === mixer;
const THROUGH = ['r8', 'r9'].map((name) => ({ net: { name: name.toUpperCase(), carries: 'P' }, from: `${name}.1`, to: `${name}.2`, radius: 0.4, part: name }));
function overTheBoard({ from, to }) {
  const a = pinPosition(from), b = pinPosition(to), path = new Path(), top = Math.max(a.y, b.y) + 3.4;
  path.set([a, a.clone().setY(top), b.clone().setY(top), b]);
  return path;
}

const lettersOn = (net, now) => [...net.carries].filter((letter) => now.includes(letter) && state.paths[letter]);
// Where along a wire its jacket begins and ends, in millimetres.
function jacketSpan(w, jacket) {
  const long = w.curve.len.at(-1), p = new THREE.Vector3();
  const nearest = (end) => { let best = 0, least = Infinity; for (let d = 0; d <= long; d += 1) { const gap = w.curve.getPoint(d / long, p).distanceTo(end); if (gap < least) { least = gap; best = d; } } return best; };
  return [nearest(jacket.curve.getPoint(0)), nearest(jacket.curve.getPoint(1))].sort((a, b) => a - b);
}
const spans = new Map();   // wire → its jacket and span, for the path it had when they were measured
function insideJacket(w, all) {
  const jacket = all.find((j) => j.wires.includes(w));
  if (!jacket) return null;
  const known = spans.get(w);
  if (known?.jacket === jacket.mesh && known.path === w.curve.pts) return known;
  const span = { jacket: jacket.mesh, path: w.curve.pts, radius: jacket.radius, from: 0, to: 0 };
  [span.from, span.to] = jacketSpan(w, jacket);
  spans.set(w, span);
  return span;
}

let travelled = 0, lit = new Set(), last = [];
const at = new THREE.Vector3(), matrix = new THREE.Matrix4();
// Every wire that is drawn: whether a signal is on it now, and how many dots show it. For the browser checks.
export const flowing = () => last;

// *now* holds the letters of the signals that are being made, or is empty.
export function showSignals(dt, now) {
  if (!now && !dots.count && !lit.size) { last = []; return; }
  const still = reducedMotion(), all = jackets();
  let n = 0;
  travelled += dt * SPEED;
  last = [...wires.filter((w) => w.mesh.visible), ...THROUGH.filter((r) => partShown(r.part))].map((w) => {
    const letters = lettersOn(w.net, now), on = letters.length > 0, seen = { net: w.net.name, from: w.from, to: w.to, carries: w.net.carries, active: on, dots: 0, least: Infinity };
    const board = boardOf(w.from), hidden = board && board === boardOf(w.to) && !w.part && !onMixer(w);
    if (!on || still || hidden || (w.mesh && !(w.mesh.layers.mask & 1)) || (w.mesh && isHidden(w.mesh)) || (w.part && state.isolate)) return seen;
    const curve = w.part || onMixer(w) ? overTheBoard(w) : w.curve, long = curve.len.at(-1), jacket = w.part ? null : insideJacket(w, all);
    const gap = Math.min(SPACING, long / 2), first = travelled % gap, turns = Math.floor(travelled / gap);
    for (let k = 0, d = first; d <= long && n < MOST; k++, d += gap) {
      const along = towardsStart(w) ? long - d : d;
      const covered = jacket && along > jacket.from && along < jacket.to;
      // A wire lies off the middle of its jacket, so its dots have to be larger to show on every side.
      const size = covered ? jacket.radius + 1.6 : Math.max(1.3, w.radius + CLEAR);
      curve.getPoint(along / long, at);
      dots.setMatrixAt(n, matrix.makeScale(size, size, size).setPosition(at));
      dots.setColorAt(n, COLOURS[letters[(((k - turns) % letters.length) + letters.length) % letters.length]]);
      seen.least = Math.min(seen.least, size - (covered ? jacket.radius : w.radius));
      n++; seen.dots++;
    }
    return seen;
  });
  dots.count = n;
  dots.instanceMatrix.needsUpdate = dots.instanceColor.needsUpdate = true;
  light(still ? now : '', all);
}

// Reduced motion: the active cables glow instead.
function light(now, all) {
  const glowing = new Map();
  if (now) {
    wires.filter((w) => w.mesh.visible).forEach((w) => { const [letter] = lettersOn(w.net, now); if (letter) glowing.set(w.mesh, letter); });
    all.forEach((j) => { const w = j.wires.find((x) => glowing.has(x.mesh)); if (w) glowing.set(j.mesh, glowing.get(w.mesh)); });
  }
  const out = [...lit].filter((mesh) => !glowing.has(mesh));
  out.forEach(({ material: m }) => { m.emissiveIntensity = 0; });
  if (out.length) applyVisualState();   // gives a selected wire its own glow back
  glowing.forEach((letter, { material: m }) => { m.emissive.copy(COLOURS[letter]); m.emissiveIntensity = 0.9; });
  lit = new Set(glowing.keys());
  last.forEach((seen) => { seen.lit = wires.some((w) => w.from === seen.from && w.to === seen.to && glowing.has(w.mesh)); });
}
