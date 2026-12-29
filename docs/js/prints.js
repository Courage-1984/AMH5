// The other prints, built from CradleSpec: the adapter's arm, the electronics base with its trays, the button pod, the
// trays for the mixer and the sound card, and the sensor jig. Only the arm touches the cradle. All in millimetres.
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { box, cylinder, group, label, mat } from './parts.js';
import { addAnchor, registerComp } from './registry.js';
import { block, corners, feet, floorTop, hatch, outerX, outerZ, padMat, shell, shellMat, tieSlot } from './cradle.js';
import { rowZ } from './hub.js';

const c = rig.cradle, foot = c.foot_mm, wall = c.wall_mm, tape = c.foam_tape_mm;
const rimTop = foot + 15, low = floorTop + 3;
const part = (parent) => (...extents) => block(parent, shellMat, ...extents, 'print');
const tapeMat = mat(0x313244, 0.98);
const foam = (parent, w, d, x, y, z) => registerComp(box(parent, w, tape, d, tapeMat, x, y + tape / 2, z), 'module_foam');

// --- Electronics base. From the phone outwards: the hub's tray, the ESP32-S3's tray, the sync board. ---
export const base = group(world), hubTray = group(world), espTray = group(world), pathCTray = group(world);
const [baseLong, baseWide] = c.electronics_base_mm;
const innerX = -outerX - c.cradle_gap_mm, farX = innerX - baseWide, z0 = outerZ - baseLong, z1 = outerZ;
const onBase = part(base);
export const trayTop = floorTop + c.tray_floor_mm;
// Row 1 of the hub lies where the first sensor wire leaves the cavity.
export const hubSeat = { x: innerX - 33.5, y: trayTop, z: az(c.hub_first_row_y_mm) - rowZ(1) };
const [espL, espW, espT] = rig.parts.esp32.size_mm;
export const espSeat = { x: hubSeat.x - 39.3, y: trayTop + 10.3, z: 19 };
const stripX = [farX, farX + c.sync_strip_width_mm];
export const strip = { x: (stripX[0] + wall + stripX[1]) / 2, y: floorTop + tape, z: 13 };
onBase(farX, innerX, foot, floorTop, z0, z1);
onBase(innerX - 2, innerX, floorTop, floorTop + 2.5, z0 + wall, z1 - wall);                  // low where the sensor wires arrive
onBase(hubSeat.x - 18, innerX, floorTop, rimTop, z0, z0 + wall);
onBase(farX, stripX[1], floorTop, rimTop, z0, z0 + wall);
onBase(strip.x + 8, innerX, floorTop, rimTop, z1 - wall, z1);
onBase(farX, strip.x - 8, floorTop, rimTop, z1 - wall, z1);
onBase(strip.x - 8, strip.x + 8, floorTop, low, z1 - wall, z1);                              // the pod's lead leaves here
[[z0 + wall, -7, rimTop], [-7, 7, low + 1], [7, z1 - wall, rimTop]].forEach(([from, to, top]) => onBase(farX, farX + wall, floorTop, top, from, to));
foam(base, 12, 70, strip.x, floorTop, strip.z);
feet(base, corners(farX, innerX, z0, z1));

// Each tray drops over two pegs and one nylon screw holds it.
function tray(parent, [long, wide], x, z, pegs) {
  part(parent)(x - wide / 2, x + wide / 2, floorTop + 0.05, trayTop, z - long / 2, z + long / 2);
  pegs.forEach(([px, pz], i) => {
    if (i < 2) { cylinder(base, 1.6, c.tray_floor_mm + 1, shellMat, px, floorTop + (c.tray_floor_mm + 1) / 2, pz, 16); return; }
    cylinder(parent, 2.7, 1.6, mat(0xe6e9ef, 0.5), px, trayTop + 0.8, pz, 20);
    box(parent, 3.6, 0.2, 0.7, mat(0x45475a), px, trayTop + 1.62, pz);
  });
}
const trayX = innerX - 2.5 - c.hub_tray_mm[1] / 2, trayZ = hubSeat.z;
tray(hubTray, c.hub_tray_mm, trayX, trayZ, [[hubSeat.x - 14, trayZ - 28], [hubSeat.x - 14, trayZ + 28], [hubSeat.x + 24, trayZ - 27]]);
const espTrayX = hubSeat.x - 21.4 - c.esp32_tray_mm[1] / 2, espTrayZ = z0 + 3.5 + c.esp32_tray_mm[0] / 2;
const espPeg = c.esp32_tray_mm[0] / 2 - 2.5;
tray(espTray, c.esp32_tray_mm, espTrayX, espTrayZ, [[espSeat.x + 9, espTrayZ - espPeg], [espSeat.x - 9, espTrayZ + espPeg], [espSeat.x - 9, espTrayZ - espPeg + 1]]);
// The Path C board lies in the corner furthest from the ESP32-S3's antenna.
const [pcLong, pcWide] = c.path_c_tray_mm;
export const pathCSeat = { x: innerX - 1.7 - pcWide / 2, y: trayTop, z: z0 + wall + 1 + pcLong / 2 };
tray(pathCTray, c.path_c_tray_mm, pathCSeat.x, pathCSeat.z, [[pathCSeat.x - 18, pathCSeat.z - 17], [pathCSeat.x + 18, pathCSeat.z + 17], [pathCSeat.x - 18, pathCSeat.z + 17]]);

