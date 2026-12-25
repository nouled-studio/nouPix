// nouPix · js/space.js
// 3D: where each pixel is in space, and how the 2D picture is mapped onto the rig there. Every fixture keeps its 2D
// drawing (as before) and has a place in space: a strip by its two ends (f.a3, f.b3), any other fixture by where its
// drawing is placed and turned (f.t3: x, y, z, rx, ry, rz in degrees); a path from a 3D model may run through points in
// space of its own (f.p3: x, y, z, x, y, z…), its pixels spaced evenly along it. A fixture without them lies flat, as drawn, so a
// project from before is a flat rig. The mapping (project.space.map) gives every pixel its place on the canvas (f._pts)
// from where it is in space, so zones, layers, sampling, the stage and the output need nothing new: Layout (the canvas
// as drawn, the default) keeps the 2D drawing, the others project the rig as a projector would. Space is in canvas
// units, X to the right, Y up, Z towards the front, the origin
// at the canvas's middle. Uses util, model and geometry.

const SPACE_MAPS = [
  { id: 'layout', name: 'Canvas', short: 'As drawn on the canvas', axes: '',
    about: 'Each fixture takes the picture where you drew it in 2D, wherever it is in space.',
    good: 'Good for content made for this rig, and for chases along every strip at once.' },
  { id: 'flat', name: 'Flat', short: 'One projector, straight through', axes: 'xyz', axis: 'z',
    about: 'One projector from one side, straight through the rig. Strips across its beam show the picture; strips along it take one colour each.',
    good: 'Good for a façade or a rig seen from one side.' },
  { id: 'frontal', name: 'Frontal', short: 'From a view you choose', axes: '',
    about: 'Projected from a point of view: turn the 3D view to it and press Use this view. Orbiting afterwards changes nothing.',
    good: 'Good for the audience’s view: a picture that reads right from the front of house.' },
  { id: 'cubic', name: 'Cubic', short: 'Six projectors, one per side', axes: '',
    about: 'A box of six projectors around the rig, each onto the side it faces. The canvas holds the six sides as an unfolded box: a cross, four across and three down.',
    good: 'Good for boxes, rooms, anything square.' },
  { id: 'cylinder', name: 'Cylindrical', short: 'Wrapped around a column', axes: 'xyz', axis: 'y',
    about: 'The picture wrapped around a column: across the canvas goes round, down goes along the axis.',
    good: 'Good for columns, trees, round truss.' },
  { id: 'sphere', name: 'Spherical', short: 'Wrapped like a world map', axes: 'xyz', axis: 'y',
    about: 'The picture wrapped around a ball like a world map: across goes round, down from pole to pole. It pinches at the poles.',
    good: 'Good for domes, balls, anything round.' },
];
const spaceMapOf = id => SPACE_MAPS.find(m => m.id === id) || SPACE_MAPS[0];
// A mapping from space: the pixels take their colours elsewhere than where they are drawn
const mapped = () => !!(project && project.space && project.space.map !== 'layout');
// Pixels are placed in space only when something uses it: a mapping, the 3D view, a fixture placed there. A project in
// 2D doesn't pay for it on every drag (what needs it now and then works it out: suggestRuns, jumpBetween)
const need3 = () => mapped() || ui.view3 === true || project.fixtures.some(has3);

