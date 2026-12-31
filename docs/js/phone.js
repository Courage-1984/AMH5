// The bare iPhone 14 Plus and the sensors on its rear glass, built in millimetres.
// Canonical build: screen up (+Y), rear glass down (-Y), bottom edge +Z.
import * as THREE from 'three';
import { rig } from './data.js';
import { PD, PL, PW, ax, az, world } from './units.js';
import { add, box, cylinder, group, label, mat, metal, pin, rounded } from './parts.js';
import { between, clipTo, fourCorners, inset, phoneLoop, plate, profiled, roundRect, withCutout } from './outline.js';
import { addAnchor, registerComp } from './registry.js';
import { painted } from './textures.js';

const spec = rig.phone;
const rear = -PD / 2;

// phoneAssembly holds the phone and sensors; it vibrates and turns over between rigs.
export const phoneAssembly = group(world);
export const phone = group(phoneAssembly);

// Colours of the blue iPhone 14 Plus.
const ALUMINIUM = 0x86a5c2, GLASS = 0x7fa3c4;

// The aluminium housing is a little thinner than the phone: both glasses stand proud of it.
const wall = rig.outline.wall, housing = wall.at(-1)[1], glassIn = (PW - spec.glass_mm[0]) / 2;
export const frame = add(phone, profiled(phoneLoop, [...wall.map(([by, y]) => [by, -y]).reverse(), ...wall]), mat(ALUMINIUM, 0.34, 0.9));
const glassLoop = inset(phoneLoop, glassIn), glassRound = spec.flat_from_edge_mm - glassIn, glassThick = PD / 2 - housing + 0.3;
export const rearGlass = add(phone, plate(glassLoop, glassThick, glassRound), mat(GLASS, 0.16, 0.25), 0, rear + glassThick / 2, 0);
export const frontScreen = add(phone, plate(glassLoop, glassThick, glassRound), mat(0x050508, 0.15, 0, { envMapIntensity: 0.12 }), 0, PD / 2 - glassThick / 2, 0);
// Anything flat on a face of the phone is drawn this far out of it, so that the two do not flicker.
const SKIN = 0.03;

// What the screen shows: a chat with its keyboard, so that typing has something to hit, or a player while music plays.
const INK = '#cdd6f4', QUIET = '#a6adc8', CARD = '#313244';
function screenOf(draw) {
  const c = document.createElement('canvas'); c.width = 360; c.height = 778;
  const g = c.getContext('2d');
  g.fillStyle = '#181825'; g.fillRect(0, 0, 360, 778);
  g.fillStyle = INK; g.font = 'bold 17px sans-serif'; g.textAlign = 'center'; g.fillText('9:41', 62, 25);   // status bar, beside the cut-out
  g.fillRect(288, 12, 26, 13); g.fillRect(315, 16, 2, 5);
  draw(g);
  return painted(c);
}
const screens = {
  keyboard: screenOf((g) => {
    g.textAlign = 'left';
    g.fillStyle = CARD; g.fillRect(20, 90, 300, 56); g.fillRect(70, 170, 270, 56);
    g.fillStyle = INK; g.font = '20px sans-serif';
    g.fillText('AMH5 typing capture', 34, 125); g.fillText('tap, tap, tap…', 84, 205);
    g.fillStyle = CARD; g.fillRect(0, 500, 360, 278);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    ['QWERTYUIOP', 'ASDFGHJKL', 'ZXCVBNM'].forEach((row, r) => [...row].forEach((letter, i) => {
      const x = 18 + r * 17 + i * 36, y = 538 + r * 56;
      g.fillStyle = '#585b70'; g.fillRect(x - 15, y - 22, 30, 44);
      g.fillStyle = '#ffffff'; g.fillText(letter, x, y);
    }));
    g.fillStyle = '#585b70'; g.fillRect(84, 690, 190, 42);
  }),
  music: screenOf((g) => {
    const cover = g.createLinearGradient(45, 110, 315, 380);
    cover.addColorStop(0, '#cba6f7'); cover.addColorStop(1, '#89b4fa');
    g.fillStyle = cover; g.fillRect(45, 110, 270, 270);
    // The beat, as bars on the cover.
    g.fillStyle = 'rgba(17, 17, 27, 0.55)';
    [40, 90, 150, 70, 120, 180, 100, 60, 130].forEach((high, i) => g.fillRect(69 + i * 26, 245 - high / 2, 14, high));
    g.textAlign = 'left'; g.fillStyle = INK; g.font = 'bold 24px sans-serif'; g.fillText('AMH5 test track', 45, 432);
    g.fillStyle = QUIET; g.font = '19px sans-serif'; g.fillText('Music Haptics on', 45, 462);
    g.fillStyle = CARD; g.fillRect(45, 500, 270, 6); g.fillStyle = INK; g.fillRect(45, 500, 96, 6);
    g.beginPath(); g.arc(141, 503, 8, 0, 7); g.fill();
    const wedge = (points) => { g.beginPath(); points.forEach(([x, y]) => g.lineTo(x, y)); g.fill(); };
    g.fillRect(163, 575, 13, 50); g.fillRect(186, 575, 13, 50);   // pause
    wedge([[112, 580], [112, 620], [84, 600]]); g.fillRect(78, 580, 6, 40);
    wedge([[250, 580], [250, 620], [278, 600]]); g.fillRect(279, 580, 6, 40);
  })
};
export const display = add(phone, plate(withCutout(inset(phoneLoop, spec.bezel_mm)), 0.02),
  new THREE.MeshBasicMaterial({ map: screens.keyboard }), 0, PD / 2 + SKIN - 0.01, 0);
