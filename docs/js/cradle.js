// The printed cradle, built from CradleSpec, and its clearance check. All in millimetres.
import * as THREE from 'three';
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { add, box, cylinder, group, label, mat } from './parts.js';
import { cornerProfile, plate } from './outline.js';
import { addAnchor, registerComp } from './registry.js';
import { rowZ } from './hub.js';

const c = rig.cradle;
const gap = c.wall_gap_mm, wall = c.wall_mm, foot = c.foot_mm;
const floorTop = foot + c.floor_mm;
export const rearGlassY = floorTop + c.cavity_depth_mm;
export const cradlePhoneY = rearGlassY + PD / 2;
const wallTop = c.height_mm;
const innerX = PW / 2 + gap, outerX = innerX + wall, innerZ = PL / 2 + gap, outerZ = innerZ + wall;
const cavity = c.sensor_cavity;
// The wire channel through the volume-button wall sits level with the sensor cavity.
const channel = { zMin: az(cavity.y_min_mm), zMax: az(cavity.y_max_mm) };
// Four separate prints. Beside the phone, from right to left: the sensor hub, the electronics bay with its button strip, and the audio dock.
const joint = c.joint_mm, bayZ = [outerZ - c.side_module_length_mm, outerZ], bayWall = foot + 15;
const hubOuterX = -outerX - c.hub_width_mm, bayOuterX = hubOuterX - c.electronics_bay_width_mm, stripOuterX = bayOuterX - c.button_shelf_width_mm;
const dockOuterX = stripOuterX - c.audio_dock_width_mm, dockZ = [outerZ - c.audio_dock_length_mm, outerZ];

export const cradle = group(world);
export const shell = group(cradle);
export const hubModule = group(shell), bayModule = group(shell), dock = group(shell);
export const padGroup = group(cradle);
export const hatch = group(cradle);
const shellMat = mat(0x7086b8, 0.75, 0.02, { envMapIntensity: 0.4 });
const padMat = mat(0x7f849c, 0.98, 0, { envMapIntensity: 0.4 });
export const solids = [];   // axis-aligned boxes that nothing but the phone may come near

// A box given by its extents; it is also recorded for the clearance check.
function block(parent, material, x0, x1, y0, y1, z0, z1, name) {
  const mesh = box(parent, x1 - x0, y1 - y0, z1 - z0, material, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  solids.push({ name, mesh, box: new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1)) });
  return mesh;
}
const wallBlock = (...extents) => block(shell, shellMat, ...extents, 'wall');
const floorBlock = (x0, x1, z0, z1) => block(shell, shellMat, x0, x1, foot, floorTop, z0, z1, 'floor');

// Floor, open under the sensor cavity; the hatch closes it.
const hx0 = ax(cavity.x_max_mm), hx1 = ax(cavity.x_min_mm), hz0 = az(cavity.y_min_mm), hz1 = az(cavity.y_max_mm);
floorBlock(-outerX, outerX, hz1, outerZ);
floorBlock(-outerX, hx0, hz0, hz1);
floorBlock(hx1, outerX, hz0, hz1);
block(hatch, mat(0x585b70, 0.7), hx0 + 0.3, hx1 - 0.3, foot, floorTop, hz0 + 0.3, hz1 - 0.3, 'hatch');
// Vents: real slots, left open between ribs.
const vented = group(shell);
const [ventW, ventL] = c.vent_slot_mm;
floorBlock(-outerX, -ventW / 2, -outerZ, hz0);
floorBlock(ventW / 2, outerX, -outerZ, hz0);
export const vents = c.vent_y_mm.map(az);
[-outerZ, ...vents.map((z) => z + ventL / 2)].forEach((from, i) => block(vented, shellMat, -ventW / 2, ventW / 2, foot, floorTop, from, i < vents.length ? vents[i] - ventL / 2 : hz0, 'floor'));

// Side walls as runs of [z from, z to, bottom, top]: scallops for buttons, thumb notches, channel.
const [vol0, vol1] = c.button_scallop_y_mm.map(az);
const [side0, side1] = c.side_button_scallop_y_mm.map(az);
const windowZ = az(rig.side_wall_keepout_y_mm[0]);   // beside Apple's side-wall window the wall stays the same height
const scallop = rearGlassY - 3, thumb = rearGlassY;
const runs = (list, x0, x1) => list.forEach(([z0, z1, y0, y1]) => wallBlock(x0, x1, y0, y1, z0, z1));
runs([[-outerZ, vol0, floorTop, wallTop], [vol0, vol1, floorTop, scallop], [vol1, -2, floorTop, wallTop], [-2, 14, floorTop, thumb],
  [14, channel.zMin, floorTop, wallTop], [channel.zMin, channel.zMax, rearGlassY, wallTop], [channel.zMax, outerZ, floorTop, wallTop]], -outerX, -innerX);
