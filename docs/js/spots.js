// Finds, for every part at once, a point on it that the camera can see. Each part is drawn in its own flat
// colour into a small hidden picture, which is far quicker than testing hundreds of lines of sight.
import * as THREE from 'three';
import { camera, renderer, scene } from './stage.js';
import { interactables, objectVisible } from './registry.js';

const LAYER = 1, SCALE = 2;   // one hidden pixel for every 2 × 2 on the screen
const target = new THREE.WebGLRenderTarget(1, 1), background = new THREE.Color(0);
const flat = new Map();   // one plain material per part, and one more where the section cuts it
function flatMaterial(index, planes, side) {
  const key = `${index}/${Boolean(planes)}/${side}`;
  if (!flat.has(key)) flat.set(key, new THREE.MeshBasicMaterial({ color: new THREE.Color((index >> 8) / 255, (index & 255) / 255, 0), side, toneMapped: false, fog: false }));
  const material = flat.get(key);
  material.clippingPlanes = planes;
  return material;
}

// *free* is the uncovered part of the window in pixels. Returns part ID → point in the scene.
export function visibleSpots(free, isFaded) {
  const w = renderer.domElement.clientWidth, h = renderer.domElement.clientHeight;
  const width = Math.ceil(w / SCALE), height = Math.ceil(h / SCALE);
  target.setSize(width, height);
  const meshes = interactables.filter((o) => objectVisible(o) && !isFaded(o));
  const ids = [...new Set(meshes.map((o) => o.userData.compId))], kept = meshes.map((o) => o.material);
  meshes.forEach((o) => {
    const { clippingPlanes, side } = [o.material].flat()[0];
    o.material = flatMaterial(ids.indexOf(o.userData.compId) + 1, clippingPlanes, side);
    o.layers.enable(LAYER);
  });
  const before = { background: scene.background, layers: camera.layers.mask, shadows: renderer.shadowMap.autoUpdate, clear: renderer.getClearColor(new THREE.Color()), alpha: renderer.getClearAlpha() };
  scene.background = null; renderer.shadowMap.autoUpdate = false; camera.layers.set(LAYER);
  renderer.setClearColor(background, 0);
  renderer.setRenderTarget(target);
  renderer.clear();
  renderer.render(scene, camera);
  const pixels = new Uint8Array(width * height * 4);
  renderer.readRenderTargetPixels(target, 0, 0, width, height, pixels);
  renderer.setRenderTarget(null);
  renderer.setClearColor(before.clear, before.alpha);
  scene.background = before.background; renderer.shadowMap.autoUpdate = before.shadows; camera.layers.mask = before.layers;
  meshes.forEach((o, i) => { o.material = kept[i]; o.layers.disable(LAYER); });

  // The middle of what shows of each part, then the part's own pixel nearest to it.
  const found = ids.map(() => ({ n: 0, x: 0, y: 0, best: Infinity }));
  const each = (visit) => {
    const x0 = Math.ceil(free.x / SCALE) + 2, x1 = Math.floor((free.x + free.w) / SCALE) - 2;
    const y0 = Math.ceil((h - free.y - free.h) / SCALE) + 2, y1 = Math.floor((h - free.y) / SCALE) - 2;   // the picture's rows run upwards
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) {
      const k = 4 * (y * width + x), index = pixels[k] * 256 + pixels[k + 1];
      if (index > 0 && index <= found.length) visit(found[index - 1], x, y);
    }
  };
  each((f, x, y) => { f.n++; f.x += x; f.y += y; });
  each((f, x, y) => {
    const d = (x - f.x / f.n) ** 2 + (y - f.y / f.n) ** 2;
    if (d < f.best) { f.best = d; f.px = x; f.py = y; }
  });
  const spots = new Map(), ray = new THREE.Raycaster(), at = new THREE.Vector2();
  found.forEach((f, i) => {
    if (f.n < 3) return;
    at.set((f.px + 0.5) / width * 2 - 1, (f.py + 0.5) / height * 2 - 1);
    ray.setFromCamera(at, camera);
    const hit = ray.intersectObjects(meshes.filter((o) => o.userData.compId === ids[i]), false)[0];
    if (hit) spots.set(ids[i], hit.point);
  });
  return spots;
}