export const showScreen = (name) => { display.material.map = screens[name]; };
// Where the typing finger lands (the "H" key), in phone coordinates.
export const keyPoint = new THREE.Vector3(spec.display_mm[0] * (18 + 17 + 5 * 36 - 180) / 360,
  PD / 2 + SKIN, spec.display_mm[1] * (594 - 389) / 778);

// The earpiece slot at the top of the front. It also holds the front microphone.
const [slotWide, slotHigh, slotY] = spec.receiver_mm;
export const earpiece = add(phone, plate(roundRect(slotWide, slotHigh, slotHigh / 2 - 0.01), 0.1), mat(0x2b2d3a, 0.8), 0, PD / 2 + SKIN - 0.05, az(slotY));

// Buttons, switch and SIM tray on the long edges: pills at mid-depth, each as wide and as proud as Apple draws it.
export const edgeFeatures = {};
spec.edge_features.forEach((f, i) => {
  const out = spec.edge_feature_out_mm[i] || 2 * SKIN, wide = spec.edge_feature_width_mm[i], side = f.x_mm === 0 ? 1 : -1;
  const pill = (grow, proud, material) => {
    const mesh = add(phone, plate(roundRect(wide + grow, f.length_mm + grow, (wide + grow) / 2 - 0.01), 2 * proud, Math.min(0.15, proud / 2)), material, ax(f.x_mm), 0, az(f.y_mm));
    mesh.rotation.z = side * Math.PI / 2;
    return mesh;
  };
  edgeFeatures[f.name] = pill(0, out, mat(ALUMINIUM, 0.3, 0.9));
  registerComp(pill(0.3, SKIN, mat(0x4a5a6c, 0.6, 0.4)), f.name === 'sim_tray' ? 'sim_tray' : 'phone_buttons');   // the gap around it
});
// Plastic antenna gaps in the long side walls.
const across = [...wall.map(([by, y]) => [by, -y]).reverse(), ...wall].map(([by, y]) => new THREE.Vector2(PW / 2 - by + SKIN / 2, y));
spec.antenna_bands_y_mm.forEach(([from, to]) => [-1, 1].forEach((side) => {
  const band = new THREE.ExtrudeGeometry(new THREE.Shape([...across, new THREE.Vector2(PW / 2 - 1.2, housing), new THREE.Vector2(PW / 2 - 1.2, -housing)]), { depth: to - from, bevelEnabled: false });
  const mesh = add(phone, band, mat(0x7f95aa, 0.6), 0, 0, az(side > 0 ? from : to));
  if (side < 0) mesh.rotation.y = Math.PI;
}));

// Camera plateau with its sloped edge, both lenses, flash and rear microphone.
const plateau = spec.camera_plateau, plateauTop = spec.camera_plateau_inner, lift = spec.camera_plateau_height_mm, lensHigh = spec.camera_lens_height_mm;
const wideOf = (r) => r.x_max_mm - r.x_min_mm;
const plateauLoop = fourCorners(rig.outline.plateau_corner, wideOf(plateau), wideOf(plateau));
const plateauTopLoop = fourCorners(rig.outline.plateau_top_corner, wideOf(plateauTop), wideOf(plateauTop));
// The slope is gentle at its foot and steep near the top. Its curve is not printed.
export const camBump = add(phone, between(plateauTopLoop, plateauLoop, [[0, -lift], [0.02, -lift * 0.9], [0.08, -lift * 0.65], [0.23, -lift * 0.3], [0.6, -lift * 0.06], [1, 0]]),
  mat(GLASS, 0.45, 0.2), ax((plateau.x_min_mm + plateau.x_max_mm) / 2), rear, az((plateau.y_min_mm + plateau.y_max_mm) / 2));
