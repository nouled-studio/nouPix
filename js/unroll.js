// nouPix · js/unroll.js
// The Unroll mapping (3D): every ring, arc and strip of a zone pulled straight into a line of its picture, one under the other,
// from the first of them to the last (from the front to the back, or from the top down where the rings lie level). Across goes
// round each of them, evenly by length and all the same way round, whatever way their data goes; down goes through them. So a
// white bar that moves across turns every ring at once, and one that moves down runs through the tunnel. Arms round a middle (a
// wheel, a star, an umbrella) go from the middle outwards, one after the other round it: across, a ring that grows, and down, the
// hand of a clock. Uses util, geometry and space.

/* ---------- which fixtures make one line ---------- */
const ledAt = (f, i) => [f._p3[3 * i], f._p3[3 * i + 1], f._p3[3 * i + 2]];
// Whether n places, so long from the first to the last, come back to where they began
const goesRound = (long, n, a, b) => n > 3 && v3.far(a, b) < 1.6 * long / (n - 1);
// Strips that go on one into another, end to end, as runs: the fixtures in order (parts: f, back when its last pixel comes first) and
// whether the last goes on into the first (round). An end goes on into the nearest one, and that one into it, where they meet at a
// corner, but not side by side, as two strips along each other are; or where they face each other over a gap, up to a quarter of their
// length. Not where others are as near (the corner of a cube), nor where its own other end is nearer: a ring open at a side
function joinedRuns(list) {
  const long = list.map(f => { let l = 0; for (let k = 1; k < f._n; k++) l += stepOf3(f._p3, k); return l; });
  const usual = long.slice().sort((a, b) => a - b)[long.length >> 1] || 0, touch = Math.max(1, usual / 10), near = grid3(Math.max(touch, usual / 4));
  const E = list.flatMap((f, k) => [[0, 1], [f._n - 1, f._n - 2]].map(([a, b]) => ({ p: ledAt(f, a), out: v3.unit(v3.sub(ledAt(f, a), ledAt(f, b))), long: long[k] })));
  const next = new Int32Array(E.length).fill(-1), open = [];
  list.forEach((f, k) => { const a = 2 * k, b = a + 1; if (closed3(f) || goesRound(long[k], f._n, E[a].p, E[b].p)) { next[a] = b; next[b] = a; } else open.push(a, b); });
  for (const e of open) near.add(E[e].p, e);
  const onFrom = e => {
    let best = -1, d1 = Infinity, d2 = Infinity;
    for (const g of near.at(E[e].p)) {
      const A = E[e], B = E[g], d = v3.far(A.p, B.p);
      if (g === e || d >= d2 || 4 * d > Math.min(usual, A.long, B.long)) continue;
      const way = v3.sub(B.p, A.p), k = 0.7 * d;
      if (d > touch ? v3.dot(way, A.out) < k || v3.dot(way, B.out) > -k : v3.dot(A.out, B.out) > 0.95) continue;
      if (d < d1) { d2 = d1; d1 = d; best = g; } else d2 = d;
    }
    return d2 > 2 * d1 + usual / 100 && !(best >> 1 === e >> 1 && 20 * d1 > E[e].long) ? best : -1;
  };
  const on = new Map(open.map(e => [e, onFrom(e)]));
  for (const [e, g] of on) if (g >= 0 && on.get(g) === e) next[e] = g;
  const seen = new Set(), runs = [], walk = e => {   // in at the end e, and on from each fixture's other end
    const parts = [];
    while (e >= 0 && !seen.has(e >> 1)) { seen.add(e >> 1); parts.push({ f: list[e >> 1], back: !!(e & 1) }); e = next[e ^ 1]; }
    runs.push({ parts, round: e >= 0 });
  };
  next.forEach((g, e) => { if (g < 0 && !seen.has(e >> 1)) walk(e); });
  list.forEach((_, k) => { if (!seen.has(k)) walk(2 * k); });
  return runs;
}
// Dots make rings, arcs and rows too: those at one level (down: the way from one to the next), from the one furthest out, each
// going on to the nearest one left
function dotRuns(dots, down) {
  const at = dots.map(f => ledAt(f, 0)), level = levelsOf(at.map(p => v3.dot(p, down)), sizeOf3(at) / 50), sets = [];
  level.forEach((k, i) => (sets[k] || (sets[k] = [])).push(i));
  return sets.map(left => {
    const { lo, hi } = boxOf3(left.map(i => at[i])), order = [];
    let from = v3.to(lo, hi, 0.5), long = 0;
    while (left.length) {
      let best = 0;
      if (!order.length || left.length < 400) left.forEach((i, j) => { const a = v3.far(at[i], from), b = v3.far(at[left[best]], from); if (order.length ? a < b : a > b) best = j; });
      const i = left.splice(best, 1)[0];
      if (order.length) long += v3.far(at[i], from);
      from = at[i]; order.push(i);
    }
    return { parts: order.map(i => ({ f: dots[i], back: false })), round: goesRound(long, order.length, at[order[0]], from) };
  });
}
const sizeOf3 = pts => { const { lo, hi } = boxOf3(pts); return pts.length ? Math.max(...v3.sub(hi, lo)) : 0; };
// Numbers by level, from the lowest, 0: those no further than tol from the next are at one
function levelsOf(v, tol) {
  const by = v.map((_, i) => i).sort((a, b) => v[a] - v[b]), out = [];
  let k = 0;
  by.forEach((i, j) => { if (j && v[i] - v[by[j - 1]] > Math.max(0.5, tol)) k++; out[i] = k; });
  return out;
}

