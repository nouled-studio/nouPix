// nouPix · js/import3d.js
// Import a 3D model as fixtures placed in space: OBJ, STL, glTF (.gltf with its data inside, .glb) and DXF. A model is
// read into parts (OBJ's objects and groups, glTF's meshes, DXF's layers, STL's solids), each with its points, lines
// (polylines as drawn) and faces (`readModel`). A part becomes strips (its lines, and the edges of its faces where they
// fold: a cube's twelve, not the diagonals of its triangles; joined where only two meet, so a ring of a column is one
// strip, `modelStrips`), dots at its points, or nothing; a strip's pixels so many per metre in the file's units, or
// a number each. The window (`import3dDialog`) shows the parts, the model's size and a picture of it; the fixtures come
// fitted to the canvas, placed in space (a strip by its ends, `a3`/`b3`, or through its points, `p3`; a dot by `t3`),
// drawn on the canvas as seen from the front, each part a group; one step of undo (`import3d`).

// The lowest and highest of each axis over many points (spreading a big model's points into Math.min would overflow)
function boxOf3(pts) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const p of pts) for (let q = 0; q < 3; q++) { if (p[q] < lo[q]) lo[q] = p[q]; if (p[q] > hi[q]) hi[q] = p[q]; }
  return { lo, hi };
}
const MODEL_UNITS = [['mm', 'mm', 0.001], ['cm', 'cm', 0.01], ['m', 'm', 1], ['in', 'inches', 0.0254], ['ft', 'feet', 0.3048]];