runs([[-outerZ, side0, floorTop, wallTop], [side0, side1, floorTop, scallop], [side1, -2, floorTop, wallTop], [-2, windowZ, floorTop, thumb],
  [windowZ, outerZ, floorTop, wallTop]], innerX, outerX);
// Top wall, and the bottom wall with the Lightning opening.
const [lightW] = rig.phone.lightning_keepout_mm;
const opening = lightW / 2 + 1.5;
wallBlock(-innerX, innerX, floorTop, wallTop, -outerZ, -innerZ);
wallBlock(-innerX, -opening, floorTop, wallTop, innerZ, outerZ);
wallBlock(opening, innerX, floorTop, wallTop, innerZ, outerZ);
wallBlock(-opening, opening, floorTop, rearGlassY - 3, innerZ, outerZ);

// A low lip along each joint holds the foam tape; it stays below every wire.
const lipTop = floorTop + 2.5;
const module = (parent) => (...extents) => block(parent, shellMat, ...extents, 'bay');
const hubPart = module(hubModule), bay = module(bayModule), dockPart = module(dock);
const hubInnerX = -outerX - joint, bayInnerX = hubOuterX - joint, dockInnerX = stripOuterX - joint;
// Sensor hub: tabs hold the breadboard, or the soldered board that takes its place.
hubPart(hubOuterX, hubInnerX, foot, floorTop, ...bayZ);
[bayZ[0], bayZ[1] - wall].forEach((z) => hubPart(hubOuterX, hubInnerX, floorTop, bayWall, z, z + wall));
[[hubOuterX, hubOuterX + 2], [hubInnerX - 2, hubInnerX]].forEach(([x0, x1]) => hubPart(x0, x1, floorTop, lipTop, bayZ[0] + wall, bayZ[1] - wall));
// Electronics bay, and beyond it the strip for the buttons. Its outer wall is lower where the SYNC plug goes in.
bay(bayOuterX, bayInnerX, foot, floorTop, ...bayZ);
bay(bayInnerX - 1, bayInnerX, floorTop, lipTop, bayZ[0], bayZ[1] - wall);
bay(bayOuterX, bayOuterX + wall, floorTop, bayWall, ...bayZ);
bay(bayOuterX + wall, bayInnerX, floorTop, bayWall, bayZ[1] - wall, bayZ[1]);
export const strip = { x: (stripOuterX + wall + bayOuterX) / 2, y: floorTop, z: outerZ - 59.21, socketZ: 0 };
bay(stripOuterX, bayOuterX, foot, floorTop, ...bayZ);
[[bayZ[0], -7, bayWall], [-7, 7, floorTop + 3.5], [7, bayZ[1], bayWall]].forEach(([z0, z1, top]) => bay(stripOuterX, stripOuterX + wall, floorTop, top, z0, z1));
[bayZ[0], bayZ[1] - wall].forEach((z) => bay(stripOuterX + wall, bayOuterX, floorTop, bayWall, z, z + wall));
// Audio dock, for the small box: the UCA222 between rails, the mixer box and the piezo's sound card.
// Its walls are low where a cable leaves.
export const ucaSeat = { x: -298, y: floorTop + joint, z: 10 }, mixerSeat = { x: -190, y: floorTop, z: 32 }, cardSeat = { x: -260, y: floorTop + 2, z: 71 };
dockPart(dockOuterX, dockInnerX, foot, floorTop, ...dockZ);
dockPart(dockOuterX, dockInnerX, floorTop, bayWall, dockZ[0], dockZ[0] + wall);
[[dockOuterX, mixerSeat.x - 8, bayWall], [mixerSeat.x - 8, mixerSeat.x + 8, floorTop + 3], [mixerSeat.x + 8, dockInnerX, bayWall]].forEach(([x0, x1, top]) => dockPart(x0, x1, floorTop, top, dockZ[1] - wall, dockZ[1]));
[[dockZ[0] + wall, ucaSeat.z - 8, bayWall], [ucaSeat.z - 8, ucaSeat.z + 8, floorTop + 3], [ucaSeat.z + 8, cardSeat.z - 8, bayWall], [cardSeat.z - 8, cardSeat.z + 8, floorTop + 3], [cardSeat.z + 8, dockZ[1] - wall, bayWall]]
  .forEach(([z0, z1, top]) => dockPart(dockOuterX, dockOuterX + wall, floorTop, top, z0, z1));