// Each lens is a metal ring with a glass inside. The parts of the glass are read off.
function lensTexture() {
  const c = document.createElement('canvas'); c.width = c.height = 256;
  const g = c.getContext('2d');
  [[1, '#d5dde6'], [0.91, '#0b0b12'], [0.6, '#12141f'], [0.41, '#2b3350'], [0.34, '#0d1020'], [0.16, '#3d4a78']].forEach(([r, colour]) => { g.fillStyle = colour; g.beginPath(); g.arc(128, 128, 128 * r, 0, 7); g.fill(); });
  return painted(c);
}
const lensMap = lensTexture(), cameraGlass = [];
export const lenses = spec.cameras.map((c) => {
  const r = c.diameter_mm / 2, inner = r * 0.88;
  const ring = [[inner, 0], [inner, lensHigh], [r - 0.55, lensHigh], [r - 0.4, lensHigh - 0.15], [r, 0]].map(([x, y]) => new THREE.Vector2(x, -y));
  cameraGlass.push(cylinder(phone, inner, 0.4, [mat(0x0b0b12), mat(0x0b0b12), mat(0xffffff, 0.12, 0.1, { map: lensMap })], ax(c.x_mm), rear - lensHigh + 0.2, az(c.y_mm), 48));
  return add(phone, new THREE.LatheGeometry(ring, 64), mat(ALUMINIUM, 0.3, 0.85, { side: THREE.DoubleSide }), ax(c.x_mm), rear, az(c.y_mm));
});
const [flash, rearMic] = [[spec.flash, 0xfff3cf], [spec.rear_mic, 0x0b0b12]].map(([c, colour]) =>
  cylinder(phone, c.diameter_mm / 2, 0.4, mat(colour), ax(c.x_mm), rear - lift - SKIN + 0.2, az(c.y_mm), 40));

// Bottom edge: Lightning opening, both port groups and screws, all level with it.
const dark = mat(0x08080c, 0.7), flush = PL / 2 - 0.2 + SKIN;
const lightningWide = spec.lightning_x_mm[1] - spec.lightning_x_mm[0];
export const lightningPort = add(phone, plate(roundRect(lightningWide, spec.lightning_height_mm, spec.lightning_height_mm / 2 - 0.01), 0.4), dark, ax((spec.lightning_x_mm[0] + spec.lightning_x_mm[1]) / 2), 0, flush);
lightningPort.rotation.x = Math.PI / 2;
export const ports = [];
[spec.bottom_ports_mic_x_mm, spec.bottom_ports_speaker_x_mm].forEach(([first, last, count]) => {
  for (let i = 0; i < count; i++) {
    const port = cylinder(phone, spec.bottom_port_diameter_mm / 2, 0.4, dark, ax(first + (last - first) * i / (count - 1)), 0, flush, 20);
    port.rotation.x = Math.PI / 2;
    ports.push(port);
  }
});
const star = new THREE.Shape(Array.from({ length: 10 }, (_, i) => { const r = i % 2 ? 0.2 : 0.5, a = i / 5 * Math.PI; return new THREE.Vector2(r * Math.sin(a), r * Math.cos(a)); }));
spec.bottom_screws_x_mm.forEach((x) => {
  cylinder(phone, spec.bottom_screw_diameter_mm / 2, 0.4, metal(0xb9c6d3), ax(x), 0, flush, 24).rotation.x = Math.PI / 2;
  add(phone, new THREE.ShapeGeometry(star), dark, ax(x), 0, PL / 2 + 2 * SKIN);
});

// MagSafe ring: internal, so it is an overlay that is off by default. Apple gives no size for the magnets, only the
// 57.5 mm keep-out circle around them, so the ring is a sketch inside that.
export const magsafe = add(phone, new THREE.RingGeometry(23, 27.5, 64), mat(0x55607a, 0.5, 0.4, { transparent: true, opacity: 0.55 }),
  0, rear - 0.1, 0);
magsafe.rotation.x = Math.PI / 2;
magsafe.visible = false;

// Taptic Engine: scaled from Apple's repair photo, ±2 mm. Drawn over the phone when shown.
const lra = spec.taptic_engine;
export const lraMat = mat(0x89b4fa, 0.3, 0.5, { emissive: 0x89b4fa, emissiveIntensity: 0.8, transparent: true, depthTest: false });
export const lraMesh = box(phone, lra.x_max_mm - lra.x_min_mm, PD * 0.5, lra.y_max_mm - lra.y_min_mm, lraMat,
  ax((lra.x_min_mm + lra.x_max_mm) / 2), 0, az((lra.y_min_mm + lra.y_max_mm) / 2));
lraMesh.visible = false;
lraMesh.renderOrder = 6;

