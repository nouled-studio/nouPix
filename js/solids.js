// nouPix · js/solids.js
// What the solid pieces of a 3D model stand for (import3d.js). 3D artists draw an LED bar as a box, a neon as a bent tube,
// a pixel as a small ball: what lights is the line along its middle, or its middle, not its edges. A mesh is split into
// the pieces that hold together (`meshPieces`); a long thin one, straight or bent, open or a ring, of any cross-section, is
// a strip along its middle (`middleLine`); a flat one (a panel, a letter cut out of a sheet) its outline, once
// (`flatFaces`); small ones that come in numbers are dots, any other keeps the edges where its faces fold (import3d.js).
// Nothing of the page in it, so it runs on made-up meshes in tests.

const v3 = { sub: (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]], dot: (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], cross: (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]],
  len: a => Math.hypot(a[0], a[1], a[2]), to: (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k, a[2] + (b[2] - a[2]) * k], unit: a => { const l = Math.hypot(a[0], a[1], a[2]) || 1; return [a[0] / l, a[1] / l, a[2] / l]; }, far: (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) };

// The edge between two places of n, whichever way it goes, as one number
const edgeOf = (a, b, n) => (a < b ? a * n + b : b * n + a);
// Points at the same place are one (a mesh repeats them per face): id, each point's place; at, the places
function weldPoints(pts) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const p of pts) for (let q = 0; q < 3; q++) { if (p[q] < lo[q]) lo[q] = p[q]; if (p[q] > hi[q]) hi[q] = p[q]; }
  const eps = Math.max(1e-12, Math.max(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) * 1e-6), seen = new Map(), at = [], id = new Int32Array(pts.length);
  pts.forEach((p, i) => {
    const k = Math.round((p[0] - lo[0]) / eps) + ',' + Math.round((p[1] - lo[1]) / eps) + ',' + Math.round((p[2] - lo[2]) / eps);
    let j = seen.get(k);
    if (j === undefined) { j = at.length; seen.set(k, j); at.push(p); }
    id[i] = j;
  });
  return { id, at };
}
// The pieces of a mesh that hold together, the faces of each, as places. Two faces hold together by an edge that is only
// theirs: solids that touch, sharing corners or an edge, are pieces of their own; a face drawn twice (once for each side)
// counts once
function meshPieces(faces, id) {
  const list = [], twice = new Set(), by = new Map(), n0 = id.reduce((a, b) => Math.max(a, b), 0) + 1;
  for (const f of faces) {
    const g = f.map(i => id[i]).filter((v, i, a) => v !== a[(i + 1) % a.length]), k = g.slice().sort((a, b) => a - b).join();
    if (g.length < 3 || twice.has(k)) continue;
    twice.add(k); list.push(g);
  }
  const up = Int32Array.from(list, (_, i) => i), top = i => { while (up[i] !== i) { up[i] = up[up[i]]; i = up[i]; } return i; };
  list.forEach((g, n) => { for (let i = 0; i < g.length; i++) { const a = g[i], b = g[(i + 1) % g.length], k = edgeOf(a, b, n0), e = by.get(k); if (e) e.push(n); else by.set(k, [n]); } });
  for (const e of by.values()) if (e.length === 2) up[top(e[0])] = top(e[1]);
  const out = new Map();
  list.forEach((g, n) => { const k = top(n); if (!out.has(k)) out.set(k, { faces: [] }); out.get(k).faces.push(g); });
  return [...out.values()];
}
// The neighbours of each of n places joined by triangles: those of v are to[from[v]] up to to[from[v + 1]], each as far
// away as len says
function meshLinks(tris, P) {
  const n = P.length, keys = new Float64Array(tris.length * 3);
  tris.forEach(([a, b, c], i) => { keys[3 * i] = edgeOf(a, b, n); keys[3 * i + 1] = edgeOf(b, c, n); keys[3 * i + 2] = edgeOf(c, a, n); });
  keys.sort();
  const from = new Int32Array(n + 1), each = fn => { for (let i = 0; i < keys.length; i++) if (i === 0 || keys[i] !== keys[i - 1]) { const b = keys[i] % n; fn((keys[i] - b) / n, b); } };
  each((a, b) => { from[a + 1]++; from[b + 1]++; });
  for (let v = 0; v < n; v++) from[v + 1] += from[v];
  const to = new Int32Array(from[n]), len = new Float64Array(from[n]), next = from.slice(0, n);
  each((a, b) => { const l = v3.far(P[a], P[b]); to[next[a]] = b; len[next[a]++] = l; to[next[b]] = a; len[next[b]++] = l; });
  return { from, to, len };
}
// How far every place of a piece is from the nearest of `start`, along its edges
function alongEdges({ from, to, len }, start) {
  const D = new Float64Array(from.length - 1).fill(Infinity), heap = [], less = (a, b) => heap[a][0] < heap[b][0], swap = (a, b) => { const t = heap[a]; heap[a] = heap[b]; heap[b] = t; };
  const push = e => { heap.push(e); for (let i = heap.length - 1; i;) { const p = (i - 1) >> 1; if (!less(i, p)) break; swap(i, p); i = p; } };
  const pop = () => { const e = heap[0], z = heap.pop(); if (heap.length) { heap[0] = z; for (let i = 0; ;) { let k = 2 * i + 1; if (k >= heap.length) break; if (k + 1 < heap.length && less(k + 1, k)) k++; if (!less(k, i)) break; swap(i, k); i = k; } } return e; };
  for (const v of start) { D[v] = 0; push([0, v]); }
  while (heap.length) {
    const [d, v] = pop();
    if (d > D[v]) continue;
    for (let i = from[v]; i < from[v + 1]; i++) { const w = to[i], n = d + len[i]; if (n < D[w]) { D[w] = n; push([n, w]); } }
  }
  return D;
}
const furthest = D => { let v = 0, d = -1; for (let i = 0; i < D.length; i++) if (D[i] > d && D[i] < Infinity) { d = D[i]; v = i; } return [v, d]; };

