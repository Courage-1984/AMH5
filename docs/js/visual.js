// The only place that sets visibility and opacity: derives them from every view option together.
import * as THREE from 'three';
import { rig, netlist } from './data.js';
import { MM } from './units.js';
import { partShown, state } from './state.js';
import { underLight } from './stage.js';
import { interactables } from './registry.js';
import { adapterSocket, breadboard, desk, esp, laptop, pathBBoard, pathCBoard, soundcard, trsPlug } from './bench.js';
import { shell } from './cradle.js';
import { adapterPlug, camBump, display, frame, frontScreen, keepOutGroup, lraMesh, magsafe, memsGroup, phone, piezoGroup, rearGlass, sensorAxes, sensorsGroup } from './phone.js';
import { partOfEnd, partOfNet } from './components.js';

const FADED = 0.1;
// X-Ray fades the phone, and the sensors that would otherwise hide the Taptic Engine.
const XRAY_MESHES = new Map([[frame, 0.3], [rearGlass, 0.3], [frontScreen, 0.15], [display, 0.12], [camBump, 0.4]]);
sensorsGroup.traverse((o) => { if (o.isMesh && o.userData.compId) XRAY_MESHES.set(o, 0.25); });

// The section keeps everything behind the middle of the sensor cavity.
const SECTION_Z = (rig.placement.mems.y_min_mm + rig.placement.mems.y_max_mm) / 2 - rig.phone.length_mm / 2;
const sectionPlanes = [new THREE.Plane(new THREE.Vector3(0, 0, -1), SECTION_Z * MM)];
const sectionOn = () => state.sectionCut && state.rig === 'cradle';
export const cutAway = (point) => sectionOn() && point.z > SECTION_Z * MM;
const phoneMeshes = new Set();
phone.traverse((o) => { if (o.isMesh) phoneMeshes.add(o); });
sensorsGroup.traverse((o) => phoneMeshes.delete(o));

// What stays solid when a part ('mems') or one wire ('net:SCK') is selected.
export function focusOn(ids) {
  const parts = new Set(), nets = new Set();
  ids.forEach((id) => {
    if (id.startsWith('net:')) {
      const net = netlist.nets.find((n) => n.name === id.slice(4));
      nets.add(net.name); net.ends.forEach((end) => parts.add(partOfEnd(end)));
      return;
    }
    parts.add(id);
    if (id === 'passives_b') parts.add('cap_1uf');
    netlist.nets.filter((n) => partShown(partOfNet(n)) && (partOfNet(n) === id || n.ends.some((end) => partOfEnd(end) === id)))
      .forEach((n) => nets.add(n.name));
  });
  return { parts, nets };
}
const inFocus = ({ compId, net }) => !state.focus || compId === 'desk' || state.focus.parts.has(compId) || (net && state.focus.nets.has(net));
export const isFaded = (mesh) => [mesh.material].flat()[0].opacity < 0.5;

export function applyVisualState() {
  [[memsGroup, 'mems'], [piezoGroup, 'piezo'], [esp, 'esp32'], [pathBBoard, 'passives_b'], [pathCBoard, 'pathc_circuit'],
    [laptop, 'laptop'], [adapterPlug, 'lightning_adapter'], [adapterSocket, 'lightning_adapter']]
    .forEach(([group, partId]) => { group.visible = partShown(partId); });
  // The screw-terminal plug belongs to the sound card's group, but the guide wires it first.
  soundcard.children.forEach((child) => { child.visible = partShown(child === trsPlug ? 'trs_plug' : 'soundcard'); });
  breadboard.visible = state.rig !== 'cradle' && partShown('breadboard');
  lraMesh.userData.wanted = state.xrayMode || Boolean(state.focus?.parts.has('taptic'));
  lraMesh.visible = lraMesh.userData.wanted;
  keepOutGroup.visible = state.showKeepOuts;
  magsafe.visible = state.showMagsafe;
  shell.visible = state.shellOpacity > 0;
  desk.visible = !state.below;
  underLight.visible = state.below;
  sensorAxes.visible = !state.focus || state.focus.parts.has('mems');
  interactables.forEach((mesh) => {
    const { compId, net } = mesh.userData;
    const factor = Math.min(inFocus(mesh.userData) ? 1 : FADED, (state.xrayMode && XRAY_MESHES.get(mesh)) || 1,
      compId === 'cradle_shell' ? state.shellOpacity : 1, compId === 'cradle_hatch' && state.below ? 0.25 : 1);
    const cut = sectionOn() && (compId.startsWith('cradle_') || phoneMeshes.has(mesh));
    const glow = Boolean(net && state.focus?.nets.has(net));
    [mesh.material].flat().forEach((m) => {
      m.opacity = m.userData.baseOpacity * factor;
      if (net) { m.emissive.copy(m.color); m.emissiveIntensity = glow ? 0.75 : 0; }
      const transparent = m.userData.baseTransparent || m.opacity < 1;
      const planes = cut ? sectionPlanes : null;
      if (m.transparent !== transparent || m.clippingPlanes !== planes) {
        m.transparent = transparent; m.clippingPlanes = planes;
        if (!m.map) m.side = cut ? THREE.DoubleSide : THREE.FrontSide;
        m.needsUpdate = true;
      }
    });
  });
}