dockPart(dockInnerX - 2, dockInnerX, floorTop, lipTop, dockZ[0] + wall, dockZ[1] - wall);
const [ucaLong, ucaWide] = rig.parts.uca222.size_mm;
[-1, 1].forEach((side) => dockPart(ucaSeat.x - ucaLong / 2 + 4, ucaSeat.x + ucaLong / 2 - 4, floorTop, floorTop + 9, ucaSeat.z + side * (ucaWide / 2 + 1.3) - 1, ucaSeat.z + side * (ucaWide / 2 + 1.3) + 1));

// Dovetails: a tail on one module drops into two jaws on the next. Foam tape fills the joint between them.
const TAIL_Z = [bayZ[0] + 8, 81.2], tailTop = floorTop + 8, dockFoam = group(dock), foamStrips = group(shell);
const tapeMat = mat(0x313244, 0.98);
function dovetail(male, female, from, to, side) {   // *side* is -1 where the tail points away from the phone
  TAIL_Z.forEach((z) => {
    const loop = [[from, z - 2], [from + side * 4.5, z - 3], [from + side * 4.5, z + 3], [from, z + 2]];
    registerComp(add(male, plate(side < 0 ? loop : loop.reverse(), tailTop - floorTop), shellMat, 0, (floorTop + tailTop) / 2, 0), 'dovetails');
    [-1, 1].forEach((hand) => {
      const x = [to, to + side * 4], [z0, z1] = [z + hand * 3.3, z + hand * 5.3];
      registerComp(block(female, shellMat, Math.min(...x), Math.max(...x), floorTop, tailTop, Math.min(z0, z1), Math.max(z0, z1), 'bay'), 'dovetails');
    });
  });
}
const tapeStrip = (parent, x) => box(parent, joint - 0.1, floorTop - foot + 1, TAIL_Z[1] - TAIL_Z[0] - 14, tapeMat, x, (foot + floorTop + 1) / 2, (TAIL_Z[0] + TAIL_Z[1]) / 2);
dovetail(shell, hubModule, -outerX, hubInnerX, -1);
dovetail(bayModule, hubModule, bayInnerX, hubOuterX, 1);
dovetail(bayModule, dock, stripOuterX, dockInnerX, -1);
tapeStrip(foamStrips, -outerX - joint / 2); tapeStrip(foamStrips, hubOuterX - joint / 2); tapeStrip(dockFoam, stripOuterX - joint / 2);
box(dockFoam, ucaLong - 14, joint, ucaWide - 14, tapeMat, ucaSeat.x, floorTop + joint / 2, ucaSeat.z);
registerComp(foamStrips, 'module_foam'); registerComp(dockFoam, 'module_foam');

export const bayCentreX = (bayOuterX + wall + hubOuterX) / 2;
export const bayFloorY = floorTop;
// Row 1 of the hub lies where the first sensor wire leaves the cavity.
export const hubSeat = { x: -outerX - 35, y: floorTop, z: az(c.hub_first_row_y_mm) - rowZ(1) };

// The ESP32-S3 stands on two bars, held down by a hook at the antenna end and two beside the USB sockets.
const [espL, espW, espT] = rig.parts.esp32.size_mm;
export const espSeat = { x: bayOuterX + wall + 2 + espW / 2, y: floorTop + 10.3, z: 19 };
const boardTop = espSeat.y + espT / 2, antennaEnd = espSeat.z + espL / 2, usbEnd = espSeat.z - espL / 2;
// Tabs at both ends of the hub's board. They stand clear of the plugs and of every row of holes.
const boardHalf = rig.hub.board_mm[0] / 2 + 0.4;
[-1, 1].forEach((end) => [-9, 9].forEach((dx) => {
  const z = hubSeat.z + end * (boardHalf + 1);
  hubPart(hubSeat.x + dx - 3, hubSeat.x + dx + 3, floorTop, floorTop + 7, z - 1, z + 1);
}));
const hookGroup = group(bayModule), clipGroup = group(shell);
[-29, 29].forEach((dz) => box(hookGroup, 12, 9.5, 3, shellMat, espSeat.x, floorTop + 4.75, espSeat.z + dz));
export const hooks = [];
function hook(x0, x1, z0, z1, lip) {   // a post beside the board, and a lip over its edge
  const part = (...extents) => block(hookGroup, shellMat, ...extents, 'bay');
  part(x0, x1, floorTop, boardTop + 1.6, z0, z1);
  hooks.push(part(lip[0], lip[1], boardTop + 0.1, boardTop + 1.6, lip[2], lip[3]));
}
hook(espSeat.x - 4, espSeat.x + 4, antennaEnd + 0.3, antennaEnd + 2.3, [espSeat.x - 4, espSeat.x + 4, antennaEnd - 1, antennaEnd + 0.3]);
[-1, 1].forEach((side) => {
  const edge = espSeat.x + side * espW / 2, span = (a, b) => [Math.min(a, b), Math.max(a, b)];
  hook(...span(edge + side * 0.3, edge + side * 1.9), usbEnd + 0.2, usbEnd + 2.4, [...span(edge - side, edge + side * 0.3), usbEnd + 0.2, usbEnd + 2.4]);
});

