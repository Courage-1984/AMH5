// Soft shading: corners, gaps and the places where things touch get a little darker, as they do in a room. It is worked out from the
// finished picture's depth and laid over it as a layer of its own, so without it the picture is exactly what it was.
// It costs a second drawing of the scene. Where that is too slow it switches itself off for the rest of the visit.
import * as THREE from 'three';
import { GTAOShader, generateMagicSquareNoise } from 'three/addons/shaders/GTAOShader.js';
import { PoissonDenoiseShader } from 'three/addons/shaders/PoissonDenoiseShader.js';
import { state } from './state.js';
import { camera, renderer, scene } from './stage.js';
import { MM } from './units.js';

const REACH = 9 * MM;       // how far a shape darkens what is beside it
const STRENGTH = 0.85;
const quad = new THREE.Mesh(new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-1, 3, 0, -1, -1, 0, 3, -1, 0], 3))
  .setAttribute('uv', new THREE.Float32BufferAttribute([0, 2, 0, 0, 2, 0], 2)));
quad.frustumCulled = false;
const flatCamera = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);

let made = null;
function make() {
  const target = (options) => new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, ...options });
  const depth = new THREE.DepthTexture(1, 1, THREE.UnsignedInt248Type);
  depth.format = THREE.DepthStencilFormat;
  const sides = target({ minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, depthTexture: depth }), rough = target({ depthBuffer: false }), smooth = target({ depthBuffer: false });
  const pass = (shader, defines, uniforms) => {
    const material = new THREE.ShaderMaterial({ defines: { ...shader.defines, NORMAL_VECTOR_TYPE: 1, DEPTH_SWIZZLING: 'x', ...defines }, uniforms: THREE.UniformsUtils.clone(shader.uniforms), vertexShader: shader.vertexShader, fragmentShader: shader.fragmentShader, blending: THREE.NoBlending, depthTest: false, depthWrite: false });
    Object.entries({ tNormal: sides.texture, tDepth: depth, ...uniforms }).forEach(([name, value]) => { material.uniforms[name].value = value; });
    return material;
  };
  // Grain for the second step. Always the same, so that a still picture never changes.
  const grain = new THREE.DataTexture(Uint8Array.from({ length: 64 * 64 * 4 }, (_, i) => { const s = Math.sin(i * 12.9898) * 43758.5453; return (s - Math.floor(s)) * 255; }), 64, 64);
  grain.wrapS = grain.wrapT = THREE.RepeatWrapping; grain.needsUpdate = true;
  return {
    sides, rough, smooth, normals: new THREE.MeshNormalMaterial({ blending: THREE.NoBlending }), thin: new THREE.MeshBasicMaterial({ color: 0, toneMapped: false, fog: false }),
    find: pass(GTAOShader, { SAMPLES: 16 }, { tNoise: generateMagicSquareNoise(), radius: REACH, distanceExponent: 1.5, thickness: 5 * MM, scale: 1.1 }),
    calm: pass(PoissonDenoiseShader, {}, { tNoise: grain, lumaPhi: 10, depthPhi: 2, normalPhi: 3 }),
    over: new THREE.ShaderMaterial({ uniforms: { tDiffuse: { value: rough.texture }, tNormal: { value: sides.texture } }, transparent: true, depthTest: false, depthWrite: false,
      blending: THREE.CustomBlending, blendSrc: THREE.DstColorFactor, blendDst: THREE.ZeroFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor,
      vertexShader: 'varying vec2 vUv;\nvoid main() { vUv = uv; gl_Position = vec4(position.xy, 0.0, 1.0); }',
      // Black instead of a direction marks a wire: it darkens what is beside it, but stays clean itself.
      fragmentShader: `uniform sampler2D tDiffuse, tNormal;\nvarying vec2 vUv;\nvoid main() { gl_FragColor = vec4(vec3(mix(1.0, texture2D(tDiffuse, vUv).r, ${STRENGTH} * step(0.02, dot(texture2D(tNormal, vUv).rgb, vec3(1.0))))), 1.0); }` })
  };
}
function run(material, target) {
  quad.material = material;
  renderer.setRenderTarget(target);
  renderer.render(quad, flatCamera);
}

