// The printed cradle, built from CradleSpec, and its clearance check. All in millimetres.
import * as THREE from 'three';
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { box, group, label, mat } from './parts.js';
import { addCallout, registerComp } from './registry.js';

const c = rig.cradle;
const gap = c.wall_gap_mm, wall = c.wall_mm;
const floorTop = c.floor_mm;
export const rearGlassY = floorTop + c.cavity_depth_mm;
export const cradlePhoneY = rearGlassY + PD / 2;
const wallTop = c.height_mm;
const innerX = PW / 2 + gap, outerX = innerX + wall, innerZ = PL / 2 + gap, outerZ = innerZ + wall;
const cavity = c.sensor_cavity;
// The wire channel through the volume-button wall sits level with the sensor cavity.
export const channel = { x: -outerX, zMin: az(cavity.y_min_mm), zMax: az(cavity.y_max_mm) };
const bayOuterX = -outerX - c.electronics_bay_width_mm, bayZ = [-30, outerZ], bayWall = 15;

export const cradle = group(world);
export const shell = group(cradle);
export const padGroup = group(cradle);
export const hatch = group(cradle);
const shellMat = mat(0x7086b8, 0.7, 0.02);
const padMat = mat(0x7f849c, 0.98, 0);
export const solids = [];   // axis-aligned boxes that nothing but the phone may come near

// A box given by its extents; it is also recorded for the clearance check.
function block(parent, material, x0, x1, y0, y1, z0, z1, name) {
  const mesh = box(parent, x1 - x0, y1 - y0, z1 - z0, material, (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2);
  solids.push({ name, mesh, box: new THREE.Box3(new THREE.Vector3(x0, y0, z0), new THREE.Vector3(x1, y1, z1)) });
  return mesh;
}

// Floor, open under the sensor cavity; the hatch closes it.
const hx0 = ax(cavity.x_max_mm), hx1 = ax(cavity.x_min_mm), hz0 = az(cavity.y_min_mm), hz1 = az(cavity.y_max_mm);
block(shell, shellMat, -outerX, outerX, 0, floorTop, -outerZ, hz0, 'floor');
block(shell, shellMat, -outerX, outerX, 0, floorTop, hz1, outerZ, 'floor');
block(shell, shellMat, -outerX, hx0, 0, floorTop, hz0, hz1, 'floor');
block(shell, shellMat, hx1, outerX, 0, floorTop, hz0, hz1, 'floor');
block(hatch, mat(0x585b70, 0.7), hx0 + 0.3, hx1 - 0.3, 0, floorTop, hz0 + 0.3, hz1 - 0.3, 'hatch');
// Vent slots in the floor.
for (let z = -60; z <= 0; z += 12) box(shell, 44, 0.2, 3, mat(0x11111b), 0, floorTop + 0.05, z);

// Side walls as runs of [z from, z to, bottom, top]: scallops for buttons, thumb notches, channel.
const [vol0, vol1] = c.button_scallop_y_mm.map(az);
const [side0, side1] = c.side_button_scallop_y_mm.map(az);
const scallop = rearGlassY - 3, thumb = rearGlassY;
const runs = (list, x0, x1) => list.forEach(([z0, z1, y0, y1]) => block(shell, shellMat, x0, x1, y0, y1, z0, z1, 'wall'));
runs([[-outerZ, vol0, floorTop, wallTop], [vol0, vol1, floorTop, scallop], [vol1, -2, floorTop, wallTop], [-2, 14, floorTop, thumb],
  [14, channel.zMin, floorTop, wallTop], [channel.zMin, channel.zMax, rearGlassY, wallTop], [channel.zMax, outerZ, floorTop, wallTop]], -outerX, -innerX);
runs([[-outerZ, side0, floorTop, wallTop], [side0, side1, floorTop, scallop], [side1, -2, floorTop, wallTop], [-2, 14, floorTop, thumb],
  [14, outerZ, floorTop, wallTop]], innerX, outerX);
// Top wall, and the bottom wall with the Lightning opening.
const [lightW] = rig.phone.lightning_keepout_mm;
const opening = lightW / 2 + 1.5;
block(shell, shellMat, -innerX, innerX, floorTop, wallTop, -outerZ, -innerZ, 'wall');
block(shell, shellMat, -innerX, -opening, floorTop, wallTop, innerZ, outerZ, 'wall');
block(shell, shellMat, opening, innerX, floorTop, wallTop, innerZ, outerZ, 'wall');
block(shell, shellMat, -opening, opening, floorTop, rearGlassY - 3, innerZ, outerZ, 'wall');

// Electronics bay on the volume-button side.
block(shell, shellMat, bayOuterX, -outerX, 0, floorTop, bayZ[0], bayZ[1], 'bay floor');
block(shell, shellMat, bayOuterX, bayOuterX + wall, floorTop, bayWall, bayZ[0], bayZ[1], 'bay wall');
block(shell, shellMat, bayOuterX + wall, -outerX, floorTop, bayWall, bayZ[1] - wall, bayZ[1], 'bay wall');
export const bayCentreX = (bayOuterX + wall - outerX) / 2;
export const bayFloorY = floorTop;

// Standoffs under both ends of the ESP32-S3 board.
export const espSeat = { x: bayCentreX - 4.5, y: floorTop + 10.3, z: 19 };
[-29, 29].forEach((dz) => box(shell, 12, 9.5, 3, shellMat, espSeat.x, floorTop + 4.75, espSeat.z + dz));

// Foam pads under the rear glass, and small side bumpers.
export const pads = c.pads.map((p) => block(padGroup, padMat, ax(p.x_max_mm), ax(p.x_min_mm), floorTop, rearGlassY, az(p.y_min_mm), az(p.y_max_mm), 'pad'));
[-70, 20, 72].forEach((z) => [[-innerX, -PW / 2], [PW / 2, innerX]].forEach(([x0, x1]) =>
  box(padGroup, x1 - x0, 5, 8, padMat, (x0 + x1) / 2, rearGlassY + 3.5, z)));
label(shell, 'AMH5 CRADLE (not print-ready)', 60, 5, 0, floorTop + 0.2, -74, '#a6adc8');

registerComp(shell, 'cradle_shell');
registerComp(padGroup, 'cradle_pads');
registerComp(hatch, 'cradle_hatch');
addCallout('cradle_shell', 'Printed cradle shell', 'mech', shell.children[0], innerX + 6, 28, -60);
addCallout('cradle_pads', 'Soft foam pads (perimeter only)', 'mech', pads[2], 6, 16, 0);
addCallout('cradle_hatch', 'Sensor hatch', 'mech', hatch.children[0], 0, -2, 0);

// Smallest gap between the given items and any solid. An item is {name, box} or {name, point, radius}.
export function clearances(items) {
  const limit = c.min_clearance_mm;
  let min = Infinity;
  const contacts = new Set();
  items.forEach((item) => solids.forEach((solid) => {
    let d;
    if (item.point) d = solid.box.distanceToPoint(item.point) - item.radius;
    else {
      const axis = (k) => Math.max(solid.box.min[k] - item.box.max[k], item.box.min[k] - solid.box.max[k], 0);
      d = Math.hypot(axis('x'), axis('y'), axis('z'));
    }
    min = Math.min(min, d);
    if (d < limit) contacts.add(`${item.name} / ${solid.name}`);
  }));
  return { min, limit, contacts: [...contacts] };
}