registerComp(lraMesh, 'taptic');
[camBump, ...lenses, ...cameraGlass, flash].forEach((mesh) => registerComp(mesh, 'phone_cameras'));
// One hole in each row is a microphone. Apple does not name the other three holes in the row of four.
const micHoles = spec.bottom_mics_x_mm.map((x) => ports.reduce((a, b) => (Math.abs(b.position.x - ax(x)) < Math.abs(a.position.x - ax(x)) ? b : a)));
[rearMic, earpiece, ...micHoles].forEach((mesh) => registerComp(mesh, 'phone_mics'));
ports.slice(spec.bottom_ports_mic_x_mm[2]).forEach((mesh) => registerComp(mesh, 'phone_speaker'));   // the microphone among them keeps its own card
registerComp(lightningPort, 'phone_port');
registerComp(magsafe, 'magsafe');
Object.entries(edgeFeatures).forEach(([name, mesh]) => registerComp(mesh, name === 'sim_tray' ? 'sim_tray' : 'phone_buttons'));
registerComp(phone, 'phone');
addAnchor('taptic', lraMesh);

// The phone's own sizes, off by default. They are drawn over everything, and their figures always face the camera.
export const sizeLines = group(phoneAssembly);
sizeLines.userData.compId = 'phone_sizes';
const sizeColour = '#f9e2af', overAll = { depthTest: false, transparent: true, toneMapped: false };
function sizeText(text, x, y, z) {
  const c = document.createElement('canvas'); c.width = 320; c.height = 64;
  const g = c.getContext('2d');
  g.fillStyle = '#181825'; g.fillRect(0, 0, 320, 64);
  g.fillStyle = sizeColour; g.font = 'bold 42px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(text, 160, 34);
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: painted(c), ...overAll }));
  sprite.scale.set(30, 6, 1); sprite.position.set(x, y, z); sprite.renderOrder = 9;
  sizeLines.add(sprite);
}
const sideX = PW / 2 + 12, topZ = -PL / 2 - 12, TICK = 3;
[[[-PW / 2, 0, topZ], [PW / 2, 0, topZ], [0, 0, TICK], PW, [0, 0, topZ]], [[sideX, 0, -PL / 2], [sideX, 0, PL / 2], [TICK, 0, 0], PL, [sideX, 0, 0]],
  [[sideX, -PD / 2, PL / 2 + 8], [sideX, PD / 2, PL / 2 + 8], [TICK, 0, 0], PD, [sideX, 0, PL / 2 + 16]]].forEach(([from, to, tick, size, at]) => {
  const ends = [from, to].map((p) => new THREE.Vector3(...p)), step = new THREE.Vector3(...tick);
  const points = [...ends, ...ends.flatMap((p) => [p.clone().sub(step), p.clone().add(step)])];
  const line = new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color: sizeColour, ...overAll }));
  line.renderOrder = 8; sizeLines.add(line);
  sizeText(`${size.toFixed(2)} mm`, ...at);
});
sizeLines.visible = false;
addAnchor('phone', display);

// Phone end of the Lightning to 3.5 mm adapter: the tip in the port, the flat plug housing and the first sleeve.
const plugIn = rig.adapter, white = 0xe8e8ee;
export const adapterPlug = group(phone, 0, 0, PL / 2);
box(adapterPlug, plugIn.tip_width_mm, plugIn.tip_thick_mm, plugIn.tip_mm, metal(0xcdd6f4), 0, 0, -plugIn.tip_mm / 2);
export const adapterHousing = rounded(adapterPlug, plugIn.housing_width_mm, plugIn.housing_thick_mm, plugIn.housing_mm, 1.5, mat(white, 0.5), 0, 0, plugIn.housing_mm / 2);
cylinder(adapterPlug, plugIn.sleeve_diameter_mm / 2, plugIn.phone_sleeve_mm, mat(white, 0.7), 0, 0, plugIn.housing_mm + plugIn.phone_sleeve_mm / 2, 20).rotation.x = Math.PI / 2;
pin('phone.lightning', adapterPlug, 0, 0, plugIn.housing_mm + plugIn.phone_sleeve_mm);
registerComp(adapterPlug, 'lightning_adapter');

// --- Sensors: Placement A, on thin double-sided tape on the rear glass ---
export const sensorsGroup = group(phone);
const mountLayer = rig.mount_layer_mm;
const under = rear - mountLayer;   // the sensors' glass-side face
const tape = mat(0xf9e2af, 0.6);
const placement = rig.placement;

