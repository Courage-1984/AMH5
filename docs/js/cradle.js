// The printed phone cradle, built from CradleSpec, and its clearance check. All in millimetres.
// It stands alone: the other prints are in prints.js.
import * as THREE from 'three';
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { add, box, cylinder, group, label, mat } from './parts.js';
import { cornerProfile, countersunk, plate, roundRect } from './outline.js';
import { addAnchor, registerComp } from './registry.js';
import { finish } from './textures.js';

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
// Every print is Catppuccin Mocha's Lavender: no wire and no signal has that colour. A lit surface shows lighter than its material
// is, so the plastic is that much darker, and the palette's own colour is what you see.
export const plastic = (hex, colour = new THREE.Color()) => colour.set(hex).multiplyScalar(0.62);
export const shellMat = finish(mat(plastic(0xb4befe), 0.75, 0.02, { envMapIntensity: 0.4, userData: { finish: ['printed'] } }));
export const padMat = mat(0x7f849c, 0.98, 0, { envMapIntensity: 0.4 });
export const solids = [];   // axis-aligned boxes that nothing but the phone may come near

// Printed pieces are simple convex blocks. Each keeps its own shape in *solid*, so that the print check can fill it cell by cell.
// Holes go straight down through a block: round ones { x, z, r } and slots { x, z, w, d }.
function holed(x0, x1, y0, y1, z0, z1, holes) {
  const shape = new THREE.Shape([[x0, z0], [x1, z0], [x1, z1], [x0, z1]].map(([x, z]) => new THREE.Vector2(x, z)));
  holes.forEach(({ x, z, r, w, d }) => shape.holes.push(r ? new THREE.Path().absarc(x, z, r, 0, Math.PI * 2, true)
    : new THREE.Path([[x - w / 2, z - d / 2], [x - w / 2, z + d / 2], [x + w / 2, z + d / 2], [x + w / 2, z - d / 2]].map(([a, b]) => new THREE.Vector2(a, b)))));
  return new THREE.ExtrudeGeometry(shape, { depth: y1 - y0, bevelEnabled: false, curveSegments: 20 }).rotateX(Math.PI / 2).translate(0, y1, 0);
}
const extent = (x0, x1, y0, y1, z0, z1) => new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1));
// A box given by its extents; it is also recorded for the clearance check.
export function block(parent, material, x0, x1, y0, y1, z0, z1, name, holes = []) {
  const mesh = holes.length ? add(parent, holed(x0, x1, y0, y1, z0, z1, holes), material) : box(parent, x1 - x0, y1 - y0, z1 - z0, material, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  if (name !== 'pad') mesh.userData.solid = { bottom: [x0, x1, z0, z1], top: [x0, x1, z0, z1], y0, y1, holes };
  solids.push({ name, mesh, box: extent(x0, x1, y0, y1, z0, z1) });
  return mesh;
}
// A block with sloped sides: *bottom* and *top* are [x from, x to, z from, z to]. Slopes of 45° print without supports.
export function wedge(parent, material, bottom, top, y0, y1, name) {
  const at = ([a, b, c, d], y) => [[a, y, c], [b, y, c], [b, y, d], [a, y, d]], [p, q] = [at(bottom, y0), at(top, y1)];
  const faces = [[p[0], p[1], p[2], p[3]], [q[3], q[2], q[1], q[0]], ...[0, 1, 2, 3].map((i) => [p[(i + 1) % 4], p[i], q[i], q[(i + 1) % 4]])];
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(faces.flatMap(([a, b, c, d]) => [a, b, c, a, c, d]).flat(), 3));
  geometry.computeVertexNormals();
  const mesh = add(parent, geometry, material);
  mesh.userData.solid = { bottom, top, y0, y1, holes: [] };
  solids.push({ name, mesh, box: extent(Math.min(bottom[0], top[0]), Math.max(bottom[1], top[1]), y0, y1, Math.min(bottom[2], top[2]), Math.max(bottom[3], top[3])) });
  return mesh;
}
// A round peg or boss, standing on what is below it.
export function post(parent, material, x, z, radius, y0, y1, name) {
  const mesh = cylinder(parent, radius, y1 - y0, material, x, (y0 + y1) / 2, z, 24), reach = [x - radius, x + radius, z - radius, z + radius];
  mesh.userData.solid = { bottom: reach, top: reach, y0, y1, holes: [], round: { x, z, radius } };
  solids.push({ name, mesh, box: extent(reach[0], reach[1], y0, y1, reach[2], reach[3]) });
  return mesh;
}
export const PEG = 1.6, PEG_HOLE = 1.9, SCREW_HOLE = 1.7, PILOT = 1.3;   // radii: a screw cuts its own thread in a pilot hole
// Slots for a strip of hook-and-loop tape, on both sides of a cable of this radius that runs along x or z.
const [slotLong, slotWide] = c.tie_slot_mm;
export const tieSlots = ({ x, z, radius, along }) => [-1, 1].map((side) => {
  const off = side * (radius + 4.6);
  return along === 'z' ? { x: x + off, z, w: slotWide, d: slotLong } : { x, z: z + off, w: slotLong, d: slotWide };
});
// A U-shaped block that a cable is tied down into. It stands on *from*, and is as wide as the cable needs.
export function cableRest(parent, material, { x, y, z, radius, along }, from, name) {
  const put = (across, y0, y1) => (along === 'z' ? block(parent, material, x + across[0], x + across[1], y0, y1, z - slotLong / 2, z + slotLong / 2, name)
    : block(parent, material, x - slotLong / 2, x + slotLong / 2, y0, y1, z + across[0], z + across[1], name));
  const inner = radius + 0.1, outer = radius + 2.5;
  put([-outer, outer], from, y - inner);
  put([-outer, -inner], y - inner, y + radius + 0.8);
  put([inner, outer], y - inner, y + radius + 0.8);
}
// Each print is marked with its own name. *down* puts it on the underside.
export function nameOn(parent, id, width, x, y, z, { depth = 3.4, turn = 0, down = false, upright = false, text = rig.prints[id].label } = {}) {
  const mark = label(parent, text, width, depth, x, y + (down ? -0.03 : 0.03), z, '#1e1e2e');
  if (down) mark.rotation.x = Math.PI / 2;
  if (upright) mark.rotation.x = 0;
  mark.rotation.z = turn;
  mark.userData.nameOf = id;
  return mark;
}
const wallBlock = (...extents) => block(shell, shellMat, ...extents, 'wall');
// The opening for the hatch is a sloped seat: wide below and narrow above on three sides. At the end towards the vents the
// slope is turned round, and there the hatch hooks over it. So nothing overhangs, in the floor or in the hatch.
const slope = c.hatch_ledge_mm, seat = foot + slope;
const floorBlock = (x0, x1, z0, z1, y0 = foot, y1 = floorTop, holes = []) => block(shell, shellMat, x0, x1, y0, y1, z0, z1, 'floor', holes);
const hx0 = ax(cavity.x_max_mm), hx1 = ax(cavity.x_min_mm), hz0 = az(cavity.y_min_mm), hz1 = az(cavity.y_max_mm);
const buttonAt = c.hatch_button_at_mm.map(([x, y]) => ({ x: ax(x), z: az(y) }));
floorBlock(-outerX, outerX, hz1 + slope, outerZ, foot, floorTop, buttonAt.map((at) => ({ ...at, r: PILOT })));
floorBlock(-outerX, hx0 - slope, hz0 - slope, hz1 + slope);
floorBlock(hx1 + slope, outerX, hz0 - slope, hz1 + slope);
const sloped = (bottom, top, y0, y1) => wedge(shell, shellMat, bottom, top, y0, y1, 'floor');
[[hx0 - slope, hx0, hx0 - slope], [hx1, hx1 + slope, hx1 + slope]].forEach(([from, to, outside]) => {
  sloped([outside, outside, hz0, hz1 + slope], [from, to, hz0, hz1 + slope], foot, seat);
  floorBlock(from, to, hz0, hz1 + slope, seat, floorTop);
});
sloped([hx0 - slope, hx1 + slope, hz1 + slope, hz1 + slope], [hx0 - slope, hx1 + slope, hz1, hz1 + slope], foot, seat);
floorBlock(hx0 - slope, hx1 + slope, hz1, hz1 + slope, seat, floorTop);
floorBlock(hx0 - slope, hx1 + slope, hz0 - slope, hz0, foot, floorTop - slope);
sloped([hx0 - slope, hx1 + slope, hz0 - slope, hz0], [hx0 - slope, hx1 + slope, hz0 - slope, hz0 - slope], floorTop - slope, floorTop);
// The hatch goes in from below: hook it over that end, then swing it up until it lies in its seat.
const hatchMat = mat(0x585b70, 0.7), PLAY = 0.3;
const hatchTop = [hx0 + PLAY, hx1 - PLAY, hz0 + PLAY, hz1 - PLAY];
wedge(hatch, hatchMat, [hx0 - slope + PLAY, hx1 + slope - PLAY, hz0 + PLAY, hz1 + slope - PLAY], hatchTop, foot, seat, 'hatch');
block(hatch, hatchMat, hatchTop[0], hatchTop[1], seat, floorTop, hatchTop[2], hatchTop[3], 'hatch');
wedge(hatch, hatchMat, [hx0 + 2, hx1 - 2, hz0 + PLAY, hz0 + PLAY + 1], [hx0 + 2, hx1 - 2, hz0 - slope + PLAY, hz0 + PLAY + 1], floorTop - slope, floorTop, 'hatch');
nameOn(hatch, 'sensor_hatch', 40, (hx0 + hx1) / 2, floorTop, (hz0 + hz1) / 2, { depth: 4.4 });
nameOn(hatch, 'sensor_hatch', 40, (hx0 + hx1) / 2, foot, (hz0 + hz1) / 2, { depth: 4.4, down: true });
// Two buttons turn under its other end. Each turns on a countersunk nylon screw, up into a boss on the inside of the floor. It belongs to the cradle and stays on it when open.
const [buttonLong, buttonWide, buttonThick] = c.hatch_button_mm, [bossWide, bossHigh] = c.hatch_boss_mm, [screwLong, headWide, headHigh] = c.hatch_screw_mm;
export const BUTTON_GAP = foot - 0.1 - buttonThick;   // to the desk
export const hatchButtons = buttonAt.map(({ x, z }) => {
  post(shell, shellMat, x, z, bossWide / 2, floorTop, floorTop + bossHigh, 'floor');
  const turn = group(shell, x, BUTTON_GAP, z);
  const shape = roundRect(buttonWide, buttonLong, buttonWide / 2 - 0.01).map(([bx, bz]) => [bx, bz + buttonWide / 2 - buttonLong / 2]);
  add(turn, countersunk(shape, buttonThick, headWide / 2 + 0.05, SCREW_HOLE, headHigh), mat(0xf9e2af, 0.6)).userData.printed = 'hatch_button';
  add(turn, new THREE.CylinderGeometry(PILOT, headWide / 2, headHigh, 24), mat(0xe6e9ef, 0.5), 0, headHigh / 2 - 0.01, 0);
  cylinder(turn, PILOT - 0.02, screwLong - headHigh, mat(0xe6e9ef, 0.5), 0, (screwLong + headHigh) / 2, 0, 20);
  box(turn, headWide * 0.7, 0.1, 0.8, mat(0x45475a), 0, -0.02, 0);
  nameOn(turn, 'hatch_button', 7.6, 0, 0, -7.2, { depth: 2.2, down: true, turn: Math.PI / 2 }).material.color.set(0x181825);
  registerComp(turn, 'hatch_buttons');
  return turn;
});
// *open* runs from 0, across the hatch, to 1, turned outwards and clear of it.
// The hatch's way out: [how far, degrees, along, down], worked out on its section so that it touches the floor nowhere. The end away from
// the vents swings down first, then the hook slides out of its slot. On the way in it is the other way round.
const HATCH_WAY = [[0, 0, 0, 0], [0.04, 1, 0.12, -0.2], [0.2, 5, 0.7, -0.6], [0.44, 11, 1.5, -1.4], [0.47, 11, 1.7, -1.8], [0.55, 11, 2.2, -3.6], [1, 11, 3, -26]];
export function openHatch(open) {
  const n = Math.max(1, HATCH_WAY.findIndex(([at]) => at >= open)), [a, b] = [HATCH_WAY[n - 1], HATCH_WAY[n]], k = (open - a[0]) / (b[0] - a[0]);
  const [, degrees, along, down] = a.map((v, i) => v + (b[i] - v) * k), turn = degrees * Math.PI / 180, [y, z] = [floorTop, hz0 - slope + PLAY];   // the hook's tip
  hatch.rotation.x = turn;
  hatch.position.y += y + down - (y * Math.cos(turn) - z * Math.sin(turn));
  hatch.position.z += z + along - (y * Math.sin(turn) + z * Math.cos(turn));
}
export const turnButtons = (open) => hatchButtons.forEach((turn) => { turn.rotation.y = -Math.sign(turn.position.x) * open * Math.PI / 2; });
// Vents: real slots, left open between ribs.
const vented = group(shell);
const [ventW, ventL] = c.vent_slot_mm;
floorBlock(-outerX, -ventW / 2, -outerZ, hz0 - slope);
floorBlock(ventW / 2, outerX, -outerZ, hz0 - slope);
export const vents = c.vent_y_mm.map(az);
[-outerZ, ...vents.map((z) => z + ventL / 2)].forEach((from, i) => block(vented, shellMat, -ventW / 2, ventW / 2, foot, floorTop, from, i < vents.length ? vents[i] - ventL / 2 : hz0 - slope, 'floor'));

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
const [railLong, railWide] = c.wire_rail_mm, slotMiddle = (channel.zMin + channel.zMax) / 2;
block(clipGroup, shellMat, -outerX - railWide, -outerX, foot, railTop, slotMiddle - railLong / 2, slotMiddle + railLong / 2, 'bay',
  [-1, 1].map((side) => ({ x: -outerX - railWide / 2, z: slotMiddle + side * 21, w: slotLong, d: slotWide })));
// The arm for the Lightning adapter sits on this lip, over two pegs. Its two screws are close to the wall.
const [lipLong, lipWide] = c.arm_lip_mm;
export const ARM_X = 9, armScrewZ = outerZ + 5, armPegZ = outerZ + 12;
block(shell, shellMat, -lipWide / 2, lipWide / 2, foot, floorTop, outerZ, outerZ + lipLong, 'floor', [-ARM_X, ARM_X].map((x) => ({ x, z: armScrewZ, r: PILOT })));
[-ARM_X, ARM_X].forEach((x) => post(shell, shellMat, x, armPegZ, PEG, floorTop, floorTop + c.floor_mm + 1, 'floor'));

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
nameOn(shell, 'phone_cradle', 40, 0, floorTop, -74, { depth: 5 });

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
addAnchor('cable_clips', group(clipGroup, -outerX - railWide / 2, railTop, slotMiddle));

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
