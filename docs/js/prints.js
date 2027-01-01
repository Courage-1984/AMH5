// The other prints, built from CradleSpec: the adapter's arm, the electronics base with its trays, the button pod, the
// trays for the mixer and the sound card, and the sensor jig. Only the arm touches the cradle. All in millimetres.
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { box, boardSpec, cylinder, group, mat, mouthOf } from './parts.js';
import { addAnchor, registerComp, showOnly } from './registry.js';
import { ARM_X, PEG, PEG_HOLE, PILOT, SCREW_HOLE, armPegZ, armScrewZ, block, cableRest, corners, feet, floorTop, hatch, hatchButtons, nameOn, outerX, outerZ, padMat, post, shell, shellMat, tieSlots, wedge } from './cradle.js';
import { rowZ } from './hub.js';

const c = rig.cradle, foot = c.foot_mm, wall = c.wall_mm, tape = c.foam_tape_mm;
const rimTop = foot + 15, low = floorTop + 3;
const part = (parent) => (x0, x1, y0, y1, z0, z1, holes) => block(parent, shellMat, x0, x1, y0, y1, z0, z1, 'print', holes);
const tapeMat = mat(0x313244, 0.98);
// Printed stops around a board, so that no plug pulled out of it can drag it along. *halfX* and *halfZ* are half its size, *skip* names
// the stops that something else replaces: 'x+' or 'z-', followed by the end it is nearer to.
const play4 = c.board_play_mm, [SCREW, headAcross, headHigh] = c.tray_screw_mm;
const half = (key) => { const [across, along] = boardSpec(key).size_mm; return [across / 2, along / 2]; };
function stops(parent, { x, z, halfX, halfZ, from, to, inset = 2, skip = [] }) {
  const add = part(parent), span = (sign, a, b) => [sign * a, sign * b].sort((p, q) => p - q);
  [-1, 1].forEach((side) => [-1, 1].forEach((end) => {
    const name = (axis, sign, other) => `${axis}${sign > 0 ? '+' : '-'}${other > 0 ? '+' : '-'}`;
    const [out0, out1] = span(side, halfX + play4, halfX + play4 + 2), [along0, along1] = span(end, halfZ - inset - 6, halfZ - inset);
    if (!skip.includes(name('x', side, end))) add(x + out0, x + out1, from, to, z + along0, z + along1);
    const [far0, far1] = span(side, halfZ + play4, halfZ + play4 + 2), [across0, across1] = span(end, halfX - inset - 6, halfX - inset);
    if (!skip.includes(name('z', side, end))) add(x + across0, x + across1, from, to, z + far0, z + far1);
  }));
}
const foam = (parent, name, w, d, x, y, z) => { const strip = box(parent, w, tape, d, tapeMat, x, y + tape / 2, z); strip.name = name; registerComp(strip, 'module_foam'); };