// The accelerometer board, chip away from the glass, built hole for hole from BREAKOUT in config.py. *onBoard* has the
// board's own axes, seen from the chip's side: x along its long side, y across it, z out of the chip, from its glass side up.
const board = rig.breakout, [boardLong, boardWide] = board.outline_mm, pcb = board.pcb_mm;
const memsRect = placement.mems;
export const memsGroup = group(sensorsGroup, ax((memsRect.x_min_mm + memsRect.x_max_mm) / 2), under, az((memsRect.y_min_mm + memsRect.y_max_mm) / 2));
export const onBoard = group(memsGroup);
// The placement's matrix turns the sensor's axes into the phone's: X right, Y towards the top edge, Z out of the screen. The
// board and its arrows are both turned by it, so they always show the axes that the data is read in.
const sensorAxis = (i) => { const [x, y, z] = placement.sensor_to_phone.map((row) => row[i]); return new THREE.Vector3(x, z, -y); };
onBoard.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(sensorAxis(0), sensorAxis(1), sensorAxis(2)));
const bx = (x) => x - boardLong / 2, by = (y) => y - boardWide / 2;
const round = (shape, x, y, r) => shape.holes.push(new THREE.Path().absarc(x, y, r, 0, Math.PI * 2, true));
const extrude = (shape, depth) => new THREE.ExtrudeGeometry(shape, { depth, bevelEnabled: false, curveSegments: 24 });
const outlineShape = new THREE.Shape(roundRect(boardLong, boardWide, board.corner_radius_mm).map(([x, y]) => new THREE.Vector2(x, y)));
const drills = [...board.holes_mm.map(([x, y]) => [x, y, board.hole_ring_mm, board.hole_diameter_mm]), ...board.pads.map((p) => [p.x_mm, p.y_mm, board.pad_diameter_mm, board.pad_drill_mm])];
drills.forEach(([x, y, wide]) => round(outlineShape, bx(x), by(y), wide / 2));
export const memsBoard = add(onBoard, extrude(outlineShape, pcb), mat(0x1b2547, 0.45, 0.1));
// Each hole is a metal sleeve through the board.
const gold = metal(0xd4af37), solder = metal(0xc0c5ce);
drills.forEach(([x, y, wide, drill]) => {
  const ring = new THREE.Shape().absarc(0, 0, wide / 2, 0, Math.PI * 2);
  round(ring, 0, 0, drill / 2);
  add(onBoard, extrude(ring, pcb + 0.04), gold, bx(x), by(y), -0.02);
});
export const memsPads = board.pads.map((p) => {
  const inner = p.y_mm < boardWide / 2 ? -1 : 1;
  label(onBoard, p.name, 2.3, 1.1, bx(p.x_mm), by(p.y_mm) + inner * 1.68, pcb + 0.03).rotation.x = 0;
  if (!p.wire) return null;
  // The wire goes in from the chip's side, and the joint stays flush on the side of the glass.
  const joint = add(onBoard, new THREE.SphereGeometry(board.pad_diameter_mm / 2 - 0.05, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), solder, bx(p.x_mm), by(p.y_mm), pcb + 0.02);
  joint.rotation.x = Math.PI / 2;
  cylinder(onBoard, board.pad_drill_mm / 2, pcb, solder, bx(p.x_mm), by(p.y_mm), pcb / 2, 16).rotation.x = Math.PI / 2;
  return pin(p.wire, onBoard, bx(p.x_mm), by(p.y_mm), pcb + 0.6);
}).filter(Boolean);
// The chip and the other parts, each as large and as high as it is.
const PACKAGE = { chip: 0x181825, regulator: 0x1e1e26, shifter: 0x1e1e26, diode: 0x23232c, resistors: 0x101018, capacitor: 0xa8895f, light: 0xa6e3a1, socket: 0x2b2d3a };
board.items.forEach(({ kind, x_mm: x, y_mm: y, size_mm: [w, h, high] }) => {
  box(onBoard, w, h, high, mat(PACKAGE[kind], 0.45), bx(x), by(y), pcb + high / 2);
  if (kind === 'chip') cylinder(onBoard, 0.25, 0.02, mat(0xbac2de), bx(x) + w / 2 - 0.6, by(y) + h / 2 - 0.6, pcb + high + 0.01, 12).rotation.x = Math.PI / 2;   // the dot of pin 1
  // Legs along the two longer sides, or metal ends.
  const legs = { regulator: [w * 0.8, 0.65, 'y'], shifter: [0.4, h * 0.8, 'x'] }[kind];
  if (legs) [-1, 1].forEach((side) => box(onBoard, legs[0], legs[1], 0.2, solder, bx(x) + (legs[2] === 'x' ? side * (w / 2 + 0.2) : 0), by(y) + (legs[2] === 'y' ? side * (h / 2 + 0.3) : 0), pcb + 0.12));
  if (kind === 'capacitor') [-1, 1].forEach((side) => box(onBoard, w > h ? 0.4 : w + 0.04, w > h ? h + 0.04 : 0.4, high + 0.04, solder, bx(x) + (w > h ? side * (w / 2 - 0.2) : 0), by(y) + (w > h ? 0 : side * (h / 2 - 0.2)), pcb + high / 2));
  if (kind === 'socket') {   // its mouth faces the short edge
    const out = Math.sign(bx(x));
    box(onBoard, 0.06, h - 1.4, high - 1, mat(0x050508, 0.9), bx(x) + out * (w / 2 + 0.01), by(y), pcb + high / 2);
    [-1.5, -0.5, 0.5, 1.5].forEach((dy) => box(onBoard, 0.9, 0.3, 0.2, solder, bx(x) - out * (w / 2 + 0.4), by(y) + dy, pcb + 0.12));
  }
});
label(onBoard, board.items.find((item) => item.kind === 'chip').name, 6, 1.2, bx(12), by(13.4), pcb + 0.03).rotation.x = 0;
// The little arrows printed on the board: compare them with these on the real one.
const ink = new THREE.MeshBasicMaterial({ color: 0xe6e9ef }), [printX, printY] = board.arrows_at_mm.map((v, i) => (i ? by(v) : bx(v)));
[['X', board.x_arrow, [0, -1.34], [-1.1, -1.9]], ['Y', board.y_arrow, [-1.45, 0.2], [-1.8, -1.1]]].forEach(([name, [dx, dy], [x, y], [tx, ty]]) => {
  const flat = new THREE.Shape([[-0.12, -0.1], [0.7, -0.1], [0.7, -0.4], [1.1, 0], [0.7, 0.4], [0.7, 0.1], [-0.12, 0.1]].map(([a, b]) => new THREE.Vector2(a * dx - b * dy, a * dy + b * dx)));
  add(onBoard, new THREE.ShapeGeometry(flat), ink, printX + x, printY + y, pcb + 0.03);
  label(onBoard, name, 1, 1, printX + tx, printY + ty, pcb + 0.03).rotation.x = 0;
});
add(onBoard, new THREE.RingGeometry(0.5, 0.75, 24), ink, printX, printY, pcb + 0.03);
label(onBoard, 'Z', 1, 1, printX + 0.7, printY + 1.1, pcb + 0.03).rotation.x = 0;
registerComp(box(memsGroup, boardWide, mountLayer, boardLong, tape, 0, mountLayer / 2, 0), 'mount_tape');
// The sensor's axes, large: X, Y and Z of the chip, from its own place on the board.
export const sensorAxes = group(onBoard, bx(board.items[0].x_mm), by(board.items[0].y_mm), board.height_mm + 0.4);
[['X', [1, 0, 0], '#f38ba8'], ['Y', [0, 1, 0], '#a6e3a1'], ['Z', [0, 0, 1], '#89b4fa']].forEach(([name, dir, colour]) => {
  const way = new THREE.Vector3(...dir), c = document.createElement('canvas'); c.width = c.height = 64;
  sensorAxes.add(new THREE.ArrowHelper(way, new THREE.Vector3(), 12, colour, 3, 2));
  const g = c.getContext('2d');
  g.font = 'bold 52px monospace'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillStyle = colour; g.fillText(name, 32, 34);
  const sign = new THREE.Sprite(new THREE.SpriteMaterial({ map: painted(c), toneMapped: false }));
  sign.scale.setScalar(3.4); sign.position.copy(way).multiplyScalar(14); sensorAxes.add(sign);
});
registerComp(memsGroup, 'mems');
addAnchor('mems', memsBoard);
// Every solid piece of the board, for the clearance check.
export const memsSolids = onBoard.children.filter((o) => o.isMesh && !o.material.map);

