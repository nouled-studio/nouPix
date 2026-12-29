// nouPix · js/space.js
// 3D: where each pixel is in space, and how a zone's picture is mapped onto its fixtures there. Every fixture keeps its 2D
// drawing (as before) and has a place in space: a strip by its two ends (f.a3, f.b3), any other fixture by where its
// drawing is placed and turned (f.t3: x, y, z, rx, ry, rz in degrees); a path from a 3D model may run through points in
// space of its own (f.p3: x, y, z, x, y, z…), its pixels spaced evenly along it. A fixture without them lies flat, as drawn, so a
// project from before is a flat rig. A zone lights the pixels drawn in it, always; its mapping (z.space) says where in its
// picture each takes its colour: No mapping (the default) where it is drawn, the others where a projector of that kind
// would put the picture on those pixels in space (mapZones, placesIn). The drawing never moves, nor does the rig: by hand on the
// canvas one changes where in the picture a fixture takes its colours (z.hand, doByHand), and each mapping keeps that. Space is
// in canvas units, X to the right, Y up, Z towards the front, the origin at the canvas's middle. Uses util, model and geometry.

const SPACE_MAPS = [
  { id: 'layout', name: 'No mapping',
    about: 'Each fixture takes the picture where you drew it in 2D, wherever it is in space.' },
  { id: 'flat', name: 'Flat',
    about: 'A projector straight through the fixtures, from one side or from the point of view you choose. Good for a façade, or a picture that reads right from where the audience is.' },
  { id: 'cylinder', name: 'Cylinder',
    about: 'The picture wrapped around a column, as a label on a bottle: across goes round, down goes along it. Good for columns, trees and round truss.' },
  { id: 'sphere', name: 'Sphere',
    about: 'The picture wrapped around a ball, as a map on a globe: it pinches at the poles. Good for domes and balls.' },
  { id: 'unroll', name: 'Unroll',
    about: 'Every ring, arc or strip pulled straight into a line of the picture, one under the other: across goes round each ring, or out along each arm of a star; down goes from one to the next. Good for tunnels, rings and stars.' },
];
const spaceMapOf = id => SPACE_MAPS.find(m => m.id === id) || SPACE_MAPS[0];
// A zone's mapping (z.space: { map }, for Flat also axis, where from: 'z' the front, 'x' the side, 'y' the top, 'view' the zone's
// own point of view, z.view; no z.space, no mapping), and whether it has one: its pixels take their colours elsewhere in its picture
// than where they are drawn (no zone given: whether any zone has one)
const spaceOf = z => (z && z.space) || { map: 'layout' };
const mapped = z => (z ? !!z.space : !!project && project.zones.some(q => q.space));
// From where the 3D opens, and pictures of things in space are drawn: at an angle, the front to the left and the side to the right
const VIEW3 = { yaw: 40, pitch: 20 };
const viewOf = z => z.view || VIEW3;
// Pixels are placed in space only when something uses it: a mapping, the 3D view, a fixture placed there. A project in
// 2D doesn't pay for it on every drag (what needs it now and then works it out: suggestRuns, jumpBetween)
const need3 = () => mapped() || !!ui.view3 || project.fixtures.some(has3);

// A mapping as a file or a scene has it: one there is, or null
function fixSpace(s) {
  if (!isObj(s)) return null;
  if (s.map === 'frontal') return { map: 'flat', axis: 'view' };   // (a mapping of its own in the first files with 3D)
  if (s.map === 'flat') return { map: 'flat', axis: ['x', 'y', 'view'].includes(s.axis) ? s.axis : 'z' };
  return ['cylinder', 'sphere', 'unroll'].includes(s.map) ? { map: s.map } : null;
}
const fixView = v => ({ yaw: halfTurn(numOr(v.yaw, VIEW3.yaw)), pitch: r3(clamp(numOr(v.pitch, VIEW3.pitch), -90, 90)) });
// An angle as -180 to 180, both as they are: what a turn or a hand wrote is what comes back from a file
const halfTurn = v => r3(Math.abs(v) <= 180 ? v : wrap180(v));
const ok3 = v => Array.isArray(v) && v.length === 3 && v.every(isPlace);
// A fixture's place in space as read from a file: kept only where it makes sense, rounded, never half there
function fixFixture3(f) {
  if (f.type === 'line' && ok3(f.a3) && ok3(f.b3)) { f.a3 = f.a3.map(r3); f.b3 = f.b3.map(r3); } else { delete f.a3; delete f.b3; }
  if (f.type === 'path' && Array.isArray(f.p3) && f.p3.length >= 6 && f.p3.length % 3 === 0 && f.p3.every(isPlace) && (!f.each || f.p3.length / 3 === f.pts.length / 2)) f.p3 = f.p3.map(r3);
  else delete f.p3;
  if (f.type !== 'line' && !f.p3 && isObj(f.t3) && ['x', 'y', 'z', 'rx', 'ry', 'rz'].every(k => isPlace(f.t3[k]))) {
    const t = f.t3; f.t3 = { x: r3(t.x), y: r3(t.y), z: r3(t.z), rx: halfTurn(t.rx), ry: halfTurn(t.ry), rz: halfTurn(t.rz) };
  } else delete f.t3;
}
const has3 = f => (f.type === 'line' ? !!f.a3 : !!f.t3 || !!f.p3);
// A ring or a closed path: its line goes round, back to its first pixel
const closed3 = f => (f.type === 'path' && f.closed) || (f.type === 'circle' && clamp(f.sweep, 1, 360) >= 359.99);

