// The Diagrams window: every drawing in a grouped list, with a search box, and the chosen one beside it to zoom and move.
// The list comes from drawing_index() in drawings.py, through docs/data/drawings.json.
import { COMPONENT_DB } from './components.js';
import { drawings as GROUPS, rig } from './data.js';
import { buildNow, state } from './state.js';

const $ = (id) => document.getElementById(id);
const list = $('diagram-tabs'), frame = $('diagram-frame'), image = $('diagram-image'), find = $('diagram-find');
const ALL = GROUPS.flatMap((group) => group.drawings.map((d) => ({ ...d, group: group.title })));
const SCALE = { 'to scale': 'To scale', 'no scale': 'Not to scale', 'true size': 'Print it at 100 % on A4' };
let current = null;

// --- The list ---
const make = (tag, className, text = '') => { const el = document.createElement(tag); el.className = className; el.textContent = text; return el; };
const buttons = new Map(ALL.map((d) => {
  const button = make('button', '', d.title);
  button.dataset.drawing = d.file;
  button.addEventListener('click', () => { show(d.file); $('diagrams').classList.remove('picking'); });
  return [d.file, button];
}));
// The build that matches the choice, or the first with the same audio box for a mix of one's own.
export const buildKey = () => buildNow() ?? Object.keys(rig.builds).find((key) => rig.builds[key].audio === state.audio);
const mine = (d) => (!d.builds.length || d.builds.includes(buildKey())) && (!d.board || d.board === state.espBoard);
function drawList() {
  const words = find.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  const fits = (d) => words.every((word) => `${d.group} ${d.title} ${d.file}`.toLowerCase().includes(word));
  const rows = [];
  GROUPS.forEach(({ title }) => {
    const here = ALL.filter((d) => d.group === title && mine(d) && fits(d));
    if (here.length) rows.push(make('p', 'caption', title), ...here.map((d) => buttons.get(d.file)));
  });
  const others = ALL.filter((d) => !mine(d) && fits(d));
  if (others.length) rows.push(make('p', 'caption', 'Other builds and boards'), ...others.map((d) => buttons.get(d.file)));
  if (!rows.length) rows.push(make('p', 'caption', 'Nothing found'));
  ALL.forEach((d) => { const b = buttons.get(d.file); b.classList.toggle('other', !mine(d)); b.dataset.tip = mine(d) ? '' : d.board ? 'Another ESP32 board' : 'Not in this build'; });
  list.replaceChildren(...rows);
}
find.addEventListener('input', drawList);
$('diagram-pick').addEventListener('click', () => $('diagrams').classList.toggle('picking'));