// Tabs at both ends of the hub's board. They stand clear of the plugs and of every row of holes.
const boardHalf = rig.hub.board_mm[0] / 2 + 0.4;
[-1, 1].forEach((end) => [-9, 9].forEach((dx) => {
  const z = hubSeat.z + end * (boardHalf + 1);
  part(hubTray)(hubSeat.x + dx - 3, hubSeat.x + dx + 3, trayTop, trayTop + 7, z - 1, z + 1);
}));

// The Path C board is held in the same way. On the side of the phone the tabs leave room for the plug.
[-1, 1].forEach((end) => [-9, 9].forEach((dz) => {
  const x = pathCSeat.x + end * 22.4;
  part(pathCTray)(x - 1, x + 1, trayTop, trayTop + 7, pathCSeat.z + dz - 3, pathCSeat.z + dz + 3);
}));

// The ESP32-S3 stands on two bars, held down by a hook at the antenna end and two beside the USB sockets.
const boardTop = espSeat.y + espT / 2, antennaEnd = espSeat.z + espL / 2, usbEnd = espSeat.z - espL / 2;
const hookGroup = group(espTray), post = c.esp32_post_mm;
[-29, 29].forEach((dz) => box(hookGroup, 12, 9.5, 3, shellMat, espSeat.x, trayTop + 4.75, espSeat.z + dz));
export const hooks = [];
function hook(x0, x1, from, to, lip, root) {   // a post beside the board with a thicker root, and a lip over the board's edge
  const add = part(hookGroup);
  add(x0, x1, trayTop, boardTop + 1.6, from, to);
  add(...root, trayTop, trayTop + 1.5, from - 1, to + 1);
  add(...root.map((x) => x + Math.sign((x0 + x1) / 2 - x) * 0.7), trayTop + 1.5, trayTop + 2.5, from - 0.5, to + 0.5);
  hooks.push(add(lip[0], lip[1], boardTop + 0.1, boardTop + 1.6, lip[2], lip[3]));
}
hook(espSeat.x - 4, espSeat.x + 4, antennaEnd + 0.3, antennaEnd + 0.3 + post, [espSeat.x - 4, espSeat.x + 4, antennaEnd - 1, antennaEnd + 0.3], [espSeat.x - 5.4, espSeat.x + 5.4]);
[-1, 1].forEach((side) => {
  const edge = espSeat.x + side * espW / 2, span = (a, b) => [Math.min(a, b), Math.max(a, b)];
  const x = span(edge + side * 0.3, edge + side * (0.3 + post));
  // The lip is shorter than its post: it ends before pin 22, whose ground wire has no room to lean away from it beside the USB socket.
  hook(...x, usbEnd + 0.2, usbEnd + 3.2, [...span(edge - side, edge + side * 0.3), usbEnd + 0.2, usbEnd + 1.8], span(edge - side * 1.1, edge + side * (0.3 + post)));
});

