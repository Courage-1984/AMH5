// Simulated haptic events and the oscilloscope that draws them. Not real capture data.
import * as THREE from 'three';
import { state } from './state.js';
import { laptopScreenCtx, laptopScreenTex } from './textures.js';
import { lraMat } from './phone.js';

const memsCanvas = document.getElementById('mems-scope'); const memsCtx = memsCanvas.getContext('2d');
const piezoCanvas = document.getElementById('piezo-scope'); const piezoCtx = piezoCanvas.getContext('2d');
const memsReadout = document.getElementById('mems-readout');
const piezoReadout = document.getElementById('piezo-readout');

const BUF_LEN = 230;
const bufX = new Float32Array(BUF_LEN);   // lateral Taptic (device X)
const bufY = new Float32Array(BUF_LEN);   // device Y (length)
const bufZ = new Float32Array(BUF_LEN);   // finger strike / normal (device Z)
const bufPiezo = new Float32Array(BUF_LEN);

export function triggerPulse(type) {
  if (type === 'typing' && document.getElementById('btn-typing').disabled) return;   // the note beside the button says why
  state.activePulse = { type, age: 0 };
  state.peakGDisplay = 0;
  if (type === 'sync') piezoReadout.textContent = 'SYNC TAP | broadband';
  else if (type === 'click') piezoReadout.textContent = '150 Hz | Taptic click (X)';
  else if (type === 'typing') { piezoReadout.textContent = 'Typing: Z strike → X click'; triggerFinger(); }
  else if (type === 'music') piezoReadout.textContent = '~150 Hz | Music Haptics burst';
}
function triggerFinger() { state.fingerAnim = { age: 0 }; }

document.getElementById('btn-click').addEventListener('click', () => triggerPulse('click'));
document.getElementById('btn-typing').addEventListener('click', () => triggerPulse('typing'));
document.getElementById('btn-sync').addEventListener('click', () => triggerPulse('sync'));
document.getElementById('btn-music').addEventListener('click', () => triggerPulse('music'));

export function stepHapticPhysics(dt) {
  const wasActive = state.activePulse !== null;
  let ax = 0, ay = 0, az = 0, pz = 0;   // ax = lateral X, az = normal/strike Z
  const noiseFloor = 0.015;

  if (state.activePulse) {
    state.activePulse.age += dt;
    const t = state.activePulse.age;
    if (state.activePulse.type === 'sync') {
      if (t < 0.14) { const env = Math.exp(-t * 42); az = env * 2.4 * Math.sin(t * 240); ax = env * 0.5 * Math.cos(t * 180); ay = env * 0.35 * Math.sin(t * 160); pz = env * 2.8 * Math.sin(t * 420); }
      else state.activePulse = null;
    } else if (state.activePulse.type === 'click') {
      if (t < 0.22) { const env = Math.exp(-t * 24); ax = env * 2.0 * Math.sin(2 * Math.PI * 150 * t * 0.12); az = env * 0.2 * Math.sin(2 * Math.PI * 150 * t * 0.12); pz = env * 1.9 * Math.sin(2 * Math.PI * 150 * t * 0.22); }
      else state.activePulse = null;
    } else if (state.activePulse.type === 'typing') {
      // First a downward Z-axis finger strike, then (~60 ms later) a lateral X Taptic click.
      if (t < 0.5) {
        const strike = t < 0.12 ? Math.exp(-t * 46) : 0;
        az = strike * 2.6 * Math.sin(t * 300);
        pz = strike * 2.2 * Math.sin(t * 500);
        const tx = t - 0.06;
        if (tx > 0) { const env = Math.exp(-tx * 26); ax = env * 1.9 * Math.sin(2 * Math.PI * 150 * tx * 0.12); pz += env * 1.1 * Math.sin(2 * Math.PI * 150 * tx * 0.22); }
      } else state.activePulse = null;
    } else if (state.activePulse.type === 'music') {
      if (t < 0.95) {
        const env = t < 0.08 ? t / 0.08 : (t > 0.8 ? (0.95 - t) / 0.15 : 1.0);
        const mod = 0.7 + 0.3 * Math.sin(t * 18);
        ax = env * mod * 1.5 * Math.sin(2 * Math.PI * 150 * t * 0.12);
        az = env * 0.3 * Math.cos(2 * Math.PI * 150 * t * 0.12);
        pz = env * mod * 1.4 * Math.sin(2 * Math.PI * 150 * t * 0.24);
      } else state.activePulse = null;
    }

    // Desk damping & chatter when foam is OFF.
    if (!state.foamEnabled && state.activePulse) {
      ax *= 0.55;
      az += (Math.random() - 0.5) * 1.45;
      pz += (Math.random() - 0.5) * 1.9;
    }
  }

  if (wasActive && !state.activePulse) piezoReadout.textContent = 'Idle';

  ax += (Math.random() - 0.5) * noiseFloor;
  ay += (Math.random() - 0.5) * noiseFloor;
  az += (Math.random() - 0.5) * noiseFloor;
  pz += (Math.random() - 0.5) * noiseFloor * 1.2;

  bufX.copyWithin(0, 1); bufX[BUF_LEN - 1] = ax;
  bufY.copyWithin(0, 1); bufY[BUF_LEN - 1] = ay;
  bufZ.copyWithin(0, 1); bufZ[BUF_LEN - 1] = az;
  bufPiezo.copyWithin(0, 1); bufPiezo[BUF_LEN - 1] = pz;

  const mag = Math.hypot(ax, ay, az);
  state.peakGDisplay = mag > state.peakGDisplay ? mag : Math.max(0, state.peakGDisplay - dt * 0.9);
  memsReadout.textContent = `Peak: ${state.peakGDisplay.toFixed(2)} g`;

  // Micro-vibration on the phone assembly: lateral X in world X, strike in world Y.
  vibBase.set(ax * 0.085, az * 0.05, ay * 0.06);

  lraMat.emissiveIntensity = state.activePulse ? 1.6 : 0.8;
}
export const vibBase = new THREE.Vector3();