/* ---------- which way each line goes ---------- */
// For rings whose planes n goes through: the way from one to the next (down: to the back, downwards or to the right, whichever n is
// most), what is in the middle of each one's line (mid: its top; lying level, its front) and which way the line goes there (right).
// As for one who walks through them or, where they lie level, stands before them
function ringWays(n) {
  const k = [2, 1, 0].reduce((a, q) => (Math.abs(n[q]) > Math.abs(n[a]) + 1e-6 ? q : a)), level = k === 1, s = (k ? -1 : 1) * (Math.sign(n[k]) || 1);
  const down = v3.unit(n.map(v => v * s)), up = level ? [0, 0, 1] : [0, 1, 0], mid = v3.unit(v3.sub(up, down.map(v => v * v3.dot(up, down))));
  return { down, mid, right: level ? v3.cross(mid, down) : v3.cross(down, mid) };
}
// Whether what goes along e goes forward there: from left to right; upright, from the top down; or else on through the rings
const forward = (e, W) => [v3.dot(e, W.right), -v3.dot(e, W.mid), v3.dot(e, W.down)].reduce((a, v) => (Math.abs(v) > 1.001 * Math.abs(a) ? v : a)) >= 0;
// A run measured: its pixels in space, in order (q), how far along it each is (s), how long it is, closed up when it goes round (long), its
// middle (c), from its first pixel to its last (chord), and the way through what it goes round, as long as that is large (n), when it
// goes round something (bent)
function measureRun(r) {
  const m = r.parts.reduce((a, { f }) => a + f._n, 0), Q = new Float64Array(3 * m), S = new Float64Array(m), lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  let j = 0, L = 0, x = 0, y = 0, z = 0;
  for (const { f, back } of r.parts) for (let i = 0, P = f._p3; i < f._n; i++, j++) {
    const k = 3 * (back ? f._n - 1 - i : i), o = 3 * j;
    for (let q = 0; q < 3; q++) { const v = Q[o + q] = P[k + q]; if (v < lo[q]) lo[q] = v; if (v > hi[q]) hi[q] = v; }
    if (!j) continue;
    S[j] = L += stepOf3(Q, j);
    const a = Q[o - 3] - Q[0], b = Q[o - 2] - Q[1], c = Q[o - 1] - Q[2], d = Q[o] - Q[0], e = Q[o + 1] - Q[1], g = Q[o + 2] - Q[2];
    x += (b * g - c * e) / 2; y += (c * d - a * g) / 2; z += (a * e - b * d) / 2;
  }
  const chord = [0, 1, 2].map(q => Q[3 * m - 3 + q] - Q[q]), n = [x, y, z];
  return Object.assign(r, { q: Q, s: S, n, chord, c: v3.to(lo, hi, 0.5), long: r.round ? L + v3.len(chord) : L, bent: v3.len(n) > 0.01 * L * L });
}
// How far along its line each pixel of a run is, 0 to 1 (G: the ways of the whole rig, for a straight one)
function alongRun(r, G) {
  const { q: Q, s: S, long: L, c } = r, m = S.length, W = r.bent ? ringWays(r.n) : G;
  if (!(L > 0)) return S.fill(0.5);
  // what goes round, or nearly: every ring the same way. An arc or a strip: from left to right, from its one end to the other, or,
  // one of a hub's arms, outwards
  const ahead = r.round || nearlyRound(r) ? v3.dot(r.n, v3.cross(W.mid, W.right)) >= 0 : r.hub ? r.out : forward(r.chord, W);
  if (!r.round) return S.map(s => (ahead ? s / L : 1 - s / L));
  // a ring is cut open under its middle, at its lowest there (lying level, at its back)
  const on = (i, way) => (Q[3 * i] - c[0]) * way[0] + (Q[3 * i + 1] - c[1]) * way[1] + (Q[3 * i + 2] - c[2]) * way[2];
  let low = Infinity, cut = 0;
  for (let i = 0; i < m; i++) {
    const k = (i + 1) % m, a = on(i, W.right), b = on(k, W.right);
    if ((a > 0) === (b > 0)) continue;
    const t = a / (a - b), y = on(i, W.mid) * (1 - t) + on(k, W.mid) * t;
    if (y < low) { low = y; cut = S[i] + t * ((k ? S[k] : L) - S[i]); }
  }
  return S.map(s => { const u = (ahead ? s - cut : cut - s) / L; return u - Math.floor(u); });
}

