// Plates with the phone's real outline: Apple's corner profile, insets of it, and the display cut-out.
import * as THREE from 'three';
import { rig } from './data.js';
import { PL, PW } from './units.js';

// A loop is a closed run of [x, z] points in mm, turning from +X towards +Z.
// The smooth corner through Apple's seven points comes from Python, which draws the diagrams with it too.
export const cornerProfile = rig.outline.corner;
// Lay one corner's points, given as distances in from the edges, into all four corners.
export function fourCorners(points, width, length) {
  const at = (sx, sz, list) => list.map(([x, z]) => [sx * (width / 2 - x), sz * (length / 2 - z)]);
  const back = [...points].reverse();
  return [...at(1, 1, points), ...at(-1, 1, back), ...at(-1, -1, points), ...at(1, -1, back)];
}
export const phoneLoop = fourCorners(cornerProfile, PW, PL);
export const roundRect = (width, length, r) =>
  fourCorners(Array.from({ length: 13 }, (_, i) => { const a = i / 12 * Math.PI / 2; return [r - r * Math.cos(a), r - r * Math.sin(a)]; }), width, length);

function normals(loop) {
  return loop.map((_, i) => {
    const [ax, az] = loop.at(i - 1), [bx, bz] = loop[(i + 1) % loop.length];
    const length = Math.hypot(bx - ax, bz - az);
    return [(bz - az) / length, -(bx - ax) / length];
  });
}
export function inset(loop, by) {
  const n = normals(loop);
  return loop.map(([x, z], i) => [x - n[i][0] * by, z - n[i][1] * by]);
}

// The part of the convex loop *zone* that lies inside the convex loop *inside*; both turn from +X towards +Z.
export function clipTo(zone, inside) {
  let out = zone;
  inside.forEach((a, i) => {
    const b = inside[(i + 1) % inside.length];
    const side = ([x, z]) => (b[0] - a[0]) * (z - a[1]) - (b[1] - a[1]) * (x - a[0]);
    const from = out;
    out = [];
    from.forEach((p, k) => {
      const q = from[(k + 1) % from.length], sp = side(p), sq = side(q);
      if (sp >= 0) out.push(p);
      if ((sp > 0 && sq < 0) || (sp < 0 && sq > 0)) { const t = sp / (sp - sq); out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]); }
    });
  });
  return out;
}

// Cut Apple's camera housing out of the top (−Z) edge of a display loop.
export function withCutout(loop) {
  const [w, h] = rig.phone.display_cutout_mm, [outer, inner] = rig.phone.display_cutout_radii_mm;
  const top = Math.min(...loop.map(([, z]) => z)), left = [];
  for (let i = 0; i <= 6; i++) { const a = i / 6 * Math.PI / 2; left.push([-w / 2 - outer + outer * Math.sin(a), top + outer - outer * Math.cos(a)]); }
  for (let i = 0; i <= 10; i++) { const a = i / 10 * Math.PI / 2; left.push([-w / 2 + inner - inner * Math.cos(a), top + h - inner + inner * Math.sin(a)]); }
  const cut = [...left, ...left.map(([x, z]) => [-x, z]).reverse()];
  const after = loop.length - loop.length / 4;   // the top edge runs from the third corner to the fourth
  return [...loop.slice(0, after), ...cut, ...loop.slice(after)];
}

