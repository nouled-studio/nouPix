// nouPix · js/ui-3d.js
// 3D in the interface, kept to what is needed: one toggle on the stage bar shows the rig in space instead of the
// canvas (draw3d: a camera that orbits, pans and zooms, points of view from the axes in its corner, the LEDs in the
// colours they send; fixtures picked, selected and moved there; with Wiring, the patch drawn over it), the mapping
// onto the rig as a section of the Content tab, and a fixture's place in space in the Inspector. Space and the
// mapping are in space.js; what the buttons do in actions.js.

const in3d = () => ui.view3 === true;
// Colours that tell outputs apart on the rig, in turn
const OUT_COLORS = ['#3cc8ff', '#ffb341', '#a7f432', '#ff5fd2', '#9d8cff', '#ff7a59', '#4fe0b0', '#f5e663'];
const CAM_VIEWS = { iso: [-35, 25], front: [0, 0], side: [-90, 0], top: [0, 89.9] };

/* ---------- the camera ---------- */
function cam3() {
  // another project opened: its rig in view
  if (!ui.cam3 || ui.cam3.pid !== project.id) { ui.cam3 = { yaw: -35, pitch: 25, dist: 1000, t: [0, 0, 0], pid: project.id }; fit3d(); }
  return ui.cam3;
}
// The rig in the middle, at a distance that shows all of it
function fit3d() {
  const C = ui.cam3 || (ui.cam3 = { yaw: -35, pitch: 25, dist: 1000, t: [0, 0, 0] });
  const B = bounds3(project.fixtures.filter(f => f._p3));
  if (!B) { C.t = [0, 0, 0]; C.dist = Math.max(project.settings.compW, project.settings.compH) * 1.6; return; }
  C.t = B.c.slice();
  C.dist = Math.max(200, Math.hypot(...B.size) * 1.5);
  C.n = project.fixtures.length;
  redrawStage();
}
function setCamView(v) { const C = cam3(); [C.yaw, C.pitch] = CAM_VIEWS[v]; redrawStage(); }
// The camera's turn: about Y by -yaw, then about X by pitch (as Frontal projects, space.js)
const camM = C => mulM(axisM('x', C.pitch), axisM('y', -C.yaw));
const focal = () => Math.min(VW, VH) * 1.1;
// A point in space on screen: x, y and how far in front of the camera (≤ 0: behind it)
function proj3(C, M, p) {
  const v = mulV(M, [p[0] - C.t[0], p[1] - C.t[1], p[2] - C.t[2]]), d = C.dist - v[2], s = focal() / Math.max(d, 1e-3);
  return [VW / 2 + v[0] * s, VH / 2 - v[1] * s, d, s];
}
// The ray under a point on screen, from the camera, in space
function ray3(sx, sy) {
  const C = cam3(), M = camM(C), T = [M[0], M[3], M[6], M[1], M[4], M[7], M[2], M[5], M[8]], F = focal();
  const eye = mulV(T, [0, 0, C.dist]).map((v, q) => v + C.t[q]);
  const dir = mulV(T, [(sx - VW / 2) / F, -(sy - VH / 2) / F, -1]);
  return { eye, dir };
}
// Where a ray meets the plane through p0 facing n
function onPlane(r, p0, n) {
  const k = dot3(r.dir, n);
  if (Math.abs(k) < 1e-6) return null;
  const t = dot3([p0[0] - r.eye[0], p0[1] - r.eye[1], p0[2] - r.eye[2]], n) / k;
  return t > 0 ? r.dir.map((v, q) => r.eye[q] + v * t) : null;
}

