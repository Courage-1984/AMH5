// Procedural textures, and the canvas mirrored onto the laptop's screen.
import * as THREE from 'three';

// 10 mm major and 2 mm minor squares; one tile covers 100 mm.
export function createDeskGridTexture(widthMm, depthMm) {
  const c = document.createElement('canvas'); c.width = 500; c.height = 500;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#181825'; ctx.fillRect(0, 0, 500, 500);
  for (let i = 0; i < 50; i++) {
    ctx.fillStyle = i % 5 === 0 ? 'rgba(137, 180, 250, 0.16)' : 'rgba(69, 71, 90, 0.22)';
    ctx.fillRect(i * 10, 0, 1, 500); ctx.fillRect(0, i * 10, 500, 1);
  }
  const tex = new THREE.CanvasTexture(c);
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(widthMm / 100, depthMm / 100); tex.anisotropy = 8;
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

const laptopScreenCanvas = document.createElement('canvas');
laptopScreenCanvas.width = 512; laptopScreenCanvas.height = 320;
export const laptopScreenCtx = laptopScreenCanvas.getContext('2d');
export const laptopScreenTex = new THREE.CanvasTexture(laptopScreenCanvas);