// --- The drawing: *scale* pixels for each of its own, with its corner at *x, y* of the frame ---
const view = { scale: 1, x: 0, y: 0 };
const natural = () => [image.naturalWidth || 1240, image.naturalHeight || 800];
function place() {
  const [w, h] = natural().map((side) => side * view.scale), { clientWidth: fw, clientHeight: fh } = frame;
  // It never leaves the frame: a small one stays in the middle.
  view.x = w <= fw ? (fw - w) / 2 : Math.min(0, Math.max(fw - w, view.x));
  view.y = h <= fh ? (fh - h) / 2 : Math.min(0, Math.max(fh - h, view.y));
  Object.assign(image.style, { width: `${w}px`, height: `${h}px`, left: `${view.x}px`, top: `${view.y}px` });
  $('diagram-zoom').textContent = `${Math.round(view.scale * 100)} %`;
}
// All of it, or its full width where all of it would be too small to read.
function fit(whole = false) {
  const [w, h] = natural(), all = Math.min(frame.clientWidth / w, frame.clientHeight / h), wide = Math.min(1, frame.clientWidth / w);
  view.scale = whole || all > 0.62 ? all : Math.max(all, wide);
  view.x = view.y = 0;
  place();
}
function zoom(by, cx = frame.clientWidth / 2, cy = frame.clientHeight / 2) {
  const [w, h] = natural(), least = Math.min(frame.clientWidth / w, frame.clientHeight / h, 1) * 0.9, next = Math.min(8, Math.max(least, view.scale * by)), k = next / view.scale;
  view.x = cx - (cx - view.x) * k; view.y = cy - (cy - view.y) * k; view.scale = next;
  place();
}
image.addEventListener('load', () => fit());
frame.addEventListener('wheel', (e) => { e.preventDefault(); const r = frame.getBoundingClientRect(); zoom(Math.exp(-e.deltaY * 0.0015), e.clientX - r.left, e.clientY - r.top); }, { passive: false });
const held = new Map();   // the pointers that are down: one moves the drawing, two pinch it
frame.addEventListener('pointerdown', (e) => { frame.setPointerCapture(e.pointerId); held.set(e.pointerId, [e.clientX, e.clientY]); });
frame.addEventListener('pointermove', (e) => {
  if (!held.has(e.pointerId)) return;
  const before = [...held.values()], from = held.get(e.pointerId);
  held.set(e.pointerId, [e.clientX, e.clientY]);
  if (before.length === 1) { view.x += e.clientX - from[0]; view.y += e.clientY - from[1]; place(); return; }
  const after = [...held.values()], apart = ([a, b]) => Math.hypot(a[0] - b[0], a[1] - b[1]), r = frame.getBoundingClientRect();
  zoom(apart(after) / Math.max(1, apart(before)), (after[0][0] + after[1][0]) / 2 - r.left, (after[0][1] + after[1][1]) / 2 - r.top);
});
['pointerup', 'pointercancel'].forEach((name) => frame.addEventListener(name, (e) => held.delete(e.pointerId)));
$('diagram-in').addEventListener('click', () => zoom(1.35));
$('diagram-out').addEventListener('click', () => zoom(1 / 1.35));
$('diagram-fit').addEventListener('click', () => fit(true));
new ResizeObserver(() => { if ($('diagrams').open) place(); }).observe(frame);
$('diagrams').addEventListener('keydown', (e) => {
  if (e.target === find || e.ctrlKey || e.metaKey || e.altKey) return;
  const act = { '+': () => zoom(1.35), '=': () => zoom(1.35), '-': () => zoom(1 / 1.35), 0: () => fit(true), ArrowRight: () => step(1), ArrowLeft: () => step(-1) }[e.key];
  if (act) { e.preventDefault(); act(); }
});
function step(by) {
  const shown = [...list.querySelectorAll('button')].map((b) => b.dataset.drawing);
  if (shown.length) show(shown[(shown.indexOf(current) + by + shown.length) % shown.length]);
}

function show(file) {
  current = file;
  const { title, scale } = ALL.find((d) => d.file === file);
  image.src = `diagrams/${file}.svg`; image.alt = `Drawing: ${title}`;
  $('diagram-file').href = `diagrams/${file}.svg`;
  $('diagram-name').textContent = title; $('diagram-scale').textContent = SCALE[scale];
  buttons.forEach((b, key) => b.setAttribute('aria-pressed', String(key === file)));
  buttons.get(file).scrollIntoView({ block: 'nearest' });
  if (image.complete) fit();
}
export function openDiagram(file) {
  find.value = '';
  drawList();
  $('diagrams').classList.remove('picking');
  if (!$('diagrams').open) $('diagrams').showModal();
  show(file || current || `connect-${buildKey()}`);
  if (!file) find.focus({ preventScroll: true });
}