/* ---------- canvas and space ---------- */
const toWorld = (x, y, z = 0) => [x - project.settings.compW / 2, project.settings.compH / 2 - y, z];
// Where a strip starts ('a3') and ends ('b3') in space, lying flat too
const end3 = (f, k) => f[k] || toWorld(...(k === 'a3' ? [f.x1, f.y1] : [f.x2, f.y2]));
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
const flipM = M => [M[0], M[3], M[6], M[1], M[4], M[7], M[2], M[5], M[8]];   // (a turn, back)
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
// How far point k of a list of x, y, z is from the one before it
const stepOf3 = (P, k) => Math.hypot(P[3 * k] - P[3 * k - 3], P[3 * k + 1] - P[3 * k - 2], P[3 * k + 2] - P[3 * k - 1]);
// n points evenly along a polyline in space (closed: back to its first point), from its end when reversed
function resample3(P, closed, n, rev) {
  const Q = closed ? P.concat(P.slice(0, 3)) : P, m = Q.length / 3, cum = [0], out = new Float32Array(n * 3);
  for (let k = 1; k < m; k++) cum.push(cum[k - 1] + stepOf3(Q, k));
  const L = cum[m - 1];
  for (let j = 0, k = 0; j < n; j++) {
    const i = rev ? n - 1 - j : j, d = closed ? j * L / n : (n > 1 ? j * L / (n - 1) : L / 2);
    while (k < m - 2 && cum[k + 1] < d) k++;
    const t = clamp((d - cum[k]) / (cum[k + 1] - cum[k] || 1), 0, 1);
    for (let q = 0; q < 3; q++) out[3 * i + q] = Q[3 * k + q] + (Q[3 * k + 3 + q] - Q[3 * k + q]) * t;
  }
  return out;
}
// A fixture lying flat gets its place in space written down, as it is, before it is moved or turned there
function make3(f) {
  if (has3(f)) return;
  if (f.type === 'line') { [f.a3, f.b3] = ['a3', 'b3'].map(k => end3(f, k).map(r3)); return; }
  const [x, y, z] = toWorld(...center2(f));
  f.t3 = { x: r3(x), y: r3(y), z: r3(z), rx: 0, ry: 0, rz: 0 };
}
// A place of a drawing in space, and a place in space on the drawing (f, or as it was)
function placeOf3(f, x, y) {
  const T = f.t3, [cx, cy] = center2(f);
  return T ? mulV(rotM(T.rx, T.ry, T.rz), [x - cx, cy - y, 0]).map((v, q) => v + [T.x, T.y, T.z][q]) : toWorld(x, y);
}
function onDrawing(f, p) {
  const T = f.t3, [cx, cy] = center2(f), M = rotM(T.rx, T.ry, T.rz), v = [p[0] - T.x, p[1] - T.y, p[2] - T.z];
  return [cx + M[0] * v[0] + M[3] * v[1] + M[6] * v[2], cy - (M[1] * v[0] + M[4] * v[1] + M[7] * v[2])];
}
// A drawing placed in space of which a part has changed (a point of a path, a corner of a matrix; o: as it was): the rest stays
// where it is there, so its place, which is its middle's, goes along with that
function stay3(f, o) {
  if (!o.t3 || !f.t3) return;
  const [x, y, z] = placeOf3(o, ...center2(f)).map(r3);
  f.t3 = Object.assign({}, o.t3, { x, y, z });
}
function layFlat(f) { delete f.a3; delete f.b3; delete f.t3; delete f.p3; }
// Its place in space as it is now (none, lying flat), and back to that
const keep3 = f => ({ a3: f.a3 && f.a3.slice(), b3: f.b3 && f.b3.slice(), t3: f.t3 && Object.assign({}, f.t3), p3: f.p3 && f.p3.slice() });
function back3(f, o) {
  layFlat(f);
  if (o.a3) { f.a3 = o.a3.slice(); f.b3 = o.b3.slice(); }
  if (o.t3) f.t3 = Object.assign({}, o.t3);
  if (o.p3) f.p3 = o.p3.slice();
}
// What a fixture has in space put point by point where fn says: a strip's ends, a path's points; false for a drawing placed there
function put3(f, fn) {
  if (f.type === 'line') { f.a3 = fn(f.a3); f.b3 = fn(f.b3); return true; }
  if (!f.p3) return false;
  const out = [];
  for (let i = 0; i < f.p3.length; i += 3) out.push(...fn(f.p3.slice(i, i + 3)));
  f.p3 = out;
  return true;
}
function move3(f, d) {
  make3(f);
  if (put3(f, p => p.map((v, q) => r3(v + d[q])))) return;
  f.t3.x = r3(f.t3.x + d[0]); f.t3.y = r3(f.t3.y + d[1]); f.t3.z = r3(f.t3.z + d[2]);
}
// A fixture k times as long along an axis (0 X, 1 Y, 2 Z), what is at c staying there; a dot or a drawing only moves. A strip
// with its pitch locked gets more or fewer pixels
function scale3(f, axis, k, c) {
  make3(f);
  const to = v => r3(c + (v - c) * k);
  if (put3(f, p => p.map((v, q) => (q === axis ? to(v) : v)))) { fitPitch(f, 'mid'); return; }
  f.t3['xyz'[axis]] = to(f.t3['xyz'[axis]]);
}
// Turns a fixture by deg degrees about an axis through the point c (right-handed: about Y, X turns towards -Z)
const turn3 = (f, axis, deg, c) => turnAs3(f, axisM(axis, deg), c);
function turnAs3(f, M, c) {
  make3(f);
  const around = p => mulV(M, [p[0] - c[0], p[1] - c[1], p[2] - c[2]]).map((v, q) => r3(v + c[q]));
  if (put3(f, around)) return;
  const T = f.t3, [x, y, z] = around([T.x, T.y, T.z]), [rx, ry, rz] = eulerOf(mulM(M, rotM(T.rx, T.ry, T.rz)));
  Object.assign(T, { x, y, z, rx, ry, rz });
}
// The box around points in space (one by one: spreading a big model's points into Math.min would overflow)
function boxOf3(pts) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const p of pts) for (let q = 0; q < 3; q++) { if (p[q] < lo[q]) lo[q] = p[q]; if (p[q] > hi[q]) hi[q] = p[q]; }
  return { lo, hi };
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

// Places in space kept by where they are: add(p, i) (once for each cell an i goes through), and at(p), the i of those in the cell of p,
// size to a side, and in the ones round it; most(n): the cells with n of them at least, the fullest first, each with a place in it (p)
function grid3(size) {
  const cells = new Map(), key = (x, y, z) => ((x & 131071) * 131072 + (y & 131071)) * 131072 + (z & 131071), cell = p => p.map(v => Math.floor(v / size));
  return {
    add(p, i) { const k = key(...cell(p)), l = cells.get(k); if (!l) cells.set(k, Object.assign([i], { p })); else if (l[l.length - 1] !== i) l.push(i); },
    at(p) { const [a, b, c] = cell(p), out = []; for (let x = -1; x < 2; x++) for (let y = -1; y < 2; y++) for (let z = -1; z < 2; z++) for (const i of cells.get(key(a + x, b + y, c + z)) || []) out.push(i); return out; },
    most: n => [...cells.values()].filter(l => l.length >= n).sort((a, b) => b.length - a.length),
  };
}

// How high the floor under a rig is, whose lowest point is low: there, or at the canvas's bottom edge while something lies flat on it
const groundOf = low => Math.min(low, project.fixtures.some(f => !has3(f)) ? -project.settings.compH / 2 : Infinity);