// Strain relief: an open clip that holds the ESP32-S3 wires, and posts for the two cables.
export const lanes = { x: hubSeat.x - 19, pitch: 1.5, y: boardTop + 6.6 };
const clipZ = 19, clip = (...extents) => block(clipGroup, shellMat, ...extents, 'bay');
clip(lanes.x + 1, lanes.x + 2.6, floorTop, lanes.y + 2.6, clipZ - 1.5, clipZ + 1.5);
[-2.6, 1].forEach((dy) => clip(lanes.x - 4 * lanes.pitch - 0.6, lanes.x + 1, lanes.y + dy, lanes.y + dy + 1.6, clipZ - 1.5, clipZ + 1.5));
export const usbX = espSeat.x - 6.5;
[-1, 1].forEach((side) => clip(usbX + side * 4 - 1, usbX + side * 4 + 1, floorTop, boardTop + 4, bayZ[0], bayZ[0] + 4));
export const anchorZ = outerZ + c.cable_holder_mm - 3;
block(clipGroup, shellMat, -6, 6, foot, floorTop, outerZ, anchorZ + 3, 'wall');
[-1, 1].forEach((side) => block(clipGroup, shellMat, side * 3.3 - 1.2, side * 3.3 + 1.2, floorTop, rearGlassY - 2, anchorZ - 3, anchorZ + 3, 'wall'));

// A clip in the dock keeps the sound card still.
const cardHolder = group(dock, 0, floorTop, 0);
box(cardHolder, 30, 2, 29, shellMat, cardSeat.x, 1, cardSeat.z);
[-1, 1].forEach((side) => {
  box(cardHolder, 16, 11, 1.8, shellMat, cardSeat.x, 7.5, cardSeat.z + side * 13.2);
  box(cardHolder, 16, 1.4, 2.6, shellMat, cardSeat.x, 14.8, cardSeat.z + side * 12.6);
});

// Rubber feet: one near each corner of every module, clear of the vents.
const footMat = mat(0x313244, 0.95);
[[shell, -outerX, outerX, -outerZ, outerZ], [hubModule, hubOuterX, hubInnerX, ...bayZ], [bayModule, stripOuterX, bayInnerX, ...bayZ], [dock, dockOuterX, dockInnerX, ...dockZ]].forEach(([parent, x0, x1, z0, z1]) =>
  [x0 + 7, x1 - 7].forEach((x) => [z0 + 7, z1 - 7].forEach((z) => registerComp(cylinder(parent, 4, foot, footMat, x, foot / 2, z), 'cradle_feet'))));

// Foam pads under the rear glass, soft bumpers around all four corners, and one on each long edge.
export const pads = c.pads.map((p) => block(padGroup, padMat, ax(p.x_max_mm), ax(p.x_min_mm), floorTop, rearGlassY, az(p.y_min_mm), az(p.y_max_mm), 'pad'));
const bumperGroup = group(padGroup);
const BUMPER = c.bumper_height_mm, bumperY = rearGlassY + c.bumper_centre_mm;
export const bumpers = [[-innerX, -PW / 2], [PW / 2, innerX]].map(([x0, x1]) =>
  box(bumperGroup, x1 - x0, BUMPER, c.side_bumper_length_mm, padMat, (x0 + x1) / 2, bumperY, az(c.side_bumper_y_mm)));
