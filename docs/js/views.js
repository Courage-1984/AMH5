// The views: where the camera stands, and the settings that make each one worth a look.
import * as THREE from 'three';
import { rig } from './data.js';
import { state } from './state.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
// Each is [target, the direction the camera looks from, radius], in millimetres. Instead of a target and a radius it may name
// *parts*: then it frames those, wherever this build has them, with *room* around them. *fit* frames the whole rig of this build.
export const VIEWS = {
  cradle: {
    overview: { fit: true, from: V(0.22, 0.85, 0.8) }, plan: [V(-125, 8, 40), V(0, 1, 5e-4), 235],
    exploded: [V(-120, 30, 45), V(0.3, 0.75, 0.9), 270], wiring: [V(-125, 10, 45), V(-0.15, 0.9, 0.6), 225],
    underside: [V(0, 3, 40), V(-0.3, -0.85, 0.5), 118],
    phone: [V(0, 20, 0), V(0.25, 0.9, 0.5), 88], sensors: [V(0, 14, 45), V(-0.55, 0.65, 0.75), 48],
    taptic: [V(-8, 20, 38), V(-0.25, -0.9, 0.4), 58], cut: [V(-6, 13, 44), V(-0.2, 0.45, 1), 50], adapter: [V(0, 16, 122), V(0.8, 0.55, 0.45), 62],
    wires: [V(-58, 13, 42), V(-0.25, 0.85, 0.6), 42], hub: { parts: ['sensor_hub', 'sensor_connector'], from: V(-0.35, 0.85, 0.6), room: 1.05 },
    esp32: { parts: ['esp32'], from: V(-0.5, 0.8, -0.6), room: 1.3 }, buttons: [V(-160, 12, 205), V(-0.35, 0.9, 0.45), 58],
    audio: { parts: ['umc202hd', 'umc404hd', 'uca222', 'mixer_board'], from: V(0.1, 0.75, 0.75), room: 1 },
    top: [V(-125, 8, 40), V(0, 1, 5e-4), 235], front: [V(-125, 16, 5), V(0, 0, 1), 215], side: [V(-52, 16, 40), V(1, 0, 0), 190],
    electronics: [V(-124, 12, 30), V(-0.25, 0.9, 0.6), 78]
  },
  bench: {
    overview: { fit: true, from: V(0.22, 0.85, 0.75) }, plan: [V(60, 10, -30), V(0, 1, 5e-4), 225],
    exploded: [V(-20, 30, -20), V(0.4, 0.55, 0.8), 130], wiring: [V(55, 10, -25), V(0.1, 0.9, 0.6), 215],
    underside: [V(0, 20, 0), V(-0.35, -0.85, 0.5), 95],
    phone: [V(0, 28, 0), V(0.4, 0.9, 0.35), 88], sensors: [V(0, 30, -45), V(0.35, 0.85, -0.5), 48],
    taptic: [V(-8, 30, -40), V(0.3, 0.9, -0.35), 58], cut: [V(-6, 28, -44), V(0.2, 0.45, -1), 54], adapter: [V(0, 24, -118), V(0.8, 0.6, -0.45), 56],
    wires: [V(-55, 24, -40), V(0.15, 0.85, -0.6), 46], hub: { parts: ['sensor_hub', 'sensor_connector'], from: V(-0.35, 0.85, 0.6), room: 1.05 },
    esp32: { parts: ['esp32'], from: V(-0.5, 0.8, -0.6), room: 1.3 }, buttons: [V(-185, 8, 85), V(-0.35, 0.9, 0.45), 58],
    audio: { parts: ['umc202hd', 'umc404hd', 'uca222', 'mixer_board'], from: V(0.1, 0.75, 0.75), room: 1 },
    top: [V(-15, 10, -40), V(0, 1, 5e-4), 185], front: [V(-15, 16, -30), V(0, 0, 1), 150], side: [V(-15, 16, -30), V(-1, 0, 0), 120],
    electronics: [V(-130, 12, -45), V(0.45, 0.85, 0.5), 90]
  }
};
export const VIEW_NAMES = Object.keys(VIEWS.cradle);

// The ones that the Views button goes through, in groups. Top, Front and Side are left to the orbit ball; they and
// Electronics still have their old number keys and links.
export const VIEW_GROUPS = [
  ['Whole rig', { overview: 'Overview', plan: 'Plan', exploded: 'Exploded', wiring: 'Wiring only', underside: 'Underside' }],
  ['Phone', { phone: 'Phone', sensors: 'Sensors', taptic: 'Taptic Engine', cut: 'Sensor cut', adapter: 'Adapter' }],
  ['Electronics', { wires: 'Sensor wires', hub: 'Sensor hub', esp32: 'ESP32-S3', buttons: 'Button pod', audio: 'Audio box' }]
];
export const VIEW_LABELS = Object.assign({}, ...VIEW_GROUPS.map(([, views]) => views));
// One line about each, for its tooltip.
export const VIEW_TIPS = {
  overview: 'The whole rig of this build', plan: 'Straight down, without perspective', exploded: 'Every part moved apart', wiring: 'Wires solid, parts faded', underside: 'From below the desk',
  phone: 'The phone where it lies', sensors: 'Accelerometer and piezo on the glass', taptic: 'The motor, through the phone', cut: 'A cut through both sensors', adapter: 'The Lightning adapter and its rest',
  wires: 'From the sensors to the hub', hub: 'The board that joins the sensors', esp32: 'The board that records motion', buttons: 'SYNC, MARK and the light', audio: 'What records the sound'
};
export const NUMBER_KEYS = ['overview', 'phone', 'sensors', 'electronics', 'underside', 'audio', 'top', 'front', 'side'];
// From below, the foam and the desk rigs show nothing but foam and glass.
export const CRADLE_VIEWS = ['underside'];
export const viewsHere = () => Object.keys(VIEW_LABELS).filter((name) => state.rig === 'cradle' || !CRADLE_VIEWS.includes(name));

// What a view switches on for as long as it is shown.
const cutAt = Math.round((rig.placement.mems.y_min_mm + rig.placement.mems.y_max_mm - rig.phone.length_mm) * 5) / 10;
export const VIEW_SETS = {
  plan: { flat: true }, exploded: { explodeTarget: 1 }, taptic: { xrayMode: true, shellOpacity: 0 },
  cut: { sectionCut: true, cutAxis: 'y', cutAt, cutFlip: false }
};
// What a view keeps solid while the rest fades: part names, or 'wires' for every wire and cable.
export const SPOTLIGHTS = { sensors: ['mems', 'piezo'], wiring: 'wires' };
