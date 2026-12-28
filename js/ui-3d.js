// nouPix · js/ui-3d.js
// 3D in the interface, kept to what is needed: the stage shows the 2D, the 3D or both (three buttons on its bar), the
// 3D being the rig in space (draw3d: a camera that orbits, pans and zooms, points of view from the sides of a cube in its corner, the
// LEDs in the colours they send; fixtures picked, selected and moved there; with Wiring, the patch drawn over it), the mapping
// onto the rig as a section of the Content tab, and a fixture's place in space in the Inspector. Space and the
// mapping are in space.js; what the buttons do in actions.js.

// Whether one works in the 3D: it is alone on the stage, or side by side the one last clicked, which the Inspector, the menus and
// the keys go by
let work3 = false;
const in3d = () => ui.view3 === true || (sideBySide() && work3);
function workIn(three) {
  if (!sideBySide() || three === work3) return;
  work3 = three;
  if (ui.rightTab === 'inspector' && ui.sel.size) renderRight();
}
// The points of view: the one the 3D opens with, at an angle, and one for each side of the cube in its corner. Where one looks from
// (at: yaw and pitch), its name and its key on the number pad (as in Blender); of a side also which way it faces (n) and how far
// the cube stays turned from it, so that the sides next to it are there to click too (tilt)
const CAM_VIEWS = {
  iso: { name: 'Reset', key: 0, at: [-35, 25] },
  front: { name: 'Front', key: 1, from: 'the front', at: [0, 0], tilt: [-35, 25], n: [0, 0, 1] },
  side: { name: 'Side', key: 3, from: 'its left side', at: [-90, 0], tilt: [35, 25], n: [-1, 0, 0] },
  top: { name: 'Top', key: 7, from: 'above', at: [0, 89.9], tilt: [-35, -35], n: [0, 1, 0] },
  back: { name: 'Back', from: 'behind', at: [180, 0], tilt: [-35, 25], n: [0, 0, -1] },
  right: { name: 'Side', from: 'its right side', at: [90, 0], tilt: [-35, 25], n: [1, 0, 0] },
  bottom: { name: 'Bottom', from: 'below', at: [0, -89.9], tilt: [-35, 35], n: [0, -1, 0] },
};

/* ---------- the camera ---------- */
// Turned by yaw and pitch (in degrees) round a point, t, and so far from it; deep: how much perspective there is, from 1 to
// none, 0 (Front, Side and Top, so what is in line shows in line); tilt: how far the cube in the corner is turned from it
function cam3() {
  // another project opened: its rig in view
  if (!ui.cam3 || ui.cam3.pid !== project.id) { ui.cam3 = { yaw: -35, pitch: 25, dist: 1000, t: [0, 0, 0], deep: 1, tilt: [0, 0], pid: project.id }; fit3d(); }
  return ui.cam3;
}
// The room an empty 3D view shows the floor of: what the first shape added, a cube, fills
const ROOM3 = { lo: [-200, -200, -200], hi: [200, 200, 200], c: [0, 0, 0], size: [400, 400, 400] };
// The rig in the middle, at a distance that shows all of it
function fit3d() {
  const C = ui.cam3 || cam3();
  flight3++;
  known3(Object.assign(C, whole3()));
  redrawStage();
}
// The middle of the rig and how near the camera can be to it: as the ball round it lets it be, so it stays in view however it
// is turned
function whole3() {
  const list = project.fixtures.filter(f => f._p3 && f._n), B = bounds3(list) || ROOM3;
  return { t: B.c.slice(), dist: Math.max(200, 2.9 * (list.length ? far3(list, B.c) : Math.hypot(...B.size) / 2)) };
}
// How far from a point the furthest of their LEDs is: the ball round them, the same however they are turned
function far3(list, [x, y, z]) {
  let far = 0;
  for (const { _p3: P } of list) for (let j = 0; j < P.length; j += 3) { const a = P[j] - x, b = P[j + 1] - y, c = P[j + 2] - z, d = a * a + b * b + c * c; if (d > far) far = d; }
  return Math.sqrt(far);
}
// The fixtures this view hasn't had yet (it remembers them by their ids; asked at each drawing, looked for when the list changed)
function known3(C) {
  if (C.of === project.fixtures && C.n === project.fixtures.length) return [];
  if (!C.ids) C.ids = new Set();
  const news = project.fixtures.filter(f => !C.ids.has(f.id));
  for (const f of news) C.ids.add(f.id);
  C.of = project.fixtures; C.n = project.fixtures.length;
  return news;
}
// Whether all of the box around these is on the screen
function seen3(C, list) {
  const B = bounds3(list), M = camM(C);
  for (let k = 0; B && k < 8; k++) { const [x, y, d] = proj3(C, M, [0, 1, 2].map(q => (k >> q & 1 ? B.hi : B.lo)[q])); if (!(d > 0 && x >= 0 && y >= 0 && x <= VW && y <= VH)) return false; }
  return true;
}
// To one of the points of view, with the whole rig in view
function goView3(v) {
  const { at: [yaw, pitch], tilt } = CAM_VIEWS[v];
  flyTo(Object.assign({ yaw, pitch, tilt: tilt || [0, 0], deep: tilt ? 0 : 1 }, whole3()));
}
// The view goes there in a quarter of a second, the short way round, so one keeps one's bearings. Whatever else moves it
// meanwhile (a drag, the wheel, Fit) takes over
let flight3 = 0;
function flyTo(to) {
  const C = cam3(), a = Object.assign({}, C), id = ++flight3, t0 = performance.now();
  const go = () => {
    if (id !== flight3 || C !== ui.cam3) return;
    const k = ui.perf ? 1 : Math.min(1, (performance.now() - t0) / 250), e = k * k * (3 - 2 * k), mix = (x, y) => x + (y - x) * e;
    if ('yaw' in to) { C.yaw = k < 1 ? wrap180(a.yaw + wrap180(to.yaw - a.yaw) * e) : to.yaw; C.pitch = mix(a.pitch, to.pitch); }
    if (to.t) { C.dist = a.dist * (to.dist / a.dist) ** e; C.t = a.t.map((v, q) => mix(v, to.t[q])); }
    C.deep = mix(a.deep, to.deep); C.tilt = a.tilt.map((v, q) => mix(v, to.tilt[q]));
    redrawStage();
    if (k < 1) requestAnimationFrame(go);
  };
  go();
}
// A drag turns it, from where it was (d: yaw, pitch); from Front, Side or Top its perspective comes back
function orbit3(d, dx, dy) {
  const C = cam3();
  if (C.deep < 1 && !d.deep) { d.deep = true; flyTo({ deep: 1, tilt: [0, 0] }); }
  C.yaw = wrap180(d.yaw - dx * 0.4); C.pitch = clamp(d.pitch + dy * 0.4, -89.9, 89.9); redrawStage();
}
// The camera's turn: about Y by -yaw, then about X by pitch (as Flat projects from a point of view, space.js)
const camM = C => mulM(axisM('x', C.pitch), axisM('y', -C.yaw));
const focal = () => Math.min(VW, VH) * 1.1;
// A point in space on screen: x, y, how far in front of the camera (≤ 0: behind it) and how large a unit is there. With less
// perspective the camera is further back, seeing nearer: with none, a unit is as large everywhere and nothing is behind it
function proj3(C, M, p) {
  const v = mulV(M, [p[0] - C.t[0], p[1] - C.t[1], p[2] - C.t[2]]), d = C.dist - v[2] * C.deep, s = focal() / Math.max(d, 1e-3);
  return [VW / 2 + v[0] * s, VH / 2 - v[1] * s, d > 0 ? C.dist - v[2] + (1 - C.deep) * 1e6 : d, s];
}
// The ray under a point on screen, from the camera, in space
function ray3(sx, sy) {
  const C = cam3(), M = camM(C), T = [M[0], M[3], M[6], M[1], M[4], M[7], M[2], M[5], M[8]], F = focal();
  const x = (sx - VW / 2) / F, y = -(sy - VH / 2) / F, back = C.dist / Math.max(C.deep, 1e-3), aside = C.dist - C.deep * back;   // (aside: 0 with perspective)
  return { eye: mulV(T, [x * aside, y * aside, back]).map((v, q) => v + C.t[q]), dir: mulV(T, [x * C.deep, y * C.deep, -1]) };
}
// Where a ray meets the plane through p0 facing n
function onPlane(r, p0, n) {
  const k = dot3(r.dir, n);
  if (Math.abs(k) < 1e-6) return null;
  const t = dot3([p0[0] - r.eye[0], p0[1] - r.eye[1], p0[2] - r.eye[2]], n) / k;
  return t > 0 ? r.dir.map((v, q) => r.eye[q] + v * t) : null;
}

