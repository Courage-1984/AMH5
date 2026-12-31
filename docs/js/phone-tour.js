// The phone tour: thirteen stops that go round the bare phone. Each looks at one place, draws its sizes on the phone, and lists every
// row of the reference tables (docs/data/phone.json) that belongs to it. All sizes come from config.py, none is typed here.
import * as THREE from 'three';
import { phoneTables, rig } from './data.js';
import { state } from './state.js';
import { PD, PL, PW, ax, az } from './units.js';
import { group } from './parts.js';
import { keepOutGroup, phone } from './phone.js';

const p = rig.phone, V = (x, y, z) => new THREE.Vector3(x, y, z);
const zone = Object.fromEntries(rig.keep_outs.map((z) => [z.name, z.shape])), feature = Object.fromEntries(p.edge_features.map((f, i) => [f.name, { ...f, wide: p.edge_feature_width_mm[i] }]));
const lra = p.taptic_engine, plateau = p.camera_plateau, [camera1, camera2] = p.cameras, magnet = zone.magsafe_inner, OUT = 0.15;
// Places on the phone. On the rear, x runs from the camera side; on the front, from the volume-button side. y runs from the top edge.
const rear = (x, y, up = 0) => V(ax(x), -PD / 2 - OUT - up, az(y)), front = (x, y) => V(x - PW / 2, PD / 2 + OUT, az(y));
const volume = (y, deep = 0) => V(-PW / 2 - 0.7, deep, az(y)), side = (y, deep = 0) => V(PW / 2 + 0.7, deep, az(y)), bottom = (x, deep = 0) => V(ax(x), deep, PL / 2 + OUT);

// --- Sizes, drawn over everything. Their figures always face the camera. ---
const INK = '#f9e2af', over = { depthTest: false, transparent: true, toneMapped: false };
function figure(g, text, at, high) {
  const c = document.createElement('canvas'), pen = c.getContext('2d'), font = 'bold 42px monospace';
  pen.font = font;
  c.width = Math.ceil(pen.measureText(text).width) + 24; c.height = 60;
  pen.fillStyle = '#181825'; pen.fillRect(0, 0, c.width, 60);
  Object.assign(pen, { font, fillStyle: INK, textAlign: 'center', textBaseline: 'middle' }); pen.fillText(text, c.width / 2, 32);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: Object.assign(new THREE.CanvasTexture(c), { colorSpace: THREE.SRGBColorSpace }), ...over }));
  sprite.scale.set(high * c.width / 60, high, 1); sprite.position.copy(at); sprite.renderOrder = 9;
  g.add(sprite);
}
function lines(g, points) {
  const line = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color: INK, ...over }));
  line.renderOrder = 8; g.add(line);
}
// A size between two places, drawn *out* to the side of them.
function size(g, high, a, b, out, text = `${a.distanceTo(b).toFixed(2)} mm`) {
  const [from, to] = [a, b].map((at) => at.clone().add(out)), past = out.clone().setLength(high * 0.4);
  lines(g, [a, from.clone().add(past), b, to.clone().add(past), from, to]);
  const middle = from.clone().add(to).multiplyScalar(0.5);
  figure(g, text, a.distanceTo(b) > high * 7 ? middle : middle.add(out.clone().setLength(high * 0.95)), high);
}
// A name or an angle at the end of a short line.
function note(g, high, at, out, text) { const end = at.clone().add(out); lines(g, [at, end]); figure(g, text, end.add(out.clone().setLength(high * 0.7)), high); }
const mm = (v) => `${v.toFixed(2)} mm`;

const rows = (section, wanted = /./) => phoneTables.sections[section].filter((row) => wanted.test(row.what));
const rules = (wanted) => phoneTables.rules.filter(({ rule }) => wanted.test(rule));
const curve = (section, title, [one, two]) => phoneTables[section].map(([a, b]) => ({ what: title, value: `${one} ${a.toFixed(2)}, ${two} ${b.toFixed(2)}`, tolerance: '', sheet: section === 'corner' ? '1, detail D' : '1, detail B' }));