/* ---------- drawing ---------- */
let pick3 = null, glow3 = true, stamp3 = null, stampCv = null;
function stampStart() {
  const w = Math.max(1, Math.round(VW * DPR)), hh = Math.max(1, Math.round(VH * DPR));
  if (!stampCv) stampCv = document.createElement('canvas');
  if (stampCv.width !== w || stampCv.height !== hh) { stampCv.width = w; stampCv.height = hh; }
  ctx.fillStyle = SC.dot;   // read back as #rrggbb, whatever way the look writes it
  const img = new ImageData(w, hh), m = /^#([0-9a-f]{6})$/i.exec(ctx.fillStyle), v = m ? parseInt(m[1], 16) : 0x1a1a1a;
  return { img, buf: new Uint32Array(img.data.buffer), w, h: hh, off: (255 << 24) | ((v & 255) << 16) | (v & 0xff00) | (v >> 16) };
}
function stampDots(sp, n, D, r) {
  const { buf, w, h, off } = stamp3, R = Math.max(0.5, r * DPR), ri = Math.ceil(R), r2 = R * R;
  for (let i = 0, j = 0; i < n; i++, j += 3) {
    const cx = sp[2 * i] * DPR, cy = sp[2 * i + 1] * DPR;
    if (cx < -ri || cy < -ri || cx > w + ri || cy > h + ri) continue;
    const lit = D && D[j] + D[j + 1] + D[j + 2] > 6, c = lit ? (255 << 24) | (D[j + 2] << 16) | (D[j + 1] << 8) | D[j] : off;
    const x0 = Math.max(0, Math.floor(cx - R)), x1 = Math.min(w - 1, Math.ceil(cx + R)), y0 = Math.max(0, Math.floor(cy - R)), y1 = Math.min(h - 1, Math.ceil(cy + R));
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) {
      const dx = x + 0.5 - cx, dy = y + 0.5 - cy;
      if (R < 1.2 || dx * dx + dy * dy <= r2) buf[y * w + x] = c;
    }
  }
}
function stampEnd() {
  const S = stamp3;
  stampCv.getContext('2d').putImageData(S.img, 0, 0);
  ctx.drawImage(stampCv, 0, 0, VW, VH);
}   // the fixtures as last drawn on screen, for picking: [{ f, sp }]
function draw3d() {
  const C = cam3();
  // fixtures added: all of them in view (removing some leaves the view where it is)
  if (C.n !== project.fixtures.length) { if (project.fixtures.length > (C.n || 0)) fit3d(); else C.n = project.fixtures.length; }
  const M = camM(C);
  // black in both looks, as the canvas: the LEDs' light reads best on it
  ctx.fillStyle = SC.canvas; ctx.fillRect(0, 0, VW, VH);
  const list = project.fixtures.filter(f => f._p3 && f._n);
  const B = bounds3(list);
  if (B) drawFloor(C, M, B);
  drawAxes(M);
  // each fixture on screen, the farthest first
  const shown = [];
  for (const f of list) {
    const P = f._p3, n = f._n, sp = new Float32Array(n * 2);
    let depth = 0, scale = 0;
    for (let i = 0; i < n; i++) {
      const [x, y, d, s] = proj3(C, M, [P[3 * i], P[3 * i + 1], P[3 * i + 2]]);
      sp[2 * i] = x; sp[2 * i + 1] = y; depth += d; scale += s;
    }
    const step = n > 1 ? Math.hypot(P[3] - P[0], P[4] - P[1], P[5] - P[2]) : (f._pitch || 10);
    shown.push({ f, sp, depth: depth / n, r: clamp(step * (scale / n) * 0.36, 1.2, 9) });
  }
  shown.sort((a, b) => b.depth - a.depth);
  pick3 = shown;
  const total = list.reduce((a, f) => a + f._n, 0);
  glow3 = total <= 6000;
  // a big rig: every LED written into one picture, then drawn at once (a fill per colour costs too much there)
  stamp3 = total > 4000 ? stampStart() : null;
  const patching = ui.showWiring, where = patching ? patchPlaces() : null;
  for (const s of shown) drawFixture3(s, where);
  if (stamp3) stampEnd();
  if (patching) drawCables(shown, where);
  drawLabels3(shown, where);
  drawHandles3(C, M);
  if (project.space.map !== 'layout') { ctx.font = '10px ' + FONT_MONO; ctx.fillStyle = SC.muted; ctx.fillText(`${spaceMapOf(project.space.map).name} mapping`, 76, VH - 14); }
}
// A grid on the floor under the rig, in round steps
function drawFloor(C, M, B) {
  const span = Math.max(B.size[0], B.size[2], 100) * 1.6, step = niceStep(span / 10), y = B.lo[1];
  const x0 = Math.floor((B.c[0] - span / 2) / step) * step, z0 = Math.floor((B.c[2] - span / 2) / step) * step, k = Math.ceil(span / step);
  ctx.save(); ctx.strokeStyle = withAlpha(SC.canvasInk, 0.14); ctx.lineWidth = 1; ctx.beginPath();
  const seg = (a, b) => { const A = proj3(C, M, a), Bq = proj3(C, M, b); if (A[2] > 0 && Bq[2] > 0) { ctx.moveTo(A[0], A[1]); ctx.lineTo(Bq[0], Bq[1]); } };
  for (let i = 0; i <= k; i++) { seg([x0 + i * step, y, z0], [x0 + i * step, y, z0 + k * step]); seg([x0, y, z0 + i * step], [x0 + k * step, y, z0 + i * step]); }
  ctx.stroke(); ctx.restore();
}
// Which way X, Y and Z point, in the corner. They are also the points of view: a click on X looks from the side, on Y
// from above, on Z from the front, on the middle at an angle (gizmo3 keeps where they are, for down3)
let gizmo3 = [];
function drawAxes(M) {
  const ox = 40, oy = VH - 40, L = 22;
  gizmo3 = [{ v: 'iso', x: ox, y: oy }];
  ctx.save(); ctx.lineWidth = 1.5; ctx.font = '600 10px ' + FONT_MONO; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  for (const [name, v, col, view] of [['X', [1, 0, 0], SC.first, 'side'], ['Y', [0, 1, 0], SC.canvasSel, 'top'], ['Z', [0, 0, 1], SC.canvasInk, 'front']]) {
    const w = mulV(M, v), ex = ox + w[0] * L, ey = oy - w[1] * L, lx = ox + w[0] * (L + 9), ly = oy - w[1] * (L + 9);
    ctx.strokeStyle = col; ctx.fillStyle = col;
    ctx.beginPath(); ctx.moveTo(ox, oy); ctx.lineTo(ex, ey); ctx.stroke();
    ctx.fillText(name, lx, ly);
    gizmo3.push({ v: view, x: lx, y: ly });
  }
  ctx.beginPath(); ctx.arc(ox, oy, 2.5, 0, 6.2832); ctx.fillStyle = SC.canvasInk; ctx.fill();
  ctx.restore();
}
function drawFixture3(s, where) {
  const { f, sp, r } = s, n = f._n, D = f._disp, sel = ui.sel.has(f.id), hov = ui.hoverFx === f.id, at = where && where.get(f.id);
  // its line: the output's colour while patching, white when selected, else its group's or grey
  ctx.save();
  ctx.beginPath();
  for (let i = 0; i < n; i++) (i ? ctx.lineTo : ctx.moveTo).call(ctx, sp[2 * i], sp[2 * i + 1]);
  if (closed3(f) && n > 2) ctx.closePath();
  if (n === 1) { ctx.moveTo(sp[0] + r + 3, sp[1]); ctx.arc(sp[0], sp[1], r + 3, 0, 6.2832); }
  if (where) {
    ctx.strokeStyle = sel ? SC.canvasSel : at ? at.color : SC.muted;
    ctx.globalAlpha = at || sel ? 0.95 : 0.5; ctx.lineWidth = 1;
    if (!at) ctx.setLineDash([4, 4]);
  } else {
    ctx.strokeStyle = sel ? SC.canvasSel : fxTag(f) || SC.muted;
    ctx.globalAlpha = sel ? 0.95 : hov ? 0.8 : f.enabled ? 0.35 : 0.2; ctx.lineWidth = sel ? 1.5 : 1;
    if (!f.enabled) ctx.setLineDash([4, 4]);
  }
  ctx.stroke();
  ctx.restore();
  // its LEDs, in the colours they send; dots of one colour in a row go in one path, as on the 2D stage. A soft glow
  // round the lit ones while the rig is small enough for it to cost little
  if (glow3) {
    ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.globalAlpha = 0.16;
    dots3(sp, n, D, r * 2.6, true);
    ctx.restore();
  }
  if (stamp3) stampDots(sp, n, D, r); else dots3(sp, n, D, r, false);
  // while patching, the output's colour along it, over its LEDs, thin enough to see them either side
  if (at && n > 1) {
    ctx.save(); ctx.strokeStyle = sel ? SC.canvasSel : at.color; ctx.lineWidth = 2; ctx.globalAlpha = 0.95;
    ctx.beginPath(); for (let i = 0; i < n; i++) (i ? ctx.lineTo : ctx.moveTo).call(ctx, sp[2 * i], sp[2 * i + 1]); ctx.stroke();
    ctx.restore();
  }
  // where its data comes in, and which way it runs: always while patching, else when selected (a few)
  if ((where && at) || (sel && ui.sel.size <= 6) || (ui.showWiring && !where)) drawStart3(sp, n, r, where && at ? at.color : SC.first);
}
function dots3(sp, n, D, r, litOnly) {
  let key = -2, open = false;
  for (let i = 0, j = 0; i < n; i++, j += 3) {
    const R = D ? D[j] : 0, G = D ? D[j + 1] : 0, B = D ? D[j + 2] : 0, lit = R + G + B > 6;
    if (litOnly && !lit) continue;
    const k = lit ? (R << 16) | (G << 8) | B : -1;
    if (k !== key) { if (open) { ctx.fill(); open = false; } key = k; ctx.fillStyle = lit ? `rgb(${R},${G},${B})` : SC.dot; }
    if (!open) { ctx.beginPath(); open = true; }
    const x = sp[2 * i], y = sp[2 * i + 1];
    if (r < 1.5) ctx.rect(x - r, y - r, 2 * r, 2 * r); else { ctx.moveTo(x + r, y); ctx.arc(x, y, r, 0, 6.2832); }
  }
  if (open) ctx.fill();
}
// a ring or a closed path: its line goes round, back to its first pixel
const closed3 = f => (f.type === 'path' && f.closed) || (f.type === 'circle' && clamp(f.sweep, 1, 360) >= 359.99);
function drawStart3(sp, n, r, col) {
  const x0 = sp[0], y0 = sp[1];
  ctx.save();
  ctx.beginPath(); ctx.arc(x0, y0, r + 4, 0, 6.2832); ctx.strokeStyle = SC.first; ctx.lineWidth = 2; ctx.stroke();
  if (n > 1) {
    // the arrow a little way along, pointing the way the data runs
    const k = Math.min(n - 1, Math.max(1, Math.round(n * 0.18))), x1 = sp[2 * k], y1 = sp[2 * k + 1], a = Math.atan2(y1 - y0, x1 - x0);
    ctx.beginPath(); ctx.moveTo(x1 + Math.cos(a) * 7, y1 + Math.sin(a) * 7);
    ctx.lineTo(x1 + Math.cos(a + 2.5) * 7, y1 + Math.sin(a + 2.5) * 7); ctx.lineTo(x1 + Math.cos(a - 2.5) * 7, y1 + Math.sin(a - 2.5) * 7);
    ctx.closePath(); ctx.fillStyle = col; ctx.fill();
  }
  ctx.restore();
}
// Where every patched fixture is: its controller, output, place in the chain and the output's colour
function patchPlaces() {
  const m = new Map();
  let k = 0;
  for (const c of project.controllers) c.chains.forEach((chain, o) => {
    const color = OUT_COLORS[k++ % OUT_COLORS.length];
    chain.forEach((id, i) => m.set(id, { c, o, i, color, chain }));
  });
  return m;
}
// The data cable from one fixture's last LED to the next one's first, dashed; red where they are far apart (a jump)
function drawCables(shown, where) {
  const byId = new Map(shown.map(s => [s.f.id, s]));
  ctx.save(); ctx.lineWidth = 1.2; ctx.setLineDash([5, 4]);
  for (const c of project.controllers) for (const chain of c.chains) {
    let prev = null;
    for (const id of chain) {
      const s = byId.get(id);
      if (!s) continue;
      if (prev) {
        const n = prev.f._n, ax = prev.sp[2 * n - 2], ay = prev.sp[2 * n - 1], bx = s.sp[0], by = s.sp[1], jump = jumpBetween(prev.f, s.f);
        if (Math.hypot(bx - ax, by - ay) > 2) {
          ctx.strokeStyle = jump ? SC.first : withAlpha(SC.canvasInk, 0.7);
          ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(bx, by); ctx.stroke();
        }
      }
      prev = s;
    }
  }
  ctx.restore();
}
function drawLabels3(shown, where) {
  if (!ui.showLabels && !where) return;
  ctx.save(); ctx.font = '500 11px ' + FONT_UI;
  for (const { f, sp } of shown) {
    const n = f._n, m = n >> 1, at = where && where.get(f.id), sel = ui.sel.has(f.id);
    const x = sp[2 * m] + 8, y = sp[2 * m + 1] - 8;
    if (at) {
      ctx.font = '600 10px ' + FONT_MONO; ctx.fillStyle = at.color;
      ctx.fillText(`${at.o + 1}·${at.i + 1}`, x, y);
      if (!ui.showLabels) continue;
      ctx.font = '500 11px ' + FONT_UI;
    }
    if (!ui.showLabels) continue;
    ctx.fillStyle = sel ? SC.canvasSel : fxTag(f) || SC.canvasInk; ctx.globalAlpha = f.enabled ? 0.9 : 0.5;
    ctx.fillText(f.name, x, y + (at ? 13 : 0));
    ctx.globalAlpha = 1;
  }
  ctx.restore();
}