// Triangles with their long edges split in half, again and again, until none is longer than `most` (or there are too many
// of them): neighbours split the edge they share alike. P, their points, grows
function finer(tris, P, most) {
  while (tris.length < 30000) {
    const mid = new Map(), n0 = P.length, half = (a, b) => { if (v3.far(P[a], P[b]) <= most) return -1; const k = edgeOf(a, b, n0); let m = mid.get(k); if (m === undefined) { mid.set(k, m = P.length); P.push(v3.to(P[a], P[b], 0.5)); } return m; };
    const out = [];
    for (const [a, b, c] of tris) {
      const x = half(a, b), y = half(b, c), z = half(c, a), n = (x >= 0) + (y >= 0) + (z >= 0);
      if (!n) out.push([a, b, c]);
      else if (n === 3) out.push([a, x, z], [x, b, y], [z, y, c], [x, y, z]);
      else {   // one or two: the corners in turn, so that the first edge is split, and the last is not
        const [p, q, r, m, o] = x >= 0 && z < 0 ? [a, b, c, x, y] : y >= 0 && x < 0 ? [b, c, a, y, z] : [c, a, b, z, x];
        if (o < 0) out.push([p, m, r], [m, q, r]); else out.push([m, q, o], [p, m, o], [p, o, r]);
      }
    }
    if (out.length === tris.length) break;
    tris = out;
  }
  return tris;
}
// A mesh cut at K distances, step apart (D: how far each of its points is): at each, the loops the cut makes, their middles
// (c) and how long they are round (l), the longest first; one inside another (a pipe with a wall) is the same loop
function cutLoops(tris, P, D, K, step) {
  const cuts = Array.from({ length: K }, () => []), n = P.length;
  for (const t of tris) {
    const d = t.map(D), lo = Math.min(...d), hi = Math.max(...d);
    for (let k = Math.max(0, Math.ceil(lo / step - 0.5)); k < K && (k + 0.5) * step < hi; k++) {
      const x = (k + 0.5) * step, ends = [];
      for (let i = 0; i < 3; i++) { const j = (i + 1) % 3, p = d[i], q = d[j]; if ((p <= x) !== (q <= x)) ends.push([edgeOf(t[i], t[j], n), v3.to(P[t[i]], P[t[j]], (x - p) / (q - p))]); }
      if (ends.length === 2) cuts[k].push(ends);
    }
  }
  return cuts.map(segs => {
    const up = new Map(), top = k => { while (up.get(k) !== k) k = up.get(k); return k; }, loops = new Map();
    for (const [[p], [q]] of segs) { if (!up.has(p)) up.set(p, p); if (!up.has(q)) up.set(q, q); up.set(top(p), top(q)); }
    for (const [[p, A], [, B]] of segs) { const k = top(p), l = v3.far(A, B); let o = loops.get(k); if (!o) loops.set(k, o = { c: [0, 0, 0], l: 0 }); for (let i = 0; i < 3; i++) o.c[i] += (A[i] + B[i]) / 2 * l; o.l += l; }
    const out = [];
    for (const o of [...loops.values()].filter(o => o.l > 0).sort((x, y) => y.l - x.l)) { const c = o.c.map(v => v / o.l); if (!out.some(q => v3.far(q.c, c) < q.l / 3)) out.push({ c, l: o.l }); }
    return out;
  });
}
// How long round most loops are, when nearly all are about as long (as thick here as there); else 0
function roundOf(levels) {
  const lens = levels.flatMap(l => l.map(o => o.l)).sort((x, y) => x - y), round = lens[lens.length >> 1];
  return round && lens.filter(l => l > 0.5 * round && l < 2 * round).length >= 0.75 * lens.length ? round : 0;
}
// A straight one, by cutting it across: one loop wherever it is cut, on its middle
function straightLine(tris, P, area) {
  const from = p => P.reduce((a, q) => (v3.far(q, p) > v3.far(a, p) ? q : a), P[0]), b = from(P[0]), c = from(b), L0 = v3.far(b, c);
  if (!(L0 > 2 * area / L0)) return null;
  const [A, B] = straight([b, c], P), n = v3.unit(v3.sub(B, A)), L = v3.far(A, B), K = 16, D = P.map(p => v3.dot(v3.sub(p, A), n));
  if (P.some(p => v3.far(p, v3.to(A, B, v3.dot(v3.sub(p, A), n) / L)) > L / 5)) return null;
  const levels = cutLoops(tris, P, i => D[i], K, L / K), round = roundOf(levels), size = round / Math.PI;
  return round && L > 2.5 * round && levels.every(l => l.length === 1 && offLine(l[0].c, A, B) < 0.35 * size) ? { p: [A, B], closed: false, size } : null;
}
// The line along the middle of a long thin piece, { p: its points, closed, size: about its thickness }, or null when it is
// none. A bent one's points are measured along the mesh from one end; at each of many distances the mesh is cut where it is that
// far (a loop round the tube, whatever its shape: a cut askew still has its middle on the line), and the middles of the
// cuts are the line. One cut at each distance: a strip from end to end; two: a ring, both ways round. Then as few points as
// keep its shape, its corners sharp again, its ends out to the ends of the mesh
function middleLine(piece, at) {
  const { faces } = piece, sides = [], local = new Map(), P0 = [], own = v => { let i = local.get(v); if (i === undefined) { local.set(v, i = P0.length); P0.push(at[v]); } return i; };
  let tris = [], area = 0;
  for (const g of faces.map(f => f.map(own))) {
    for (let i = 0; i < g.length; i++) sides.push(edgeOf(g[i], g[(i + 1) % g.length], P0.length));
    for (let i = 1; i + 1 < g.length; i++) { tris.push([g[0], g[i], g[i + 1]]); area += v3.len(v3.cross(v3.sub(P0[g[i]], P0[g[0]]), v3.sub(P0[g[i + 1]], P0[g[0]]))) / 2; }
  }
  if (P0.length < 3 || !(area > 0)) return null;
  const box = pieceBox(P0);
  // open along its sides (a ribbon with one face) or not, and round like a ring (as many edges as places and faces)
  let rim = 0, all = 0, count = 0;
  const S = Float64Array.from(sides).sort();
  for (let i = 0; i < S.length; i++) {
    if (i && S[i] === S[i - 1]) continue;
    const b = S[i] % P0.length, l = v3.far(P0[(S[i] - b) / P0.length], P0[b]);
    count++; all += l; if (S[i + 1] !== S[i]) rim += l;
  }
  const ring = !rim && P0.length - count + faces.length === 0;
  // too thick for its size, whichever way it winds: nothing to look for
  if (area > 0.75 * box.size * box.size * (ring ? 3 : 1) && P0.length < 400) return null;
  const S0 = !ring && straightLine(tris, P0, area);
  if (S0) return onward(S0);
  let links = meshLinks(tris, P0);
  const ends = () => { const [a] = furthest(alongEdges(links, [tris[0][0]])), [, L] = furthest(alongEdges(links, [a])); return [a, L]; };
  // about how wide it is across: half its way round, its area over its length
  let [a, L] = ends(), wide = area / (ring ? 2 * L : L) / 2;
  if (!((ring ? 2 * L : L) > 3 * wide)) return null;
  const n0 = tris.length;
  tris = finer(tris, P0, Math.max(1.6 * wide, L / 60));
  if (tris.length > n0) { links = meshLinks(tris, P0); [a, L] = ends(); wide = area / (ring ? 2 * L : L) / 2; }
  if (!((ring ? 2 * L : L) > 4 * wide)) return null;
  const near = [...P0.keys()].filter(v => v3.far(P0[v], P0[a]) <= wide * (rim > 0.2 * all ? 2.1 : 1.05)), D = alongEdges(links, near.length ? near : [a]), [, far] = furthest(D);
  const K = Math.min(600, Math.max(8, Math.ceil(far / (0.8 * wide)))), step = far / K, levels = cutLoops(tris, P0, v => D[v], K, step);
  const round = roundOf(levels), one = levels.filter(l => l.length === 1).length, two = levels.filter(l => l.length === 2).length;
  if (!round) return null;   // (thicker here than there: no strip)
  const size = round / Math.PI;
  let P, closed = false;
  if (one >= 0.9 * K) P = levels.filter(l => l.length === 1).map(l => l[0].c);
  else if (ring && one + two >= 0.95 * K && two >= 0.6 * K) {
    const A = [], B = [];
    for (const l of levels) {
      if (l.length !== 2) continue;
      const [x, y] = l.map(o => o.c), swap = A.length && v3.far(A[A.length - 1], x) + v3.far(B[B.length - 1], y) > v3.far(A[A.length - 1], y) + v3.far(B[B.length - 1], x);
      A.push(swap ? y : x); B.push(swap ? x : y);
    }
    if (A.length < 4) return null;
    // where the two ways round meet, at the far side and at the start
    P = [...A, ...acrossGap(A, B, size), ...B.slice().reverse(), ...acrossGap(B.slice().reverse(), A.slice().reverse(), size)];
    closed = true;
  } else return null;
  let run = 0;
  for (let i = 1; i < P.length; i++) run += v3.far(P[i - 1], P[i]);
  if ((closed ? run : Math.max(run, L)) < (closed ? 6 : 2.5) * round) return null;
  if (!closed) {
    // out to the ends of the mesh, the way the line goes there. Its last cuts are askew near an end: where it is straight
    // they are left out
    const cut = Math.min(Math.floor((P.length - 4) / 2), Math.ceil(wide / step));
    for (const flip of [false, true]) {
      if (flip) P.reverse();
      if (cut > 0) { const a = P[cut], b = P[Math.min(P.length - 1, cut + 2)], far = v3.to(b, a, 1 + 2 * v3.far(P[0], a) / (v3.far(a, b) || 1)); if (P.slice(0, cut).every(p => offLine(p, a, far) < 0.35 * size)) P = P.slice(cut); }
      const e = P[0], n = v3.unit(v3.sub(e, P[Math.min(P.length - 1, 2)]));
      let out = 0;
      for (const p of P0) { const d = v3.sub(p, e), x = v3.dot(d, n); if (x > out && v3.len(d) < x + 1.5 * size && x < 6 * wide) out = x; }
      P[0] = [e[0] + n[0] * out, e[1] + n[1] * out, e[2] + n[2] * out];
    }
    P.reverse();
  }
  P = sharpCorners(fewPoints(P, 0.15 * size, closed), 2.5 * size, closed);
  if (P.length === 2) P = straight(P, P0);
  return onward({ p: P, closed, size });
}
// From the left to the right, or from the bottom up: the way it is longest
function onward(line) {
  const P = line.p, d = v3.sub(P[P.length - 1], P[0]), q = [0, 1, 2].reduce((x, k) => (Math.abs(d[k]) > Math.abs(d[x]) * 1.0001 ? k : x), 0);
  if (!line.closed && d[q] < 0) P.reverse();
  return line;
}
// The lines of many pieces, a copy of one done before (the same faces, moved and turned) taking its line: `left` says while
// there is time for more
function middleLines(pieces, at, left = () => true, done = new Map()) {
  return pieces.map(g => {
    const own = new Map(), pts = [], key = g.faces.map(f => f.map(v => { let i = own.get(v); if (i === undefined) { own.set(v, i = pts.length); pts.push(at[v]); } return i; }).join()).join(';');
    for (const [was, line] of done.get(key) || []) { const move = pts.length < 5000 && placedAs(was, pts); if (move) return line && onward({ ...line, p: line.p.map(move) }); }
    if (!left()) return null;
    const line = middleLine(g, at);
    if (!done.has(key)) done.set(key, []);
    done.get(key).push([pts, line]);
    return line && { ...line, p: line.p.slice() };
  });
}
// What takes points A to points B where one is the other moved and turned, as a function; else null
function placedAs(A, B) {
  const n = A.length, far = A.reduce((k, p, i) => (v3.far(p, A[0]) > v3.far(A[k], A[0]) ? i : k), 0), size = v3.far(A[far], A[0]);
  const u = v3.sub(A[far], A[0]), out = p => v3.len(v3.cross(v3.sub(p, A[0]), u)), off = A.reduce((k, p, i) => (out(p) > out(A[k]) ? i : k), 0);
  if (!(size > 0) || !(out(A[off]) > 1e-9 * size * size)) return null;
  const frame = P => { const x = v3.unit(v3.sub(P[far], P[0])), z = v3.unit(v3.cross(x, v3.sub(P[off], P[0]))); return [x, v3.cross(z, x), z]; }, F = frame(A), G = frame(B);
  const move = p => { const d = v3.sub(p, A[0]), c = F.map(f => v3.dot(d, f)); return [0, 1, 2].map(q => B[0][q] + G[0][q] * c[0] + G[1][q] * c[1] + G[2][q] * c[2]); };
  for (let i = 0; i < n; i++) if (v3.far(move(A[i]), B[i]) > 1e-3 * size) return null;
  return move;
}
// Where the lines a (ending) and b (whose start is the other side of a gap) would meet
function meet(a0, a1, b1, b0) {
  const u = v3.sub(a1, a0), w = v3.sub(b1, b0), r = v3.sub(a1, b1), A = v3.dot(u, u), B = v3.dot(u, w), C = v3.dot(w, w), d = v3.dot(u, r), e = v3.dot(w, r), k = A * C - B * B;
  if (k < 1e-9 * A * C) return null;
  const s = (B * e - C * d) / k, t = (A * e - B * d) / k;
  return v3.to([a1[0] + u[0] * s, a1[1] + u[1] * s, a1[2] + u[2] * s], [b1[0] + w[0] * t, b1[1] + w[1] * t, b1[2] + w[2] * t], 0.5);
}
// The point between the ends of two lines that go on into each other: the corner where they turn sharply, else on the bend
function acrossGap(A, B, size) {
  const a1 = A[A.length - 1], a0 = A[Math.max(0, A.length - 3)], b1 = B[B.length - 1], b0 = B[Math.max(0, B.length - 3)], X = meet(a0, a1, b1, b0), mid = v3.to(a1, b1, 0.5), gap = v3.far(a1, b1);
  const turn = v3.dot(v3.unit(v3.sub(a1, a0)), v3.unit(v3.sub(b0, b1)));
  if (!X || v3.far(X, mid) > 2 * gap + size) return [mid];
  return [turn < 0.82 ? X : v3.to(mid, X, 0.5)];
}
// How far p is from the line between a and b
const offLine = (p, a, b) => { const u = v3.sub(b, a), t = v3.dot(v3.sub(p, a), u) / (v3.dot(u, u) || 1e-30); return v3.far(p, v3.to(a, b, Math.min(1, Math.max(0, t)))); };
// A line with as few of its points as keep it within `off` of them all
function fewPoints(P, off, closed) {
  if (closed) {   // round from its first point to the one furthest from it, and back; the first only if it is a corner
    let k = 0; P.forEach((p, i) => { if (v3.far(p, P[0]) > v3.far(P[k], P[0])) k = i; });
    const Q = [...fewPoints(P.slice(0, k + 1), off).slice(0, -1), ...fewPoints([...P.slice(k), P[0]], off).slice(0, -1)], m = Q.findIndex(p => p === P[k]);
    for (const i of [m, 0]) if (Q.length > 3 && offLine(Q[i], Q[(i - 1 + Q.length) % Q.length], Q[(i + 1) % Q.length]) < off) Q.splice(i, 1);
    return Q;
  }
  const keep = new Uint8Array(P.length), todo = [[0, P.length - 1]];
  keep[0] = keep[P.length - 1] = 1;
  while (todo.length) {
    const [i, j] = todo.pop();
    let best = off, k = -1;
    for (let m = i + 1; m < j; m++) { const d = offLine(P[m], P[i], P[j]); if (d > best) { best = d; k = m; } }
    if (k > 0) { keep[k] = 1; todo.push([i, k], [k, j]); }
  }
  return P.filter((_, i) => keep[i]);
}
// Corners cut short: where two long stretches with only a little between them turn sharply, the point where they would meet
function sharpCorners(P, cut, closed) {
  const n = P.length, at = i => P[((i % n) + n) % n], long = [];   // the long stretches, each from its point i to the next
  for (let i = 0; i < (closed ? n : n - 1); i++) if (v3.far(at(i), at(i + 1)) >= cut) long.push(i);
  if (long.length < 2) return P;
  const gone = new Set(), put = new Map();
  for (let k = 0; k < (closed ? long.length : long.length - 1); k++) {
    const i = long[k], j = long[(k + 1) % long.length] + (k + 1 === long.length ? n : 0), u = v3.sub(at(i + 1), at(i)), w = v3.sub(at(j + 1), at(j));
    if (j === i + 1 || v3.dot(v3.unit(u), v3.unit(w)) > 0.82) continue;
    let d = 0; for (let m = i + 1; m < j; m++) d += v3.far(at(m), at(m + 1));
    const X = d <= 1.6 * cut && meet(at(i), at(i + 1), at(j), at(j + 1));
    if (!X || v3.far(X, at(i + 1)) > 2 * cut) continue;
    for (let m = i + 1; m <= j; m++) gone.add(m % n);
    put.set((i + 1) % n, X);
  }
  return P.flatMap((p, i) => (put.has(i) ? [put.get(i)] : gone.has(i) ? [] : [p]));
}
// A straight one exactly along its middle: between the middles of its two ends, each the middle of the box round the
// points there
function straight(P, pts) {
  for (let again = 0; again < 3; again++) {
    const n = v3.unit(v3.sub(P[1], P[0])), u = v3.unit(v3.cross(n, Math.abs(n[0]) < 0.6 ? [1, 0, 0] : [0, 1, 0])), w = v3.cross(n, u), at = pts.map(p => [v3.dot(p, n), v3.dot(p, u), v3.dot(p, w)]), { lo, hi } = pieceBox(at), L = hi[0] - lo[0];
    P = [lo[0], hi[0]].map(x => { const b = pieceBox(at.filter(p => Math.abs(p[0] - x) <= 0.08 * L)), c = [x, (b.lo[1] + b.hi[1]) / 2, (b.lo[2] + b.hi[2]) / 2]; return [0, 1, 2].map(q => n[q] * c[0] + u[q] * c[1] + w[q] * c[2]); });
  }
  return P;
}
// The faces of one side of a flat piece, and how far to move them to the middle of its thickness; null when it isn't flat:
// most of it facing one way or the other, and thin that way for how wide it is
function flatFaces(piece, at) {
  const N = piece.faces.map(f => { let n = [0, 0, 0]; for (let i = 1; i + 1 < f.length; i++) { const c = v3.cross(v3.sub(at[f[i]], at[f[0]]), v3.sub(at[f[i + 1]], at[f[0]])); n = [n[0] + c[0], n[1] + c[1], n[2] + c[2]]; } return { n: v3.unit(n), a: v3.len(n) / 2 }; });
  const n = N.reduce((a, b) => (b.a > a.a ? b : a)).n, all = N.reduce((s, x) => s + x.a, 0), side = [1, -1].map(k => piece.faces.filter((_, i) => v3.dot(N[i].n, n) * k > 0.98)), area = [1, -1].map(k => N.reduce((s, x) => s + (v3.dot(x.n, n) * k > 0.98 ? x.a : 0), 0));
  if (area[0] + area[1] < 0.6 * all) return null;
  const u = v3.unit(v3.cross(n, Math.abs(n[0]) < 0.6 ? [1, 0, 0] : [0, 1, 0])), w = v3.cross(n, u), on = p => [v3.dot(p, n), v3.dot(p, u), v3.dot(p, w)], b = pieceBox(piece.faces.flat().map(v => on(at[v])));
  if (b.hi[0] - b.lo[0] > 0.12 * Math.min(b.hi[1] - b.lo[1], b.hi[2] - b.lo[2])) return null;
  const one = area[0] >= area[1] ? side[0] : side[1], x = pieceBox(one.flat().map(v => on(at[v]))), by = b.c[0] - x.c[0];
  return { faces: one, by: [n[0] * by, n[1] * by, n[2] * by] };
}
// How big the box around points is, corner to corner, and its middle
function pieceBox(pts) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const p of pts) for (let q = 0; q < 3; q++) { if (p[q] < lo[q]) lo[q] = p[q]; if (p[q] > hi[q]) hi[q] = p[q]; }
  return { size: v3.far(lo, hi), c: v3.to(lo, hi, 0.5), lo, hi };
}