export function drawScopes() {
  const w = memsCanvas.width, h = memsCanvas.height;
  memsCtx.fillStyle = '#0b0b12'; memsCtx.fillRect(0, 0, w, h);
  memsCtx.strokeStyle = 'rgba(69, 71, 90, 0.35)'; memsCtx.beginPath(); memsCtx.moveTo(0, h / 2); memsCtx.lineTo(w, h / 2); memsCtx.stroke();
  const plot = (ctx, buf, col, cw, ch, lw = 1.5) => {
    ctx.strokeStyle = col; ctx.lineWidth = lw; ctx.beginPath();
    for (let i = 0; i < BUF_LEN; i++) { const x = (i / (BUF_LEN - 1)) * cw; const y = ch / 2 - (buf[i] / 2.8) * (ch * 0.44); if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y); }
    ctx.stroke();
  };
  plot(memsCtx, bufY, '#6c7086', w, h, 1);     // Y faint
  plot(memsCtx, bufZ, '#89b4fa', w, h);        // Z strike
  plot(memsCtx, bufX, '#f38ba8', w, h);        // X lateral Taptic (emphasis)

  const pw = piezoCanvas.width, ph = piezoCanvas.height;
  piezoCtx.fillStyle = '#0b0b12'; piezoCtx.fillRect(0, 0, pw, ph);
  piezoCtx.strokeStyle = 'rgba(69, 71, 90, 0.35)'; piezoCtx.beginPath(); piezoCtx.moveTo(0, ph / 2); piezoCtx.lineTo(pw, ph / 2); piezoCtx.stroke();
  piezoCtx.strokeStyle = '#fab387'; piezoCtx.lineWidth = 1.5; piezoCtx.beginPath();
  for (let i = 0; i < BUF_LEN; i++) { const x = (i / (BUF_LEN - 1)) * pw; const y = ph / 2 - (bufPiezo[i] / 3.0) * (ph * 0.44); if (i === 0) piezoCtx.moveTo(x, y); else piezoCtx.lineTo(x, y); }
  piezoCtx.stroke();

  // Mirror onto the 3D laptop screen.
  const lx = laptopScreenCtx;
  lx.fillStyle = '#11111b'; lx.fillRect(0, 0, 512, 320);
  lx.fillStyle = '#181825'; lx.fillRect(0, 0, 512, 34);
  lx.fillStyle = '#cdd6f4'; lx.font = 'bold 14px monospace';
  lx.fillText('AMH5 DUAL-STREAM LOGGER  //  SIMULATED', 16, 22);
  lx.fillStyle = state.foamEnabled ? '#a6e3a1' : '#f38ba8';
  lx.fillText(state.foamEnabled ? 'MODE 1' : 'DESK: BAD', 400, 22);
  lx.drawImage(memsCanvas, 16, 54, 480, 108);
  lx.drawImage(piezoCanvas, 16, 182, 480, 108);
  laptopScreenTex.needsUpdate = true;
}
