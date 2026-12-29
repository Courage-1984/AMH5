// The circuit drawings, generated from the same netlist as the 3D wires.
const DRAWINGS = [
  ['path-a-mems-spi', 'Accelerometer'], ['audio-small-box', 'Small box'], ['audio-one-box', 'One box'], ['buttons-and-sync', 'Buttons'],
  ['path-b-piezo-audio', 'Piezo'], ['path-c-piezo-adc', 'Path C'], ['sensor-placement', 'Sensor placement']
];
import { COMPONENT_DB } from './components.js';

const $ = (id) => document.getElementById(id);
const tabs = $('diagram-tabs');
let current = DRAWINGS[0][0];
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
  $('diagram-image').alt = `Circuit drawing: ${title}`;
  $('diagram-file').href = `diagrams/${file}.svg`;
  tabs.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.drawing === file)));
  $('diagram-frame').scrollTo(0, 0);
}
export function openDiagram(file) {
  show(file || current);
  if (!$('diagrams').open) $('diagrams').showModal();
}
// The drawing that shows a part, or null for parts without wiring.
export function drawingFor(id, setup) {
  const audio = setup === 'one_box' ? 'audio-one-box' : 'audio-small-box';
  if (id === 'taptic') return 'sensor-placement';
  if (id === 'lightning_adapter' || id === 'laptop') return audio;
  if (id === 'piezo' || id === 'mount_tape') return 'sensor-placement';
  const { path } = COMPONENT_DB[id];   // the hub and its plugs lead to the accelerometer's drawing
  return { A: 'path-a-mems-spi', B: setup === 'one_box' ? audio : 'path-b-piezo-audio', C: 'path-c-piezo-adc', S: 'buttons-and-sync', P: audio }[path] ?? null;
}
