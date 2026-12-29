// nouPix · js/ui-draw3.js
// The drawing tools in 3D: a strip, a matrix, a circle, a dot, a path or a curve drawn in space with the tools of the canvas
// (ui-stage.js). They draw on a plane, shown as a grid round the pointer: the one that faces the view most (the floor, the
// front or the side), so from Front, Side or Top it is as drawing on the canvas. With a tool in hand the left button only
// draws: the view turns with the middle button or Alt, moves with the right one and comes nearer with the wheel, also
// halfway through a curve, whose plane stays where it was begun. Each comes with its place in space and a drawing on the canvas.

const TOOLS3 = new Set(['line', 'matrix', 'circle', 'dot', 'path', 'pen']);
const PLANES3 = ['On the side', 'On the floor', 'On the front'];
const HINTS3 = {
  line: 'drag a strip, onto another’s end to join it · Shift: along X, Y or Z',
  matrix: 'drag a rectangle · Shift for a square',
  circle: 'drag from the centre outwards',
  dot: 'click to place one',
  path: 'click to add points · Shift: along X, Y or Z · double-click or Enter to finish',
  pen: 'click for a corner, drag for a curve · click the first point to close · double-click or Enter to finish',
};
const drawing3 = () => TOOLS3.has(ui.tool) && !mappingLocked();

/* ---------- the plane ---------- */
let plane3 = null, spot3 = null, draft3 = null;   // the plane under the tool, the place on it under the pointer, and what is being drawn
// Which it is (q: the axis it faces, X, Y or Z), how far along that axis (at), and which ways are right and up on it as the view
// sees it (u, v; with n, towards the view, right-handed). It goes through what is selected when that lies on such a plane, else
// where one last drew facing that way in this project, else through the rig's middle, or its floor
let last3 = { pid: null, at: [] };
function planeNow() {
  const M = camM(cam3()), away = [M[6], M[7], M[8]], q = mostly(away), to = (k, by) => AXIS3[k].map(v => v * (by < 0 ? -1 : 1));
  const n = to(q, away[q]), v = q !== 1 ? AXIS3[1] : Math.abs(M[3]) > Math.abs(M[5]) ? to(0, M[3]) : to(2, M[5]);
  const B = bounds3(selected().filter(f => f._p3)), rig = (shown3 && shown3.B) || ROOM3, g = project.settings.grid, last = last3.pid === project.id ? last3.at[q] : undefined;
  return { q, n, v, u: v3.cross(v, n), at: B && B.size[q] < 1 ? r3(B.c[q]) : last ?? (q === 1 ? floorY() ?? rig.lo[1] : g > 0 ? Math.round((rig.lo[q] + rig.hi[q]) / 2 / g) * g : (rig.lo[q] + rig.hi[q]) / 2) };
}
// A place in space as the canvas counts them on that plane (x to the right, y down, the canvas's middle at 0), and back
const onto3 = (pl, p) => [project.settings.compW / 2 + v3.dot(p, pl.u), project.settings.compH / 2 - v3.dot(p, pl.v)];
const outOf3 = (pl, x, y) => [0, 1, 2].map(k => pl.u[k] * (x - project.settings.compW / 2) + pl.v[k] * (project.settings.compH / 2 - y) + (pl.o ? pl.o[k] : k === pl.q ? pl.at : 0));
// The place under the pointer: another fixture's end close to it on screen (e: that end), else on the plane, on the grid (Alt: free)
let ends3 = { of: null, list: [] };
function spotAt(pl, sx, sy, e) {
  if (ends3.of !== shown3) ends3 = { of: shown3, list: endsOnScreen(() => true) };
  const hit = !e.altKey && nearestEnd(ends3.list, sx, sy);
  if (hit) return { p: hit.e.p.slice(), end: hit.e };
  const p = onPlane(ray3(sx, sy), AXIS3[pl.q].map(v => v * pl.at), AXIS3[pl.q]), g = project.settings.grid;
  if (!p || v3.far(p, cam3().t) > 30 * cam3().dist) return null;   // (past the plane's horizon)
  return { p: p.map((v, k) => (k === pl.q ? pl.at : ui.snap && !e.altKey && g > 0 ? Math.round(v / g) * g : v)) };
}
// With Shift: along X, Y or Z from the last point, whichever runs on screen the way the pointer has gone; up from the floor, too
function alongAxis(from, sx, sy, e) {
  const C = cam3(), M = camM(C), [x0, y0] = proj3(C, M, from), dx = sx - x0, dy = sy - y0, g = project.settings.grid;
  const ways = AXIS3.map((a, q) => { const [x, y] = proj3(C, M, from.map((v, k) => v + a[k])); return { q, x: x - x0, y: y - y0, l: Math.hypot(x - x0, y - y0) }; }), seen = Math.max(...ways.map(w => w.l)) * 0.12;
  const { q } = ways.filter(w => w.l > seen).reduce((a, b) => (Math.abs(dx * b.x + dy * b.y) / b.l > Math.abs(dx * a.x + dy * a.y) / a.l ? b : a));
  // where the axis passes closest to what is under the pointer
  const r = ray3(sx, sy), w = v3.sub(from, r.eye), b = r.dir[q], c = v3.dot(r.dir, r.dir), t = (b * v3.dot(r.dir, w) - c * w[q]) / (c - b * b || 1e-9);
  return { p: from.map((v, k) => (k === q ? (ui.snap && !e.altKey && g > 0 ? Math.round((v + t) / g) * g : v + t) : v)) };
}