/* ---------- handles: arrows to move along an axis, a strip's ends to drag onto corners ---------- */
let handles3 = [];
const AXIS3 = [[1, 0, 0], [0, 1, 0], [0, 0, 1]];
function drawHandles3(C, M) {
  handles3 = [];
  if (mappingLocked() || ui.tool !== 'select') return;
  const sel = selected().filter(f => !f.locked && f._p3);
  if (!sel.length) return;
  const B = bounds3(sel), [cx, cy, d, s] = proj3(C, M, B.c);
  if (d <= 0) return;
  const len = 64 / s, cols = [SC.first, SC.canvasSel, SC.canvasInk];
  ctx.save(); ctx.lineWidth = 2;
  AXIS3.forEach((e, q) => {
    const [x1, y1, d1] = proj3(C, M, B.c.map((v, k) => v + e[k] * len));
    if (d1 <= 0 || Math.hypot(x1 - cx, y1 - cy) < 8) return;   // pointing at the camera: no use
    const a = Math.atan2(y1 - cy, x1 - cx);
    ctx.strokeStyle = ctx.fillStyle = cols[q];
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x1, y1); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(x1 + Math.cos(a) * 8, y1 + Math.sin(a) * 8); ctx.lineTo(x1 + Math.cos(a + 2.6) * 7, y1 + Math.sin(a + 2.6) * 7); ctx.lineTo(x1 + Math.cos(a - 2.6) * 7, y1 + Math.sin(a - 2.6) * 7); ctx.fill();
    handles3.push({ kind: 'axis', q, x0: cx, y0: cy, x1, y1, len });
  });
  if (sel.length === 1 && sel[0].type === 'line') {
    const f = sel[0];
    for (const [k, two] of [['a3', false], ['b3', true]]) {
      const p = f[k] || toWorld(two ? f.x2 : f.x1, two ? f.y2 : f.y1), [x, y, dd] = proj3(C, M, p);
      if (dd <= 0) continue;
      ctx.fillStyle = SC.canvasSel; ctx.strokeStyle = SC.canvas; ctx.lineWidth = 1.5;
      ctx.beginPath(); ctx.rect(x - 4.5, y - 4.5, 9, 9); ctx.fill(); ctx.stroke();
      handles3.push({ kind: 'end', f, k, two, x, y, p });
    }
  }
  ctx.restore();
}
function hitHandle3(sx, sy) {
  const end = handles3.find(hd => hd.kind === 'end' && Math.abs(hd.x - sx) <= 7 && Math.abs(hd.y - sy) <= 7);
  if (end) return end;
  return handles3.find(hd => hd.kind === 'axis' && distSeg(sx, sy, hd.x0 + (hd.x1 - hd.x0) * 0.3, hd.y0 + (hd.y1 - hd.y0) * 0.3, hd.x1, hd.y1) <= 7) || null;
}
// Where fixtures start and end in space, on screen: corners to snap onto
function endsOnScreen(skip) {
  const C = cam3(), M = camM(C), out = [];
  for (const f of project.fixtures) {
    if (skip.has(f.id) || !f._p3 || !f._n) continue;
    const P = f._p3, n = f._n;
    for (const i of n > 1 ? [0, n - 1] : [0]) { const p = [P[3 * i], P[3 * i + 1], P[3 * i + 2]], [x, y, d] = proj3(C, M, p); if (d > 0) out.push({ p, x, y }); }
    if (f.type === 'line' && f.a3) for (const p of [f.a3, f.b3]) { const [x, y, d] = proj3(C, M, p); if (d > 0) out.push({ p, x, y }); }
  }
  return out;
}
const nearestEnd = (list, x, y, within = 10) => list.reduce((best, e) => { const d = Math.hypot(e.x - x, e.y - y); return d < within && (!best || d < best.d) ? { e, d } : best; }, null);
const keep3 = g => ({ a3: g.a3 && g.a3.slice(), b3: g.b3 && g.b3.slice(), t3: g.t3 && Object.assign({}, g.t3), p3: g.p3 && g.p3.slice(), had: has3(g) });
function back3(f, o) {
  layFlat(f);
  if (!o.had) return;
  if (o.a3) { f.a3 = o.a3.slice(); f.b3 = o.b3.slice(); }
  if (o.t3) f.t3 = Object.assign({}, o.t3);
  if (o.p3) f.p3 = o.p3.slice();
}
// the plane through p that faces the camera most: the floor, the front or a side
function facingPlane() {
  const M = camM(cam3()), look = [M[6], M[7], M[8]], ax = [0, 1, 2].reduce((a, q) => (Math.abs(look[q]) > Math.abs(look[a]) ? q : a), 0), n = [0, 0, 0];
  n[ax] = 1;
  return n;
}