/* ---------- reading ---------- */
function newPart(name) { return { name, pts: [], lines: [], faces: [], points: [] }; }
// OBJ: v, l, f, p; o and g start parts; indices from 1, negative from the end
function readObj(text) {
  const V = [], parts = [];
  let cur = null;
  const part = () => cur || (cur = newPart('Model'), parts.push(cur), cur);
  const map = new Map();   // global vertex → this part's
  const idx = (P, t) => { let i = parseInt(t, 10); i = i < 0 ? V.length + i : i - 1; if (!(i >= 0 && i < V.length)) return -1; const key = P.name + '|' + i; if (!map.has(key)) { map.set(key, P.pts.length); P.pts.push(V[i]); } return map.get(key); };
  for (const raw of text.split(/\r?\n/)) {
    const t = raw.trim().split(/\s+/), k = t[0];
    if (k === 'v') V.push([+t[1] || 0, +t[2] || 0, +t[3] || 0]);
    else if (k === 'o' || k === 'g') { const name = t.slice(1).join(' ') || 'Part'; cur = parts.find(p => p.name === name) || null; if (!cur) { cur = newPart(name); parts.push(cur); } }
    else if (k === 'l' || k === 'f' || k === 'p') {
      const P = part(), ids = t.slice(1).map(s => idx(P, s.split('/')[0])).filter(i => i >= 0);
      if (k === 'l' && ids.length > 1) P.lines.push(ids);
      else if (k === 'f' && ids.length > 2) P.faces.push(ids);
      else if (k === 'p') P.points.push(...ids);
    }
  }
  if (!parts.length && V.length) { const P = newPart('Model'); P.pts = V.slice(); P.points = V.map((_, i) => i); parts.push(P); }
  return parts.filter(p => p.pts.length);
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
  for (const raw of new TextDecoder().decode(buf).split(/\r?\n/)) {
    const t = raw.trim().split(/\s+/);
    if (t[0] === 'solid') { P = newPart(t.slice(1).join(' ') || 'Model'); parts.push(P); }
    else if (t[0] === 'vertex') { if (!P) { P = newPart('Model'); parts.push(P); } face.push(P.pts.length); P.pts.push([+t[1], +t[2], +t[3]]); }
    else if (t[0] === 'endloop') { if (face.length > 2) P.faces.push(face); face = []; }
  }
  return parts.filter(p => p.pts.length);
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
  const buffers = (json.buffers || []).map((b, i) => {
    if (!b.uri) return i === 0 ? bin : null;
    const m = /^data:[^,]*;base64,(.*)$/.exec(b.uri);
    if (!m) throw new Error(`its data is in another file (${b.uri}): export it as .glb`);
    const s = atob(m[1]), u = new Uint8Array(s.length); for (let k = 0; k < s.length; k++) u[k] = s.charCodeAt(k);
    return u.buffer;
  });
  const read = ai => {
    const a = json.accessors[ai], bv = json.bufferViews[a.bufferView], B = buffers[bv.buffer];
    if (!B) throw new Error('a buffer is missing');
    const comps = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 }[a.type] || 1, size = { 5126: 4, 5125: 4, 5123: 2, 5121: 1, 5122: 2, 5120: 1 }[a.componentType];
    const stride = bv.byteStride || comps * size, base = (bv.byteOffset || 0) + (a.byteOffset || 0), d = new DataView(B), out = [];
    const get = o => (a.componentType === 5126 ? d.getFloat32(o, true) : a.componentType === 5125 ? d.getUint32(o, true) : a.componentType === 5123 ? d.getUint16(o, true) : a.componentType === 5122 ? d.getInt16(o, true) : a.componentType === 5120 ? d.getInt8(o) : d.getUint8(o));
    for (let i = 0; i < a.count; i++) { const row = []; for (let c = 0; c < comps; c++) row.push(get(base + i * stride + c * size)); out.push(comps === 1 ? row[0] : row); }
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
  const walk = (ni, parent) => {
    const n = json.nodes[ni], M = mul(parent, local(n));
    if (n.mesh != null) {
      const mesh = json.meshes[n.mesh], P = newPart(n.name || mesh.name || `Mesh ${parts.length + 1}`);
      for (const pr of mesh.primitives || []) {
        if (pr.attributes.POSITION == null) continue;
        const o = P.pts.length, pos = read(pr.attributes.POSITION).map(([x, y, z]) => [M[0] * x + M[4] * y + M[8] * z + M[12], M[1] * x + M[5] * y + M[9] * z + M[13], M[2] * x + M[6] * y + M[10] * z + M[14]]);
        P.pts.push(...pos);
        const ix = (pr.indices != null ? read(pr.indices) : pos.map((_, i) => i)).map(i => i + o), mode = pr.mode ?? 4;
        if (mode === 4) for (let i = 0; i + 2 < ix.length; i += 3) P.faces.push([ix[i], ix[i + 1], ix[i + 2]]);
        else if (mode === 5) for (let i = 0; i + 2 < ix.length; i++) P.faces.push(i % 2 ? [ix[i + 1], ix[i], ix[i + 2]] : [ix[i], ix[i + 1], ix[i + 2]]);
        else if (mode === 6) for (let i = 1; i + 1 < ix.length; i++) P.faces.push([ix[0], ix[i], ix[i + 1]]);
        else if (mode === 1) for (let i = 0; i + 1 < ix.length; i += 2) P.lines.push([ix[i], ix[i + 1]]);
        else if (mode === 3) P.lines.push(ix);
        else if (mode === 2) P.lines.push(ix.concat(ix[0]));
        else if (mode === 0) P.points.push(...ix);
      }
      if (P.pts.length) parts.push(P);
    }
    for (const c of n.children || []) walk(c, M);
  };
  const scene = (json.scenes || [])[json.scene || 0];
  for (const ni of scene ? scene.nodes : (json.nodes || []).map((_, i) => i)) walk(ni, I);
  return parts;
}
// DXF (text): LINE, LWPOLYLINE, POLYLINE with its VERTEXes, 3DFACE and POINT in its ENTITIES; a part per layer
function readDxf(text) {
  const L = text.split(/\r?\n/), ents = [];
  let inEnt = false, e = null;
  for (let i = 0; i + 1 < L.length; i += 2) {
    const c = +L[i].trim(), v = L[i + 1].trim();
    if (c === 0) {
      if (e) ents.push(e);
      e = null;
      if (v === 'SECTION') continue;
      if (v === 'ENDSEC') { inEnt = false; continue; }
      if (inEnt) e = { type: v, g: [] };
    } else if (c === 2 && !e && v === 'ENTITIES') inEnt = true;
    else if (e) e.g.push([c, v]);
  }
  if (e) ents.push(e);
  const parts = new Map(), partOf = en => { const name = (en.g.find(([c]) => c === 8) || [0, '0'])[1]; if (!parts.has(name)) parts.set(name, newPart(name)); return parts.get(name); };
  const val = (en, c, d = 0) => { const x = en.g.find(([k]) => k === c); return x ? +x[1] : d; };
  const add = (P, p) => { P.pts.push(p); return P.pts.length - 1; };
  for (let k = 0; k < ents.length; k++) {
    const en = ents[k], P = () => partOf(en);
    if (en.type === 'LINE') { const p = P(); p.lines.push([add(p, [val(en, 10), val(en, 20), val(en, 30)]), add(p, [val(en, 11), val(en, 21), val(en, 31)])]); }
    else if (en.type === 'POINT') { const p = P(); p.points.push(add(p, [val(en, 10), val(en, 20), val(en, 30)])); }
    else if (en.type === '3DFACE') {
      const p = P(), q = [0, 1, 2, 3].map(j => [val(en, 10 + j), val(en, 20 + j), val(en, 30 + j)]);
      if (q[3].every((x, j) => x === q[2][j])) q.pop();
      p.faces.push(q.map(x => add(p, x)));
    } else if (en.type === 'LWPOLYLINE') {
      const p = P(), z = val(en, 38), ids = [];
      let x = null;
      for (const [c, v] of en.g) { if (c === 10) x = +v; else if (c === 20 && x !== null) { ids.push(add(p, [x, +v, z])); x = null; } }
      if (val(en, 70) & 1 && ids.length > 2) ids.push(ids[0]);
      if (ids.length > 1) p.lines.push(ids);
    } else if (en.type === 'POLYLINE') {
      const p = P(), ids = [], closed = val(en, 70) & 1;
      // (a polyface mesh's face records, flagged 128 without 64, are no points)
      for (k++; k < ents.length && ents[k].type === 'VERTEX'; k++) { const fl = val(ents[k], 70); if (!(fl & 128) || fl & 64) ids.push(add(p, [val(ents[k], 10), val(ents[k], 20), val(ents[k], 30)])); }
      if (closed && ids.length > 2) ids.push(ids[0]);
      if (ids.length > 1) p.lines.push(ids);
    }
  }
  return [...parts.values()].filter(p => p.pts.length);
}
function readModel(name, buf) {
  const ext = (name.split('.').pop() || '').toLowerCase(), text = () => new TextDecoder().decode(buf);
  if (ext === 'obj') return { parts: readObj(text()), up: 'y', unit: 'm' };
  if (ext === 'stl') return { parts: readStl(buf), up: 'z', unit: 'mm' };
  if (ext === 'gltf' || ext === 'glb') return { parts: readGltf(buf), up: 'y', unit: 'm' };
  if (ext === 'dxf') return { parts: readDxf(text()), up: 'z', unit: 'mm' };
  throw new Error('nouPix reads OBJ, STL, glTF (.glb) and DXF');
}

