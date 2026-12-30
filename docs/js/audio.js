// The three audio boxes, and the mixer board that two of them need. Millimetres. Every box has its inputs on +Z.
// Every size and place on them comes from AUDIO_BOXES in config.py. The colours are ours.
import * as THREE from 'three';
import { rig } from './data.js';
import { world } from './units.js';
import { BOARD_TOP, add, box, cylinder, group, label, leg, mat, metal, perfboard, pin, resistor } from './parts.js';
import { adapterSocket } from './bench.js';
import { addAnchor, registerComp } from './registry.js';

const { audio_boxes: BOXES, audio_plugs: PLUGS, panel_out_mm: OUT } = rig;
// The two conductors of a lead leave a plug one above the other, this far from its axis.
export const PAIR = 1.2;
const facing = (mesh) => { mesh.rotation.x = Math.PI / 2; return mesh; };   // a cylinder along Z

// --- Building blocks. On a face, x runs to the right, y up and z out of it. ---
const rod = (r, long, x = 0, y = 0, z = 0, { end = r, segments = 28 } = {}) => new THREE.CylinderGeometry(end, r, long, segments).rotateX(Math.PI / 2).translate(x, y, z + long / 2);
const brick = (w, h, d, x = 0, y = 0, z = 0, turn = 0) => new THREE.BoxGeometry(w, h, d).rotateZ(turn).translate(x, y, z + d / 2);
// A plate with round corners, *thick* along +Z. A *bevel* takes the edge off both of its faces.
function slab(w, h, r, thick, bevel = 0) {
  const x = w / 2 - bevel, y = h / 2 - bevel, q = Math.max(r - bevel, 0.1), shape = new THREE.Shape();
  shape.moveTo(-x + q, -y); shape.lineTo(x - q, -y); shape.absarc(x - q, -y + q, q, -Math.PI / 2, 0);
  shape.lineTo(x, y - q); shape.absarc(x - q, y - q, q, 0, Math.PI / 2);
  shape.lineTo(-x + q, y); shape.absarc(-x + q, y - q, q, Math.PI / 2, Math.PI);
  shape.lineTo(-x, -y + q); shape.absarc(-x + q, -y + q, q, Math.PI, Math.PI * 1.5);
  return new THREE.ExtrudeGeometry(shape, { depth: thick - 2 * bevel, curveSegments: 8, bevelEnabled: bevel > 0, bevelThickness: bevel, bevelSize: bevel, bevelSegments: 3 }).translate(0, 0, bevel);
}
// Several shapes, each with a colour, as one mesh. The first colour is the material's own; the others are kept relative to it.
function fused(parent, pieces, roughness = 0.5, metalness = 0.1, extra = {}) {
  const base = new THREE.Color(pieces[0][1]), parts = pieces.map(([geometry, colour]) => [geometry.index ? geometry.toNonIndexed() : geometry, new THREE.Color(colour)]);
  const joined = new THREE.BufferGeometry();
  ['position', 'normal'].forEach((name) => joined.setAttribute(name, new THREE.Float32BufferAttribute(parts.flatMap(([g]) => Array.from(g.attributes[name].array)), 3)));
  joined.setAttribute('color', new THREE.Float32BufferAttribute(parts.flatMap(([g, c]) => Array.from({ length: g.attributes.position.count }, () => [c.r / base.r, c.g / base.g, c.b / base.b]).flat()), 3));
  return add(parent, joined, mat(pieces[0][1], roughness, metalness, { vertexColors: true, ...extra }));
}