// --- Electronics base. From the phone outwards: the hub's tray, the ESP32-S3's tray, the sync board. ---
export const base = group(world), hubTray = group(world), espTray = group(world), pathCTray = group(world);
const [baseLong, baseWide] = c.electronics_base_mm;
const innerX = -outerX - c.cradle_gap_mm, farX = innerX - baseWide, z0 = outerZ - baseLong, z1 = outerZ;
const onBase = part(base);
export const trayTop = floorTop + c.tray_floor_mm;
// Row 1 of the hub lies where the first sensor wire leaves the cavity.
export const hubSeat = { x: innerX - 33.5, y: trayTop, z: az(c.hub_first_row_y_mm) - rowZ(1) };
// The ESP32-S3's tray reaches the base's edge towards the laptop, where its cable leaves. Every board keeps its USB end in the same place.
const t = rig.esp32_tray, espTrayX = hubSeat.x - 38.4, espFrom = z0 + 0.3;
const onEspTray = ([across, along]) => [espTrayX + across, espFrom + along];
export const espSeat = { x: espTrayX, floor: trayTop + t.lift_mm, usbEnd: espFrom + t.usb_end_mm };
// Where the middle of a board sits: they turn their USB sockets towards the laptop.
export const boardSeat = (name) => { const [long, , thick] = rig.esp32_boards[name].size_mm; return [espSeat.x, espSeat.floor + thick / 2, espSeat.usbEnd + long / 2]; };
const stripX = [farX, farX + c.sync_strip_width_mm];
const [syncX, syncZ] = half('sync');
export const strip = { x: stripX[0] + wall + play4 + syncX, y: floorTop + tape, z: z0 + wall + play4 + syncZ };   // against the outer wall and the one towards the laptop
// Where each tray goes: its middle, two pegs and one screw.
const trayX = innerX - 2.5 - c.hub_tray_mm[1] / 2, trayZ = hubSeat.z;
// The Path C board lies in the corner furthest from the ESP32-S3's antenna.
const [pcLong, pcWide] = c.path_c_tray_mm;
export const pathCSeat = { x: innerX - 2.5 - pcWide / 2, y: trayTop, z: z0 + wall + 1 + pcLong / 2 };
const TRAYS = [
  { id: 'hub_tray', print: hubTray, size: c.hub_tray_mm, x: trayX, z: trayZ, pegs: [[hubSeat.x - 4, trayZ - 26.9], [hubSeat.x - 4, trayZ + 26.9]], screw: [hubSeat.x + 26, trayZ - 27] },
  { id: 'esp32_tray', pegs: t.pegs_mm.map(onEspTray), screw: onEspTray(t.screw_mm) },   // the same for every board; the trays themselves are below
  { id: 'path_c_tray', print: pathCTray, size: c.path_c_tray_mm, x: pathCSeat.x, z: pathCSeat.z, pegs: [[pathCSeat.x - 18, pathCSeat.z - 16.4], [pathCSeat.x + 18, pathCSeat.z + 16.4]], screw: [pathCSeat.x - 18, pathCSeat.z + 16.4] }
];
export const lanes = { x: hubSeat.x - 19, pitch: 1.5 };
// Every cable that leaves the base is tied down into a block of its own, before it reaches a soldered joint or a plug. The USB cable's
// block is on the ESP32-S3's tray, for its place depends on the board.
export const holds = {
  pod: { x: strip.x, y: strip.y + 7.8, z: z1 - 15, radius: 2, along: 'z' },
  piezo: { x: espSeat.x, y: 20.6, z: 77, radius: 1.5, along: 'x' }   // past the longest board's antenna
};
// The edge is cut back under the ESP32-S3's cable tie, so that the strip can go round its tray.
const cutBack = z0 + 6.5, notch = [espTrayX - t.width_mm / 2 - 1, espTrayX + t.width_mm / 2 + 1];
onBase(farX, innerX, foot, floorTop, cutBack, z1, [...TRAYS.map(({ screw: [x, z] }) => ({ x, z, r: PILOT })), ...Object.values(holds).flatMap(tieSlots)]);
onBase(farX, notch[0], foot, floorTop, z0, cutBack); onBase(notch[1], innerX, foot, floorTop, z0, cutBack);
onBase(innerX - 2, innerX, floorTop, floorTop + 2.5, z0 + wall, z1 - wall);                  // low where the sensor wires arrive
onBase(hubSeat.x - 18, innerX, floorTop, rimTop, z0, z0 + wall);
onBase(farX, stripX[1], floorTop, rimTop, z0, z0 + wall);
onBase(strip.x + 8, innerX, floorTop, rimTop, z1 - wall, z1);
onBase(farX, strip.x - 8, floorTop, rimTop, z1 - wall, z1);
onBase(strip.x - 8, strip.x + 8, floorTop, low, z1 - wall, z1);                              // the pod's lead leaves here
const syncOut = strip.z + mouthOf('sync', 'sync').at[2];   // the sync plug's middle, which leaves over a low piece of the wall
[[z0 + wall, syncOut - 7, rimTop], [syncOut - 7, syncOut + 7, low + 1], [syncOut + 7, z1 - wall, rimTop]].forEach(([from, to, top]) => onBase(farX, farX + wall, floorTop, top, from, to));
foam(base, 'sync', 12, 70, strip.x, floorTop, strip.z);
// The sync board lies on foam tape between the outer wall and these stops.
const boardThick = 4.6;   // from the feet of a perfboard to its top
stops(base, { x: strip.x, z: strip.z, halfX: syncX, halfZ: syncZ, from: floorTop, to: strip.y + boardThick - 0.1, inset: 0, skip: ['x--', 'x-+', 'z--', 'z-+'] });
const clips = group(base);
Object.values(holds).forEach((hold) => cableRest(clips, shellMat, hold, floorTop, 'print'));
registerComp(clips, 'cable_clips');
feet(base, corners(farX, innerX, z0, z1));