/* ---------- arms round a middle ---------- */
const nearlyRound = r => r.bent && v3.len(r.chord) < r.long / 4;
// Arcs and strips that go out from one place in all directions (a wheel's spokes, a star, a fan, an umbrella's ribs, the rays round a
// ring): at least three, whose lines all pass close to it, itself in none of them, and hardly any other strip among them (three edges
// of a cube meet at each of its corners). Each one gets its hub, whether its first pixel is the one towards the middle (out) and its
// turn, the order they come in round it. Found where the lines of most of them pass, on a grid, then as close to all of them as can be
function findHubs(runs) {
  const arms = runs.filter(r => !r.round && r.long > 0 && !nearlyRound(r)).map(r => { const l = v3.len(r.chord); return { r, l, d: v3.unit(r.chord), m: [0, 1, 2].map(q => r.q[q] + r.chord[q] / 2) }; }).filter(o => o.l > 0);
  if (arms.length < 3 || !crossing(arms)) return;
  const goes = (o, c) => { const w = v3.sub(o.m, c), l = v3.len(w), k = v3.dot(o.d, w); return l >= 0.4 * o.l && Math.abs(k) >= 0.8 * l ? Math.sign(k) : 0; };   // (1 outwards, -1 inwards, 0 not one)
  // those that go from there or to it, without what is much further off: another wheel's
  const about = (list, c) => { const on = list.filter(o => goes(o, c)), far = on.map(o => v3.far(o.m, c)), near = 2.5 * (far.slice().sort((a, b) => a - b)[2] || 0); return on.filter((_, i) => far[i] <= near); };
  // each one's line beyond its two ends, up to four times as long as it is
  const size = arms.map(o => o.l).sort((a, b) => a - b)[arms.length >> 1] / 2, at = grid3(size);
  arms.forEach((o, i) => { for (const s of [-1, 1]) for (let t = 0.4 * o.l; t < 4 * o.l; t += 0.7 * size) at.add(o.m.map((v, q) => v + s * t * o.d[q] + 0.37 * size), i); });   // (moved a little: a middle at a round number isn't on the edge of a cell)
  let missed = 0;
  for (const cell of at.most(3)) {
    const list = [...new Set(at.at(cell.p))].map(i => arms[i]).filter(o => !o.r.hub);
    if (list.length < 3) continue;
    let c = cell.p.map(v => v - 0.37 * size), H = [];
    for (let k = 0; k < 4 && c; k++) { H = about(list, c); if (k < 3) c = H.length > 2 && crossing(H); }
    if (!c || H.length < 3 || !isHub(H, c)) { if (++missed > 40) break; continue; }
    turnsRound(H, c, H.map(o => o.d.map(v => v * goes(o, c))));
  }
  function isHub(H, c) {
    const out = H.map(o => o.d.map(v => v * goes(o, c))), ends = H.map((o, k) => [-1, 1].map(s => v3.far(c, o.m.map((v, q) => v + s * out[k][q] * o.l / 2))));
    const spread = v3.len([0, 1, 2].map(q => out.reduce((a, d) => a + d[q], 0))) / out.length, meet = Math.max(...ends.map(e => e[0])) < 0.3 * Math.min(...ends.map(e => e[1])), reach = 1.3 * Math.max(...ends.map(e => e[1]));
    return spread < (meet ? 0.97 : 0.85) && H.length >= 0.75 * arms.filter(o => v3.far(o.m, c) < reach).length;
  }
}
// The place closest to the lines some arms are on (null: they are side by side)
function crossing(arms) {
  let a = 0, b = 0, c = 0, d = 0, e = 0, f = 0, x = 0, y = 0, z = 0;
  for (const { d: [i, j, k], m: [p, q, r] } of arms) {
    const w = i * p + j * q + k * r;
    a += 1 - i * i; b -= i * j; c -= i * k; d += 1 - j * j; e -= j * k; f += 1 - k * k; x += p - w * i; y += q - w * j; z += r - w * k;
  }
  const A = d * f - e * e, B = c * e - b * f, C = b * e - c * d, det = a * A + b * B + c * C;
  return det > 1e-4 * arms.length ** 3 ? [(A * x + B * y + C * z) / det, (B * x + (a * f - c * c) * y + (b * c - a * e) * z) / det, (C * x + (b * c - a * e) * y + (a * d - b * b) * z) / det] : null;
}
// A hub's arms in the order they come round its middle, c (out: which way each goes): from its top, clockwise as seen from the front, or, where it
// lies level, from its front, as rings go; a fan, from its first to its last
function turnsRound(arms, c, out) {
  const n = out.length, mean = [0, 1, 2].map(q => out.reduce((a, d) => a + d[q], 0) / n), flat = out.map(d => v3.sub(d, mean));
  let axis = [0, 0, 0];
  for (let i = 0, by = Math.max(1, n >> 2); i < n; i++) { const w = v3.cross(flat[i], flat[(i + by) % n]), s = v3.dot(w, axis) < 0 ? -1 : 1; axis = axis.map((v, q) => v + s * w[q]); }
  const W = ringWays(v3.len(axis) > 1e-6 ? axis : [0, 0, 1]), at = flat.map(d => Math.atan2(v3.dot(d, W.right), v3.dot(d, W.mid))), by = at.map((_, i) => i).sort((a, b) => at[a] - at[b]);
  const gaps = by.map((i, k) => (k ? at[i] - at[by[k - 1]] : at[i] - at[by[n - 1]] + 2 * Math.PI)), usual = gaps.slice().sort((a, b) => a - b)[n >> 1], widest = gaps.indexOf(Math.max(...gaps));
  const from = gaps[widest] > 3 * usual && gaps[widest] > 0.7 ? at[by[widest]] - 1e-6 : -Math.min(0.1, usual / 4), long = Math.max(...arms.map(o => o.r.long)), hub = {};
  arms.forEach((o, i) => { const t = at[i] - from; Object.assign(o.r, { hub, out: v3.dot(out[i], o.d) > 0, turn: t - 2 * Math.PI * Math.floor(t / (2 * Math.PI)), c, rank: long }); });
}

