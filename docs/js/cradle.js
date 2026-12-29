// The printed cradle, built from CradleSpec, and its clearance check. All in millimetres.
import * as THREE from 'three';
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { add, box, cylinder, group, label, mat } from './parts.js';
import { cornerProfile, plate } from './outline.js';
import { addAnchor, registerComp } from './registry.js';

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
const bayOuterX = -outerX - c.electronics_bay_width_mm, stripOuterX = bayOuterX - c.button_shelf_width_mm, bayZ = [-30, outerZ], bayWall = foot + 15;

export const cradle = group(world);
export const shell = group(cradle);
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
const scallop = rearGlassY - 3, thumb = rearGlassY;
const runs = (list, x0, x1) => list.forEach(([z0, z1, y0, y1]) => wallBlock(x0, x1, y0, y1, z0, z1));
runs([[-outerZ, vol0, floorTop, wallTop], [vol0, vol1, floorTop, scallop], [vol1, -2, floorTop, wallTop], [-2, 14, floorTop, thumb],
  [14, channel.zMin, floorTop, wallTop], [channel.zMin, channel.zMax, rearGlassY, wallTop], [channel.zMax, outerZ, floorTop, wallTop]], -outerX, -innerX);
runs([[-outerZ, side0, floorTop, wallTop], [side0, side1, floorTop, scallop], [side1, -2, floorTop, wallTop], [-2, 14, floorTop, thumb],
  [14, outerZ, floorTop, wallTop]], innerX, outerX);
// Top wall, and the bottom wall with the Lightning opening.
const [lightW] = rig.phone.lightning_keepout_mm;
const opening = lightW / 2 + 1.5;
wallBlock(-innerX, innerX, floorTop, wallTop, -outerZ, -innerZ);
wallBlock(-innerX, -opening, floorTop, wallTop, innerZ, outerZ);
wallBlock(opening, innerX, floorTop, wallTop, innerZ, outerZ);
wallBlock(-opening, opening, floorTop, rearGlassY - 3, innerZ, outerZ);

// Electronics bay on the volume-button side.
const bay = (...extents) => block(shell, shellMat, ...extents, 'bay');
bay(bayOuterX, -outerX, foot, floorTop, ...bayZ);
bay(bayOuterX, bayOuterX + wall, floorTop, bayWall, ...bayZ);
bay(bayOuterX + wall, -outerX, floorTop, bayWall, bayZ[1] - wall, bayZ[1]);
// Strip along the outer edge for the buttons. Its wall is lower where the SYNC plug goes in.
export const strip = { x: (stripOuterX + wall + bayOuterX) / 2, y: floorTop, z: (bayZ[0] + bayZ[1]) / 2, socketZ: 0 };
bay(stripOuterX, bayOuterX, foot, floorTop, ...bayZ);
[[bayZ[0], -7, bayWall], [-7, 7, floorTop + 3.5], [7, bayZ[1], bayWall]].forEach(([z0, z1, top]) => bay(stripOuterX, stripOuterX + wall, floorTop, top, z0, z1));
[bayZ[0], bayZ[1] - wall].forEach((z) => bay(stripOuterX + wall, bayOuterX, floorTop, bayWall, z, z + wall));
export const bayCentreX = (bayOuterX + wall - outerX) / 2;
export const bayFloorY = floorTop;

// The ESP32-S3 stands on two bars, held down by a hook at the antenna end and two beside the USB sockets.
const [espL, espW, espT] = rig.parts.esp32.size_mm;
export const espSeat = { x: bayOuterX + wall + 2 + espW / 2, y: floorTop + 10.3, z: 19 };
const boardTop = espSeat.y + espT / 2, antennaEnd = espSeat.z + espL / 2, usbEnd = espSeat.z - espL / 2;
const hookGroup = group(shell), clipGroup = group(shell);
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

// Keyed connector between the sensors and the bay, so that the phone can be lifted out.
// Each wire has a place in it. The order keeps the bay free of crossings: ESP32-S3 wires first, piezo last.
const [plugL, plugW, plugH] = rig.parts.sensor_connector.size_mm;
const PLUG_ORDER = ['mems.GND', 'mems.SDO', 'mems.SCL', 'mems.SDA', 'mems.CS', 'mems.VIN', 'piezo.ceramic', 'piezo.brass'];
const firstZ = az(c.connector_first_y_mm), lastZ = firstZ + (PLUG_ORDER.length - 1) * c.connector_pitch_mm;
export const plug = {
  xSplit: -outerX - 2 - plugL * 0.55,   // where its two halves meet
  xIn: -outerX - 2, xOut: -outerX - 2 - plugL, y: rearGlassY - 8.2,
  z: Object.fromEntries(PLUG_ORDER.map((end, i) => [end, firstZ + i * c.connector_pitch_mm]))
};
export const connector = group(cradle, (plug.xIn + plug.xOut) / 2, plug.y, (firstZ + lastZ) / 2);
// The half with the key stays on the phone's wires.
export const phoneHalf = group(connector);
box(phoneHalf, plugL * 0.55, plugH, plugW, mat(0xeceff4, 0.5), plugL * 0.225, 0, 0);
box(connector, plugL * 0.45 - 0.2, plugH - 1.2, plugW - 1.2, mat(0xbac2de, 0.5), -plugL * 0.275, 0, 0);
box(phoneHalf, plugL * 0.5, 0.9, 3, mat(0xf9e2af, 0.5), plugL * 0.1, plugH / 2 + 0.4, 4);   // the key
bay(plug.xOut + 1, plug.xIn - 1, floorTop, plug.y - plugH / 2, firstZ - 1, lastZ + 1);                   // its seat