// Each tray drops over two pegs and one nylon screw holds it.
const fixings = ({ pegs, screw: [x, z] }) => [...pegs.map(([px, pz]) => ({ x: px, z: pz, r: PEG_HOLE })), { x, z, r: SCREW_HOLE }];
TRAYS.forEach((tray) => {
  const { print, size, x, z, pegs, screw: [sx, sz] } = tray;
  pegs.forEach(([px, pz]) => post(base, shellMat, px, pz, PEG, floorTop, floorTop + c.tray_floor_mm + 1, 'print'));
  if (!print) return;
  const [long, wide] = size;
  part(print)(x - wide / 2, x + wide / 2, floorTop, trayTop, z - long / 2, z + long / 2, fixings(tray));
  screwHead(print, sx, trayTop, sz);
});
function screwHead(parent, x, y, z) {   // a nylon M3 × 6 mm screw with a cheese head, down through the tray or the arm into the print below
  cylinder(parent, headAcross / 2, headHigh, mat(0xe6e9ef, 0.5), x, y + headHigh / 2, z, 20);
  cylinder(parent, PILOT - 0.02, SCREW, mat(0xe6e9ef, 0.5), x, y - SCREW / 2, z, 20);
  box(parent, 3.6, 0.2, 0.7, mat(0x45475a), x, y + headHigh + 0.02, z);
}

// Stops at all four corners of the hub's board: high ones at its ends, and low ones at its sides, under the plugs and the wires.
const [hubLong, hubWide] = rig.hub.board_mm;
stops(hubTray, { x: hubSeat.x, z: hubSeat.z, halfX: hubWide / 2, halfZ: hubLong / 2, from: trayTop, to: trayTop + boardThick - 0.2 });
// The Path C board is held in the same way. On the side of the phone the stops leave room for the plug.
const [pathCX, pathCZ] = half('path_c');
stops(pathCTray, { x: pathCSeat.x, z: pathCSeat.z, halfX: pathCX, halfZ: pathCZ, from: trayTop, to: trayTop + boardThick - 0.2, inset: 1.6, skip: ['z--', 'z-+', 'z+-', 'z++'] });
[-1, 1].forEach((side) => [-8, 8].forEach((dx) => part(pathCTray)(pathCSeat.x + dx - 3, pathCSeat.x + dx + 3, trayTop, trayTop + boardThick - 0.2,
  ...[side * (pathCZ + play4), side * (pathCZ + play4 + 2)].sort((a, b) => a - b).map((dz) => pathCSeat.z + dz))));

