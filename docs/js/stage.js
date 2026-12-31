// Scene, camera, renderer and lighting.
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';

export const container = document.getElementById('canvas-container');
export const scene = new THREE.Scene();
export const BACKGROUND = '#11111b';
scene.background = new THREE.Color(BACKGROUND);
scene.fog = new THREE.FogExp2(BACKGROUND, 0.008);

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
// A restored graphics context starts without reflections or shadows, so draw them again.
renderer.domElement.addEventListener('webglcontextrestored', () => { lightRoom(); invalidate(); });

export const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.dampingFactor = 0.06;
controls.maxPolarAngle = Math.PI / 2 - 0.03;
controls.minDistance = 2;
controls.maxDistance = 130;   // the widest build on a narrow phone screen

// A plain room with soft light panels, for metal and glass to reflect. Drawn here, so there is no image to load.
const room = new THREE.Scene();
const panel = (w, h, brightness, x, y, z) => {
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ color: new THREE.Color().setScalar(brightness), side: THREE.DoubleSide }));
  mesh.position.set(x, y, z); mesh.lookAt(0, 0, 0); room.add(mesh);
};
room.add(new THREE.Mesh(new THREE.SphereGeometry(20, 24, 16), new THREE.MeshBasicMaterial({ color: 0x3a4156, side: THREE.BackSide })));
panel(16, 8, 5, 0, 14, 4); panel(5, 12, 3, -13, 6, -5); panel(5, 10, 2.2, 13, 5, 7); panel(24, 3, 1.6, 0, 3, -16);
panel(14, 10, 2.6, -3, -14, -3);   // under the desk, for the views from below: brass and solder would mirror darkness there

function lightRoom() {
  const generator = new THREE.PMREMGenerator(renderer);
  scene.environment = generator.fromScene(room, 0.03).texture;
  generator.dispose();
}
lightRoom();

const hemiLight = new THREE.HemisphereLight(0xdce6ff, 0x1e1e2e, 0.4);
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
export const underLight = new THREE.DirectionalLight(0xfff0e0, 2.6);
underLight.position.set(-20, -16, -10);   // from the side, or the rear glass would mirror it into the sensors' view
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