const INK = { black: 0x0c0c11, dark: 0x1a1b22, case: 0x24262d, panel: 0x2c2e36, rim: 0x8b8f9b, grey: 0x9599a6, steel: 0xc3c7d1, white: 0xeceef3, red: 0xc62f36, orange: 0xfab387, blue: 0x89b4fa };
const INST = new Map(Object.values(rig.audio_setups).map(({ model, inputs }) => [model, inputs.findIndex(({ socket }) => socket.includes('INST')) + 1]));
// What each kind of item looks like: pieces with their colours, then how rough and how much like metal the whole is.
const SHAPES = {
  combo: ({ wide_mm: w }) => {   // XLR and 6.35 mm in one
    const r = w / 2, ear = [-10.1, 11.6], ink = 0x31333c;
    return [[[brick(30.8, 8, 1.4, 0, 0, 0, Math.atan2(ear[1], ear[0])), ink], ...[1, -1].map((s) => [rod(4.2, 1.4, s * ear[0], s * ear[1], 0, { segments: 16 }), ink]),
      [rod(r + 0.9, 1.4), ink], [rod(r, 0.6, 0, 0, 1.4), INK.black], [rod(r - 1.9, 0.1, 0, 0, 2 - 0.05), 0x3b3e49],
      ...[1, -1].map((s) => [rod(1.8, 0.5, s * ear[0], s * ear[1], 1.4, { segments: 12 }), INK.steel]),
      [brick(7, 2.6, 0.12, 0, r - 2.6, 1.95), INK.black], [rod(4.3, 0.12, 0, -0.8, 1.98), INK.black], ...[[-4.3, -0.8], [4.3, -0.8], [0, -5.1]].map(([x, y]) => [rod(1.5, 0.14, x, y, 1.98, { segments: 12 }), INK.black])], 0.5, 0.25];
  },
  jack: ({ wide_mm: w }) => [[[rod(w / 2, OUT.jack), INK.steel], [rod(w / 2 - 1, 0.05, 0, 0, OUT.jack), 0x60636e], [rod(3.3, 0.1, 0, 0, OUT.jack), INK.black]], 0.35, 0.6],
  minijack: ({ wide_mm: w }) => [[[rod(w / 2, OUT.minijack), INK.steel], [rod(1.8, 0.1, 0, 0, OUT.minijack), INK.black]], 0.35, 0.6],
  rca: ({ wide_mm: w, name }) => [[[rod(w / 2, OUT.rca), INK.steel], [rod(w / 2 - 0.9, 0.1, 0, 0, OUT.rca), /_r$|[24]_rca/.test(name) ? INK.red : INK.white], [rod(1.7, 0.14, 0, 0, OUT.rca, { segments: 12 }), INK.black]], 0.3, 0.6],
  xlr: ({ wide_mm: w }) => [[[rod(w / 2, 0.9), INK.steel], [rod(w / 2 - 2.2, 0.2, 0, 0, 0.9), INK.black], ...[[-3.6, 1], [3.6, 1], [0, -3.2]].map(([x, y]) => [rod(1.2, OUT.xlr - 1.1, x, y, 1.1, { segments: 10 }), INK.steel]),
    ...[1, -1].map((s) => [rod(2.6, 0.8, -9.8 * s, 9.7 * s, 0, { segments: 14 }), INK.steel])], 0.35, 0.5],
  din: ({ wide_mm: w }) => [[[rod(w / 2, 0.8), INK.steel], [rod(w / 2 - 1.8, 0.2, 0, 0, 0.8), INK.black], [brick(2.6, 1.8, 0.24, 0, 4.4, 0.8), INK.steel],
    ...[-90, -45, 0, 45, 90].map((a) => [rod(0.6, 0.26, 3.3 * Math.sin(a * Math.PI / 180), 0.4 - 3.3 * Math.cos(a * Math.PI / 180), 0.8, { segments: 8 }), INK.steel])], 0.35, 0.5],
  dc: ({ wide_mm: w, high_mm: h }) => [[[brick(w, h, OUT.dc), 0x6f727d], [rod(2.9, 0.1, 0, 0.8, OUT.dc, { segments: 18 }), INK.black], [rod(1, 0.2, 0, 0.8, OUT.dc, { segments: 10 }), INK.steel]], 0.5, 0.2],
  usb_b: ({ wide_mm: w, high_mm: h }) => [[[brick(w, h, OUT.usb_b), INK.steel], [brick(w - 3, h - 2.7, 0.1, 0, 0, OUT.usb_b), INK.black], [brick(w - 6, 3, 0.2, 0, 0.1, OUT.usb_b), INK.white]], 0.35, 0.6],
  optical: ({ wide_mm: w, high_mm: h }) => [[[brick(w, h, OUT.optical), INK.dark], [brick(w - 3, h - 3, 0.1, 0, 0, OUT.optical), 0x3a3d48]], 0.5, 0.05],
  // The pointer shows the lowest setting, as in the maker's drawing.
  knob: ({ wide_mm: w }) => [[[rod(w / 2, OUT.knob - 2.5), 0x191a20], [rod(w / 2, 2.4, 0, 0, OUT.knob - 2.5, { end: w / 2 - 0.9 }), 0x2a2c35], [brick(0.9, 3.6, 0.1, -1.7, -2.9, OUT.knob - 0.1, -0.52), INK.white]], 0.6, 0.1],
  wheel: ({ wide_mm: w, high_mm: h }) => [[[new THREE.CylinderGeometry(w / 2, w / 2, h, 36).translate(0, 0, OUT.wheel - w / 2), INK.dark]], 0.8, 0],
  button: ({ wide_mm: w, high_mm: h, name }, spec) => {
    const inst = name === `line_inst${INST.get(spec.name)}`;   // pressed in: the piezo's input
    return [[[brick(w, h, inst ? 1.2 : OUT.button), inst ? INK.orange : INK.grey], [brick(w + 1, h + 1, 0.15), INK.black]], 0.55, 0.05];
  },
  slide: ({ wide_mm: w, high_mm: h }) => [[[brick(w / 2, h - 0.6, OUT.slide, -w / 4 + 0.3), INK.white], [brick(w, h, 0.3), INK.black]], 0.5, 0.05],   // off
  light: ({ wide_mm: w, high_mm: h, name }) => [[[h ? brick(w, h, OUT.light) : rod(w / 2, OUT.light), name === 'power' ? INK.blue : name.startsWith('phantom') || name.startsWith('clip') ? 0x5a2329 : 0x2f4a35]], 0.4, 0, name === 'power' ? { emissive: INK.blue, emissiveIntensity: 1.2 } : {}],
  lock: ({ wide_mm: w, high_mm: h }) => [[[slab(w, h, h / 2 - 0.05, OUT.lock), INK.black]], 0.8, 0],
  screw: ({ wide_mm: w }) => [[[rod(w / 2, OUT.screw, 0, 0, 0, { segments: 18 }), INK.steel], ...[0.4, 0.4 + Math.PI / 2].map((a) => [brick(3.4, 0.8, 0.05, 0, 0, OUT.screw, a), INK.black])], 0.35, 0.7],
  cable: ({ wide_mm: w }) => [[[rod(w / 2 + 0.8, OUT.cable, 0, 0, 0, { end: w / 2 + 0.2, segments: 16 }), INK.dark]], 0.8, 0]
};
// Put an item on a face, with its middle at (x, y) there. Its mesh carries the item's name for the browser checks.
function place(face, item, x, y, spec) {
  const [pieces, roughness, metalness, extra] = SHAPES[item.kind](item, spec), mesh = fused(face, pieces, roughness, metalness, extra);
  mesh.position.set(x, y, 0);
  mesh.name = item.name;
  return mesh;
}