/* ---------- all of them ---------- */
// put(f, i, u, v, on, row) for each pixel of these fixtures: how far across the picture it is and how far down, 0 to 1, whether its line
// goes round, on from its end to its start, and which line it is, from the first
function unroll(list, put) {
  const runs = joinedRuns(list.filter(f => f._n > 1 && f.type !== 'matrix')).map(measureRun), dots = list.filter(f => f._n === 1);
  // the way through the rig: through its rings, the larger ones saying more; of dots only, the one they stand in the fewest levels along
  let way = [0, 0, 0];
  for (const r of runs.filter(r => r.bent).sort((a, b) => v3.len(b.n) - v3.len(a.n))) { const s = v3.dot(r.n, way) < 0 ? -1 : 1; way = way.map((v, q) => v + s * r.n[q]); }
  if (!v3.len(way)) {
    const at = dots.map(f => ledAt(f, 0)), levels = w => levelsOf(at.map(p => v3.dot(p, w)), sizeOf3(at) / 50).reduce((a, k) => Math.max(a, k), 0);
    way = runs.length || dots.length < 3 ? [0, 0, 1] : [[0, 0, 1], [0, 1, 0], [1, 0, 0]].reduce((a, w) => (levels(w) < levels(a) ? w : a));
  }
  const G = ringWays(way);
  findHubs(runs);
  runs.push(...dotRuns(dots, G.down).map(measureRun));
  for (const f of list) if (f._n > 1 && f.type === 'matrix') runs.push({ matrix: f, long: 0, c: placeOf3(f, f.cx, f.cy) });
  // one under the other: by how far through the rig they are; those as far, from left to right, then from the top down, then the longest
  // first; a hub's arms where the hub is, one after the other round it
  const tol = sizeOf3(runs.map(r => r.c)) / 200, by = [G.down, G.right, G.mid.map(v => -v)].map(w => levelsOf(runs.map(r => v3.dot(r.c, w)), tol));
  const order = runs.map((_, i) => i).sort((a, b) => by[0][a] - by[0][b] || by[1][a] - by[1][b] || by[2][a] - by[2][b] || v3.dot(v3.sub(runs[a].c, runs[b].c), G.down) || (runs[b].rank || runs[b].long) - (runs[a].rank || runs[a].long) || (runs[a].hub && runs[a].hub === runs[b].hub ? runs[a].turn - runs[b].turn : 0));
  order.forEach((k, row) => {
    const r = runs[k], v = (row + 0.5) / runs.length;
    if (r.matrix) { matrixLine(r.matrix, G, (i, u, d) => put(r.matrix, i, u, v + 0.8 * d / runs.length, false, row)); return; }
    const U = alongRun(r, G);
    let j = 0;
    for (const { f, back } of r.parts) for (let i = 0; i < f._n; i++, j++) put(f, back ? f._n - 1 - i : i, U[j], v, r.round, row);
  });
}
// A matrix stays the picture it is, as wide as the lines and as high as one of them: fn(i, how far across, 0 to 1, how far down, -0.5 to 0.5)
function matrixLine(f, G, fn) {
  const C = matrixCorners(f).map(p => placeOf3(f, ...p)), c = v3.to(C[0], C[2], 0.5), sides = [v3.sub(C[1], C[0]), v3.sub(C[3], C[0])];
  if (Math.abs(v3.dot(sides[1], G.right)) > Math.abs(v3.dot(sides[0], G.right)) + 1e-6) sides.reverse();
  const [x, y] = sides.map(e => { const l = v3.dot(e, e) || 1, s = forward(e, G) ? 1 : -1; return e.map(v => s * v / l); });
  for (let i = 0; i < f._n; i++) { const p = v3.sub(ledAt(f, i), c); fn(i, clamp(v3.dot(p, x) + 0.5, 0, 1), clamp(v3.dot(p, y), -0.5, 0.5)); }
}