/* ---------- a zone's mapping: from space to its picture ---------- */
// What is worked out from places on the canvas (x, y, x, y…), kept with them; the box around them (NaN: not one of them)
const kept2 = new WeakMap();
function keep2(P) { let k = kept2.get(P); if (!k) kept2.set(P, k = {}); return k; }
function boxOf2(P) {
  const k = keep2(P);
  if (!k.box) { const b = k.box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity }; for (let i = 0; i < P.length; i += 2) { const x = P[i], y = P[i + 1]; if (x < b.x0) b.x0 = x; if (x > b.x1) b.x1 = x; if (y < b.y0) b.y0 = y; if (y > b.y1) b.y1 = y; } }
  return k.box;
}
const dot3 = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
// Where the pixels drawn in a zone take their colours in it, for the zones mapped from space (and those with points of their
// own, below): by zone, x and y on the canvas for each of a fixture's pixels, NaN for one that isn't the zone's (zoneMaps).
// The other zones' take them where they are drawn. Worked out again when the layout, a zone, its mapping or the kind of
// content it plays has changed (freshLayout, asked at each frame)
let zoneMaps = new Map(), mapsKey = '', mapVersion = 0;
const NO_PLACES = new Float32Array(0);
const spaceKey = z => (z.space ? JSON.stringify([z.space, z.space.axis === 'view' && viewOf(z)]) : '');
const keyOfMaps = () => (project.zones.some(z => mapped(z) || z._go || byFixture(z)) ? project.zones.map(z => [z.id, z.x, z.y, z.w, z.h, spaceKey(z), z._go ? clockT : '', byFixture(z)].join()).join('|') + handVersion : '');
function mapZones() {
  mapsKey = keyOfMaps(); mapVersion++;
  zoneMaps = new Map(); zoneRoom = new Map();
  for (const f of project.fixtures) { f._at = f._pts; f._in = null; }
  for (const z of project.zones) {
    const own = byFixture(z), on = mapped(z), way = wayOf(z), map = way && !own ? way : on ? spaceMap(z) : own ? drawnMap(z) : null;
    showAt(z, way || (on ? map : null));
    if (!map || (!on && !way && !crowded(z, map))) continue;
    if (own) ownPoints(z, map);   // (each fixture's own colour, wherever it is: nothing to travel for)
    zoneMaps.set(z.id, map);
  }
}
// A scene keeps its zone's mapping (sc.space; null: none), never where the fixtures are
const sameSpace = (a, b) => JSON.stringify(fixSpace(a)) === JSON.stringify(fixSpace(b));
function setSpaceOf(z, space) { space = fixSpace(space); if (space) z.space = space; else delete z.space; }
// Recalled over a fade (takeSpace), each LED's place in the zone's picture travels from where it was to where that mapping puts it,
// starting and ending gently: the light glides over the picture, and the fixtures over the 2D. Meanwhile z._go says from where (by
// fixture), since when on the output's clock and for how long. Cut in, they are there at once, in the 2D too (z._cut, follow2)
const gliding = () => project.zones.some(z => z._go);
function takeSpace(z, space, dur) {
  if (sameSpace(z.space, space)) return;
  freshLayout();
  z._go = dur > 0.01 ? { from: new Map(project.fixtures.map(f => [f.id, placesIn(z, f)])), start: clockT, dur } : null;
  z._cut = !z._go;
  setSpaceOf(z, space);
}
// Where they are now, on the way; null when they have arrived
function wayOf(z) {
  const G = z._go, t = G ? Math.max(0, (clockT - G.start) / G.dur) : 1;
  if (!(t < 1)) { z._go = null; return null; }
  const key = [geomVersion, z.x, z.y, z.w, z.h, spaceKey(z), handVersion].join('|');
  if (G.key !== key) { G.key = key; G.to = mapped(z) ? spaceMap(z) : drawnMap(z); }   // (where to: again only when the rig changes)
  const e = t * t * (3 - 2 * t), now = new Map();
  for (const [f, B] of G.to) { const A = G.from.get(f.id); now.set(f, A && A.length === B.length ? partWay(A, B, e) : B); }
  return now;
}
// Places that share of the way from A to B (where there is no A, at B)
function partWay(A, B, e) {
  const at = new Float32Array(B.length);
  for (let i = 0; i < at.length; i++) at[i] = A[i] > -Infinity ? A[i] + (B[i] - A[i]) * e : B[i];
  return at;
}
// Where the 2D shows each of a fixture's pixels (f._at): where it is drawn (f._pts itself), or, one of a zone mapped from
// space, where in that zone's picture it takes its colour. In several zones, the one on top (they are given from the bottom up);
// the one that shows most of them is where the hand works on it (f._in; null: on its drawing)
function showAt(z, map) {
  for (const f of project.fixtures) {
    const D = f._pts, P = map && map.get(f);
    let A = f._at, k = 0;
    if (!D || (map ? !P : A === D)) continue;
    for (let i = 0; i < D.length; i += 2) {
      if (P ? !(P[i] > -Infinity) : !(D[i] >= z.x && D[i + 1] >= z.y && D[i] < z.x + z.w && D[i + 1] < z.y + z.h)) continue;
      if (A === D) A = f._at = D.slice();
      const from = P || D;
      A[i] = from[i]; A[i + 1] = from[i + 1]; k++;
    }
    if (4 * k >= D.length) f._in = P && mapped(z) ? z : null;
  }
}
// The Fixture Chase and Fixture Colors give each fixture a colour of its own, drawn in the zone's picture where its pixels take
// theirs. Two may take them at the same place: one behind the other seen from the front, strips that meet at a corner, two
// drawn one over the other. So while a zone plays such content each fixture there has points of the picture no other one has:
// all its pixels a few points to a side, too little to be seen in what else the zone plays. (Not where this GPU can't read the
// LEDs zone by zone: mixer.leds)
const BY_FIXTURE = new Set(['chase', 'fxcolor']);
const byFixture = z => mixer.sampling() && (z.layers.some(L => L.on && L.src && BY_FIXTURE.has((srcById(L.src) || {}).kind)) || !!(z._fade && z._fade.own));
// The pixels drawn in a zone, where they are drawn, as spaceMap gives them
function drawnMap(z) {
  const map = new Map();
  for (const f of project.fixtures) {
    const D = f._pts;
    let at = null;
    for (let i = 0; D && i < D.length; i += 2) if (D[i] >= z.x && D[i + 1] >= z.y && D[i] < z.x + z.w && D[i + 1] < z.y + z.h) { if (!at) map.set(f, at = new Float32Array(D.length).fill(NaN)); at[i] = D[i]; at[i + 1] = D[i + 1]; }
  }
  return map;
}
// The pixels of a zone's map by place, in cells of 16 to a side. What it gives is near(x, y, far, f): how far the nearest one is
// from x, y, across or down, whichever is more (far when none is nearer): of another fixture than f, or, with no f, at another place
function cellsIn(z, map) {
  const S = 16, W = Math.ceil(z.w / S), H = Math.ceil(z.h / S), first = new Int32Array(W * H).fill(-1), X = [], Y = [], of = [], next = [];
  for (const [f, P] of map) for (let i = 0; i < P.length; i += 2) if (P[i] > -Infinity) {
    const x = P[i] - z.x, y = P[i + 1] - z.y, c = clamp(y / S | 0, 0, H - 1) * W + clamp(x / S | 0, 0, W - 1);
    next.push(first[c]); first[c] = X.length; X.push(x); Y.push(y); of.push(f);
  }
  return (px, py, far, f) => {
    const x = px - z.x, y = py - z.y, a = x / S | 0, b = y / S | 0;
    for (let r = 0; far > 1 && (r - 1) * S < far && r <= Math.max(W, H); r++) {   // (ring by ring of cells, outwards)
      for (let v = Math.max(0, b - r); v <= Math.min(H - 1, b + r); v++) for (let u = a - r; u <= a + r; u += r && Math.abs(v - b) < r ? 2 * r : 1) {
        if (u >= 0 && u < W) for (let k = first[v * W + u]; k >= 0; k = next[k]) { const d = Math.max(Math.abs(X[k] - x), Math.abs(Y[k] - y)); if (d < far && (f ? of[k] !== f : d > 0)) far = d; }
      }
    }
    return far;
  };
}
// How large the dots of content by fixture are: the space between two as drawn; in a zone mapped from space, between them there
const dotSize = f => Math.max(2, f._pitch || 4);
function stepIn(P) {
  const d = [];
  for (let i = 2, by = 2 * Math.ceil(P.length / 400); i < P.length; i += by) { const l = Math.hypot(P[i] - P[i - 2], P[i + 1] - P[i - 1]); if (l > 0.5) d.push(l); }
  return clamp(d.sort((a, b) => a - b)[d.length >> 1] || 8, 3, 40);
}
// Whether a fixture's dots reach a pixel of another
function crowded(z, map) {
  const near = cellsIn(z, map);
  for (const [f, P] of map) for (let i = 0, r = dotSize(f) / 2 + 1; i < P.length; i += 2) if (P[i] > -Infinity && near(P[i], P[i + 1], r, f) < r) return true;
  return false;
}
let nearBy = null;   // steps to a side, the shortest first
let zoneRoom = new Map();   // how large a dot at each of those points may be, by zone and fixture
function ownPoints(z, map) {
  const FAR = 24, room = new Map();
  if (!nearBy) { nearBy = []; for (let y = -FAR; y <= FAR; y++) for (let x = -FAR; x <= FAR; x++) nearBy.push([x, y]); nearBy.sort((a, b) => Math.hypot(...a) - Math.hypot(...b)); }
  const whose = new Map(), out = (x, y) => x < 0 || y < 0 || x >= z.w || y >= z.h;
  for (const [f, P] of map) {
    const at = [];
    for (let i = 0; i < P.length; i += 2) if (P[i] > -Infinity) { const x = Math.floor(P[i]) - z.x, y = Math.floor(P[i + 1]) - z.y; P[i] = x + z.x + 0.5; P[i + 1] = y + z.y + 0.5; if (!out(x, y)) at.push(x, y); }
    const free = ([dx, dy]) => { for (let i = 0; i < at.length; i += 2) { const x = at[i] + dx, y = at[i + 1] + dy, g = whose.get(y * z.w + x); if (out(x, y) || (g && g !== f)) return false; } return true; };
    const [dx, dy] = nearBy.find(free) || nearBy[0];
    if (dx || dy) for (let i = 0; i < P.length; i++) P[i] += i & 1 ? dy : dx;
    for (let i = 0; i < at.length; i += 2) { const k = (at[i + 1] + dy) * z.w + at[i] + dx; if (!whose.has(k)) whose.set(k, f); }
  }
  // as large as they go without a dot reaching another point, so the picture shows them and each LED still takes its own
  // fixture's colour (several of a fixture's at one point: one dot)
  const near = cellsIn(z, map);
  for (const [f, P] of map) {
    const most = mapped(z) ? stepIn(P) : dotSize(f), D = new Float32Array(P.length / 2), done = new Set();
    for (let i = 0; i < P.length; i += 2) {
      const k = P[i + 1] * 65536 + P[i];
      if (P[i] > -Infinity && !done.has(k)) { done.add(k); D[i >> 1] = Math.min(most, 2 * near(P[i], P[i + 1], most / 2 + 1) - 1); }
    }
    room.set(f, D);
  }
  zoneRoom.set(z.id, room);
}
function freshLayout() { if (geomDirty) rebuildGeometry(); else if (keyOfMaps() !== mapsKey) mapZones(); }
const placesIn = (z, f) => { const m = zoneMaps.get(z.id); return (m ? m.get(f) : f._pts) || NO_PLACES; };
// Whether a fixture's i-th pixel is one of a zone's (P: its places there)
const ledIn = (z, P, i) => (zoneMaps.has(z.id) ? P[2 * i] > -Infinity : P[2 * i] >= z.x && P[2 * i + 1] >= z.y && P[2 * i] < z.x + z.w && P[2 * i + 1] < z.y + z.h);
// Calls fn for each pixel of a fixture that is in a zone, with its place there and its number
function eachIn(z, f, fn) {
  const P = placesIn(z, f), own = zoneMaps.has(z.id);
  for (let i = 0; i < P.length; i += 2) if (own ? P[i] > -Infinity : P[i] >= z.x && P[i] <= z.x + z.w && P[i + 1] >= z.y && P[i + 1] <= z.y + z.h) fn(P[i], P[i + 1], i >> 1);
}
// A zone's map: where its mapping lays the pixels drawn in it (layOut), each fixture as the hand left it there (handAt)
function spaceMap(z) {
  const H = handsOf(z), drawn = H ? Object.keys(H).filter(id => H[id].drawn) : [], key = [geomVersion, z.x, z.y, z.w, z.h, spaceKey(z), ...drawn].join('|');
  if (!z._lay || z._lay.key !== key) z._lay = Object.assign(layOut(z, new Set(drawn)), { key });   // (again only when the rig, the zone or its mapping changes)
  return new Map([...z._lay.map.keys()].map(f => [f, handAt(z, f)]));
}
// The picture a zone's mapping fills: one canvas pixel in from the zone's edges, so no pixel lands outside it
const pictureOf = z => ({ x: z.x + Math.min(1, z.w / 2), y: z.y + Math.min(1, z.h / 2), w: Math.max(0.01, z.w - 2), h: Math.max(0.01, z.h - 2) });
// The zone's picture put onto the pixels drawn in it (one drawn off the canvas counts as at its edge: what 3D adds or
// copies may be sketched there), from where they are in space (f._p3), the picture as large as fits around them. A few of a
// fixture drawn mostly elsewhere, the end of a strip over the zone's edge, don't count for that (strays): they take their
// colour at the picture's edge. Those drawn there by hand (drawn: ids) aren't laid out: they are where they are drawn.
// Back come the places (map), the fixtures whose picture goes round, its left edge on from its right one (round), and with Unroll
// the ones that make each line (lines: by fixture, those of its line)
function layOut(z, drawn) {
  const S = spaceOf(z), W = project.settings.compW, H = project.settings.compH, map = new Map(), laid = new Map(), strays = new Set(), round = new Set(), lines = new Map();
  if (S.map === 'flat') z._eye = { ...waysOf(z), s: 1, x: W / 2, y: H / 2 };   // (with nothing in it: as it is drawn)
  let total = 0, few = 0;
  for (const f of project.fixtures) {
    if (!f._pts) continue;
    const D = f._pts, by = drawn.has(f.id);
    let at = null, k = 0;
    for (let i = 0; i < f._n; i++) {
      const x = clamp(D[2 * i], 0, W - 1), y = clamp(D[2 * i + 1], 0, H - 1);
      if (!(x >= z.x && y >= z.y && x < z.x + z.w && y < z.y + z.h)) continue;
      if (!at) map.set(f, at = new Float32Array(2 * f._n).fill(NaN));
      if (by) { at[2 * i] = D[2 * i]; at[2 * i + 1] = D[2 * i + 1]; } else at[2 * i] = 0;
      k++;
    }
    if (!at || by) continue;
    laid.set(f, at);
    if (!f._p3) f._p3 = fx3(f, D);
    total += k;
    if (2 * k < f._n) { strays.add(f); few += k; }
  }
  const out = { map, round, lines };
  if (!laid.size) return out;
  if (4 * few > total) strays.clear();   // they are what the zone has: they count
  // each of the zone's pixels (all: the strays too): where it is in space, P[j], and its place in the map, at[i]
  const each = (all, fn) => { for (const [f, at] of laid) { const P = f._p3, s = strays.has(f); if (all || !s) for (let i = 0, j = 0; i < at.length; i += 2, j += 3) if (at[i] > -Infinity) fn(P, j, at, i, s); } };
  const { x: X, y: Y, w: IW, h: IH } = pictureOf(z);
  if (S.map === 'flat') {
    // seen straight from a side, as large as fits, in the middle, keeping its proportions
    const { a, b } = z._eye;
    let u0 = Infinity, u1 = -Infinity, v0 = Infinity, v1 = -Infinity;
    each(false, (P, j) => { const u = a[0] * P[j] + a[1] * P[j + 1] + a[2] * P[j + 2], v = b[0] * P[j] + b[1] * P[j + 1] + b[2] * P[j + 2]; if (u < u0) u0 = u; if (u > u1) u1 = u; if (v < v0) v0 = v; if (v > v1) v1 = v; });
    const s = Math.max(u1 - u0, v1 - v0) < 0.5 ? 1 : Math.min(IW / (u1 - u0), IH / (v1 - v0)), x = X + IW / 2 - s * (u0 + u1) / 2, y = Y + IH / 2 - s * (v0 + v1) / 2;   // (a point: as large as it is)
    z._eye = { a, b, s, x, y };
    each(true, (P, j, at, i, stray) => {
      const u = x + s * (a[0] * P[j] + a[1] * P[j + 1] + a[2] * P[j + 2]), v = y + s * (b[0] * P[j] + b[1] * P[j + 1] + b[2] * P[j + 2]);
      at[i] = stray ? clamp(u, X, X + IW) : u; at[i + 1] = stray ? clamp(v, Y, Y + IH) : v;
    });
    return out;
  }
  if (S.map === 'unroll') {   // (unroll.js; the strays have no line of their own: they are at the picture's foot)
    const rows = [], put = low => (f, i, u, v, on, row) => { const at = laid.get(f); if (at[2 * i] > -Infinity) { at[2 * i] = X + u * IW; at[2 * i + 1] = Y + (low ? 1 : v) * IH; } if (!i) { if (on) round.add(f); if (!low) (rows[row] || (rows[row] = [])).push(f); } };
    unroll([...laid.keys()].filter(f => !strays.has(f)), put(false));
    if (strays.size) unroll([...strays], put(true));
    for (const row of rows) for (const f of row) lines.set(f, row);
    return out;
  }
  // round an upright axis: the picture's middle at the front, its two edges meeting at the back, the right way up from outside
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  each(false, (P, j) => { for (let q = 0; q < 3; q++) { const v = P[j + q]; if (v < lo[q]) lo[q] = v; if (v > hi[q]) hi[q] = v; } });
  const c = lo.map((v, q) => (v + hi[q]) / 2), span = hi[1] - lo[1] || 1;
  each(true, (P, j, at, i, stray) => {
    const x = P[j] - c[0], y = P[j + 1] - c[1], z = P[j + 2] - c[2];
    let U = Math.atan2(x, z) / (2 * Math.PI) + 0.5, V = S.map === 'cylinder' ? 1 - (P[j + 1] - lo[1]) / span : Math.acos(clamp(y / (Math.hypot(x, y, z) || 1), -1, 1)) / Math.PI;
    U -= Math.floor(U);
    if (stray) { U = clamp(U, 0, 1); V = clamp(V, 0, 1); }
    at[i] = X + U * IW; at[i + 1] = Y + V * IH;
  });
  for (const f of laid.keys()) round.add(f);
  return out;
}