// The print on a face: one see-through picture over all of it. *draw* gets a canvas measured in millimetres from its top left corner.
function print(face, w, h, z, draw) {
  const canvas = document.createElement('canvas'), k = Math.min(12, 4000 / w);
  canvas.width = Math.round(w * k); canvas.height = Math.round(h * k);
  const ctx = canvas.getContext('2d');
  ctx.scale(k, k); ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  draw(ctx, (text, x, y, size = 2.1, colour = '#e6e9ef', style = '700', most = undefined) => { ctx.fillStyle = colour; ctx.font = `${style} ${size}px Inter, sans-serif`; ctx.fillText(text, x, y, most); });
  const texture = new THREE.CanvasTexture(canvas); texture.anisotropy = 8; texture.colorSpace = THREE.SRGBColorSpace;
  const sheet = add(face, new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: texture, transparent: true, depthWrite: false }), 0, 0, z);
  sheet.name = 'print';
  return sheet;
}
// Where the words beside an item go: across and down from its middle.
const WORDS = {
  combo: () => [0, 16.4], knob: ({ name }) => (/^(phones|mix)/.test(name) ? [0, -8.4] : [0, 8.8]), button: () => [0, -5], light: () => [0, -2.5], usb_b: () => [0, -7.4], dc: () => [0, -7], din: () => [0, 10.6], slide: () => [0, -4.3], xlr: () => [0, 13.2],
  jack: ({ name }) => (/^output/.test(name) ? [0, -7.6] : [name.startsWith('play') ? (/[12]/.test(name) ? -9 : 9) : 8, -4])
};

