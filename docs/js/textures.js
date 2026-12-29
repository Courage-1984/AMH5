// Procedural textures, and the canvas mirrored onto the laptop's screen.
import * as THREE from 'three';

export function createDeskGridTexture() {
  const c = document.createElement('canvas'); c.width = 1024; c.height = 1024;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#181825'; ctx.fillRect(0, 0, 1024, 1024);
  ctx.strokeStyle = 'rgba(69, 71, 90, 0.28)'; ctx.lineWidth = 1;
  for (let i = 0; i <= 1024; i += 16) { ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, 1024); ctx.stroke(); ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(1024, i); ctx.stroke(); }
  ctx.strokeStyle = 'rgba(137, 180, 250, 0.16)'; ctx.lineWidth = 1.5;
  for (let i = 0; i <= 1024; i += 64) { ctx.beginPath(); ctx.moveTo(i, 0); ctx.lineTo(i, 1024); ctx.stroke(); ctx.beginPath(); ctx.moveTo(0, i); ctx.lineTo(1024, i); ctx.stroke(); }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(4, 4); tex.anisotropy = 8;
  return tex;
}
export function createFoamTexture() {
  const c = document.createElement('canvas'); c.width = 256; c.height = 256;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#5c6070'; ctx.fillRect(0, 0, 256, 256);
  for (let i = 0; i < 6500; i++) {
    const x = Math.random() * 256, y = Math.random() * 256, r = Math.random() * 1.8 + 0.4;
    ctx.fillStyle = Math.random() > 0.5 ? 'rgba(30,32,42,0.55)' : 'rgba(135,140,160,0.35)';
    ctx.beginPath(); ctx.arc(x, y, r, 0, Math.PI * 2); ctx.fill();
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(3, 2);
  return tex;
}
export function createBreadboardTexture() {
  const c = document.createElement('canvas'); c.width = 512; c.height = 1024;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#e6e9ef'; ctx.fillRect(0, 0, 512, 1024);
  ctx.fillStyle = '#e64553'; ctx.fillRect(28, 30, 6, 964); ctx.fillRect(478, 30, 6, 964);
  ctx.fillStyle = '#1e66f5'; ctx.fillRect(58, 30, 6, 964); ctx.fillRect(448, 30, 6, 964);
  ctx.fillStyle = '#ccd0da'; ctx.fillRect(244, 0, 24, 1024);
  ctx.fillStyle = '#2b2d3a';
  const drawHole = (x, y) => ctx.fillRect(x - 3, y - 3, 6, 6);
  for (let row = 0; row < 48; row++) {
    const y = 42 + row * 20;
    if (row % 6 !== 5) { drawHole(44, y); drawHole(74, y); drawHole(438, y); drawHole(468, y); }
    for (let col = 0; col < 5; col++) { drawHole(116 + col * 24, y); drawHole(296 + col * 24, y); }
  }
  const tex = new THREE.CanvasTexture(c); tex.anisotropy = 8; return tex;
}

const laptopScreenCanvas = document.createElement('canvas');
laptopScreenCanvas.width = 512; laptopScreenCanvas.height = 320;
export const laptopScreenCtx = laptopScreenCanvas.getContext('2d');
export const laptopScreenTex = new THREE.CanvasTexture(laptopScreenCanvas);
