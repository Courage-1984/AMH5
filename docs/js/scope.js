// Runs the simulated events and draws the oscilloscope. Not real capture data.
import { rig } from './data.js';
import { state } from './state.js';
import { Recorder, fingerHeight } from './signals.js';
import { laptopScreenCtx, laptopScreenTex } from './textures.js';
import { lraMat } from './phone.js';
import { fingerGroup, setFingerHeight } from './rig.js';

const sim = rig.simulation;
export const recorder = new Recorder(sim, rig.sensors[rig.default_sensor].odr_hz, rig.piezo_audio.sample_rate_hz);
const memsCanvas = document.getElementById('mems-scope'), piezoCanvas = document.getElementById('piezo-scope');
const memsReadout = document.getElementById('mems-readout'), piezoReadout = document.getElementById('piezo-readout');

const READOUT = {
  sync: 'SYNC TAP | broadband', click: `${sim.click_hz} Hz | Taptic click (X)`,
  typing: 'Typing: Z strike → X click', music: `~${sim.click_hz} Hz | Music Haptics burst`
};
export function triggerPulse(type) {
  if (type === 'typing' && state.rig !== 'cradle') return;   // the note beside the button says why
  recorder.start(type);
  piezoReadout.textContent = READOUT[type];
}
['click', 'typing', 'sync', 'music'].forEach((type) =>
  document.getElementById(`btn-${type}`).addEventListener('click', () => triggerPulse(type)));

// Advance the simulation; returns the phone's visible shake in mm. The shake is slowed
// down on purpose: a 150 Hz movement cannot be seen at screen refresh rates.
export function stepSimulation(dt) {
  const wasActive = recorder.event !== null;
  recorder.step(dt, state.rig === 'desk');
  const { event } = recorder;
  if (wasActive && !event) piezoReadout.textContent = 'Idle';
  setFingerHeight(event?.type === 'typing' ? fingerHeight(recorder.age, sim) : 30);
  fingerGroup.visible = event?.type === 'typing';
  lraMat.emissiveIntensity = event ? 1.6 : 0.8;
  if (!event) return { x: 0, y: 0, z: 0 };
  const contact = event.type === 'typing' ? sim.finger_contact_s : 0;
  const t = recorder.age - contact;
  const level = t < 0 ? 0 : event.type === 'music' ? 1 : Math.exp(-t * 14);
  const swing = 0.7 * level * Math.sin(t * 90);
  return { x: event.type === 'sync' ? 0 : swing, y: event.type === 'click' || event.type === 'music' ? 0 : swing * 0.5, z: 0 };
}
export const isActive = () => recorder.event !== null;

// Draw a ring buffer as one min–max bar per pixel column, so no peak is lost.
function trace(ctx, ring, count, colour, range) {
  const { width, height } = ctx.canvas, n = ring.length, mid = height / 2, scale = (height * 0.45) / range;
  ctx.fillStyle = colour;
  for (let px = 0; px < width; px++) {
    let lo = Infinity, hi = -Infinity;
    for (let i = Math.floor((px * n) / width), end = Math.max(i + 1, Math.floor(((px + 1) * n) / width) + 1); i < end && i < n; i++) {
      const v = ring[(count + i) % n];   // the oldest sample is at the write position
      if (v < lo) lo = v; if (v > hi) hi = v;
    }
    ctx.fillRect(px, mid - hi * scale, 1, Math.max(1.2, (hi - lo) * scale));
  }
}
function axes(ctx, range, unit) {
  const { width, height } = ctx.canvas;
  ctx.fillStyle = '#0b0b12'; ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = 'rgba(69, 71, 90, 0.5)';
  for (let i = 1; i < 5; i++) ctx.fillRect((i * width) / 5, 0, 1, height);
  ctx.fillRect(0, height / 2, width, 1);
  ctx.fillStyle = '#7f849c'; ctx.font = '9px monospace';
  ctx.textAlign = 'left'; ctx.fillText(`±${range}${unit}`, 3, 9);
  ctx.textAlign = 'right'; ctx.fillText(`${(sim.scope_window_s * 1000) / 5} ms/div`, width - 3, 9);
  ctx.textAlign = 'left';
}

const memsCtx = memsCanvas.getContext('2d'), piezoCtx = piezoCanvas.getContext('2d');
const RIG_LABEL = { cradle: 'CRADLE', foam: 'MODE 1', desk: 'DESK: BAD' };
export function drawScopes() {
  const [x, y, z] = recorder.mems;
  axes(memsCtx, 3, ' g');
  trace(memsCtx, y, recorder.memsCount, '#6c7086', 3);
  trace(memsCtx, z, recorder.memsCount, '#89b4fa', 3);
  trace(memsCtx, x, recorder.memsCount, '#f38ba8', 3);
  axes(piezoCtx, 3, ' a.u.');
  trace(piezoCtx, recorder.piezo, recorder.piezoCount, '#fab387', 3);
  memsReadout.textContent = `Peak: ${recorder.peak().toFixed(2)} g`;

  const lx = laptopScreenCtx;
  lx.fillStyle = '#11111b'; lx.fillRect(0, 0, 512, 320);
  lx.fillStyle = '#181825'; lx.fillRect(0, 0, 512, 34);
  lx.fillStyle = '#cdd6f4'; lx.font = 'bold 14px monospace';
  lx.fillText('AMH5 DUAL-STREAM LOGGER  //  SIMULATED', 16, 22);
  lx.fillStyle = state.rig === 'desk' ? '#f38ba8' : '#a6e3a1';
  lx.fillText(RIG_LABEL[state.rig], 400, 22);
  lx.drawImage(memsCanvas, 16, 54, 480, 108);
  lx.drawImage(piezoCanvas, 16, 182, 480, 108);
  laptopScreenTex.needsUpdate = true;
}