function fixSpace(s) {
  const d = JSON.parse(JSON.stringify(SPACE_DEFAULT));
  if (!isObj(s)) return d;
  if (SPACE_MAPS.some(m => m.id === s.map)) d.map = s.map;
  if (['x', 'y', 'z'].includes(s.axis)) d.axis = s.axis;
  d.turn = clamp(numOr(s.turn, 0), -360, 360);
  d.scale = clamp(numOr(s.scale, 1), 0.05, 20);
  d.ox = clamp(numOr(s.ox, 0), -2, 2); d.oy = clamp(numOr(s.oy, 0), -2, 2);
  if (isObj(s.cam)) d.cam = { yaw: wrap180(numOr(s.cam.yaw, d.cam.yaw)), pitch: clamp(numOr(s.cam.pitch, d.cam.pitch), -90, 90) };
  return d;
}
const ok3 = v => Array.isArray(v) && v.length === 3 && v.every(x => typeof x === 'number' && isFinite(x));
// A fixture's place in space as read from a file: kept only where it makes sense, rounded, never half there
function fixFixture3(f) {
  if (f.type === 'line' && ok3(f.a3) && ok3(f.b3)) { f.a3 = f.a3.map(r3); f.b3 = f.b3.map(r3); } else { delete f.a3; delete f.b3; }
  if (f.type === 'path' && Array.isArray(f.p3) && f.p3.length >= 6 && f.p3.length % 3 === 0 && f.p3.every(v => typeof v === 'number' && isFinite(v)) && (!f.each || f.p3.length / 3 === f.pts.length / 2)) f.p3 = f.p3.map(r3);
  else delete f.p3;
  if (f.type !== 'line' && !f.p3 && isObj(f.t3) && ['x', 'y', 'z', 'rx', 'ry', 'rz'].every(k => typeof f.t3[k] === 'number' && isFinite(f.t3[k]))) {
    const t = f.t3; f.t3 = { x: r3(t.x), y: r3(t.y), z: r3(t.z), rx: r3(wrap180(t.rx)), ry: r3(wrap180(t.ry)), rz: r3(wrap180(t.rz)) };
  } else delete f.t3;
}
const has3 = f => (f.type === 'line' ? !!f.a3 : !!f.t3 || !!f.p3);

/* ---------- canvas and space ---------- */
const toWorld = (x, y, z = 0) => [x - project.settings.compW / 2, project.settings.compH / 2 - y, z];
// The middle of a fixture's 2D drawing, which its place in space moves and turns around
function center2(f) {
  if (f.type === 'line') return [(f.x1 + f.x2) / 2, (f.y1 + f.y2) / 2];
  if (f.type === 'path') { const b = fixtureBounds(f); return [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2]; }
  return [f.cx, f.cy];
}
// Turning matrices, row by row: about X, then Y, then Z (R = Rz · Ry · Rx), angles in degrees
function rotM(rx, ry, rz) {
  const [a, b, c] = [rx, ry, rz].map(rad), ca = Math.cos(a), sa = Math.sin(a), cb = Math.cos(b), sb = Math.sin(b), cc = Math.cos(c), sc = Math.sin(c);
  return [cc * cb, cc * sb * sa - sc * ca, cc * sb * ca + sc * sa,
    sc * cb, sc * sb * sa + cc * ca, sc * sb * ca - cc * sa,
    -sb, cb * sa, cb * ca];
}
function axisM(axis, deg) {
  return rotM(axis === 'x' ? deg : 0, axis === 'y' ? deg : 0, axis === 'z' ? deg : 0);
}
const mulM = (A, B) => [0, 1, 2].flatMap(i => [0, 1, 2].map(j => A[3 * i] * B[j] + A[3 * i + 1] * B[3 + j] + A[3 * i + 2] * B[6 + j]));
const mulV = (M, v) => [M[0] * v[0] + M[1] * v[1] + M[2] * v[2], M[3] * v[0] + M[4] * v[1] + M[5] * v[2], M[6] * v[0] + M[7] * v[1] + M[8] * v[2]];
function eulerOf(M) {
  const b = Math.asin(clamp(-M[6], -1, 1)), deg = v => r3(v * 180 / Math.PI);
  if (Math.abs(M[6]) > 0.99999) return [deg(Math.atan2(-M[5], M[4])), deg(b), 0];   // straight up or down: X and Z are one turn
  return [deg(Math.atan2(M[7], M[8])), deg(b), deg(Math.atan2(M[3], M[0]))];
}