/* ---------- what a tool draws ---------- */
// A fixture drawn on the plane as on the canvas, put in its place in space
function stand3(f, pl) {
  const [x, y, z] = outOf3(pl, ...center2(f)).map(r3), { u, v, n } = pl, [rx, ry, rz] = f.type === 'dot' ? [0, 0, 0] : eulerOf([u[0], v[0], n[0], u[1], v[1], n[1], u[2], v[2], n[2]]);
  f.t3 = { x, y, z, rx, ry, rz };
  return f;
}
function strip3(a, b) { return newFixture('line', { a3: a.map(r3), b3: b.map(r3), pixels: drawnPixels(v3.far(a, b), 2, 1) }); }
// From one place to another: a strip by its two ends, anything else as on the canvas
function drawn3(type, pl, a, b, e) { return type === 'line' ? strip3(a, b) : stand3(draftFrom(type, ...onto3(pl, a), ...onto3(pl, b), e), pl); }
// Its drawing on the canvas, as the ready-made shapes are drawn there (sketch3) but as large as in space: what is at Z 0 just
// where it is, what is further back up and to the right. An end joined to another fixture's is drawn at that one's, and what
// goes on from there with it. All of it inside the zone picked, which so lights it. spots: the places it goes through
function drawIn2(f, spots, z = selZone()) {
  const { compW: W, compH: H } = project.settings, sketch = ([x, y, z]) => [W / 2 + x - z * LEAN[0], H / 2 - y + z * LEAN[1]];
  const own = f.a3 || f.p3;   // (its place in space its own: the drawing can be any size)
  if (own) {
    const drawn = s => s.end && s.end.drawn(), first = spots.find(s => s.end), by = s => { const a = drawn(s), b = sketch(s.p); return [a[0] - b[0], a[1] - b[1]]; };
    let off = first ? by(first) : [0, 0];
    const Q = spots.map(s => { if (s.end) { off = by(s); return drawn(s); } return sketch(s.p).map((v, k) => v + off[k]); }).flat().map(r3);
    if (f.type === 'line') [f.x1, f.y1, f.x2, f.y2] = Q; else f.pts = Q;
  } else { const [cx, cy] = center2(f), [x, y] = sketch([f.t3.x, f.t3.y, f.t3.z]); shiftFixture(f, x - cx, y - cy); }
  intoZone(f, z);
}
// A drawing moved so that all of it is in a zone, one that says nothing of its size in space as large as fits
function intoZone(f, z) {
  const own = f.a3 || f.p3, R = z || { x: 0, y: 0, w: project.settings.compW, h: project.settings.compH }, b = fixtureBounds(f), c = [(b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2], w = b.x1 - b.x0, h = b.y1 - b.y0;
  const k = own ? Math.min(1, 0.96 * R.w / (w || 1), 0.96 * R.h / (h || 1)) : 1, inside = (v, at, size, half) => (2 * half >= size ? at + size / 2 : clamp(v, at + half, at + size - 1 - half));
  const to = [inside(c[0], R.x, R.w, w * k / 2), inside(c[1], R.y, R.h, h * k / 2)], put = (v, q) => r3(to[q] + (v - c[q]) * k);
  if (f.type === 'line') { f.x1 = put(f.x1, 0); f.y1 = put(f.y1, 1); f.x2 = put(f.x2, 0); f.y2 = put(f.y2, 1); }
  else if (own) f.pts = f.pts.map((v, i) => put(v, i % 2));
  else shiftFixture(f, to[0] - c[0], to[1] - c[1]);
}
function add3(f, spots, pl) {
  if (last3.pid !== project.id) last3 = { pid: project.id, at: [] };
  if (!pl.o) last3.at[pl.q] = pl.at;
  drawIn2(f, spots, pl.zone);
  f.name = nextName(f.type);
  addFixture(f);
  if (!pl.zone) known3(cam3(), true);   // (the view stays where it is)
  toast(`${f.name} added: ${fmtN(pixelCount(f))} pixel${pixelCount(f) === 1 ? '' : 's'}`);
}
// One of the usual size with its middle at a place on the plane, and the places it goes through
function usual3(type, pl, p) {
  const f = defaultFixtureAt(type, ...onto3(pl, p));
  if (type !== 'line') return [stand3(f, pl), []];
  const spots = [[f.x1, f.y1], [f.x2, f.y2]].map(q => ({ p: outOf3(pl, ...q) }));
  return [strip3(spots[0].p, spots[1].p), spots];
}
// A path or a curve begun in 3D, finished: a path through its places in space, a curve as drawn on its plane
function pathIn3(d) {
  const f = newFixture('path', { pts: d.pts.slice(), closed: !!d.closed });
  if (d.pen) { if (d.ctl.some(v => v)) f.ctl = d.ctl.slice(); stand3(f, d.plane); } else f.p3 = d.spots.flatMap(s => s.p.map(r3));
  f.pixels = drawnPixels(f.p3 ? long3(f) : pathLength(f), 2, f.closed ? 0 : 1);
  add3(f, d.spots, d.plane);
  return f;
}

/* ---------- the pointer ---------- */
function drawDown3(e, sx, sy) {
  const going = pathDraft, pl = going ? going.plane : planeNow();
  if (!pl) return;   // (a path begun on the canvas goes on there)
  const last = going && going.spots.length ? going.spots[going.spots.length - 1].p : null, s = last && e.shiftKey && !going.pen ? alongAxis(last, sx, sy, e) : spotAt(pl, sx, sy, e);
  if (!s) return;
  if (!going) pl.at = s.p[pl.q];   // (begun on an end: through it)
  plane3 = pl; spot3 = s;
  if (ui.tool !== 'path' && ui.tool !== 'pen') { drag3 = { kind: 'draw', type: ui.tool, plane: pl, from: s, to: s, sx, sy, moved: false }; draft3 = drawn3(ui.tool, pl, s.p, s.p, e); return; }
  const d = going || (pathDraft = { pts: [], ctl: [], pen: ui.tool === 'pen', plane: pl, spots: [] }), n = d.pts.length / 2;
  if (d.pen && n >= 2) {   // a click on the first point closes it
    const C = cam3(), [x, y] = proj3(C, camM(C), d.spots[0].p);
    if (Math.hypot(sx - x, sy - y) <= 8) { d.closed = true; finishPath(); return; }
  }
  if (d.pen) s.p = outOf3(pl, ...onto3(pl, s.p));   // (a curve is flat: on its plane)
  d.pts.push(...onto3(pl, s.p)); d.ctl.push(0, 0, 0, 0); d.spots.push(s);
  if (d.pen) drag3 = { kind: 'pen', k: n, sx, sy };   // dragging pulls out its handles
}
// The tool over the 3D: the plane and the place under the pointer, and what is being drawn as far as there
function drawMove3(e, sx, sy) {
  const d = drag3, pl = d && d.plane ? d.plane : pathDraft ? pathDraft.plane : planeNow();
  cv.style.cursor = 'crosshair';
  plane3 = pl; toolHint(true); redrawStage();
  if (!pl) { spot3 = null; return; }
  if (d && d.kind === 'pen') {
    const p = pathDraft && onPlane(ray3(sx, sy), AXIS3[pl.q].map(v => v * pl.at), AXIS3[pl.q]), k = d.k;
    spot3 = null;
    if (p && Math.hypot(sx - d.sx, sy - d.sy) > 3) { const [x, y] = onto3(pl, p), ox = x - pathDraft.pts[2 * k], oy = y - pathDraft.pts[2 * k + 1]; pathDraft.ctl.splice(4 * k, 4, -ox, -oy, ox, oy); }
    return;
  }
  const from = d ? d.type === 'line' && d.from.p : pathDraft && !pathDraft.pen && pathDraft.spots.length ? pathDraft.spots[pathDraft.spots.length - 1].p : null;
  spot3 = (from && e.shiftKey ? alongAxis(from, sx, sy, e) : spotAt(pl, sx, sy, e)) || spot3;
  if (!d || !spot3) return;
  d.moved = d.moved || Math.hypot(sx - d.sx, sy - d.sy) > 4;
  d.to = spot3;
  draft3 = drawn3(d.type, pl, d.from.p, spot3.p, e);
}
function drawUp3(d) {
  if (d.kind !== 'draw') return;
  const [f, spots] = d.moved ? [draft3, [d.from, d.to]] : usual3(d.type, d.plane, d.from.p);   // (a click without a drag: one of the usual size there)
  draft3 = null;
  add3(f, spots, d.plane);
  if (f.type !== 'dot') setTool('select');   // dots are placed one after another, until Esc or another tool
}
function drawRest3() { plane3 = spot3 = draft3 = null; }   // (no tool in hand, or the pointer elsewhere)

/* ---------- on the canvas, where Flat shows a zone ---------- */
// The canvas's tools draw there through the eye that sees it (K: eyeOf, space.js), on the plane that faces it: through the middle of
// what is selected there, or of the zone's rig, or an end one begins on. What they draw is placed in space just where it shows. (With
// the other mappings, which bend the picture round the rig or pull it straight, it is drawn on the canvas, and stays there: addFixture)
function planeSeen(zone) {
  const K = eyeOf(zone), n = eyeM(K).slice(6), there = project.fixtures.filter(f => inZone(f) === zone), sel = there.filter(f => ui.sel.has(f.id)), B = bounds3(sel.length ? sel : there);
  return { K, zone, n, u: K.a, v: K.b.map(v => -v), o: n.map(v => (B ? v * v3.dot(n, B.c) : 0)), ends: ends2(zone) };
}
const beginOn = (pl, s) => { if (s.end) pl.o = pl.n.map(v => v * v3.dot(pl.n, s.p)); };
// A place on the canvas as that plane counts them, and as the tools have it: there (at), and through an eye in space (p)
const onto2 = ({ K }, x, y) => [project.settings.compW / 2 + (x - K.x) / K.s, project.settings.compH / 2 + (y - K.y) / K.s];
const spot2 = (pl, x, y) => ({ at: [x, y], p: pl && outOf3(pl, ...onto2(pl, x, y)) });
// Where a tool lands: on the grid; through an eye, on an end of another fixture that shows close to it (Alt: free), else in steps of
// the grid from the place before it (from)
function landOn(pl, x, y, e, from = null) {
  const hit = pl && !e.altKey && nearestEnd(pl.ends, x, y, 10 / ui.view.zoom), [x0, y0] = pl && from ? from.at : [0, 0];
  return hit ? { at: [hit.e.x, hit.e.y], p: hit.e.p.slice(), end: hit.e } : spot2(pl, x0 + snapV(x - x0, e), y0 + snapV(y - y0, e));
}
// A path or a curve drawn so, as one begun in 3D has it (pathIn3)
const pathSeen = d => Object.assign({}, d, { plane: d.pl, pts: d.spots.flatMap(s => onto2(d.pl, ...s.at)), ctl: d.ctl.map(v => v / d.pl.K.s) });
// A fixture of the usual size added at a place on the canvas (the menus' Add): where Flat shows a zone, in space
function addAt(type, x, y) {
  const z = heldAt(x, y);
  if (eyeOf(z)) { const pl = planeSeen(z); add3(...usual3(type, pl, spot2(pl, x, y).p), pl); return; }
  const f = defaultFixtureAt(type, x, y);
  f.name = nextName(type);
  addFixture(f, { drawn: true });
}

/* ---------- how it shows ---------- */
function drawTool3(C, M) {
  const pl = plane3 && drawing3() ? plane3 : null, d = pathDraft && pathDraft.plane ? pathDraft : null;
  if (!pl && !d) return;
  const on = p => proj3(C, M, p), way = pts => { ctx.beginPath(); pts.forEach((p, i) => { const [x, y] = on(p); (i ? ctx.lineTo : ctx.moveTo).call(ctx, x, y); }); };
  ctx.save();
  if (pl && spot3) {
    // the plane, a grid round the pointer that fades away from it
    const [x, y, , k] = on(spot3.p), U = v3.dot(spot3.p, pl.u), V = v3.dot(spot3.p, pl.v), N = 6;
    let g = project.settings.grid > 0 ? project.settings.grid : 10;
    while (g * k < 16) g *= 2;
    const a = Math.round(U / g), b = Math.round(V / g), at = (i, j) => pl.u.map((v, q) => v * i * g + pl.v[q] * j * g + (q === pl.q ? pl.at : 0)), fade = ctx.createRadialGradient(x, y, 0, x, y, N * g * k);
    fade.addColorStop(0, withAlpha(SC.canvasSel, 0.5)); fade.addColorStop(1, withAlpha(SC.canvasSel, 0));
    ctx.strokeStyle = fade; ctx.lineWidth = 1;
    for (let i = -N; i <= N; i++) { way([at(a + i, b - N), at(a + i, b + N)]); ctx.stroke(); way([at(a - N, b + i), at(a + N, b + i)]); ctx.stroke(); }
  }
  ctx.strokeStyle = ctx.fillStyle = SC.canvasSel;
  if (draft3) {
    const f = draft3, P = fx3(f, computePoints(f)), n = P.length / 3, sp = new Float32Array(2 * n);
    f._n = n;
    for (let i = 0; i < n; i++) { const [x, y] = on([P[3 * i], P[3 * i + 1], P[3 * i + 2]]); sp[2 * i] = x; sp[2 * i + 1] = y; }
    ctx.setLineDash([5, 4]); ctx.lineWidth = 1.2; ctx.stroke(linePath(f, sp, n, 4)); ctx.setLineDash([]);
    for (let i = 0; i < n; i++) ctx.fillRect(sp[2 * i] - 1.5, sp[2 * i + 1] - 1.5, 3, 3);
  }
  if (d && d.spots.length) {
    // so far, and on to the pointer
    const next = spot3 && !(drag3 && drag3.kind === 'pen') ? spot3.p : null, two = d.pen ? pathPoly({ pts: next ? d.pts.concat(onto3(d.plane, next)) : d.pts, ctl: next ? d.ctl.concat(0, 0, 0, 0) : d.ctl, closed: false }) : null;
    ctx.setLineDash([5, 4]); ctx.lineWidth = 1.5;
    way(two ? Array.from({ length: two.length / 2 }, (_, i) => outOf3(d.plane, two[2 * i], two[2 * i + 1])) : d.spots.map(s => s.p).concat(next ? [next] : [])); ctx.stroke(); ctx.setLineDash([]);
    if (d.pen) for (const o of [0, 2]) {   // the handles of the last point
      const k = d.pts.length / 2 - 1, hx = d.ctl[4 * k + o], hy = d.ctl[4 * k + o + 1];
      if (!hx && !hy) continue;
      const tip = outOf3(d.plane, d.pts[2 * k] + hx, d.pts[2 * k + 1] + hy), [x, y] = on(tip);
      ctx.lineWidth = 1; way([d.spots[k].p, tip]); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, 3.5, 0, 6.2832); ctx.fill();
    }
    for (const s of d.spots) { const [x, y] = on(s.p); ctx.fillRect(x - 3.5, y - 3.5, 7, 7); }
  }
  if (pl && spot3) { const [x, y] = on(spot3.p); if (spot3.end) drawPixelMark(x, y); ctx.beginPath(); ctx.arc(x, y, 2.5, 0, 6.2832); ctx.fill(); }
  ctx.restore();
}