/* ---------- a zone's mapping, by hand on the canvas ---------- */
// Where the 2D shows a zone's fixtures as its mapping lays them out, one moves, turns and resizes there where in the picture they take
// their colours: never the rig, which stands where the 3D has it. Each mapping keeps what was done to it, Flat for each of its sides,
// so it is as one left it whenever it is back: z.hand[handKey][a fixture's id] = { drawn, turn, own, as, by }, only what there is of
// it, done in this order:
//   drawn: true, it isn't laid out but where it is drawn (one drawn there)
//   turn: moved across where the picture goes round (a column, a ball, a ring of Unroll): out at one edge, in at the other
//   own: turned or resized about its own middle, or that of its line (Unroll): [a, b, c, d], x to a·x + b·y and y to c·x + d·y
//   as: the same about the picture's middle, for several together: what one has put side by side stays so when the rig changes
//   by: how far moved, across and down
// all in widths and heights of the picture, so it goes with the zone when that gets another size (with Flat, whose fixtures keep
// their proportions, what is turned stays as it is)
let handVersion = 0;   // (goes up with each change: the maps are made again)
const ONE2 = [1, 0, 0, 1], HAND = [['own', ONE2], ['as', ONE2], ['by', [0, 0]]];
const HAND_KEYS = ['flat-z', 'flat-x', 'flat-y', 'flat-view', 'cylinder', 'sphere', 'unroll'];
const handKey = z => (z.space ? z.space.map + (z.space.axis ? '-' + z.space.axis : '') : '');
const handsOf = z => (z.hand && z.hand[handKey(z)]) || null;   // (of the mapping it has now)
const handOf = (z, f) => { const H = handsOf(z); return (H && H[f.id]) || null; };
// One of them as it is kept: numbers rounded, nothing that changes nothing; null when nothing is left
function fixHand(e) {
  const out = {};
  if (!isObj(e)) return null;
  if (e.drawn === true) out.drawn = true;
  if (Math.abs(e.turn) < 1e4) { const t = Math.round((e.turn - Math.round(e.turn)) * 1e6) / 1e6; if (Math.abs(t) > 3e-6) out.turn = t; }
  for (const [k, none] of HAND) {
    const v = e[k];
    if (!Array.isArray(v) || v.length !== none.length || !v.every(u => Math.abs(u) < 1e4)) continue;
    const r = v.map(u => (Math.abs(u - Math.round(u)) < 3e-6 ? Math.round(u) : Math.round(u * 1e6) / 1e6));
    if (r.some((u, i) => u !== none[i])) out[k] = r;
  }
  return Object.keys(out).length ? out : null;
}
// All of a zone's, for the fixtures there are
function fixHands(z, fixtures) {
  const out = {}, ids = new Set(fixtures.map(f => String(f.id)));
  for (const k of isObj(z.hand) ? Object.keys(z.hand) : []) {
    const H = HAND_KEYS.includes(k) && isObj(z.hand[k]) ? Object.entries(z.hand[k]).map(([id, e]) => [id, ids.has(id) && fixHand(e)]).filter(o => o[1]) : [];
    if (H.length) out[k] = Object.fromEntries(H);
  }
  if (Object.keys(out).length) z.hand = out; else delete z.hand;
}
const tidyHands = () => { for (const z of project.zones) if (z.hand) fixHands(z, project.fixtures); };   // (some of them deleted)
// What a fixture has in the mapping its zone has now (none: laid out as the others are)
function setHand(z, f, e) {
  const k = handKey(z);
  e = fixHand(e);
  handVersion++;
  if (e) { z.hand = z.hand || {}; (z.hand[k] = z.hand[k] || {})[f.id] = e; return; }
  if (!z.hand || !z.hand[k]) return;
  delete z.hand[k][f.id];
  if (!Object.keys(z.hand[k]).length) delete z.hand[k];
  if (!Object.keys(z.hand).length) delete z.hand;
}
// A copy of a fixture is laid out as that one is, in every mapping
function copyHands(id, to) { for (const z of project.zones) for (const H of Object.values(z.hand || {})) if (H[id]) H[to] = JSON.parse(JSON.stringify(H[id])); handVersion++; }
// Two of those one after the other (B, then A), and where one takes x, y
const mul2 = (A, B) => [A[0] * B[0] + A[1] * B[2], A[0] * B[1] + A[1] * B[3], A[2] * B[0] + A[3] * B[2], A[2] * B[1] + A[3] * B[3]];
const by2 = (A, x, y) => [A[0] * x + A[1] * y, A[2] * x + A[3] * y];
// What was done to a fixture (e), in canvas pixels: its places as laid out, turned (P), its picture's middle (c), as, own, both one after
// the other (T), by, the middle own turns it about (q), and where that is then (Q)
function handIn(z, f, e) {
  const B = pictureOf(z), c = [B.x + B.w / 2, B.y + B.h / 2], r = z.space.map === 'flat' ? 1 : B.w / B.h, px = v => (v ? [v[0], v[1] * r, v[2] / r, v[3]] : ONE2);
  let P = z._lay.map.get(f);
  if (e && e.turn && z._lay.round.has(f)) { P = P.slice(); for (let i = 0; i < P.length; i += 2) { const u = (P[i] - B.x + 1e-3) / B.w + e.turn; P[i] = B.x + (u - Math.floor(u)) * B.w - 1e-3; } }
  const as = px(e && e.as), own = px(e && e.own), by = e && e.by ? [e.by[0] * B.w, e.by[1] * B.h] : [0, 0], b = boxOf2(P), q = [z.space.map === 'unroll' ? c[0] : (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2];
  return { B, c, r, P, as, own, T: mul2(as, own), by, q, Q: by2(as, q[0] - c[0], q[1] - c[1]).map((v, k) => v + c[k] + by[k]) };
}
// Where a fixture's pixels are then
function handAt(z, f) {
  const e = handOf(z, f);
  if (!e) return z._lay.map.get(f).slice();
  const { P, T, q, Q } = handIn(z, f, e), at = new Float32Array(P.length);
  for (let i = 0; i < at.length; i += 2) { const x = P[i] - q[0], y = P[i + 1] - q[1]; at[i] = Q[0] + T[0] * x + T[1] * y; at[i + 1] = Q[1] + T[2] * x + T[3] * y; }
  return at;
}
// A fixture moved, turned or resized there from how it was (e) as M does it on the canvas: [a, b, c, d, x, y], x to a·x + b·y + x and y to
// c·x + d·y + y. alone: by itself, so about its own middle, wherever that comes to be; else as one of several, together
function doByHand(z, f, e, M, alone) {
  if (!z._lay || !z._lay.map.has(f)) return;
  const { B, c, r, as, own, T, by, Q } = handIn(z, f, e), det = as[0] * as[3] - as[1] * as[2], near = (v, u) => Math.abs(v - u) < 1e-6, moved = ONE2.every((v, k) => M[k] === v);
  if (moved && z._lay.round.has(f) && near(Math.abs(T[0]), 1) && near(T[1], 0) && near(T[2], 0)) {   // (as wide as the picture: turned, the way it shows)
    const [x, y] = (e && e.by) || [0, 0], way = z.space.map === 'unroll' ? T : as;
    setHand(z, f, { ...e, turn: ((e && e.turn) || 0) + M[4] * Math.sign(way[0]) / B.w, by: [x, y + M[5] / B.h] });
    return;
  }
  const self = moved || (alone && Math.abs(det) > 1e-9), from = self ? Q : [c[0] + by[0], c[1] + by[1]], to = by2(M, ...from).map((v, k) => v + M[4 + k]);
  const share = v => [v[0], v[1] / r, v[2] * r, v[3]], back = () => [as[3] / det, -as[1] / det, -as[2] / det, as[0] / det];
  setHand(z, f, { ...e, own: share(moved || !self ? own : mul2(mul2(back(), mul2(M, as)), own)), as: share(self ? as : mul2(M, as)),
    by: [(to[0] - from[0] + by[0]) / B.w, (to[1] - from[1] + by[1]) / B.h] });
}
// The middle a fixture turns about by itself, as laid out: several with the same one, a line of Unroll, turn as one
const middleIn = (z, f) => (z._lay && z._lay.map.has(f) ? handIn(z, f, null).q : null);

/* ---------- how Flat sees a zone's fixtures ---------- */
// Its eye (z._eye, worked out with the zone's map): which ways in space are across and down the canvas (a, b), how large a unit is
// there (s) and where space's middle falls (x, y). What one draws there with a tool is put in space through it (ui-draw3.js)
const eyeOf = z => (z && z.space && z.space.map === 'flat' && z._eye) || null;
function waysOf(z) {
  const V = viewOf(z), M = z.space.axis === 'view' ? mulM(axisM('x', V.pitch), axisM('y', -V.yaw)) : null;
  return M ? { a: M.slice(0, 3), b: M.slice(3, 6).map(v => -v) } : z.space.axis === 'x' ? { a: [0, 0, -1], b: [0, -1, 0] } : { a: [1, 0, 0], b: z.space.axis === 'y' ? [0, 0, 1] : [0, -1, 0] };
}
// Where a place in space shows, how far in space so much of the canvas is, and the eye's turn: across, up and towards it
const seenAt = (K, p) => [K.x + K.s * dot3(K.a, p), K.y + K.s * dot3(K.b, p)];
const alongEye = (K, dx, dy) => K.a.map((v, q) => (v * dx + K.b[q] * dy) / K.s);
function eyeM(K) { const up = K.b.map(v => -v); return [...K.a, ...up, ...v3.cross(K.a, up)]; }

/* ---------- runs: fixtures end to end on a controller's outputs ---------- */
// Fixtures joined end to end in space (strips of a cube, a truss) split into runs, one per output, each continuous
// where they meet, on as few outputs as their pixels need and as even as can be (cap: the pixels an output takes, or a list
// of what each does). A run for each output comes back, empty where one isn't needed.
// Walks are tried at random from corner to corner, a run growing while it stays within its share; with that many
// outputs the first walk that covers everything continuously wins, else one more output is tried, else the one with
// the fewest jumps and the shortest cables between them (joinRuns). Each step: { f, flip } (flip: the data comes in at its
// other end). Ends closer than tol are one corner. No fewer runs are looked for than there can be (least): each part joined
// together takes one, or one for every two of its corners where an odd number of ends meet
function suggestRuns(list, outs, cap = Infinity, tries = 3000) {
  const caps = Array.isArray(cap) ? cap : Array(Math.max(1, outs)).fill(cap), most = Math.max(...caps);
  outs = caps.length;
  const P3 = list.map(f => f._p3 || fx3(f, f._pts));
  const ends = P3.map(P => { const n = P.length / 3; return [[P[0], P[1], P[2]], [P[3 * n - 3], P[3 * n - 2], P[3 * n - 1]]]; });
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), mid = P3.map(P => { const k = 3 * (P.length / 6 | 0); return [P[k], P[k + 1], P[k + 2]]; });
  // how long each is, about; a closed one (a ring, a frame) has both its ends at one place, a pixel apart, and so has a dot;
  // a matrix goes in where its first pixel is: none of these is ever turned
  const long = ends.map(([a, b], i) => dist(a, mid[i]) + dist(mid[i], b)), closed = ends.map(([a, b], i) => list[i].type === 'matrix' || dist(a, b) <= long[i] * 0.05);
  const lens = ends.map(([a, b]) => dist(a, b)).filter((v, i) => v > 0 && !closed[i]).sort((a, b) => a - b);
  const tol = Math.max(1, (lens[lens.length >> 1] || 10) * 0.05), corners = [];
  const cornerOf = p => {
    let k = corners.findIndex(c => dist(c, p) <= tol);
    if (k < 0) { corners.push(p); k = corners.length - 1; }
    return k;
  };
  const E = ends.map(([a, b], i) => { const c = cornerOf(a); return [c, closed[i] ? c : cornerOf(b)]; }), adj = corners.map(() => []);
  E.forEach(([a, b], i) => { adj[a].push(i); if (b !== a) adj[b].push(i); });
  const part = corners.map((_, c) => c), root = c => { while (part[c] !== c) c = part[c] = part[part[c]]; return c; }, ends2 = corners.map(() => 0), odd = new Map();
  for (const [a, b] of E) { ends2[a]++; ends2[b]++; part[root(a)] = root(b); }
  corners.forEach((_, c) => odd.set(root(c), (odd.get(root(c)) || 0) + ends2[c] % 2));
  const least = [...odd.values()].reduce((n, o) => n + Math.max(1, o / 2), 0);
  const m = list.length, px = list.map(f => Math.min(f._n || pixelCount(f), most)), total = px.reduce((a, v) => a + v, 0);
  const pick = a => a[Math.floor(Math.random() * a.length)];
  // where many meet at one place (a sphere's poles, the top of a cone), the one that comes back beside the last one
  const beside = (opts, last) => {
    let to = null, d = long[last] * 0.4;
    for (const i of opts) { const v = dist(mid[i], mid[last]); if (v < d * 0.99) { d = v; to = i; } }
    return to === null ? pick(opts) : to;
  };
  // (tidy, the first tries: the first of them first, then beside the last; the others at random, as those find the fewest)
  const walk = (limit, tidy) => {
    const free = new Set(E.map((_, i) => i)), meet = adj.map(l => l.length), runs = [];
    let last = -1;
    while (free.size) {
      // a run starts where fewest free fixtures meet (an open end), else anywhere
      let low = Infinity, starts = [];
      for (const i of free) for (const c of E[i]) { const d = meet[c]; if (d < low) { low = d; starts = [c]; } else if (d === low) starts.push(c); }
      let c = tidy ? starts[0] : pick(starts), run = [], sum = 0;
      for (;;) {
        const opts = adj[c].filter(i => free.has(i) && (!run.length || sum + px[i] <= limit));
        if (!opts.length) break;
        const i = !tidy ? pick(opts) : last < 0 ? opts[0] : beside(opts, last), flip = E[i][1] === c && E[i][0] !== c;
        free.delete(i); for (const e of new Set(E[i])) meet[e]--; run.push({ i, flip }); sum += px[i]; c = E[i][flip ? 0 : 1]; last = i;
      }
      runs.push(run);
    }
    return runs;
  };
  const at = E.map(([a, b]) => [corners[a], corners[b]]), done = J => J.runs.map(r => r.map(s => ({ f: list[s.i], flip: s.flip && !closed[s.i] })));
  // fewer runs than outputs: on the ones that take most, the first of them when they are the same
  const join = runs => { const use = caps.map((_, o) => o).sort((a, b) => (caps[b] > caps[a]) - (caps[b] < caps[a]) || a - b).slice(0, runs.length).sort((a, b) => a - b), J = joinRuns(runs, at, px, use.map(o => caps[o])); return { cost: J.cost, runs: caps.map((_, o) => J.runs[use.indexOf(o)] || []) }; };
  // the ways found with the fewest runs so far; with more runs than outputs a few, each another one, are compared by their cables
  let ways = [], score = Infinity, same = 0;
  const seen = new Set(), another = runs => { const k = runs.map(r => { const a = r.map(s => s.i); return (a[0] > a[a.length - 1] ? a.reverse() : a).join(); }).sort().join(' '); return !seen.has(k) && !!seen.add(k); };
  const shortest = () => done(ways.map(join).reduce((a, b) => (b.cost < a.cost * 0.99 ? b : a)));
  let need = 1;   // (as many outputs as the pixels fill, the largest ones first)
  for (let big = caps.slice().sort((a, b) => b - a), sum = big[0]; need < outs && sum < total; need++) sum += big[need];
  const first = clamp(Math.max(need, least), 1, outs), per = Math.max(200, Math.floor(tries / (outs - first + 1)));
  for (let k = first; k <= outs && m; k++) {
    // a run's share: as even as the pixels allow, a little over so the walk can find it, never past what an output takes
    // (a fixture longer than that is a run of its own)
    const limit = Math.min(most, Math.ceil(total / k * 1.2));
    for (let n = 0; n < per; n++) {
      const runs = walk(limit, n < 20), now = Math.max(0, runs.length - outs) * 1e6 + Math.max(0, runs.length - k) * 1e3 + k;
      if (now < score) { score = now; ways = []; same = 0; seen.clear(); }
      if (now === score && ways.length < 10) { if (another(runs)) ways.push(runs); else same++; }
      if (runs.length > Math.max(k, least)) continue;
      if (runs.length <= outs) return done(join(runs));
      if (ways.length >= 10 || same >= 20 || runs.length === m) return shortest();   // (nothing touches: there is only this way)
    }
  }
  return ways.length ? shortest() : caps.map(() => []);
}
// Runs in the order of a cable through all of them, each going on to the nearest end of another (arches, rings or tubes, that
// don't touch), and that line cut into as many parts as there are outputs: where its cables are longest, so that each part has
// about as many pixels and none more than its output takes (caps). ends: where each fixture's data comes in and goes out; px:
// its pixels. With them how much cable is left between them (cost), to choose among several ways. Of two ways within 1% the
// one in the order given is taken, data coming in at the first one's own beginning
function joinRuns(runs, ends, px, caps) {
  const first = r => Math.min(...r.map(s => s.i)), turned = r => r.slice().reverse().map(s => ({ i: s.i, flip: !s.flip }));
  const R = runs.map(r => (r.length === 1 && r[0].flip ? turned(r) : r)).sort((a, b) => first(a) - first(b)), n = R.length;
  const P = R.map(r => { const a = r[0], b = r[r.length - 1]; return [ends[a.i][+a.flip], ends[b.i][+!b.flip]]; }), load = R.map(r => r.reduce((a, s) => a + px[s.i], 0));
  // a line: [which run, 1 when gone through from its end]
  const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), start = ([k, t]) => P[k][t], end = ([k, t]) => P[k][1 - t];
  const cable = L => L.reduce((a, q, i) => a + (i ? far(end(L[i - 1]), start(q)) : 0), 0), back = L => L.map(([k, t]) => [k, 1 - t]);
  const nearest = (ks, q) => {
    const L = [q], rest = ks.filter(k => k !== q[0]);
    while (rest.length) {
      const p = end(L[L.length - 1]); let at = 0, turn = 0, d = Infinity;
      for (let j = 0; j < rest.length; j++) for (let t = 0; t < 2; t++) { const v = far(p, P[rest[j]][t]); if (v < d * 0.99 - 1e-6) { d = v; at = j; turn = t; } }
      L.push([rest[at], turn]); rest.splice(at, 1);
    }
    return L;
  };
  // a stretch of it turned round, while that makes its cables shorter
  const better = L => {
    const N = L.length, reach = N > 60 ? 30 : N;
    for (let pass = 0, again = true; again && pass < 30; pass++) {
      again = false;
      for (let a = 0; a < N; a++) for (let b = a; b < Math.min(N, a + reach); b++) {
        const A = a ? end(L[a - 1]) : null, B = b < N - 1 ? start(L[b + 1]) : null;
        const was = (A ? far(A, start(L[a])) : 0) + (B ? far(end(L[b]), B) : 0), now = (A ? far(A, end(L[b])) : 0) + (B ? far(start(L[a]), B) : 0);
        if (now < was * 0.99 - 1e-6) { L.splice(a, b - a + 1, ...back(L.slice(a, b + 1).reverse())); again = true; }
      }
    }
    return L;
  };
  // the shortest line through some of them, found from a few places: the first one, and the ones furthest along each axis
  const line = ks => {
    const tips = ks.length > 300 ? [ks[0]] : ks.length > 12 ? [ks[0], ...[0, 1, 2].flatMap(q => [1, -1].map(w => ks.reduce((m, k) => (P[k][0][q] * w > P[m][0][q] * w ? k : m))))] : ks;
    let to = null, len = Infinity;
    for (const k of new Set(tips)) for (const t of [0, 1]) { const L = better(nearest(ks, [k, t])), v = cable(L); if (!to || v < len * 0.99 - 1e-6) { len = v; to = L; } }
    return to;
  };
  let L = line(R.map((_, k) => k));
  if (L.findIndex(q => q[0] === 0) > (n - 1) / 2) L = back(L.reverse());
  // cut: best[o][j], the least it costs to have the first j of them on o outputs, and where the last of those begins
  const K = Math.min(caps.length, n), mean = load.reduce((a, v) => a + v, 0) / K, gap = L.slice(1).map((q, i) => far(end(L[i]), start(q)));
  const some = 10 * gap.reduce((a, v) => a + v, 0) / Math.max(1, n - 1) || 1, best = [[0].concat(Array(n).fill(Infinity))], from = [[]];
  for (let o = 1; o <= K; o++) {
    best.push(Array(n + 1).fill(Infinity)); from.push([]);
    for (let j = o; j <= n; j++) for (let i = j - 1, w = 0, sum = 0; i >= o - 1; i--) {
      sum += load[L[i][0]]; if (i < j - 1) w += gap[i];
      if (i < j - 1 && sum > mean * 2.5) break;
      const v = best[o - 1][i] + w + some * ((sum - mean) / mean) ** 2 + Math.max(0, sum - caps[o - 1]) * 1e6 + some * 1e-6 * o * sum;
      if (v < best[o][j]) { best[o][j] = v; from[o][j] = i; }
    }
  }
  // each part by itself again, as its line needn't go on to the next one; in the order given, when every output takes as much
  const out = [], least = G => Math.min(...G.map(q => q[0]));
  for (let o = K, j = n; o; j = from[o--][j]) { const G = L.slice(from[o][j], j), own = line(G.map(q => q[0]).sort((a, b) => a - b)); out.unshift(cable(own) <= cable(G) * 1.01 + 1e-3 ? own : G); }
  if (caps.every(v => v === caps[0])) out.sort((a, b) => least(a) - least(b));
  return { runs: out.map(G => G.flatMap(([k, t]) => (t ? turned(R[k]) : R[k]))), cost: out.reduce((a, G, o) => a + cable(G) + Math.max(0, G.reduce((b, q) => b + load[q[0]], 0) - caps[o]) * 1e6, 0) };
}