// A box of the U-PHORIA kind: a metal case with a plastic front, four feet, and sockets on both faces.
function phoria(key) {
  const spec = BOXES[key], [w, d, h] = spec.size_mm, body = spec.body_high_mm, foot = spec.foot_high_mm, frame = 6, middle = foot + body / 2;
  const root = group(world), title = `U-PHORIA ${spec.name.split(' ')[1]}`;
  const shell = add(root, slab(w, body, spec.corner_mm, d - frame), mat(INK.case, 0.5, 0.45), 0, middle, -d / 2);
  shell.name = 'body';
  add(root, slab(w, body, spec.corner_mm, frame - 0.3), mat(INK.rim, 0.4, 0.35), 0, middle, d / 2 - frame);
  add(root, slab(w - 2 * spec.rim_mm, body - 2 * spec.rim_mm, spec.corner_mm - spec.rim_mm, 0.3), mat(INK.panel, 0.55, 0.25), 0, middle, d / 2 - 0.3);
  // How far the feet sit from the front and the rear is a guess.
  const [left, right] = spec.foot_mm;
  [left - w / 2, w / 2 - right].forEach((x) => [-1, 1].forEach((side) => { cylinder(root, spec.foot_wide_mm / 2, foot, mat(0x11111b, 0.9), x, foot / 2, side * (d / 2 - 16)).name = 'foot'; }));
  const faces = Object.fromEntries(['front', 'rear'].map((side) => {
    const face = group(root, 0, middle, (side === 'front' ? 1 : -1) * d / 2);
    face.name = side;
    if (side === 'rear') face.rotation.y = Math.PI;   // x to the right for whoever looks at it
    spec.faces[side].forEach((item) => place(face, item, item.x_mm - w / 2, body / 2 - item.y_mm, spec));
    print(face, w, body, 0.1, (ctx, words) => {
      words(title, side === 'front' ? 35 : 34, side === 'front' ? 4.9 : 6, 4.2, '#e6e9ef', '600');
      ctx.strokeStyle = '#c9ccd6'; ctx.lineWidth = 0.3;
      (spec.lines[side] ?? []).forEach(([x, y0, y1]) => { ctx.beginPath(); ctx.moveTo(x, y0); ctx.lineTo(x, y1); ctx.stroke(); });
      spec.faces[side].filter(({ label: text }) => text).forEach((item) => {
        const [across, down] = WORDS[item.kind](item), size = item.kind === 'light' ? 1.7 : item.kind === 'button' ? 1.75 : 2.1;
        const inst = item.name === `line_inst${INST.get(spec.name)}` || item.name === `input${INST.get(spec.name)}`;
        words(item.label, item.x_mm + across, item.y_mm + down, size, inst ? '#fab387' : undefined, undefined, item.kind === 'button' && spec.faces.front.includes(item) ? (item.name === 'monitor' ? 14 : 10.5) : undefined);
        if (item.kind === 'slide') { words('OFF', item.x_mm - 7.6, item.y_mm, 1.8); words('ON', item.x_mm + 7.3, item.y_mm, 1.8); }
      });
    });
    return [side, face];
  }));
  return { spec, root, shell, faces, w, d, h, body, foot };
}
// A 6.35 mm plug in each input, one conductor above the other at its end.
const jackLong = PLUGS.jack.outside_mm, jackWide = PLUGS.jack.diameter_mm / 2;
function jackPlugs({ spec, root, w, d, h }, name) {
  const plugs = group(root, 0, 0, d / 2 + OUT.combo);
  spec.faces.front.filter(({ kind }) => kind === 'combo').forEach((item, i) => {
    const x = item.x_mm - w / 2, y = h - item.y_mm, plug = fused(plugs, [[rod(jackWide, 30, 0, 0, 4), 0x2b2d38], [rod(jackWide, 4), INK.steel], [rod(jackWide, 14, 0, 0, 34, { end: 4.4 }), 0x2b2d38], [rod(3.4, jackLong - 48, 0, 0, 48, { segments: 16 }), INK.black]], 0.45, 0.2);
    plug.position.set(x, y, 0);
    plug.name = item.name;
    pin(`${name}.in${i + 1}_tip`, plugs, x, y + PAIR, jackLong);
    pin(`${name}.in${i + 1}_sleeve`, plugs, x, y - PAIR, jackLong);
  });
  registerComp(plugs, 'jack_plugs');
}
// The USB-B plug on the rear, and where its cable starts. The plug's own size is on no drawing that we could open.
const USB_PLUG = 30;
function usbPlug({ spec, faces, w, body }, name) {
  const { x_mm: x, y_mm: y } = spec.faces.rear.find(({ kind }) => kind === 'usb_b'), at = [x - w / 2, body / 2 - y];
  const plug = fused(faces.rear, [[slab(12, 11, 2, 22), 0x313244], [rod(3.4, USB_PLUG - 22, 0, 0, 22, { end: 2.8, segments: 14 }), INK.dark]], 0.6, 0.05);
  plug.position.set(...at, OUT.usb_b);
  registerComp(plug, 'usb_audio');
  pin(`${name}.USB`, faces.rear, ...at, OUT.usb_b + USB_PLUG);
}

