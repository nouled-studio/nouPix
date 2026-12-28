// nouPix · js/shapes.js
// Ready-made shapes for the 3D view, as LED installations build them: a cube, a pyramid, frames or arches one behind
// the other, rings, columns, a dome… (+ Add 3D). Each has a few numbers (set: how wide, high and deep it is, how many
// strips, pixels on each) and gives its strips in space (strips: a name, the points it runs through, whether it goes
// round), every continuous one a fixture. Each keeps a 2D drawing too, the shape sketched on the canvas. Uses util,
// model, geometry and space.

const TURN = 2 * Math.PI;
// n points round a circle as wide as w at height y, the first at angle a0 from the front, going round to the right
const roundPts = (w, y, n, a0 = 0) => Array.from({ length: n }, (_, i) => { const a = a0 + i / n * TURN; return [w / 2 * Math.sin(a), y, w / 2 * Math.cos(a)]; });
// The corners of a floor with n sides, each as long as w, one side facing the front
const cornersOf = (w, y, n) => roundPts(w / Math.sin(Math.PI / n), y, n, Math.PI / n);
// n places evenly from a to b (one alone in the middle)
const evenly = (a, b, n) => Array.from({ length: n }, (_, i) => (n === 1 ? (a + b) / 2 : a + (b - a) * i / (n - 1)));
const sidesOf = (P, name) => P.map((p, i) => ({ name: `${name} ${i + 1}`, p: [p, P[(i + 1) % P.length]] }));