/* ---------- drawing ---------- */
let pick3 = null;   // the fixtures as last drawn on screen, for picking: [{ f, sp, r }]
// Each fixture on screen, the farthest first: where its LEDs are and its line. Kept while the view and the rig stay
// still, so a frame of content only costs its colours
let shown3 = null;
function project3(C, M) {
  const key = [C.yaw, C.pitch, C.dist, ...C.t, C.deep, VW, VH, geomVersion].join('|');
  if (shown3 && shown3.key === key && shown3.of === project.fixtures) return shown3;
  const list = project.fixtures.filter(f => f._p3 && f._n), F = focal(), [tx, ty, tz] = C.t, out = [];
  for (const f of list) {
    const P = f._p3, n = f._n, sp = new Float32Array(n * 2);
    let depth = 0, scale = 0, x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (let i = 0, j = 0; i < n; i++, j += 3) {   // proj3, without an array for each LED
      const x = P[j] - tx, y = P[j + 1] - ty, z = P[j + 2] - tz, near = M[6] * x + M[7] * y + M[8] * z, s = F / Math.max(C.dist - near * C.deep, 1e-3);
      const u = VW / 2 + (M[0] * x + M[1] * y + M[2] * z) * s, v = VH / 2 - (M[3] * x + M[4] * y + M[5] * z) * s;
      sp[2 * i] = u; sp[2 * i + 1] = v;
      if (u < x0) x0 = u; if (u > x1) x1 = u; if (v < y0) y0 = v; if (v > y1) y1 = v;
      depth -= near; scale += s;
    }
    const gap = (n > 1 ? (f.each ? step3(P, n) : Math.hypot(P[3] - P[0], P[4] - P[1], P[5] - P[2])) : (f._pitch || 10)) * scale / n, r = clamp(gap * 0.36, 1.2, 9);
    out.push({ f, sp, n, r, gap: Math.max(gap, 0.1), depth: depth / n, line: linePath(f, sp, n, r), x0, y0, x1, y1 });
  }
  out.sort((a, b) => b.depth - a.depth);
  return (shown3 = { key, of: project.fixtures, list: out, B: bounds3(list) });
}
// The step most pixels of a path with one at each point take, jumps left out
function step3(P, n) {
  const d = [];
  for (let i = 1, by = Math.ceil(n / 200); i < n; i += by) d.push(stepOf3(P, i));
  return d.sort((a, b) => a - b)[d.length >> 1];
}
// A fixture's line through its LEDs where they are shown (sp), but for the ones along a straight stretch; broken where one is
// as far as that from the last (where a mapping goes over its seam)
function linePath(f, sp, n, r, far = Infinity) {
  const p = new Path2D(), step = (i, j) => Math.hypot(sp[2 * i] - sp[2 * j], sp[2 * i + 1] - sp[2 * j + 1]);
  if (n === 1) { p.arc(sp[0], sp[1], r + 3, 0, 6.2832); return p; }
  p.moveTo(sp[0], sp[1]);
  let ax = sp[0], ay = sp[1], broken = false;
  for (let i = 1; i < n; i++) {
    const x = sp[2 * i], y = sp[2 * i + 1];
    if (far < Infinity && step(i, i - 1) >= far) { if (i > 1) p.lineTo(sp[2 * i - 2], sp[2 * i - 1]); p.moveTo(x, y); ax = x; ay = y; broken = true; continue; }
    if (i === n - 1) { p.lineTo(x, y); break; }
    const ux = sp[2 * i + 2] - ax, uy = sp[2 * i + 3] - ay;
    if (Math.abs((x - ax) * uy - (y - ay) * ux) > 0.15 * Math.hypot(ux, uy) || (x - ax) * ux + (y - ay) * uy < 0) { p.lineTo(x, y); ax = x; ay = y; }
  }
  if (closed3(f) && n > 2 && step(0, n - 1) < far) { if (broken) p.lineTo(sp[0], sp[1]); else p.closePath(); }
  return p;
}
function draw3d() {
  const C = cam3();
  // fixtures added: the rig in view, when it is the first or some can't be seen. Copies beside what is worked on, others
  // removed or brought back by an undo leave the view where it is
  const news = known3(C);
  if (news.length && (news.length === project.fixtures.length || !seen3(C, news))) fit3d();
  drawCube3(C);
  const M = camM(C);
  const { list: shown, B } = project3(C, M);
  pick3 = shown;
  // (the floor stays as it was while something is dragged, instead of growing and shrinking under it)
  if (!floor3 || !drag3 || drag3.kind === 'orbit' || drag3.kind === 'pan') floor3 = B || ROOM3;
  const where = ui.showWiring ? patchPlaces() : null, looks = shown.map(s => lineLook(s.f, where)), U = under3;
  const key = [cv.width, cv.height, DPR, ...floor3.lo, ...floor3.size, looks.join()].join('|'), again = U.of === shown && U.look === SC && U.key === key;
  if (again && U.kept) { ctx.save(); ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.drawImage(U.cv, 0, 0); ctx.restore(); }
  else {
    // black in both looks, as the canvas: the LEDs' light reads best on it
    ctx.fillStyle = SC.canvas; ctx.fillRect(0, 0, VW, VH);
    drawFloor(C, M, floor3);
    shown.forEach((s, i) => drawLine3(s.line, looks[i]));
    Object.assign(U, { of: shown, look: SC, key, kept: again });   // (kept from the second time on, as the LEDs' map)
    if (again) keepUnder3();
  }
  // the LEDs in the colours they send, with a soft glow round the lit ones (none in performance mode)
  for (const s of shown) s.D = s.f._disp;
  drawDotPicture(shown, { glow: !ui.perf, off: true, still: shown3 });
  for (const s of shown) drawOver3(s, where);
  for (const { f, i, pick } of pixelMarks()) { const s = shown.find(s => s.f === f); if (s) drawPixelMark(s.sp[2 * i], s.sp[2 * i + 1], pick); }
  if (where) { const on = new Map(shown.map(s => [s.f.id, s])); drawDataLinks(id => { const s = on.get(id); return s && [s.sp[0], s.sp[1], s.sp[2 * s.n - 2], s.sp[2 * s.n - 1]]; }, id => !!id && where.get(id).hot); }
  const H = hold3(C, M);
  drawLabels3(shown, where, H);
  drawHandles3(C, M, H);
  drawTool3(C, M);
  // the mapping of the zone picked, where the 2D beside doesn't say it
  const z = selZone(), map = spaceMapOf(spaceOf(z).map);
  if (map.id !== 'layout' && !shows2()) { ctx.font = '10px ' + FONT_MONO; ctx.textAlign = 'right'; ctx.fillStyle = SC.muted; ctx.fillText(project.zones.length > 1 ? `${z.name} · ${map.name} mapping` : `${map.name} mapping`, VW - 12, VH - 14); ctx.textAlign = 'start'; }
}
// What is under the LEDs (black, the floor, the fixtures' lines) as one picture while none of it changes: a frame
// of content draws it at once, not line by line
const under3 = { cv: null, of: null, look: null, key: '', kept: false };
function keepUnder3() {
  const c = under3.cv || (under3.cv = document.createElement('canvas'));
  if (c.width !== cv.width || c.height !== cv.height) { c.width = cv.width; c.height = cv.height; }
  c.getContext('2d', { alpha: false }).drawImage(cv, 0, 0);
}
// A grid on the floor under the rig, in round steps; from the front or the side with no perspective, where the floor is only a
// line, up from it behind the rig
let floor3 = null;
function drawFloor(C, M, B) {
  const away = mostly([M[6], M[7], M[8]]), wall = C.deep < 0.5 && away !== 1, a = wall ? 2 - away : 0, b = wall ? 1 : 2, c = 3 - a - b;   // (across, along or up, and through)
  const span = Math.max(...B.size, 100) * 1.6, step = niceStep(span / 10), k = Math.ceil(span / step), from = q => Math.floor((B.c[q] - span / 2) / step) * step;
  const u0 = from(a), v0 = wall ? B.lo[1] : from(b), at = (u, v) => { const p = []; p[a] = u0 + u * step; p[b] = v0 + v * step; p[c] = wall ? B.c[c] : B.lo[1]; return proj3(C, M, p); };
  ctx.save(); ctx.strokeStyle = withAlpha(SC.canvasInk, 0.14); ctx.lineWidth = 1;
  // (a stroke for each: all of them as one path, as wide as the stage, takes twice as long to paint)
  const seg = (A, Bq) => { if (A[2] > 0 && Bq[2] > 0) { ctx.beginPath(); ctx.moveTo(A[0], A[1]); ctx.lineTo(Bq[0], Bq[1]); ctx.stroke(); } };
  for (let i = 0; i <= k; i++) { seg(at(i, 0), at(i, k)); seg(at(0, i), at(k, i)); }
  if (wall) { ctx.strokeStyle = withAlpha(SC.canvasInk, 0.35); seg(at(0, 0), at(k, 0)); }   // (the floor)
  ctx.restore();
}
// In the corner, X, Y and Z as they point in the view, and beside them a small cube that turns with it too. A click on one of its
// sides looks from there; that one is then lit, and clicked again looks at an angle, as the corner of the cube nearest does (Reset).
// Dragged, it turns the view
const cube3 = { sides: [], corner: null, axes: [], key: '', at: '', t: 0 }, CUBE_R = 12;   // (at: the side one looks from; t: when it was last clicked; half its edge)
function initCube3() {
  const axis = (name, ink) => `<g style="color:var(--${ink})"><path/><text>${name}</text></g>`;   // (in the colours of the arrows that move along them)
  const side = ([v, V]) => (V.n ? `<path class="side" data-v="${v}" role="button" aria-label="From ${V.from}"/>` : '');
  const box = $('#views3'), svg = svgEl(`<svg viewBox="-94 -35 116 70"><g class="axes" transform="translate(-62 0)" aria-hidden="true">${axis('X', 'danger')}${axis('Y', 'canvas-sel')}${axis('Z', 'canvas-ink')}<circle r="2.5"/></g>${Object.entries(CAM_VIEWS).map(side).join('')}<circle class="corner" data-v="iso" role="button" aria-label="Reset" r="4"/></svg>`);
  cube3.axes = [...$$('.axes g', svg)]; cube3.corner = svg.lastChild;
  cube3.sides = [...$$('.side', svg)].map(el => ({ el, v: el.dataset.v, V: CAM_VIEWS[el.dataset.v] }));
  cube3.corner.dataset.tip = 'Reset · Num 0|The whole rig in view, at an angle: as the 3D opens.';
  box.append(svg);
  box.addEventListener('wheel', e => { usePane(pane3()); stageWheel(e); }, { passive: false }); box.addEventListener('contextmenu', e => e.preventDefault());
  box.addEventListener('pointerdown', e => {
    const on = e.target.closest('[data-v]'), d = { yaw: cam3().yaw, pitch: cam3().pitch };
    if (!on || e.button !== 0) return;
    let moved = false;
    box.setPointerCapture(e.pointerId); workIn(true); flight3++;
    followPointer(box, ev => { const dx = ev.clientX - e.clientX, dy = ev.clientY - e.clientY; if (moved = moved || Math.hypot(dx, dy) > 3) orbit3(d, dx, dy); }, ev => {
      const now = performance.now(), again = on.dataset.v === cube3.at && now - cube3.t > 400;   // (the second of a double-click changes nothing)
      if (moved || ev.type !== 'pointerup') return;
      cube3.t = now; goView3(again ? 'iso' : on.dataset.v);
    });
  });
}
function drawCube3(C) {
  const from = ({ V: { at: [yaw, pitch] } }) => Math.abs(wrap180(C.yaw - yaw)) < 0.5 && Math.abs(C.pitch - pitch) < 0.5;
  const at = (cube3.sides.find(from) || { v: '' }).v, yaw = C.yaw + C.tilt[0], pitch = C.pitch + C.tilt[1], key = [C.yaw, C.pitch, yaw, pitch, at].join();
  if (key === cube3.key) return;
  Object.assign(cube3, { key, at });
  const A = camM(C);
  cube3.axes.forEach((el, q) => {
    const x = r3(A[q]), y = r3(-A[3 + q]), [line, name] = el.children;
    line.setAttribute('d', `M0 0L${22 * x} ${22 * y}`);
    name.setAttribute('x', 31 * x); name.setAttribute('y', 31 * y + 3.5);
    name.style.display = Math.hypot(x, y) > 0.2 ? '' : 'none';   // (pointing at the eye it has no room)
  });
  const M = camM({ yaw, pitch }), flat = p => { const v = mulV(M, p); return [r3(CUBE_R * v[0]), r3(-CUBE_R * v[1]), v[2]]; };
  for (const { v, V, el } of cube3.sides) {
    const [x, y, z] = flat(V.n), [[ax, ay], [bx, by]] = AXIS3.filter(e => !v3.dot(e, V.n)).map(flat), on = v === at;   // (its middle, and from there along its two edges)
    el.style.display = z > 0.03 ? '' : 'none';
    if (z <= 0.03) continue;
    el.classList.toggle('on', on);
    el.dataset.tip = on ? `${V.name}|Click it again to look at an angle.` : `${V.name}${V.key ? ' · Num ' + V.key : ''}|The whole rig from ${V.from}, without perspective.`;
    el.setAttribute('d', `M${x - ax - bx} ${y - ay - by}l${2 * ax} ${2 * ay} ${2 * bx} ${2 * by} ${-2 * ax} ${-2 * ay}z`);
  }
  const [cx, cy] = flat([M[6], M[7], M[8]].map(v => (v < 0 ? -1 : 1)));
  cube3.corner.setAttribute('cx', cx); cube3.corner.setAttribute('cy', cy);
}
// A fixture's line, under the LEDs: white when selected, else its group's colour or grey; dashed when it is off or, with
// Wiring, not patched (its colour, how strong, how wide, and whether dashed)
function lineLook(f, where) {
  const sel = ui.sel.has(f.id), at = where && where.get(f.id), hot = ui.hoverFx === f.id || !!at && at.hot;
  return [sel ? SC.canvasSel : fxTag(f) || SC.muted, sel ? 0.95 : hot ? 0.8 : !f.enabled ? 0.2 : at ? 0.5 : 0.35, sel ? 1.5 : 1, !f.enabled || !!where && !at];
}
function drawLine3(line, [col, alpha, width, dashed]) {
  ctx.save();
  ctx.strokeStyle = col; ctx.globalAlpha = alpha; ctx.lineWidth = width;
  if (dashed) ctx.setLineDash([4, 4]);
  ctx.stroke(line);
  ctx.restore();
}
// Over the LEDs: where its data comes in and which way it runs, with Wiring on every one patched, else when selected (a few);
// a thin line along all of the output pointed at. The light of the LEDs stays as it is
function drawOver3({ f, sp, n, r, line }, where) {
  const at = where && where.get(f.id);
  if (at && at.hot && n > 1) drawLine3(line, [SC.canvasInk, 0.9, 1]);
  if (at || (ui.sel.has(f.id) && ui.sel.size <= 6)) drawStart3(sp, n, r);
}
// a ring or a closed path: its line goes round, back to its first pixel
const closed3 = f => (f.type === 'path' && f.closed) || (f.type === 'circle' && clamp(f.sweep, 1, 360) >= 359.99);
function drawStart3(sp, n, r) {
  const x0 = sp[0], y0 = sp[1];
  ctx.save();
  ctx.beginPath(); ctx.arc(x0, y0, r + 4, 0, 6.2832); ctx.strokeStyle = SC.first; ctx.lineWidth = 2; ctx.stroke();
  if (n > 1) {
    // the arrow a little way along, pointing the way the data runs there: along a curve, or a matrix's row (not back to the next)
    const step = i => Math.hypot(sp[2 * i] - sp[2 * i - 2], sp[2 * i + 1] - sp[2 * i - 1]);
    let k = Math.min(n - 1, Math.max(1, Math.round(n * 0.18)));
    if (k < n - 1 && step(k) > 1.5 * step(k + 1)) k++;
    ctx.fillStyle = SC.first; arrowHead(sp[2 * k], sp[2 * k + 1], Math.atan2(sp[2 * k + 1] - sp[2 * k - 1], sp[2 * k] - sp[2 * k - 2]), 7);
  }
  ctx.restore();
}
// Every patched fixture: whether it is the first on its output, and whether that output is the one pointed at
function patchPlaces() {
  const m = new Map();
  for (const c of project.controllers) for (const chain of c.chains) {
    const outs = c.mode !== 'manual', hot = outs && chain.includes(ui.hoverFx);   // (a manual controller has no outputs: each fixture its address)
    chain.forEach((id, i) => m.set(id, { first: outs && !i, hot }));
  }
  return m;
}
// A group's name once, over it; a fixture's own when it is in no group, pointed at, or picked out of its group (a few).
// Where names would cover each other, only those with room (labelRoom), those picked first, then the nearest
function drawLabels3(shown, where, H) {
  if (!ui.showLabels && !where) return;
  ctx.save(); ctx.font = '500 11px ' + FONT_UI; ctx.strokeStyle = SC.canvas; ctx.lineWidth = 3; ctx.lineJoin = 'round';
  const write = (t, x, y) => { ctx.strokeText(t, x, y); ctx.fillText(t, x, y); };   // (an edge of black, to be read over lit LEDs)
  const room = labelRoom(), few = ui.sel.size <= 6, groups = new Map();
  for (const s of shown) if (s.f.group != null) { const l = groups.get(s.f.group); if (l) l.push(s); else groups.set(s.f.group, [s]); }
  for (const [id, l] of groups) if (l.length < 2 || !groupById(id)) groups.delete(id);
  const whole = new Set([...groups].filter(([, l]) => l.every(s => ui.sel.has(s.f.id))).map(([id]) => id));   // (picked as one)
  const own = f => ui.hoverFx === f.id || (few && ui.sel.has(f.id) && !whole.has(f.group));
  // (one picked by itself: under its arrows and rings, not over them)
  const held = f => !!H && ui.sel.size === 1 && H.list[0] === f;
  const name = (s, must) => {
    const { f, sp } = s, m = f._n >> 1, low = held(f), x = sp[2 * m] + (low ? -ctx.measureText(f.name).width / 2 : 8), y = sp[2 * m + 1] + (low ? H.R + 18 : -8);
    if (!ui.showLabels || (!must && groups.has(f.group)) || !room(x, y, f.name, must)) return;
    ctx.fillStyle = ui.sel.has(f.id) ? SC.canvasSel : fxTag(f) || SC.canvasInk; ctx.globalAlpha = f.enabled ? 0.9 : 0.5;
    write(f.name, x, y);
    ctx.globalAlpha = 1;
  };
  // with Wiring, each output where its data comes in: by the mark there, on the side away from the fixture's own LEDs
  if (where) {
    ctx.font = '600 10px ' + FONT_MONO;
    for (const { f, sp, r, x0, y0, x1, y1 } of [...shown].reverse()) {
      const at = where.get(f.id);
      if (!at || !at.first) continue;
      const t = 'OUT ' + (f._patch ? outLabel(f._patch) : ''), w = ctx.measureText(t).width, dx = sp[0] - (x0 + x1) / 2, dy = sp[1] - (y0 + y1) / 2, beside = 2 * Math.abs(dx) >= Math.abs(dy);
      const x = !beside ? sp[0] - w / 2 : dx < 0 ? sp[0] - r - 9 - w : sp[0] + r + 9, y = beside ? sp[1] + 3.5 : dy < 0 ? sp[1] - r - 9 : sp[1] + r + 16;
      if (!room(x, y, t, at.hot)) continue;
      ctx.fillStyle = at.hot ? SC.canvasSel : SC.canvasInk; write(t, x, y);
    }
    ctx.font = '500 11px ' + FONT_UI;
  }
  for (const s of shown) if (own(s.f)) name(s, true);
  if (ui.showLabels) for (const [id, l] of groups) {
    const g = groupById(id), t = groupName(g), w = ctx.measureText(t).width;
    const x = (Math.min(...l.map(s => s.x0)) + Math.max(...l.map(s => s.x1)) - w) / 2, y = Math.min(...l.map(s => s.y0)) - 12;
    if (!room(x, y, t, whole.has(id))) continue;
    ctx.fillStyle = whole.has(id) ? SC.canvasSel : g.tag || SC.canvasInk;
    write(t, x, y);
  }
  for (let k = shown.length - 1; k >= 0; k--) if (!own(shown[k].f)) name(shown[k], false);
  ctx.restore();
}

