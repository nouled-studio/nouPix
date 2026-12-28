// nouPix · js/import3d.js
// Import a 3D model as fixtures placed in space: OBJ, STL, glTF (.gltf with its data inside, .glb) and DXF. A model is
// read into parts (OBJ's objects and groups, glTF's meshes, DXF's layers, STL's solids), each with its points, lines
// (polylines as drawn) and faces (`readModel`). A part becomes strips (`modelShapes`): its lines, the middle of its long
// thin solids (a bar, a bent tube, a ring: solids.js), the outline of its flat ones, the edges of its other faces where they
// fold (a cube's twelve, not the diagonals of its triangles; joined where only two meet, `foldEdges`), with its small solids
// and its points as dots;
// or all its edges, or dots at its points, or nothing. A strip's pixels are so many per metre in the file's units
// (guessed from its size, `guessUnit`), or a number each. The window (`import3dDialog`) shows the parts, many objects
// that differ by their number as one, the model's size and a picture of it; the fixtures come fitted to the canvas,
// placed in space (a strip by its ends, `a3`/`b3`, or through its points, `p3`; a dot by `t3`), drawn on the canvas as
// sketched there (sketch3), each part a group; one step of undo (`import3d`).

const MODEL_UNITS = [['mm', 'mm', 0.001], ['cm', 'cm', 0.01], ['m', 'm', 1], ['in', 'inches', 0.0254], ['ft', 'feet', 0.3048]];