// Piezo disc from PIEZO_DISCS: the brass plate, taped by its flat side, the ceramic on it and the silver on that. Two flat
// solder joints hold its leads, one on the silver and one on the bare rim of the plate.
const disc = rig.piezo_discs[0], [plateWide, plateThick] = disc.plate_mm, discTotal = disc.total_mm;
export const piezoGroup = group(sensorsGroup, ax(placement.piezo.x_mm), under, az(placement.piezo.y_mm));
export const brassDisc = cylinder(piezoGroup, plateWide / 2, plateThick, metal(0xd4af37), 0, -plateThick / 2, 0, 64);
export const ceramicDisc = cylinder(piezoGroup, disc.ceramic_mm / 2, discTotal - plateThick - 0.02, mat(0xe9e2cf, 0.6), 0, -(plateThick + discTotal - 0.02) / 2, 0, 64);
export const electrodeDisc = cylinder(piezoGroup, disc.electrode_mm / 2, 0.02, mat(0xd6dae0, 0.4, 0.35), 0, -discTotal + 0.01, 0, 64);
registerComp(cylinder(piezoGroup, plateWide / 2, mountLayer, tape, 0, mountLayer / 2, 0, 64), 'mount_tape');
[['ceramic', -6, -discTotal, 0], ['brass', -11.8, -plateThick, 3]].forEach(([name, x, y, z]) => {
  const joint = add(piezoGroup, new THREE.SphereGeometry(1.1, 16, 8, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), solder, x, y, z);
  joint.scale.y = 0.75;
  pin(`piezo.${name}`, piezoGroup, x, y - 0.6, z);
});
registerComp(piezoGroup, 'piezo');
addAnchor('piezo', brassDisc);