// --- Which drawing shows a part ---
const print = (key) => `print-${key.replaceAll('_', '-')}`;
const MIXER = { two_input: 'board-mixer-umc202hd', small_box: 'board-mixer-uca222', one_box: 'board-mixer-umc202hd' };
const OWN = {
  foam: 'rig-foam', adapter_rest: 'rig-foam', cradle_vents: print('phone_cradle'), cradle_feet: 'part-fixings', module_foam: 'part-fixings', cable_clips: print('electronics_base'),
  cradle_pads: 'part-foam', cradle_bumpers: 'part-foam', adapter_saddle: 'part-foam', arm_foot: 'part-foam', card_holder: print('card_tray'),
  hub_breadboard: 'part-breadboards', breadboard: 'part-breadboards', hub_jumpers: 'board-hub-breadboard', control_board: 'board-sync', pod_board: 'board-pod', pathc_circuit: 'board-path-c',
  sensor_connector: 'part-sockets', pod_plug: 'part-sockets', sync_socket: 'part-sockets', mixer_jack: 'part-sockets', mixer_sync_jack: 'part-sockets', pathc_plug: 'part-sockets',
  button_sync: 'part-small', button_mark: 'part-small', status_led: 'part-small', jack_plugs: 'part-plugs', rca_plugs: 'part-plugs', trs_plug: 'part-plugs', soundcard: 'part-soundcard', lightning_adapter: 'part-adapter',
  mems: 'sensor-board', piezo: 'sensor-piezo', mount_tape: 'sensor-placement', taptic: 'sensor-placement',
  umc202hd: 'umc202hd-front', umc404hd: 'umc404hd-front', uca222: 'uca222-top',
  phone: 'iphone-overview', phone_cameras: 'iphone-rear', phone_buttons: 'iphone-edges', sim_tray: 'iphone-edges', phone_port: 'iphone-bottom',
  phone_speaker: 'iphone-bottom', phone_mics: 'iphone-bottom', magsafe: 'iphone-zones', keep_outs: 'iphone-zones',
  ...Object.fromEntries(Object.entries(rig.prints).map(([key, { part }]) => [part, print(key)]))
};
const LEADS = ['phone_lead', 'sync_lead', 'piezo_lead', 'pod_lead', 'wires_audio', 'usb_audio', 'usb_cable'];
const ESP32 = { esp32: '', esp32_usb: '', esp32_uart: '', esp32_5v: '', esp32_tray: 'tray-', board_hooks: 'tray-' };
// Which small board a part stands on, by the layouts in config.py.
const boardOfPart = Object.fromEntries(Object.entries(rig.boards).flatMap(([key, { parts }]) => Object.keys(parts).map((name) => [name === 'c1' ? 'cap_1uf' : name, key])));
// The drawing with a part's own sizes, or null when it has none: the desk, the cloth and the laptop.
export function drawingFor(id) {
  if (Object.hasOwn(ESP32, id)) return `esp32-${ESP32[id]}${state.espBoard}`;   // the chosen board's own
  if (LEADS.includes(id)) return `leads-${buildKey()}`;
  if (OWN[id]) return OWN[id];
  if (id === 'sensor_hub' || boardOfPart[id] === 'hub') return `board-hub-${state.hubBuild}`;
  if (id === 'mixer_board' || boardOfPart[id] === 'mixer') return MIXER[state.audio];
  if (boardOfPart[id]) return `board-${boardOfPart[id].replace('_', '-')}`;
  return /^wires?_/.test(id) ? 'leads-sensors' : null;
}
// The circuit that a part belongs to, or null.
export function circuitFor(id) {
  const audio = `audio-${state.audio.replace('_', '-')}`, { path } = COMPONENT_DB[id];
  if (id === 'laptop') return `connect-${buildKey()}`;
  if (/^(umc|uca)/.test(id) || ['lightning_adapter', 'jack_plugs', 'rca_plugs'].includes(id)) return audio;
  if (id === 'piezo') return state.paths.C ? 'path-c-piezo-adc' : state.audio === 'small_box' ? 'path-b-piezo-audio' : audio;
  return { A: 'path-a-mems-spi', B: state.audio === 'small_box' ? 'path-b-piezo-audio' : audio, C: 'path-c-piezo-adc', S: 'buttons-and-sync', P: audio }[path] ?? null;
}