/* ---------- reading ---------- */
function newPart(name) { return { name, pts: [], lines: [], faces: [], points: [] }; }
// OBJ: v, l, f, p; o and g start parts; indices from 1, negative from the end
function readObj(text) {
  const V = [], parts = new Map();
  let cur = null;   // the part being read, and which of its points (at) each of the file's vertices is
  const part = name => { cur = parts.get(name); if (!cur) parts.set(name, cur = { P: newPart(name), at: new Map() }); return cur; };
  const idx = ({ P, at }, t) => { let i = parseInt(t, 10); i = i < 0 ? V.length + i : i - 1; if (!(i >= 0 && i < V.length)) return -1; if (!at.has(i)) { at.set(i, P.pts.length); P.pts.push(V[i]); } return at.get(i); };
  for (const raw of text.split(/\r?\n/)) {
    const t = raw.trim().split(/\s+/), k = t[0];
    if (k === 'v') V.push([+t[1] || 0, +t[2] || 0, +t[3] || 0]);
    else if (k === 'o' || k === 'g') part(t.slice(1).join(' ') || 'Part');
    else if (k === 'l' || k === 'f' || k === 'p') {
      const { P } = cur || part('Model'), ids = t.slice(1).map(s => idx(cur, s.split('/')[0])).filter(i => i >= 0);
      if (k === 'l' && ids.length > 1) P.lines.push(ids);
      else if (k === 'f' && ids.length > 2) P.faces.push(ids);
      else if (k === 'p') P.points.push(...ids);
    }
  }
  if (!parts.size && V.length) { const { P } = part('Model'); P.pts = V.slice(); P.points = V.map((_, i) => i); }
  return [...parts.values()].map(c => c.P);
}
// STL: binary (80 bytes, a count, 50 bytes a triangle) or ASCII (solid … facet … vertex)
function readStl(buf) {
  const dv = new DataView(buf), n = buf.byteLength >= 84 ? dv.getUint32(80, true) : -1;
  if (n >= 0 && 84 + n * 50 === buf.byteLength) {
    const P = newPart('Model');
    for (let t = 0; t < n; t++) {
      const o = 84 + t * 50 + 12, ids = [];
      for (let v = 0; v < 3; v++) { ids.push(P.pts.length); P.pts.push([dv.getFloat32(o + v * 12, true), dv.getFloat32(o + v * 12 + 4, true), dv.getFloat32(o + v * 12 + 8, true)]); }
      P.faces.push(ids);
    }
    return [P];
  }
  const parts = [];
  let P = null, face = [];
  for (const raw of fileText(buf).split(/\r?\n/)) {
    const t = raw.trim().split(/\s+/);
    if (t[0] === 'solid') { P = newPart(t.slice(1).join(' ') || 'Model'); parts.push(P); }
    else if (t[0] === 'vertex') { if (!P) { P = newPart('Model'); parts.push(P); } face.push(P.pts.length); P.pts.push([+t[1], +t[2], +t[3]]); }
    else if (t[0] === 'endloop') { if (face.length > 2) P.faces.push(face); face = []; }
  }
  return parts;
}
// glTF 2.0: a .glb, or a .gltf whose buffers are inside it (data: addresses); every mesh node in the scene, moved by
// its nodes' transforms; triangles, lines and points
function readGltf(buf) {
  const dv = new DataView(buf);
  let json, bin = null;
  if (buf.byteLength >= 12 && dv.getUint32(0, true) === 0x46546C67) {
    for (let o = 12; o + 8 <= buf.byteLength;) {
      const len = dv.getUint32(o, true), type = dv.getUint32(o + 4, true);
      if (type === 0x4E4F534A) json = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, o + 8, len)));
      else if (type === 0x004E4942) bin = buf.slice(o + 8, o + 8 + len);
      o += 8 + len;
    }
  } else json = JSON.parse(new TextDecoder().decode(buf));
  if (!json) throw new Error('no glTF in it');
  if ((json.extensionsRequired || []).some(x => /draco|meshopt/i.test(x))) throw new Error('its meshes are compressed: export it without compression');
  const buffers = (json.buffers || []).map((b, i) => {
    if (!b.uri) return i === 0 ? bin : null;
    const m = /^data:[^,]*;base64,(.*)$/.exec(b.uri);
    if (!m) throw new Error(`its data is in another file (${b.uri}): export it as .glb`);
    const s = atob(m[1]), u = new Uint8Array(s.length); for (let k = 0; k < s.length; k++) u[k] = s.charCodeAt(k);
    return u.buffer;
  });
  // count numbers, or rows of comps numbers, of a kind, from a buffer view
  const numbers = (view, from, kind, comps, count, norm) => {
    const bv = json.bufferViews[view], B = buffers[bv.buffer];
    if (!B) throw new Error('a buffer is missing');
    const size = { 5126: 4, 5125: 4, 5123: 2, 5121: 1, 5122: 2, 5120: 1 }[kind], stride = bv.byteStride || comps * size, base = (bv.byteOffset || 0) + (from || 0), d = new DataView(B), out = [];
    const get = o => (kind === 5126 ? d.getFloat32(o, true) : kind === 5125 ? d.getUint32(o, true) : kind === 5123 ? d.getUint16(o, true) : kind === 5122 ? d.getInt16(o, true) : kind === 5120 ? d.getInt8(o) : d.getUint8(o)), k = norm ? 1 / { 5123: 65535, 5121: 255, 5122: 32767, 5120: 127 }[kind] : 1;
    for (let i = 0; i < count; i++) { const row = []; for (let c = 0; c < comps; c++) row.push(get(base + i * stride + c * size) * k); out.push(comps === 1 ? row[0] : row); }
    return out;
  };
  const read = ai => {
    const a = json.accessors[ai], comps = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type] || 1;
    const out = a.bufferView == null ? Array.from({ length: a.count }, () => (comps === 1 ? 0 : Array(comps).fill(0))) : numbers(a.bufferView, a.byteOffset, a.componentType, comps, a.count, a.normalized);
    if (a.sparse) {   // some of them given apart
      const { indices: I, values: X, count } = a.sparse, at = numbers(I.bufferView, I.byteOffset, I.componentType, 1, count), v = numbers(X.bufferView, X.byteOffset, a.componentType, comps, count, a.normalized);
      at.forEach((i, k) => { out[i] = v[k]; });
    }
    return out;
  };
  // column-major 4 × 4 matrices
  const mul = (A, B) => { const o = new Array(16).fill(0); for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) o[c * 4 + r] += A[k * 4 + r] * B[c * 4 + k]; return o; };
  const local = n => {
    if (n.matrix) return n.matrix.slice();
    const [x, y, z, w] = n.rotation || [0, 0, 0, 1], [sx, sy, sz] = n.scale || [1, 1, 1], [tx, ty, tz] = n.translation || [0, 0, 0];
    return [(1 - 2 * (y * y + z * z)) * sx, 2 * (x * y + z * w) * sx, 2 * (x * z - y * w) * sx, 0,
      2 * (x * y - z * w) * sy, (1 - 2 * (x * x + z * z)) * sy, 2 * (y * z + x * w) * sy, 0,
      2 * (x * z + y * w) * sz, 2 * (y * z - x * w) * sz, (1 - 2 * (x * x + y * y)) * sz, 0, tx, ty, tz, 1];
  };
  const parts = [], I = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1];
  const walk = (ni, parent, over = []) => {
    if (over.includes(ni)) return;   // (a node in itself)
    const n = json.nodes[ni], M = mul(parent, local(n));
    if (n.mesh != null) {
      const mesh = json.meshes[n.mesh], P = newPart(n.name || mesh.name || `Mesh ${parts.length + 1}`);
      for (const pr of mesh.primitives || []) {
        if (pr.attributes.POSITION == null) continue;
        const o = P.pts.length, pos = read(pr.attributes.POSITION).map(([x, y, z]) => [M[0] * x + M[4] * y + M[8] * z + M[12], M[1] * x + M[5] * y + M[9] * z + M[13], M[2] * x + M[6] * y + M[10] * z + M[14]]);
        for (const p of pos) P.pts.push(p);
        const ix = (pr.indices != null ? read(pr.indices) : pos.map((_, i) => i)).map(i => i + o), mode = pr.mode ?? 4;
        if (mode === 4) for (let i = 0; i + 2 < ix.length; i += 3) P.faces.push([ix[i], ix[i + 1], ix[i + 2]]);
        else if (mode === 5) for (let i = 0; i + 2 < ix.length; i++) P.faces.push(i % 2 ? [ix[i + 1], ix[i], ix[i + 2]] : [ix[i], ix[i + 1], ix[i + 2]]);
        else if (mode === 6) for (let i = 1; i + 1 < ix.length; i++) P.faces.push([ix[0], ix[i], ix[i + 1]]);
        else if (mode === 1) for (let i = 0; i + 1 < ix.length; i += 2) P.lines.push([ix[i], ix[i + 1]]);
        else if (mode === 3) P.lines.push(ix);
        else if (mode === 2) P.lines.push(ix.concat(ix[0]));
        else if (mode === 0) for (const i of ix) P.points.push(i);
      }
      parts.push(P);
    }
    for (const c of n.children || []) walk(c, M, [...over, ni]);
  };
  const scene = (json.scenes || [])[json.scene || 0];
  for (const ni of scene ? scene.nodes : (json.nodes || []).map((_, i) => i)) walk(ni, I);
  return parts;
}
// DXF (text), a part per layer: LINE, LWPOLYLINE and POLYLINE (their bulges as arcs), ARC, CIRCLE, ELLIPSE, SPLINE, 3DFACE,
// SOLID, meshes (a POLYLINE's), POINT, and the blocks INSERTed, wherever they are and however deep. What is drawn on a plane
// of its own (its normal in 210, 220, 230) is turned as the format says
function readDxf(text) {
  if (/^AutoCAD Binary DXF/.test(text)) throw new Error('it is a binary DXF: save it as text (ASCII)');
  const L = text.replace(/\\U\+([0-9a-f]{4})/gi, (_, c) => String.fromCharCode(parseInt(c, 16))).split(/\r\n|\r|\n/), ents = [], blocks = new Map();
  let sect = '', e = null, block = null;
  const done = () => { if (e) (sect === 'BLOCKS' ? (block ? block.ents : []) : ents).push(e); e = null; };
  for (let i = 0; i + 1 < L.length; i += 2) {
    const c = parseInt(L[i], 10), v = L[i + 1].trim();
    if (c === 0) {
      done();
      if (v === 'SECTION') { sect = '?'; continue; }
      if (v === 'ENDSEC') { sect = ''; continue; }
      if (sect === 'BLOCKS' && v === 'BLOCK') { block = { ents: [], at: [0, 0, 0], name: '' }; continue; }
      if (sect === 'BLOCKS' && v === 'ENDBLK') { if (block && block.name) blocks.set(block.name, block); block = null; continue; }
      if (sect === 'ENTITIES' || (sect === 'BLOCKS' && block)) e = { type: v, g: [] };
    } else if (c === 2 && sect === '?') sect = v;
    else if (e) e.g.push([c, v]);
    else if (block) { if (c === 2 && !block.name) block.name = v; else if (c === 10 || c === 20 || c === 30) block.at[c / 10 - 1] = +v || 0; }
  }
  done();
  const parts = new Map(), put = name => { if (!parts.has(name)) parts.set(name, newPart(name)); return parts.get(name); };
  const val = (en, c, d = 0) => { const x = en.g.find(([k]) => k === c); return x && isFinite(+x[1]) ? +x[1] : d; }, all = (en, c) => en.g.filter(([k]) => k === c).map(([, v]) => +v || 0), pt = (en, c) => [val(en, c), val(en, c + 10), val(en, c + 20)];
  // the plane an entity is drawn on: its X and Y across it, its Z out of it
  const plane = en => {
    const n = v3.unit([val(en, 210), val(en, 220), val(en, 230, 1)]), x = v3.unit(v3.cross(Math.abs(n[0]) < 1 / 64 && Math.abs(n[1]) < 1 / 64 ? [0, 1, 0] : [0, 0, 1], n)), y = v3.cross(n, x);
    return p => [0, 1, 2].map(q => x[q] * p[0] + y[q] * p[1] + n[q] * p[2]);
  };
  // how far round an arc goes from a to b, full being a whole turn: one that ends before it starts goes on past the top
  const round = (a, b, full) => (b > a && b - a <= full * 1.000001 ? b - a : ((b - a) % full + full) % full || full);
  // points along a circle's or an oval's arc, one about every 5 degrees
  const arc = (a, b, at) => { const n = Math.max(2, Math.ceil(Math.abs(b - a) / (Math.PI / 36) - 1e-6)); return Array.from({ length: n + 1 }, (_, i) => at(a + (b - a) * i / n)); };
  // the arc between two points of a polyline, from its bulge (the tangent of a quarter of its angle)
  const bulged = (p, q, b) => {
    if (!b) return [q];
    const dx = q[0] - p[0], dy = q[1] - p[1], k = (1 - b * b) / (4 * b), cx = (p[0] + q[0]) / 2 - dy * k, cy = (p[1] + q[1]) / 2 + dx * k, r = Math.hypot(p[0] - cx, p[1] - cy), a = Math.atan2(p[1] - cy, p[0] - cx);
    return arc(a, a + 4 * Math.atan(b), t => [cx + r * Math.cos(t), cy + r * Math.sin(t), p[2]]).slice(1);
  };
  const chain = (V, closed) => { const out = [V[0].p]; V.forEach((v, i) => { const w = V[i + 1] || (closed && V[0]); if (w) out.push(...bulged(v.p, w.p, v.b)); }); return out; };
  // a smooth curve through points, as a drawing program lays it: a natural cubic by how far apart they are
  const through = given => {
    const P = given.filter((p, i) => !i || v3.far(p, given[i - 1]) > 0), n = P.length - 1, d = P.slice(1).map((p, i) => v3.far(p, P[i])), M = P.map(() => [0, 0, 0]), c = [0], r = [[0, 0, 0]];
    if (n < 2) return P;
    for (let i = 1; i < n; i++) { const k = 2 * (d[i - 1] + d[i]) - d[i - 1] * c[i - 1]; c.push(d[i] / k); r.push([0, 1, 2].map(q => (6 * ((P[i + 1][q] - P[i][q]) / d[i] - (P[i][q] - P[i - 1][q]) / d[i - 1]) - d[i - 1] * r[i - 1][q]) / k)); }
    for (let i = n - 1; i > 0; i--) M[i] = r[i].map((v, q) => v - c[i] * M[i + 1][q]);
    return [...d.flatMap((h, i) => Array.from({ length: 24 }, (_, k) => { const b = k / 24, a = 1 - b; return [0, 1, 2].map(q => a * P[i][q] + b * P[i + 1][q] + ((a * a * a - a) * M[i][q] + (b * b * b - b) * M[i + 1][q]) * h * h / 6); })), P[n]];
  };
  const lean = P => fewPoints(P, pieceBox(P).size * 0.0004);
  // a B-spline by its control points and knots (or through its fit points), as few points as keep its shape
  const spline = en => {
    const deg = val(en, 71, 3), kn = all(en, 40), X = all(en, 10), Y = all(en, 20), Z = all(en, 30), W = all(en, 41), C = X.map((x, i) => [x, Y[i] || 0, Z[i] || 0, W[i] || 1]);
    if (C.length <= deg || kn.length < C.length + deg + 1) { const F = all(en, 11), G = all(en, 21), H = all(en, 31); return F.length > 2 ? lean(through(F.map((x, i) => [x, G[i] || 0, H[i] || 0]))) : F.length ? F.map((x, i) => [x, G[i] || 0, H[i] || 0]) : C.map(c => c.slice(0, 3)); }
    const at = u => {
      let k = deg; while (k < C.length - 1 && u >= kn[k + 1]) k++;
      const d = Array.from({ length: deg + 1 }, (_, j) => { const [x, y, z, w] = C[j + k - deg]; return [x * w, y * w, z * w, w]; });
      for (let r = 1; r <= deg; r++) for (let j = deg; j >= r; j--) { const lo = kn[j + k - deg], hi = kn[j + 1 + k - r], a = hi > lo ? (u - lo) / (hi - lo) : 0; for (let q = 0; q < 4; q++) d[j][q] = d[j - 1][q] * (1 - a) + d[j][q] * a; }
      return d[deg].slice(0, 3).map(v => v / (d[deg][3] || 1));
    };
    const out = [];
    for (let k = deg; k < C.length; k++) if (kn[k + 1] > kn[k]) for (let i = 0; i < 40; i++) out.push(at(kn[k] + (kn[k + 1] - kn[k]) * i / 40));
    out.push(at(kn[C.length]));
    return lean(out);
  };
  let unread = 0, drawn = 0;
  // the entities of a list, moved by `move`; what is on layer 0 in a block takes the layer the block is put on
  const draw = (list, move, over) => {
    for (let k = 0; k < list.length; k++) {
      if (++drawn > 1e6) throw new Error('its blocks repeat too many times');
      const en = list[k], own = (en.g.find(([c]) => c === 8) || [0, '0'])[1], name = own === '0' && over ? over : own;
      const line = pts => { if (pts.length < 2) return; const P = put(name), o = P.pts.length; for (const p of pts) P.pts.push(move(p)); P.lines.push(pts.map((_, i) => o + i)); };
      const loop = pts => { line(pts); if (pts.length < 2) return; const l = put(name).lines, r = l[l.length - 1]; r[r.length - 1] = r[0]; };   // (its last point is its first)
      const face = pts => { const P = put(name), o = P.pts.length; for (const p of pts) P.pts.push(move(p)); P.faces.push(pts.map((_, i) => o + i)); };
      if (en.type === 'LINE') line([pt(en, 10), pt(en, 11)]);
      else if (en.type === 'POINT') { const P = put(name); P.points.push(P.pts.length); P.pts.push(move(pt(en, 10))); }
      else if (en.type === 'CIRCLE' || en.type === 'ARC') {
        const on = plane(en), [x, y, z] = pt(en, 10), r = val(en, 40), part = en.type === 'ARC', a = part ? rad(val(en, 50) % 360) : 0;
        (part ? line : loop)(arc(a, a + (part ? rad(round(val(en, 50), val(en, 51), 360)) : 2 * Math.PI), t => on([x + r * Math.cos(t), y + r * Math.sin(t), z])));
      } else if (en.type === 'ELLIPSE') {
        const c = pt(en, 10), m = pt(en, 11), n = v3.unit([val(en, 210), val(en, 220), val(en, 230, 1)]), o = v3.cross(n, m).map(v => v * val(en, 40, 1)), a = val(en, 41), by = round(a, val(en, 42, 2 * Math.PI), 2 * Math.PI);
        (by > 2 * Math.PI - 1e-6 ? loop : line)(arc(a, a + by, t => c.map((v, q) => v + m[q] * Math.cos(t) + o[q] * Math.sin(t))));
      } else if (en.type === 'SPLINE' || en.type === 'HELIX') { const s = spline(en); (val(en, 70) & 1 && s.length > 2 ? loop : line)(s); }
      else if (en.type === '3DFACE' || en.type === 'SOLID' || en.type === 'TRACE') {
        const q = [10, 11, 12, 13].map(c => pt(en, c)), on = en.type === '3DFACE' ? p => p : plane(en), f = en.type === '3DFACE' ? q : [q[0], q[1], q[3], q[2]];
        face(f.filter((p, i) => i === 0 || !p.every((x, j) => x === f[i - 1][j])).map(on));
      } else if (en.type === 'LWPOLYLINE') {
        const V = [], z = val(en, 38), on = plane(en);
        for (const [c, v] of en.g) { if (c === 10) V.push({ p: [+v || 0, 0, z], b: 0 }); else if (V.length && c === 20) V[V.length - 1].p[1] = +v || 0; else if (V.length && c === 42) V[V.length - 1].b = +v || 0; }
        const closed = val(en, 70) & 1 && V.length > 2;
        if (V.length > 1) (closed ? loop : line)(chain(V, closed).map(on));
      } else if (en.type === 'POLYLINE') {
        const fl = val(en, 70), V = [], F = [];
        for (k++; k < list.length && list[k].type === 'VERTEX'; k++) { const f = val(list[k], 70); if (f & 128 && !(f & 64)) F.push([71, 72, 73, 74].map(c => Math.abs(val(list[k], c))).filter(i => i > 0)); else if (!(f & 16) || fl & 16) V.push({ p: pt(list[k], 10), b: fl & 8 ? 0 : val(list[k], 42) }); }
        if (!list[k] || list[k].type !== 'SEQEND') k--;
        if (fl & 64) for (const f of F) { const q = f.map(i => V[i - 1]).filter(Boolean); if (q.length > 2) face(q.map(v => v.p)); }
        else if (fl & 16) { const M = val(en, 71), N = val(en, 72), at = (i, j) => V[(i % M) * N + j % N]; for (let i = 0; i < M - (fl & 1 ? 0 : 1); i++) for (let j = 0; j < N - (fl & 32 ? 0 : 1); j++) { const q = [at(i, j), at(i, j + 1), at(i + 1, j + 1), at(i + 1, j)]; if (q.every(Boolean)) face(q.map(v => v.p)); } }
        else if (V.length > 1) { const closed = fl & 1 && V.length > 2, on = fl & 8 ? p => p : plane(en); (closed ? loop : line)(chain(V, closed).map(on)); }
      } else if (en.type === 'INSERT') {
        const B = blocks.get((en.g.find(([c]) => c === 2) || [0, ''])[1]);
        if (!B || B.open) continue;   // (one put in itself isn't put again)
        B.open = true;
        const on = plane(en), at = pt(en, 10), [sx, sy, sz] = [41, 42, 43].map(c => val(en, c, 1)), a = rad(val(en, 50)), ca = Math.cos(a), sa = Math.sin(a), cols = clamp(val(en, 70, 1), 1, 500), rows = clamp(val(en, 71, 1), 1, 500), dx = val(en, 44), dy = val(en, 45);
        for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) draw(B.ents, p => { const x = (p[0] - B.at[0]) * sx + c * dx, y = (p[1] - B.at[1]) * sy + r * dy; return move(on([at[0] + x * ca - y * sa, at[1] + x * sa + y * ca, at[2] + (p[2] - B.at[2]) * sz])); }, name);
        B.open = false;
      } else if (['3DSOLID', 'BODY', 'REGION', 'SURFACE', 'EXTRUDEDSURFACE', 'SWEPTSURFACE', 'REVOLVEDSURFACE', 'LOFTEDSURFACE', 'NURBSURFACE', 'MESH'].includes(en.type)) unread++;
    }
  };
  draw(ents, p => p, '');
  const out = [...parts.values()];
  if (!out.length && unread) throw new Error('its solids can’t be read from a DXF: export it as OBJ or glTF');
  return out;
}
// A part without what goes through a point the file doesn't give, or not as three numbers one can draw. Whether there is
// anything in it
function soundPart(P) {
  const bad = new Set(), num = v => Math.abs(v) < 1e12;
  let one = null;
  P.pts.forEach((p, i) => { if (num(p[0]) && num(p[1]) && num(p[2])) one = one || p; else bad.add(i); });
  const has = i => i >= 0 && i < P.pts.length && !bad.has(i);
  for (const k of ['faces', 'lines']) if (!P[k].every(l => l.every(has))) P[k] = P[k].filter(l => l.every(has));
  P.points = P.points.filter(has);
  for (const i of bad) P.pts[i] = one;   // (its size is of the others)
  return !!one;
}
function readModel(name, buf) {
  const ext = (name.split('.').pop() || '').toLowerCase(), of = (parts, up, unit) => ({ parts: parts.filter(soundPart), up, unit });
  if (ext === 'obj') return of(readObj(fileText(buf)), 'y', 'm');
  if (ext === 'stl') return of(readStl(buf), 'z', 'mm');
  if (ext === 'gltf' || ext === 'glb') return of(readGltf(buf), 'y', 'm');
  if (ext === 'dxf') return of(readDxf(fileText(buf)), 'z', 'mm');
  throw new Error('nouPix reads OBJ, STL, glTF (.glb) and DXF');
}