/* ---------- what becomes what ---------- */
// A part's strips as polylines of its points: its lines as drawn, and its faces' edges where they fold (an edge of one
// face, or between faces turned more than 20° from each other), joined through points where only two meet
function modelStrips(P) {
  const out = P.lines.map(l => l.slice());
  if (!P.faces.length) return out;
  // points at the same place are one (a mesh repeats them per face)
  const bx = boxOf3(P.pts), eps = Math.max(1e-9, Math.max(...bx.hi.map((v, q) => v - bx.lo[q])) * 1e-6);
  const keyOf = p => p.map(v => Math.round(v / eps)).join(','), canon = new Map(), id = P.pts.map(p => { const k = keyOf(p); if (!canon.has(k)) canon.set(k, canon.size === 0 ? 0 : canon.size); return canon.get(k); });
  const first = []; P.pts.forEach((p, i) => { if (first[id[i]] === undefined) first[id[i]] = i; });
  const normal = f => { let x = 0, y = 0, z = 0; for (let i = 0; i < f.length; i++) { const a = P.pts[f[i]], b = P.pts[f[(i + 1) % f.length]]; x += (a[1] - b[1]) * (a[2] + b[2]); y += (a[2] - b[2]) * (a[0] + b[0]); z += (a[0] - b[0]) * (a[1] + b[1]); } const l = Math.hypot(x, y, z) || 1; return [x / l, y / l, z / l]; };
  const edges = new Map();
  for (const f of P.faces) {
    const n = normal(f);
    for (let i = 0; i < f.length; i++) {
      const a = id[f[i]], b = id[f[(i + 1) % f.length]];
      if (a === b) continue;
      const k = a < b ? a + '|' + b : b + '|' + a;
      if (!edges.has(k)) edges.set(k, { a: Math.min(a, b), b: Math.max(a, b), ns: [] });
      edges.get(k).ns.push(n);
    }
  }
  const keep = [...edges.values()].filter(e => e.ns.length === 1 || e.ns.some(n => e.ns.some(m => n[0] * m[0] + n[1] * m[1] + n[2] * m[2] < Math.cos(20 * Math.PI / 180))));
  // joined into polylines through points where exactly two of them meet
  const at = new Map();
  for (const e of keep) for (const v of [e.a, e.b]) { if (!at.has(v)) at.set(v, []); at.get(v).push(e); }
  const used = new Set();
  const walk = (e, from) => { const run = [from]; let cur = e, v = from; for (;;) { used.add(cur); v = cur.a === v ? cur.b : cur.a; run.push(v); const next = at.get(v).length === 2 ? at.get(v).find(x => x !== cur && !used.has(x)) : null; if (!next) break; cur = next; } return run; };
  // from every corner and open end first (where other than two meet), then what is left are loops
  for (const [v, list] of at) if (list.length !== 2) for (const e of list) if (!used.has(e)) out.push(walk(e, v).map(x => first[x]));
  for (const e of keep) if (!used.has(e)) out.push(walk(e, e.a).map(x => first[x]));
  return out;
}

