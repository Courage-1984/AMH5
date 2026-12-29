// The printed phone cradle, built from CradleSpec, and its clearance check. All in millimetres.
// It stands alone: the other prints are in prints.js.
import * as THREE from 'three';
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { add, box, cylinder, group, label, mat } from './parts.js';
import { cornerProfile, plate, roundRect } from './outline.js';
import { addAnchor, registerComp } from './registry.js';

const c = rig.cradle;
const gap = c.wall_gap_mm, wall = c.wall_mm, foot = c.foot_mm;
export const floorTop = foot + c.floor_mm;
export const rearGlassY = floorTop + c.cavity_depth_mm;
export const cradlePhoneY = rearGlassY + PD / 2;
const wallTop = c.height_mm;
const innerX = PW / 2 + gap, innerZ = PL / 2 + gap;
export const outerX = innerX + wall, outerZ = innerZ + wall;
const cavity = c.sensor_cavity;
// The slot for the sensor wires, level with the sensor cavity and open at the top: the phone lifts out with its plugs on.
export const channel = { zMin: az(cavity.y_min_mm), zMax: az(cavity.y_max_mm) };
export const cradle = group(world);
export const shell = group(cradle);
export const padGroup = group(cradle);
export const hatch = group(cradle);
export const shellMat = mat(0x7086b8, 0.75, 0.02, { envMapIntensity: 0.4 });
export const padMat = mat(0x7f849c, 0.98, 0, { envMapIntensity: 0.4 });
export const solids = [];   // axis-aligned boxes that nothing but the phone may come near

// A box given by its extents; it is also recorded for the clearance check.
export function block(parent, material, x0, x1, y0, y1, z0, z1, name) {
  const mesh = box(parent, x1 - x0, y1 - y0, z1 - z0, material, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  solids.push({ name, mesh, box: new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1)) });
  return mesh;
}
const wallBlock = (...extents) => block(shell, shellMat, ...extents, 'wall');
// The floor is two layers. The opening in the lower one is wider all round: that step is the ledge for the hatch.
const ledge = c.hatch_ledge_mm, step = foot + c.floor_mm / 2;
const floorBlock = (x0, x1, z0, z1, y0 = foot, y1 = floorTop, parent = shell) => block(parent, shellMat, x0, x1, y0, y1, z0, z1, 'floor');
const hx0 = ax(cavity.x_max_mm), hx1 = ax(cavity.x_min_mm), hz0 = az(cavity.y_min_mm), hz1 = az(cavity.y_max_mm);
[[foot, step, ledge], [step, floorTop, 0]].forEach(([y0, y1, grow]) => {
  floorBlock(-outerX, outerX, hz1 + grow, outerZ, y0, y1);
  floorBlock(-outerX, hx0 - grow, hz0 - grow, hz1 + grow, y0, y1);
  floorBlock(hx1 + grow, outerX, hz0 - grow, hz1 + grow, y0, y1);
  if (!grow) floorBlock(-outerX, outerX, hz0 - ledge, hz0, y0, y1);
});
// The hatch goes in from below. Two tongues rest on the floor at one end; at the other two buttons turn under it.
const hatchMat = mat(0x585b70, 0.7), hatchPart = (...extents) => block(hatch, hatchMat, ...extents, 'hatch');
hatchPart(hx0 - ledge + 0.3, hx1 + ledge - 0.3, foot, step - 0.1, hz0 - ledge + 0.3, hz1 + ledge - 0.3);
hatchPart(hx0 + 0.3, hx1 - 0.3, step - 0.1, floorTop, hz0 + 0.3, hz1 - 0.3);
[-18, 18].forEach((x) => hatchPart(x - 5, x + 5, floorTop + 0.1, floorTop + 1.6, hz0 - 3, hz0 + 4));
// Each button turns on a countersunk nylon screw, up into a boss on the inside of the floor. It belongs to the cradle and stays on it when open.
const [buttonLong, buttonWide, buttonThick] = c.hatch_button_mm, [bossWide, bossHigh] = c.hatch_boss_mm, [, headWide, headHigh] = c.hatch_screw_mm;
export const BUTTON_GAP = foot - 0.1 - buttonThick;   // to the desk
export const hatchButtons = c.hatch_button_at_mm.map(([x, y]) => {
  const boss = cylinder(shell, bossWide / 2, bossHigh, shellMat, ax(x), floorTop + bossHigh / 2, az(y), 24), half = bossWide / 2;
  solids.push({ name: 'floor', mesh: boss, box: new THREE.Box3(new THREE.Vector3(ax(x) - half, floorTop, az(y) - half), new THREE.Vector3(ax(x) + half, floorTop + bossHigh, az(y) + half)) });
  const turn = group(shell, ax(x), BUTTON_GAP, az(y));
  add(turn, plate(roundRect(buttonWide, buttonLong, buttonWide / 2 - 0.01), buttonThick), mat(0xf9e2af, 0.6), 0, buttonThick / 2, buttonWide / 2 - buttonLong / 2);
  cylinder(turn, headWide / 2, headHigh, mat(0xe6e9ef, 0.5), 0, headHigh / 2 - 0.01, 0, 24);
  box(turn, headWide * 0.7, 0.1, 0.8, mat(0x45475a), 0, -0.02, 0);
  registerComp(turn, 'hatch_buttons');
  return turn;
});
// *open* runs from 0, across the hatch, to 1, turned outwards and clear of it.
export const turnButtons = (open) => hatchButtons.forEach((turn) => { turn.rotation.y = -Math.sign(turn.position.x) * open * Math.PI / 2; });
// Vents: real slots, left open between ribs.
const vented = group(shell);
const [ventW, ventL] = c.vent_slot_mm;
floorBlock(-outerX, -ventW / 2, -outerZ, hz0 - ledge);
floorBlock(ventW / 2, outerX, -outerZ, hz0 - ledge);
export const vents = c.vent_y_mm.map(az);
[-outerZ, ...vents.map((z) => z + ventL / 2)].forEach((from, i) => block(vented, shellMat, -ventW / 2, ventW / 2, foot, floorTop, from, i < vents.length ? vents[i] - ventL / 2 : hz0 - ledge, 'floor'));