/* ---------- what becomes what ---------- */
// The edges of a mesh where it folds: of one face, or between faces turned more than 20° from each other (faces as places),
// joined into lines through places where only two meet
function foldEdges(faces, at) {
  const normal = f => { let x = 0, y = 0, z = 0; for (let i = 0; i < f.length; i++) { const a = at[f[i]], b = at[f[(i + 1) % f.length]]; x += (a[1] - b[1]) * (a[2] + b[2]); y += (a[2] - b[2]) * (a[0] + b[0]); z += (a[0] - b[0]) * (a[1] + b[1]); } const l = Math.hypot(x, y, z) || 1; return [x / l, y / l, z / l]; };
  const edges = new Map(), out = [], n0 = at.length;
  for (const f of faces) {
    const n = normal(f);
    for (let i = 0; i < f.length; i++) {
      const a = f[i], b = f[(i + 1) % f.length];
      if (a === b) continue;
      const k = edgeOf(a, b, n0), e = edges.get(k);
      if (e) e.ns.push(n); else edges.set(k, { a: Math.min(a, b), b: Math.max(a, b), ns: [n] });
    }
  }
  const keep = [...edges.values()].filter(e => e.ns.length === 1 || e.ns.some(n => e.ns.some(m => n[0] * m[0] + n[1] * m[1] + n[2] * m[2] < Math.cos(20 * Math.PI / 180))));
  const ends = new Map(), used = new Set(), line = run => { const closed = run.length > 3 && run[0] === run[run.length - 1]; out.push({ p: (closed ? run.slice(0, -1) : run).map(v => at[v]), closed }); };
  for (const e of keep) for (const v of [e.a, e.b]) { if (!ends.has(v)) ends.set(v, []); ends.get(v).push(e); }
  const walk = (e, from) => { const run = [from]; let cur = e, v = from; for (;;) { used.add(cur); v = cur.a === v ? cur.b : cur.a; run.push(v); const next = ends.get(v).length === 2 ? ends.get(v).find(x => x !== cur && !used.has(x)) : null; if (!next) break; cur = next; } return run; };
  // from every corner and open end first (where other than two meet), then what is left are loops
  for (const [v, list] of ends) if (list.length !== 2) for (const e of list) if (!used.has(e)) line(walk(e, v));
  for (const e of keep) if (!used.has(e)) line(walk(e, e.a));
  return out;
}
// What each part gives: { strips, dots } as a rigger would take it (its lines as drawn, the middle of its long thin solids,
// the outline of its flat ones, the edges of the others; its points, and the middle of small solids that come in numbers),
// { edges } all the edges, where that is something else, and { points } a dot at each of its points. A model of very many
// pieces has its time: past a few seconds the rest keep their edges
function modelShapes(parts) {
  const B = pieceBox(parts.flatMap(P => { const b = pieceBox(P.pts); return [b.lo, b.hi]; })), t0 = performance.now();
  const done = new Map(), left = () => performance.now() - t0 < 4000;
  const list = parts.map(P => {
    const { id, at } = weldPoints(P.pts), G = meshPieces(P.faces, id), lines = middleLines(G, at, left, done);
    return { P, id, at, pieces: G.map((g, i) => { const b = pieceBox([...new Set(g.faces.flat())].map(v => at[v])); return { g, size: b.size, c: b.c, line: lines[i] }; }) };
  });
  // a small solid among at least two more as big: a pixel
  const small = list.flatMap(r => r.pieces.filter(q => !q.line && q.size < 0.06 * B.size).map(q => q.size)).sort((a, b) => a - b);
  const below = x => { let a = 0, b = small.length; while (a < b) { const m = (a + b) >> 1; if (small[m] < x) a = m + 1; else b = m; } return a; };
  const bead = q => !q.line && q.size < 0.06 * B.size && below(q.size * 1.15) - below(q.size * 0.87) >= 3;
  return list.map(({ P, id, at, pieces }) => {
    const drawn = P.lines.map(l => { const closed = l.length > 3 && l[0] === l[l.length - 1]; return { p: (closed ? l.slice(0, -1) : l).map(i => P.pts[i]), closed }; });
    const rest = [], flat = [];
    for (const q of pieces) if (!q.line && !bead(q)) { const F = flatFaces(q.g, at); if (F) for (const s of foldEdges(F.faces, at)) flat.push({ p: s.p.map(p => p.map((v, k) => v + F.by[k])), closed: s.closed }); else rest.push(q); }
    const strips = [...drawn, ...pieces.filter(q => q.line).map(q => ({ p: q.line.p, closed: q.line.closed })), ...flat, ...foldEdges(rest.flatMap(q => q.g.faces), at)], solid = flat.length > 0 || pieces.some(q => q.line);
    // as dots only: its own points, or its small solids when it is nothing else, or every place a point of it is
    const own = P.points.map(i => P.pts[i]), dots = [...own, ...pieces.filter(bead).map(q => q.c)];
    const points = own.length ? [...new Set(P.points.map(i => id[i]))].map(i => at[i]) : dots.length && !strips.length ? dots : at;
    return { P, strips, dots, points, edges: solid ? [...drawn, ...foldEdges(pieces.flatMap(q => q.g.faces), at)] : null };
  });
}
// The rows of the window: a part each, but five or more objects that differ only by the number at their end (as 3D programs
// name copies: Bar.001, Bar.002…) one row
function modelRows(shapes) {
  const base = n => n.replace(/[\s._#-]*\d+$/, '') || n, many = new Map();
  for (const s of shapes) many.set(base(s.P.name), (many.get(base(s.P.name)) || 0) + 1);
  const rows = new Map(), add = (to, list, of) => { for (const x of list) to.push(Array.isArray(x) ? { p: x, of } : { ...x, of }); };
  for (const s of shapes) {
    const b = base(s.P.name), k = many.get(b) >= 5 ? 'many ' + b : 'one ' + s.P.name + rows.size, name = many.get(b) >= 5 ? b : s.P.name;
    let r = rows.get(k);
    if (!r) rows.set(k, r = { name, objects: 0, strips: [], dots: [], points: [], edges: [], solid: false });
    r.objects++; r.solid = r.solid || !!s.edges;
    add(r.strips, s.strips, s.P.name); add(r.dots, s.dots, s.P.name); add(r.points, s.points, s.P.name); add(r.edges, s.edges || s.strips, s.P.name);
  }
  return [...rows.values()].map(r => Object.assign(r, { as: r.strips.length ? 'strips' : 'dots', per: 'm', n: 60, each: 30 }));
}
// The unit a model is likely in: its format's own if that makes it between 5 cm and 80 m big, else the one that makes it
// nearest to 4 m
function guessUnit(size, usual) {
  const m = u => size * MODEL_UNITS.find(x => x[0] === u)[2], off = u => Math.abs(Math.log(m(u) / 4));
  return !(size > 0) || (m(usual) >= 0.05 && m(usual) <= 80) ? usual : ['mm', 'cm', 'm'].reduce((a, b) => (off(b) < off(a) ? b : a));
}

/* ---------- the window ---------- */
const howMany = (n, w) => `${fmtN(n)} ${w}${n === 1 ? '' : 's'}`;
// What a row gives as it is set: strips, dots
const rowGives = r => (r.as === 'strips' ? { strips: r.strips, dots: r.dots } : { strips: r.as === 'edges' ? r.edges : [], dots: r.as === 'dots' ? r.points : [] });
async function import3dDialog(file) {
  let model, rows;
  if (file.size > 4e6) { toast(`Reading ${file.name}…`); await new Promise(go => setTimeout(go, 60)); }   // (a big one takes a moment)
  try { model = readModel(file.name, await file.arrayBuffer()); rows = modelRows(modelShapes(model.parts)); } catch (err) { toast(`${file.name}: not a model nouPix can read (${err.message}).`, 'err'); return; }
  if (!model.parts.length) { toast(`${file.name}: nothing in it to make fixtures of.`, 'warn'); return; }
  const B = boxOf3(model.parts.flatMap(P => { const b = boxOf3(P.pts); return [b.lo, b.hi]; }));
  const opt = { up: model.up, unit: guessUnit(Math.max(...B.hi.map((v, q) => v - B.lo[q])), model.unit) };
  const up = p => (opt.up === 'z' ? [p[0], p[2], -p[1]] : p);
  const unitM = () => MODEL_UNITS.find(u => u[0] === opt.unit)[2];
  const size = h('span', { class: 'mono' }), sum = h('p', { class: 'note' }), pic = h('canvas', { class: 'm3pic', 'aria-label': 'The model' });
  const lenOf = s => { let L = s.closed ? v3.far(s.p[0], s.p[s.p.length - 1]) : 0; for (let i = 1; i < s.p.length; i++) L += v3.far(s.p[i], s.p[i - 1]); return L; };
  const pixelsOf = (r, s) => clamp(Math.round(r.per === 'm' ? lenOf(s) * unitM() * r.n : r.each), 1, MAX_FX_PIXELS);
  const refresh = () => {
    const s = B.hi.map((v, q) => v - B.lo[q]);
    const fmt = v => (v >= 100 ? Math.round(v) : +v.toPrecision(3));
    const [a, b, c] = opt.up === 'z' ? [s[0], s[2], s[1]] : s;
    size.textContent = `${fmt(a)} × ${fmt(b)} × ${fmt(c)} ${MODEL_UNITS.find(u => u[0] === opt.unit)[1]}`;
    let ns = 0, nd = 0, px = 0;
    for (const r of rows) {
      // each part says what it becomes, with its pixels
      const { strips, dots } = rowGives(r), p = strips.reduce((x, s) => x + pixelsOf(r, s), 0) + dots.length;
      ns += strips.length; nd += dots.length; px += p;
      if (r.cap) r.cap.textContent = (r.objects > 1 ? `${fmtN(r.objects)} objects: ` : '') + (r.as === 'skip' ? 'skipped' : [strips.length && howMany(strips.length, 'strip'), dots.length && howMany(dots.length, 'dot')].filter(Boolean).join(', ') + (strips.length ? ` · ${fmtN(p)} px` : ''));
    }
    sum.textContent = `${[(ns || !nd) && howMany(ns, 'strip'), nd && howMany(nd, 'dot')].filter(Boolean).join(', ')} · ${fmtN(px)} pixels` + (ns + nd > 3000 ? ' · that is a lot of fixtures: skip parts, or use fewer.' : '');
    drawModelPic(pic, rows, up);
  };
  const partRow = r => {
    const nIn = h('input', { type: 'number', min: 1, step: 1, value: r.per === 'm' ? r.n : r.each, 'aria-label': `${r.name}: pixels` });
    const perSeg = seg([['m', 'per m'], ['each', 'each']], r.per, v => { r.per = v; nIn.value = v === 'm' ? r.n : r.each; refresh(); });
    nIn.addEventListener('input', () => { const v = Math.max(1, +nIn.value || 1); if (r.per === 'm') r.n = v; else r.each = v; refresh(); });
    const px = h('span', { class: 'm3px' }, nIn, perSeg);
    const show = () => { px.style.visibility = r.as === 'strips' && r.strips.length || r.as === 'edges' ? '' : 'hidden'; };
    // Edges only where they are something else than its strips
    const asSeg = seg([...(r.strips.length ? [['strips', 'Strips']] : []), ...(r.solid && r.edges.length ? [['edges', 'Edges']] : []), ['dots', 'Dots'], ['skip', 'Skip']], r.as, v => { r.as = v; show(); refresh(); });
    show();
    r.cap = h('small');
    return h('div', { class: 'm3part' }, h('div', { class: 'm3name' }, h('b', { title: r.name }, r.name), r.cap), asSeg, px);
  };
  openBox('Import 3D model (beta)', [
    h('p', null, file.name, ': ', size),
    pic,
    row('Up', seg([['y', 'Y'], ['z', 'Z']], opt.up, v => { opt.up = v; refresh(); })),
    row('Units', selectEl(MODEL_UNITS.map(u => [u[0], u[1]]), opt.unit, v => { opt.unit = v; refresh(); }, { aria: 'The file’s units' })),
    h('div', { class: 'm3parts' }, rows.map(partRow)),
    sum],
  [['Cancel'], ['Import', () => import3d(file.name, rows, up, pixelsOf), { main: true, id: 'm3ok' }]], { cls: 'm3imp' });
  refresh();
}
// The model at an angle, its strips as thin lines and its dots as small squares, what is skipped faint
function drawModelPic(cv2, rows, up) {
  stageLook();
  const s = sharp(cv2);
  if (!s) return;
  s.c.fillStyle = SC.canvas; s.c.fillRect(0, 0, s.w, s.h);
  const items = rows.flatMap(r => { const skip = r.as === 'skip', alpha = skip ? 0.25 : 1, { strips, dots } = rowGives(skip ? { ...r, as: r.strips.length ? 'strips' : 'dots' } : r); return [...strips.map(q => ({ alpha, closed: q.closed, P: q.p.flatMap(up) })), ...(dots.length ? [{ alpha, dots: true, P: dots.flatMap(q => up(q.p)) }] : [])]; });
  const V = fitIn(items.map(q => q.P), PIC_M(), 14, 14, s.w - 28, s.h - 28);
  items.forEach((q, i) => (q.dots ? squares(s.c, V[i], SC.canvasSel, clamp(apart(V[i]) * 0.4, 1.2, 2.5), q.alpha) : thinLine(s.c, V[i], SC.canvasSel, { alpha: q.alpha, closed: q.closed })));
}

/* ---------- the fixtures ---------- */
function import3d(name, rows, up, pixelsOf) {
  const gives = rows.map(r => [r, rowGives(r)]), all = gives.flatMap(([, g]) => [...g.strips.flatMap(s => s.p), ...g.dots.map(d => d.p)]).map(up);
  if (!all.length) return;
  const { lo, hi } = boxOf3(all), mid = lo.map((v, q) => (v + hi[q]) / 2);
  // as large in space as it is drawn on the canvas
  const { k, at } = sketch3(all), flat = p => at(up(p)), place = p => up(p).map((v, q) => r3((v - mid[q]) * k));
  if (geomDirty) rebuildGeometry();
  const by = besideRig({ lo: lo.map((v, q) => (v - mid[q]) * k), hi: hi.map((v, q) => (v - mid[q]) * k) }, floorY()), there = p => p.map((v, q) => r3(v + by[q]));   // (next to a rig there already)
  const made = [], names = new Set(project.fixtures.map(f => f.name)), last = new Map();
  const nameFor = (base, alone) => { let n = last.get(base) || (alone ? 1 : 0), s = alone ? base : `${base} ${++n}`; while (names.has(s)) s = `${base} ${++n}`; last.set(base, n); names.add(s); return s; };
  for (const [r, { strips, dots }] of gives) {
    // each named by its object, numbered where that gives several
    const list = [], from = new Map(), of = x => x.of.slice(0, 40) || 'Part';
    for (const x of [...strips, ...dots]) from.set(of(x), (from.get(of(x)) || 0) + 1);
    for (const s of strips) {
      const p = s.p.map(place), n = pixelsOf(r, s), name = nameFor(of(s), from.get(of(s)) === 1);
      if (p.length === 2) { const [x1, y1] = flat(s.p[0]), [x2, y2] = flat(s.p[1]); list.push(newFixture('line', { name, x1, y1, x2, y2, pixels: n, a3: there(p[0]), b3: there(p[1]) })); }
      else list.push(newFixture('path', { name, pts: s.p.flatMap(flat), closed: !!s.closed, pixels: n, p3: p.flatMap(there) }));
    }
    for (const d of dots) {
      const [cx, cy] = flat(d.p), [x, y, z] = there(place(d.p));
      list.push(newFixture('dot', { name: nameFor(of(d), from.get(of(d)) === 1), cx, cy, size: 8, t3: { x, y, z, rx: 0, ry: 0, rz: 0 } }));
    }
    if (list.length > 1) { const g = { id: uid(), name: r.name.slice(0, 40) || 'Part', tag: '', open: false }; project.groups.push(g); list.forEach(f => { f.group = g.id; }); }
    for (const f of list) made.push(f);
  }
  project.fixtures = project.fixtures.concat(made);
  ui.sel = new Set(made.map(f => f.id));
  markGeom(); rebuildGeometry(); normalizeGroups(); commit(); onSelection();
  if (!shows3()) set3dView(true);
  fit3d();
  toast(`${name}: ${made.length} fixtures, ${fmtN(made.reduce((a, f) => a + pixelCount(f), 0))} pixels, placed in space. Patch them with right-click → Patch to.`);
}
