// The only place that sets visibility and opacity: derives them from every view option together.
import * as THREE from 'three';
import { netlist, rig } from './data.js';
import { OVERLAYS, childrenOf, familyOf, inShell, partShown, sensorsAway, sensorsHidden, state } from './state.js';
import { underLight } from './stage.js';
import { interactables } from './registry.js';
import { cutToo, placeCut, planesFor } from './cut.js';
import { adapterSocket, breadboard, desk, esp, laptop, pathCBoard, pathCPlug, soundcard, trsPlug } from './bench.js';
import { mixer, mixerSync, mixerSyncPlug, phonePlug, uca, umc, umc202 } from './audio.js';
import { controlBoard, podBoard, podPlug, syncPlug } from './controls.js';
import { plastic } from './cradle.js';
import { printOf } from './prints.js';
import { breadboardBuild, connector, hub, piezoJumpers, plugs, sockets, soldered } from './hub.js';
import { adapterPlug, camBump, display, frame, frontScreen, keepOutGroup, lraMesh, magsafe, memsGroup, phoneAssembly, piezoGroup, rearGlass, sensorAxes, sensorsGroup, sizeLines } from './phone.js';
import { partOfEnd, partOfNet } from './components.js';
import { pieceOf } from './arrive.js';
import { showStopSizes } from './phone-tour.js';
import { motorOpen, showMap } from './vibration.js';

const FADED = 0.1, PALE = 0.3;   // PALE: where the wires are the subject, the parts they join can still be told
// X-Ray fades the phone, and the sensors that would otherwise hide the Taptic Engine.
const XRAY_MESHES = new Map([[frame, 0.3], [rearGlass, 0.3], [frontScreen, 0.15], [display, 0.12], [camBump, 0.4]]);
sensorsGroup.traverse((o) => { if (o.isMesh && o.userData.compId) XRAY_MESHES.set(o, 0.25); });

// For a look at the opened motor the glass is hardly there.
const THROUGH = new Map([[frame, 0.3], [rearGlass, 0.07], [frontScreen, 0.1], [display, 0.015], [camBump, 0.4]]);
sensorsGroup.traverse((o) => { if (o.isMesh && o.userData.compId) THROUGH.set(o, 0.25); });

// The arrows on the accelerometer end at the section too.
sensorAxes.traverse((o) => { if (o.material) cutToo(o.material); });

// What stays solid when a part ('mems') or one wire ('net:SCK') is selected.
export function focusOn(ids) {
  const parts = new Set(), nets = new Set();
  ids.forEach((id) => {
    if (id.startsWith('net:')) {
      const net = netlist.nets.find((n) => n.name === id.slice(4));
      nets.add(net.name); net.ends.forEach((end) => parts.add(partOfEnd(end)));
      return;
    }
    const family = familyOf(id).filter((part) => part === id || !OVERLAYS.includes(part));
    family.forEach((part) => parts.add(part));
    netlist.nets.filter((n) => family.includes(partOfNet(n)) || n.ends.some((end) => family.includes(partOfEnd(end)))).forEach((n) => nets.add(n.name));
  });
  return { parts, nets };
}
// Wiring view: every wire and cable stays solid, and every part fades.
export const focusOnWires = () => ({ parts: new Set(), nets: new Set(netlist.nets.map((n) => n.name)), plain: true });
// 'Show only': the selected part with its small parts, or one wire.
const ON_PHONE = new Set([...familyOf('phone'), 'mems', 'piezo', 'mount_tape']);
export const withPhone = (id) => ON_PHONE.has(id);
function isolated({ compId, net }) {
  if (state.phoneOnly && !ON_PHONE.has(compId)) return false;
  const id = state.selected;
  if (!state.isolate || !id) return true;
  return id.startsWith('net:') ? net === id.slice(4) : familyOf(id).includes(compId);
}
// While one part is turned on its own, everything else fades.
const inFocus = ({ compId, net }) => compId === 'desk' || (!state.turning && (!state.focus || state.focus.parts.has(compId) || (net && state.focus.nets.has(net))));
export const isFaded = (mesh) => [mesh.material].flat()[0].opacity < 0.5 || isHidden(mesh);
export const isHidden = (mesh) => ![mesh.material].flat()[0].visible;

// Parts that sit inside another part's group but can be absent on their own.
const LOOSE = new Set([...['sensor_hub', 'control_board', 'pod_board', 'mixer_board', 'pathc_circuit', 'esp32', 'cradle_shell', 'cradle_arm', 'electronics_base'].flatMap(childrenOf).filter((id) => !id.startsWith('hub_')),
  'usb_cable', 'usb_audio', 'card_holder', 'cradle_pads', 'cradle_bumpers']);