// Only solid things throw it and catch it. In a section, and in the flat view from far away, it would mislead or shimmer.
const solid = (o) => o.isMesh && ![o.material].flat()[0].transparent;
export const slow = { off: false };   // true once this computer turned out to be too slow
export const shading = () => state.softShade && !slow.off && !state.sectionCut && !state.flat;
export function shade() {
  if (!shading()) return;
  made ??= make();
  const { width, height } = renderer.domElement, k = Math.min(1, 1 / renderer.getPixelRatio()), w = Math.round(width * k), h = Math.round(height * k);
  if (made.sides.width !== w || made.sides.height !== h) {
    [made.sides, made.rough, made.smooth].forEach((t) => t.setSize(w, h));
    [made.find, made.calm].forEach((m) => m.uniforms.resolution.value.set(w, h));
  }
  const away = [], wires = [], { background } = scene, clear = renderer.getClearColor(new THREE.Color()), alpha = renderer.getClearAlpha(), { autoReset } = renderer.info;
  const hide = (o) => { away.push(o, o.layers.mask); o.layers.mask = 0; };
  scene.traverseVisible((o) => {
    if (!(o.isMesh || o.isLine || o.isSprite) || !o.layers.mask) return;
    if (!solid(o)) hide(o); else if (o.geometry.type === 'TubeGeometry') { wires.push(o, o.layers.mask); hide(o); }
  });
  scene.background = null; scene.overrideMaterial = made.normals;
  renderer.info.autoReset = false;   // the counts belong to the picture itself
  renderer.setClearColor(0x7777ff, 1);
  renderer.setRenderTarget(made.sides);
  renderer.render(scene, camera);
  if (wires.length) {   // the same again with the wires alone
    renderer.autoClear = false; scene.overrideMaterial = made.thin;
    scene.traverseVisible((o) => { if (o.isMesh && o.layers.mask) hide(o); });
    for (let i = 0; i < wires.length; i += 2) wires[i].layers.mask = wires[i + 1];
    renderer.render(scene, camera);
    renderer.autoClear = true;
  }
  scene.background = background; scene.overrideMaterial = null;
  for (let i = away.length - 2; i >= 0; i -= 2) away[i].layers.mask = away[i + 1];
  const { uniforms: u } = made.find;
  u.cameraNear.value = camera.near; u.cameraFar.value = camera.far;
  u.cameraProjectionMatrix.value.copy(camera.projectionMatrix); u.cameraProjectionMatrixInverse.value.copy(camera.projectionMatrixInverse); u.cameraWorldMatrix.value.copy(camera.matrixWorld);
  made.calm.uniforms.cameraProjectionMatrixInverse.value.copy(camera.projectionMatrixInverse);
  renderer.setClearColor(0xffffff, 1);
  run(made.find, made.rough);
  // Smoothed twice, the second time finer and with the grain turned, or a white surface would look dusty from close by.
  [[made.rough, made.smooth, 9], [made.smooth, made.rough, 5]].forEach(([from, to, radius], i) => {
    Object.entries({ tDiffuse: from.texture, radius, index: i }).forEach(([name, value]) => { made.calm.uniforms[name].value = value; });
    run(made.calm, to);
  });
  renderer.autoClear = false;
  run(made.over, null);
  renderer.autoClear = true;
  renderer.setClearColor(clear, alpha); renderer.info.autoReset = autoReset;
}

// Watches the time between pictures while something moves. A few slow ones in a row are normal; half a second of them is not.
const LIMIT = 1 / 28, ENOUGH = 14;
let late = 0;
export function watchPace(dt, moving) {
  if (!moving || !shading()) { late = 0; return; }
  late = dt > LIMIT ? late + 1 : Math.max(0, late - 2);
  if (late >= ENOUGH) slow.off = true;
}