// Clips, all on the base itself: one for the ESP32-S3's wires to the hub, one for its USB cable, one for the pod's lead.
const clips = group(base), clip = part(clips);
export const lanes = { x: hubSeat.x - 19, pitch: 1.5, y: boardTop + 6.6 };
const clipZ = 18.5;
clip(lanes.x + 1, lanes.x + 3.4, floorTop, lanes.y + 2.6, clipZ - 1.5, clipZ + 1.5);
[-2.6, 1].forEach((dy) => clip(lanes.x - 4 * lanes.pitch - 0.6, lanes.x + 1, lanes.y + dy, lanes.y + dy + 1.6, clipZ - 1.5, clipZ + 1.5));
export const usbX = espSeat.x - 6.5;
const usbY = boardTop + 1.6, leadY = strip.y + 4.6 + 3.2;
// Two jaws around a cable of this radius, with a slot for a tie on each side.
function jaws(parent, floor, x, y, z, radius) {
  const add = part(parent);
  [-1, 1].forEach((side) => {
    const xs = [x + side * (radius + 0.1), x + side * (radius + 2.5)].sort((a, b) => a - b);
    add(...xs, floor, y + radius + 0.8, z - 2, z + 2);
    tieSlot(parent, x + side * (radius + 4.4), floor, z, 2, 4);
  });
}
jaws(clips, floorTop, usbX, usbY, z0 + 2, 2.2);
jaws(clips, low, strip.x, leadY, z1 - 2, 2);
registerComp(clips, 'cable_clips');

// --- The arm carries the Lightning adapter straight out from the port. It sits on the cradle's lip and is part of it once
// screwed on. Only soft foam touches the adapter, and only its round socket. The audio lead is held firmly at the far end. ---
export const arm = group(world);
const [armLong, armWide] = c.arm_mm, armFrom = outerZ + 0.4, armTo = armFrom + armLong, armTop = floorTop + c.floor_mm;
const portZ = PL / 2, portY = c.port_height_mm, socketR = rig.adapter.body_diameter_mm / 2;
const onArm = part(arm);
onArm(-armWide / 2, armWide / 2, floorTop + 0.05, armTop, armFrom, armTo);
[-1, 1].forEach((side) => onArm(...[side * armWide / 2, side * (armWide / 2 - 2.4)].sort((a, b) => a - b), armTop, armTop + 6, armFrom + 18, armTo));
cylinder(arm, 2.7, 1.6, mat(0xe6e9ef, 0.5), 0, armTop + 0.8, outerZ + 11, 20);
box(arm, 3.6, 0.2, 0.7, mat(0x45475a), 0, armTop + 1.62, outerZ + 11);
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
// The strain relief: a block with two jaws and a tie, for the audio lead beyond its own plug.
export const leadClamp = { y: 14.6, z: portZ + c.arm_clamp_mm };
onArm(-5.8, 5.8, armTop, leadClamp.y - 2.2, leadClamp.z - 4, leadClamp.z + 4);
[-1, 1].forEach((side) => {
  onArm(...[side * 3.2, side * 5.8].sort((a, b) => a - b), leadClamp.y - 2.2, leadClamp.y + 2.8, leadClamp.z - 4, leadClamp.z + 4);
  tieSlot(arm, side * 7.8, armTop, leadClamp.z, 2, 5);
});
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
onPod(-px, px, foot, POD_FLOOR, -pz, pz);
[-1, 1].forEach((side) => onPod(-px, px, POD_FLOOR, foot + 13, side > 0 ? pz - 2 : -pz, side > 0 ? pz : -pz + 2));
onPod(px - 2, px, POD_FLOOR, foot + 13, -pz + 2, pz - 2);
onPod(-px, -px + 2, POD_FLOOR, foot + 13, -9, pz - 2);
feet(pod, corners(-px, px, -pz, pz));

// --- Mixer tray: the phone's mixer, wherever left and right share one input. Both plugs stay outside it. ---
export const mixerTray = group(world), cardTray = group(world);
const [mixLong, mixWide] = c.mixer_tray_mm;
export const mixerSeat = { x: farX - 92.5, y: floorTop + tape, z: 60 };
const mX = [mixerSeat.x - mixWide / 2, mixerSeat.x + mixWide / 2], mZ = [mixerSeat.z - mixLong / 2, mixerSeat.z + mixLong / 2];
const onMix = part(mixerTray);
onMix(...mX, foot, floorTop, ...mZ);
onMix(...mX, floorTop, rimTop, mZ[1] - 2, mZ[1]);
onMix(...mX, floorTop, low, mZ[0], mZ[0] + 2);                                                 // the mixed sound leaves over this low side
[[mX[0], mX[0] + 2], [mX[1] - 2, mX[1]]].forEach((side) => [[mZ[0] + 2, mixerSeat.z - 8, rimTop], [mixerSeat.z - 8, mixerSeat.z + 8, low + 1], [mixerSeat.z + 8, mZ[1] - 2, rimTop]]
  .forEach(([from, to, top]) => onMix(...side, floorTop, top, from, to)));
