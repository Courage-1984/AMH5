// Scene, camera, renderer and lighting.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export const container = document.getElementById('canvas-container');
export const scene = new THREE.Scene();
scene.background = new THREE.Color('#11111b');
scene.fog = new THREE.FogExp2('#11111b', 0.008);

export const camera = new THREE.PerspectiveCamera(42, window.innerWidth / window.innerHeight, 0.1, 200);
camera.position.set(10, 20, 24);

export const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.15;
renderer.shadowMap.autoUpdate = false;   // redrawn only when something moves
renderer.localClippingEnabled = true;
container.appendChild(renderer.domElement);
// A restored graphics context starts without shadows, so draw them again.
renderer.domElement.addEventListener('webglcontextrestored', () => invalidate());

export const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.maxPolarAngle = Math.PI / 2 - 0.03;
controls.minDistance = 2;
controls.maxDistance = 75;

const hemiLight = new THREE.HemisphereLight(0xdce6ff, 0x1e1e2e, 0.85);
scene.add(hemiLight);

const keyLight = new THREE.DirectionalLight(0xfff4e6, 1.8);
keyLight.position.set(12, 22, 14);
keyLight.castShadow = true;
keyLight.shadow.mapSize.width = 4096;
keyLight.shadow.mapSize.height = 4096;
keyLight.shadow.camera.near = 2;
keyLight.shadow.camera.far = 55;
const d = 22;
keyLight.shadow.camera.left = -d; keyLight.shadow.camera.right = d;
keyLight.shadow.camera.top = d; keyLight.shadow.camera.bottom = -d;
keyLight.shadow.bias = -0.0005;
scene.add(keyLight);

const rimLight = new THREE.DirectionalLight(0x89b4fa, 0.75);
rimLight.position.set(-16, 10, -12);
scene.add(rimLight);

// Lights the undersides, only while the camera is below the desk.
export const underLight = new THREE.DirectionalLight(0xdce6ff, 1.6);
underLight.position.set(-6, -20, 8);
underLight.visible = false;
scene.add(underLight);

// --- Rendering on demand: nothing is drawn until something asks for a frame ---
let drawFrame = null, scheduled = false;
export const framePending = () => scheduled;
export function setFrame(callback) { drawFrame = callback; }
// *moved* is false when only the camera or the labels changed, so the shadows still hold.
export function invalidate(moved = true) {
  if (moved) renderer.shadowMap.needsUpdate = true;
  if (scheduled || !drawFrame) return;
  scheduled = true;
  requestAnimationFrame((now) => { scheduled = false; drawFrame(now); });
}