/* ---------- the window ---------- */
async function import3dDialog(file) {
  let model;
  try { model = readModel(file.name, await file.arrayBuffer()); } catch (err) { toast(`${file.name}: not a model nouPix can read (${err.message}).`, 'err'); return; }
  if (!model.parts.length) { toast(`${file.name}: nothing in it to make fixtures of.`, 'warn'); return; }
  const opt = { up: model.up, unit: model.unit };
  const rows = model.parts.map(P => {
    // its dots: its points, or else every place a point of it is (a mesh repeats them, once per face)
    const seen = new Set(), pts = (P.points.length ? P.points : P.pts.map((_, i) => i)).filter(i => { const key = P.pts[i].map(v => v.toPrecision(7)).join(','); return !seen.has(key) && seen.add(key); });
    const strips = modelStrips(P);
    return { P, strips, dots: pts, as: strips.length ? 'strips' : 'dots', per: 'm', n: 60, each: 30 };
  });
  const D = uiDocNow(), close = () => bg.remove();
  const up = p => (opt.up === 'z' ? [p[0], p[2], -p[1]] : p);
  let { lo, hi } = boxOf3(rows.flatMap(r => r.P.pts));
  const unitM = () => MODEL_UNITS.find(u => u[0] === opt.unit)[2];
  const size = h('span', { class: 'mono' }), sum = h('p', { class: 'note' }), pic = h('canvas', { width: 420, height: 180, class: 'm3pic', 'aria-label': 'The model' });
  const lenOf = (P, run) => { let L = 0; for (let i = 1; i < run.length; i++) L += Math.hypot(...[0, 1, 2].map(q => P.pts[run[i]][q] - P.pts[run[i - 1]][q])); return L; };
  const pixelsOf = (r, run) => (r.per === 'm' ? Math.max(1, Math.round(lenOf(r.P, run) * unitM() * r.n)) : Math.max(1, Math.round(r.each)));
  const refresh = () => {
    ({ lo, hi } = boxOf3(rows.flatMap(r => r.P.pts.map(up))));
    const s = [0, 1, 2].map(q => (hi[q] - lo[q]));
    const fmt = v => (v >= 100 ? Math.round(v) : +v.toPrecision(3));
    const [a, b, c] = opt.up === 'z' ? [s[0], s[2], s[1]] : s;
    size.textContent = `${fmt(a)} × ${fmt(b)} × ${fmt(c)} ${MODEL_UNITS.find(u => u[0] === opt.unit)[1]}`;
    let ns = 0, nd = 0, px = 0;
    for (const r of rows) {
      // each part says what it becomes, with its pixels
      const p = r.as === 'strips' ? r.strips.reduce((x, run) => x + pixelsOf(r, run), 0) : r.as === 'dots' ? r.dots.length : 0;
      if (r.as === 'strips') ns += r.strips.length; else if (r.as === 'dots') nd += r.dots.length;
      px += p;
      if (r.cap) r.cap.textContent = r.as === 'skip' ? 'Skipped' : r.as === 'dots' ? `${fmtN(r.dots.length)} dot${r.dots.length === 1 ? '' : 's'}` : `${r.strips.length} strip${r.strips.length === 1 ? '' : 's'} · ${fmtN(p)} px`;
    }
    sum.textContent = `${ns} strip${ns === 1 ? '' : 's'}${nd ? `, ${nd} dot${nd === 1 ? '' : 's'}` : ''} · ${fmtN(px)} pixels` + (ns + nd > 3000 ? ' · that is a lot of fixtures: skip parts, or use fewer.' : '');
    drawModelPic(pic, rows, up);
  };
  const partRow = r => {
    const nIn = h('input', { type: 'number', min: 1, step: 1, value: r.per === 'm' ? r.n : r.each, 'aria-label': `${r.P.name}: pixels` });
    const perSeg = seg([['m', 'per m'], ['each', 'each']], r.per, v => { r.per = v; nIn.value = v === 'm' ? r.n : r.each; refresh(); });
    nIn.addEventListener('input', () => { const v = Math.max(1, +nIn.value || 1); if (r.per === 'm') r.n = v; else r.each = v; refresh(); });
    const px = h('span', { class: 'm3px' }, nIn, perSeg);
    const show = () => { px.style.visibility = r.as === 'strips' ? '' : 'hidden'; };
    const asSeg = seg([...(r.strips.length ? [['strips', 'Strips']] : []), ['dots', 'Dots'], ['skip', 'Skip']], r.as, v => { r.as = v; show(); refresh(); });
    show();
    r.cap = h('small');
    return h('div', { class: 'm3part' }, h('div', { class: 'm3name' }, h('b', null, r.P.name), r.cap), asSeg, px);
  };
  const bg = h('div', { class: 'modal-bg', onclick: e => { if (e.target === bg) close(); } },
    h('div', { class: 'modal m3imp', role: 'dialog', 'aria-label': 'Import 3D model' },
      h('header', null, 'Import 3D model'),
      h('div', { class: 'mb' },
        h('p', null, file.name, ': ', size),
        pic,
        row('Up', seg([['y', 'Y'], ['z', 'Z']], opt.up, v => { opt.up = v; refresh(); })),
        row('Units', selectEl(MODEL_UNITS.map(u => [u[0], u[1]]), opt.unit, v => { opt.unit = v; refresh(); }, { aria: 'The file’s units' })),
        h('div', { class: 'm3parts' }, rows.map(partRow)),
        sum),
      h('footer', null,
        h('button', { class: 'btn', type: 'button', onclick: close }, 'Cancel'),
        h('button', { class: 'btn primary', type: 'button', id: 'm3ok', onclick: () => { close(); import3d(file.name, rows, up, pixelsOf); } }, 'Import'))));
  D.body.append(bg);
  refresh();
  bg.querySelector('.btn.primary').focus();
}
// The model at an angle, its strips as lines and its dots as dots, what is skipped faint
function drawModelPic(cv2, rows, up) {
  const c = cv2.getContext('2d'), W = cv2.width, H = cv2.height, M = mulM(axisM('x', 25), axisM('y', 35));
  stageLook();
  c.fillStyle = SC.canvas; c.fillRect(0, 0, W, H);
  const proj = p => { const v = mulV(M, up(p)); return [v[0], -v[1]]; };
  const pts = rows.flatMap(r => r.P.pts.map(proj));
  if (!pts.length) return;
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const [x, y] of pts) { if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y; }
  const k = Math.min((W - 20) / Math.max(1e-9, x1 - x0), (H - 20) / Math.max(1e-9, y1 - y0)), at = p => { const [x, y] = proj(p); return [(W - (x1 - x0) * k) / 2 + (x - x0) * k, (H - (y1 - y0) * k) / 2 + (y - y0) * k]; };
  for (const r of rows) {
    c.globalAlpha = r.as === 'skip' ? 0.2 : 1;
    c.strokeStyle = SC.canvasSel; c.fillStyle = SC.canvasSel; c.lineWidth = 1;
    if (r.as === 'dots') for (const i of r.dots) { const [x, y] = at(r.P.pts[i]); c.fillRect(x - 1, y - 1, 2, 2); }
    else for (const run of r.strips) { c.beginPath(); run.forEach((i, j) => { const [x, y] = at(r.P.pts[i]); (j ? c.lineTo : c.moveTo).call(c, x, y); }); c.stroke(); }
  }
  c.globalAlpha = 1;
}

