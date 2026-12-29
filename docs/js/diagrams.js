// The circuit drawings, generated from the same netlist as the 3D wires, and the phone's own drawings.
const DRAWINGS = [
  ['path-a-mems-spi', 'Accelerometer'], ['audio-two-input', 'UMC202HD'], ['audio-small-box', 'UCA222'], ['audio-one-box', 'UMC404HD'], ['buttons-and-sync', 'Buttons'],
  ['path-b-piezo-audio', 'Piezo'], ['path-c-piezo-adc', 'Path C'], ['sensor-placement', 'Sensor placement'],
  ['iphone-overview', 'Phone'], ['iphone-front', 'Phone front'], ['iphone-rear', 'Phone rear'], ['iphone-edges', 'Phone sides'], ['iphone-bottom', 'Phone bottom'],
  ['iphone-profiles', 'Phone corners'], ['iphone-zones', 'Keep-out zones'], ['iphone-cones', 'Keep-out cones']
];
import { COMPONENT_DB } from './components.js';
import { rig } from './data.js';
import { state } from './state.js';

const $ = (id) => document.getElementById(id);
const tabs = $('diagram-tabs');
let current = null;
tabs.replaceChildren(...DRAWINGS.map(([file, title]) => {
  const button = document.createElement('button');
  button.textContent = title; button.dataset.drawing = file;
  button.addEventListener('click', () => show(file));
  return button;
}));
function show(file) {
  current = file;
  const title = DRAWINGS.find(([name]) => name === file)[1];
  $('diagram-image').src = `diagrams/${file}.svg`;
  $('diagram-image').alt = `Drawing: ${title}`;
  $('diagram-file').href = `diagrams/${file}.svg`;
  tabs.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.drawing === file)));
  $('diagram-frame').scrollTo(0, 0);
  tabs.querySelector('[aria-pressed=true]').scrollIntoView({ block: 'nearest', inline: 'center' });
}
// Whether a drawing belongs to the build. Those of the other builds stay in the list, marked and at its end.
const drawingsNow = () => Object.values(rig.builds).find((b) => b.audio === state.audio && b.piezo_path === (state.paths.C ? 'C' : 'B'))?.drawings
  ?? ['path-a-mems-spi', `audio-${state.audio.replace('_', '-')}`, 'path-c-piezo-adc', 'buttons-and-sync'];
export function openDiagram(file) {
  const mine = drawingsNow(), circuits = new Set(Object.values(rig.builds).flatMap((b) => b.drawings));
  const buttons = [...tabs.children], other = (b) => circuits.has(b.dataset.drawing) && !mine.includes(b.dataset.drawing);
  buttons.forEach((b) => { b.classList.toggle('other', other(b)); b.title = other(b) ? 'Not in this build' : ''; });
  const place = (b) => (other(b) ? 100 : 0) + DRAWINGS.findIndex(([name]) => name === b.dataset.drawing);
  tabs.append(...buttons.sort((a, b) => place(a) - place(b)));
  if (!$('diagrams').open) $('diagrams').showModal();
  show(file || current || mine[1]);
}
// The drawing that shows a part, or null when there is none.
const PHONE_DRAWING = {
  phone: 'iphone-overview', phone_cameras: 'iphone-rear', phone_buttons: 'iphone-edges', sim_tray: 'iphone-edges', phone_port: 'iphone-bottom',
  phone_speaker: 'iphone-bottom', phone_mics: 'iphone-bottom', magsafe: 'iphone-zones', keep_outs: 'iphone-zones'
};
export function drawingFor(id, setup) {
  if (PHONE_DRAWING[id]) return PHONE_DRAWING[id];
  const audio = `audio-${setup.replace('_', '-')}`;
  if (id === 'taptic') return 'sensor-placement';
  if (id === 'lightning_adapter' || id === 'laptop') return audio;
  if (id === 'piezo' || id === 'mount_tape') return 'sensor-placement';
  const { path } = COMPONENT_DB[id];   // the hub and its plugs lead to the accelerometer's drawing
  return { A: 'path-a-mems-spi', B: setup === 'small_box' ? 'path-b-piezo-audio' : audio, C: 'path-c-piezo-adc', S: 'buttons-and-sync', P: audio }[path] ?? null;
}