/* ---------- each pixel in space ---------- */
// lay: the fixture's 2D points (computePoints). Its pixels in space, x, y, z each.
function fx3(f, lay) {
  const n = lay.length / 2, out = new Float32Array(n * 3);
  if (f.type === 'line' && f.a3) {
    const A = f.a3, B = f.b3;
    for (let i = 0; i < n; i++) {
      const t0 = n === 1 ? 0.5 : i / (n - 1), t = f.reverse ? 1 - t0 : t0;
      for (let q = 0; q < 3; q++) out[3 * i + q] = A[q] + (B[q] - A[q]) * t;
    }
    return out;
  }
  if (f.p3 && f.each) {   // a pixel at each point
    for (let i = 0; i < n; i++) { const j = f.reverse ? n - 1 - i : i; for (let q = 0; q < 3; q++) out[3 * i + q] = f.p3[3 * j + q]; }
    return out;
  }
  if (f.p3) return resample3(f.p3, f.closed, n, f.reverse);
  if (f.type !== 'line' && f.t3) {
    const T = f.t3, M = rotM(T.rx, T.ry, T.rz), [cx, cy] = center2(f);
    for (let i = 0; i < n; i++) {
      const v = mulV(M, [lay[2 * i] - cx, cy - lay[2 * i + 1], 0]);
      out[3 * i] = T.x + v[0]; out[3 * i + 1] = T.y + v[1]; out[3 * i + 2] = T.z + v[2];
    }
    return out;
  }
  const W2 = project.settings.compW / 2, H2 = project.settings.compH / 2;
  for (let i = 0; i < n; i++) { out[3 * i] = lay[2 * i] - W2; out[3 * i + 1] = H2 - lay[2 * i + 1]; }
  return out;
}
// n points evenly along a polyline in space (closed: back to its first point), from its end when reversed
function resample3(P, closed, n, rev) {
  const Q = closed ? P.concat(P.slice(0, 3)) : P, m = Q.length / 3, cum = [0], out = new Float32Array(n * 3);
  for (let k = 1; k < m; k++) cum.push(cum[k - 1] + Math.hypot(Q[3 * k] - Q[3 * k - 3], Q[3 * k + 1] - Q[3 * k - 2], Q[3 * k + 2] - Q[3 * k - 1]));
  const L = cum[m - 1];
  for (let i = 0, k = 0; i < n; i++) {
    const j = rev ? n - 1 - i : i, d = closed ? j * L / n : (n > 1 ? j * L / (n - 1) : L / 2);
    k = 0; while (k < m - 2 && cum[k + 1] < d) k++;
    const t = clamp((d - cum[k]) / (cum[k + 1] - cum[k] || 1), 0, 1);
    for (let q = 0; q < 3; q++) out[3 * i + q] = Q[3 * k + q] + (Q[3 * k + 3 + q] - Q[3 * k + q]) * t;
  }
  return out;
}
// A fixture lying flat gets its place in space written down, as it is, before it is moved or turned there
function make3(f) {
  if (has3(f)) return;
  if (f.type === 'line') { f.a3 = toWorld(f.x1, f.y1).map(r3); f.b3 = toWorld(f.x2, f.y2).map(r3); return; }
  const [x, y, z] = toWorld(...center2(f));
  f.t3 = { x: r3(x), y: r3(y), z: r3(z), rx: 0, ry: 0, rz: 0 };
}
function layFlat(f) { delete f.a3; delete f.b3; delete f.t3; delete f.p3; }
function move3(f, d) {
  make3(f);
  if (f.type === 'line') { f.a3 = f.a3.map((v, q) => r3(v + d[q])); f.b3 = f.b3.map((v, q) => r3(v + d[q])); return; }
  if (f.p3) { f.p3 = f.p3.map((v, i) => r3(v + d[i % 3])); return; }
  f.t3.x = r3(f.t3.x + d[0]); f.t3.y = r3(f.t3.y + d[1]); f.t3.z = r3(f.t3.z + d[2]);
}
// Turns a fixture by deg degrees about an axis through the point c (right-handed: about Y, X turns towards -Z)
function turn3(f, axis, deg, c) {
  make3(f);
  const M = axisM(axis, deg), around = p => mulV(M, [p[0] - c[0], p[1] - c[1], p[2] - c[2]]).map((v, q) => r3(v + c[q]));
  if (f.type === 'line') { f.a3 = around(f.a3); f.b3 = around(f.b3); return; }
  if (f.p3) { const out = []; for (let i = 0; i < f.p3.length; i += 3) out.push(...around(f.p3.slice(i, i + 3))); f.p3 = out; return; }
  const T = f.t3, [x, y, z] = around([T.x, T.y, T.z]), [rx, ry, rz] = eulerOf(mulM(M, rotM(T.rx, T.ry, T.rz)));
  Object.assign(T, { x, y, z, rx, ry, rz });
}
// The box around fixtures' pixels in space, and its middle
function bounds3(list) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const f of list) {
    const P = f._p3; if (!P) continue;
    for (let i = 0; i < P.length; i += 3) for (let q = 0; q < 3; q++) { if (P[i + q] < lo[q]) lo[q] = P[i + q]; if (P[i + q] > hi[q]) hi[q] = P[i + q]; }
  }
  if (lo[0] > hi[0]) return null;
  return { lo, hi, c: lo.map((v, q) => (v + hi[q]) / 2), size: hi.map((v, q) => v - lo[q]) };
}