/* ---------- the fixtures ---------- */
function import3d(name, rows, up, pixelsOf) {
  const W = project.settings.compW, H = project.settings.compH;
  const all = rows.filter(r => r.as !== 'skip').flatMap(r => r.P.pts.map(up));
  if (!all.length) return;
  const { lo, hi } = boxOf3(all), mid = lo.map((v, q) => (v + hi[q]) / 2);
  // fitted to the canvas as seen from the front, keeping its proportions; its depth the same scale
  const k = Math.min(W * 0.8 / Math.max(1e-9, hi[0] - lo[0]), H * 0.8 / Math.max(1e-9, hi[1] - lo[1]));
  const place = p => { const q = up(p); return [0, 1, 2].map(j => r3((q[j] - mid[j]) * k)); };
  const flat = p => [r3(W / 2 + p[0]), r3(H / 2 - p[1])];
  const made = [], names = new Set(project.fixtures.map(f => f.name));
  const nameFor = base => { let n = 1, s = `${base} ${n}`; while (names.has(s)) s = `${base} ${++n}`; names.add(s); return s; };
  for (const r of rows) {
    if (r.as === 'skip') continue;
    const list = [], base = r.P.name.slice(0, 40) || 'Part';
    if (r.as === 'strips') for (const run of r.strips) {
      const p = run.map(i => place(r.P.pts[i])), closed = run.length > 3 && run[0] === run[run.length - 1], n = pixelsOf(r, run);
      if (closed) p.pop();
      if (p.length === 2) { const [x1, y1] = flat(p[0]), [x2, y2] = flat(p[1]); list.push(newFixture('line', { name: nameFor(base), x1, y1, x2, y2, pixels: n, a3: p[0], b3: p[1] })); }
      else list.push(newFixture('path', { name: nameFor(base), pts: p.flatMap(flat), closed, pixels: n, p3: p.flat() }));
    } else for (const i of r.dots) {
      const p = place(r.P.pts[i]), [cx, cy] = flat(p);
      list.push(newFixture('dot', { name: nameFor(base), cx, cy, size: 8, t3: { x: p[0], y: p[1], z: p[2], rx: 0, ry: 0, rz: 0 } }));
    }
    if (list.length > 1) { const g = { id: uid(), name: base, tag: '', open: false }; project.groups.push(g); list.forEach(f => { f.group = g.id; }); }
    made.push(...list);
  }
  project.fixtures.push(...made);
  ui.sel = new Set(made.map(f => f.id));
  markGeom(); rebuildGeometry(); normalizeGroups(); commit(); onSelection();
  set3dView(true); fit3d();
  toast(`${name}: ${made.length} fixtures, ${fmtN(made.reduce((a, f) => a + pixelCount(f), 0))} pixels, placed in space. Patch them with right-click → Patch to.`);
}