// The ESP32-S3's tray, once for each board: the same floor, pegs and screw, and stops that fit that board only. The board stands on two
// bars. A hook beside pin 12 of each header holds it down: no wire lands there, and nothing hard stands beside the antenna.
export const espTrays = {};
export let espStop = null;   // the stops behind the chosen board's USB end
const usbStops = {};
Object.entries(rig.esp32_boards).forEach(([name, b]) => {
  const on = group(espTray), onTray = part(on), hookGroup = group(on), onHooks = part(hookGroup), [long, wide, boardThick] = b.size_mm, [trayLong] = b.tray_mm;
  const { usbEnd, floor: under } = espSeat, boardTop = under + boardThick, farEnd = usbEnd + long, play = t.play_mm, thickness = t.post_mm;
  const middleX = espTrayX, usb = b.sockets.find((s) => s.native), tie = { x: middleX - usb.x_mm, y: boardTop + b.socket_mm[2] / 2, z: espFrom + t.tie_mm, radius: 2.2, along: 'z' };
  onTray(middleX - t.width_mm / 2, middleX + t.width_mm / 2, floorTop, trayTop, espFrom, espFrom + trayLong, [...fixings(TRAYS.find((tray) => tray.id === 'esp32_tray')), ...tieSlots(tie)]);
  cableRest(on, shellMat, tie, trayTop, 'print');
  const both = ([[a0, a1], [b0, b1]]) => [[usbEnd + a0, usbEnd + a1], [farEnd - b1, farEnd - b0]];
  both(t.rests_mm).forEach(([from, to]) => onHooks(middleX - t.rest_wide_mm / 2, middleX + t.rest_wide_mm / 2, trayTop, under, from, to));
  const hookZ = usbEnd + b.last_pin_mm + (22 - t.hook_pin) * rig.breadboard_pitch_mm, [hook0, hook1] = [hookZ - t.hook_long_mm / 2, hookZ + t.hook_long_mm / 2];
  [-1, 1].forEach((side) => {
    const edge = middleX + side * wide / 2, face = edge + side * play, span = (p, q) => [Math.min(p, q), Math.max(p, q)], post3 = span(face, face + side * thickness);
    // Thicker at the root. The lip is sloped on top, so the board clicks past it, and flat below, so it stays.
    const near = edge + side * t.hook_play_mm, reach = t.lip_mm + t.hook_play_mm;
    onHooks(...span(near, face + side * thickness), trayTop, boardTop + 0.1 + reach, hook0, hook1);
    onHooks(...span(edge - side * 1.1, face + side * thickness), trayTop, trayTop + 1.5, hook0 - 1, hook1 + 1);
    onHooks(...span(edge - side * 0.4, face + side * thickness), trayTop + 1.5, trayTop + 2.5, hook0 - 0.5, hook1 + 0.5);
    wedge(hookGroup, shellMat, [...span(edge - side * t.lip_mm, near + side * 0.05), hook0, hook1], [near + side * 0.05, near + side * 0.05, hook0, hook1], boardTop + 0.1, boardTop + 0.1 + reach, 'print');
    both(t.guides_mm).forEach(([from, to]) => onHooks(...post3, trayTop, boardTop, from, to));
    // At the antenna's end only the corners reach the board. The antenna passes between and above them.
    onHooks(...span(middleX + side * t.stop_from_centre_mm, middleX + side * (wide / 2 - 0.3)), trayTop, boardTop - 0.2, farEnd + play, farEnd + play + t.stop_mm);
  });
  onHooks(middleX - wide / 2 + 0.3, middleX + wide / 2 - 0.3, trayTop, trayTop + t.end_wall_mm, farEnd + play, farEnd + play + t.stop_mm);
  // Behind the USB end, beside the plug's body and never behind it: these take the pull when the cable comes out.
  usbStops[name] = group(hookGroup);
  b.tray_stops_mm.forEach(([from, to]) => part(usbStops[name])(middleX - to, middleX - from, trayTop, boardTop - 0.2, usbEnd - play - t.stop_mm, usbEnd - play));
  screwHead(on, TRAYS[1].screw[0], trayTop, TRAYS[1].screw[1]);
  nameOn(on, 'esp32_tray', 26, middleX, trayTop, espFrom + 16.2, { depth: 2.6, text: `${rig.prints.esp32_tray.label} ${b.tray_mark}` });
  registerComp(hookGroup, 'board_hooks');
  espTrays[name] = on;
});
export function chooseTray(name) { showOnly(espTray, espTrays, name); espStop = usbStops[name]; }

