// Where everything sits in each rig: printed cradle, foam (Mode 1) or bare desk.
import * as THREE from 'three';
import { rig } from './data.js';
import { FOAM_MM } from './components.js';
import { phoneAside, state } from './state.js';
import { PD, PL, PW, world } from './units.js';
import { add, box, group, mat, rounded } from './parts.js';
import { createFoamTexture } from './textures.js';
import { addAnchor, registerComp } from './registry.js';
import { adapterSocket, breadboard, esp, pathCBoard, boardPlace, pullUsb, seatEspBoard, setAudioPortSide, soundcard } from './bench.js';
import { cradle, cradlePhoneY, hatch, padGroup, pads, openHatch, turnButtons } from './cradle.js';
import { POD_FLOOR, arm, base, cardSeat, boardSeat, cardTray, chooseTray, espTray, hubSeat, hubTray, jig, jigRest, mixerSeat, mixerTray, pathCSeat, pathCTray, pod, strip, trayTop } from './prints.js';
import { BREADBOARD_LIFT, hub } from './hub.js';
import { mixer, uca, umc, umc202 } from './audio.js';
import { controlBoard, podBoard, pressCap, setLight } from './controls.js';
import { placeArrivals, restArrivals } from './arrive.js';
import { keyPoint, memsGroup, phoneAssembly, piezoGroup, sensorAxes, sensorsGroup } from './phone.js';
import { movedAt, swingOf } from './vibration.js';

const CLOTH = 0.8;
const foamGroup = group(world);
export const foam1 = rounded(foamGroup, PW + 30, FOAM_MM, PL + 30, 3, mat(0xffffff, 0.96, 0.02, { map: createFoamTexture() }), 0, FOAM_MM / 2, 0);
registerComp(foam1, 'foam');
export const cloth = box(foamGroup, PW + 18, CLOTH, PL + 18, mat(0x74c7ec, 0.9), 0, FOAM_MM + CLOTH / 2, 0);
registerComp(cloth, 'cloth');
addAnchor('foam', foam1, 45, 12, 70);
// In every rig the adapter runs straight out from the port, a little short of full stretch, so that its cable bows and never pulls.
const adapter = rig.adapter, SOCKET_OUT = PL / 2 + adapter.overall_mm - adapter.tip_mm - adapter.slack_mm - adapter.body_mm / 2;
const SOCKET_R = adapter.body_diameter_mm / 2;
// On the foam the port is high above the desk, so an offcut of the same foam carries the socket at its height.
export const adapterRest = rounded(foamGroup, 34, FOAM_MM, 26, 3, mat(0xffffff, 0.96, 0.02, { map: createFoamTexture() }), 0, FOAM_MM / 2, -SOCKET_OUT);
registerComp(adapterRest, 'adapter_rest');

// Typing finger. The group's origin is the fingertip, so it can never pass the glass.
export const fingerGroup = group(phoneAssembly);
const fingerTilt = group(fingerGroup, 0, 7, 0);
fingerTilt.rotation.x = 0.5;
add(fingerTilt, new THREE.CapsuleGeometry(7, 45, 8, 20), mat(0xf2c6a0, 0.6), 0, 22.5, 0);
export function setFingerHeight(mm) {
  fingerGroup.position.copy(keyPoint);
  fingerGroup.position.y += mm;
}

// Positions are [x, y, z] in mm, turns are about the vertical axis.
const BREADBOARD = [-150, 0, -61.2];
const bench = {
  hub: [-100, 0, -26],
  boardC: [-95, 0, 24],
  soundcard: [190, 0, -20], audioSide: 1,
  socketTurn: Math.PI,
  controls: [-195, 0, -35.5], pod: [-185, 0, 85], umc: [235, 0, -57], umc202: [262, 0, -77], uca: [258, 0, -22.5], mixer: [122, 0, -60], mixerTurn: 0
};
const LAYOUTS = {
  cradle: {
    phoneY: cradlePhoneY, flip: 0, phoneLift: 60,
    hub: [hubSeat.x, hubSeat.y, hubSeat.z], boardC: [pathCSeat.x, pathCSeat.y, pathCSeat.z],
    soundcard: [cardSeat.x, cardSeat.y, cardSeat.z], audioSide: -1,
    socket: [0, rig.cradle.port_height_mm, SOCKET_OUT], socketTurn: 0,
    controls: [strip.x, strip.y, strip.z], pod: [-160, 0, 205], umc: [-335, 0, -107], umc202: [-250, 0, -143], uca: [-276, 0, -96], mixer: [mixerSeat.x, mixerSeat.y, mixerSeat.z], mixerTurn: Math.PI / 2
  },
  foam: { ...bench, socket: [0, FOAM_MM + SOCKET_R, -SOCKET_OUT], phoneY: FOAM_MM + CLOTH + PD / 2, flip: Math.PI, phoneLift: 25 },
  desk: { ...bench, socket: [0, SOCKET_R, -SOCKET_OUT], phoneY: PD / 2 + 0.15, flip: Math.PI, phoneLift: 25 }
};
// Face-down beside the cradle, while the tour fixes the sensors to it.
const ASIDE = { phoneX: 135, phoneY: PD / 2 + 0.15, phoneLift: 25 };
export const layoutNow = () => (phoneAside() ? { ...LAYOUTS.cradle, ...ASIDE } : LAYOUTS[state.rig]);
const SENSOR_DROP = 22, PAD_LIFT = 14, CLOTH_LIFT = 12;