// *from*: where the camera looks from, in the phone's own directions: +X the camera side, +Y out of the screen, +Z the Lightning end.
// *face*: true where a face is looked at, which then stands with its top edge up. *show*: the settings that it brings.
// *zones*: which of Apple's zones it shows. *box*: the two corners of what has to be in sight.
export const STOPS = {
  whole: { name: 'Whole phone', line: 'Length, width and thickness.', from: [0.13, 1, 0.45], face: true, show: { showSizes: true }, box: [front(-4, -20), front(PW + 26, PL + 18)], drawing: 'iphone-overview',
    rows: [...rows('Body', /^(Width|Length|Thickness)/), ...phoneTables.general.map(([what, tolerance]) => ({ what: `General tolerance, ${what}`, value: '', tolerance, sheet: '1, title block' }))], rules: rules(/^(No metal may|Metal in a case)/), draw: () => {} },
  screen: { name: 'Screen', line: 'The glass, the lit area and the notch.', from: [0, 1, 0.22], face: true, box: [front(-22, -14), front(PW + 22, PL + 24)], drawing: 'iphone-front',
    rows: rows('Body', /^(Glass|Lit|Edge|Front|Notch)/), rules: rules(/^Do not touch/),
    draw: (g) => {
      const b = p.bezel_mm, [lw, ll] = p.display_mm, [gw, gl] = p.glass_mm, gx = (PW - gw) / 2, gy = (PL - gl) / 2, [nw, nh] = p.display_cutout_mm;
      size(g, 6, front(b, b + ll), front(b + lw, b + ll), V(0, 0, 9)); size(g, 6, front(gx, gy + gl), front(gx + gw, gy + gl), V(0, 0, 17));
      size(g, 6, front(b, b), front(b, b + ll), V(-11, 0, 0)); size(g, 6, front(gx + gw, gy), front(gx + gw, gy + gl), V(11, 0, 0));
      size(g, 6, front((PW - nw) / 2, b), front((PW + nw) / 2, b), V(0, 0, -11)); size(g, 4, front((PW + nw) / 2, b), front((PW + nw) / 2, b + nh), V(9, 0, 0));
      size(g, 4, front(0, 112), front(b, 112), V(0, 0, 7));
    } },
  sensors: { name: 'Front sensors', line: 'What the notch holds, and must stay open.', from: [-0.05, 1, 0.45], face: true, show: { showKeepOuts: true }, zones: /^(front_camera|ambient_light|receiver)$/, box: [front(19, -6), front(60, 19)], drawing: 'iphone-front',
    rows: [...rows('Body', /slot/), ...rows('Keep-outs on the front')], rules: rules(/front sensors/),
    draw: (g) => {
      const { front_camera: face, ambient_light: light, receiver: ear } = rig.front_keep_outs, [wide, high, y] = p.receiver_mm;
      size(g, 1.5, front((PW - wide) / 2, y - high / 2), front((PW + wide) / 2, y - high / 2), V(0, 0, -3.4));
      size(g, 1.5, front(face.x_min_mm, (face.y_min_mm + face.y_max_mm) / 2), front(face.x_max_mm, (face.y_min_mm + face.y_max_mm) / 2), V(0, 0, 13));
      size(g, 1.5, front(light.x_min_mm, light.y_max_mm), front(light.x_max_mm, light.y_max_mm), V(0, 0, 2.6));
      note(g, 1.5, front(ear.x_max_mm, y), V(7, 0, 0), 'Earpiece and microphone');
    } },
  volume: { name: 'Volume side', line: 'Silent switch, volume and SIM tray, from the top edge.', from: [-1, 0.32, 0.05], box: [volume(0, -10), volume(122, 25)], drawing: 'iphone-edges',
    rows: rows('Buttons and SIM tray', /^(Ring|Volume|SIM|All)/),
    draw: (g) => ['ring_silent_switch', 'volume_up', 'volume_down', 'sim_tray'].forEach((name, i) => {
      const f = feature[name], half = f.length_mm / 2;
      size(g, 3.3, volume(0), volume(f.y_mm), V(0, 7.5 + 4.6 * i, 0), mm(f.y_mm)); size(g, 2.6, volume(f.y_mm - half), volume(f.y_mm + half), V(0, -6, 0), mm(f.length_mm));
    }) },
  power: { name: 'Side button', line: "The side button, and Apple's window in the wall below it.", from: [1, 0.32, 0.05], show: { showKeepOuts: true }, zones: /^side_wall$/, box: [side(0, -12), side(120, 18)], drawing: 'iphone-edges',
    rows: [...rows('Buttons and SIM tray', /^(Side button|All)/), ...rows('Keep-out zones on the rear', /^Side wall/)], rules: rules(/^Even thickness/),
    draw: (g) => {
      const f = feature.side_button, half = f.length_mm / 2, [from, to] = rig.side_wall_keepout_y_mm, middle = (from + to) / 2;
      size(g, 3.3, side(0), side(f.y_mm), V(0, 8, 0), mm(f.y_mm)); size(g, 3.3, side(0), side(middle), V(0, 13.5, 0), mm(middle));
      size(g, 2.8, side(f.y_mm - half), side(f.y_mm + half), V(0, -7, 0), mm(f.length_mm)); size(g, 2.8, side(from), side(to), V(0, -7, 0), mm(to - from));
    } },
  ports: { name: 'Bottom edge', line: 'Lightning port, loudspeaker, microphones and screws.', from: [0.1, 0.42, 1], show: { showKeepOuts: true }, zones: /^plug_space$/, box: [bottom(6, -10), bottom(72, 14)], drawing: 'iphone-bottom',
    rows: rows('Bottom edge'), rules: rules(/^Leave ports/),
    draw: (g) => {
      const [l0, l1] = p.lightning_x_mm, r = p.bottom_port_diameter_mm / 2, [m0, m1] = p.bottom_ports_mic_x_mm, [s0, s1] = p.bottom_ports_speaker_x_mm, [c0, c1] = p.bottom_screws_x_mm;
      size(g, 1.9, bottom(l0), bottom(l1), V(0, 6.6, 0)); size(g, 1.9, bottom(c0), bottom(c1), V(0, -6.4, 0));
      size(g, 1.9, bottom(Math.min(m0, m1) - r), bottom(Math.max(m0, m1) + r), V(0, 6.6, 0)); size(g, 1.9, bottom(Math.min(s0, s1) - r), bottom(Math.max(s0, s1) + r), V(0, 6.6, 0));
      note(g, 1.7, bottom(s1), V(0, -5, 0), 'Loudspeaker'); p.bottom_mics_x_mm.forEach((x) => note(g, 1.7, bottom(x), V(0, x < PW / 2 ? -8 : -5, 0), 'Microphone'));
    } },
  corner: { name: 'Corner shape', line: 'Not a circle: it starts to bend gently, then turns.', from: [-0.1, 1, 0.45], face: true, box: [front(-11, -11), front(33, 31)], drawing: 'iphone-profiles',
    rows: [...curve('corner', 'Corner', ['from the side', 'from the end']), ...curve('wall', 'Side wall', ['from mid-depth', 'in'])],
    draw: (g) => {
      const last = p.corner_profile_mm.at(-1)[0], first = p.corner_profile_mm[0][1];
      size(g, 2, front(0, 0), front(last, 0), V(0, 0, -6)); size(g, 2, front(0, 0), front(0, first), V(-6, 0, 0));
      p.corner_profile_mm.forEach(([x, y]) => { const at = front(x, y); lines(g, [at.clone().add(V(-0.5, 0, 0)), at.clone().add(V(0.5, 0, 0)), at.clone().add(V(0, 0, -0.5)), at.clone().add(V(0, 0, 0.5))]); });
    } },
  rear: { name: 'Rear glass', line: 'Flat glass. The sensors go on its lower part.', from: [0, -1, 0.22], face: true, box: [rear(-20, -10), rear(PW + 20, PL + 14)], drawing: 'iphone-rear',
    rows: [...rows('Body', /^(Glass|Thickness)/), ...rows('Cameras', /^Rear (microphone|glass)/)], rules: rules(/^A case back/),
    draw: (g) => {
      const [gw, gl] = p.glass_mm, gx = (PW - gw) / 2, gy = (PL - gl) / 2;
      size(g, 6, rear(gx, gy + gl), rear(gx + gw, gy + gl), V(0, 0, 9)); size(g, 6, rear(gx + gw, gy), rear(gx + gw, gy + gl), V(-11, 0, 0));
      note(g, 5.5, rear(p.rear_mic.x_mm, p.rear_mic.y_mm, p.camera_plateau_height_mm), V(-8, 0, 22), 'Rear microphone');
    } },
  cameras: { name: 'Rear cameras', line: 'Two lenses and the flash, on a raised plateau.', from: [0.2, -1, 0.5], face: true, box: [rear(-12, -8), rear(48, 46)], drawing: 'iphone-rear',
    rows: rows('Cameras'), rules: rules(/^Leave cameras/),
    draw: (g) => {
      const up = p.camera_plateau_height_mm, high = p.camera_lens_height_mm, r = camera1.diameter_mm / 2, f = p.flash;
      size(g, 2.3, rear(plateau.x_min_mm, plateau.y_min_mm), rear(plateau.x_max_mm, plateau.y_min_mm), V(0, 0, -6)); size(g, 2.3, rear(plateau.x_min_mm, plateau.y_min_mm), rear(plateau.x_min_mm, plateau.y_max_mm), V(8, 0, 0));
      size(g, 2, rear(camera2.x_mm - r, camera2.y_mm, high), rear(camera2.x_mm + r, camera2.y_mm, high), V(0, 0, 14)); size(g, 2, rear(f.x_mm, f.y_mm - f.diameter_mm / 2, up), rear(f.x_mm, f.y_mm + f.diameter_mm / 2, up), V(-13, 0, 0));
      note(g, 2, rear(camera1.x_mm, camera1.y_mm, high), V(0, -7, 0), 'Ultra-wide'); note(g, 2, rear(camera2.x_mm, camera2.y_mm, high), V(0, -7, 0), 'Main');
      size(g, 2, rear(plateau.x_max_mm, plateau.y_max_mm), rear(plateau.x_max_mm, plateau.y_max_mm, high), V(-5, 0, 4), mm(high));
    } },
  taptic: { name: 'Taptic Engine', line: 'The motor that is measured. Seen through the phone.', from: [-0.05, -1, 0.3], face: true, show: { xrayMode: true, showTaptic: true }, box: [rear(36, 108), rear(92, PL + 6)], drawing: 'sensor-placement', lean: -1,
    rows: [...rows('Taptic Engine'), { what: 'Resonance', value: `~${rig.taptic.resonance_min_hz}–${rig.taptic.resonance_max_hz} Hz`, tolerance: '', sheet: 'our assumption' }, { what: 'Moves', value: 'across the phone', tolerance: '', sheet: 'our assumption, to be measured' }],
    fx: (t) => ({ engine: { level: THREE.MathUtils.smoothstep(t, 1, 1.8) * (1 - THREE.MathUtils.smoothstep(t, 2.8, 3.5)), turn: t * 11 } }),
    draw: (g) => {
      const y = lra.y_max_mm, middle = (lra.y_min_mm + lra.y_max_mm) / 2;
      size(g, 2.6, rear(lra.x_min_mm, lra.y_min_mm), rear(lra.x_max_mm, lra.y_min_mm), V(0, 0, -6), `~${lra.x_max_mm - lra.x_min_mm} mm`); size(g, 2.6, rear(lra.x_min_mm, lra.y_min_mm), rear(lra.x_min_mm, y), V(7, 0, 0), `~${lra.y_max_mm - lra.y_min_mm} mm`);
      size(g, 2.6, rear(lra.x_max_mm, middle), rear(lra.x_max_mm, PL), V(-14, 0, 0), `~${(PL - middle).toFixed(0)} mm`);
    } },
  magsafe: { name: 'MagSafe', line: 'Magnets behind the glass. The ring drawn is a sketch.', from: [0.03, -1, 0.25], face: true, show: { showMagsafe: true, showKeepOuts: true }, zones: /^(magsafe|compass|camera_block)/, box: [rear(-20, -6), rear(PW + 20, 142)], drawing: 'iphone-zones',
    rows: rows('Keep-out zones on the rear', /^(MagSafe|Camera block|Compass)/), rules: rules(/^No magnets/),
    draw: (g) => {
      const r = magnet.diameter_mm / 2, c = zone.compass;
      size(g, 5.5, rear(magnet.x_mm - r, magnet.y_mm), rear(magnet.x_mm + r, magnet.y_mm), V(0, 0, 44)); size(g, 5.5, rear(PW, 0), rear(PW, magnet.y_mm), V(-8, 0, 0));
      note(g, 5, rear(c.x_mm, c.y_mm), V(-4, 0, 17), 'Compass');
    } },
  zones: { name: 'No-metal zones', line: 'Antennas sit here: no metal or other conductors.', from: [0.03, -1, 0.25], face: true, show: { showKeepOuts: true }, zones: /^(bottom_|top_|patch_|side_wall)/, box: [rear(-22, -8), rear(PW + 22, PL + 8)], drawing: 'iphone-zones',
    rows: rows('Keep-out zones on the rear', /^(Bottom|Top|Patch|Side wall)/), rules: rules(/^Even thickness/),
    draw: (g) => {
      const at = (name) => zone[name], w = PW;
      size(g, 5.5, rear(w, at('top_band').y_min_mm), rear(w, at('top_band').y_max_mm), V(-8, 0, 0)); size(g, 5.5, rear(w, at('bottom_band').y_min_mm), rear(w, at('bottom_band').y_max_mm), V(-8, 0, 0));
      size(g, 5.5, rear(0, at('bottom_corner_camera_side').y_min_mm), rear(0, at('bottom_corner_camera_side').y_max_mm), V(8, 0, 0)); size(g, 5.5, rear(0, at('top_corner_camera_side').y_min_mm), rear(0, at('top_corner_camera_side').y_max_mm), V(8, 0, 0));
      [1, 2, 3].forEach((n) => { const s = at(`patch_${n}`); figure(g, String(n), rear((s.x_min_mm + s.x_max_mm) / 2, (s.y_min_mm + s.y_max_mm) / 2, 1), 4); });
    } },
  cones: { name: 'Keep-open cones', line: 'What the cameras, flash and antennas look through.', from: [0.62, -0.75, 0.5], face: true, show: { showKeepOuts: true }, zones: /^cone_/, box: [rear(-8, -8, 12), rear(PW + 8, 58, -4)], drawing: 'iphone-cones',
    rows: rows('Keep-out cones'),
    draw: (g) => {
      const o = rig.optical_keep_outs, up = rig.cone_cut_mm - PD, angle = (name) => `${o[name].angle_deg.toFixed(2)}°`, s = (n) => zone[`patch_${n}`];
      note(g, 2.6, rear(camera1.x_mm, camera1.y_mm, up), V(6, -7, 0), angle('rear_camera_1')); note(g, 2.6, rear(camera2.x_mm, camera2.y_mm, up), V(0, -9, 9), angle('rear_camera_2')); note(g, 2.6, rear(p.flash.x_mm, p.flash.y_mm, up), V(0, -12, -6), angle('flash_outer'));
      [1, 2, 3].forEach((n) => note(g, 2.6, rear((s(n).x_min_mm + s(n).x_max_mm) / 2, (s(n).y_min_mm + s(n).y_max_mm) / 2, up), V(-2, -5 - 3 * n, 3 * n), angle(`patch_${n}`)));
    } }
};
export const STOP_NAMES = Object.keys(STOPS);

