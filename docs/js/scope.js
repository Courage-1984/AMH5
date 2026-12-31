// Runs the simulated events and draws the traces. Not real capture data.
import { rig } from './data.js';
import { audioSetup, partShown, phoneAside, reducedMotion, state } from './state.js';
import { invalidate } from './stage.js';
import { DURATION, Recorder, eventAt, fingerHeight, litFor, phaseAt, signalsAt } from './signals.js';
import { laptopScreenCtx, laptopScreenTex } from './textures.js';
import { brassDisc, lraMat, lraMesh, memsBoard, showScreen } from './phone.js';
import { fingerGroup, setFingerHeight } from './rig.js';
import { caps } from './controls.js';
import { SWING, feelArrows, moveWeight, stepVibration, vibrating } from './vibration.js';

const sim = rig.simulation;
export const recorder = new Recorder(sim, rig.sensors[rig.default_sensor].odr_hz, rig.piezo_audio.sample_rate_hz);
const $ = (id) => document.getElementById(id);
const mini = $('mini-scope'), memsCanvas = $('mems-scope'), piezoCanvas = $('piezo-scope'), phoneCanvas = $('phone-scope');

const TAIL = 0.12;        // seconds recorded after an event, so that its end is on the trace
let tail = 0;
export const isActive = () => recorder.event !== null || tail > 0;
let lit = null;           // the event whose signals run along the wires, and its age: { type, t }
export const isLit = () => lit !== null;
export const signalsNow = () => (lit ? signalsAt(lit.type, lit.t) : '');

const READOUT = {
  sync: 'Phone tap + SYNC press', click: `Taptic click, ${sim.click_hz} Hz`,
  take: 'Sync, music, sync', typing: 'Finger strike, then click', music: `Music burst, ~${sim.click_hz} Hz`
};
// Starts one event on the shared clock. Returns false where the rig cannot show it.
export function triggerPulse(type) {
  if (type === 'typing' && state.rig !== 'cradle') return false;
  recorder.start(type); tail = TAIL; lit = { type, t: 0 };
  showScreen(/^(music|take)$/.test(type) ? 'music' : 'keyboard');
  $('event-name').textContent = READOUT[type];
  if (sound.on) sound.play(type);
  invalidate();
  return true;
}

// A trace belongs to the rig it was recorded in.
export function clearTrace() { recorder.clear(); tail = 0; lit = null; $('event-name').textContent = 'Idle'; }

// Optional sound: the simulated piezo signal, off until asked for.
export const sound = {
  on: false, audio: null,
  play(type) {
    this.audio ??= new AudioContext();
    const { sampleRate } = this.audio, buffer = this.audio.createBuffer(1, Math.ceil(DURATION[type] * sampleRate), sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < data.length; i++) data[i] = Math.max(-1, Math.min(1, eventAt(type, i / sampleRate, sim)[3] * 0.25));
    const source = this.audio.createBufferSource();
    source.buffer = buffer; source.connect(this.audio.destination); source.start();
  }
};

const lraRest = lraMesh.position.x;
let hinted = false;
const syncCap = caps.sw1;
[[memsBoard, 0x89b4fa], [brassDisc, 0xfab387], [syncCap, 0xf9e2af]].forEach(([mesh, colour]) => { mesh.material.emissive.set(colour); mesh.material.emissiveIntensity = 0; });