/* ---------- the map: from space to the canvas ---------- */
const CUBE_FACES = [   // facing, across, down, and its square in the unfolded cross (four across, three down)
  { n: [0, 0, 1], a: [1, 0, 0], b: [0, -1, 0], at: [1, 1] },
  { n: [1, 0, 0], a: [0, 0, -1], b: [0, -1, 0], at: [2, 1] },
  { n: [0, 0, -1], a: [-1, 0, 0], b: [0, -1, 0], at: [3, 1] },
  { n: [-1, 0, 0], a: [0, 0, 1], b: [0, -1, 0], at: [0, 1] },
  { n: [0, 1, 0], a: [1, 0, 0], b: [0, 0, 1], at: [1, 0] },
  { n: [0, -1, 0], a: [1, 0, 0], b: [0, 0, -1], at: [1, 2] },
];
const dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
// Writes where every pixel takes its colour on the canvas (f._smp) from where it is in space (f._p3), by the mapping;
// the drawing (f._pts) stays as it is
function spaceMap(list) {
  const S = project.space, W = project.settings.compW, H = project.settings.compH, B = bounds3(list);
  if (!B) return;
  const ax = S.axis, k = { x: 0, y: 1, z: 2 }, turnY = axisM('y', S.turn);
  const cam = mulM(axisM('x', S.cam.pitch), axisM('y', -S.cam.yaw));
  // raw: each pixel's u, v; planar maps are then fitted into the canvas keeping their proportions, the wrapped ones fill it
  let raw;
  const wrapped = S.map === 'cylinder' || S.map === 'sphere';
  const rel = (P, i) => [P[i] - B.c[0], P[i + 1] - B.c[1], P[i + 2] - B.c[2]];
  if (S.map === 'flat') raw = (P, i) => {
    const p = mulV(turnY, rel(P, i));
    return ax === 'z' ? [p[0], -p[1]] : ax === 'x' ? [-p[2], -p[1]] : [p[0], p[2]];
  };
  else if (S.map === 'frontal') raw = (P, i) => { const p = mulV(cam, rel(P, i)); return [p[0], -p[1]]; };
  else if (S.map === 'cubic') {
    const h = Math.max(...B.size) / 2 || 1;
    raw = (P, i) => {
      const d = mulV(turnY, rel(P, i)).map(v => v / h);
      let F = CUBE_FACES[0], best = -Infinity;
      for (const G of CUBE_FACES) { const s = dot3(d, G.n); if (s > best) { best = s; F = G; } }
      return [F.at[0] + clamp((dot3(d, F.a) + 1) / 2, 0, 1), F.at[1] + clamp((dot3(d, F.b) + 1) / 2, 0, 1)];
    };
  } else if (wrapped) {
    // the axis's two others, so that across goes round with the picture the right way up from outside
    const [i1, i2] = ax === 'y' ? [0, 2] : ax === 'x' ? [2, 1] : [0, 1], ia = k[ax];
    const lo = B.lo[ia], span = B.size[ia] || 1;
    raw = (P, i) => {
      const p = rel(P, i), u = Math.atan2(p[i1], p[i2]) / (2 * Math.PI) + 0.5 + S.turn / 360;
      if (S.map === 'cylinder') return [u, ax === 'y' ? 1 - (P[i + ia] - lo) / span : (P[i + ia] - lo) / span];
      const r = Math.hypot(p[0], p[1], p[2]) || 1, a = clamp(p[ia] / r, -1, 1);
      return [u, ax === 'y' ? Math.acos(a) / Math.PI : 1 - Math.acos(a) / Math.PI];
    };
  } else return;
  // a first pass for the planar maps' extent
  let u0 = 0, u1 = 1, v0 = 0, v1 = 1;
  if (S.map === 'cubic') { u1 = 4; v1 = 3; }
  else if (!wrapped) {
    u0 = v0 = Infinity; u1 = v1 = -Infinity;
    for (const f of list) { const P = f._p3; for (let i = 0; i < P.length; i += 3) { const [u, v] = raw(P, i); if (u < u0) u0 = u; if (u > u1) u1 = u; if (v < v0) v0 = v; if (v > v1) v1 = v; } }
  }
  // one canvas pixel of margin, so no pixel lands outside it
  const IW = W - 2, IH = H - 2, du = u1 - u0 || 1, dv = v1 - v0 || 1;
  let fx, fy, mx, my;
  if (wrapped) { fx = 1 / du; fy = 1 / dv; mx = 0; my = 0; }
  else { const s = Math.min(IW / du, IH / dv); fx = s / IW; fy = s / IH; mx = (1 - du * fx) / 2; my = (1 - dv * fy) / 2; }
  const sc = 1 / S.scale;
  for (const f of list) {
    const P = f._p3, n = P.length / 3, out = new Float32Array(n * 2);
    for (let i = 0; i < n; i++) {
      const [u, v] = raw(P, 3 * i);
      let U = 0.5 + ((u - u0) * fx + mx - 0.5) * sc - S.ox, V = 0.5 + ((v - v0) * fy + my - 0.5) * sc - S.oy;
      if (wrapped) U -= Math.floor(U);
      out[2 * i] = 1 + U * IW; out[2 * i + 1] = 1 + V * IH;
    }
    f._smp = out;
  }
}