// set: what it starts with; rows: what the window asks, [label, [key, letter, least, most]…]; strips(set): its strips,
// standing on 0. The last row is always the pixels
const SIZE_W = ['w', 'W', 10, 1e5], SIZE_H = ['h', 'H', 10, 1e5], SIZE_D = ['d', 'D', 0, 1e5], PIXELS_EACH = ['Pixels each', ['px', '', 1, 5000]];
const SHAPES3 = [
  { id: 'cube', name: 'Cube', set: { w: 400, h: 400, d: 400, px: 48 }, rows: [['Size', SIZE_W, SIZE_H, SIZE_D], PIXELS_EACH],
    // its twelve edges, with the names a rigger would use
    strips: ({ w, h, d }) => {
      const out = [], S = [w / 2, h, d / 2], at = c => [c[0] * S[0], (c[1] + 1) / 2 * S[1], c[2] * S[2]];
      for (let q = 0; q < 3; q++) for (const s of [-1, 1]) for (const t of [-1, 1]) {
        const o = [0, 1, 2].filter(k => k !== q), a = [0, 0, 0], b = [0, 0, 0];
        a[q] = -1; b[q] = 1; a[o[0]] = b[o[0]] = s; a[o[1]] = b[o[1]] = t;
        const name = q === 0 ? `${s > 0 ? 'Top' : 'Bottom'} ${t > 0 ? 'front' : 'back'}` : q === 1 ? `${t > 0 ? 'Front' : 'Back'} ${s > 0 ? 'right' : 'left'} post` : `${t > 0 ? 'Top' : 'Bottom'} ${s > 0 ? 'right' : 'left'}`;
        out.push({ name, p: [at(a), at(b)] });
      }
      return out;
    } },
  { id: 'pyramid', name: 'Pyramid', set: { w: 400, h: 300, n: 4, px: 48 }, rows: [['Size', SIZE_W, SIZE_H], ['Sides', ['n', '', 3, 24]], PIXELS_EACH],
    strips: ({ w, h, n }) => { const B = cornersOf(w, 0, n); return [...sidesOf(B, 'Base'), ...B.map((p, i) => ({ name: `Edge ${i + 1}`, p: [p, [0, h, 0]] }))]; } },
  { id: 'diamond', name: 'Diamond', set: { w: 300, h: 500, n: 4, px: 40 }, rows: [['Size', SIZE_W, SIZE_H], ['Sides', ['n', '', 3, 24]], PIXELS_EACH],
    strips: ({ w, h, n }) => { const B = cornersOf(w, h / 2, n); return [...B.map((p, i) => ({ name: `Bottom ${i + 1}`, p: [[0, 0, 0], p] })), ...sidesOf(B, 'Middle'), ...B.map((p, i) => ({ name: `Top ${i + 1}`, p: [p, [0, h, 0]] }))]; } },
  { id: 'frames', name: 'Frames', set: { w: 400, h: 300, d: 600, n: 6, px: 120 }, rows: [['Size', SIZE_W, SIZE_H, SIZE_D], ['Frames', ['n', '', 1, 200]], PIXELS_EACH],
    strips: ({ w, h, d, n }) => evenly(d / 2, -d / 2, n).map((z, i) => ({ name: `Frame ${i + 1}`, closed: true, p: [[-w / 2, 0, z], [-w / 2, h, z], [w / 2, h, z], [w / 2, 0, z]] })) },
  { id: 'arches', name: 'Arches', set: { w: 400, h: 350, d: 600, n: 6, px: 100 }, rows: [['Size', SIZE_W, SIZE_H, SIZE_D], ['Arches', ['n', '', 1, 200]], PIXELS_EACH],
    // half a circle on two legs, or, lower than it is wide, half an ellipse from the floor
    strips: ({ w, h, d, n }) => evenly(d / 2, -d / 2, n).map((z, i) => {
      const r = w / 2, leg = Math.max(0, h - r), top = Array.from({ length: 25 }, (_, k) => [-r * Math.cos(k / 24 * Math.PI), leg + (h - leg) * Math.sin(k / 24 * Math.PI), z]);
      return { name: `Arch ${i + 1}`, p: leg ? [[-r, 0, z], ...top, [r, 0, z]] : top };
    }) },
  { id: 'rings', name: 'Rings', set: { w: 400, h: 300, n: 5, px: 120 }, rows: [['Size', SIZE_W, ['h', 'H', 0, 1e5]], ['Rings', ['n', '', 1, 200]], PIXELS_EACH],
    strips: ({ w, h, n }) => evenly(0, h, n).map((y, i) => ({ name: `Ring ${i + 1}`, closed: true, p: roundPts(w, y, 48) })) },
  { id: 'column', name: 'Column', set: { w: 300, h: 450, n: 12, px: 50 }, rows: [['Size', SIZE_W, SIZE_H], ['Strips', ['n', '', 1, 400]], PIXELS_EACH],
    strips: ({ w, h, n }) => roundPts(w, 0, n).map((p, i) => ({ name: `Strip ${i + 1}`, p: [p, [p[0], h, p[2]]] })) },
  { id: 'cone', name: 'Cone', set: { w: 350, h: 500, n: 12, px: 50 }, rows: [['Size', SIZE_W, SIZE_H], ['Strips', ['n', '', 1, 400]], PIXELS_EACH],
    strips: ({ w, h, n }) => roundPts(w, 0, n).map((p, i) => ({ name: `Strip ${i + 1}`, p: [p, [0, h, 0]] })) },
  { id: 'spiral', name: 'Spiral', set: { w: 300, h: 450, t: 300, n: 5, px: 500 }, rows: [['Size', SIZE_W, SIZE_H], ['Top width', ['t', '', 0, 1e5]], ['Turns', ['n', '', 1, 60]], ['Pixels', ['px', '', 1, 20000]]],
    strips: ({ w, h, t, n }) => { const m = 36 * n; return [{ name: 'Spiral', p: Array.from({ length: m + 1 }, (_, i) => { const k = i / m, a = k * n * TURN, r = (w + (t - w) * k) / 2; return [r * Math.sin(a), h * k, r * Math.cos(a)]; }) }]; } },
  { id: 'sphere', name: 'Sphere', set: { w: 400, n: 12, px: 60 }, rows: [['Size', SIZE_W], ['Strips', ['n', '', 1, 400]], PIXELS_EACH],
    // from its top to its bottom, as lines on a globe
    strips: ({ w, n }) => roundPts(2, 0, n).map(([x, , z], i) => ({ name: `Strip ${i + 1}`, p: Array.from({ length: 25 }, (_, k) => { const a = k / 24 * Math.PI, r = w / 2 * Math.sin(a); return [r * x, w / 2 * (1 + Math.cos(a)), r * z]; }) })) },
  { id: 'dome', name: 'Dome', set: { w: 500, n: 2, px: 20 }, rows: [['Size', SIZE_W], ['Detail', ['n', '', 1, 4]], PIXELS_EACH],
    strips: ({ w, n }) => domeStruts(n).map((p, i) => ({ name: `Strut ${i + 1}`, p: p.map(q => q.map(v => v * w / 2)) })) },
  { id: 'tubes', name: 'Hanging tubes', set: { w: 500, h: 300, d: 500, n: 6, m: 6, px: 30 }, rows: [['Size', SIZE_W, SIZE_H, SIZE_D], ['Tubes', ['n', 'X', 1, 100], ['m', 'Z', 1, 100]], PIXELS_EACH],
    // from the ceiling down, row by row, there and back
    strips: ({ w, h, d, n, m }) => evenly(d / 2, -d / 2, m).flatMap((z, j) => { const X = evenly(-w / 2, w / 2, n); return (j % 2 ? X.reverse() : X).map(x => [x, z]); }).map(([x, z], i) => ({ name: `Tube ${i + 1}`, p: [[x, h, z], [x, 0, z]] })) },
];
const shapeOf = id => SHAPES3.find(s => s.id === id) || SHAPES3[0];