export function applyLayout() {
  restArrivals();
  const L = LAYOUTS[state.rig], cradled = state.rig === 'cradle';
  cradle.visible = cradled;
  breadboard.position.set(...BREADBOARD);
  foamGroup.visible = state.rig === 'foam';
  const onBoard = boardPlace(state.espBoard);
  esp.position.set(...(cradled ? boardSeat(state.espBoard) : [BREADBOARD[0] + onBoard.x, 11.8, BREADBOARD[2] + onBoard.z]));
  esp.rotation.y = Math.PI;   // USB sockets towards the laptop
  seatEspBoard(state.espBoard, !cradled); chooseTray(state.espBoard);
  hub.position.set(...L.hub); hub.position.y += state.hubBuild === 'breadboard' ? BREADBOARD_LIFT : 0;
  pathCBoard.position.set(...L.boardC);
  soundcard.position.set(...L.soundcard); soundcard.rotation.y = Math.PI / 2;   // its plug towards you as well
  setAudioPortSide(L.audioSide);
  adapterSocket.position.set(...L.socket); adapterSocket.rotation.y = L.socketTurn;
  controlBoard.position.set(...L.controls);
  podBoard.position.set(...L.pod);
  [cradle, hatch, arm, base, hubTray, espTray, pathCTray, pod, mixerTray, cardTray].forEach((print) => { print.position.set(0, 0, 0); });
  podBoard.position.y += cradled ? POD_FLOOR : 0;
  if (cradled) pod.position.set(...L.pod);
  // Every audio box stands on the desk with its inputs towards you and its USB cable towards the laptop.
  umc.position.set(...L.umc); umc202.position.set(...L.umc202); uca.position.set(...L.uca);
  mixer.position.set(...L.mixer); mixer.rotation.y = L.mixerTurn;
  rest = new Map([...SPREAD.keys()].map((o) => [o, o.position.clone()]));
  phoneAssembly.rotation.set(L.flip, 0, phoneAside() ? Math.PI : 0);
  lying.copy(phoneAssembly.quaternion);
  setFingerHeight(30);
  placeMovingParts({ sway: 0, y: 0 });
}

// Exploded view of the cradle rig: how far each print moves, with whatever stands on it. It goes in four stages, which the
// animation plays one after the other: the cradle, the electronics base, what stands on the base, and what stands apart. A tray
// goes along with its base first. The sync board goes out past the ESP32 tray, so that neither hides the other.
const V = (...at) => new THREE.Vector3(...at);
export const CRADLE_LIFT = 26;
const WITH_BASE = [1, V(-45, 0, 0)];
const SPREAD = new Map([
  [hatch, [[0, V(0, 14 - CRADLE_LIFT, 0)]]], [arm, [[0, V(0, CRADLE_LIFT, 46)]]], [base, [WITH_BASE]], [controlBoard, [WITH_BASE, [2, V(-40, 14, 0)]]],
  ...[hubTray, hub].map((o) => [o, [WITH_BASE, [2, V(0, 34, 0)]]]), ...[espTray, esp].map((o) => [o, [WITH_BASE, [2, V(-15, 34, 0)]]]),
  ...[pathCTray, pathCBoard].map((o) => [o, [WITH_BASE, [2, V(0, 34, -14)]]]),
  ...[[pod, V(20, 0, 0)], [podBoard, V(20, 26, 0)], [cardTray, V(-85, 0, 0)], [soundcard, V(-85, 24, 0)], [mixerTray, V(-115, 0, 0)], [mixer, V(-115, 24, 0)],
    [uca, V(-120, 0, 0)], [umc, V(-85, 0, 0)], [umc202, V(-115, 0, 0)]].map(([o, away]) => [o, [[3, away]]])
]);
const memsRest = memsGroup.position.y, piezoRest = piezoGroup.position.y;
let rest = new Map();
const padRest = pads.map((pad) => pad.position.clone());