/* ---------- handles: arrows to move along an axis, rings to turn about one, a strip's ends to drag onto corners ---------- */
let handles3 = [], hot3 = '';   // hot3: the arrow or ring pointed at (its kind and axis)
const AXIS3 = [[1, 0, 0], [0, 1, 0], [0, 0, 1]], AXES3 = 'XYZ', mostly = v => [0, 1, 2].reduce((a, q) => (Math.abs(v[q]) > Math.abs(v[a]) ? q : a), 0);   // (which axis a direction runs along most)
// What they hold: the box round what is selected, its middle (where it was, while it is turned) and that on screen, and the
// rings' radius there (R) and in space (r). They are a part of what is selected, about a quarter of it, so they come nearer and
// go further with it: from the least that can be taken hold of to a sixth of the stage
function hold3(C, M) {
  const list = mappingLocked() || ui.tool !== 'select' ? [] : selected().filter(f => !f.locked && f._p3);
  if (!list.length) return null;
  const T = drag3 && drag3.kind === 'turn' ? drag3 : null, B = bounds3(list), c = T ? T.c : B.c, at = proj3(C, M, c), s = at[3];
  if (at[2] <= 0) return null;
  const R = T ? T.r * s : clamp(far3(list, c) * s * 0.26, 20, Math.min(VW, VH) / 6);
  return { list, B, c, at, T, R, r: R / s };
}
// A point of the ring round an axis, its angle counted as turn3 turns (right-handed)
const ringAt = (c, q, r, a) => { const p = c.slice(); p[(q + 1) % 3] += Math.cos(a) * r; p[(q + 2) % 3] += Math.sin(a) * r; return p; };
// The rings, one fine line each, bright on the side towards the eye and fading round the back: one for each axis that turning
// about does something, so a strip lying along an axis has two and a dot none; red when pointed at. While one is dragged, it
// alone: a mark every 15° from where it was held, and how far it has turned, in red with its angle
function drawRings3(C, M, { B, c, at: [cx, cy, d], T, R, r }) {
  const most = Math.max(...B.size), N = 96;
  if (!T && !(most > 0.5)) return;
  AXIS3.forEach((_, q) => {
    if (T ? T.q !== q : Math.max(B.size[(q + 1) % 3], B.size[(q + 2) % 3]) < most * 0.01) return;
    const on = (a, k = 1) => proj3(C, M, ringAt(c, q, r * k, a)), P = Array.from({ length: N + 1 }, (_, i) => on(i * 2 * Math.PI / N));
    // how far behind the middle each piece is, a share of the radius, and from it its brightness in eight steps: the pieces of
    // one step are one line, so it has no joints
    const back = i => ((P[i][2] + P[i + 1][2]) / 2 - d) / r, step = i => { const k = clamp(back(i) / 0.75, 0, 1); return Math.round(8 * (1 - k * k * (3 - 2 * k))); };
    const hot = !T && hot3 === 'turn' + q, near = [];
    ctx.strokeStyle = hot ? SC.first : SC.canvasSel; ctx.lineWidth = hot ? 2 : 1;
    let from = 0;
    while (from < N && step(from) === step((from + N - 1) % N)) from++;
    for (let n = 0; n < N;) {
      const l = step((from + n) % N);
      ctx.beginPath(); ctx.moveTo(P[(from + n) % N][0], P[(from + n) % N][1]);
      for (; n < N && step((from + n) % N) === l; n++) { const e = P[(from + n) % N + 1]; ctx.lineTo(e[0], e[1]); }
      ctx.globalAlpha = 0.08 + (hot ? 0.92 : 0.67) * l / 8; ctx.stroke();
    }
    ctx.globalAlpha = 1;
    if (!T) {
      for (let i = 0; i < N; i++) if (back(i) <= 0.25) near.push([P[i][0], P[i][1], P[i + 1][0], P[i + 1][1]]);
      handles3.push({ kind: 'turn', q, near, c, r });
      return;
    }
    const line = (a, b) => { ctx.beginPath(); ctx.moveTo(a[0], a[1]); ctx.lineTo(b[0], b[1]); ctx.stroke(); }, to = T.a0 + rad(T.deg);
    ctx.globalAlpha = 0.45; for (let k = 0; k < 24; k++) line(on(T.a0 + rad(15 * k)), on(T.a0 + rad(15 * k), k % 6 ? 1.09 : 1.18));
    ctx.fillStyle = ctx.strokeStyle = SC.first;
    ctx.globalAlpha = 0.18; ctx.beginPath(); ctx.moveTo(cx, cy);
    for (let k = 0, n = Math.max(1, Math.ceil(Math.abs(T.deg) / 4)); k <= n; k++) { const e = on(T.a0 + rad(T.deg * k / n)); ctx.lineTo(e[0], e[1]); }
    ctx.closePath(); ctx.fill('evenodd');
    ctx.globalAlpha = 0.5; line([cx, cy], on(T.a0));
    ctx.globalAlpha = 1; ctx.lineWidth = 1.5; line([cx, cy], on(to));
    const e = on(to); ctx.beginPath(); ctx.arc(e[0], e[1], 3, 0, 6.2832); ctx.fill();
    say3(`${AXES3[q]} ${T.deg}°`, cx, cy - R - 14);
  });
}
// A few letters over the rig, to be read on anything
function say3(t, x, y) {
  ctx.save(); ctx.font = '12px ' + FONT_MONO; ctx.textAlign = 'center'; ctx.lineWidth = 4; ctx.lineJoin = 'round'; ctx.strokeStyle = SC.canvas; ctx.fillStyle = SC.canvasSel;
  ctx.strokeText(t, x, y); ctx.fillText(t, x, y); ctx.restore();
}
// Where a ring is held: the angle on it under the pointer. A ring seen nearly from its edge has no angle to speak of: there the
// pointer runs along its near side instead, a radius for a radian
function gripRing(q, c, r, sx, sy) {
  const C = cam3(), M = camM(C), flat = Math.abs([M[6], M[7], M[8]][q]) < 0.3;
  const P = Array.from({ length: 72 }, (_, i) => proj3(C, M, ringAt(c, q, r, i * Math.PI / 36)));
  const best = by => P.reduce((b, p, i) => (by(p) < by(P[b]) ? i : b), 0) * Math.PI / 36;
  if (!flat) { const a = angleOn(q, c, sx, sy); return { a0: a == null ? best(p => Math.hypot(p[0] - sx, p[1] - sy)) : a, run: null }; }
  const a = best(p => p[2]), [x0, y0] = proj3(C, M, ringAt(c, q, r, a - 0.05)), [x1, y1] = proj3(C, M, ringAt(c, q, r, a + 0.05)), L = Math.hypot(x1 - x0, y1 - y0) || 1;
  return { a0: best(p => Math.hypot(p[0] - sx, p[1] - sy)), run: [(x1 - x0) / L * 0.1 / L, (y1 - y0) / L * 0.1 / L] };
}
function angleOn(q, c, sx, sy) {
  const p = onPlane(ray3(sx, sy), c, AXIS3[q]), u = (q + 1) % 3, v = (q + 2) % 3;
  return p && Math.atan2(p[v] - c[v], p[u] - c[u]);
}
function drawHandles3(C, M, H) {
  handles3 = [];
  if (!H) return;
  const { list, c, at: [cx, cy], T, R, r } = H, len = r * 1.36, big = clamp(R / 44, 0.7, 1.4), cols = [SC.first, SC.canvasSel, SC.canvasInk];
  ctx.save();
  if (T || !drag3 || drag3.kind === 'orbit' || drag3.kind === 'pan') drawRings3(C, M, H);
  if (T) { ctx.restore(); return; }
  AXIS3.forEach((e, q) => {
    const [x1, y1, d1] = proj3(C, M, c.map((v, k) => v + e[k] * len));
    if (d1 <= 0 || Math.hypot(x1 - cx, y1 - cy) < R * 0.18) return;   // pointing at the camera: no use
    const a = Math.atan2(y1 - cy, x1 - cx);
    const hot = hot3 === 'axis' + q;
    ctx.strokeStyle = ctx.fillStyle = cols[q]; ctx.lineWidth = hot ? 2.5 : 1.5;
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(x1, y1); ctx.stroke();
    const u = Math.cos(a), v = Math.sin(a), w = (hot ? 4 : 3.25) * big;
    ctx.beginPath(); ctx.moveTo(x1 + u * 9 * big, y1 + v * 9 * big); ctx.lineTo(x1 - v * w, y1 + u * w); ctx.lineTo(x1 + v * w, y1 - u * w); ctx.fill();
    if (hot) say3(AXES3[q], x1 + u * (9 * big + 11), y1 + v * (9 * big + 11) + 4);   // (which one it is, pointed at or dragged)
    handles3.push({ kind: 'axis', q, x0: cx, y0: cy, x1, y1, len });
  });
  ctx.fillStyle = SC.canvasSel; ctx.beginPath(); ctx.arc(cx, cy, 2, 0, 6.2832); ctx.fill();
  if (list.length === 1) for (const hd of points3(M, list[0])) {
    const [x, y, dd] = proj3(C, M, hd.p);
    if (dd <= 0 || Math.hypot(x - cx, y - cy) < 28) continue;   // (so small there, or seen from its end: they would be over the arrows and rings)
    ctx.fillStyle = SC.canvasSel; ctx.strokeStyle = SC.canvas; ctx.lineWidth = 1.5; ctx.beginPath();
    if (hd.from) {   // a curve's handle, at the end of a line from its point
      const [x0, y0] = proj3(C, M, hd.from);
      ctx.strokeStyle = SC.canvasSel; ctx.lineWidth = 1; ctx.moveTo(x0, y0); ctx.lineTo(x, y); ctx.stroke(); ctx.beginPath(); ctx.arc(x, y, 3.5, 0, 6.2832); ctx.fill();
    } else { ctx.rect(x - 4, y - 4, 8, 8); ctx.fill(); ctx.stroke(); }
    handles3.push(Object.assign(hd, { x, y }));
  }
  ctx.restore();
}
// What of one fixture is dragged by itself: a strip's ends, the points a path has in space, or, of a drawing placed there, its
// own handles as on the canvas (a curve's points with their handles, a matrix's corners) and a circle's edge; none when that is
// seen from its side (n: the way it faces)
function points3(M, f) {
  if (f.type === 'line') return [['a3', false], ['b3', true]].map(([k, two]) => ({ kind: 'end', f, k, two, p: f[k] || toWorld(two ? f.x2 : f.x1, two ? f.y2 : f.y1) }));
  if (f.type === 'dot' || f.each) return [];
  if (f.p3) return f.p3.length > 300 ? [] : Array.from({ length: f.p3.length / 3 }, (_, i) => ({ kind: 'point', f, i, p: f.p3.slice(3 * i, 3 * i + 3) }));
  const T = f.t3, R = T ? rotM(T.rx, T.ry, T.rz) : rotM(0, 0, 0), n = [R[2], R[5], R[8]], t = rad(ovalRot(f)), k = f._n >> (closed3(f) ? 2 : 1);
  if (Math.abs(dot3(n, [M[6], M[7], M[8]])) < 0.12) return [];
  const hs = f.type !== 'circle' ? handlesOf(f).filter(h => !h.rot) : [isOval(f) ? { id: 'r', x: f.cx + f.r * Math.cos(t), y: f.cy + f.r * Math.sin(t) } : { id: 'r', x: f._pts[2 * k], y: f._pts[2 * k + 1] }];
  return hs.map(h => ({ kind: 'point', f, n, hd: h, p: placeOf3(f, h.x, h.y), from: h.ctl && placeOf3(f, h.ax, h.ay) }));
}
function hitHandle3(sx, sy) {
  const end = handles3.slice().reverse().find(hd => (hd.kind === 'end' || hd.kind === 'point') && Math.abs(hd.x - sx) <= 7 && Math.abs(hd.y - sy) <= 7);
  if (end) return end;
  // the closest arrow or ring (by its side towards the eye); where they cross, the arrow
  let best = null, near = 7;
  const take = (hd, k) => { if (k < near) { near = k; best = hd; } };
  for (const hd of handles3) {
    if (hd.kind === 'axis') take(hd, distSeg(sx, sy, hd.x0 + (hd.x1 - hd.x0) * 0.3, hd.y0 + (hd.y1 - hd.y0) * 0.3, hd.x1 + (hd.x1 - hd.x0) * 0.15, hd.y1 + (hd.y1 - hd.y0) * 0.15));
    else if (hd.kind === 'turn') for (const g of hd.near) take(hd, distSeg(sx, sy, ...g) + 1);
  }
  return best;
}
// Where fixtures start and end in space, on screen: corners to snap onto (drawn: where each is on the canvas)
function endsOnScreen(skip) {
  const C = cam3(), M = camM(C), out = [], add = (p, drawn) => { const [x, y, d] = proj3(C, M, p); if (d > 0) out.push({ p, x, y, drawn }); };
  for (const f of project.fixtures) {
    if (skip.has(f.id) || !f._p3 || !f._n) continue;
    const P = f._p3, n = f._n;
    if (f.type === 'line' && f.a3) { add(f.a3, () => [f.x1, f.y1]); add(f.b3, () => [f.x2, f.y2]); }
    else for (const i of n > 1 ? [0, n - 1] : [0]) add([P[3 * i], P[3 * i + 1], P[3 * i + 2]], () => [f._pts[2 * i], f._pts[2 * i + 1]]);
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
function facingPlane() {   // (its normal)
  const M = camM(cam3());
  return AXIS3[mostly([M[6], M[7], M[8]])];
}

/* ---------- picking and the pointer ---------- */
// The fixture nearest the pointer on screen, within 8 pixels of its line or its LEDs
function hit3(sx, sy) {
  if (!pick3) return null;
  let best = null, bd = 8;
  for (let k = pick3.length - 1; k >= 0; k--) {
    const { f, sp, r, x0, y0, x1, y1 } = pick3[k], n = f._n;
    if (f.locked || sx < x0 - 20 || sx > x1 + 20 || sy < y0 - 20 || sy > y1 + 20) continue;   // (none of its lights near)
    let d = n === 1 ? Math.hypot(sx - sp[0], sy - sp[1]) - r : Infinity;
    for (let i = 1; i < n && d > 0; i++) d = Math.min(d, distSeg(sx, sy, sp[2 * i - 2], sp[2 * i - 1], sp[2 * i], sp[2 * i + 1]));
    if (closed3(f) && n > 2) d = Math.min(d, distSeg(sx, sy, sp[2 * n - 2], sp[2 * n - 1], sp[0], sp[1]));
    if (d < bd) { bd = d; best = f; }
  }
  return best;
}
// The pixel nearest the pointer on screen, of one fixture or of all, no further from it than so many pixels
function pixelAt3(sx, sy, only, within = 10) {
  let best = null, bd = Infinity;
  for (const { f, sp, r, x0, y0, x1, y1 } of pick3 || []) {
    const o = r + within;
    if ((only && f !== only) || sx < x0 - o || sx > x1 + o || sy < y0 - o || sy > y1 + o) continue;
    for (let i = 0; i < f._n; i++) { const d = Math.hypot(sx - sp[2 * i], sy - sp[2 * i + 1]); if (d < bd && d < o) { bd = d; best = { f, i }; } }
  }
  return best;
}
let drag3 = null;
// Whether something of the rig is being dragged there, not the view; and whether anything is, there or on the canvas
const moving3 = () => !!drag3 && drag3.kind !== 'orbit' && drag3.kind !== 'pan', dragging = () => !!(drag || drag3);
// The left button turns the view on nothing, or draws with a tool in hand; the middle one, or Alt, turns it wherever it is; the
// right one, or Space, moves it
function down3(e, sx, sy) {
  flight3++;
  const turn = !spaceHeld && ((e.button === 1 && !e.shiftKey) || (e.button === 0 && e.altKey)), orbit = o => { drag3 = Object.assign({ kind: 'orbit', sx, sy, yaw: cam3().yaw, pitch: cam3().pitch, moved: false }, o); cv.style.cursor = 'grabbing'; };
  if (turn) { orbit({ add: true }); return; }
  if (e.button === 1 || e.button === 2 || spaceHeld) { drag3 = { kind: 'pan', sx, sy, t: cam3().t.slice(), button: e.button }; cv.style.cursor = 'grabbing'; return; }
  if (e.button !== 0) return;
  if (ui.outputMode === 'pixel') { const hp = pixelAt3(sx, sy); if (hp) { pickPixel(hp.f, hp.i); return; } }
  if (drawing3()) { drawDown3(e, sx, sy); return; }
  const hd = !mappingLocked() && hitHandle3(sx, sy);
  if (hd && hd.kind === 'axis') {
    const L = Math.hypot(hd.x1 - hd.x0, hd.y1 - hd.y0), list = selected().filter(x => !x.locked);
    drag3 = { kind: 'axis', q: hd.q, sx, sy, dir: [(hd.x1 - hd.x0) / L, (hd.y1 - hd.y0) / L], ppu: L / hd.len, origs: new Map(list.map(x => [x.id, keep3(x)])), moved: false };
    cv.style.cursor = 'grabbing';
    return;
  }
  if (hd && hd.kind === 'turn') {
    const list = selected().filter(x => !x.locked), g = gripRing(hd.q, hd.c, hd.r, sx, sy);
    drag3 = { kind: 'turn', q: hd.q, c: hd.c, r: hd.r, ...g, last: g.run ? 0 : g.a0, sum: 0, deg: 0, sx, sy, origs: new Map(list.map(x => [x.id, keep3(x)])), moved: false };
    cv.style.cursor = 'grabbing'; redrawStage();
    return;
  }
  if (hd && (hd.kind === 'end' || hd.kind === 'point')) {
    drag3 = { kind: hd.kind, f: hd.f, k: hd.k, i: hd.i, hd: hd.hd, sx, sy, n: hd.n || facingPlane(), p0: hd.p.slice(), orig: keep3(hd.f), o: snapshotGeom(hd.f), ends: hd.from ? [] : endsOnScreen(new Set([hd.f.id])), moved: false };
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
  orbit({ add: e.shiftKey || e.metaKey || e.ctrlKey });   // (a click there lets go of the selection)
}
function move3d(e, sx, sy) {
  if (drawing3() && (!drag3 || drag3.kind === 'draw' || drag3.kind === 'pen')) { drawMove3(e, sx, sy); return; }
  if (!drag3) {
    const hd = hitHandle3(sx, sy), f = hd ? null : hit3(sx, sy), was = ui.hoverFx, hot = hd && hd.q != null ? hd.kind + hd.q : '';
    if (hot !== hot3) { hot3 = hot; redrawStage(); }
    ui.hoverFx = f ? f.id : null;
    const px = ui.hoverPx; ui.hoverPx = f ? pixelAt3(sx, sy, f) : null;   // its address in the status bar, its place in the 2D beside
    if (ui.hoverPx) ui.hoverPx.on = pane;
    if (sideBySide() && (px && px.i) !== (ui.hoverPx && ui.hoverPx.i)) redrawStage();
    cv.style.cursor = hd ? (hd.q == null ? 'crosshair' : 'grab') : f ? 'move' : 'grab';
    if (was !== ui.hoverFx) redrawStage();
    return;
  }
  const d = drag3, C = cam3();
  d.moved = d.moved || Math.hypot(sx - d.sx, sy - d.sy) > 3;
  if (d.kind === 'orbit') { if (d.moved) orbit3(d, sx - d.sx, sy - d.sy); return; }
  if (d.kind === 'pan') {
    const M = camM(C), s = C.dist / focal(), dx = -(sx - d.sx) * s, dy = (sy - d.sy) * s;
    const right = [M[0], M[1], M[2]], up = [M[3], M[4], M[5]];
    C.t = d.t.map((v, q) => v + right[q] * dx + up[q] * dy);
    redrawStage(); return;
  }
  const g = project.settings.grid, grid = v => (ui.snap && !e.altKey && g > 0 ? Math.round(v / g) * g : v);
  const apply = dl => { for (const [id, o] of d.origs) { const f = fxById(id); if (f) { back3(f, o); move3(f, dl); } } markGeom(); syncInspector(); redrawStage(); };
  // turned by whole degrees, or steps of 15 with Shift, as on the canvas
  if (d.kind === 'turn' && d.moved) {
    const a = d.run ? (sx - d.sx) * d.run[0] + (sy - d.sy) * d.run[1] : angleOn(d.q, d.c, sx, sy);
    if (a == null) return;
    d.sum += wrap180((a - d.last) * 180 / Math.PI); d.last = a;
    d.deg = e.shiftKey ? Math.round(d.sum / 15) * 15 : Math.round(d.sum);
    for (const [id, o] of d.origs) { const f = fxById(id); if (f) { back3(f, o); if (d.deg) turn3(f, 'xyz'[d.q], d.deg, d.c); } }
    markGeom(); syncInspector(); redrawStage();
    return;
  }
  if (d.kind === 'axis' && d.moved) {
    const t = grid(((sx - d.sx) * d.dir[0] + (sy - d.sy) * d.dir[1]) / d.ppu);
    apply(AXIS3[d.q].map(v => v * t));
    return;
  }
  if (d.kind === 'move' && d.moved) {
    const p = onPlane(ray3(sx, sy), d.plane, d.n);
    if (!p) return;
    let dl = p.map((v, q) => v - d.p0[q]);
    if (e.shiftKey) { const q = mostly(dl); dl = dl.map((v, k) => (k === q ? v : 0)); }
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
  if ((d.kind === 'end' || d.kind === 'point') && d.moved) {
    let p = onPlane(ray3(sx, sy), d.p0, d.n);
    if (!p) return;
    const hit = !e.altKey && nearestEnd(d.ends, sx, sy), f = d.f;
    if (d.hd) {   // on its drawing, as on the canvas (Shift: a matrix square; Alt: a curve's handle by itself); on the grid where that lies along it
      if (!d.o.t3) { make3(f); d.o = snapshotGeom(f); }   // (one that lay flat is placed in space only once it is dragged)
      if (hit) p = hit.e.p; else if (d.n.some(v => Math.abs(v) > 0.9999)) p = p.map((v, q) => (Math.abs(d.n[q]) > 0.5 ? v : grid(v)));
      dragHandle(f, d.o, d.hd, ...onDrawing(d.o, p).map(r3), e, v => v);
    } else {
      if (e.shiftKey) { const dl = p.map((v, q) => v - d.p0[q]), q = mostly(dl); p = d.p0.map((v, k) => (k === q ? p[k] : v)); }
      p = (hit ? hit.e.p : p.map(grid)).map(r3);
      if (d.kind === 'point') f.p3 = d.orig.p3.map((v, j) => (j >= 3 * d.i && j < 3 * d.i + 3 ? p[j % 3] : v));
      else { back3(f, d.orig); make3(f); f[d.k] = p; fitPitch(f, d.k === 'a3' ? 'end' : 'start'); }   // (its pitch locked, the end lands on a whole pixel, as on the canvas)
    }
    markGeom(); syncInspector(); redrawStage();
  }
}
function up3(e, sx, sy) {
  const d = drag3; drag3 = null;
  if (!d) return;
  cv.style.cursor = drawing3() ? 'crosshair' : '';
  if (d.kind === 'draw' || d.kind === 'pen') { drawUp3(d); return; }
  if (d.kind === 'move' && !d.moved) clickPixel(pixelAt3(sx, sy, ui.sel.size === 1 ? selected()[0] : null));
  if (d.kind === 'orbit' && !d.moved && !d.add && ui.sel.size) { ui.sel.clear(); onSelection(); }
  // a drawing made larger here stays in the zone that lights it
  if (d.hd && d.moved) { const [x, y] = center2(d.o); intoZone(d.f, project.zones.slice().reverse().find(z => x >= z.x && y >= z.y && x < z.x + z.w && y < z.y + z.h) || selZone()); markGeom(); }
  if ((['move', 'axis', 'end', 'point'].includes(d.kind) || d.deg) && d.moved) { commit({ lists: !!d.o && d.o.pixels !== d.f.pixels }); renderRight(); }
  if (d.kind === 'turn') redrawStage();
  if (d.kind === 'pan' && d.button === 2 && !d.moved && e.type === 'pointerup' && !pathDraft) {
    const f = hit3(sx, sy);
    if (!f) spaceMenu(e); else if (!mappingLocked()) fixtureMenu(e, f, stagePick(f));
  }
}
// Nearer or further: what is under the pointer stays there, as on the canvas. Coming nearer, that is at the depth of the LED
// closest to it, so the view then turns round it. Not so far that the rig is lost: a tenth as large as all in view
function wheel3(e) {
  const C = cam3(), M = camM(C), [sx, sy] = evPos(e), was = C.dist;
  flight3++;
  C.dist = clamp(was * Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)), 20, Math.max(was, whole3().dist * 10));
  const k = C.dist / was, px = k < 1 && pixelAt3(sx, sy, null, 40);
  C.dist = was;   // (the ray under the pointer, from where the camera was)
  const p = onPlane(ray3(sx, sy), px ? [0, 1, 2].map(q => px.f._p3[3 * px.i + q]) : C.t, [M[6], M[7], M[8]]);
  C.dist = was * k;
  if (p) C.t = C.t.map((v, q) => p[q] + (v - p[q]) * k);
  redrawStage();
}
function dbl3(sx, sy) {
  if (drawing3()) return;
  const hd = mappingLocked() ? null : hitHandle3(sx, sy);
  if (hd && hd.hd && hd.hd.id[0] === 'v') { toggleSmooth(hd.f, +hd.hd.id.slice(1)); return; }   // (a curve's point: a corner, or smooth)
  const f = hit3(sx, sy);
  if (f) pickOne(f); else fit3d();
}

/* ---------- the stage bar's 2D, both and 3D ---------- */
// The 2D (false: the canvas, where fixtures and zones are drawn, and where the mapping puts each LED), the 3D (true: the rig in
// space) or both side by side ('both')
function set3dView(v) {
  const had = shows3();
  v = v === 'both' ? v : !!v;
  keepView2(() => { ui.view3 = v; usePane(PANES[0]); update3dUI(); });
  if (v !== 'both') work3 = v;
  markGeom(); rebuildGeometry();   // (places in space worked out now that the view uses them)
  if (v === true && ui.tool === 'zone') setTool('select');
  if (ui.rightTab !== 'settings') renderRight();   // (what the Inspector and the Content tab offer is the view's)
  if (!project.fixtures.length) renderFxList();   // (how to begin, too)
  if (v && !had) { fit3d(); if (!ui.seen3) { ui.seen3 = true; toast('3D (beta): drag to turn, right-drag to pan, scroll to zoom. The cube in the corner looks from the front, the side or the top.'); } }
  savePrefs(); redrawStage();
}
function update3dUI() {
  const two = shows2(), three = shows3(), now = !three ? '2d' : two ? 'both' : '3d';
  for (const b of $('#views').children) { const on = b.dataset.view === now; b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); }
  stageEl.classList.toggle('split', sideBySide()); setSplit(ui.split);
  // without the 2D, what works there only is out of the way: the Zone tool, and what is shown over the canvas
  for (const el of [$('#rail'), $('.stagebar')]) el.classList.toggle('no2d', !two);
  $('#views3').hidden = !three;
  $('#zoomLbl').style.visibility = two ? '' : 'hidden';   // (its room kept: Fit and the side panel's button stay at the right)
  $('#btnFit').dataset.tip = two && three ? 'Fit · F|The whole canvas and the whole rig in view.' : three ? 'Fit · F|The whole rig in view.' : 'Fit · F|Shows the whole canvas.';
  // under the fixtures: what to add and what to import, for the view on the stage
  $('#btnAddFx').textContent = three ? '+ Add 3D' : '+ Add';
  const b = $('#btnImportSvg');
  b.textContent = three ? 'Import…' : 'SVG…';
  b.title = three ? 'A 3D model (OBJ, STL, glTF, DXF), or pixels from MADRIX, ELM or nouPix (CSV)' : 'Import an SVG as fixtures and/or guide';
}
function init3dUI() {
  for (const b of $('#views').children) b.addEventListener('click', () => { const v = { '2d': false, both: 'both', '3d': true }[b.dataset.view]; if (v !== ui.view3) set3dView(v); });
  initPaneGrip(); initCube3();
  update3dUI();
}

/* ---------- the mapping, in the Content tab ---------- */
// Each mapping's picture, small beside its name
const MAP_ICONS = {
  layout: '<rect x="3" y="5" width="24" height="20"/><path d="M4 22l7-9 5 6 4-4 6 7"/>',
  flat: '<path d="M4 8h10v16H4z M14 12l12-4v16l-12-4"/>',
  cylinder: '<ellipse cx="15" cy="7" rx="9" ry="3"/><path d="M6 7v16c0 1.7 4 3 9 3s9-1.3 9-3V7"/>',
  sphere: '<circle cx="15" cy="15" r="11"/><ellipse cx="15" cy="15" rx="5" ry="11"/><path d="M4 15h22"/>',
};
// Small pictures of things in space, drawn thin and sharp: the mapping, a model, a list of pixels, a shape.
// A canvas as fine as the screen: a point of it for each of the screen's own, drawn in CSS pixels (px: one of the
// screen's points); null while it isn't on the page
function sharp(cv2) {
  const b = cv2.getBoundingClientRect(), k = cv2.ownerDocument.defaultView.devicePixelRatio || 1;
  const W = Math.round((b.width - (cv2.offsetWidth - cv2.clientWidth)) * k), H = Math.round((b.height - (cv2.offsetHeight - cv2.clientHeight)) * k);
  if (W < 2 || H < 2) return null;
  if (cv2.width !== W || cv2.height !== H) { cv2.width = W; cv2.height = H; }
  const c = cv2.getContext('2d');
  c.setTransform(k, 0, 0, k, 0, 0); c.clearRect(0, 0, W, H); c.lineJoin = 'round';
  return { c, w: W / k, h: H / k, px: 1 / k };
}
// Places in space (each list x, y, z, x, y, z…) turned by M and fitted into a box of a picture: x, y there and how near,
// from 0, the furthest, to 1
function fitIn(lists, M, x, y, w, hh) {
  const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  const out = lists.map(P => {
    const v = new Float32Array(P.length);
    for (let i = 0; i < P.length; i += 3) for (let q = 0; q < 3; q++) {
      const a = (M[3 * q] * P[i] + M[3 * q + 1] * P[i + 1] + M[3 * q + 2] * P[i + 2]) * (q === 1 ? -1 : 1);
      v[i + q] = a; if (a < lo[q]) lo[q] = a; if (a > hi[q]) hi[q] = a;
    }
    return v;
  });
  const k = Math.min(w / Math.max(1e-9, hi[0] - lo[0]), hh / Math.max(1e-9, hi[1] - lo[1])), deep = hi[2] - lo[2], thin = deep < 1e-6 * Math.max(1e-9, hi[0] - lo[0], hi[1] - lo[1]);
  for (const v of out) for (let i = 0; i < v.length; i += 3) {
    v[i] = x + w / 2 + (v[i] - (lo[0] + hi[0]) / 2) * k; v[i + 1] = y + hh / 2 + (v[i + 1] - (lo[1] + hi[1]) / 2) * k; v[i + 2] = thin ? 1 : (v[i + 2] - lo[2]) / deep;
  }
  return out;
}
const PIC_M = () => camM({ yaw: -35, pitch: 22 });   // the point of view of those that don't follow the 3D view's
// One of them drawn: a thin line through its places, what is further back fainter (a stretch as faint all along is one
// stroke, so no joint shows), or a small square at each
function thinLine(c, v, col, o = {}) {
  const last = v.length - 3, by = 3 * Math.max(1, Math.floor(v.length / 1200)), at = [];
  for (let i = 0; i < last; i += by) at.push(i);
  at.push(last); if (o.closed && last > 3) at.push(0);
  c.strokeStyle = col; c.lineWidth = 1;
  let faint = -1;
  for (let j = 1; j < at.length; j++) {
    const a = at[j - 1], b = at[j], f = Math.round((0.3 + 0.35 * (v[a + 2] + v[b + 2])) * 12) / 12;
    if (f !== faint) { if (faint >= 0) c.stroke(); faint = f; c.globalAlpha = (o.alpha ?? 1) * f; c.beginPath(); c.moveTo(v[a], v[a + 1]); }
    c.lineTo(v[b], v[b + 1]);
  }
  if (faint >= 0) c.stroke();
  c.globalAlpha = 1;
}
function squares(c, v, col, size, alpha = 1) {
  c.fillStyle = col;
  for (let i = 0, by = 3 * Math.ceil(v.length / 60000); i < v.length; i += by) { c.globalAlpha = alpha * (0.3 + 0.7 * v[i + 2]); c.fillRect(v[i] - size / 2, v[i + 1] - size / 2, size, size); }
  c.globalAlpha = 1;
}
// How far apart places are in a picture, one to the next, most of them
function apart(v) {
  const d = [];
  for (let i = 3, by = 3 * Math.ceil(v.length / 900); i < v.length; i += by) d.push(Math.hypot(v[i] - v[i - 3], v[i + 1] - v[i - 2]));
  return d.sort((a, b) => a - b)[d.length >> 1] || 0;
}

// The LEDs where a path turns sharply (a frame's corners), a few at most: a curve has none
function corners3(f) {
  const P = f._p3, out = [];
  if (f.type !== 'path') return out;
  for (let i = 3; i + 5 < P.length; i += 3) {
    const a = [P[i] - P[i - 3], P[i + 1] - P[i - 2], P[i + 2] - P[i - 1]], b = [P[i + 3] - P[i], P[i + 4] - P[i + 1], P[i + 5] - P[i + 2]];
    if (dot3(a, b) < 0.94 * Math.hypot(...a) * Math.hypot(...b)) out.push(i / 3);
  }
  return out.length > 80 ? [] : out;
}

// The zone's mapping on this rig, two pictures in one black frame: the zone's picture with what it plays, faint, and where
// each of its strips takes its colours as a thin line over it; the rig in space, from the 3D view's point of view, faint, with
// the zone's own fixtures in the light their LEDs send. What stays the same while the rig does is worked out once (mapPlan); the light goes on the view
// frames, as the stage's
let mapPrev = null;
function mapPlan(z, w, hh, px) {
  const W = z.w, H = z.h, half = w / 2, top = 23, pad = 10, on = v => Math.round(v / px) * px;
  const s = Math.min((half - 2 * pad) / W, (hh - top - pad) / H), cw = Math.max(px, on(W * s)), ch = Math.max(px, on(H * s)), x = on((half - cw) / 2), y = on(top + (hh - top - pad - ch) / 2);
  const list = project.fixtures.filter(f => f._pts && f._p3 && f._n), total = list.reduce((n, f) => n + f._n, 0), least = clamp(Math.round(600 / Math.max(1, list.length)), 2, 24);
  const V = fitIn(list.map(f => f._p3), camM(ui.cam3 || { yaw: -35, pitch: 25 }), half + pad, top, half - 2 * pad, hh - top - pad);
  const P = { x, y, cw, ch, half: on(half), lines: new Path2D(), below: new Path2D(), dots: [], base: new Path2D(), segs: [], pts: [] };
  // where the zone's LEDs take their colours in it (NaN: not one of the zone's), and which of them a zone above covers: those
  // show that one, so they are faint here, unless all of them are (the X-Fader's lower zone)
  const S0 = spaceOf(z), above = project.zones.slice(project.zones.indexOf(z) + 1), mine = new Map(), under = new Map();
  let shows = 0;
  for (const f of list) {
    const at = new Float32Array(2 * f._n).fill(NaN), hid = new Uint8Array(f._n), over = above.map(q => [q, placesIn(q, f)]);
    let any = false;
    eachIn(z, f, (a, b, i) => { at[2 * i] = a - z.x; at[2 * i + 1] = b - z.y; any = true; if (over.some(([q, P]) => ledIn(q, P, i))) hid[i] = 1; else shows++; });
    if (any) { mine.set(f, at); under.set(f, hid); }
  }
  if (!shows) under.clear();
  let long = 0, deep = 0;   // how much line there is in each picture
  const near = list.map((f, k) => { const v = V[k]; let z = 0; for (let i = 2; i < v.length; i += 3) z += v[i]; return z / f._n; });
  for (const k of list.map((_, k) => k).sort((a, b) => near[a] - near[b])) {
    const f = list[k], v = V[k], n = f._n, S = mine.get(f), hid = under.get(f), sx = i => (S ? x + S[2 * i] * s : NaN), sy = i => (S ? y + S[2 * i + 1] * s : NaN);
    if (n === 1 || f.each || f.type === 'matrix') {   // points: a small square each
      const by = Math.max(1, Math.ceil(total / 4000)), z = n === 1 ? 2.5 : clamp(apart(v) * 0.5, 1, 2.5);
      for (let i = 0; i < n; i += by) { const own = !!S && S[2 * i] > -Infinity && !(hid && hid[i]); if (own) P.dots.push(sx(i), sy(i), n === 1 ? 2 : 1); P.pts.push({ f, own, i, x: v[3 * i], y: v[3 * i + 1], z: v[3 * i + 2], size: z }); }
      continue;
    }
    // a strip: a line through enough of its LEDs, and those at its corners, broken where the mapping jumps (over its
    // seam)
    const m = Math.min(n - 1, Math.max(least, Math.round(n * 600 / total))), at = [...new Set([...Array.from({ length: m + 1 }, (_, j) => Math.round(j * (n - 1) / m)), ...corners3(f)])].sort((a, b) => a - b);
    if (closed3(f) && n > 2) at.push(0);
    const d = at.slice(1).map((i, j) => Math.hypot(sx(i) - sx(at[j]), sy(i) - sy(at[j]))), own = d.filter(v => v >= 0).sort((a, b) => a - b), far = Math.max(4, 6 * (own[own.length >> 1] || 0));
    if (own.length && own[own.length - 1] < 0.05) { const i = at.find(i => sx(i) > -Infinity); P.dots.push(sx(i), sy(i), 1.5); }   // all of it on one point of the picture
    for (let j = 0; j < d.length; j++) {
      const a = at[j], b = at[j + 1], i = Math.min(a, b) + (Math.abs(b - a) >> 1), low = hid && hid[i], L = low ? P.below : P.lines;
      if (d[j] < far) { L.moveTo(sx(a), sy(a)); L.lineTo(sx(b), sy(b)); if (!low) long += d[j]; }
      else if (Math.abs(sx(a) - sx(b)) > cw / 2 && (S0.map === 'cylinder' || S0.map === 'sphere')) {   // over the seam: to the edge, and on from the other
        const [l, r] = sx(a) < sx(b) ? [a, b] : [b, a];
        L.moveTo(x, sy(l)); L.lineTo(sx(l), sy(l)); L.moveTo(sx(r), sy(r)); L.lineTo(x + cw, sy(r));
      }
      P.base.moveTo(v[3 * a], v[3 * a + 1]); P.base.lineTo(v[3 * b], v[3 * b + 1]); deep += Math.hypot(v[3 * a] - v[3 * b], v[3 * a + 1] - v[3 * b + 1]);
      if (S && S[2 * i] > -Infinity && !low) P.segs.push({ f, i, ax: v[3 * a], ay: v[3 * a + 1], bx: v[3 * b], by: v[3 * b + 1], z: (v[3 * a + 2] + v[3 * b + 2]) / 2 });
    }
  }
  // finer the more of them there are, down to one of the screen's points: a rig of many strips stays lines, not a white patch
  P.thin = clamp(0.08 * cw * ch / (long || 1), px, 1); P.light = clamp(0.15 * (half - 2 * pad) * (hh - top - pad) / (deep || 1), Math.max(px, 0.9), 1.25);
  return P;
}
function drawMapPreview() {
  const z = selZone();
  if (!mapPrev || !mapPrev.cv.isConnected || !z) { mapPrev = null; return; }
  freshLayout();
  stageLook();
  const s = sharp(mapPrev.cv);
  if (!s) return;
  const { c, w, h: hh, px } = s, C = ui.cam3 || {}, key = [w, hh, px, geomVersion, mapVersion, project.id, z.id, ...project.zones.map(q => [q.id, q.x, q.y, q.w, q.h]), C.yaw, C.pitch].join('|'), pic = mapPrev.pic;
  if (mapPrev.key !== key) {
    const P = mapPrev.plan = mapPlan(z, w, hh, px), a = Math.max(1, Math.round(P.cw / px)), b = Math.max(1, Math.round(P.ch / px));
    mapPrev.key = key;
    if (pic.width !== a || pic.height !== b) { pic.width = a; pic.height = b; }
  }
  const t0 = performance.now(), P = mapPrev.plan, hair = (path, a) => { c.strokeStyle = withAlpha(SC.canvasSel, a); c.lineWidth = px; c.stroke(path); };
  c.fillStyle = SC.canvas; c.fillRect(0, 0, w, hh);
  // the zone's own picture, whatever lies over it on the canvas (read back without waiting for the GPU)
  if (mixer.ok && !mixer.lost() && z.layers.some(L => L.on && L.src) && mixer.thumb(z, pic)) { c.globalAlpha = 0.5; c.drawImage(pic, P.x, P.y, P.cw, P.ch); c.globalAlpha = 1; }
  const frame = new Path2D(); frame.rect(P.x + px / 2, P.y + px / 2, P.cw - px, P.ch - px); hair(frame, 0.45);
  hair(P.below, 0.3);
  c.strokeStyle = c.fillStyle = SC.canvasSel; c.lineWidth = P.thin; c.stroke(P.lines);
  for (let i = 0; i < P.dots.length; i += 3) { const q = P.dots[i + 2]; c.fillRect(P.dots[i] - q / 2, P.dots[i + 1] - q / 2, q, q); }
  c.fillStyle = SC.line2; c.fillRect(P.half, 0, px, hh);
  // the rig: its strips faint, then the light over them: each colour at its fullest, as see-through as it is dim, so a
  // light going down sinks into the faint strip (in its own dark colour it would be darker than a strip that is off, and
  // a slow fade would end in a flash)
  const light = (D, i, k) => {
    const r = D[3 * i] & 248, g = D[3 * i + 1] & 248, b = D[3 * i + 2] & 248, m = Math.max(r, g, b), full = v => Math.round(v * 255 / m);
    return m ? `rgba(${full(r)},${full(g)},${full(b)},${(k * m / 255).toFixed(3)})` : '';
  };
  hair(P.base, 0.28);
  c.lineWidth = P.light;
  let col = '', ex = NaN, ey = NaN;
  const end = () => { if (col) c.stroke(); col = ''; };
  for (const g of P.segs) {
    const D = g.f._disp, now = D ? light(D, g.i, Math.round(6 + 4 * g.z) / 10) : '';
    if (!now) { end(); continue; }
    if (now !== col) { end(); col = now; c.strokeStyle = now; c.beginPath(); ex = NaN; }
    if (g.ax !== ex || g.ay !== ey) c.moveTo(g.ax, g.ay);
    c.lineTo(g.bx, g.by); ex = g.bx; ey = g.by;
  }
  end();
  const spot = p => c.fillRect(p.x - p.size / 2, p.y - p.size / 2, p.size, p.size);
  c.fillStyle = withAlpha(SC.canvasSel, 0.22); P.pts.forEach(spot);
  for (const p of P.pts) { const D = p.f._disp, now = D && p.own ? light(D, p.i, Math.round(4.5 + 5.5 * p.z) / 10) : ''; if (now) { c.fillStyle = now; spot(p); } }
  const t1 = performance.now();
  Object.assign(mapPrev, { at: frameIndex, t: t1, cost: (mapPrev.cost || 0) * 0.7 + (t1 - t0) * 0.3 });
}
// Kept moving while it shows (frameLoop): on the view frames, but never taking more than a small part of the time (12 times
// what it costs between two), 5 a second at most in performance mode
function mapFrame(now) {
  if (frameIndex === mapPrev.at || !viewFrame() || now - (mapPrev.t || 0) < Math.max(ui.perf ? 200 : 0, 12 * (mapPrev.cost || 0))) return;
  if (!mapPrev.cv.isConnected) { mapPrev = null; return; }
  const b = mapPrev.cv.getBoundingClientRect(), p = $('#rightBody').getBoundingClientRect();
  if (b.bottom > p.top && b.top < p.bottom) drawMapPreview();
}
// The mapping of the zone picked. Shown with the 3D on the stage only, once something is placed in space: who works in 2D
// never meets it
const mappingShown = () => shows3() && !!selZone() && (mapped(selZone()) || project.fixtures.some(has3));
function mappingSection() {
  const z = selZone(), S = spaceOf(z), m = spaceMapOf(S.map);
  const draw = () => { renderRight(); update3dUI(); }, view = () => { const C = cam3(); return { yaw: r3(C.yaw), pitch: r3(C.pitch) }; };
  const pic1 = x => svgEl(`<svg viewBox="0 0 30 30" aria-hidden="true">${MAP_ICONS[x.id]}</svg>`);
  const list = selectEl(SPACE_MAPS.map(x => [x.id, x.name]), m.id, v => { const { axis } = spaceMapOf(v); setSpace(Object.assign({ map: v }, axis && { axis })); draw(); }, { id: 'mapping', aria: 'Mapping onto the rig' });
  SPACE_MAPS.forEach((x, i) => list.options[i].prepend(pic1(x)));   // (seen where the browser draws lists in the app's look)
  const pick = h('span', { class: 'mapsel', 'data-tip': `${m.name}|${m.about}` }, pic1(m), list);
  // this rig with it: the zone's picture, where each LED takes its colour, beside the rig lit by it (pic: the picture read
  // back, never shown itself)
  const pv = h('canvas', { 'aria-label': `${z.name}’s picture, where each LED takes its colour, and the rig lit by it` }), pic = h('canvas', { hidden: true, width: 1, height: 1 });
  mapPrev = { cv: pv, pic };
  requestAnimationFrame(() => { mixer.ok && mixer.forgetGone(); drawMapPreview(); });
  const rows = [h('figure', { class: 'mapprev' }, pv, pic, h('span', { class: 'ml' }, '2D'), h('span', { class: 'mr' }, '3D'))];
  // which way it goes, by the words on the cube in the 3D's corner
  const sides = [['z', 'Front'], ['x', 'Side'], ['y', 'Top']];
  if (m.id === 'flat') {
    const from = seg([...sides, ['view', 'View']], S.axis, v => { setSpace(v === 'view' ? { axis: v, cam: view() } : { axis: v }); draw(); });
    from.lastChild.dataset.tip = 'View|From where the 3D view looks now. Turning it afterwards changes nothing: press View again for a new one.';
    rows.push(row('From', from));
  } else if (m.axes) {
    const axis = seg(sides, S.axis, v => { setSpace({ axis: v }); draw(); });
    axis.dataset.tip = m.id === 'sphere' ? 'Axis|Where its poles are. Top: above and below, as a globe’s.' : 'Axis|Where its ends are. Top: it stands upright. Side or Front: it lies down.';
    rows.push(row('Axis', axis));
  }
  // how it is set: the zone's mapping of the moment, whichever scene brings another meanwhile
  const now3 = { get turn() { return spaceOf(z).turn; }, set turn(v) { if (z.space) z.space.turn = v; }, get scale() { return spaceOf(z).scale; }, set scale(v) { if (z.space) z.space.scale = v; } };
  const knob = (name, key, about, o) => {
    const r = sliderRow(name, now3, key, Object.assign(o, { onInput: () => { redrawStage(); drawMapPreview(); }, onCommit: () => setSpace({}) }));
    $('.lbl', r).dataset.tip = `${name}|${about} The same in every scene with this mapping.`;
    rows.push(r);
  };
  if (m.axes && S.axis !== 'view') knob(...(m.id === 'flat' ? ['Turn', 'turn', 'Turns the rig in front of the picture.'] : ['Seam', 'turn', 'Turns the picture round the rig: where its two edges meet.']), { min: -180, max: 180, step: 1, wrap: true, fmt: v => Math.round(v) + '°' });
  if (m.axes) knob('Scale', 'scale', 'How large the picture is on the rig.', { min: 0.1, max: 4, step: 0.01, fmt: v => v.toFixed(2) + '×' });
  if (m.axes) rows.push(row('', h('button', { class: 'btn', type: 'button', id: 'mapKeep', 'data-tip': 'Keep as 2D layout|Draws the fixtures in 2D where this mapping shows them, and goes on with No mapping: from there you move each one by hand. The drawing you had goes (undo brings it back).', onclick: () => drawAsMapped(z) }, 'Keep as 2D layout')));
  // each scene keeps its own: where to save this one, until the scene playing has it
  const now = z.scenes.find(sc => sc.id === z.scene), keep = (id, name, sc, about) => h('button', { class: 'btn', type: 'button', id, 'data-tip': `Save in ${name}|${about} Each scene keeps which mapping it has, and the fixtures travel from one to the next over its fade. How it is set is the same in all of them.`, onclick: () => saveSpace(z, sc) }, h('span', null, name));
  if (!now || !sameSpace(now.space, z.space)) {
    const to = [now && keep('mapScene', now.name, now, 'The scene playing takes this mapping.'), z.scenes.some(sc => sc !== now && !sameSpace(sc.space, z.space)) && keep('mapAll', 'All scenes', null, `Every scene of ${z.name} takes this mapping.`)].filter(Boolean);
    if (to.length) rows.push(row('Save in', h('div', { class: 'savein' }, to)));
  }
  const el = sec(null, h('h3', null, 'Mapping', h('span', { style: { color: z.tag || 'var(--text2)', letterSpacing: '.06em' } }, '· ' + z.name), h('span', { class: 'fill' }), pick), ...rows);
  if (mappingLocked()) lockPanel(el);
  return el;
}
// Drawn again by itself, the rest of the panel left as it is (a scene stored, updated or gone: where to save it is another matter)
function mappingAgain() { const el = $('#mapping'); if (el) el.closest('.sec').replaceWith(mappingSection()); }

/* ---------- + Add 3D: ready-made shapes ---------- */
// A shape as it would stand: its strips as thin lines, its LEDs on them where there is room to tell them apart
function drawShape(cv2, strips, pixels, ink, pad) {
  const s = sharp(cv2);
  if (!s) return;
  const V = fitIn([...strips.map(q => q.p.flat()), ...(pixels ? strips.map(q => resample3(q.p.flat(), q.closed, Math.min(pixels, 2000), false)) : [])], PIC_M(), pad, pad, s.w - 2 * pad, s.h - 2 * pad);
  const L = V.slice(strips.length), room = L.length && L.length * pixels < 40000 && Math.max(...L.map(apart)) >= 2.4;
  strips.forEach((q, i) => thinLine(s.c, V[i], ink, { closed: q.closed, alpha: room ? 0.45 : 1 }));
  if (room) for (const v of L) squares(s.c, v, ink, 1.5);
}
// Each shape drawn, with its name
function shapeMenu(anchor) {
  const pics = SHAPES3.map(() => h('canvas', { 'aria-hidden': 'true' })), ink = getComputedStyle(document.documentElement).getPropertyValue('--text').trim();
  menu(anchor, [{ grid: SHAPES3.map((S, i) => [S.name, () => shapeDialog(S.id), pics[i]]), shown: () => SHAPES3.forEach((S, i) => drawShape(pics[i], shapeStrips(S.id, S.icon).strips, 0, ink, 5)) }]);
}
const shapeSets = {};   // each shape's numbers as last given, while nouPix runs
function shapeDialog(id) {
  const S = shapeOf(id), set = shapeSets[id] || (shapeSets[id] = Object.assign({}, S.set));
  const pic = h('canvas', { class: 'm3pic', 'aria-label': S.name }), sum = h('p', { class: 'note' });
  const draw = () => {
    const { strips, set: is } = shapeStrips(id, set);
    stageLook(); drawShape(pic, strips, is.px, SC.canvasSel, 16);
    sum.textContent = `${strips.length === 1 ? 'One strip' : fmtN(strips.length) + ' strips'} · ${fmtN(strips.length * is.px)} pixels`;
  };
  const cell = label => ([k, letter, min, max]) => { const size = 'whdt'.includes(k); return numInput(set, k, { prefix: letter, min, max, int: !size, step: size ? 10 : 1, aria: letter ? `${label} ${letter}` : label, onInput: draw }); };
  const rows = S.rows.map(([label, ...cells]) => row(label, ...cells.map(cell(label))));
  openBox(S.name, [pic, rows, sum], [['Cancel'], ['Add', () => addShape(id, set), { main: true, id: 'shapeOk' }]], { cls: 'shape3', enter: true, focus: rows[0].querySelector('input') });
  draw();
}

/* ---------- the Inspector: a place in space ---------- */
const turn3By = { deg: 90 };   // how far X, Y and Z turn the selection, as last typed
// A number with as many of its decimals as three on a line leave room for
const short3 = v => [2, 1, 0].map(d => String(+v.toFixed(d))).find((s, d) => s.length <= 5 || d === 2);
// How long a path is in space, through its points and, closed, back to its first
const long3 = f => { const P = f.closed && !f.each ? f.p3.concat(f.p3.slice(0, 3)) : f.p3; let l = 0; for (let i = 3; i < P.length; i += 3) l += Math.hypot(P[i] - P[i - 3], P[i + 1] - P[i - 2], P[i + 2] - P[i - 1]); return l; };
// Where the selection is in space, how big it is and which way it is turned: in the 3D view all there is to arrange (the
// canvas's Arrange and Geometry only change the drawing there); on the canvas only for fixtures placed in space. One strip by
// its two ends and its length, a drawing by its place and turn, anything else, several or a path, by the box around it
function space3Section(sel) {
  if (!sel.length || !(in3d() || sel.some(f => has3(f) || placed(f)))) return null;
  const kids = [], one = sel.length === 1 ? sel[0] : null, live = () => { markGeom(); syncInspector(); redrawStage(); };
  const o = { onInput: live, onCommit: () => commit({ lists: false }), step: 1 };
  const xyz = (obj, label, extra, letters = ['X', 'Y', 'Z']) => row(label, ...['x', 'y', 'z'].map((k, q) => numInput(obj, k, Object.assign({ prefix: letters[q], aria: `${label} ${letters[q]}`, fmt: short3 }, o, extra))));
  const three = (get, set) => ({ get x() { return get(0); }, set x(v) { set(0, v); }, get y() { return get(1); }, set y(v) { set(1, v); }, get z() { return get(2); }, set z(v) { set(2, v); } });
  if (one && one.type === 'line') {
    const end = k => one[k] || (k === 'a3' ? toWorld(one.x1, one.y1) : toWorld(one.x2, one.y2)), at = k => three(q => r3(end(k)[q]), (q, v) => { make3(one); one[k][q] = v; fitPitch(one, k === 'a3' ? 'end' : 'start'); });
    const S = { get length() { return r3(v3.far(end('a3'), end('b3'))); }, set length(v) { make3(one); setEnds(one, one.a3, onTheWay(one.a3, one.b3, v)); fitPitch(one); } };
    kids.push(xyz(at('a3'), 'Start'), xyz(at('b3'), 'End'), row('Length', numInput(S, 'length', { ...o, min: 0.1, aria: 'Length in space' })));
  } else if (one && !one.p3) {
    // its position (x, y, z) or its rotation (rx, ry, rz) as X, Y, Z; lying flat it reads where it is drawn, unturned
    const T = keys => three(q => r3(one.t3 ? one.t3[keys[q]] : keys[q] === 'x' || keys[q] === 'y' ? toWorld(...center2(one))[q] : 0), (q, v) => { make3(one); one.t3[keys[q]] = v; });
    kids.push(xyz(T(['x', 'y', 'z']), 'Position'));
    if (one.type !== 'dot') kids.push(xyz(T(['rx', 'ry', 'rz']), 'Rotation °', { min: -180, max: 180 }));   // (a dot turned is the same dot)
  } else {
    // the box around it: where its middle is, and how wide, high and deep (from its middle, its height from its floor). Each
    // number typed starts from how it was before
    const list = one ? sel : sel.filter(f => !f.locked), Z = [0, 0, 0], box = () => bounds3(sel) || { lo: Z, hi: Z, c: Z, size: Z };
    let was = null;
    const from = () => was || (was = { B: box(), of: list.map(keep3) }), done = { onInput: () => { markGeom(); rebuildGeometry(); syncInspector(); redrawStage(); }, onCommit: () => { was = null; commit({ lists: false }); } };
    if (!sel.every(f => f._p3)) rebuildGeometry();
    kids.push(xyz(three(q => r3(box().c[q]), (q, v) => { const W = from(), d = Z.slice(); d[q] = v - W.B.c[q]; list.forEach((f, i) => { back3(f, W.of[i]); move3(f, d); }); }), 'Position', done));
    if (sel.every(f => f.type === 'line' || f.type === 'dot' || f.p3)) {
      const size = xyz(three(q => r3(box().size[q]), (q, v) => { const W = from(), s = W.B.size[q]; if (s > 1e-6) list.forEach((f, i) => { back3(f, W.of[i]); scale3(f, q, v / s, q === 1 ? W.B.lo[1] : W.B.c[q]); }); }), 'Size', { ...done, min: 0.1 }, ['W', 'H', 'D']);
      size.querySelectorAll('input').forEach((el, q) => { if (!(box().size[q] > 1e-6)) el.disabled = true; });   // flat that way: nothing to stretch
      kids.push(size);
    }
  }
  const b = (t, fn, title) => h('button', { class: 'btn sm', type: 'button', title, onclick: fn }, t), flat = sel.some(has3) ? b('Flat', layFlatSel, 'Lay flat again, as drawn on the canvas') : null;
  const about = { X: 'X', Y: 'Y (upright)', Z: 'Z' }, by = numInput(turn3By, 'deg', { min: -360, max: 360, step: 1, aria: 'Turn by, in degrees' });
  if (one && one.type === 'dot') { if (flat) kids.push(row('', h('div', { class: 'turn3' }, flat))); }
  else kids.push(row('Turn °', h('div', { class: 'turn3' }, by, ...Object.keys(about).map(a => b(a, () => turn3Sel(a.toLowerCase(), numOr(turn3By.deg, 90)), `Turn by this much about ${about[a]}, through the middle of the selection`)), flat)));
  return sec('In space', ...kids);
}