// What the phone's input receives. Where the sync pulse shares it, the pulse is higher while no phone is connected.
function phoneInput() {
  const shares = audioSetup().sync_on_phone_input && state.paths.S;
  return { sound: state.paths.P, pulse: !shares ? 0 : state.paths.P ? rig.mixer.sync_volts : rig.controls.pulse_volts, pulseMs: rig.controls.sync_pulse_ms };
}
// Advance the simulation; returns the phone's visible shake in mm: *sway* is how far the accelerometer goes to the side, and rig.js moves the
// whole phone to match; *y* is up and down. The shake is slowed
// down on purpose: a 150 Hz movement cannot be seen at screen refresh rates.
export function stepSimulation(dt) {
  if (isActive()) {
    recorder.step(dt, state.rig === 'desk', phoneInput());
    if (!recorder.event) { tail -= dt; if (tail <= 0) $('event-name').textContent = 'Idle'; }
  }
  if (lit && (lit.t += dt) > litFor(lit.type)) lit = null;
  syncCap.material.emissiveIntensity = signalsNow().includes('S') && state.paths.S ? 0.9 : 0;
  const event = recorder.event && phaseAt(recorder.event.type, recorder.age);
  setFingerHeight(event?.type === 'typing' ? fingerHeight(event.t, sim) : 30);
  fingerGroup.visible = event?.type === 'typing' && !phoneAside() && !vibrating();
  // In slow motion the phone moves as it was calculated to, whatever else goes on.
  const swinging = stepVibration(dt);
  feelArrows(state.slowMotion && !state.compare ? swinging : null);
  if (vibrating()) { moveWeight(swinging); lraMesh.visible = lraMesh.userData.wanted; return { sway: SWING * swinging, y: 0, swinging }; }
  const t = event?.type ? event.t - (event.type === 'typing' ? sim.finger_contact_s : 0) : -1;
  const level = t < 0 ? 0 : event.type === 'music' ? 1 : Math.exp(-t * 14);
  // A sync tap comes from outside the phone, so the engine takes no part in it.
  const engine = event?.type && event.type !== 'sync';
  // While it works it hints at itself, pale enough for the screen to stay readable.
  const hinting = !lraMesh.userData.wanted && Boolean(engine) && !state.motorOpen;
  lraMesh.visible = lraMesh.userData.wanted || hinting;
  if (hinting) lraMat.opacity = 0.45; else if (hinted) lraMat.opacity = lraMat.userData.baseOpacity;
  hinted = hinting;
  lraMat.emissiveIntensity = engine ? 0.3 + 0.9 * level : 0.3;
  memsBoard.material.emissiveIntensity = partShown('mems') ? 0.9 * level : 0;
  brassDisc.material.emissiveIntensity = 0.6 * level;
  let swing = reducedMotion() ? 0 : 0.7 * level * Math.sin(t * 90);
  if (state.fx.engine) {   // an animation runs the motor slowly enough to follow, and shows that both sensors feel it
    const { level: k, turn } = state.fx.engine, felt = k * (0.55 + 0.45 * Math.sin(turn));
    swing = 0.7 * k * Math.sin(turn);
    lraMat.emissiveIntensity = 0.3 + 0.9 * k;
    memsBoard.material.emissiveIntensity = 0.9 * felt; brassDisc.material.emissiveIntensity = 0.6 * felt;
    lraMesh.position.x = lraRest + 2.5 * swing; moveWeight(swing / 0.7);
    return { sway: swing, y: 0 };
  }
  lraMesh.position.x = lraRest + (engine ? 2.5 * swing : 0);   // the mass moves against the phone
  moveWeight(engine ? swing / 0.7 : 0);
  if (!event?.type) return { sway: 0, y: 0 };
  return { sway: event.type === 'sync' ? 0 : swing, y: event.type === 'click' || event.type === 'music' ? 0 : swing * 0.5 };
}

// Match a canvas to its size on screen.
function fit(canvas) {
  const dpr = Math.min(window.devicePixelRatio, 2), w = Math.round(canvas.clientWidth * dpr), h = Math.round(canvas.clientHeight * dpr);
  if (w && h && (canvas.width !== w || canvas.height !== h)) { canvas.width = w; canvas.height = h; }
  return w > 0;
}
// Draw the newest part of a ring buffer as one min–max bar per pixel column, so no peak is lost.
function trace(ctx, ring, count, rate, colour, range) {
  const { width, height } = ctx.canvas, n = Math.min(ring.length, Math.round(recorder.window * rate)), first = count - n + ring.length, mid = height / 2, scale = (height * 0.45) / range;
  ctx.fillStyle = colour;
  for (let px = 0; px < width; px++) {
    let lo = Infinity, hi = -Infinity;
    for (let i = Math.floor((px * n) / width), end = Math.max(i + 1, Math.floor(((px + 1) * n) / width) + 1); i < end && i < n; i++) {
      const v = ring[(first + i) % ring.length];
      if (v < lo) lo = v; if (v > hi) hi = v;
    }
    ctx.fillRect(px, mid - hi * scale, 1, Math.max(1.2, (hi - lo) * scale));
  }
}
function axes(ctx, range, unit) {
  const { width, height } = ctx.canvas, dpr = Math.min(window.devicePixelRatio, 2);
  ctx.fillStyle = '#0b0b12'; ctx.fillRect(0, 0, width, height);
  ctx.fillStyle = 'rgba(69, 71, 90, 0.5)';
  for (let i = 1; i < 5; i++) ctx.fillRect((i * width) / 5, 0, 1, height);
  ctx.fillRect(0, height / 2, width, 1);
  ctx.fillStyle = '#a6adc8'; ctx.font = `${12 * dpr}px "JetBrains Mono", monospace`; ctx.textBaseline = 'top';
  ctx.textAlign = 'left'; ctx.fillText(`±${range} ${unit}`, 4 * dpr, 3 * dpr);
  ctx.textAlign = 'right'; ctx.fillText(`${Math.round((recorder.window * 1000) / 5)} ms/div`, width - 4 * dpr, 3 * dpr);
  ctx.textAlign = 'left';
}
// A real accelerometer also reads 1 g along whichever axis points up.
const MEMS_UNIT = 'g, gravity removed';
const COLOURS = { x: '#f38ba8', y: '#7f849c', z: '#89b4fa', piezo: '#fab387', phone: '#a6e3a1' };
function drawMems(ctx) {
  const [x, y, z] = recorder.mems;
  [[y, 'y'], [z, 'z'], [x, 'x']].forEach(([ring, axis]) => trace(ctx, ring, recorder.memsCount, recorder.memsRate, COLOURS[axis], 3));
}
const drawPiezo = (ctx) => trace(ctx, recorder.piezo, recorder.piezoCount, recorder.piezoRate, COLOURS.piezo, 3);
const PHONE_RANGE = 0.5;   // volts
const drawPhone = (ctx) => (state.paths.P || phoneInput().pulse > 0) && trace(ctx, recorder.phone, recorder.piezoCount, recorder.piezoRate, COLOURS.phone, PHONE_RANGE);