// --- One box: Behringer UMC404HD ---
const four = phoria('umc404hd');
export const umc = four.root, umcBody = four.shell;
jackPlugs(four, 'umc'); usbPlug(four, 'umc');
registerComp(umc, 'umc404hd');
addAnchor('umc404hd', umcBody, 60, four.body / 2, 60);

// --- Two inputs: Behringer UMC202HD ---
const two = phoria('umc202hd');
export const umc202 = two.root, umc202Body = two.shell;
jackPlugs(two, 'umc202'); usbPlug(two, 'umc202');
registerComp(umc202, 'umc202hd');
addAnchor('umc202hd', umc202Body, 40, two.body / 2, 60);

// --- Small box: Behringer UCA222. It lies with its RCA sockets towards +Z, so it is read from the other side. ---
const small = BOXES.uca222, [ucaW, ucaD, ucaH] = small.size_mm, ucaDeep = small.body_deep_mm;
export const uca = group(world);
const own = group(uca);   // as the maker draws it: the RCA sockets away from you
own.rotation.y = Math.PI;
const back = ucaDeep - ucaD / 2;   // from the middle of the whole box, sockets included, to the case's rear edge
export const ucaBody = add(own, slab(ucaW, ucaDeep, small.corner_mm, ucaH, 1.6).rotateX(-Math.PI / 2), mat(0xa3202f, 0.42, 0.35), 0, 0, ucaDeep / 2 - back);
ucaBody.name = 'body';
{
  const place3 = { rear: [0, -back, Math.PI], front: [0, ucaD / 2, 0], left: [-ucaW / 2, 0, -Math.PI / 2] };
  Object.entries(place3).forEach(([side, [x, z, turn]]) => {
    const face = group(own, x, 0, z);
    face.name = side; face.rotation.y = turn;
    small.faces[side].forEach((item) => {
      const at = side === 'left' ? item.x_mm - back : (side === 'rear' ? -1 : 1) * (item.x_mm - ucaW / 2);
      const mesh = place(face, item, at, ucaH - item.y_mm, small);
      if (item.kind === 'cable') { registerComp(mesh, 'usb_audio'); pin('uca.USB', face, at, ucaH - item.y_mm, OUT.cable); }
    });
  });
  const top = group(own, 0, ucaH, ucaDeep / 2 - back);
  top.name = 'top'; top.rotation.x = -Math.PI / 2;
  small.faces.top.forEach((item) => place(top, item, item.x_mm - ucaW / 2, ucaDeep / 2 - item.y_mm, small));
  print(top, ucaW, ucaDeep, 0.1, (ctx, words) => {
    ctx.fillStyle = '#1a1b22'; ctx.strokeStyle = '#e6e9ef'; ctx.lineWidth = 0.5;
    ctx.beginPath(); ctx.ellipse(ucaW / 2, 22, 38, 8, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    words('U-CONTROL UCA222', ucaW / 2, 22.2, 5.4, '#e6e9ef', '600');
    const [, inL, inR, outL, outR] = small.faces.rear.map(({ x_mm: x }) => x);
    words('MONITOR', 16.8, 7.4, 2.2); words('OFF - ON', 16.8, 4.4, 2.2);
    [[inL, inR, 'INPUT'], [outL, outR, 'OUTPUT']].forEach(([l, r, text]) => { words('L', l, 4, 2.4); words('R', r, 4, 2.4); words(text, (l + r) / 2, 8, 2.4); });
    small.faces.front.forEach(({ x_mm: x, label: text }) => words(text, x, 46.6, 2.2));
    words('USB', 17.5, 36.2, 2.2);
  });
}
const rca = group(uca), rcaLong = PLUGS.rca.outside_mm, rcaWide = PLUGS.rca.diameter_mm / 2;
[['left', 'input_l', INK.white], ['right', 'input_r', 0xd32f2f]].forEach(([name, socket, colour]) => {
  const item = small.faces.rear.find((i) => i.name === socket), x = ucaW / 2 - item.x_mm, y = ucaH - item.y_mm, z = back + 0.2;   // pushed on, up to the case
  const plug = fused(rca, [[rod(rcaWide, 17, 0, 0, 6), colour], [rod(rcaWide, 6), INK.steel], [rod(rcaWide, 6, 0, 0, 23, { end: 3 }), colour], [rod(2.4, rcaLong - 29, 0, 0, 29, { segments: 14 }), INK.black]], 0.45, 0.1);
  plug.position.set(x, y, z);
  plug.name = socket;
  pin(`uca.${name}`, rca, x, y + PAIR, z + rcaLong);
  pin(`uca.${name}_gnd`, rca, x, y - PAIR, z + rcaLong);
});
registerComp(rca, 'rca_plugs');
registerComp(uca, 'uca222');
addAnchor('uca222', ucaBody, 0, ucaH / 2, 0);

// The 3.5 mm plug that carries the phone's sound out of the Lightning adapter.
export function plug35(parent, name, part, ends) {
  facing(cylinder(parent, 4, 18, mat(0x181825, 0.6), 0, 0, 9, 20));
  facing(cylinder(parent, 2, 6, mat(0x11111b, 0.8), 0, 0, 21, 12));
  facing(cylinder(parent, 1.75, 6, metal(0xcdd6f4), 0, 0, -3, 16));
  ends.forEach(([end, x, y]) => pin(`${name}.${end}`, parent, x, y, 24));
  registerComp(parent, part);
}
export const phonePlug = group(adapterSocket, 0, 0, rig.adapter.body_mm / 2);
plug35(phonePlug, 'phone_plug', 'phone_lead', [['tip', 1.5, PAIR], ['ring', -1.5, PAIR], ['sleeve', 0, -PAIR]]);
addAnchor('phone_lead', phonePlug, 0, 3, 8);

// R8 and R9 mix the phone's left and right into one channel, on a small board in a tray of its own.
// The phone's lead plugs in on the -Z side; the mixed sound leaves on the +X side. With the UMC202HD the sync pulse
// joins the mix through a socket of its own on the +Z side, as far from the phone's as the board allows.
export const mixer = group(world);
perfboard(mixer);
const onMixer = group(mixer, 0, BOARD_TOP, 0);
[['r8', -5.08], ['r9', 5.08]].forEach(([name, z]) => {
  registerComp(resistor(onMixer, -5.08, 5.08, z, 2), name);
  label(onMixer, `${name.toUpperCase()} 1k`, 8, 2.2, 0, 0.1, z - 3.2);
  leg(`${name}.1`, mixer, -5.08, z); leg(`${name}.2`, mixer, 5.08, z);
});
const mixerJack = group(onMixer, 0, 0, -14);
box(mixerJack, 11, 9, 10, mat(0x181825, 0.6), 0, 4.5, 0);
facing(cylinder(mixerJack, 3.6, 1.4, metal(0xc0c5ce), 0, 4.5, -5.5, 20));
export const mixerSync = group(onMixer, 0, 0, 14);   // the socket and its label
box(mixerSync, 11, 9, 10, mat(0x45475a, 0.6), 0, 4.5, 0);
facing(cylinder(mixerSync, 3.6, 1.4, metal(0xc0c5ce), 0, 4.5, 5.5, 20));
label(mixerSync, 'SYNC', 9, 2.4, 0, 9.1, 0, '#f9e2af');
label(mixerJack, 'PHONE', 9, 2.4, 0, 9.1, 0, '#a6e3a1');
registerComp(mixerJack, 'mixer_jack');
registerComp(mixerSync, 'mixer_sync_jack');
leg('mixer_sync.tip', mixer, -7.62, 12.7); leg('mixer_sync.sleeve', mixer, 7.62, 12.7);
leg('mixer_in.tip', mixer, -7.62, -12.7); leg('mixer_in.ring', mixer, -10.16, -10.16); leg('mixer_in.sleeve', mixer, 7.62, -12.7);
leg('mixer.gnd', mixer, 10.16, 10.16);
registerComp(mixer, 'mixer_board');
addAnchor('mixer_board', onMixer, 0, 3, 5);

const mixerPlug = group(mixer, 0, BOARD_TOP + 4.5, -20.4);
mixerPlug.rotation.y = Math.PI;
plug35(mixerPlug, 'mixer_plug', 'phone_lead', [['tip', -1.5, PAIR], ['ring', 1.5, PAIR], ['sleeve', 0, -PAIR]]);
// The sync lead's other plug, which goes into the mixer.
export const mixerSyncPlug = group(mixer, 0, BOARD_TOP + 4.5, 20.4);
plug35(mixerSyncPlug, 'mixer_sync_plug', 'sync_lead', [['tip', 0, PAIR], ['sleeve', 0, -PAIR]]);