/* ---------- shapes ---------- */
// The twelve edges of a cube, each a strip from one corner to the next, with the names a rigger would use. Its 2D
// drawing is the cube as sketched (the front square, the back one up and to the right), filling most of the canvas.
function cubeFixtures(size, pixels) {
  const W = project.settings.compW, H = project.settings.compH, h = size / 2, list = [];
  const sk = 0.42, D = Math.min(0.8 * W / (1 + sk * 0.87), 0.8 * H / (1 + sk * 0.5));   // the front square's side
  const cx = W / 2 - sk * 0.87 * D / 2, cy = H / 2 + sk * 0.5 * D / 2;
  // in the sketch, the back square (z −1) sits up and to the right of the front one
  const sketch = p => [r3(cx + p[0] * D / 2 + (1 - p[2]) / 2 * sk * 0.87 * D), r3(cy - p[1] * D / 2 - (1 - p[2]) / 2 * sk * 0.5 * D)];
  for (let d = 0; d < 3; d++) for (const a of [-1, 1]) for (const b of [-1, 1]) {
    const o = [0, 1, 2].filter(q => q !== d), from = [0, 0, 0], to = [0, 0, 0];
    from[d] = -1; to[d] = 1; from[o[0]] = to[o[0]] = a; from[o[1]] = to[o[1]] = b;
    const [s, t] = [from[o[0]], from[o[1]]];
    const name = d === 0 ? `${s > 0 ? 'Top' : 'Bottom'} ${t > 0 ? 'front' : 'back'}` : d === 1 ? `${t > 0 ? 'Front' : 'Back'} ${s > 0 ? 'right' : 'left'} post` : `${t > 0 ? 'Top' : 'Bottom'} ${s > 0 ? 'right' : 'left'}`;
    const [x1, y1] = sketch(from), [x2, y2] = sketch(to);
    list.push(newFixture('line', { name, x1, y1, x2, y2, pixels, a3: from.map(v => r3(v * h)), b3: to.map(v => r3(v * h)) }));
  }
  return list;
}