// Pieces of a part that the build tour fits one by one.
const PIECES = [...[0, 1, 2, 3, 4].map((i) => `hub_jumpers:${i}`), ...[1, 2, 3, 4].map((i) => `jack_plugs:input${i}`), 'rca_plugs:input_l', 'rca_plugs:input_r', 'module_foam:sync', 'module_foam:mixer', 'phone_lead:phone_plug', 'phone_lead:mixer_plug', 'sync_lead:sync_plug', 'sync_lead:mixer_sync_plug'];
const alwaysOn = new Set(['hub_jumpers', 'jack_plugs', 'rca_plugs']), left = (key) => Boolean(state.missing?.has(key));
// Every printed piece with the key of its print, and a colour for each print, from the same palette (Catppuccin Mocha).
export const PRINT_COLOURS = {
  phone_cradle: 0x89b4fa, cradle_arm: 0x89dceb, sensor_hatch: 0xf38ba8, hatch_button: 0xf9e2af, electronics_base: 0xa6e3a1, hub_tray: 0xfab387,
  esp32_tray: 0xcba6f7, path_c_tray: 0x94e2d5, button_pod: 0xeba0ac, mixer_tray: 0xf5c2e7, card_tray: 0x74c7ec, sensor_jig: 0xf5e0dc
};
const keyOfPart = Object.fromEntries(Object.entries(rig.prints).map(([key, print]) => [print.part, key]));
const printed = [];
printOf.forEach((part, print) => print.traverse((o) => { const key = o.userData.printed ?? (o.userData.solid && keyOfPart[part]); if (key) printed.push([o, key, o.material.color.clone()]); }));
export const onVisualChange = { callback: () => {} };
export function applyVisualState() {
  onVisualChange.callback();
  Object.entries(plugs).forEach(([path, plug]) => { plug.visible = state.paths[path] && !sensorsAway() && !left(`plug:${path}`); });
  [[phoneAssembly, 'phone'], [connector, 'sensor_connector'], [memsGroup, 'mems'], [piezoGroup, 'piezo'], [esp, 'esp32'], [hub, 'sensor_hub'], [pathCBoard, 'pathc_circuit'],
    [controlBoard, 'control_board'], [podBoard, 'pod_board'], [podPlug, 'pod_lead'], [syncPlug, 'sync_lead'], [umc, 'umc404hd'], [umc202, 'umc202hd'], [uca, 'uca222'], [mixerSync, 'mixer_sync_jack'], [mixer, 'mixer_board'], [phonePlug, 'phone_lead'],
    [breadboard, 'breadboard'], [laptop, 'laptop'], [adapterPlug, 'lightning_adapter'], [adapterSocket, 'lightning_adapter']]
    .concat([[breadboardBuild, 'hub_breadboard']])
    .forEach(([group, partId]) => { group.visible = partShown(partId); });
  if (sensorsHidden()) memsGroup.visible = piezoGroup.visible = false;
  if (state.noLaptop) laptop.visible = false;
  soldered.visible = !breadboardBuild.visible;
  // The piezo's one plug is in the hub or on the Path C board. A hub built for Path C has no socket for it.
  sockets.B.visible = piezoJumpers.visible = !state.paths.C;
  pathCPlug.visible = partShown('sensor_connector') && !sensorsAway() && !left('plug:B');
  mixerSyncPlug.visible = partShown('sync_lead') && partShown('mixer_sync_jack');
  PIECES.forEach((key) => pieceOf(key).forEach((o) => { o.visible = (alwaysOn.has(key.split(':')[0]) || (key === 'phone_lead:mixer_plug') || o.visible) && !left(key); }));
  // The screw-terminal plug belongs to the sound card's group, but the tour wires it first.
  soundcard.children.forEach((child) => { child.visible = partShown(child === trsPlug ? 'trs_plug' : 'soundcard'); });
  lraMesh.userData.wanted = !state.motorOpen && (state.xrayMode || state.showTaptic || Boolean(state.focus?.parts.has('taptic')));
  motorOpen.visible = state.motorOpen;
  showMap(state.motionMap);
  lraMesh.visible = lraMesh.userData.wanted;
  const chosen = (id) => Boolean(state.focus?.parts.has(id));
  keepOutGroup.visible = state.showKeepOuts || chosen('keep_outs');
  magsafe.visible = state.showMagsafe || chosen('magsafe');
  // Every print fades and hides with the shell.
  printOf.forEach((partId, print) => { print.visible = state.shellOpacity > 0 && partShown(partId); });
  desk.visible = !state.below;
  underLight.visible = state.below;
  placeCut();
  printed.forEach(([mesh, key, own]) => { if (state.printColours) plastic(PRINT_COLOURS[key], mesh.material.color); else mesh.material.color.copy(own); });
  sizeLines.visible = state.showSizes;
  showStopSizes();
  sensorAxes.visible = state.showArrows && (!state.focus || (state.focus.parts.has('mems') && isolated({ compId: 'mems' })));
  interactables.forEach((mesh) => {
    const { compId, net } = mesh.userData, printed = inShell(compId);
    // The sound card's own USB plug goes with the card, also while another audio box has that cable.
    if (LOOSE.has(compId) && !net) mesh.visible = partShown(compId) && (mesh.parent !== soundcard || partShown('soundcard')) && !left(`${compId}:${mesh.name}`);
    const factor = Math.min(inFocus(mesh.userData) ? 1 : state.focus?.plain ? PALE : FADED, ((state.motorOpen && THROUGH.get(mesh)) || (state.xrayMode && XRAY_MESHES.get(mesh))) || 1,
      printed ? state.shellOpacity : 1, compId === 'cradle_hatch' && state.below && state.printFocus !== compId ? 0.25 : 1);   // from below, the sensors show through it
    const planes = planesFor(compId), cut = planes !== null;
    const glow = Boolean(net && state.focus?.nets.has(net) && !state.focus.plain), visible = isolated(mesh.userData);
    [mesh.material].flat().forEach((m) => {
      m.visible = visible;
      m.opacity = m.userData.baseOpacity * factor;
      if (net) { m.emissive.copy(m.color); m.emissiveIntensity = glow ? (state.step ? 0.3 : 0.75) : 0; }
      const transparent = m.userData.baseTransparent || m.opacity < 1;
      if (m.transparent !== transparent || m.clippingPlanes !== planes) {
        m.transparent = transparent; m.clippingPlanes = planes; m.clipShadows = cut;
        if (!m.map || !m.userData.baseTransparent) m.side = cut ? THREE.DoubleSide : m.userData.baseSide;
        m.needsUpdate = true;
      }
    });
  });
}