const [fromPoint, toPoint] = c.corner_bumper_points.map((i) => rig.phone.corner_profile_mm[i]);
const hug = cornerProfile.filter(([x]) => x >= fromPoint[0] && x <= toPoint[0]);
[[1, 1], [-1, 1], [-1, -1], [1, -1]].forEach(([sx, sz]) => {
  const loop = [...hug, [toPoint[0], -gap], [-gap, -gap], [-gap, fromPoint[1]]].map(([x, z]) => [sx * (PW / 2 - x), sz * (PL / 2 - z)]);
  bumpers.push(add(bumperGroup, plate(sx * sz > 0 ? loop.reverse() : loop, BUMPER), padMat, 0, bumperY, 0));
});
label(shell, 'AMH5 CRADLE (not print-ready)', 60, 5, 0, floorTop + 0.2, -74, '#a6adc8');

registerComp(vented, 'cradle_vents');
registerComp(hookGroup, 'board_hooks');
registerComp(clipGroup, 'cable_clips');
registerComp(cardHolder, 'card_holder');
registerComp(bumperGroup, 'cradle_bumpers');
[['SENSOR HUB', hubModule, (hubOuterX + hubInnerX) / 2, -14], ['ELECTRONICS', bayModule, bayCentreX, -20]].forEach(([text, parent, x, z]) => label(parent, text, 26, 3.4, x, floorTop + 0.2, z, '#a6adc8'));
label(dock, 'AUDIO DOCK', 34, 4.4, -215, floorTop + 0.2, -24, '#a6adc8');
registerComp(hubModule, 'hub_module'); registerComp(bayModule, 'bay_module'); registerComp(dock, 'audio_dock');
registerComp(shell, 'cradle_shell');
registerComp(padGroup, 'cradle_pads');
registerComp(hatch, 'cradle_hatch');
addAnchor('cradle_shell', group(shell, innerX + wall / 2, wallTop, 20));
addAnchor('hub_module', group(hubModule, hubOuterX + 14, bayWall, bayZ[1] - 1));
addAnchor('bay_module', group(bayModule, bayCentreX, bayWall, bayZ[1] - 1));
addAnchor('audio_dock', group(dock, -240, bayWall, dockZ[0] + 1));
addAnchor('cradle_pads', pads[2]);
addAnchor('cradle_hatch', hatch.children[0]);

// The space around the camera that no pad or shell part may enter: down to 5 mm below the lenses.
const [pocketX, pocketY] = c.camera_pocket_mm;
export const cameraPocket = new THREE.Box3(
  new THREE.Vector3(ax(pocketX), rearGlassY - rig.phone.camera_lens_height_mm - c.min_clearance_mm, az(0)),
  new THREE.Vector3(ax(0), rearGlassY, az(pocketY)));

// Apple's no-metal zone on the side wall at x = 0: no wire or sensor may sit beside it. The zone is
// narrower than the phone is thick, but the check uses the full thickness to be safe.
const [sideFrom, sideTo] = rig.side_wall_keepout_y_mm;
export const sideWallZone = new THREE.Box3(new THREE.Vector3(PW / 2, rearGlassY, az(sideFrom)), new THREE.Vector3(outerX, rearGlassY + PD, az(sideTo)));

// Smallest gap between the given items and any solid. An item is {name, box} or {name, point, radius}.
export function clearances(items) {
  const limit = c.min_clearance_mm;
  let min = Infinity;
  const contacts = new Set();
  // The clips in the electronics bay hold the wires on purpose.
  const near = solids.filter((solid) => solid.name !== 'bay');
  items.forEach((item) => {
    if (item.point ? sideWallZone.distanceToPoint(item.point) < item.radius : sideWallZone.intersectsBox(item.box)) contacts.add(`${item.name} / side wall zone`);
  });
  items.forEach((item) => near.forEach((solid) => {
    let d;
    if (item.point) d = solid.box.distanceToPoint(item.point) - item.radius;
    else {
      const axis = (k) => Math.max(solid.box.min[k] - item.box.max[k], item.box.min[k] - solid.box.max[k], 0);
      d = Math.hypot(axis('x'), axis('y'), axis('z'));
    }
    min = Math.min(min, d);
    if (d < limit) contacts.add(`${item.name} / ${solid.name}`);
  }));
  solids.forEach((solid) => { if (solid.box.intersectsBox(cameraPocket)) contacts.add(`camera pocket / ${solid.name}`); });
  return { min, limit, contacts: [...contacts] };
}