/* ---------- picking and the pointer ---------- */
// The fixture nearest the pointer on screen, within 8 pixels of its line or its LEDs
function hit3(sx, sy) {
  if (!pick3) return null;
  let best = null, bd = 8;
  for (let k = pick3.length - 1; k >= 0; k--) {
    const { f, sp, r } = pick3[k], n = f._n;
    if (f.locked) continue;
    let d = n === 1 ? Math.hypot(sx - sp[0], sy - sp[1]) - r : Infinity;
    for (let i = 1; i < n && d > 0; i++) d = Math.min(d, distSeg(sx, sy, sp[2 * i - 2], sp[2 * i - 1], sp[2 * i], sp[2 * i + 1]));
    if (closed3(f) && n > 2) d = Math.min(d, distSeg(sx, sy, sp[2 * n - 2], sp[2 * n - 1], sp[0], sp[1]));
    if (d < bd) { bd = d; best = f; }
  }
  return best;
}
let drag3 = null;
function down3(e, sx, sy) {
  if (e.button === 1 || e.button === 2 || spaceHeld) { drag3 = { kind: 'pan', sx, sy, t: cam3().t.slice(), button: e.button }; cv.style.cursor = 'grabbing'; return; }
  if (e.button !== 0) return;
  const g = gizmo3.find(q => Math.hypot(q.x - sx, q.y - sy) <= 9);
  if (g) { setCamView(g.v); return; }
  const hd = !mappingLocked() && hitHandle3(sx, sy);
  if (hd && hd.kind === 'axis') {
    const L = Math.hypot(hd.x1 - hd.x0, hd.y1 - hd.y0), list = selected().filter(x => !x.locked);
    drag3 = { kind: 'axis', q: hd.q, sx, sy, dir: [(hd.x1 - hd.x0) / L, (hd.y1 - hd.y0) / L], ppu: L / hd.len, origs: new Map(list.map(x => [x.id, keep3(x)])), moved: false };
    cv.style.cursor = 'grabbing';
    return;
  }
  if (hd && hd.kind === 'end') {
    drag3 = { kind: 'end', f: hd.f, k: hd.k, sx, sy, n: facingPlane(), p0: hd.p.slice(), orig: keep3(hd.f), ends: endsOnScreen(new Set([hd.f.id])), moved: false };
    cv.style.cursor = 'crosshair';
    return;
  }
  const f = hit3(sx, sy);
  if (f) {
    const pick = stagePick(f);
    if (e.shiftKey || e.metaKey || e.ctrlKey) {
      if (ui.sel.has(f.id)) { pick.forEach(id => ui.sel.delete(id)); onSelection(); return; }
      pick.forEach(id => ui.sel.add(id)); onSelection();
    } else if (!ui.sel.has(f.id)) { ui.sel = new Set(pick); onSelection(); }
    if (mappingLocked()) return;
    // moving: on the plane through the point pressed that faces the camera most (floor, front or side)
    const list = selected().filter(g => !g.locked), r = ray3(sx, sy), n = facingPlane(), ids = new Set(list.map(x => x.id));
    const B = bounds3([f]), p0 = onPlane(r, B ? B.c : [0, 0, 0], n) || (B ? B.c : [0, 0, 0]);
    // the ends of what moves, to snap onto the ends of the rest
    const mine = list.flatMap(x => { const P = x._p3, m = x._n; return P && m ? (m > 1 ? [0, m - 1] : [0]).map(i => [P[3 * i], P[3 * i + 1], P[3 * i + 2]]) : []; });
    drag3 = { kind: 'move', sx, sy, n, p0, plane: B ? B.c : p0, origs: new Map(list.map(g => [g.id, keep3(g)])), mine, ends: endsOnScreen(ids), moved: false };
    return;
  }
  drag3 = { kind: 'orbit', sx, sy, yaw: cam3().yaw, pitch: cam3().pitch, moved: false, add: e.shiftKey || e.metaKey || e.ctrlKey };
  cv.style.cursor = 'grabbing';
}
function move3d(e, sx, sy) {
  if (!drag3) {
    const hd = hitHandle3(sx, sy), f = hd ? null : hit3(sx, sy), was = ui.hoverFx;
    ui.hoverFx = f ? f.id : null;
    cv.style.cursor = hd ? (hd.kind === 'end' ? 'crosshair' : 'grab') : f ? 'move' : gizmo3.some(q => Math.hypot(q.x - sx, q.y - sy) <= 9) ? 'pointer' : 'grab';
    if (was !== ui.hoverFx) redrawStage();
    return;
  }
  const d = drag3, C = cam3();
  d.moved = d.moved || Math.hypot(sx - d.sx, sy - d.sy) > 3;
  if (d.kind === 'orbit') { C.yaw = wrap180(d.yaw - (sx - d.sx) * 0.4); C.pitch = clamp(d.pitch + (sy - d.sy) * 0.4, -89.9, 89.9); redrawStage(); return; }
  if (d.kind === 'pan') {
    const M = camM(C), s = C.dist / focal(), dx = -(sx - d.sx) * s, dy = (sy - d.sy) * s;
    const right = [M[0], M[1], M[2]], up = [M[3], M[4], M[5]];
    C.t = d.t.map((v, q) => v + right[q] * dx + up[q] * dy);
    redrawStage(); return;
  }
  const g = project.settings.grid, grid = v => (ui.snap && !e.altKey && g > 0 ? Math.round(v / g) * g : v);
  const apply = dl => { for (const [id, o] of d.origs) { const f = fxById(id); if (f) { back3(f, o); move3(f, dl); } } markGeom(); syncInspector(); redrawStage(); };
  if (d.kind === 'axis' && d.moved) {
    const t = grid(((sx - d.sx) * d.dir[0] + (sy - d.sy) * d.dir[1]) / d.ppu);
    apply(AXIS3[d.q].map(v => v * t));
    return;
  }
  if (d.kind === 'move' && d.moved) {
    const p = onPlane(ray3(sx, sy), d.plane, d.n);
    if (!p) return;
    let dl = p.map((v, q) => v - d.p0[q]);
    if (e.shiftKey) { const q = [0, 1, 2].reduce((a, k) => (Math.abs(dl[k]) > Math.abs(dl[a]) ? k : a), 0); dl = dl.map((v, k) => (k === q ? v : 0)); }
    dl = dl.map(grid);
    // an end of what moves close to an end of the rest on screen: it clicks onto it (Alt: free)
    if (!e.altKey) {
      const C = cam3(), M = camM(C);
      let best = null;
      for (const m of d.mine) { const w = m.map((v, q) => v + dl[q]), [x, y] = proj3(C, M, w), hit = nearestEnd(d.ends, x, y); if (hit && (!best || hit.d < best.d)) best = { d: hit.d, dl: hit.e.p.map((v, q) => v - m[q]) }; }
      if (best) dl = best.dl;
    }
    apply(dl);
    return;
  }
  if (d.kind === 'end' && d.moved) {
    let p = onPlane(ray3(sx, sy), d.p0, d.n);
    if (!p) return;
    if (e.shiftKey) { const dl = p.map((v, q) => v - d.p0[q]), q = [0, 1, 2].reduce((a, k) => (Math.abs(dl[k]) > Math.abs(dl[a]) ? k : a), 0); p = d.p0.map((v, k) => (k === q ? p[k] : v)); }
    const hit = !e.altKey && nearestEnd(d.ends, sx, sy);
    p = hit ? hit.e.p.slice() : p.map(grid);
    back3(d.f, d.orig); make3(d.f);
    d.f[d.k] = p.map(r3);
    d.snapped = !!hit;
    markGeom(); syncInspector(); redrawStage();
  }
}
function up3(e, sx, sy) {
  const d = drag3; drag3 = null;
  if (!d) return;
  cv.style.cursor = '';
  if (d.kind === 'orbit' && !d.moved && !d.add && ui.sel.size) { ui.sel.clear(); onSelection(); }
  if ((d.kind === 'move' || d.kind === 'axis' || d.kind === 'end') && d.moved) { commit({ lists: false }); renderRight(); }
  if (d.kind === 'pan' && d.button === 2 && !d.moved && e.type === 'pointerup') {
    const f = hit3(sx, sy);
    if (f && !mappingLocked()) fixtureMenu(e, f, stagePick(f));
  }
}
function wheel3(e) {
  const C = cam3();
  C.dist = clamp(C.dist * Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)), 20, 1e6);
  redrawStage();
}
function dbl3(sx, sy) {
  const f = hit3(sx, sy);
  if (f) { if (f.group != null && !(ui.sel.size === 1 && ui.sel.has(f.id))) { ui.sel = new Set([f.id]); onSelection(); } focusName('fxName'); }
  else fit3d();
}

