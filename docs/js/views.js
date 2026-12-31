// The views: where the camera stands, and the settings that make each one worth a look. How each one moves is in scenes.js.
import * as THREE from 'three';
import { rig } from './data.js';
import { state } from './state.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// Most name *parts*: the view frames those, wherever this build has them, with *room* around them. *fit* frames the whole rig of
// this build. The others are [target, the direction the camera looks from, radius], in millimetres.
const AUDIO = ['umc202hd', 'umc404hd', 'uca222', 'jack_plugs', 'rca_plugs'], POD = ['button_pod', 'pod_board', 'button_sync', 'button_mark'];
export const VIEWS = {
  cradle: {
    overview: { fit: true, from: V(0.22, 0.85, 0.8) }, exploded: { fit: true, from: V(0.25, 0.85, 0.8) }, wiring: { fit: true, from: V(-0.15, 0.9, 0.6) },
    underside: { parts: ['cradle_shell', 'cradle_hatch', 'hatch_buttons'], from: V(-0.12, -0.85, -0.42), room: 1.05 },
    sensors: { parts: ['mems', 'piezo'], from: V(-0.08, -0.9, -0.42), room: 1.45 }, taptic: { parts: ['taptic', 'mems', 'piezo'], from: V(0.2, -0.8, -0.62), room: 1.25 },
    cut: [V(-4, 13, 44), V(-0.22, 0.4, 1), 38], adapter: { parts: ['cradle_arm', 'adapter_saddle', 'lightning_adapter'], from: V(0.75, 0.75, 0.45), room: 1.05 },
    hub: { parts: ['sensor_hub', 'hub_breadboard', 'sensor_connector'], from: V(-0.35, 0.85, 0.6) },
    esp32: { parts: ['esp32', 'esp32_tray', 'usb_cable'], from: V(-0.5, 0.8, -0.6), room: 1.1 }, buttons: { parts: POD, from: V(-0.35, 0.9, 0.45), room: 1.25 },
    audio: { parts: AUDIO, from: V(0.1, 0.75, 0.75), room: 1.1 }, laptop: { parts: ['laptop'], from: V(-0.42, 0.5, 1), room: 1.04 },
    // Not in the list any more, but old links and the number keys still lead to them.
    plan: { fit: true, from: V(0, 1, 5e-4) }, phone: { parts: ['phone'], from: V(0.25, 0.9, 0.5), room: 1.1 }, wires: [V(-58, 13, 42), V(-0.25, 0.85, 0.6), 42],
    top: { fit: true, from: V(0, 1, 5e-4) }, front: { fit: true, from: V(0, 0, 1) }, side: { fit: true, from: V(1, 0, 0) }, electronics: [V(-124, 12, 30), V(-0.25, 0.9, 0.6), 78]
  },
  bench: {
    overview: { fit: true, from: V(0.22, 0.85, 0.75) }, exploded: { parts: ['phone', 'mems', 'piezo', 'foam', 'cloth'], from: V(0.4, 0.55, 0.8), room: 1.05 },
    wiring: { fit: true, from: V(0.1, 0.9, 0.6) }, underside: [V(0, 20, 0), V(-0.35, -0.85, 0.5), 95],
    sensors: { parts: ['mems', 'piezo'], from: V(0.08, 0.9, -0.42), room: 1.45 }, taptic: { parts: ['taptic', 'mems', 'piezo'], from: V(-0.2, 0.8, -0.62), room: 1.25 },
    cut: [V(-4, 29, -44), V(0.22, 0.4, -1), 38], adapter: [V(0, 24, -118), V(0.8, 0.75, -0.45), 48],
    hub: { parts: ['sensor_hub', 'hub_breadboard', 'sensor_connector'], from: V(-0.35, 0.85, 0.6) },
    esp32: { parts: ['esp32', 'usb_cable'], from: V(-0.5, 0.8, -0.6), room: 1.2 }, buttons: { parts: POD, from: V(-0.35, 0.9, 0.45), room: 1.25 },
    audio: { parts: AUDIO, from: V(0.1, 0.75, 0.75), room: 1.1 }, laptop: { parts: ['laptop'], from: V(-0.42, 0.5, 1), room: 1.04 },
    plan: { fit: true, from: V(0, 1, 5e-4) }, phone: { parts: ['phone'], from: V(0.4, 0.9, 0.35), room: 1.1 }, wires: [V(-55, 24, -40), V(0.15, 0.85, -0.6), 46],
    top: { fit: true, from: V(0, 1, 5e-4) }, front: { fit: true, from: V(0, 0, 1) }, side: { fit: true, from: V(-1, 0, 0) }, electronics: [V(-130, 12, -45), V(0.45, 0.85, 0.5), 90]
  }
};
export const VIEW_NAMES = Object.keys(VIEWS.cradle);

// The ones that the Views button and the bar go through, in groups.
export const VIEW_GROUPS = [
  ['Whole rig', { overview: 'Overview', exploded: 'Exploded', wiring: 'Signals', underside: 'Underside' }],
  ['Phone', { sensors: 'Sensors', taptic: 'Taptic Engine', cut: 'Sensor cut', adapter: 'Adapter' }],
  ['Electronics', { hub: 'Sensor hub', esp32: 'ESP32-S3', buttons: 'Button pod', audio: 'Audio box', laptop: 'Laptop' }]
];
export const VIEW_LABELS = Object.assign({}, ...VIEW_GROUPS.map(([, views]) => views));
export const OTHER_LABELS = { plan: 'Plan', phone: 'Phone', wires: 'Sensor wires', top: 'Top', front: 'Front', side: 'Side', electronics: 'Electronics' };
// One line about each, for its tooltip.
export const VIEW_TIPS = {
  overview: 'The whole rig of this build', exploded: 'Every part moved apart', wiring: 'What runs along each wire', underside: 'The cradle and its hatch from below',
  sensors: 'Accelerometer and piezo on the glass', taptic: 'The motor, through the phone', cut: 'A cut through both sensors', adapter: 'The Lightning adapter and its rest',
  hub: 'The board that joins the sensors', esp32: 'The board that records motion', buttons: 'SYNC, MARK and the light', audio: 'What records the sound', laptop: 'Every trace, on one screen'
};
export const NUMBER_KEYS = ['overview', 'phone', 'sensors', 'electronics', 'underside', 'audio', 'top', 'front', 'side'];
// From below, the foam and the desk rigs show nothing but foam and glass.
export const CRADLE_VIEWS = ['underside'];
export const viewsHere = () => Object.keys(VIEW_LABELS).filter((name) => state.rig === 'cradle' || !CRADLE_VIEWS.includes(name));

// What a view switches on for as long as it is shown.
const cutAt = Math.round((rig.placement.mems.y_min_mm + rig.placement.mems.y_max_mm - rig.phone.length_mm) * 5) / 10;
export const VIEW_SETS = {
  plan: { flat: true }, exploded: { explodeTarget: 1 },
  sensors: { phoneOnly: true, showSensors: true, showArrows: true }, taptic: { phoneOnly: true, showSensors: true, showArrows: false, xrayMode: true, showTaptic: true },
  cut: { sectionCut: true, cutAxis: 'y', cutAt, cutFlip: false, noLaptop: true }
};
// What a view keeps solid while the rest fades: part names, or 'wires' for every wire and cable.
export const SPOTLIGHTS = { wiring: 'wires' };