// Skin a closed solid over *levels*, from the lowest to the highest: each is {loop, y}, all with as many points.
function skin(levels) {
  const count = levels[0].loop.length, position = [], uv = [], index = [], xs = levels[0].loop.map((p) => p[0]), zs = levels[0].loop.map((p) => p[1]);
  const x0 = Math.min(...xs), z0 = Math.min(...zs), w = Math.max(...xs) - x0, l = Math.max(...zs) - z0;
  const ring = ({ loop, y }) => loop.forEach(([x, z]) => { position.push(x, y, z); uv.push((x - x0) / w, 1 - (z - z0) / l); });
  levels.forEach(ring);
  for (let r = 0; r < levels.length - 1; r++) for (let i = 0; i < count; i++) {
    const a = r * count + i, b = r * count + (i + 1) % count;
    index.push(a, a + count, b, b, a + count, b + count);
  }
  // The flat ends have points of their own, so the shading keeps a crisp edge there.
  [levels[0], levels.at(-1)].forEach((level, top) => {
    const first = position.length / 3;
    ring(level);
    THREE.ShapeUtils.triangulateShape(level.loop.map(([x, z]) => new THREE.Vector2(x, z)), []).forEach(([a, b, c]) => index.push(...(top ? [a, c, b] : [a, b, c]).map((v) => first + v)));
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}
// A plate from y = 0 up to *thickness*, with a countersunk hole in the middle: *wide* across the bottom, *narrow* from *depth* up.
export function countersunk(loop, thickness, wide, narrow, depth) {
  const ring = (r) => Array.from({ length: 28 }, (_, i) => { const a = -i / 28 * 2 * Math.PI; return [r * Math.cos(a), r * Math.sin(a)]; });
  const position = [], at = ([x, z], y) => [x, y, z], push = (...corners) => corners.forEach((p) => position.push(...p));
  const wallBetween = (a, ya, b, yb) => a.forEach((_, i) => { const j = (i + 1) % a.length; push(at(a[i], ya), at(b[i], yb), at(a[j], ya)); push(at(a[j], ya), at(b[i], yb), at(b[j], yb)); });
  wallBetween(loop, 0, loop, thickness);
  wallBetween(ring(wide), 0, ring(narrow), depth); wallBetween(ring(narrow), depth, ring(narrow), thickness);
  [[wide, 0], [narrow, thickness]].forEach(([r, y]) => {
    const hole = ring(r), all = [...loop, ...hole], flat = (points) => points.map(([x, z]) => new THREE.Vector2(x, z));
    THREE.ShapeUtils.triangulateShape(flat(loop), [flat(hole)]).forEach(([a, b, c]) => { const [p, q, s] = [a, b, c].map((i) => at(all[i], y)); if (y > 0) push(p, s, q); else push(p, q, s); });
  });
  const geometry = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  geometry.computeVertexNormals();
  return geometry;
}
// A solid whose side follows *profile*: [distance in from the loop, height], from the lowest point to the highest.
export const profiled = (loop, profile) => skin(profile.map(([by, y]) => ({ loop: inset(loop, by), y })));
// A solid that runs from one loop to another: *steps* are [share of the way across, height].
export const between = (from, to, steps) => skin(steps.map(([t, y]) => ({ loop: from.map(([x, z], i) => [x + (to[i][0] - x) * t, z + (to[i][1] - z) * t]), y })));

// A plate *thickness* high, centred on y = 0, whose top and bottom edges are rounded by *round*.
export function plate(loop, thickness, round = 0) {
  const n = normals(loop), count = loop.length, position = [], normal = [], uv = [], index = [];
  const xs = loop.map((p) => p[0]), zs = loop.map((p) => p[1]);
  const x0 = Math.min(...xs), z0 = Math.min(...zs), w = Math.max(...xs) - x0, l = Math.max(...zs) - z0;
  const vertex = (i, by, y, nr, ny) => {
    const x = loop[i][0] - n[i][0] * by, z = loop[i][1] - n[i][1] * by;
    position.push(x, y, z); normal.push(n[i][0] * nr, ny, n[i][1] * nr); uv.push((x - x0) / w, 1 - (z - z0) / l);
  };
  const steps = round > 0 ? 5 : 0, rings = [];   // [inset, y, outward part of the normal, upward part]
  for (const side of [-1, 1]) for (let k = 0; k <= steps; k++) {
    const a = steps ? (side < 0 ? 1 - k / steps : k / steps) * Math.PI / 2 : 0;
    rings.push([round * (1 - Math.cos(a)), side * (thickness / 2 - round + round * Math.sin(a)), Math.cos(a), side * Math.sin(a)]);
  }
  rings.forEach((ring) => { for (let i = 0; i < count; i++) vertex(i, ...ring); });
  for (let r = 0; r < rings.length - 1; r++) for (let i = 0; i < count; i++) {
    const a = r * count + i, b = r * count + (i + 1) % count;
    index.push(a, a + count, b, b, a + count, b + count);
  }
  const faces = THREE.ShapeUtils.triangulateShape(loop.map(([x, z]) => new THREE.Vector2(x, z)), []);
  [-1, 1].forEach((side) => {
    const first = position.length / 3;
    for (let i = 0; i < count; i++) vertex(i, round, side * thickness / 2, 0, side);
    faces.forEach(([a, b, c]) => index.push(...(side < 0 ? [a, b, c] : [a, c, b]).map((v) => first + v)));
  });
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(position, 3));
  geometry.setAttribute('normal', new THREE.Float32BufferAttribute(normal, 3));
  geometry.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geometry.setIndex(index);
  return geometry;
}
