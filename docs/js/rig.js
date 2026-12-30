// Where everything sits in each rig: printed cradle, foam (Mode 1) or bare desk.
import * as THREE from 'three';
import { rig } from './data.js';
import { FOAM_MM } from './components.js';
import { phoneAside, state } from './state.js';
import { PD, PL, PW, world } from './units.js';
import { add, box, group, mat, rounded } from './parts.js';
import { createFoamTexture } from './textures.js';
import { addAnchor, registerComp } from './registry.js';
import { adapterSocket, breadboard, esp, pathCBoard, boardPlace, seatEspBoard, setAudioPortSide, soundcard } from './bench.js';
import { cradle, cradlePhoneY, hatch, padGroup, pads, turnButtons } from './cradle.js';
import { POD_FLOOR, arm, base, cardSeat, boardSeat, cardTray, chooseTray, espTray, hubSeat, hubTray, jig, jigRest, mixerSeat, mixerTray, pathCSeat, pathCTray, pod, strip, trayTop } from './prints.js';
import { BREADBOARD_LIFT, hub } from './hub.js';
import { mixer, uca, umc, umc202 } from './audio.js';
import { controlBoard, podBoard } from './controls.js';
import { keyPoint, phoneAssembly, sensorsGroup } from './phone.js';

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
// Face-down beside the cradle, while the guide fixes the sensors to it.
const ASIDE = { phoneX: 135, phoneY: PD / 2 + 0.15, phoneLift: 25 };
export const layoutNow = () => (phoneAside() ? { ...LAYOUTS.cradle, ...ASIDE } : LAYOUTS[state.rig]);
const SENSOR_DROP = 22, PAD_LIFT = 14, CLOTH_LIFT = 12;

export function applyLayout() {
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
  setFingerHeight(30);
  placeMovingParts({ x: 0, y: 0, z: 0 });
}

// Exploded view of the cradle rig: how far each print moves, with whatever stands on it.
const V = (...at) => new THREE.Vector3(...at);
export const CRADLE_LIFT = 26;
const SPREAD = new Map([
  [hatch, V(0, 14 - CRADLE_LIFT, 0)], [arm, V(0, CRADLE_LIFT, 46)], [base, V(-45, 0, 0)], [controlBoard, V(-45, 14, 0)],
  ...[hubTray, hub].map((o) => [o, V(-45, 34, 0)]), ...[espTray, esp].map((o) => [o, V(-75, 34, 0)]), ...[pathCTray, pathCBoard].map((o) => [o, V(-45, 34, -14)]),
  [pod, V(20, 0, 0)], [podBoard, V(20, 26, 0)], [cardTray, V(-85, 0, 0)], [soundcard, V(-85, 24, 0)], [mixerTray, V(-115, 0, 0)], [mixer, V(-115, 24, 0)],
  [uca, V(-120, 0, 0)], [umc, V(-85, 0, 0)], [umc202, V(-115, 0, 0)]
]);
let rest = new Map();
const padRest = pads.map((pad) => pad.position.clone());

// Exploded view and vibration.
export function placeMovingParts(shake) {
  const L = layoutNow(), e = state.explodeCurrent, cradled = state.rig === 'cradle', lift = cradled ? e * CRADLE_LIFT : 0;
  SPREAD.forEach((away, o) => { if (cradled) o.position.copy(rest.get(o)).addScaledVector(away, e); });
  cradle.position.y = lift;
  turnButtons(state.missing?.has('cradle_hatch') ? 1 : e);   // open while the hatch is out
  // The jig lies on the phone while the guide sets the sensors, and beside the cradle otherwise.
  if (phoneAside()) { jig.position.set(L.phoneX, L.phoneY, 0); jig.rotation.z = Math.PI; } else { jig.position.set(jigRest.x + 40 * e, jigRest.y, jigRest.z); jig.rotation.z = 0; }
  const gently = (t) => t ** 2 * (3 - 2 * t);   // starts and lands softly
  const raised = lift + Math.max(e, gently(state.lowering), gently(state.outCurrent)) * L.phoneLift;
  phoneAssembly.position.set((L.phoneX ?? 0) + shake.x, L.phoneY + raised + shake.y, shake.z);
  adapterSocket.position.y = L.socket[1] + raised;   // the adapter stays in the phone when that is lifted out
  sensorsGroup.position.y = -e * SENSOR_DROP;   // away from the rear glass, whichever way up it is
  padGroup.position.y = e * PAD_LIFT;
  // The pads give a little: their tops follow the phone, their undersides stay put.
  pads.forEach((pad, i) => {
    const rest = padRest[i], height = pad.geometry.parameters.height;
    pad.scale.y = 1 + shake.y / height;
    pad.position.set(rest.x + shake.x / 2, rest.y + shake.y / 2, rest.z);
  });
  cloth.position.y = FOAM_MM + CLOTH / 2 + e * CLOTH_LIFT;
}
