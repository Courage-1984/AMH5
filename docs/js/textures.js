// Procedural textures, and the canvas mirrored onto the laptop's screen.
import * as THREE from 'three';

// What is painted in a canvas is meant for a screen. Without this mark three.js takes the colours for amounts of light, and every
// dark one comes out as a pale grey.
export function painted(canvas) {
  const texture = new THREE.CanvasTexture(canvas);
  texture.colorSpace = THREE.SRGBColorSpace; texture.anisotropy = 8;
  return texture;
}

// A cutting mat: a line every 10 mm, a stronger one every 50 mm. One tile covers 100 mm.
export function createMatTexture(widthMm, depthMm, ground = '#313244', line = '186, 194, 222') {
  const c = document.createElement('canvas'); c.width = c.height = 1000;
  const ctx = c.getContext('2d');
  ctx.fillStyle = ground; ctx.fillRect(0, 0, 1000, 1000);
  for (let i = 0; i < 10; i++) {
    ctx.fillStyle = `rgba(${line}, ${i % 5 === 0 ? 0.3 : 0.13})`;
    ctx.fillRect(i * 100 - 1, 0, 2, 1000); ctx.fillRect(0, i * 100 - 1, 1000, 2);
    if (!i) { ctx.fillRect(998, 0, 2, 1000); ctx.fillRect(0, 998, 1000, 2); }   // the other half of the line on the seam
  }
  const tex = painted(c);
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(widthMm / 100, depthMm / 100);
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
  const tex = painted(c);
  tex.wrapS = THREE.RepeatWrapping; tex.wrapT = THREE.RepeatWrapping; tex.repeat.set(3, 2);
  return tex;
}

// A laptop's keys: six rows, with the wide ones at their ends. Sizes in millimetres.
export function keyboardTexture(wide, deep) {
  const c = document.createElement('canvas'), k = 4, rows = [15, 14, 14, 13, 12, 9], high = deep / rows.length;
  c.width = wide * k; c.height = deep * k;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#45475a';
  rows.forEach((keys, r) => {
    const unit = wide / 15, wideEnds = (wide - (r === 5 ? 8 : keys - 2) * unit) / 2;
    for (let i = 0, x = 0; i < keys; i++) {
      const w = r === 5 ? (i === 4 ? wide - 8 * unit : unit) : i === 0 || i === keys - 1 ? wideEnds : unit;   // the last row has the space bar
      ctx.beginPath(); ctx.roundRect((x + 1) * k, (r * high + 1) * k, (w - 2) * k, (high - 2) * k, 2 * k); ctx.fill();
      x += w;
    }
  });
  return painted(c);
}

const laptopScreenCanvas = document.createElement('canvas');
laptopScreenCanvas.width = 512; laptopScreenCanvas.height = 320;
export const laptopScreenCtx = laptopScreenCanvas.getContext('2d');
export const laptopScreenTex = painted(laptopScreenCanvas);

// --- Two finishes that are worked out for each pixel instead of being painted ---
// A copy of a material does not take these along, so whoever copies one calls finish() on the copy.
const DISTANCE_TO_EDGE = 'min(uHalf.x - abs(vAt.x), uHalf.y - abs(vAt.z))';
const FINISHES = {
  // The desk melts into the background towards its edges, instead of ending in a black void.
  fading(shader, { half, over, into }) {
    Object.assign(shader.uniforms, { uHalf: { value: new THREE.Vector2(...half) }, uInto: { value: new THREE.Color(into).convertLinearToSRGB() } });
    shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 vAt;\nvoid main() {\n  vAt = position;');
    shader.fragmentShader = shader.fragmentShader.replace('void main() {', 'varying vec3 vAt;\nuniform vec2 uHalf;\nuniform vec3 uInto;\nvoid main() {')
      .replace('#include <fog_fragment>', `#include <fog_fragment>\n  gl_FragColor.rgb = mix(uInto, gl_FragColor.rgb, smoothstep(0.0, ${over.toFixed(1)}, ${DISTANCE_TO_EDGE}));`);
  },
  // A print shows its layers on the sides, 0.2 mm each, and the nozzle's lines on top, 0.42 mm each. They show only from so
  // close that a line is a few pixels wide: further away they would shimmer.
  printed(shader) {
    shader.vertexShader = shader.vertexShader.replace('void main() {', 'varying vec3 vAt;\nvarying vec3 vFace;\nvoid main() {\n  vAt = position; vFace = normal;');
    shader.fragmentShader = shader.fragmentShader.replace('void main() {', `varying vec3 vAt;
varying vec3 vFace;
uniform mat3 normalMatrix;
float ridge(float at) { return sin(6.2832 * at) * (1.0 - smoothstep(0.12, 0.4, fwidth(at))); }
void main() {`).replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
  float flatness = smoothstep(0.85, 0.99, abs(vFace.y));
  vec3 lines = mix(vec3(0.0, 0.3 * ridge(vAt.y / 0.2), 0.0), vec3(0.13, 0.0, 0.13) * ridge((vAt.x + vAt.z) / 0.594), flatness);
  normal = normalize(normal + normalMatrix * lines / length(normalMatrix[0]));`);
  }
};
// *material.userData.finish* is [name, settings]: plain data, which every copy of the material keeps.
export function finish(material) {
  const [name, settings] = material.userData.finish ?? [];
  if (!name) return material;
  material.onBeforeCompile = (shader) => FINISHES[name](shader, settings);
  material.customProgramCacheKey = () => name;
  return material;
}