// The struts of a geodesic dome half a ball high (a little more with an odd detail), its radius 1: an icosahedron with a corner at the top, each face
// split into detail² triangles pushed out onto the ball, down to the floor
function domeStruts(detail) {
  const up = Math.atan(0.5), V = [[0, 1, 0]], F = [];
  for (const [lat, a0] of [[up, 0], [-up, 0.5]]) for (let i = 0; i < 5; i++) { const a = (i + a0) / 5 * TURN; V.push([Math.cos(lat) * Math.sin(a), Math.sin(lat), Math.cos(lat) * Math.cos(a)]); }
  V.push([0, -1, 0]);
  for (let i = 0; i < 5; i++) { const j = (i + 1) % 5; F.push([0, 1 + i, 1 + j], [1 + i, 6 + i, 1 + j], [1 + j, 6 + i, 6 + j], [11, 6 + i, 6 + j]); }
  const key = p => p.map(v => Math.round(v * 1e4) + 0).join(), edges = new Map();
  for (const [a, b, c] of F) {
    const at = (i, j) => { const k = detail - i - j, p = [0, 1, 2].map(q => (V[a][q] * k + V[b][q] * i + V[c][q] * j) / detail), l = Math.hypot(...p); return p.map(v => v / l); };
    const put = (p, q) => { const [x, y] = [key(p), key(q)]; edges.set(x < y ? x + '|' + y : y + '|' + x, x < y ? [p, q] : [q, p]); };
    for (let i = 0; i < detail; i++) for (let j = 0; j < detail - i; j++) { put(at(i, j), at(i + 1, j)); put(at(i + 1, j), at(i, j + 1)); put(at(i, j + 1), at(i, j)); }
  }
  // the floor: the row of corners nearest the middle of the ball, at or under it
  const rows = [...new Set([...edges.values()].flat().map(p => Math.round(p[1] * 1e3) / 1e3))].filter(y => y <= 0.001).sort((a, b) => b - a), low = rows.length ? rows[0] : 0;
  const floor = detail % 2 ? low - 0.12 : low - 0.001;   // (an odd detail has no row right in the middle: the one under it is a little uneven)
  return [...edges.values()].filter(([p, q]) => p[1] >= floor && q[1] >= floor).sort((a, b) => (b[0][1] + b[1][1]) - (a[0][1] + a[1][1]));
}

