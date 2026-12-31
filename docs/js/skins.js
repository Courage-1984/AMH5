// Draws the scene quickly. The rig is made of well over a thousand small shapes, and handing each of them to the graphics card costs
// more time than drawing it. So the shapes of one part that share a finish are joined into one, a *skin*, and that is what is drawn.
//
// The shapes themselves stay as they are, for everything else: tapping, measuring, cutting, turning, framing and the tests never see
// a skin. It takes their place for the length of one drawing only, and only while they all look alike and lie where they lay when it
// was made. If one of them moves, glows or fades on its own, they are drawn one by one until that is over.
import * as THREE from 'three';
import { interactables, registered } from './registry.js';
import { shade } from './shade.js';
import { camera, renderer, scene } from './stage.js';
import { finish } from './textures.js';

const root = new THREE.Group();   // in the scene only while it is drawn
root.matrixAutoUpdate = false; root.matrixWorldAutoUpdate = false;
const skins = [], known = new WeakSet();
let seen = -1;

const joinable = (o) => {
  const m = o.material;
  return o.isMesh && !o.isInstancedMesh && !Array.isArray(m) && m.isMeshStandardMaterial && !m.map && !m.userData.baseTransparent && m.depthTest && !o.renderOrder
    && o.geometry.type !== 'TubeGeometry' && !(m.emissiveIntensity > 0 && m.emissive.getHex());
};
const kindOf = ({ userData, castShadow, receiveShadow, material: m }) => [userData.compId, m.roughness, m.metalness, m.envMapIntensity, m.userData.baseSide, m.flatShading, JSON.stringify(m.userData.finish ?? ''), castShadow, receiveShadow].join('|');

// The shapes *list*, all children of one group, as one shape in that group's own frame.
function join(list) {
  let points = 0, corners = 0;
  list.forEach(({ geometry: g }) => { points += g.attributes.position.count; corners += g.index ? g.index.count : g.attributes.position.count; });
  const position = new Float32Array(points * 3), normal = new Float32Array(points * 3), colour = new Float32Array(points * 3), index = new Uint32Array(corners);
  const v = new THREE.Vector3(), turn = new THREE.Matrix3(), parts = [];
  let at = 0, k = 0;
  list.forEach((o) => {
    const { position: p, normal: n } = o.geometry.attributes, order = o.geometry.index?.array, count = order ? order.length : p.count;
    o.updateMatrix(); turn.getNormalMatrix(o.matrix);
    const flipped = o.matrix.determinant() < 0;
    for (let i = 0; i < p.count; i++) {
      v.fromBufferAttribute(p, i).applyMatrix4(o.matrix).toArray(position, (at + i) * 3);
      v.fromBufferAttribute(n, i).applyMatrix3(turn).normalize().toArray(normal, (at + i) * 3);
    }
    for (let i = 0; i < count; i++) { const from = flipped ? i - (i % 3) + 2 - (i % 3) : i; index[k++] = at + (order ? order[from] : from); }
    parts.push({ o, at, count: p.count, own: o.material.vertexColors ? o.geometry.attributes.color : null, colour: new THREE.Color(-1, 0, 0), position: o.position.clone(), quaternion: o.quaternion.clone(), scale: o.scale.clone() });
    at += p.count;
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(colour, 3));
  geometry.setIndex(new THREE.BufferAttribute(points > 65535 ? index : Uint16Array.from(index), 1));
  const material = finish(list[0].material.clone());
  material.color.set(0xffffff); material.vertexColors = true;
  const mesh = new THREE.Mesh(geometry, material);
  mesh.matrixAutoUpdate = false; mesh.matrixWorldAutoUpdate = false; mesh.visible = false;
  mesh.castShadow = list[0].castShadow; mesh.receiveShadow = list[0].receiveShadow;
  root.add(mesh);
  return { mesh, parts, group: list[0].parent };
}
// Boards and trays that are swapped come and go, so new shapes may turn up later.
function gather() {
  const groups = new Map();
  interactables.forEach((o) => {
    if (known.has(o) || !o.parent) return;
    known.add(o);
    if (!joinable(o)) return;
    const key = `${o.parent.id}|${kindOf(o)}`;
    if (groups.has(key)) groups.get(key).push(o); else groups.set(key, [o]);
  });
  groups.forEach((list) => { if (list.length > 1) skins.push(join(list)); });
}

const inSight = (o) => { for (; o; o = o.parent) { if (!o.visible) return false; if (o === scene) return true; } return false; };
const shows = (o) => o.visible && o.material.visible && (o.layers.mask & 1);
// Whether the skin can stand in for its shapes now. It takes on what they have in common.
function matches({ mesh, parts }) {
  const first = parts[0].o.material;
  for (const part of parts) {
    const { o } = part, m = o.material;
    if (!shows(o) || m.opacity !== first.opacity || m.transparent !== first.transparent || m.clippingPlanes !== first.clippingPlanes || m.side !== first.side
      || (m.emissiveIntensity > 0 && m.emissive.getHex()) || !o.position.equals(part.position) || !o.quaternion.equals(part.quaternion) || !o.scale.equals(part.scale)) return false;
    if (!m.color.equals(part.colour)) {   // the prints change colour together
      const { color } = mesh.geometry.attributes, { array } = color;
      part.colour.copy(m.color); color.needsUpdate = true;
      for (let k = 0, i = part.at * 3; k < part.count; k++, i += 3) {
        array[i] = m.color.r * (part.own?.getX(k) ?? 1); array[i + 1] = m.color.g * (part.own?.getY(k) ?? 1); array[i + 2] = m.color.b * (part.own?.getZ(k) ?? 1);
      }
    }
  }
  const own = mesh.material;
  if (own.transparent !== first.transparent || own.clippingPlanes !== first.clippingPlanes || own.side !== first.side) {
    Object.assign(own, { transparent: first.transparent, clippingPlanes: first.clippingPlanes, clipShadows: first.clipShadows, side: first.side, needsUpdate: true });
  }
  own.opacity = first.opacity;
  return true;
}

export const joined = { on: true, count: () => skins.length };   // the tests switch it off, to compare both ways of drawing
// Draws one picture, with every shape back in its place afterwards. *draw* is what to do in the meantime.
export function withSkins(draw) {
  if (!joined.on) { draw(); return; }
  if (seen !== registered.changes) { seen = registered.changes; gather(); }
  scene.updateMatrixWorld();
  const away = [];
  skins.forEach((skin) => {
    const { mesh, parts, group } = skin;
    mesh.visible = inSight(group) && matches(skin);
    if (!mesh.visible) return;
    mesh.matrixWorld.copy(group.matrixWorld);
    parts.forEach(({ o }) => { away.push(o, o.layers.mask); o.layers.mask = 0; });
  });
  scene.add(root); scene.matrixWorldAutoUpdate = false;
  draw();
  scene.remove(root); scene.matrixWorldAutoUpdate = true;
  for (let i = 0; i < away.length; i += 2) away[i].layers.mask = away[i + 1];
}
export const drawScene = () => withSkins(() => { renderer.render(scene, camera); shade(); });