// --- The arm carries the Lightning adapter straight out from the port. It sits on the cradle's lip and is part of it once
// screwed on. Only soft foam touches the adapter, and only its round socket. The audio lead is held firmly at the far end. ---
export const arm = group(world);
const [armLong, armWide] = c.arm_mm, armFrom = outerZ + 0.4, armTo = armFrom + armLong, armTop = floorTop + c.floor_mm;
const portZ = PL / 2, portY = c.port_height_mm, socketR = rig.adapter.body_diameter_mm / 2;
const onArm = part(arm);
export const leadClamp = { x: 0, y: 14.6, z: portZ + c.arm_clamp_mm, radius: 3.1, along: 'z' };
onArm(-armWide / 2, armWide / 2, floorTop, armTop, armFrom, armTo, [...[-ARM_X, ARM_X].flatMap((x) => [{ x, z: armPegZ, r: PEG_HOLE }, { x, z: armScrewZ, r: SCREW_HOLE }]), ...tieSlots(leadClamp)]);
// The ribs run over the joint as well: that is where a push on the far end bends it most.
[-1, 1].forEach((side) => onArm(...[side * armWide / 2, side * (armWide / 2 - 2.4)].sort((a, b) => a - b), armTop, armTop + 6, armFrom, armTo));
[-ARM_X, ARM_X].forEach((x) => screwHead(arm, x, armTop, armScrewZ));
// The saddle: a trough of the pads' foam, open at the top and at both ends, so the socket can lie wherever its length asks for.
const [saddleFrom, saddleTo] = c.arm_saddle_mm.map((z) => portZ + z), UNDER = 6, BESIDE = 4;
const saddle = group(arm), saddleFloor = portY - socketR - UNDER;
onArm(-socketR - BESIDE - 2.4, socketR + BESIDE + 2.4, armTop, saddleFloor, saddleFrom, saddleTo);
const foamPiece = (x0, x1, y0, y1) => box(saddle, x1 - x0, y1 - y0, saddleTo - saddleFrom, padMat, (x0 + x1) / 2, (y0 + y1) / 2, (saddleFrom + saddleTo) / 2);
foamPiece(-socketR - BESIDE, socketR + BESIDE, saddleFloor, portY - socketR);
[-1, 1].forEach((side) => {
  const xs = (from, to) => [side * from, side * to].sort((a, b) => a - b);
  foamPiece(...xs(socketR, socketR + BESIDE), portY - socketR, portY);
  onArm(...xs(socketR + BESIDE, socketR + BESIDE + 2.4), saddleFloor, portY, saddleFrom, saddleTo);
});
// The strain relief: the audio lead is tied down here, beyond its own plug.
onArm(-5.8, 5.8, armTop, leadClamp.y - 2.2, leadClamp.z - 4, leadClamp.z + 4);
[-1, 1].forEach((side) => onArm(...[side * 3.2, side * 5.8].sort((a, b) => a - b), leadClamp.y - 2.2, leadClamp.y + 2.8, leadClamp.z - 4, leadClamp.z + 4));
nameOn(arm, 'cradle_arm', 30, 0, armTop, portZ + 92, { turn: Math.PI / 2, depth: 4 });
registerComp(saddle, 'adapter_saddle');
// A fifth rigid foot would make the cradle rock, so the one under the arm is soft foam.
const [footWide, footLong] = c.arm_foot_mm;
export const armFoot = box(arm, footWide, floorTop, footLong, padMat, 0, floorTop / 2, armTo - 14);
registerComp(armFoot, 'arm_foot');

// --- Button pod: stands on the desk, joined to the base by its lead only. ---
export const pod = group(world);
const [podLong, podWide] = c.button_pod_mm, px = podWide / 2, pz = podLong / 2;
export const POD_FLOOR = foot + 2;
const onPod = part(pod);
// The lead is tied down where it comes in, so a pull on it stops at the pod and not at a soldered joint.
export const podHold = { x: -px + 4, y: POD_FLOOR + 13, z: -13, radius: 2, along: 'x' };
onPod(-px, px, foot, POD_FLOOR, -pz, pz, tieSlots(podHold));
[-1, 1].forEach((side) => onPod(-px, px, POD_FLOOR, foot + 13, side > 0 ? pz - 2 : -pz, side > 0 ? pz : -pz + 2));
onPod(px - 2, px, POD_FLOOR, foot + 13, -pz + 2, pz - 2);
onPod(-px, -px + 2, POD_FLOOR, foot + 13, -4, pz - 2);
cableRest(pod, shellMat, podHold, POD_FLOOR, 'print');
const [podX, podZ] = half('pod');
stops(pod, { x: 0, z: 0, halfX: podX, halfZ: podZ, from: POD_FLOOR, to: POD_FLOOR + boardThick - 0.1, inset: 3, skip: ['x--'] });
nameOn(pod, 'button_pod', 34, 0, foot + 7, pz, { upright: true, depth: 5 }).position.z = pz + 0.03;
feet(pod, corners(-px + 5, px - 5, -pz, pz));   // clear of the slots for the lead's tie