// Apple's keep-out zones, cut to the phone's outline. Off by default. The colours are those of the legend in index.html.
export const keepOutGroup = group(phone);
const NO_METAL = 0xf38ba8, NO_MAGNETS = 0xcba6f7, KEEP_OPEN = 0xf9e2af;
const circle = (s, r = s.diameter_mm / 2) => Array.from({ length: 96 }, (_, i) => {
  const a = i / 96 * 2 * Math.PI;
  return [ax(s.x_mm) + r * Math.cos(a), az(s.y_mm) + r * Math.sin(a)];
});
// A rectangle as a loop around its own place on the rear, with rounded corners where Apple draws them.
function rectangle(s, r = 0) {
  const cx = ax((s.x_min_mm + s.x_max_mm) / 2), cz = az((s.y_min_mm + s.y_max_mm) / 2), w = s.x_max_mm - s.x_min_mm, l = s.y_max_mm - s.y_min_mm;
  const loop = r ? roundRect(w, l, r) : [[w / 2, -l / 2], [w / 2, l / 2], [-w / 2, l / 2], [-w / 2, -l / 2]];
  return loop.map(([x, z]) => [x + cx, z + cz]);
}
const patchRadius = (name) => (name.startsWith('patch_') ? rig.patch_radii_mm[name.slice(-1) - 1] : 0);
const zoneLoop = ({ name, shape }) => clipTo('diameter_mm' in shape ? circle(shape) : rectangle(shape, patchRadius(name)), phoneLoop);
const flat = (loop) => loop.map(([x, z]) => new THREE.Vector2(x, z));
function overlay(geometry, colour, name, opacity = 0.3) {
  const mesh = add(keepOutGroup, geometry, new THREE.MeshBasicMaterial({ color: colour, transparent: true, opacity, side: THREE.DoubleSide, depthWrite: false, depthTest: false }));
  mesh.name = name;
  mesh.renderOrder = 5;   // seen through the phone, whichever way up it is
  return mesh;
}
function overlayFace(loop, y, colour, name, hole) {
  const shape = new THREE.Shape(flat(loop));
  if (hole) shape.holes.push(new THREE.Path(flat(hole)));
  const mesh = overlay(new THREE.ShapeGeometry(shape), colour, name);
  mesh.rotation.x = Math.PI / 2;
  mesh.position.y = y;
}
// A band between two loops at two heights: a side wall when they are equal, a cone when they are not.
function overlayBand(rings, colour, name, closed = true, opacity = 0.22) {
  const position = [], index = [], n = rings[0].loop.length;
  rings.forEach(({ loop, y }) => loop.forEach(([x, z]) => position.push(x, y, z)));
  for (let r = 0; r < rings.length - 1; r++) for (let i = 0; i < (closed ? n : n - 1); i++) {
    const a = r * n + i, b = r * n + (i + 1) % n;
    index.push(a, b, a + n, b, b + n, a + n);
  }
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(position, 3)).setIndex(index);
  overlay(geometry, colour, name, opacity);
}
// The zone around MagSafe spans the full width between two heights, and ends in an arc below them.
const [surroundTop, arcFrom] = rig.magsafe_surround_y_mm;
const surround = ({ shape }) => clipTo([[ax(0), az(surroundTop)], ...circle(shape).filter(([, z]) => z > az(arcFrom)), [ax(spec.width_mm), az(surroundTop)]], phoneLoop);
const onEdge = (() => {   // is the middle of this piece of a zone's outline on the phone's own outline?
  const segments = phoneLoop.map((p, i) => [p, phoneLoop[(i + 1) % phoneLoop.length]]);
  return ([ax0, az0], [bx, bz]) => {
    const x = (ax0 + bx) / 2, z = (az0 + bz) / 2;
    return segments.some(([[x0, z0], [x1, z1]]) => {
      const dx = x1 - x0, dz = z1 - z0, t = THREE.MathUtils.clamp(((x - x0) * dx + (z - z0) * dz) / (dx * dx + dz * dz || 1), 0, 1);
      return Math.hypot(x - x0 - t * dx, z - z0 - t * dz) < 0.01;
    });
  };
})();
rig.keep_outs.forEach((zone, i) => {
  const colour = zone.forbids.includes('metal') ? NO_METAL : NO_MAGNETS, around = zone.name === 'magsafe_surround';
  const loop = around ? surround(zone) : zoneLoop(zone);
  // The surround is a ring outside the inner circle.
  overlayFace(loop, rear - 0.25 - 0.01 * i, colour, zone.name, around && zoneLoop(rig.keep_outs.find((z) => z.name === 'magsafe_inner')));
  if (!rig.full_depth_zones.includes(zone.name)) return;
  // These reach through the whole phone, so its side wall is coloured there as well.
  const strips = [];
  loop.forEach((p, k) => {
    const q = loop[(k + 1) % loop.length];
    if (!onEdge(p, q)) return;
    if (strips.at(-1)?.at(-1) === p) strips.at(-1).push(q); else strips.push([p, q]);
  });
  strips.forEach((strip) => overlayBand([{ loop: strip, y: rear }, { loop: strip, y: PD / 2 }], colour, `${zone.name}_wall`, false));
});
const [wallFrom, wallTo] = rig.side_wall_keepout_y_mm;
const sideWall = overlay(new THREE.PlaneGeometry(wallTo - wallFrom, rig.side_wall_keepout_width_mm), NO_METAL, 'side_wall', 0.5);
sideWall.rotation.y = Math.PI / 2;
sideWall.position.set(ax(0) + 0.25, 0, az((wallFrom + wallTo) / 2));