/* ---------- runs: fixtures end to end on a controller's outputs ---------- */
// Fixtures joined end to end in space (strips of a cube, a truss) split into runs, one per output, each continuous
// where they meet, on as few outputs as their pixels need (cap: the pixels an output takes) and as even as can be.
// Walks are tried at random from corner to corner, a run growing while it stays within its share; with that many
// outputs the first walk that covers everything continuously wins, else one more output is tried, else the one with
// the fewest jumps. Each step: { f, flip } (flip: the data comes in at its other end). Ends closer than tol are one corner.
function suggestRuns(list, outs, cap = Infinity, tries = 3000) {
  const P3 = list.map(f => f._p3 || fx3(f, f._pts));
  const ends = P3.map(P => { const n = P.length / 3; return [[P[0], P[1], P[2]], [P[3 * n - 3], P[3 * n - 2], P[3 * n - 1]]]; });
  const lens = ends.map(([a, b]) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2])).filter(v => v > 0).sort((a, b) => a - b);
  const tol = Math.max(1, (lens[lens.length >> 1] || 10) * 0.05), corners = [];
  const cornerOf = p => {
    let k = corners.findIndex(c => Math.hypot(c[0] - p[0], c[1] - p[1], c[2] - p[2]) <= tol);
    if (k < 0) { corners.push(p); k = corners.length - 1; }
    return k;
  };
  const E = ends.map(([a, b]) => [cornerOf(a), cornerOf(b)]), adj = corners.map(() => []);
  E.forEach(([a, b], i) => { adj[a].push(i); if (b !== a) adj[b].push(i); });
  const m = list.length, px = list.map(f => Math.min(f._n || pixelCount(f), cap)), total = px.reduce((a, v) => a + v, 0);
  const pick = a => a[Math.floor(Math.random() * a.length)];
  const walk = limit => {
    const free = new Set(E.map((_, i) => i)), runs = [];
    while (free.size) {
      const touching = c => adj[c].filter(i => free.has(i));
      // a run starts where fewest free fixtures meet (an open end), else anywhere
      let low = Infinity, starts = [];
      for (const i of free) for (const c of E[i]) { const d = touching(c).length; if (d < low) { low = d; starts = [c]; } else if (d === low) starts.push(c); }
      let c = pick(starts), run = [], sum = 0;
      for (;;) {
        const opts = touching(c).filter(i => !run.length || sum + px[i] <= limit);
        if (!opts.length) break;
        const i = pick(opts), flip = E[i][1] === c && E[i][0] !== c;
        free.delete(i); run.push({ i, flip }); sum += px[i]; c = E[i][flip ? 0 : 1];
      }
      runs.push(run);
    }
    return runs;
  };
  let best = null;
  const first = clamp(Math.ceil(total / cap), 1, Math.max(1, outs)), per = Math.max(200, Math.floor(tries / Math.max(1, outs - first + 1)));
  for (let k = first; k <= Math.max(1, outs) && m; k++) {
    // a run's share: as even as the pixels allow, a little over so the walk can find it, never past what an output takes
    // (a fixture longer than that is a run of its own)
    const limit = Math.min(cap, Math.ceil(total / k * 1.2));
    for (let n = 0; n < per; n++) {
      const runs = walk(limit), score = Math.max(0, runs.length - outs) * 1e6 + Math.max(0, runs.length - k) * 1e3 + k;
      if (!best || score < best.score) best = { runs, score };
      if (runs.length <= k) return finish(runs);
    }
  }
  if (!best) return [];
  return finish(best.runs);
  // more runs than outputs: the shortest joined onto the outputs with fewest pixels, each join a jump
  function finish(runs) {
    runs = runs.slice().sort((a, b) => b.length - a.length);
    const out = runs.slice(0, Math.max(1, outs)), load = r => r.reduce((a, s) => a + px[s.i], 0);
    for (const r of runs.slice(Math.max(1, outs))) out.reduce((a, b) => (load(b) < load(a) ? b : a)).push(...r);
    return out.map(r => r.map(s => ({ f: list[s.i], flip: s.flip })));
  }
}