// --- Mixer tray: the phone's mixer, wherever left and right share one input. Both plugs stay outside it. ---
export const mixerTray = group(world), cardTray = group(world);
const [mixLong, mixWide] = c.mixer_tray_mm;
export const mixerSeat = { x: farX - 92.5, y: floorTop + tape, z: 60 };
const mX = [mixerSeat.x - mixWide / 2, mixerSeat.x + mixWide / 2], mZ = [mixerSeat.z - mixLong / 2, mixerSeat.z + mixLong / 2];
const onMix = part(mixerTray);
// The lead to the audio box is soldered to the board, so it is tied down before it leaves over the low side.
export const mixHold = { x: mixerSeat.x + 7.6, y: 15.2, z: mZ[0] + 5, radius: 2.1, along: 'z' };
onMix(...mX, foot, floorTop, ...mZ, tieSlots(mixHold));
onMix(...mX, floorTop, rimTop, mZ[1] - 2, mZ[1]);
onMix(...mX, floorTop, low, mZ[0], mZ[0] + 2);
[[mX[0], mX[0] + 2], [mX[1] - 2, mX[1]]].forEach((side) => [[mZ[0] + 2, mixerSeat.z - 8, rimTop], [mixerSeat.z - 8, mixerSeat.z + 8, low], [mixerSeat.z + 8, mZ[1] - 2, rimTop]]
  .forEach(([from, to, top]) => onMix(...side, floorTop, top, from, to)));
cableRest(mixerTray, shellMat, mixHold, floorTop, 'print');
foam(mixerTray, 'mixer', 12, 28, mixerSeat.x, floorTop, mixerSeat.z);
// The board lies crosswise. Pulling either plug pushes it against the stops on the other side.
const [mixX, mixZ] = half('mixer');   // it is turned by a quarter in here
stops(mixerTray, { x: mixerSeat.x, z: mixerSeat.z, halfX: mixZ, halfZ: mixX, from: floorTop, to: mixerSeat.y + boardThick - 0.1, inset: 3, skip: ['z-+'] });
feet(mixerTray, corners(...mX, ...mZ, 5));

// --- Sound card tray, only where the piezo has a sound card of its own. ---
const [cardLong, cardWide] = c.card_tray_mm, cX = [farX - 16.5 - cardWide, farX - 16.5], cZ = [16, 16 + cardLong];
export const cardSeat = { x: cX[1] - 18, y: floorTop + 2, z: 54 };
const [cardBox, cardAcross, cardHigh] = rig.parts.soundcard.size_mm, halfCard = cardAcross / 2, endOfCard = (cardBox - 12) / 2;   // without its USB plug
const onCard = part(cardTray);
onCard(...cX, foot, floorTop, ...cZ);
onCard(...cX, floorTop, rimTop, cZ[1] - 2, cZ[1]);
onCard(cX[1] - 2, cX[1], floorTop, rimTop, cZ[0], cardSeat.z + 28);
onCard(cX[0], cX[0] + 2, floorTop, rimTop, cZ[0] + 2, cZ[1] - 2);
onCard(...cX, floorTop, low, cZ[0], cZ[0] + 2);                                                // the USB cable leaves over this low side
// Two cheeks with lips hold the card down, and a stop at each corner keeps it there when a plug is pulled.
const cardHolder = group(cardTray), onCardHolder = part(cardHolder), cardBase = floorTop + 2, cardTop = cardBase + cardHigh + 0.1;
onCardHolder(cardSeat.x - halfCard - 2.5, cardSeat.x + halfCard + 2.5, floorTop, cardBase, cardSeat.z - 15, cardSeat.z + 15);
[-1, 1].forEach((side) => {
  const span = (a, b) => [cardSeat.x + side * a, cardSeat.x + side * b].sort((p, q) => p - q), z = [cardSeat.z - 8, cardSeat.z + 8], near = halfCard + 0.3, face = cardSeat.x + side * near;
  onCardHolder(...span(near, near + 2.2), cardBase, cardTop + 1.6, ...z);
  wedge(cardHolder, shellMat, [...span(near - 1, near), ...z], [face, face, ...z], cardTop, cardTop + 1.6, 'print');
  [[8, 12, -1], side < 0 ? [12.3, 15.5, 1] : [10.4, 14.4, 1]].forEach(([from, to, end]) => onCard(...span(from, to), floorTop, cardBase + 6, ...[end * (endOfCard + play4), end * (endOfCard + play4 + 2.4)].map((dz) => cardSeat.z + dz).sort((p, q) => p - q)));
});
feet(cardTray, corners(...cX, ...cZ));