// What must stay open: cones in front of the cameras and sensors, and the space around the Lightning plug.
// Apple gives no length for the rear cones, so they are cut off a short way out.
const optics = rig.optical_keep_outs, depthY = (fromFront) => PD / 2 - fromFront;
const spread = (angle, distance) => distance * Math.tan(THREE.MathUtils.degToRad(angle / 2));
spec.cameras.forEach((c, i) => {
  const { angle_deg: angle, base_depth_mm: start, base_mm: base } = optics[`rear_camera_${i + 1}`];
  overlayBand([{ loop: circle(c, base / 2), y: depthY(start) }, { loop: circle(c, base / 2 + spread(angle, rig.cone_cut_mm - start)), y: depthY(rig.cone_cut_mm) }], KEEP_OPEN, `cone_camera_${i + 1}`);
});
const { flash_inner: inner, flash_outer: outer } = optics, knee = inner.base_mm / 2 + spread(inner.angle_deg, inner.reach_mm);
overlayBand([[inner.base_mm / 2, inner.base_depth_mm], [knee, outer.base_depth_mm], [knee + spread(outer.angle_deg, rig.cone_cut_mm - outer.base_depth_mm), rig.cone_cut_mm]]
  .map(([r, depth]) => ({ loop: circle(spec.flash, r), y: depthY(depth) })), KEEP_OPEN, 'cone_flash');
rig.patch_radii_mm.forEach((r, i) => {
  const name = `patch_${i + 1}`, loop = rectangle(rig.keep_outs.find((z) => z.name === name).shape, r);
  overlayBand([{ loop, y: rear }, { loop: inset(loop, -spread(optics[name].angle_deg, rig.cone_cut_mm - PD)), y: depthY(rig.cone_cut_mm) }], NO_METAL, `cone_${name}`, true, 0.12);
});
// On the front, x is measured from the volume-button side.
const onFront = (s) => ({ ...s, x_min_mm: PW - s.x_max_mm, x_max_mm: PW - s.x_min_mm });
const { front_camera: faceZone, ambient_light: lightZone, receiver: earZone } = rig.front_keep_outs;
const faceLoop = rectangle(onFront(faceZone), (faceZone.y_max_mm - faceZone.y_min_mm) / 2 - 0.01), lightLoop = rectangle(onFront(lightZone)), earLoop = rectangle(onFront(earZone));
const front = PD / 2 + 0.1;
overlayFace(faceLoop, front, KEEP_OPEN, 'front_camera');
overlayFace(lightLoop, front, KEEP_OPEN, 'ambient_light');
overlayFace(earLoop, front, KEEP_OPEN, 'receiver');
overlayBand([{ loop: faceLoop, y: front }, { loop: inset(faceLoop, -spread(optics.front_camera.angle_deg, optics.front_camera.reach_mm)), y: PD / 2 + optics.front_camera.reach_mm }], KEEP_OPEN, 'cone_front_camera');
// Apple hatches the light sensor's zone where its cone ends, so the cone narrows towards the glass.
const lightReach = optics.ambient_light.reach_mm, lightIn = spread(optics.ambient_light.angle_deg, lightReach);
const lightBase = { x_min_mm: lightZone.x_min_mm + lightIn, x_max_mm: lightZone.x_max_mm - lightIn, y_min_mm: lightZone.y_min_mm + lightIn, y_max_mm: lightZone.y_max_mm - lightIn };
overlayBand([{ loop: rectangle(onFront(lightBase)), y: front }, { loop: lightLoop, y: PD / 2 + lightReach }], KEEP_OPEN, 'cone_ambient_light');
overlayBand([{ loop: earLoop, y: front }, { loop: earLoop, y: PD / 2 + 4 }], KEEP_OPEN, 'cone_receiver');
const [plugWide, plugHigh, plugOut] = spec.lightning_keepout_mm;
const plugSpace = overlay(plate(roundRect(plugWide, plugHigh, spec.lightning_keepout_radius_mm), plugOut), KEEP_OPEN, 'plug_space', 0.2);
plugSpace.rotation.x = Math.PI / 2;
plugSpace.position.set(lightningPort.position.x, 0, PL / 2 + plugOut / 2);
registerComp(keepOutGroup, 'keep_outs');
keepOutGroup.visible = false;