// What a shape is made of, standing round 0, its half height at 0: its numbers kept in range
function shapeStrips(id, given) {
  const S = shapeOf(id), set = Object.assign({}, S.set, given);
  for (const [, ...cells] of S.rows) for (const [k, , lo, hi] of cells) { const v = numOr(set[k], S.set[k]); set[k] = clamp(['w', 'h', 'd', 't'].includes(k) ? v : Math.round(v), lo, hi); }
  const strips = S.strips(set), { lo, hi } = boxOf3(strips.flatMap(s => s.p)), half = (lo[1] + hi[1]) / 2;
  for (const s of strips) s.p = s.p.map(([x, y, z]) => [r3(x), r3(y - half), r3(z)]);
  return { S, set, strips };
}
const LEAN = [0.365, 0.21];   // how much to the right and how much up on the canvas, for each unit further back in space
// How something in space is drawn on the canvas, a shape or what is imported: as seen from the front, what is further back up
// and to the right, as a cube is drawn by hand, so nothing hides behind anything; filling most of the canvas. What lies
// nearly flat is seen facing it instead: a floor plan or a ceiling from above, a wall at the side from the side. Given all
// its points: how large (k), and where each of them goes (at)
function sketch3(pts) {
  const W = project.settings.compW, H = project.settings.compH, all = boxOf3(pts), size = all.hi.map((v, q) => v - all.lo[q]), thin = size.map(v => v < 0.1 * Math.max(...size));
  const face = thin[2] ? p => p : thin[1] ? ([x, y, z]) => [x, -z, y] : thin[0] ? ([x, y, z]) => [-z, y, x] : p => p, near = Math.max(...[all.lo, all.hi].map(p => face(p)[2]));
  const lean = p => { const [x, y, z] = face(p); return [x + (near - z) * LEAN[0], -y - (near - z) * LEAN[1], 0]; };
  const { lo, hi } = boxOf3(pts.map(lean)), w = hi[0] - lo[0], h = hi[1] - lo[1], k = w > 0 || h > 0 ? Math.min(W * 0.8 / Math.max(1e-9, w), H * 0.8 / Math.max(1e-9, h)) : 1;
  return { k, at: p => { const v = lean(p); return [r3(W / 2 + (v[0] - (lo[0] + hi[0]) / 2) * k), r3(H / 2 + (v[1] - (lo[1] + hi[1]) / 2) * k)]; } };
}
// Its fixtures: a straight strip by its two ends, any other a path through its points; each drawn as part of it. by: moved so far
function shapeFixtures(strips, pixels, by = [0, 0, 0]) {
  const { at: flat } = sketch3(strips.flatMap(s => s.p)), there = p => p.map((v, q) => r3(v + by[q]));
  return strips.map(s => {
    if (s.p.length === 2) { const [x1, y1] = flat(s.p[0]), [x2, y2] = flat(s.p[1]); return newFixture('line', { name: s.name, x1, y1, x2, y2, pixels, a3: there(s.p[0]), b3: there(s.p[1]) }); }
    return newFixture('path', { name: s.name, pts: s.p.flatMap(flat), closed: !!s.closed, pixels, p3: s.p.flatMap(there) });
  });
}
// How far to move something new, as big as the box lo to hi, so it stands on the floor (y: how high that is, where one shows)
// and not inside the rig: beside it, on its right, unless there is room where it is. The first of a rig stays where it is
function besideRig({ lo, hi }, y) {
  const list = project.fixtures.filter(f => f._pts && f._pts.length), R = boxOf3(list.flatMap(f => { const P = f._p3 || fx3(f, f._pts), out = []; for (let i = 0; i < P.length; i += 3) out.push([P[i], P[i + 1], P[i + 2]]); return out; }));
  if (!list.length) return [0, 0, 0];
  const up = r3((y ?? groundOf(R.lo[1])) - lo[1]);
  if ([0, 1, 2].some(q => lo[q] + (q === 1 ? up : 0) > R.hi[q] || hi[q] + (q === 1 ? up : 0) < R.lo[q])) return [0, up, 0];
  const gap = Math.max(40, 0.15 * Math.max(hi[0] - lo[0], R.hi[0] - R.lo[0]));
  return [R.hi[0] + gap - lo[0], up, (R.lo[2] + R.hi[2]) / 2 - (lo[2] + hi[2]) / 2].map(r3);
}
// Something imported, all its points the right way up: how much larger it gets (k), where each point is drawn on the canvas (at) and
// where it is in space (place), as large there as it is drawn, beside the rig there already (there, standing on the floor, y; or,
// with no depth, where it is drawn)
function settle3(all, y, deep = true) {
  const { lo, hi } = boxOf3(all), mid = lo.map((v, q) => (v + hi[q]) / 2), { k, at } = sketch3(all), grown = p => p.map((v, q) => (v - mid[q]) * k);
  if (geomDirty) rebuildGeometry();
  const by = deep ? besideRig({ lo: grown(lo), hi: grown(hi) }, y) : [0, 0, 0];
  return { k, at, place: p => grown(p).map(r3), there: p => p.map((v, q) => r3(v + by[q])) };
}
// Names for what is imported, none of them there already: its own (alone), or numbered on from the last with that name
function newNames() {
  const names = new Set(project.fixtures.map(f => f.name)), last = new Map();
  return (base, alone) => {
    let n = last.get(base) || (alone ? 1 : 0), s = alone ? base : `${base} ${++n}`;
    while (names.has(s)) s = `${base} ${++n}`;
    last.set(base, n); names.add(s); return s;
  };
}