// Side walls as runs of [z from, z to, bottom, top]: scallops for buttons, thumb notches, and the open slot.
const [vol0, vol1] = c.button_scallop_y_mm.map(az);
const [side0, side1] = c.side_button_scallop_y_mm.map(az);
const windowZ = az(rig.side_wall_keepout_y_mm[0]);   // beside Apple's side-wall window the wall stays the same height
const scallop = rearGlassY - 3, thumb = rearGlassY;
const runs = (list, x0, x1) => list.forEach(([z0, z1, y0, y1]) => wallBlock(x0, x1, y0, y1, z0, z1));
runs([[-outerZ, vol0, floorTop, wallTop], [vol0, vol1, floorTop, scallop], [vol1, -2, floorTop, wallTop], [-2, 14, floorTop, thumb],
  [14, channel.zMin, floorTop, wallTop], [channel.zMax, outerZ, floorTop, wallTop]], -outerX, -innerX);
runs([[-outerZ, side0, floorTop, wallTop], [side0, side1, floorTop, scallop], [side1, -2, floorTop, wallTop], [-2, windowZ, floorTop, thumb],
  [windowZ, outerZ, floorTop, wallTop]], innerX, outerX);
// Top wall, and the bottom wall with the Lightning opening.
const [lightW] = rig.phone.lightning_keepout_mm;
const opening = lightW / 2 + 1.5;
wallBlock(-innerX, innerX, floorTop, wallTop, -outerZ, -innerZ);
wallBlock(-innerX, -opening, floorTop, wallTop, innerZ, outerZ);
wallBlock(opening, innerX, floorTop, wallTop, innerZ, outerZ);
wallBlock(-opening, opening, floorTop, rearGlassY - 3, innerZ, outerZ);

// A rail outside the slot ties the two ends of the wall together again. The sensor wires lie on it, held by a
// hook-and-loop tie, so that a pull on them stops at the cradle and not at the phone.
const clipGroup = group(shell);
export const railTop = floorTop + 5.5;
block(clipGroup, shellMat, -outerX - 5, -outerX, foot, railTop, channel.zMin - 5, channel.zMax + 5, 'bay');
// The arm for the Lightning adapter sits on this lip, over two pegs.
const [lipLong, lipWide] = c.arm_lip_mm;
block(shell, shellMat, -lipWide / 2, lipWide / 2, foot, floorTop, outerZ, outerZ + lipLong, 'floor');
[-10, 10].forEach((x) => cylinder(shell, 1.6, c.floor_mm + 1, shellMat, x, floorTop + (c.floor_mm + 1) / 2, outerZ + 5, 16));
// Slots for the ties, beside every place where a cable is held.
const slotMat = mat(0x181825, 0.9);
export const tieSlot = (parent, x, y, z, w = 4, d = 2) => box(parent, w, 0.3, d, slotMat, x, y + 0.02, z);
[-1, 1].forEach((side) => { tieSlot(clipGroup, -outerX - 2.5, railTop, (channel.zMin + channel.zMax) / 2 + side * 21, 3, 3); });

// Rubber feet: one near each corner of every print that stands on the desk.
const footMat = mat(0x313244, 0.95);
export const feet = (parent, points) => points.forEach(([x, z]) => registerComp(cylinder(parent, 4, foot, footMat, x, foot / 2, z), 'cradle_feet'));
export const corners = (x0, x1, z0, z1, inset = 7) => [x0 + inset, x1 - inset].flatMap((x) => [z0 + inset, z1 - inset].map((z) => [x, z]));
feet(shell, corners(-outerX, outerX, -outerZ, outerZ));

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
registerComp(clipGroup, 'cable_clips');
registerComp(bumperGroup, 'cradle_bumpers');
registerComp(shell, 'cradle_shell');
registerComp(padGroup, 'cradle_pads');
registerComp(hatch, 'cradle_hatch');
addAnchor('cradle_shell', group(shell, innerX + wall / 2, wallTop, 20));
addAnchor('cradle_pads', pads[2]);
addAnchor('cradle_hatch', hatch.children[0]);
addAnchor('hatch_buttons', hatchButtons[1]);
addAnchor('cable_clips', group(clipGroup, -outerX - 2.5, railTop, (channel.zMin + channel.zMax) / 2));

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
  // The rail outside the slot holds the wires on purpose.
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