foam(mixerTray, 12, 28, mixerSeat.x, floorTop, mixerSeat.z);
box(mixerTray, 38, 1.2, 44, mat(0xcdd6f4, 0.2, 0, { transparent: true, opacity: 0.18, depthWrite: false }), mixerSeat.x, rimTop + 7, mixerSeat.z);   // clear lid
feet(mixerTray, corners(...mX, ...mZ));

// --- Sound card tray, only where the piezo has a sound card of its own. ---
const [cardLong, cardWide] = c.card_tray_mm, cX = [farX - 16.5 - cardWide, farX - 16.5], cZ = [26, 26 + cardLong];
export const cardSeat = { x: cX[1] - 17, y: floorTop + 2, z: 64 };
const onCard = part(cardTray);
onCard(...cX, foot, floorTop, ...cZ);
onCard(...cX, floorTop, rimTop, cZ[1] - 2, cZ[1]);
onCard(cX[1] - 2, cX[1], floorTop, rimTop, cZ[0], 92);
onCard(cX[0], cX[0] + 2, floorTop, rimTop, cZ[0] + 2, cZ[1] - 2);
onCard(...cX, floorTop, low, cZ[0], cZ[0] + 2);                                                // the USB cable leaves over this low side
const cardHolder = group(cardTray, 0, floorTop, 0);
box(cardHolder, 29, 2, 30, shellMat, cardSeat.x, 1, cardSeat.z);
[-1, 1].forEach((side) => {
  box(cardHolder, 1.8, 11, 16, shellMat, cardSeat.x + side * 13.2, 7.5, cardSeat.z);
  box(cardHolder, 2.6, 1.4, 16, shellMat, cardSeat.x + side * 12.6, 14.8, cardSeat.z);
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

const text = (parent, words, w, x, y, z) => label(parent, words, w, 3.4, x, y + 0.2, z, '#a6adc8');
text(base, 'ELECTRONICS BASE', 40, trayX, floorTop, 17); text(hubTray, 'HUB TRAY', 20, hubSeat.x + 8, trayTop, trayZ + 27.8);
text(pathCTray, 'PATH C TRAY', 24, pathCSeat.x, trayTop, pathCSeat.z + 16.8); text(mixerTray, 'MIXER TRAY', 26, mixerSeat.x, floorTop, mZ[1] - 4.4); text(cardTray, 'CARD TRAY', 24, cardSeat.x, floorTop, cZ[1] - 5);
registerComp(hookGroup, 'board_hooks'); registerComp(cardHolder, 'card_holder');
registerComp(arm, 'cradle_arm'); registerComp(base, 'electronics_base'); registerComp(hubTray, 'hub_tray'); registerComp(espTray, 'esp32_tray'); registerComp(pathCTray, 'path_c_tray');
registerComp(pod, 'button_pod'); registerComp(mixerTray, 'mixer_tray'); registerComp(cardTray, 'card_tray'); registerComp(jig, 'sensor_jig');
addAnchor('cradle_arm', group(arm, armWide / 2 - 1, armTop + 6, portZ + 40));
addAnchor('adapter_saddle', group(arm, socketR + BESIDE, portY, saddleTo - 2));
addAnchor('electronics_base', group(base, trayX, floorTop, z0 + 10));
addAnchor('hub_tray', group(hubTray, hubSeat.x + 22, trayTop, trayZ - 26));
addAnchor('esp32_tray', group(espTray, espTrayX - 14, trayTop, espTrayZ + espPeg));
addAnchor('path_c_tray', group(pathCTray, pathCSeat.x + 8, trayTop, pathCSeat.z - 17));
addAnchor('button_pod', group(pod, px - 2, foot + 13, pz - 1));
addAnchor('mixer_tray', group(mixerTray, mX[0] + 6, rimTop, mZ[1] - 1));
addAnchor('card_tray', group(cardTray, cX[0] + 6, rimTop, cZ[1] - 1));
addAnchor('sensor_jig', group(jig, -PW / 2 + 8, under, az(150)));
export const printOf = new Map([[shell, 'cradle_shell'], [hatch, 'cradle_hatch'], [arm, 'cradle_arm'], [base, 'electronics_base'], [hubTray, 'hub_tray'], [espTray, 'esp32_tray'], [pathCTray, 'path_c_tray'], [pod, 'button_pod'], [mixerTray, 'mixer_tray'], [cardTray, 'card_tray'], [jig, 'sensor_jig']]);