const lying = new THREE.Quaternion(), swayed = new THREE.Vector3(), tilted = new THREE.Quaternion();   // how the phone lies, and how far its motor has moved it
// Exploded view, vibration, and whatever an animation moves.
export function placeMovingParts({ sway = 0, y: rises = 0 } = {}) {
  restArrivals();
  const { fx } = state, L = layoutNow(), stage = (i) => fx.explode?.[i] ?? state.explodeCurrent;
  const e = stage(0), cradled = state.rig === 'cradle', lift = cradled ? e * CRADLE_LIFT : 0;
  SPREAD.forEach((moves, o) => { if (cradled) { o.position.copy(rest.get(o)); moves.forEach(([i, away]) => o.position.addScaledVector(away, stage(i))); } });
  cradle.position.y = lift;
  const opened = fx.hatch ?? 0;   // first the buttons turn, then the hatch swings out
  if (!cradled) hatch.position.set(0, 0, 0);
  openHatch(Math.max(0, opened * 2 - 1));
  turnButtons(state.missing?.has('cradle_hatch') ? 1 : Math.max(e, Math.min(1, opened * 2)));   // open while the hatch is out
  if (!cradled) esp.position.copy(rest.get(esp));
  esp.position.y += fx.espLift ?? 0;
  pullUsb(state.espBoard, fx.usbOut ?? 0);
  ['sw1', 'sw2'].forEach((name) => pressCap(name, fx.press?.[name] ?? 0));
  setLight(fx.light ?? 1);
  // The jig lies on the phone while the tour sets the sensors, and beside the cradle otherwise.
  if (phoneAside()) { jig.position.set(L.phoneX, L.phoneY, 0); jig.rotation.z = Math.PI; } else { jig.position.set(jigRest.x + 40 * e, jigRest.y, jigRest.z); jig.rotation.z = 0; }
  const gently = (t) => t ** 2 * (3 - 2 * t);   // starts and lands softly
  const out = gently(state.outCurrent), others = Math.max(e, gently(state.lowering), gently(fx.out ?? 0));
  const raised = lift + Math.max(others, out) * L.phoneLift, left = cradled && !state.showSensors ? Math.max(0, out - others) * L.phoneLift : 0;
  swingOf(state.rig, sway, swayed, tilted);
  phoneAssembly.quaternion.copy(lying).multiply(tilted);
  phoneAssembly.position.set(L.phoneX ?? 0, L.phoneY + raised + rises, 0).add(swayed.applyQuaternion(lying));
  adapterSocket.position.y = L.socket[1] + raised;   // the adapter stays in the phone when that is lifted out
  sensorsGroup.position.y = -e * SENSOR_DROP - left;   // away from the rear glass, whichever way up it is; and left behind when the phone is lifted out bare
  memsGroup.position.y = memsRest - (fx.sensorDrop?.mems ?? 0); piezoGroup.position.y = piezoRest - (fx.sensorDrop?.piezo ?? 0);
  sensorAxes.scale.setScalar(Math.max(1e-3, fx.arrows ?? 1));
  padGroup.position.y = e * PAD_LIFT;
  // The pads give a little: their tops follow the phone, their undersides stay put.
  pads.forEach((pad, i) => {
    const rest = padRest[i], height = pad.geometry.parameters.height;
    pad.scale.y = 1 + rises / height;
    movedAt(state.rig, sway, rest, swayed);
    pad.position.set(rest.x + swayed.x / 2, rest.y + rises / 2, rest.z + swayed.z / 2);
  });
  cloth.position.y = FOAM_MM + CLOTH / 2 + e * CLOTH_LIFT;
  placeArrivals();   // what a step of the build tour brings in
}
// Runs *look* with every part where it will come to rest, so that a camera can be fitted to that. Nothing is drawn meanwhile.
export function atRest(look) {
  const { explodeCurrent, outCurrent, lowering, fx } = state, still = { sway: 0, y: 0 };
  Object.assign(state, { explodeCurrent: state.explodeTarget, outCurrent: Number(state.phoneOut), lowering: 0, fx: {} });
  placeMovingParts(still);
  const seen = look();
  Object.assign(state, { explodeCurrent, outCurrent, lowering, fx });
  placeMovingParts(still);
  return seen;
}