const RIG_LABEL = { cradle: 'CRADLE', foam: 'FOAM', desk: 'DESK: BAD' };
let drawn = '';
const sizeOf = ({ clientWidth, clientHeight }) => clientWidth * 10000 + clientHeight;
export function drawScopes() {
  // Nothing new since the last picture: the traces and the laptop's screen stay as they are.
  const input = phoneInput(), now = [recorder.time, recorder.cleared, state.rig, input.sound, input.pulse, state.dockOpen, sizeOf(mini), sizeOf(memsCanvas), sizeOf(phoneCanvas), window.devicePixelRatio].join();
  if (now === drawn) return;
  drawn = now;
  if (fit(mini)) {
    const ctx = mini.getContext('2d');
    ctx.clearRect(0, 0, mini.width, mini.height);
    drawMems(ctx);
  }
  if (fit(memsCanvas) && fit(piezoCanvas) && fit(phoneCanvas)) {
    const mems = memsCanvas.getContext('2d'), piezo = piezoCanvas.getContext('2d'), phone = phoneCanvas.getContext('2d');
    axes(mems, 3, MEMS_UNIT); drawMems(mems);
    axes(piezo, 3, 'a.u.'); drawPiezo(piezo);
    axes(phone, PHONE_RANGE, 'V'); drawPhone(phone);
    $('phone-note').textContent = phoneInput().pulse > 0 ? 'Simulated, with sync pulse' : state.paths.P ? 'Simulated' : 'Not connected';
  }
  $('live-value').textContent = `${recorder.live().toFixed(1)} g`;
  $('peak-value').textContent = `${recorder.peak().toFixed(2)} g`;

  const lx = laptopScreenCtx;
  lx.fillStyle = '#11111b'; lx.fillRect(0, 0, 512, 320);
  lx.fillStyle = '#181825'; lx.fillRect(0, 0, 512, 34);
  lx.fillStyle = '#cdd6f4'; lx.font = 'bold 14px monospace';
  lx.fillText('AMH5 DUAL-STREAM LOGGER  //  SIMULATED', 16, 22);
  lx.fillStyle = state.rig === 'desk' ? '#f38ba8' : '#a6e3a1';
  lx.fillText(RIG_LABEL[state.rig], 400, 22);
  [['Accelerometer', drawMems, COLOURS.z], ['Piezo', drawPiezo, COLOURS.piezo], ['Phone audio', drawPhone, COLOURS.phone]].forEach(([name, draw, colour], i) => laptopTrace(lx, 40 + 94 * i, draw, name, colour));
  laptopScreenTex.needsUpdate = true;
}
const scratch = document.createElement('canvas'); scratch.width = 480; scratch.height = 88;
function laptopTrace(lx, y, draw, name, colour) {
  const ctx = scratch.getContext('2d');
  ctx.fillStyle = '#0b0b12'; ctx.fillRect(0, 0, 480, 88);
  draw(ctx);
  lx.drawImage(scratch, 16, y);
  lx.fillStyle = colour; lx.font = '12px monospace';
  lx.fillText(name, 22, y + 14);
}