/* ---------- the stage bar's toggle ---------- */
// 3D view: the rig in space on the stage, or the canvas (where zones are drawn, and where the mapping puts each LED)
function set3dView(on) {
  ui.view3 = !!on;
  markGeom(); rebuildGeometry();   // (places in space worked out now that the view uses them)
  if (on) { setTool('select'); fit3d(); if (!ui.seen3) { ui.seen3 = true; toast('3D view: drag to turn, right-drag to pan, scroll to zoom. X, Y and Z in the corner look along them.'); } }
  savePrefs(); update3dUI(); redrawStage();
}
function update3dUI() {
  const box = $('#v3d');
  if (!box) return;
  box.checked = in3d();
  // the drawing tools work on the canvas, not in the 3D view
  $('#rail').classList.toggle('in3d', in3d());
  $('#zoomLbl').hidden = in3d();
}
function init3dUI() {
  $('#v3d').addEventListener('change', e => set3dView(e.target.checked));
  update3dUI();
}

/* ---------- the mapping, in the Content tab ---------- */
// Each mapping's picture, beside its name
const MAP_ICONS = {
  layout: '<rect x="3" y="5" width="24" height="20"/><path d="M4 22l7-9 5 6 4-4 6 7"/>',
  flat: '<path d="M4 8h10v16H4z M14 12l12-4v16l-12-4"/>',
  frontal: '<path d="M3 15s5-8 12-8 12 8 12 8-5 8-12 8S3 15 3 15z"/><circle cx="15" cy="15" r="3.5"/>',
  cubic: '<path d="M11 4h8v8h-8zM3 12h8v8H3zM11 12h8v8h-8zM19 12h8v8h-8zM11 20h8v8h-8z"/>',
  cylinder: '<ellipse cx="15" cy="7" rx="9" ry="3"/><path d="M6 7v16c0 1.7 4 3 9 3s9-1.3 9-3V7"/>',
  sphere: '<circle cx="15" cy="15" r="11"/><ellipse cx="15" cy="15" rx="5" ry="11"/><path d="M4 15h22"/>',
};
// The preview's test picture, in nouPix's colours: grey getting lighter across the canvas, its rows a little lighter
// and darker in turn, and its first column red, so where the picture starts (and a cylinder's seam) reads on the rig
const MAP_COLS = 16;
function testUV(u, v) {
  if (u < 1 / MAP_COLS) return [220, 38, 38];
  const g = 40 + 215 * clamp(u, 0, 1) + (Math.floor(clamp(v, 0, 0.999) * 6) % 2 ? -16 : 0);
  return [g, g, g].map(Math.round);
}
// The mapping on this rig, side by side in one black frame: the canvas, where each LED takes its colour; the rig in
// space, each LED in that colour
let mapPrev = null;
function drawMapPreview() {
  if (!mapPrev || !mapPrev.cv.isConnected) return;
  if (geomDirty) rebuildGeometry();
  stageLook();
  const cv2 = mapPrev.cv, k2 = window.devicePixelRatio || 1, cw = Math.round(cv2.clientWidth * k2), ch = Math.round(cv2.clientHeight * k2);
  if (!cw || !ch) return;
  if (cv2.width !== cw || cv2.height !== ch) { cv2.width = cw; cv2.height = ch; }
  const c = cv2.getContext('2d'), W = project.settings.compW, H = project.settings.compH, gap = Math.round(k2), half = (cw - gap) / 2;
  c.setTransform(1, 0, 0, 1, 0, 0);
  c.fillStyle = SC.canvas; c.fillRect(0, 0, cw, ch);
  const list = project.fixtures.filter(f => f._smp && f._p3), total = list.reduce((x, f) => x + f._n, 0), step = Math.max(1, Math.ceil(total / 3000));
  // the canvas, its own shape, in the left half
  const pad = 10 * k2, s = Math.min((half - 2 * pad) / W, (ch - 2 * pad) / H), ax = (half - W * s) / 2, ay = (ch - H * s) / 2;
  const img = c.createImageData(Math.max(1, Math.round(W * s)), Math.max(1, Math.round(H * s)));
  for (let y = 0; y < img.height; y++) for (let x = 0; x < img.width; x++) { const t = testUV(x / img.width, y / img.height), o = 4 * (y * img.width + x); img.data[o] = t[0] * 0.55; img.data[o + 1] = t[1] * 0.55; img.data[o + 2] = t[2] * 0.55; img.data[o + 3] = 255; }
  c.putImageData(img, Math.round(ax), Math.round(ay));
  // each LED where it takes its colour: a white point with a dark ring, as on the stage
  const r = Math.max(0.8, 1.1 * k2);
  c.fillStyle = SC.canvas;
  for (const f of list) for (let i = 0; i < f._n; i += step) { c.beginPath(); c.arc(ax + f._smp[2 * i] * s, ay + f._smp[2 * i + 1] * s, r + k2, 0, 6.2832); c.fill(); }
  c.fillStyle = '#fff';
  for (const f of list) for (let i = 0; i < f._n; i += step) { c.beginPath(); c.arc(ax + f._smp[2 * i] * s, ay + f._smp[2 * i + 1] * s, r, 0, 6.2832); c.fill(); }
  // the divider, then the rig from the 3D view's point of view (or at an angle), fitted into the right half
  c.fillStyle = SC.line2; c.fillRect(Math.round(half), 0, gap, ch);
  const C = ui.cam3 || { yaw: -35, pitch: 25 }, M = camM(C), pts = [];
  let x0 = Infinity, x1 = -Infinity, y0 = Infinity, y1 = -Infinity;
  for (const f of list) for (let i = 0; i < f._n; i += step) {
    const v = mulV(M, [f._p3[3 * i], f._p3[3 * i + 1], f._p3[3 * i + 2]]);
    pts.push([v[0], -v[1], v[2], f._smp[2 * i] / W, f._smp[2 * i + 1] / H]);
    x0 = Math.min(x0, v[0]); x1 = Math.max(x1, v[0]); y0 = Math.min(y0, -v[1]); y1 = Math.max(y1, -v[1]);
  }
  if (pts.length) {
    const kk = Math.min((half - 2 * pad) / Math.max(1e-6, x1 - x0), (ch - 2 * pad) / Math.max(1e-6, y1 - y0)), bx = half + gap + (half - (x1 - x0) * kk) / 2, by = (ch - (y1 - y0) * kk) / 2;
    pts.sort((p, q) => p[2] - q[2]);
    const rr = Math.max(1.2, 1.8 * k2);
    for (const [x, y, , u, v] of pts) {
      const t = testUV(u, v), X = bx + (x - x0) * kk, Y = by + (y - y0) * kk;
      c.fillStyle = `rgba(${t[0]},${t[1]},${t[2]},0.12)`; c.beginPath(); c.arc(X, Y, rr * 2.2, 0, 6.2832); c.fill();
      c.fillStyle = `rgb(${t[0]},${t[1]},${t[2]})`; c.beginPath(); c.arc(X, Y, rr, 0, 6.2832); c.fill();
    }
  }
}
// Shown once the rig is in space (or a mapping is chosen): a flat rig takes the canvas as it is
const mappingShown = () => project.space.map !== 'layout' || project.fixtures.some(has3);
function mappingSection() {
  const S = project.space, m = spaceMapOf(S.map), live = () => { markGeom(); redrawStage(); drawMapPreview(); }, hard = () => setSpace({});
  const pick = selectEl(SPACE_MAPS.map(x => [x.id, x.name]), S.map, v => { const x = spaceMapOf(v), p = { map: v }; if (x.axis) p.axis = x.axis; setSpace(p); renderRight(); update3dUI(); }, { aria: 'Mapping onto the rig', id: 'mapping' });
  // a picture of each mapping, then this rig with it: the canvas, where each LED takes its colour, beside the rig lit by it
  const pv = h('canvas', { 'aria-label': 'The canvas, where each LED takes its colour, and the rig lit by it' });
  mapPrev = { cv: pv };
  requestAnimationFrame(drawMapPreview);
  const rows = [tipRow(row('Mapping', h('div', { class: 'mapsel' }, svgEl(`<svg viewBox="0 0 30 30" aria-hidden="true">${MAP_ICONS[m.id]}</svg>`), pick)), `${m.about} ${m.good}`),
    h('figure', { class: 'mapprev', title: m.short }, pv, h('span', { class: 'ml' }, 'Canvas'), h('span', { class: 'mr' }, 'Rig'))];
  if (m.axes) rows.push(row(m.id === 'flat' ? 'From' : 'Axis', seg(m.id === 'flat' ? [['z', 'Front'], ['x', 'Side'], ['y', 'Top']] : [['x', 'X'], ['y', 'Y'], ['z', 'Z']], S.axis, v => { setSpace({ axis: v }); drawMapPreview(); })));
  if (m.id === 'frontal') rows.push(row('View', h('button', { class: 'btn', type: 'button', title: 'Project from where the 3D view looks now', onclick: () => {
    const C = cam3(); setSpace({ cam: { yaw: r3(C.yaw), pitch: r3(C.pitch) } }); drawMapPreview(); toast('Frontal now projects from the 3D view’s point of view.');
  } }, 'Use the 3D view')));
  if (m.id !== 'layout' && m.id !== 'frontal') rows.push(sliderRow(m.id === 'cylinder' || m.id === 'sphere' ? 'Seam' : 'Turn', S, 'turn', { min: -180, max: 180, step: 1, wrap: true, fmt: v => Math.round(v) + '°', onInput: live, onCommit: hard }));
  if (m.id !== 'layout') rows.push(sliderRow('Scale', S, 'scale', { min: 0.1, max: 4, step: 0.01, fmt: v => v.toFixed(2) + '×', onInput: live, onCommit: hard }));
  return sec(null, ...rows);
}