// Strain relief: an open clip that holds the ESP32-S3 wires, and posts for the two cables.
export const lanes = { x: plug.xOut - 5.2, pitch: 1.5, y: espSeat.y + 7 };
const clipZ = 19, clip = (...extents) => block(clipGroup, shellMat, ...extents, 'bay');
clip(lanes.x + 1, lanes.x + 2.6, floorTop, lanes.y + 2.6, clipZ - 1.5, clipZ + 1.5);
[-2.6, 1].forEach((dy) => clip(lanes.x - 4 * lanes.pitch - 0.6, lanes.x + 1, lanes.y + dy, lanes.y + dy + 1.6, clipZ - 1.5, clipZ + 1.5));
export const usbX = espSeat.x - 6.5;
[-1, 1].forEach((side) => clip(usbX + side * 4 - 1, usbX + side * 4 + 1, floorTop, boardTop + 4, bayZ[0], bayZ[0] + 4));
export const anchorZ = outerZ + c.cable_holder_mm - 3;
block(clipGroup, shellMat, -6, 6, foot, floorTop, outerZ, anchorZ + 3, 'wall');
[-1, 1].forEach((side) => block(clipGroup, shellMat, side * 3.3 - 1.2, side * 3.3 + 1.2, floorTop, rearGlassY - 2, anchorZ - 3, anchorZ + 3, 'wall'));

// A separate printed clip keeps the sound card in place on the desk.
export const cardSeat = { x: -222, y: 2, z: 69 };
const cardHolder = group(cradle);
box(cardHolder, 30, 2, 29, shellMat, cardSeat.x, 1, cardSeat.z);
[-1, 1].forEach((side) => {
  box(cardHolder, 16, 11, 1.8, shellMat, cardSeat.x, 7.5, cardSeat.z + side * 13.2);
  box(cardHolder, 16, 1.4, 2.6, shellMat, cardSeat.x, 14.8, cardSeat.z + side * 12.6);
});

// Rubber feet.
const feet = group(shell);
[[-outerX + 6, -outerZ + 6], [outerX - 6, -outerZ + 6], [outerX - 6, outerZ - 6], [stripOuterX + 6, outerZ - 6], [stripOuterX + 6, bayZ[0] + 6]]
  .forEach(([x, z]) => cylinder(feet, 4, foot, mat(0x313244, 0.95), x, foot / 2, z));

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
registerComp(feet, 'cradle_feet');
registerComp(bumperGroup, 'cradle_bumpers');
registerComp(shell, 'cradle_shell');
registerComp(padGroup, 'cradle_pads');
registerComp(hatch, 'cradle_hatch');
registerComp(connector, 'sensor_connector');
addAnchor('cradle_shell', group(shell, innerX + wall / 2, wallTop, 20));
addAnchor('cradle_pads', pads[2]);
addAnchor('cradle_hatch', hatch.children[0]);
addAnchor('sensor_connector', connector);

// The space around the camera that no pad or shell part may enter: down to 5 mm below the lenses.
const [pocketX, pocketY] = c.camera_pocket_mm;
export const cameraPocket = new THREE.Box3(
  new THREE.Vector3(ax(pocketX), rearGlassY - rig.phone.camera_lens_height_mm - c.min_clearance_mm, az(0)),
  new THREE.Vector3(ax(0), rearGlassY, az(pocketY)));

// Apple's no-metal zone on the side wall at x = 0: no wire or sensor may sit beside it.
const [sideFrom, sideTo] = rig.side_wall_keepout_y_mm;
export const sideWallZone = new THREE.Box3(new THREE.Vector3(PW / 2, rearGlassY, az(sideFrom)), new THREE.Vector3(outerX, rearGlassY + PD, az(sideTo)));

// Smallest gap between the given items and any solid. An item is {name, box} or {name, point, radius}.
export function clearances(items) {
  const limit = c.min_clearance_mm;
  let min = Infinity;
  const contacts = new Set();
  // The connector and clips in the electronics bay hold the wires on purpose.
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