// Everything that a stop draws, made when it is first needed.
const drawn = new Map(), all = group(phone);
all.userData.compId = 'phone_sizes';
export function showStopSizes() {
  if (state.stop && !drawn.has(state.stop)) { const g = group(all); STOPS[state.stop].draw(g); drawn.set(state.stop, g); }
  drawn.forEach((g, name) => { g.visible = name === state.stop; });
  const zones = STOPS[state.stop]?.zones;
  keepOutGroup.children.forEach((o) => { o.visible = !zones || zones.test(o.name); });
}
// While its scene plays the sizes fade in.
export function fadeStopSizes() {
  const k = state.fx.draw ?? 1;
  drawn.get(state.stop)?.children.forEach((o) => { o.material.opacity = k; });
}
// Where the camera goes: the corners to keep in sight, in scene units, and the direction to look from.
export function placeOfStop(name) {
  const { box, from, face } = STOPS[name], [a, b] = box, up = state.rig === 'cradle', points = [];
  phone.updateWorldMatrix(true, false);
  [a.x, b.x].forEach((x) => [a.y, b.y].forEach((y) => [a.z, b.z].forEach((z) => points.push(phone.localToWorld(V(x, y, z))))));
  const way = V(...from).applyQuaternion(phone.getWorldQuaternion(new THREE.Quaternion()));
  // The camera is never upside down, so a face stands upright from one side only. An edge is seen from a little above.
  if (face) way.z = Math.abs(from[2]) * Math.sign(way.y) * (up ? 1 : -1); else way.y = Math.abs(way.y);
  return { points, from: way };
}