/* ---------- a cube of strips, from + Add ---------- */
const cube3 = { size: 400, pixels: 48 };
function cubeDialog() {
  const D = uiDocNow(), close = () => { bg.remove(); D.removeEventListener('keydown', key, true); };
  const ok = () => { close(); addCube(clamp(cube3.size, 10, 100000), clamp(Math.round(cube3.pixels), 1, 5000)); };
  const key = e => { if (e.key === 'Escape') { e.preventDefault(); close(); } else if (e.key === 'Enter') { e.preventDefault(); ok(); } };
  const bg = h('div', { class: 'modal-bg', onclick: e => { if (e.target === bg) close(); } },
    h('div', { class: 'modal', role: 'dialog', 'aria-label': 'Cube of strips' },
      h('header', null, 'Cube of strips'),
      h('div', { class: 'mb' }, h('p', { class: 'note' }, 'Twelve strips, end to end at the corners, placed in space and sketched on the canvas.'),
        row('Size', numInput(cube3, 'size', { min: 10, max: 100000, step: 10, aria: 'Cube size' })),
        row('Pixels each', numInput(cube3, 'pixels', { min: 1, max: 5000, int: true, aria: 'Pixels per strip' }))),
      h('footer', null, h('button', { class: 'btn', type: 'button', onclick: close }, 'Cancel'), h('button', { class: 'btn primary', type: 'button', id: 'cubeOk', onclick: ok }, 'Add'))));
  D.body.append(bg);
  D.addEventListener('keydown', key, true);
  bg.querySelector('input').focus();
}