// --- Sensor jig, in the phone's own frame: it lies on the rear glass and hooks over the bottom and volume-side edges. ---
// Its windows are open towards the top edge, so it slides off without lifting over the sensors' wires.
export const jig = group(world);
const { mems, piezo } = rig.placement, play = c.jig_gap_mm, under = -PD / 2 - 0.1, plateY = [under - 2.4, under];
const jigBar = (xa, xb, ya, yb) => part(jig)(ax(xb), ax(xa), ...plateY, az(ya), az(yb));
const r = piezo.diameter_mm / 2, left = [piezo.x_mm - r - play, piezo.x_mm + r + play], right = [mems.x_min_mm - play, mems.x_max_mm + play];
const barTop = piezo.y_mm + r + play, reach = PL + 2.5, fingers = reach - c.jig_mm[0];
jigBar(9, PW + 2.5, barTop, reach);
jigBar(...right, mems.y_max_mm + play, barTop);
jigBar(9, left[0], fingers, barTop); jigBar(right[1], PW + 2.5, fingers, barTop);
// Between the sensors only a stub, where the disc has curved away far enough for it to be sturdy.
const stubTop = barTop - c.jig_stub_mm, stubFrom = piezo.x_mm + Math.sqrt((r + play) ** 2 - (stubTop - piezo.y_mm) ** 2);
jigBar(stubFrom, right[0], stubTop, barTop);
[[14, 27], [51, 64]].forEach(([xa, xb]) => part(jig)(ax(xb), ax(xa), under, 0, PL / 2 + 0.2, PL / 2 + 2.5));
part(jig)(-PW / 2 - 2.5, -PW / 2 - 0.2, under, 0, az(122), az(142));
export const jigRest = { x: 118, y: -plateY[0], z: -60 };   // on the desk when it is not in use

nameOn(jig, 'sensor_jig', 40, ax(45), under, az(151), { depth: 4.4 });
nameOn(jig, 'sensor_jig', 40, ax(45), plateY[0], az(151), { depth: 4.4, down: true });
nameOn(base, 'electronics_base', 40, trayX, floorTop, 17);
nameOn(hubTray, 'hub_tray', 20, hubSeat.x + 11, trayTop, trayZ + 28.4);
nameOn(pathCTray, 'path_c_tray', 24, pathCSeat.x, trayTop, pathCSeat.z + 18.3, { depth: 2.8 });
nameOn(mixerTray, 'mixer_tray', 28, mixerSeat.x - 4, floorTop, mZ[1] - 4.1, { depth: 3 });
nameOn(cardTray, 'card_tray', 24, cardSeat.x, floorTop, cZ[1] - 5);
registerComp(cardHolder, 'card_holder');
registerComp(arm, 'cradle_arm'); registerComp(base, 'electronics_base'); registerComp(hubTray, 'hub_tray'); registerComp(espTray, 'esp32_tray'); registerComp(pathCTray, 'path_c_tray');
registerComp(pod, 'button_pod'); registerComp(mixerTray, 'mixer_tray'); registerComp(cardTray, 'card_tray'); registerComp(jig, 'sensor_jig');
addAnchor('cradle_arm', group(arm, armWide / 2 - 1, armTop + 6, portZ + 40));
addAnchor('adapter_saddle', group(arm, socketR + BESIDE, portY, saddleTo - 2));
addAnchor('electronics_base', group(base, trayX, floorTop, z0 + 10));
addAnchor('hub_tray', group(hubTray, hubSeat.x + 22, trayTop, trayZ - 26));
addAnchor('esp32_tray', group(espTray, espTrayX - 12, trayTop, espFrom + 20));
addAnchor('board_hooks', group(espTray, espTrayX - 15, espSeat.floor + 3, espSeat.usbEnd + 30));
addAnchor('path_c_tray', group(pathCTray, pathCSeat.x + 8, trayTop, pathCSeat.z - 17));
addAnchor('button_pod', group(pod, px - 2, foot + 13, pz - 1));
addAnchor('mixer_tray', group(mixerTray, mX[0] + 6, rimTop, mZ[1] - 1));
addAnchor('card_tray', group(cardTray, cX[0] + 6, rimTop, cZ[1] - 1));
addAnchor('sensor_jig', group(jig, -PW / 2 + 8, under, az(150)));
export const printOf = new Map([[shell, 'cradle_shell'], [hatch, 'cradle_hatch'], [arm, 'cradle_arm'], [base, 'electronics_base'], [hubTray, 'hub_tray'], [espTray, 'esp32_tray'], [pathCTray, 'path_c_tray'], [pod, 'button_pod'], [mixerTray, 'mixer_tray'], [cardTray, 'card_tray'], [jig, 'sensor_jig']]);