/* ---------- the Inspector: a fixture's place in space ---------- */
// Only once it matters: in the 3D view, or for fixtures already placed in space
function space3Section(sel) {
  if (!sel.length || !(in3d() || sel.some(has3))) return null;
  const kids = [], one = sel.length === 1 ? sel[0] : null, live = () => { markGeom(); redrawStage(); };
  const o = { onInput: live, onCommit: () => commit({ lists: false }), step: 1 };
  const xyz = (obj, label, extra) => row(label, ...['x', 'y', 'z'].map(k => numInput(obj, k, Object.assign({ prefix: k.toUpperCase(), aria: `${label} ${k.toUpperCase()}` }, o, extra))));
  if (one && one.type === 'line') {
    const end = (k, two) => {
      const get = () => one[k] || toWorld(two ? one.x2 : one.x1, two ? one.y2 : one.y1), set = (q, v) => { make3(one); one[k][q] = v; };
      return { get x() { return r3(get()[0]); }, set x(v) { set(0, v); }, get y() { return r3(get()[1]); }, set y(v) { set(1, v); }, get z() { return r3(get()[2]); }, set z(v) { set(2, v); } };
    };
    kids.push(xyz(end('a3', false), 'Start'), xyz(end('b3', true), 'End'));
  } else if (one && one.p3) {
    // a path from a model: where its middle is; typing moves the whole of it
    const mid = () => { const B = bounds3([one]); return B ? B.c : [0, 0, 0]; };
    const M = { get x() { return r3(mid()[0]); }, set x(v) { move3(one, [v - mid()[0], 0, 0]); markGeom(); rebuildGeometry(); }, get y() { return r3(mid()[1]); }, set y(v) { move3(one, [0, v - mid()[1], 0]); markGeom(); rebuildGeometry(); }, get z() { return r3(mid()[2]); }, set z(v) { move3(one, [0, 0, v - mid()[2]]); markGeom(); rebuildGeometry(); } };
    kids.push(xyz(M, 'Position'));
  } else if (one) {
    // its position (x, y, z) or its rotation (rx, ry, rz) as X, Y, Z; lying flat it reads where it is drawn, unturned
    const T = keys => ({
      get x() { return r3(one.t3 ? one.t3[keys[0]] : keys[0] === 'x' ? toWorld(...center2(one))[0] : 0); }, set x(v) { make3(one); one.t3[keys[0]] = v; },
      get y() { return r3(one.t3 ? one.t3[keys[1]] : keys[1] === 'y' ? toWorld(...center2(one))[1] : 0); }, set y(v) { make3(one); one.t3[keys[1]] = v; },
      get z() { return r3(one.t3 ? one.t3[keys[2]] : 0); }, set z(v) { make3(one); one.t3[keys[2]] = v; } });
    kids.push(xyz(T(['x', 'y', 'z']), 'Position'));
    if (one.type !== 'dot') kids.push(xyz(T(['rx', 'ry', 'rz']), 'Rotation °', { min: -180, max: 180 }));   // (a dot turned is the same dot)
  }
  const b = (t, fn, title) => h('button', { class: 'btn sm', type: 'button', title, onclick: fn }, t);
  kids.push(row('Turn 90°', h('div', { class: 'turn3' },
    b('X', () => turn3Sel('x', 90), 'Turn 90° about X, through the middle of the selection'),
    b('Y', () => turn3Sel('y', 90), 'Turn 90° about Y (upright), through the middle of the selection'),
    b('Z', () => turn3Sel('z', 90), 'Turn 90° about Z, through the middle of the selection'),
    sel.some(has3) ? b('Flat', layFlatSel, 'Lay flat again, as drawn on the canvas') : null)));
  return sec('In space', ...kids);
}
