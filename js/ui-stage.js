// nouPix · js/ui-stage.js
// The stage: view and zoom, drawing fixtures, wiring, zones and the selection frame, hit testing, dragging
// handles, the drawing tools and the pointer, the pixel finder and the guide image.

/* ---------- pixel finder ---------- */
// Pixel finder: a pixel picked on the stage, with its address (in the place of the last one, as ← → step through them)
let pixelSaid = null;
function pickPixel(f, i) {
  ui.pickPx = { fid: f.id, i };
  const a = pixelAddrText(f, i);
  if (pixelSaid) pixelSaid.remove();
  pixelSaid = toast(`${f.name} · pixel ${i + 1} of ${f._n}` + (a ? ` · ${a}` : ' · not patched'));
  pixelShown(); if (ui.rightTab === 'inspector') renderRight();
}
// The pixels marked on the stage: the one picked (while its fixture is selected, or the Pixel finder is on) and the one
// pointed at in the list, or side by side in the other view (on: the canvas it is pointed at on), so one sees which it is there
function pixelMarks() {
  const p = ui.pickPx, f = p && fxById(p.fid), hp = ui.hoverPx, out = [];
  if (hp && (hp.list || (sideBySide() && hp.on !== pane)) && hp.i < hp.f._n && fxById(hp.f.id)) out.push({ f: fxById(hp.f.id), i: hp.i });
  if (f && p.i < f._n && (ui.outputMode === 'pixel' || ui.sel.has(f.id))) out.push({ f, i: p.i, pick: true });
  return out;
}
function drawPixelMark(sx, sy, pick) {
  // white with a black edge, so it shows over lights of any colour
  ctx.save(); ctx.beginPath(); ctx.arc(sx, sy, pick ? 11 : 9, 0, Math.PI * 2);
  ctx.strokeStyle = SC.canvas; ctx.lineWidth = pick ? 6 : 3; ctx.stroke();
  ctx.strokeStyle = SC.canvasSel; ctx.lineWidth = pick ? 2.5 : 1; ctx.stroke(); ctx.restore();
}
// A click on a fixture whose pixels the list shows picks the pixel under it
function clickPixel(hp) { if (hp && pxShown(hp.f) && ui.sel.size === 1 && ui.sel.has(hp.f.id)) showPixel(hp.f, hp.i); }

/* ---------- stage view ---------- */
const stageEl = $('#stage');
// One canvas shows the 2D or the 3D; side by side the 2D keeps it and the 3D has the other. What is drawn on, and what the
// pointer works in, is the one in use (usePane): its canvas (cv), its context (ctx) and its size (VW × VH). Each keeps the
// picture of its LEDs and of their glow (dotPic, dotGlow, below)
const PANES = [$('#view'), $('#view3')].map(c => ({ cv: c, ctx: c.getContext('2d'), w: 0, h: 0, kept: null,
  pic: { cv: null, img: null, buf: null, still: null, key: '', map: null }, glow: { cv: null, half: null, img: null, sum: null, to: null, by: null } }));
let pane, cv, ctx, VW = 0, VH = 0, DPR = 1, dotPic, dotGlow;
function usePane(p) { pane = p; ({ cv, ctx, w: VW, h: VH, pic: dotPic, glow: dotGlow } = p); }
usePane(PANES[0]);
function inPane(p, fn) { const was = pane; usePane(p); try { return fn(); } finally { usePane(was); } }
// What the stage shows (ui.view3): the 2D (false), the 3D (true) or both, side by side ('both')
const sideBySide = () => ui.view3 === 'both', shows2 = () => ui.view3 !== true, shows3 = () => !!ui.view3;
const panesShown = () => (sideBySide() ? PANES : [PANES[0]]), pane3 = () => PANES[sideBySide() ? 1 : 0];   // (pane3: the 3D's)
let drag = null;          // active pointer interaction
let draft = null;         // shape being created
let pathDraft = null;     // a path being drawn: its points, and with the pen tool their curve handles (ctl)
let marquee = null;
let spaceHeld = false;
let guideImg = null;
const toS = (x, y) => [x * ui.view.zoom + ui.view.x, y * ui.view.zoom + ui.view.y];
const toC = (sx, sy) => [(sx - ui.view.x) / ui.view.zoom, (sy - ui.view.y) / ui.view.zoom];
function snapV(v, e) { const g = project.settings.grid; return ui.snap && !(e && e.altKey) && g > 0 ? Math.round(v / g) * g : v; }
function resizeView() {
  DPR = ui.perf ? Math.min(1, window.devicePixelRatio || 1) : window.devicePixelRatio || 1;   // performance mode: no finer than the screen's points
  const P = PANES[0], w = P.w, hh = P.h, all = shows3() && whole2();
  for (const p of panesShown()) inPane(p, sizePane);
  usePane(pane);
  // the first time; and with the 3D, which takes its room, all of the canvas stays in view if it was
  if (ui.fitted ? all && (P.w !== w || P.h !== hh) : P.w > 50) { fitView(); ui.fitted = true; }
}
function sizePane() {
  const r = cv.parentNode.getBoundingClientRect();
  VW = pane.w = Math.max(1, r.width); VH = pane.h = Math.max(1, r.height);
  let w = Math.round(VW * DPR), hh = Math.round(VH * DPR);
  // While a panel is dragged the canvas keeps its size, as large as the stage has been (the part past the stage is
  // cut off): a new size every step of the drag means a new canvas each time, which stalls the output
  if (stageHeld) { w = Math.max(w, cv.width); hh = Math.max(hh, cv.height); }
  sizeCanvas(w, hh);
  if (stageHeld) { cv.style.width = w / DPR + 'px'; cv.style.height = hh / DPR + 'px'; }
}
// A new size clears the canvas, and the next drawing may be a few frames away (it waits for the output's time): the last
// picture is put back meanwhile, where it was, so the stage doesn't flash empty while a panel is resized
function sizeCanvas(w, hh) {
  if (cv.width === w && cv.height === hh) return;
  const old = cv.width > 1 && cv.height > 1 && SC ? stageCopy() : null;
  cv.width = w; cv.height = hh;
  if (old) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = SC.out; ctx.fillRect(0, 0, w, hh); ctx.drawImage(old, 0, 0); }
}
// Holding the canvas's size while a panel is dragged: from the start it is as tall as the window, so the drag
// needn't make it bigger; when the drag ends it takes the stage's size again
let stageHeld = false;
function holdStage(on, across) {
  if (on === stageHeld) return;
  stageHeld = on;
  for (const p of panesShown()) inPane(p, () => {
    if (!on) { cv.style.width = cv.style.height = ''; return; }
    // as tall as the window while the bottom panel's edge is dragged; as wide as it while the scenes' column's is
    const w = Math.max(cv.width, Math.round((across ? innerWidth : VW) * DPR)), hh = Math.max(cv.height, Math.round((across ? VH : innerHeight) * DPR));
    sizeCanvas(w, hh);
    cv.style.width = w / DPR + 'px'; cv.style.height = hh / DPR + 'px';
  });
  if (!on) resizeView();
  redrawStage();
}
// A canvas's picture, copied before a resize clears it (kept for the next time)
function stageCopy() {
  const c = pane.kept || (pane.kept = document.createElement('canvas'));
  if (c.width !== cv.width || c.height !== cv.height) { c.width = cv.width; c.height = cv.height; }
  const k = c.getContext('2d');
  k.clearRect(0, 0, cv.width, cv.height); k.drawImage(cv, 0, 0);
  return c;
}
// All of the canvas in view: how near and where that is, in the room the 2D has
function fitOf2() {
  const W = project.settings.compW, H = project.settings.compH, { w, h: hh } = PANES[0], zoom = clamp(Math.min((w - 90) / W, (hh - 50) / H), 0.05, 40);
  return { zoom, x: (w - W * zoom) / 2 + 22, y: (hh - H * zoom) / 2 };
}
function fitView() { Object.assign(ui.view, fitOf2()); }
const whole2 = () => { const V = ui.view, S = project.settings, P = PANES[0]; return V.x > -1 && V.y > -1 && V.x + S.compW * V.zoom < P.w + 1 && V.y + S.compH * V.zoom < P.h + 1; };   // (whether it is)
const fitAll = () => { if (shows2()) fitView(); if (shows3()) fit3d(); redrawStage(); };
// When the 2D gets another width (fn): all of the canvas stays in view if it was, else what was in its middle stays there
function keepView2(fn) {
  resizeView();
  const was = PANES[0].w, all = whole2();
  fn(); resizeView();
  if (all) fitView(); else ui.view.x += (PANES[0].w - was) / 2;
  redrawStage();
}
// The line between the two views, dragged to give one more room; a double-click: half each
const setSplit = v => { ui.split = clamp(numOr(v, 0.5), 0.15, 0.85); stageEl.style.setProperty('--split', ui.split); };
function initPaneGrip() {
  const grip = $('#paneGrip');
  grip.addEventListener('pointerdown', e => {
    if (e.button !== 0) return;
    e.preventDefault(); grip.setPointerCapture(e.pointerId); grip.classList.add('on');
    const r = stageEl.getBoundingClientRect();
    let x = e.clientX, raf = 0;
    const apply = () => { raf = 0; keepView2(() => setSplit((x - r.left) / r.width)); };
    holdStage(true, true);
    followPointer(grip, ev => { x = ev.clientX; if (!raf) raf = requestAnimationFrame(apply); }, () => { if (raf) { cancelAnimationFrame(raf); apply(); } grip.classList.remove('on'); holdStage(false); savePrefs(); });
  });
  grip.addEventListener('dblclick', () => { keepView2(() => setSplit(0.5)); savePrefs(); });
}
function zoomAt(sx, sy, factor) {
  const z0 = ui.view.zoom, z1 = clamp(z0 * factor, 0.05, 40);
  ui.view.x = sx - (sx - ui.view.x) * z1 / z0;
  ui.view.y = sy - (sy - ui.view.y) * z1 / z0;
  ui.view.zoom = z1;
}

/* ---------- where the 2D shows each fixture ---------- */
// Where it is drawn, or, in a zone with a mapping, where that puts its LEDs in the zone's picture (f._at, space.js). With the Zone
// tool always where it is drawn, as that says which zone it is in
const placed = f => !!f._at && f._at !== f._pts && ui.tool !== 'zone', placeOf2 = f => (placed(f) ? f._at : f._pts);
const shownAt = f => (f._fly && f._fly.length === f._pts.length ? f._fly : placeOf2(f));   // (or on its way there)
// The zone on top at a place of the canvas; the one whose mapping places a fixture, and the one that would place what is drawn somewhere
const zoneOn = (x, y) => [...project.zones].reverse().find(z => x >= z.x && y >= z.y && x < z.x + z.w && y < z.y + z.h);
// (just outside: of one that Flat shows, whose rig reaches its edges, within 10 pixels on screen)
const zoneBy = (x, y) => { const t = 10 / ui.view.zoom; return [...project.zones].reverse().find(z => eyeOf(z) && x >= z.x - t && y >= z.y - t && x < z.x + z.w + t && y < z.y + z.h + t) || null; };
const placedBy = f => [...project.zones].reverse().find(z => mapped(z) && placesIn(z, f).some(v => v > -Infinity));
const heldAt = (x, y) => { const z = zoneOn(x, y); return z && mapped(z) ? z : null; };
// The hand works on them there as anywhere on the canvas where Flat shows them, seen straight from a side: what it does is done in
// space, through the eye that sees them (eyeOf, space.js; eyeOn: a fixture's, null where it is drawn). Where a mapping bends the
// picture (round them, or by pulling each straight) nothing can be moved by hand (byHand): a window says why, and gives the way out
const eyeOn = f => (placed(f) ? eyeOf(placedBy(f)) : null), byHand = f => !placed(f) || !!eyeOn(f);
let placedBox = null;
function placedAsk(z) {
  if (!z || (placedBox && placedBox.el.isConnected)) return;
  const name = spaceMapOf(spaceOf(z).map).name;
  placedBox = openBox('Placed by its mapping', [
    h('p', null, `${z.name} has the ${name} mapping: the 2D shows where each fixture takes its picture, not where it stands. They can’t be moved or drawn by hand there.`),
    h('p', null, 'With Flat, the 2D shows them as they look from the front, and you can. In the 3D you can always move them.')],
  [['Cancel'], ['Use Flat', () => setSpace({ map: 'flat' }, z), 'main']], { cls: 'tell', enter: true });
}
// What the hand does to a fixture (o: as it was): to its drawing or, through an eye (K), to its place in space
const moveBy = (f, o, K, dx, dy) => (K ? put2(f, o, K, (x, y) => [x + dx, y + dy]) : moveFixture(f, o, dx, dy));
const turnBy = (f, o, K, px, py, deg) => (K ? put2(f, o, K, turning(px, py, deg), deg) : rotateFixture(f, o, px, py, deg));
const stretchBy = (f, o, K, ...how) => (K ? stretch2(f, o, K, ...how) : scaleFixture(f, o, ...how));
// Fixtures as they are when a drag begins, each with its eye, and each of them with that as the drag goes on
const asTheyAre = list => new Map(list.map(f => [f.id, { o: snapshotGeom(f), K: eyeOn(f) }]));
const eachOf = (origs, fn) => { for (const [id, { o, K }] of origs) { const f = fxById(id); if (f) fn(f, o, K); } };
// Before something is done to them: all worked out, and those on their way to where they are now shown there
function arrive2() { freshLayout(); flight2 = 0; for (const f of project.fixtures) f._fly = null; }
// While something is dragged, what Flat shows stays as large and where it was (z._held), so it stays under the pointer: held as the
// drag begins; let go, the picture is fitted around them again (whether anything was held)
function holdEyes() { arrive2(); for (const z of project.zones) z._held = eyeOf(z); }
const freeEyes = () => project.zones.filter(z => { const held = z._held; z._held = null; return held; }).length > 0;
// What is worked out from places, kept with them: the box around them, the step most take to the next, and the line through them
const kept2 = new WeakMap();
function keep2(P) { let k = kept2.get(P); if (!k) kept2.set(P, k = {}); return k; }
function boxOf2(P) {
  const k = keep2(P);
  if (!k.box) { const b = k.box = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity }; for (let i = 0; i < P.length; i += 2) { const x = P[i], y = P[i + 1]; if (x < b.x0) b.x0 = x; if (x > b.x1) b.x1 = x; if (y < b.y0) b.y0 = y; if (y > b.y1) b.y1 = y; } }
  return k.box;
}
function stepOf2(P) {
  const k = keep2(P);
  if (k.step == null) { const d = []; for (let i = 2, by = 2 * Math.ceil(P.length / 800); i < P.length; i += by) d.push(Math.hypot(P[i] - P[i - 2], P[i + 1] - P[i - 1])); k.step = d.sort((a, b) => a - b)[d.length >> 1] || 0; }
  return k.step;
}
const jump2 = P => Math.max(4, 6 * stepOf2(P));   // a step this long is no strip: the mapping goes over its seam there
const lineOf2 = f => { const P = shownAt(f), k = keep2(P); return k.line || (k.line = linePath(f, P, P.length / 2, 4, jump2(P))); };
const shownBox = f => (placed(f) ? boxOf2(shownAt(f)) : fixtureBounds(f));
// Points around a placed fixture, for a frame turned by angle: the corners of the box around it, or, turned, all its LEDs
function shownPts(f, angle) {
  const P = shownAt(f), b = boxOf2(P);
  return angle ? Array.from({ length: P.length / 2 }, (_, i) => [P[2 * i], P[2 * i + 1]]) : [[b.x0, b.y0], [b.x1, b.y0], [b.x1, b.y1], [b.x0, b.y1]];
}
// How far a point is from a placed fixture's line, or its nearest LED
function distPlaced(f, x, y, tol) {
  const P = shownAt(f), b = boxOf2(P), far = jump2(P);
  if (x < b.x0 - tol || x > b.x1 + tol || y < b.y0 - tol || y > b.y1 + tol) return Infinity;
  let best = Math.hypot(P[0] - x, P[1] - y);
  const K = f.type === 'matrix' && eyeOn(f);
  if (K) {
    const C = matrixCorners(f).map(p => seenAt(K, placeOf3(f, ...p))), side = C.map(([x0, y0], i) => { const [x1, y1] = C[(i + 1) % 4]; return Math.sign((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)); });
    if (Math.abs(side[0] + side[1] + side[2] + side[3]) === 4) best = Math.min(best, tol * 0.9);   // (weak: lines on top of it win)
  }
  for (let i = 2; i < P.length; i += 2) best = Math.min(best, Math.hypot(P[i] - P[i - 2], P[i + 1] - P[i - 1]) < far ? distSeg(x, y, P[i - 2], P[i - 1], P[i], P[i + 1]) : Math.hypot(P[i] - x, P[i + 1] - y));
  return best;
}
// When a mapping is chosen by hand, undone, or the Zone tool taken or left, and when Flat fits them anew as the rig got larger or
// smaller, each travels from where it was last drawn to where it is now, so one sees which goes where. follow2, at each drawing,
// sees it. Not while something is dragged, nor on a scene's fade, when they travel already, nor when one cuts in (z._cut): they are
// there at once, as its light is
const last2 = { key: '', pid: '', at: new Map() };   // (pid: the project drawn; '' while the 2D isn't)
function follow2() {
  const fit = K => (K ? [K.s, K.x, K.y].map(v => v.toFixed(2)) : ''), key = (ui.tool === 'zone') + project.zones.map(z => z.id + spaceKey(z) + fit(eyeOf(z))).join();
  if (key !== last2.key && last2.pid === project.id && !gliding() && !dragging()) fly2(project.zones.some(z => z._cut) ? new Map() : last2.at);
  for (const z of project.zones) z._cut = false;
  Object.assign(last2, { key, pid: project.id, at: new Map(project.fixtures.map(f => [f.id, f._pts && shownAt(f)])) });
}
let flight2 = 0;   // when the one on its way began; 0: none
function fly2(was) {
  for (const f of project.fixtures) f._fly = null;
  const go = [], t0 = flight2 = performance.now();
  if (!ui.perf) for (const f of project.fixtures) { const a = was.get(f.id), b = f._pts && shownAt(f); if (a && b && a !== b && a.length === b.length) go.push({ f, a, b }); }
  const step = () => {
    if (t0 !== flight2) return;
    const k = go.length ? Math.min(1, (performance.now() - t0) / 400) : 1, e = k * k * (3 - 2 * k);
    for (const { f, a, b } of go) f._fly = k < 1 ? partWay(a, b, e) : null;
    if (k < 1) requestAnimationFrame(step); else flight2 = 0;
    redrawStage();
  };
  step();
}

/* ---------- drawing ---------- */
function outlinePath(f, c) {
  c.beginPath();
  if (f.type === 'line') { c.moveTo(...toS(f.x1, f.y1)); c.lineTo(...toS(f.x2, f.y2)); }
  else if (f.type === 'dot') { const [sx, sy] = toS(f.cx, f.cy); c.arc(sx, sy, Math.max(3, f.size / 2 * ui.view.zoom), 0, Math.PI * 2); }
  else if (f.type === 'circle') {
    const [sx, sy] = toS(f.cx, f.cy), rx = f.r * ui.view.zoom, ry = ryOf(f) * ui.view.zoom, t = rad(ovalRot(f));
    if (f.sweep >= 359.99) c.ellipse(sx, sy, rx, ry, t, 0, Math.PI * 2);
    else { const a0 = rad(f.start - 90), a1 = rad(f.start - 90 + (f.ccw ? -f.sweep : f.sweep)); c.ellipse(sx, sy, rx, ry, t, a0, a1, !!f.ccw); }
  } else if (f.type === 'matrix') {
    matrixCorners(f).forEach((p, i) => (i ? c.lineTo : c.moveTo).call(c, ...toS(p[0], p[1])));
    c.closePath();
  } else if (f.type === 'path') {
    const P = pathPoly(f);
    for (let i = 0; i < P.length; i += 2) (i ? c.lineTo : c.moveTo).call(c, ...toS(P[i], P[i + 1]));
    if (f.closed) c.closePath();
  }
}
// How big a fixture's dots are on screen (a Dot: its size): about a third of the pixel pitch, at least 1.1 px so a sparse fixture far
// away stays visible, but never more than ~half the pitch, so dense pixels zoomed out make a thin line, not a thick band
function dotRadius(f, zoom = ui.view.zoom) {
  const s = (f.type !== 'dot' && placed(f) ? clamp(stepOf2(shownAt(f)), 3, 40) : f._pitch) * zoom;
  if (f.type === 'dot') return Math.max(1.5, s * 0.45);   // a big light: as big as its size, however close
  return clamp(s * 0.36, clamp(s * 0.45, 0.6, 1.1), 10);
}
function drawDots(f, dispOverride) {
  const P = shownAt(f), n = f._n, D = dispOverride || f._disp, z = ui.view.zoom, ox = ui.view.x, oy = ui.view.y;
  const r = dotRadius(f), d = r * 2;
  // Below a pixel and a half across a dot can't look round anyway: squares are drawn, faster
  const small = r < 0.75, xmax = VW + 10, ymax = VH + 10;
  // Each dot shows what it sends, black when off, inside a thin grey ring that keeps the fixture easy to find on the
  // black stage; with the content shown strongly behind them, a dark rim outside that, so they stand out from it.
  // Rings and rims follow the dot's size, so small dots don't drown in them
  const e = clamp(r * 0.3, 0.5, 1.5), rims = [[SC.dotEdge, e]], blur = ctx.shadowBlur;
  ctx.shadowBlur = 0;
  if (ui.showContent && ui.contentOp > 0.4) rims.unshift(['rgba(0,0,0,0.8)', e + Math.min(1.5, r * 0.6)]);
  for (const [col, w] of rims) {
    ctx.fillStyle = col;
    ctx.beginPath();
    for (let i = 0; i < n; i++) {
      const sx = P[2 * i] * z + ox, sy = P[2 * i + 1] * z + oy;
      if (sx < -10 || sy < -10 || sx > xmax || sy > ymax) continue;
      if (small) ctx.rect(sx - r - w, sy - r - w, d + 2 * w, d + 2 * w); else { ctx.moveTo(sx + r + w, sy); ctx.arc(sx, sy, r + w, 0, 6.2832); }
    }
    ctx.fill();
  }
  // Big projects draw tens of thousands of dots: dots of one colour in a row go in one path, filled when it changes
  let key = -2, open = false;
  for (let i = 0, j = 0; i < n; i++, j += 3) {
    const sx = P[2 * i] * z + ox, sy = P[2 * i + 1] * z + oy;
    if (sx < -10 || sy < -10 || sx > xmax || sy > ymax) continue;
    const R = D ? D[j] : 0, G = D ? D[j + 1] : 0, B = D ? D[j + 2] : 0;
    const lit = R + G + B > 6, k = lit ? (R << 16) | (G << 8) | B : -1;
    if (k !== key) { if (open) { ctx.fill(); open = false; } key = k; ctx.fillStyle = lit ? `rgb(${R},${G},${B})` : SC.dot; }
    if (!open) { ctx.beginPath(); open = true; }
    if (small) ctx.rect(sx - r, sy - r, d, d); else { ctx.moveTo(sx + r, sy); ctx.arc(sx, sy, r, 0, 6.2832); }
  }
  if (open) ctx.fill();
  ctx.shadowBlur = blur;
  return r;
}
/* ---------- the LEDs written into one picture ---------- */
// Where each LED is drawn in the colour it sends (the 3D view; the canvas with a mapping from space), a circle filled
// for each costs thousands of fills a frame. Here they are written into one picture, only as large as they reach, and
// drawn at once. Their glow is a second, very small picture (a cell about as wide as an LED's glow) drawn large and
// smooth over the stage, so it costs next to nothing however many there are.
// While they stay where they are (still: the same object as the last time; all of them drawn, so what is lit doesn't change
// which one is seen at a point), which LED each point shows is kept (dotMap): a frame of content only writes its colours.
// (dotPic: { cv, img, buf, still, key, map }, one for each of the stage's canvases)
// list: { sp: each LED's place on screen, n, D: its colours, r: its radius, gap: the space between two }; off: draw the
// ones that are off too
function drawDotPicture(list, { glow = false, off = false, still = null } = {}) {
  const P = dotPic, key = [cv.width, cv.height, DPR, glow].join('|'), again = !!still && P.still === still && P.key === key;
  if (!again) { P.map = null; P.still = still; P.key = key; }
  ctx.save(); ctx.shadowBlur = 0; ctx.setTransform(1, 0, 0, 1, 0, 0);
  // the map from the second time on, so while the view turns none is made for a single frame
  const map = again ? P.map || (P.map = dotMap(list)) : null, box = map ? map.box : dotBox(list);
  if (box) {
    if (glow) drawDotGlow(list, box, again);
    if (map) writeKept(list, map); else writeDots(list, box, off);
    P.cv.getContext('2d').putImageData(P.img, 0, 0, 0, 0, box.w, box.h);
    ctx.drawImage(P.cv, 0, 0, box.w, box.h, box.x, box.y, box.w, box.h);
  }
  ctx.restore();
}
// The part of the stage the LEDs in view reach, in its own points, and how wide a cell of their glow is; null when none is.
// A little past its edges, so the small dots there are whole in it (writeDots)
function dotBox(list) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity, sum = 0, count = 0;
  for (const { sp, n, r } of list) {
    const m = r * DPR + 2, W = cv.width + m, H = cv.height + m;
    for (let i = 0; i < n; i++) {
      const x = sp[2 * i] * DPR, y = sp[2 * i + 1] * DPR;
      if (!(x > -m && y > -m && x < W && y < H)) continue;
      if (x - m < x0) x0 = x - m; if (x + m > x1) x1 = x + m; if (y - m < y0) y0 = y - m; if (y + m > y1) y1 = y + m;
      sum += r; count++;
    }
  }
  if (!count) return null;
  const past = 2 * SMALL_DOT + 4;
  x0 = Math.max(-past, Math.floor(x0)); y0 = Math.max(-past, Math.floor(y0)); x1 = Math.min(cv.width + past, Math.ceil(x1)); y1 = Math.min(cv.height + past, Math.ceil(y1));
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0, cell: clamp(Math.round(sum / count * 2.6 * DPR), 4, 48) };
}
// Each LED in view written into the picture in its colour, or, for the map (ids), as which one of them all it is
function writeDots(list, box, off, ids = false) {
  const P = dotPic, up = v => Math.ceil(v / 128) * 128, w = up(box.w), h = up(box.h);
  // the picture is kept from frame to frame: a new one only when they reach further, or much less far
  if (!P.cv) P.cv = document.createElement('canvas');
  if (!P.img || P.img.width < box.w || P.img.height < box.h || P.img.width * P.img.height > 4 * w * h) {
    P.cv.width = w; P.cv.height = h;
    P.img = new ImageData(w, h); P.buf = new Uint32Array(P.img.data.buffer);
  }
  const buf = P.buf, S = P.img.width, dark = packed(SC.dot);
  buf.fill(0, 0, S * box.h);
  let led = 0;
  for (const { sp, n, D, r } of list) {
    const R = Math.max(0.5, r * DPR), m = R + 2, W = cv.width + m, H = cv.height + m, own = R <= SMALL_DOT ? new Array(16) : null, size = Math.round(R * 4);
    const full = (R - 0.5) * (R - 0.5), edge = (R + 0.5) * (R + 0.5);
    for (let i = 0, j = 0; i < n; i++, j += 3, led++) {
      const lit = D && D[j] + D[j + 1] + D[j + 2] > 6, x = sp[2 * i] * DPR, y = sp[2 * i + 1] * DPR;
      if ((!lit && !off) || !(x > -m && y > -m && x < W && y < H)) continue;
      const rgb = ids ? led : lit ? (D[j + 2] << 16) | (D[j + 1] << 8) | D[j] : dark, solid = 0xff000000 | rgb, cx = x - box.x, cy = y - box.y;
      if (own) {   // small: from its stamp
        const X = cx | 0, Y = cy | 0, q = ((cy - Y) * 4 | 0) * 4 + ((cx - X) * 4 | 0), k0 = Y * S + X, { at, a, whole } = own[q] || (own[q] = dotStamp(size, q, S)), to = at.length;
        for (let p = 0; p < whole; p++) buf[k0 + at[p]] = solid;
        for (let p = whole; p < to; p++) { const k = k0 + at[p]; if (buf[k] >>> 24 < a[p]) buf[k] = (a[p] << 24) | rgb; }
        continue;
      }
      const ax = Math.max(0, Math.floor(cx - R)), bx = Math.min(box.w - 1, Math.ceil(cx + R) - 1), ay = Math.max(0, Math.floor(cy - R)), by = Math.min(box.h - 1, Math.ceil(cy + R) - 1);
      for (let v = ay; v <= by; v++) {
        const dy = v + 0.5 - cy;
        for (let u = ax, k = v * S + ax; u <= bx; u++, k++) {
          const dx = u + 0.5 - cx, d = dx * dx + dy * dy;
          if (d <= full) buf[k] = solid;
          else if (d < edge) {   // the circle's edge, as smooth as a filled one
            const a = Math.round((R + 0.5 - Math.sqrt(d)) * 255);
            if (buf[k] >>> 24 < a) buf[k] = (a << 24) | rgb;
          }
        }
      }
    }
  }
}
// A small dot as the points of the picture it covers, counted from the one its middle is in (row: how many there are in a row),
// the whole ones first, then its edge, and how much of each: there may be thousands of them, all alike. Made once for each size
// and place of its middle within that point, both by quarters of a point
const SMALL_DOT = 12, dotStamps = { row: 0, of: new Map() };
function dotStamp(size, q, row) {
  if (dotStamps.row !== row) { dotStamps.row = row; dotStamps.of.clear(); }
  const key = size * 16 + q, made = dotStamps.of.get(key);
  if (made) return made;
  const R = size / 4, cx = ((q & 3) + 0.5) / 4, cy = ((q >> 2) + 0.5) / 4, whole = [], edge = [];
  for (let y = Math.floor(cy - R - 0.5); y < cy + R + 0.5; y++) for (let x = Math.floor(cx - R - 0.5); x < cx + R + 0.5; x++) {
    // (less than two points across it can't look round: a square)
    const a = R < 1 ? (x >= Math.floor(cx - R) && x < cx + R && y >= Math.floor(cy - R) && y < cy + R ? 255 : 0) : Math.round(clamp(R + 0.5 - Math.hypot(x + 0.5 - cx, y + 0.5 - cy), 0, 1) * 255);
    if (a) (a === 255 ? whole : edge).push([y * row + x, a]);
  }
  const all = whole.concat(edge), t = { at: Int32Array.from(all, e => e[0]), a: Uint8Array.from(all, e => e[1]), whole: whole.length };
  dotStamps.of.set(key, t);
  return t;
}
// Which LED each point of the picture shows, and how much of it
function dotMap(list) {
  const box = dotBox(list);
  if (!box) return { box };
  writeDots(list, box, true, true);
  const { buf, img } = dotPic, all = img.width * box.h;
  let n = 0;
  for (let k = 0; k < all; k++) if (buf[k]) n++;
  const at = new Uint32Array(n), a = new Uint8Array(n), of = new Uint32Array(n);
  for (let k = 0, p = 0; k < all; k++) if (buf[k]) { at[p] = k; a[p] = buf[k] >>> 24; of[p++] = buf[k] & 0xffffff; }
  return { box, at, a, of, col: new Uint32Array(list.reduce((m, s) => m + s.n, 0)) };
}
function writeKept(list, { at, a, of, col }) {
  const buf = dotPic.buf, dark = packed(SC.dot);
  let led = 0;
  for (const { n, D } of list) for (let i = 0, j = 0; i < n; i++, j += 3) col[led++] = D && D[j] + D[j + 1] + D[j + 2] > 6 ? (D[j + 2] << 16) | (D[j + 1] << 8) | D[j] : dark;
  for (let p = 0; p < at.length; p++) buf[at[p]] = (a[p] << 24) | col[of[p]];
}
// Their glow: each LED's light shared over the four cells round it, in a picture a cell to a point, drawn large. Which cells
// (to) and how much of it goes to each (by) stay the same while the LEDs do (kept)
function drawDotGlow(list, box, kept) {
  const G = dotGlow, cell = box.cell, w = Math.ceil(box.w / cell) + 4, h = Math.ceil(box.h / cell) + 4, X = box.x - 2 * cell, Y = box.y - 2 * cell, row = 3 * w;
  if (!G.cv) G.cv = document.createElement('canvas');
  if (!G.img || G.img.width !== w || G.img.height !== h) { G.cv.width = w; G.cv.height = h; G.img = new ImageData(w, h); G.sum = new Float32Array(3 * w * h); }
  if (!kept) {
    const total = list.reduce((m, s) => m + s.n, 0);
    if (!G.to || G.to.length !== total) { G.to = new Int32Array(total); G.by = new Float32Array(4 * total); }
    let led = 0;
    for (const { sp, n, gap } of list) {
      const gain = 0.34 * Math.min(1, gap * DPR / cell);   // LEDs closer together than a cell share it
      for (let i = 0; i < n; i++, led++) {
        const u = (sp[2 * i] * DPR - X) / cell - 0.5, v = (sp[2 * i + 1] * DPR - Y) / cell - 0.5, cx = Math.floor(u), cy = Math.floor(v), fx = u - cx, fy = v - cy, b = 4 * led;
        G.to[led] = cx >= 0 && cy >= 0 && cx < w - 1 && cy < h - 1 ? 3 * (cy * w + cx) : -1;
        G.by[b] = gain * (1 - fx) * (1 - fy); G.by[b + 1] = gain * fx * (1 - fy); G.by[b + 2] = gain * (1 - fx) * fy; G.by[b + 3] = gain * fx * fy;
      }
    }
  }
  const { to, by, sum } = G, px = G.img.data;
  sum.fill(0);
  let led = 0;
  for (const { n, D } of list) {
    if (!D) { led += n; continue; }
    for (let i = 0, j = 0; i < n; i++, j += 3, led++) {
      const r = D[j], g = D[j + 1], b = D[j + 2], o = to[led], q = o + row;
      if (o < 0 || r + g + b <= 6) continue;
      const k = by[4 * led], l = by[4 * led + 1], m = by[4 * led + 2], e = by[4 * led + 3];
      sum[o] += r * k; sum[o + 1] += g * k; sum[o + 2] += b * k; sum[o + 3] += r * l; sum[o + 4] += g * l; sum[o + 5] += b * l;
      sum[q] += r * m; sum[q + 1] += g * m; sum[q + 2] += b * m; sum[q + 3] += r * e; sum[q + 4] += g * e; sum[q + 5] += b * e;
    }
  }
  // each cell's colour at its fullest, as see-through as it is dim: laid over black it is the light itself
  for (let k = 0, o = 0; k < sum.length; k += 3, o += 4) {
    const m = Math.max(sum[k], sum[k + 1], sum[k + 2]), q = m ? 255 / m : 0;
    px[o] = sum[k] * q; px[o + 1] = sum[k + 1] * q; px[o + 2] = sum[k + 2] * q; px[o + 3] = m;
  }
  G.cv.getContext('2d').putImageData(G.img, 0, 0);
  const W = w * cell, H = h * cell;
  if (DPR < 2) { ctx.imageSmoothingEnabled = true; ctx.drawImage(G.cv, X, Y, W, H); return; }
  // on a sharp screen smooth at half its points, then twice as large: half the work, and nobody can tell
  const c = G.half || (G.half = document.createElement('canvas')), a = Math.ceil(W / 2), b = Math.ceil(H / 2);
  if (c.width < a || c.height < b || c.width * c.height > 4 * a * b) { c.width = Math.ceil(a / 64) * 64; c.height = Math.ceil(b / 64) * 64; }
  const x = c.getContext('2d');
  x.globalCompositeOperation = 'copy'; x.imageSmoothingEnabled = true; x.drawImage(G.cv, 0, 0, W / 2, H / 2);
  ctx.imageSmoothingEnabled = false; ctx.drawImage(c, 0, 0, a, b, X, Y, 2 * a, 2 * b); ctx.imageSmoothingEnabled = true;
}
// A colour of the look as the picture holds it (blue, green, red)
function packed(col) {
  if (packed.of !== col) {
    ctx.save(); ctx.fillStyle = col; const m = /^#([0-9a-f]{6})$/i.exec(ctx.fillStyle); ctx.restore();   // read back as #rrggbb, whatever way the look writes it
    const v = m ? parseInt(m[1], 16) : 0x1a1a1a;
    packed.of = col; packed.v = ((v & 255) << 16) | (v & 0xff00) | (v >> 16);
  }
  return packed.v;
}
/* ---------- the pixels as a mask over the content ---------- */
// Drawing every pixel as its own circle in its own colour (drawDots) costs a separate fill per colour: thousands for
// moving content, and the browser draws them all on one thread, which also delays the output. Here the pixels'
// circles are drawn once into a mask, again only when the view, the layout or a dimmer changes; each frame the
// content is drawn through that mask, which costs the same however many pixels there are. A fixture's circles are as
// opaque as its level (its dimmer × its group's), the master and blackout dim the whole layer, a disabled fixture is
// left out. What the stage doesn't show (gamma and curves, trims, the white channel) is checked on the real LEDs.
const MASK_MIN_DOTS = 800;   // fewer pixels on screen than this: each drawn as its own dot, which is exact and cheap then
const MASK_SETTLE = 200;   // ms the view stays still before its layers are drawn again at the new zoom
const LIVE_SETTLE = 400;   // ms the fixtures stay still before the ones that moved go into the layers
const dotLayers = { base: null, mask: null, tmp: null, liveMask: null, baseKey: '', levels: '', view: null, seen: '', movedAt: 0, timer: 0,
  live: new Set(), baked: new Map(), version: -1, geomAt: 0, liveTimer: 0 };
// Fixtures being moved, turned or resized are left out of the layers and drawn over them each time (live), so a step
// of a drag costs what moves, not every pixel on the stage: drawing all of them for each step stalled the output.
// They go back into the layers once nothing has moved for a while. `baked`: what the layers hold, each fixture's
// positions as drawn. When most of the pixels move there is nothing to gain, and the layers are drawn again.
// Returns whether the layers no longer show the fixtures as they are.
function liveDots(now) {
  const D = dotLayers, same = (b, f) => { const P = shownAt(f); return b && b.pitch === f._pitch && (b.P === P || (b.P.length === P.length && b.P.every((v, i) => v === P[i]))); };
  const version = mapVersion + (ui.tool === 'zone' ? 0.5 : 0);   // (it goes up with each new layout, and each new mapping)
  if (D.version !== version) {
    D.version = version; D.geomAt = now;
    const live = new Set();
    let total = 0, moving = 0, kept = 0;
    for (const f of project.fixtures) {
      total += f._n;
      if (!D.live.has(f.id) && same(D.baked.get(f.id), f)) kept++;
      else { live.add(f.id); moving += f._n; }
    }
    if (moving > total / 2) { D.live = new Set(); return true; }
    D.live = live;
    if (kept !== D.baked.size) return true;   // one of theirs moved or is gone
  }
  if (!D.live.size) return false;
  if (!drag && now - D.geomAt >= LIVE_SETTLE) { D.live = new Set(); return true; }
  clearTimeout(D.liveTimer);
  D.liveTimer = setTimeout(redrawStage, LIVE_SETTLE + 20);
  return false;
}
function layerCanvas(name) {
  let c = dotLayers[name];
  if (!c) c = dotLayers[name] = document.createElement('canvas');
  if (c.width !== cv.width || c.height !== cv.height) { c.width = cv.width; c.height = cv.height; if (name !== 'liveMask') dotLayers.baseKey = ''; }   // (that one is drawn each time)
  return c;
}
// Draws the pixels masked when that's the way, and says whether it did
function dotsMasked() {
  if (!mixer.ok || ui.outputMode !== 'content') return false;
  const z = ui.view.zoom, ox = ui.view.x, oy = ui.view.y, xmax = VW + 10, ymax = VH + 10;
  let seen = 0;
  for (const f of project.fixtures) {
    const P = shownAt(f);
    for (let i = 0; i < f._n && seen < MASK_MIN_DOTS; i++) {
      const sx = P[2 * i] * z + ox, sy = P[2 * i + 1] * z + oy;
      if (sx >= -10 && sy >= -10 && sx <= xmax && sy <= ymax) seen++;
    }
    if (seen >= MASK_MIN_DOTS) break;
  }
  if (seen < MASK_MIN_DOTS) return false;
  // each LED in the colour it sends, all in one picture (off: the ones that are off too)
  const lit = off => drawDotPicture(project.fixtures.map(f => {
    const P = shownAt(f), n = f._n, sp = f._sp && f._sp.length === 2 * n ? f._sp : (f._sp = new Float32Array(2 * n));
    for (let i = 0; i < 2 * n; i += 2) { sp[i] = P[i] * z + ox; sp[i + 1] = P[i + 1] * z + oy; }
    return { sp, n, D: f._disp, r: dotRadius(f) };
  }), { off });
  // on their way to where a mapping puts them, or moved all at once by what is dragged in 3D: without their rings, which would
  // have to be drawn again each time
  if (flight2 || gliding() || (zoneMaps.size && moving3())) { lit(true); return true; }
  const base = layerCanvas('base'), mask = layerCanvas('mask'), tmp = layerCanvas('tmp'), now = performance.now();
  const levels = new Map(project.groups.map(g => [g.id, groupLevel(g)]));
  const lv = f => (f.enabled ? clamp(numOr(f.dimmer, 1), 0, 1) * (f.group != null ? levels.get(f.group) ?? 1 : 1) : 0);
  const rimmed = ui.showContent && ui.contentOp > 0.4;
  const baseKey = [cv.width, cv.height, DPR, ui.theme, rimmed].join('|'), lvKey = project.fixtures.map(lv).join();
  // While the view moves (zoom, pan), the layers drawn for where it was are scaled to where it is, and drawn again
  // once it stays still: drawing them is the slow part, drawing them scaled is as cheap as one picture
  const view = `${z}|${ox}|${oy}`;
  if (view !== dotLayers.seen) { dotLayers.seen = view; dotLayers.movedAt = now; }
  const v0 = dotLayers.view, moving = now - dotLayers.movedAt < MASK_SETTLE;
  const stale = liveDots(now) || baseKey !== dotLayers.baseKey || !v0;
  if (stale || (!moving && (v0.z !== z || v0.ox !== ox || v0.oy !== oy))) {
    dotLayers.baseKey = baseKey; dotLayers.levels = ''; dotLayers.view = { z, ox, oy };
    const still = project.fixtures.filter(f => !dotLayers.live.has(f.id));
    dotLayers.baked = new Map(still.map(f => [f.id, { P: shownAt(f), pitch: f._pitch }]));
    drawDotLayer(base, still, false, z, ox, oy, lv, rimmed);
  } else if (moving && (v0.z !== z || v0.ox !== ox || v0.oy !== oy)) {
    clearTimeout(dotLayers.timer);
    dotLayers.timer = setTimeout(redrawStage, MASK_SETTLE + 20);
  }
  // the layers as drawn for `at`, placed for the view now (device pixels)
  const at = dotLayers.view, live = dotLayers.live.size ? project.fixtures.filter(f => dotLayers.live.has(f.id)) : [];
  const s = z / at.z, place = x => x.setTransform(s, 0, 0, s, DPR * (ox - at.ox * s), DPR * (oy - at.oy * s));
  // In a zone mapped from space (or with points of its own) the content under a pixel isn't what it shows: over the same rings,
  // each in the colour it sends, all in one picture
  if (zoneMaps.size) {
    ctx.save(); ctx.shadowBlur = 0; place(ctx); ctx.drawImage(base, 0, 0); ctx.restore();
    if (live.length) { ctx.save(); ctx.shadowBlur = 0; dotCircles(ctx, live, false, z, ox, oy, lv, rimmed); ctx.restore(); }
    lit(false);
    return true;
  }
  if (lvKey !== dotLayers.levels) { dotLayers.levels = lvKey; drawDotLayer(mask, project.fixtures.filter(f => !dotLayers.live.has(f.id)), true, at.z, at.ox, at.oy, lv, rimmed); }
  let through = mask;
  if (live.length) {   // the mask with the circles of what moves
    through = layerCanvas('liveMask');
    const m = through.getContext('2d');
    m.setTransform(1, 0, 0, 1, 0, 0); m.clearRect(0, 0, through.width, through.height);
    place(m); m.drawImage(mask, 0, 0);
    m.setTransform(DPR, 0, 0, DPR, 0, 0); dotCircles(m, live, true, z, ox, oy, lv, rimmed);
  }
  // each frame: the content, kept only inside the circles, over the rings and off dots
  const t = tmp.getContext('2d'), W = project.settings.compW, H = project.settings.compH;
  t.setTransform(1, 0, 0, 1, 0, 0); t.globalCompositeOperation = 'source-over'; t.clearRect(0, 0, tmp.width, tmp.height);
  t.setTransform(DPR, 0, 0, DPR, 0, 0); t.imageSmoothingEnabled = true;
  t.drawImage(mixer.canvas, ox, oy, W * z, H * z);
  if (live.length) t.setTransform(1, 0, 0, 1, 0, 0); else place(t);
  t.globalCompositeOperation = 'destination-in'; t.drawImage(through, 0, 0); t.globalCompositeOperation = 'source-over';
  ctx.save();
  place(ctx); ctx.shadowBlur = 0;
  ctx.drawImage(base, 0, 0);
  if (live.length) { ctx.setTransform(DPR, 0, 0, DPR, 0, 0); dotCircles(ctx, live, false, z, ox, oy, lv, rimmed); }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalAlpha = ui.blackout ? 0 : clamp(project.settings.master, 0, 1);
  if (ctx.globalAlpha > 0) ctx.drawImage(tmp, 0, 0);
  ctx.restore();
  return true;
}
// One of the two layers, for the view (z, ox, oy), with the fixtures of list
function drawDotLayer(c, list, isMask, z, ox, oy, lv, rimmed) {
  const x = c.getContext('2d');
  x.setTransform(1, 0, 0, 1, 0, 0); x.clearRect(0, 0, c.width, c.height); x.setTransform(DPR, 0, 0, DPR, 0, 0);
  dotCircles(x, list, isMask, z, ox, oy, lv, rimmed);
}
// The rings and the dark "off" dot under each pixel, or the mask, each fixture's circles as opaque as its level
function dotCircles(x, list, isMask, z, ox, oy, lv, rimmed) {
  const xmax = VW + 10, ymax = VH + 10;
  const circles = (f, grow) => {
    const P = shownAt(f), r0 = dotRadius(f, z), r = r0 + grow, sq = r0 < 0.75;
    for (let i = 0; i < f._n; i++) {
      const sx = P[2 * i] * z + ox, sy = P[2 * i + 1] * z + oy;
      if (sx < -10 || sy < -10 || sx > xmax || sy > ymax) continue;
      if (sq) x.rect(sx - r, sy - r, 2 * r, 2 * r); else { x.moveTo(sx + r, sy); x.arc(sx, sy, r, 0, 6.2832); }
    }
  };
  if (isMask) {
    let alpha = -1;
    for (const f of list) {
      const a = lv(f);
      if (a <= 0) continue;
      if (a !== alpha) { if (alpha >= 0) x.fill(); alpha = a; x.fillStyle = `rgba(255,255,255,${a})`; x.beginPath(); }
      circles(f, 0);
    }
    if (alpha >= 0) x.fill();
    return;
  }
  const edge = f => clamp(dotRadius(f, z) * 0.3, 0.5, 1.5);
  if (rimmed) { x.fillStyle = 'rgba(0,0,0,0.8)'; x.beginPath(); for (const f of list) circles(f, edge(f) + Math.min(1.5, dotRadius(f, z) * 0.6)); x.fill(); }
  x.fillStyle = SC.dotEdge; x.beginPath(); for (const f of list) circles(f, edge(f)); x.fill();
  x.fillStyle = SC.dot; x.beginPath(); for (const f of list) circles(f, 0); x.fill();
}
// Where a fixture's data comes in and which way it runs. With Wiring, also the way it takes through a matrix or points of a list,
// where that isn't plain to see; never along a strip, over its LEDs
function drawWiring(f, color) {
  const P = shownAt(f), n = f._n;
  if (n < 1) return;
  ctx.save();
  if (ui.showWiring && (f.type === 'matrix' || f.each)) {
    ctx.strokeStyle = color; ctx.lineWidth = 1; ctx.globalAlpha = 0.5;
    ctx.beginPath();
    for (let i = 0, far = placed(f) ? jump2(P) : Infinity; i < n; i++) (i && Math.hypot(P[2 * i] - P[2 * i - 2], P[2 * i + 1] - P[2 * i - 1]) < far ? ctx.lineTo : ctx.moveTo).call(ctx, ...toS(P[2 * i], P[2 * i + 1]));
    ctx.stroke(); ctx.globalAlpha = 1;
  }
  const [x0, y0] = toS(P[0], P[1]);
  const r = dotRadius(f) + 4;
  ctx.beginPath(); ctx.arc(x0, y0, r, 0, 6.2832); ctx.strokeStyle = SC.first; ctx.lineWidth = 2; ctx.stroke();
  if (n > 1) { // direction arrow
    const [x1, y1] = toS(P[2], P[3]);
    const a = Math.atan2(y1 - y0, x1 - x0), L = r + 9;
    ctx.fillStyle = SC.first; arrowHead(x0 + Math.cos(a) * L, y0 + Math.sin(a) * L, a, 5);
  }
  ctx.font = '600 10px ' + FONT_MONO;
  ctx.fillStyle = SC.first; ctx.fillText('1', x0 - r - 8, y0 - r);
  ctx.restore();
}
// A placed fixture's line, as wide on screen as set
function strokePlaced(f) {
  const z = ui.view.zoom;
  ctx.save(); ctx.translate(ui.view.x, ui.view.y); ctx.scale(z, z);
  ctx.lineWidth /= z; ctx.setLineDash(ctx.getLineDash().map(v => v / z)); ctx.stroke(lineOf2(f));
  ctx.restore();
}
// A small solid arrowhead, pointing along a
function arrowHead(x, y, a, size) {
  ctx.beginPath(); ctx.moveTo(x + Math.cos(a) * size, y + Math.sin(a) * size);
  for (const b of [a + 2.5, a - 2.5]) ctx.lineTo(x + Math.cos(b) * size, y + Math.sin(b) * size);
  ctx.fill();
}
// With Wiring on, on the canvas and in the 3D view: the data cable between fixtures chained on one output, from the last pixel
// of one to the first of the next, dashed, with which way the data runs. ends: where a fixture's first and last pixels are on
// the stage (none: it isn't shown); hot: whether the output with this fixture stands out
function drawDataLinks(ends, hot = () => false) {
  ctx.save(); ctx.strokeStyle = ctx.fillStyle = SC.canvasInk; ctx.setLineDash([4, 4]);
  for (const c of project.controllers) for (const chain of c.chains) {
    let from = null;
    ctx.globalAlpha = hot(chain[0]) ? 1 : 0.7; ctx.lineWidth = hot(chain[0]) ? 1.6 : 1;
    for (const id of chain) {
      const at = ends(id);
      if (!at) continue;
      if (from && Math.hypot(at[0] - from[0], at[1] - from[1]) > 2) {
        ctx.beginPath(); ctx.moveTo(from[0], from[1]); ctx.lineTo(at[0], at[1]); ctx.stroke();
        arrowHead((from[0] + at[0]) / 2, (from[1] + at[1]) / 2, Math.atan2(at[1] - from[1], at[0] - from[0]), 4);
      }
      from = at.slice(2);
    }
  }
  ctx.restore();
}
function handlesOf(f) {
  if (f.type === 'line') return [{ id: 'p1', x: f.x1, y: f.y1 }, { id: 'p2', x: f.x2, y: f.y2 }];
  if (f.type === 'circle' || f.type === 'dot') return [];   // resized and turned with the frame around it (selHandles); a dot only moves
  if (f.type === 'matrix') {
    const hs = matrixCorners(f).map((p, i) => ({ id: 'k' + i, x: p[0], y: p[1] }));
    const up = 22 / ui.view.zoom, a = rad(f.rot);
    hs.push({ id: 'rot', x: f.cx + Math.sin(a) * (f.h / 2 + up), y: f.cy - Math.cos(a) * (f.h / 2 + up), round: true, rot: true });
    return hs;
  }
  const hs = [], H = f.ctl;
  if (f.each && f.pts.length > 200) return hs;   // hundreds of points: moved as a whole
  for (let i = 0; i < f.pts.length; i += 2) hs.push({ id: 'v' + i / 2, x: f.pts[i], y: f.pts[i + 1] });
  // the curve handles of a pen path, drawn on top of its points
  if (H) for (let k = 0; k < f.pts.length / 2; k++) for (const [s, o] of [['i', 0], ['o', 2]]) {
    if (H[4 * k + o] || H[4 * k + o + 1]) hs.push({ id: s + k, x: f.pts[2 * k] + H[4 * k + o], y: f.pts[2 * k + 1] + H[4 * k + o + 1], round: true, ctl: true, ax: f.pts[2 * k], ay: f.pts[2 * k + 1] });
  }
  return hs;
}
// The same where the 2D shows it: through an eye, where what one takes hold of in space shows (points3, ui-3d.js; a circle has the frame
// around it, as on the canvas)
function handles2(f) {
  const K = eyeOn(f);
  if (!K) return placed(f) ? [] : handlesOf(f);
  const { x0, y0, x1, y1 } = shownBox(f);
  if (f.type === 'circle' || f._fly || Math.max(x1 - x0, y1 - y0) * ui.view.zoom < 16) return [];   // (so small there, as a strip seen from its end: moved as a whole)
  return points3(eyeM(K), f).map(hd => { const [x, y] = seenAt(K, hd.p), [ax, ay] = hd.from ? seenAt(K, hd.from) : []; return { ...hd, id: hd.hd ? hd.hd.id : 'p' + (hd.k || hd.i), x, y, ax, ay, ctl: !!hd.from }; });
}
// One of those dragged (d: the drag), in steps of the grid from where it was, or onto an end of another that shows close to it (Alt:
// free); Shift: a strip by 45°. As far from the eye as it was, or, of a drawing placed there, along it
function pull2(d, x, y, e) {
  const { hd, K, at: { o } } = d, dx = x - d.x0, dy = y - d.y0, hit = !e.altKey && nearestEnd(d.ends, hd.x + dx, hd.y + dy, 10 / ui.view.zoom);
  let to = hit ? [hit.e.x, hit.e.y] : [hd.x + snapV(dx, e), hd.y + snapV(dy, e)];
  if (!hit && e.shiftKey && hd.kind === 'end') to = snap45(...seenAt(K, end3(o, hd.k === 'a3' ? 'b3' : 'a3')), hd.x + dx, hd.y + dy);
  const by = alongEye(K, to[0] - hd.x, to[1] - hd.y), away = eyeM(K).slice(6), p = hd.p.map((v, q) => v + by[q]);
  const on = hd.hd ? onPlane({ eye: p.map((v, q) => v + away[q] * 1e7), dir: away.map(v => -v) }, hd.p, hd.n) : p;
  if (on) pull3(d.at, on.map(r3), e);
}
function drawGrid() {
  const g = project.settings.grid, z = ui.view.zoom;
  if (!(g > 0)) return;
  let step = g;
  while (step * z < 8) step *= 5;
  const W = project.settings.compW, H = project.settings.compH;
  ctx.save();
  ctx.beginPath();
  for (let x = 0; x <= W; x += step) { const sx = Math.round(x * z + ui.view.x) + 0.5; ctx.moveTo(sx, ui.view.y); ctx.lineTo(sx, ui.view.y + H * z); }
  for (let y = 0; y <= H; y += step) { const sy = Math.round(y * z + ui.view.y) + 0.5; ctx.moveTo(ui.view.x, sy); ctx.lineTo(ui.view.x + W * z, sy); }
  ctx.strokeStyle = 'rgba(142,142,142,0.12)'; ctx.lineWidth = 1; ctx.stroke();   // over the black canvas in both looks
  ctx.restore();
}
function drawView() {
  stageLook();
  resizeView();
  const was = pane;
  for (const [on, p, draw] of [[shows2(), PANES[0], draw2d], [shows3(), pane3(), draw3d]]) if (on) { usePane(p); ctx.setTransform(DPR, 0, 0, DPR, 0, 0); draw(); }   // (the rig in space: ui-3d.js)
  if (!shows2()) last2.pid = '';
  usePane(was);
}
function draw2d() {
  follow2();
  ctx.fillStyle = SC.out; ctx.fillRect(0, 0, VW, VH);
  const W = project.settings.compW, H = project.settings.compH, z = ui.view.zoom;
  const [ox, oy] = [ui.view.x, ui.view.y];
  ctx.fillStyle = SC.canvas; ctx.fillRect(ox, oy, W * z, H * z);
  if (ui.showContent && mixer.ok) {
    ctx.globalAlpha = ui.contentOp; ctx.imageSmoothingEnabled = true;
    ctx.drawImage(mixer.canvas, ox, oy, W * z, H * z);
    ctx.globalAlpha = 1;
  }
  if (ui.showGrid) drawGrid();
  if (ui.showGuide && guideImg && guideImg.complete && guideImg.naturalWidth) {
    const iw = guideImg.naturalWidth, ih = guideImg.naturalHeight, s = Math.min(W / iw, H / ih);
    ctx.globalAlpha = ui.guideOp;
    ctx.drawImage(guideImg, ox + (W - iw * s) / 2 * z, oy + (H - ih * s) / 2 * z, iw * s * z, ih * s * z);
    ctx.globalAlpha = 1;
  }
  // In the white look, dark lines and names cross the black canvas: a light halo keeps them readable there
  ctx.shadowColor = SC.halo || 'transparent'; ctx.shadowBlur = SC.halo ? 3 : 0;
  if (ui.showZones || ui.tool === 'zone') drawZones();
  ctx.strokeStyle = SC.line2; ctx.lineWidth = 1; ctx.strokeRect(Math.round(ox) - 0.5, Math.round(oy) - 0.5, Math.round(W * z) + 1, Math.round(H * z) + 1);
  ctx.font = '10px ' + FONT_MONO; ctx.fillStyle = SC.muted; ctx.fillText(`${W} × ${H}`, ox, oy - 6);

  if (!project.fixtures.length || !project.fixtures[0]._pts) { drawOverlays(); ctx.shadowBlur = 0; return; }
  const way = gliding();
  for (const f of project.fixtures) {
    const isSel = ui.sel.has(f.id), hov = ui.hoverFx === f.id, col = isSel ? SC.sel : fxTag(f) || SC.muted;   // its group's colour, or grey
    if (f._fly || (way && placed(f))) continue;   // (on its way: its LEDs only)
    ctx.save();
    ctx.strokeStyle = col;
    ctx.globalAlpha = isSel ? 0.95 : hov ? 0.8 : f.enabled ? 0.35 : 0.2;
    ctx.lineWidth = isSel ? 1.5 : 1;
    if (!f.enabled) ctx.setLineDash([4, 4]);
    if (placed(f)) strokePlaced(f); else { outlinePath(f, ctx); ctx.stroke(); }
    ctx.restore();
  }
  // The pixels: with many on screen, the content seen through their circles (dotsMasked); with few (zoomed in), or
  // while Highlight shows its patterns, each dot in the colour it sends
  if (!dotsMasked()) for (const f of project.fixtures) drawDots(f);
  const room = labelRoom(), named = (f, isSel) => ui.showLabels && (z > 0.35 || isSel) && (!isSel || ui.sel.size <= 6 || ui.hoverFx === f.id);
  room(ox, oy - 6, `${W} × ${H}`, true);   // (the canvas's size, written there already, and what a zone with a mapping is)
  for (const l of zoneLabels) if (mapped(l.z)) room(l.x, l.y + 13, l.text, true);
  for (const f of project.fixtures) if (ui.sel.has(f.id) && named(f, true)) { const b = shownBox(f), [lx, ly] = toS(b.x0, b.y0); room(lx, ly - 7, f.name, true); }   // (the selected ones' names first)
  for (const f of project.fixtures) {
    const isSel = ui.sel.has(f.id), hov = ui.hoverFx === f.id, col = isSel ? SC.sel : fxTag(f) || SC.muted;
    if (((isSel && ui.sel.size <= 6) || ui.showWiring) && f._n > 1) drawWiring(f, col);
    if (named(f, isSel)) {
      const b = shownBox(f);
      const [lx, ly] = toS(b.x0, b.y0);
      if (!isSel && !room(lx, ly - 7, f.name, hov)) continue;
      // over the black canvas a name is light, as in the black look; outside it, in the white look, dark
      const onCanvas = lx >= ox && lx <= ox + W * z && ly - 7 >= oy && ly - 7 <= oy + H * z;
      ctx.save(); ctx.shadowBlur = 0;
      ctx.font = (isSel ? '600 ' : '500 ') + '11px ' + FONT_UI;
      ctx.fillStyle = isSel ? (onCanvas ? SC.canvasSel : SC.sel) : fxTag(f) || (onCanvas ? SC.canvasInk : SC.text2); ctx.globalAlpha = f.enabled ? 0.95 : 0.5;
      ctx.fillText(f.name + (f.locked ? '  (locked)' : ''), lx, ly - 7);
      ctx.restore();
    }
  }
  if (ui.showWiring) drawDataLinks(id => { const f = fxById(id), P = f && f._pts && shownAt(f), n = P ? f._n : 0; return n ? [...toS(P[0], P[1]), ...toS(P[2 * n - 2], P[2 * n - 1])] : null; });
  drawGroups();
  drawSelRotate();
  const sel = selected();
  if (sel.length === 1 && !sel[0].locked && ui.tool === 'select') {
    const f = sel[0];
    for (const hd of handles2(f)) {
      const [sx, sy] = toS(hd.x, hd.y);
      if (hd.ctl) { ctx.beginPath(); ctx.moveTo(...toS(hd.ax, hd.ay)); ctx.lineTo(sx, sy); ctx.strokeStyle = SC.sel; ctx.lineWidth = 1; ctx.stroke(); ctx.beginPath(); ctx.arc(sx, sy, 3.5, 0, 6.2832); ctx.fillStyle = SC.sel; ctx.fill(); continue; }
      if (hd.rot) { const a = rad(f.rot), e = toS(f.cx + Math.sin(a) * f.h / 2, f.cy - Math.cos(a) * f.h / 2); ctx.beginPath(); ctx.moveTo(...e); ctx.lineTo(sx, sy); ctx.strokeStyle = SC.sel; ctx.lineWidth = 1; ctx.stroke(); }
      ctx.beginPath();
      if (hd.round) ctx.arc(sx, sy, 5, 0, 6.2832); else ctx.rect(sx - 4.5, sy - 4.5, 9, 9);
      ctx.fillStyle = hd.id === 'c' ? SC.sel : SC.handle; ctx.fill(); ctx.strokeStyle = SC.sel; ctx.lineWidth = 1.5; ctx.stroke();
    }
  }
  drawOverlays();
  ctx.shadowBlur = 0;
}
// The corners of a frame on screen, padded by pad pixels
function frameCorners(F, pad) {
  const z = ui.view.zoom, hw = F.w / 2 + pad / z, hh = F.h / 2 + pad / z;
  return [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => toS(...frameAt(F, a * hw, b * hh)));
}
function drawSelRotate() {
  const hs = selHandles();
  if (!hs.length) return;
  const list = rotatable();
  ctx.save();
  ctx.strokeStyle = SC.sel; ctx.lineWidth = 1;
  if ((list.length > 1 || framed(list[0])) && !wholeGroup(list)) {   // a group draws its own frame
    ctx.globalAlpha = 0.8; ctx.setLineDash([4, 3]);
    ctx.beginPath(); frameCorners(selFrame(list), 10).forEach((p, i) => (i ? ctx.lineTo : ctx.moveTo).call(ctx, ...p)); ctx.closePath(); ctx.stroke();
    ctx.setLineDash([]); ctx.globalAlpha = 1;
  }
  for (const hd of hs) {
    const [sx, sy] = toS(hd.x, hd.y);
    if (hd.selscale) { ctx.beginPath(); ctx.rect(sx - 4, sy - 4, 8, 8); ctx.fillStyle = SC.handle; ctx.fill(); ctx.lineWidth = 1.5; ctx.stroke(); continue; }
    const [bx, by] = toS(hd.bx, hd.by);
    if (drag && drag.kind === 'rotsel') {   // the pivot, and the angle so far
      const [px, py] = toS(drag.px, drag.py);
      ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(px - 6, py); ctx.lineTo(px + 6, py); ctx.moveTo(px, py - 6); ctx.lineTo(px, py + 6); ctx.stroke();
      ctx.font = '600 11px ' + FONT_MONO; ctx.fillStyle = SC.sel;
      ctx.fillText((drag.deg > 0 ? '+' : '') + Math.round(drag.deg) + '°', sx + 12, sy + 4);
    }
    const L = Math.hypot(sx - bx, sy - by) || 1;
    ctx.lineWidth = 1; ctx.beginPath(); ctx.moveTo(bx, by); ctx.lineTo(sx - (sx - bx) / L * 6, sy - (sy - by) / L * 6); ctx.stroke();
    ctx.beginPath(); ctx.arc(sx, sy, 6, 0, 6.2832); ctx.fillStyle = SC.handle; ctx.fill(); ctx.lineWidth = 1.5; ctx.stroke();
    ctx.beginPath(); ctx.arc(sx, sy, 3, -0.4, 4.4); ctx.lineWidth = 1.2; ctx.stroke();   // a small turning arrow
  }
  if (drag && drag.kind === 'scalesel') {
    const F = selFrame(list), k = unitOf(list), [lx, ly] = frameCorners(F, 10)[2];
    ctx.font = '600 11px ' + FONT_MONO; ctx.fillStyle = SC.sel;
    ctx.fillText(`${fmtV(F.w / k)} × ${fmtV(F.h / k)}`, lx + 10, ly + 14);
  }
  ctx.restore();
}
// A selected group gets a frame around its fixtures with its name under it. A group with only some of its
// fixtures selected, or with one under the pointer, gets a fainter dashed frame.
function drawGroups() {
  if (!project.groups.length || ui.tool !== 'select') return;
  const hov = ui.hoverFx != null ? fxById(ui.hoverFx) : null, hovG = ui.hoverGroup != null ? ui.hoverGroup : hov && hov.group;
  if (!ui.sel.size && hovG == null) return;
  const info = new Map();   // group id → its fixtures and how many of them are selected
  for (const f of project.fixtures) {
    if (f.group == null) continue;
    let a = info.get(f.group);
    if (!a) info.set(f.group, a = { list: [], sel: 0 });
    a.list.push(f);
    if (ui.sel.has(f.id)) a.sel++;
  }
  for (const g of project.groups) {
    const a = info.get(g.id);
    if (!a || (!a.sel && g.id !== hovG)) continue;
    const whole = a.sel === a.list.length;
    // the frame turns with the group (see rotateSel), so it keeps hugging its fixtures
    const C = frameCorners(selFrame(a.list, a.list.some(placed) ? selAngle(a.list) : numOr(g.rot, 0)), 10);
    ctx.save();
    ctx.strokeStyle = SC.sel; ctx.lineWidth = 1;
    ctx.globalAlpha = whole ? 0.9 : 0.5; ctx.setLineDash(whole ? [] : [4, 3]);
    ctx.beginPath(); C.forEach((p, i) => (i ? ctx.lineTo : ctx.moveTo).call(ctx, p[0], p[1])); ctx.closePath(); ctx.stroke();
    ctx.setLineDash([]); ctx.globalAlpha = 1;
    ctx.font = '600 11px ' + FONT_UI;
    const t = groupName(g), lw = Math.round(ctx.measureText(t).width + 30);
    const lx = Math.round((C[0][0] + C[1][0] + C[2][0] + C[3][0]) / 4 - lw / 2), ly = Math.round(Math.max(...C.map(p => p[1])) + 5);
    ctx.beginPath(); ctx.rect(lx, ly, lw, 18);
    if (whole) { ctx.fillStyle = SC.sel; ctx.fill(); } else { ctx.fillStyle = withAlpha(SC.bg1, 0.85); ctx.fill(); ctx.strokeStyle = withAlpha(SC.sel, 0.6); ctx.stroke(); }
    // a small folder, as in the list
    ctx.beginPath(); ctx.moveTo(lx + 7, ly + 5.5); ctx.lineTo(lx + 10.5, ly + 5.5); ctx.lineTo(lx + 12, ly + 7); ctx.lineTo(lx + 18, ly + 7); ctx.lineTo(lx + 18, ly + 13.5); ctx.lineTo(lx + 7, ly + 13.5); ctx.closePath();
    ctx.strokeStyle = whole ? SC.selInk : SC.sel; ctx.lineWidth = 1.2; ctx.stroke();
    ctx.fillStyle = whole ? SC.selInk : SC.sel; ctx.fillText(t, lx + 23, ly + 13);
    ctx.restore();
  }
}
function drawOverlays() {
  if (ui.tool === 'zone') drawZoneEdit();
  for (const { f, i, pick } of pixelMarks()) if (f._pts) { const P = shownAt(f); drawPixelMark(...toS(P[2 * i], P[2 * i + 1]), pick); }
  if (draft) {
    prepDraft(draft);
    ctx.save(); ctx.setLineDash([5, 4]); outlinePath(draft, ctx); ctx.strokeStyle = SC.sel; ctx.lineWidth = 1.2; ctx.stroke(); ctx.restore();
    drawDots(draft, null);
  }
  if (pathDraft && !pathDraft.plane && pathDraft.pts.length) {
    ctx.save(); ctx.beginPath();
    const d = pathDraft, P = d.pts, c = d.cursor;
    // the path so far, and on to the pointer
    const line = pathPoly({ pts: c ? P.concat(c) : P, ctl: d.pen ? (c ? d.ctl.concat(0, 0, 0, 0) : d.ctl) : null, closed: false });
    for (let i = 0; i < line.length; i += 2) (i ? ctx.lineTo : ctx.moveTo).call(ctx, ...toS(line[i], line[i + 1]));
    ctx.strokeStyle = SC.sel; ctx.lineWidth = 1.5; ctx.setLineDash([5, 4]); ctx.stroke();
    ctx.setLineDash([]);
    if (d.pen) { // the handles of the last point
      const k = P.length / 2 - 1, [ax, ay] = toS(P[2 * k], P[2 * k + 1]);
      for (const o of [0, 2]) {
        const hx = d.ctl[4 * k + o], hy = d.ctl[4 * k + o + 1];
        if (!hx && !hy) continue;
        const [sx, sy] = toS(P[2 * k] + hx, P[2 * k + 1] + hy);
        ctx.beginPath(); ctx.moveTo(ax, ay); ctx.lineTo(sx, sy); ctx.strokeStyle = SC.sel; ctx.lineWidth = 1; ctx.stroke();
        ctx.beginPath(); ctx.arc(sx, sy, 3.5, 0, 6.2832); ctx.fillStyle = SC.sel; ctx.fill();
      }
    }
    for (let i = 0; i < P.length; i += 2) { const [sx, sy] = toS(P[i], P[i + 1]); ctx.fillStyle = SC.text; ctx.fillRect(sx - 3.5, sy - 3.5, 7, 7); }
    ctx.restore();
  }
  if (marquee) {
    const [a, b] = [toS(marquee.x0, marquee.y0), toS(marquee.x1, marquee.y1)];
    ctx.fillStyle = withAlpha(SC.sel, 0.08); ctx.strokeStyle = withAlpha(SC.sel, 0.7); ctx.lineWidth = 1;
    ctx.fillRect(Math.min(a[0], b[0]), Math.min(a[1], b[1]), Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
    ctx.strokeRect(Math.min(a[0], b[0]) + 0.5, Math.min(a[1], b[1]) + 0.5, Math.abs(b[0] - a[0]), Math.abs(b[1] - a[1]));
  }
}
function prepDraft(d) { d._pts = computePoints(d); d._n = pixelCount(d); d._pitch = fixturePitch(d); }
// The stage's fonts and colours are the page's (css/app.css), read once and again when the look changes (setTheme).
// The canvas stays black in both looks (it shows light); in the white look the stage around it is white.
let FONT_MONO = null, FONT_UI = null, SC = null;
function stageLook(again = false) {
  if (SC && !again) return;
  const cs = getComputedStyle(stageEl), v = n => cs.getPropertyValue(n).trim();
  FONT_MONO = v('--mono'); FONT_UI = v('--ui');
  SC = { sel: v('--sel'), selInk: v('--sel-ink'), first: v('--danger'), pick: v('--warn'), text: v('--text'), text2: v('--text2'), muted: v('--muted'),
    line2: v('--line2'), bg0: v('--bg0'), bg1: v('--bg1'), canvas: v('--canvas'), dot: v('--dot'), dotEdge: v('--dot-edge'), handle: v('--bg1'),
    out: v('--stage-out'), halo: v('--stage-halo') === 'none' ? '' : v('--stage-halo'), canvasInk: v('--canvas-ink'), canvasSel: v('--canvas-sel') };
}
// Room for names on the stage: each asks for the place it would take (from x on the baseline y, about as wide as its text) and
// gets it where no other is written yet, or anyway (must: one selected or pointed at). Zoomed in, the rest have room too
function labelRoom() {
  const cells = new Map();
  return (x, y, text, must) => {
    const w = text.length * 6 + 4, around = [];
    for (let i = Math.floor(x / 80); i <= Math.floor((x + w) / 80); i++) for (let j = Math.floor((y - 11) / 16); j <= Math.floor((y + 3) / 16); j++) { const k = i + '|' + j; if (!cells.has(k)) cells.set(k, []); around.push(cells.get(k)); }
    if (!must && around.some(c => c.some(r => x < r[0] + r[2] && x + w > r[0] && Math.abs(y - r[1]) < 13))) return false;
    for (const c of around) c.push([x, y, w]);
    return true;
  };
}
// #rrggbb at an opacity
const withAlpha = (c, a) => /^#[0-9a-f]{6}$/i.test(c) ? `rgba(${parseInt(c.slice(1, 3), 16)},${parseInt(c.slice(3, 5), 16)},${parseInt(c.slice(5, 7), 16)},${a})` : c;

/* ---------- zones on the stage ---------- */
let zoneDraft = null, zoneLabels = [];
const ZONE_CURSORS = { nw: 'nwse-resize', n: 'ns-resize', ne: 'nesw-resize', e: 'ew-resize', se: 'nwse-resize', s: 'ns-resize', sw: 'nesw-resize', w: 'ew-resize' };
function zoneHandlePoints(z) {
  const x0 = z.x, y0 = z.y, x1 = z.x + z.w, y1 = z.y + z.h, xm = (x0 + x1) / 2, ym = (y0 + y1) / 2;
  return { nw: [x0, y0], n: [xm, y0], ne: [x1, y0], e: [x1, ym], se: [x1, y1], s: [xm, y1], sw: [x0, y1], w: [x0, ym] };
}
function drawZones() {
  const sel = selZone(), editing = ui.tool === 'zone', zm = ui.view.zoom;
  zoneLabels = [];
  ctx.save();
  project.zones.forEach((z, i) => {
    const [sx, sy] = toS(z.x, z.y), on = editing && z === sel;
    ctx.setLineDash(on ? [] : [6, 4]);
    ctx.lineWidth = on ? 1.5 : 1.2;
    ctx.strokeStyle = on ? SC.sel : z.tag || SC.muted;
    ctx.globalAlpha = editing ? 1 : 0.8;
    ctx.strokeRect(Math.round(sx) + 0.5, Math.round(sy) + 0.5, Math.max(1, Math.round(z.w * zm) - 1), Math.max(1, Math.round(z.h * zm) - 1));
    ctx.setLineDash([]); ctx.globalAlpha = 1;
    // label: name, its mapping when it is one from space, and what covers it or its opacity; in few words, or none, where the zone
    // shows too small for them, so it doesn't run over the names and lights beside it
    const over = zoneAbove(i), says = over ? (over.through ? [`under ${over.name}, showing where it is see-through`, `under ${over.name}`, ''] : [`under ${over.name} ${pct(zoneLevel(over))}`, '']) : [zoneLevel(z) < 1 ? pct(zoneLevel(z)) : ''];
    ctx.font = '600 11px ' + FONT_UI; const nw = ctx.measureText(z.name).width;
    ctx.font = '400 11px ' + FONT_UI;
    const wide = t => (t ? ctx.measureText(t).width + 6 : 0), texts = says.map(s => [mapped(z) && spaceMapOf(spaceOf(z).map).name, s].filter(Boolean).join(' · '));
    const extra = texts.find(t => nw + wide(t) + 14 <= z.w * zm) ?? texts[texts.length - 1], ew = wide(extra);
    const lx = Math.round(sx), ly = z.y * zm >= 22 ? Math.round(sy) - 21 : Math.round(sy) + 5, lw = Math.round(nw + ew + 14);
    ctx.fillStyle = withAlpha(SC.bg1, 0.85); ctx.fillRect(lx, ly, lw, 18);
    ctx.strokeStyle = on ? SC.sel : z.tag || SC.muted; ctx.lineWidth = 1; ctx.strokeRect(lx + 0.5, ly + 0.5, lw - 1, 17);
    ctx.font = '600 11px ' + FONT_UI; ctx.fillStyle = z.tag || SC.text2; ctx.fillText(z.name, lx + 7, ly + 13);
    if (extra) { ctx.font = '400 11px ' + FONT_UI; ctx.fillStyle = SC.text2; ctx.fillText(extra, lx + 13 + nw, ly + 13); }
    zoneLabels.push({ z, x: lx, y: ly, w: lw, h: 18, text: z.name + extra });
  });
  ctx.restore();
}
function drawZoneEdit() {
  const z = selZone();
  ctx.save();
  if (z) for (const [x, y] of Object.values(zoneHandlePoints(z))) {
    const [sx, sy] = toS(x, y);
    ctx.fillStyle = SC.handle; ctx.fillRect(sx - 4.5, sy - 4.5, 9, 9);
    ctx.strokeStyle = SC.sel; ctx.lineWidth = 1.5; ctx.strokeRect(sx - 4.5, sy - 4.5, 9, 9);
  }
  if (zoneDraft) {
    const [sx, sy] = toS(zoneDraft.x, zoneDraft.y), w = zoneDraft.w * ui.view.zoom, hh = zoneDraft.h * ui.view.zoom;
    ctx.fillStyle = withAlpha(SC.sel, 0.08); ctx.fillRect(sx, sy, w, hh);
    ctx.setLineDash([5, 4]); ctx.strokeStyle = SC.sel; ctx.lineWidth = 1.2; ctx.strokeRect(sx + 0.5, sy + 0.5, w, hh); ctx.setLineDash([]);
    ctx.font = '10px ' + FONT_MONO; ctx.fillStyle = SC.sel;
    ctx.fillText(`${Math.round(zoneDraft.w)} × ${Math.round(zoneDraft.h)}`, sx, sy - 6);
  }
  ctx.restore();
}
function hitZoneHandle(sx, sy) {
  const z = selZone();
  if (!z) return null;
  for (const [k, [x, y]] of Object.entries(zoneHandlePoints(z))) { const [hx, hy] = toS(x, y); if (Math.abs(sx - hx) <= 6 && Math.abs(sy - hy) <= 6) return k; }
  return null;
}
function hitZoneLabel(sx, sy) {
  for (let i = zoneLabels.length - 1; i >= 0; i--) { const l = zoneLabels[i]; if (sx >= l.x && sx <= l.x + l.w && sy >= l.y && sy <= l.y + l.h) return l.z; }
  return null;
}
// The smallest zone under the point, so zones under a big one stay reachable
function hitZone(x, y) {
  let best = null;
  for (const z of project.zones) if (x >= z.x && x <= z.x + z.w && y >= z.y && y <= z.y + z.h && (!best || z.w * z.h < best.w * best.h)) best = z;
  return best;
}
function resizeZone(z, o, hd, x, y) {
  let x0 = o.x, y0 = o.y, x1 = o.x + o.w, y1 = o.y + o.h;
  if (hd.includes('w')) x0 = Math.min(x, x1 - 4);
  if (hd.includes('e')) x1 = Math.max(x, x0 + 4);
  if (hd.includes('n')) y0 = Math.min(y, y1 - 4);
  if (hd.includes('s')) y1 = Math.max(y, y0 + 4);
  const W = project.settings.compW, H = project.settings.compH;
  x0 = clamp(x0, 0, W); x1 = clamp(x1, 0, W); y0 = clamp(y0, 0, H); y1 = clamp(y1, 0, H);
  Object.assign(z, { x: Math.round(x0), y: Math.round(y0), w: Math.max(1, Math.round(x1 - x0)), h: Math.max(1, Math.round(y1 - y0)) });
}
const rectOf = (x0, y0, x1, y1) => ({ x: Math.min(x0, x1), y: Math.min(y0, y1), w: Math.abs(x1 - x0), h: Math.abs(y1 - y0) });

/* ---------- hit testing ---------- */
function hitFixture(x, y) {
  const tol = 7 / ui.view.zoom, there = [];
  let best = null, bd = Infinity;
  for (let i = project.fixtures.length - 1; i >= 0; i--) {
    const f = project.fixtures[i];
    if (f.locked) continue;
    const d = (placed(f) ? distPlaced : distFixture)(f, x, y, tol);
    if (d < tol && placed(f)) there.push({ f, d });
    if (d < tol && d < bd) { best = f; bd = d; }
  }
  const K = best && eyeOn(best);
  if (!K) return best;
  // what is behind something shows at the same place: one selected already, else the nearest to the eye
  const same = there.filter(o => o.d < bd + 0.5 / ui.view.zoom && eyeOn(o.f) === K).map(o => o.f), near = eyeM(K).slice(6);
  const by = f => { const P = f._at, i = nearestLed(P, x, y); return dot3(near, [0, 1, 2].map(q => f._p3[3 * i + q])); };
  return same.find(f => ui.sel.has(f.id)) || same.reduce((a, b) => (by(b) > by(a) + 0.01 ? b : a));
}
// Of a fixture's LEDs, where they are shown, the closest to a point
function nearestLed(P, x, y) { let best = 0, bd = Infinity; for (let i = 0; i < P.length; i += 2) { const d = (P[i] - x) ** 2 + (P[i + 1] - y) ** 2; if (d < bd) { bd = d; best = i / 2; } } return best; }
// Handles of the frame around the selection: eight on the frame to resize and a round one above it to turn, all
// turning with the frame. Several fixtures (or a whole group) get them, and so does one circle, oval or path
// (a path keeps its point handles too). A matrix has its own (one that Flat shows, its corners); a line resizes and turns by its ends.
function selHandles() {
  if (ui.tool !== 'select') return [];
  const list = rotatable();
  if (!list.length || (list.length === 1 && (list[0].type === 'line' || list[0].type === 'dot' || (list[0].type === 'matrix' && !placed(list[0]))))) return [];
  const F = selFrame(list), z = ui.view.zoom, pad = 10 / z, hw = F.w / 2 + pad, hh = F.h / 2 + pad, hs = [];
  if (list.length > 1 || framed(list[0])) [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]].forEach(([gx, gy], k) => {
    if ((gx && F.w < 1e-6) || (gy && F.h < 1e-6)) return;   // nothing to stretch that way (fixtures in one line)
    const [x, y] = frameAt(F, gx * hw, gy * hh);
    hs.push({ id: 'ss' + k, selscale: true, gx, gy, x, y });
  });
  const [x, y] = frameAt(F, 0, -hh - 26 / z), [bx, by] = frameAt(F, 0, -hh);
  hs.push({ id: 'selrot', selrot: true, rot: true, x, y, bx, by });
  return hs;
}
// The cursor for a frame handle: the resize arrows nearest to its direction, turned with the frame
function selCursor(hd) {
  const a = ((Math.atan2(hd.gy, hd.gx) * 180 / Math.PI + selAngle(rotatable()) + 360) % 180), k = Math.round(a / 45) % 4;
  return ['ew-resize', 'nwse-resize', 'ns-resize', 'nesw-resize'][k];
}
function hitHandle(sx, sy) {
  const near = hd => { const [hx, hy] = toS(hd.x, hd.y); return Math.abs(hx - sx) <= 7 && Math.abs(hy - sy) <= 7; }, sel = selected();
  return (!drag && selHandles().reverse().find(near)) || (sel.length === 1 && !sel[0].locked && handles2(sel[0]).reverse().find(near)) || null;
}
// (first: the fixture under the pointer, of several whose LEDs show at one place)
function hoverPixel(x, y, first = null) {
  const tol = 8 / ui.view.zoom;
  let best = null, bd = tol * tol; // squared distances: this runs on each pointer move
  if (first && eyeOn(first)) { const P = shownAt(first), i = nearestLed(P, x, y), d = (P[2 * i] - x) ** 2 + (P[2 * i + 1] - y) ** 2; if (d < bd) { bd = d * 0.98; best = { f: first, i }; } }
  for (const f of project.fixtures) {
    if (!f._pts) continue;
    // only fixtures whose pixels come near the pointer are looked through (the box around them, kept with them)
    const P = shownAt(f), b = boxOf2(P);
    if (x < b.x0 - tol || x > b.x1 + tol || y < b.y0 - tol || y > b.y1 + tol) continue;
    for (let i = 0; i < f._n; i++) { const dx = P[2 * i] - x, dy = P[2 * i + 1] - y, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = { f, i }; } }
  }
  return best;
}

/* ---------- geometry edits ---------- */
// snap: how a place lands on the grid (in 3D, already there)
function dragHandle(f, o, hd, x, y, e, snap = snapV) {
  if (f.type === 'line') {
    const [ox, oy] = hd.id === 'p1' ? [o.x2, o.y2] : [o.x1, o.y1];
    let px = snap(x, e), py = snap(y, e);
    if (e.shiftKey) [px, py] = snap45(ox, oy, x, y);
    if (hd.id === 'p1') { f.x1 = px; f.y1 = py; } else { f.x2 = px; f.y2 = py; }
    fitPitch(f, hd.id === 'p1' ? 'end' : 'start');   // with the pitch locked, the end lands on a whole pixel
  } else if (f.type === 'circle') {
    const t = rad(ovalRot(f)), lx = (x - f.cx) * Math.cos(t) + (y - f.cy) * Math.sin(t), ly = -(x - f.cx) * Math.sin(t) + (y - f.cy) * Math.cos(t);   // along its own axes
    if (hd.id === 'c') { f.cx = snap(x, e); f.cy = snap(y, e); }
    else if (hd.id === 'ry') f.ry = Math.max(1, snap(Math.abs(ly), e));   // the top handle stretches it into an oval
    else if (isOval(f)) f.r = Math.max(1, snap(Math.abs(lx), e));        // an oval's side handle: its width only
    else { f.r = Math.max(1, snap(Math.hypot(x - f.cx, y - f.cy), e)); fitPitch(f); }
  } else if (f.type === 'matrix') {
    if (hd.rot) {
      let a = Math.atan2(y - o.cy, x - o.cx) * 180 / Math.PI + 90;
      if (e.shiftKey) a = Math.round(a / 15) * 15;
      f.rot = wrap180(a);
    } else {
      const k = +hd.id[1], sgn = [[-1, -1], [1, -1], [1, 1], [-1, 1]][k];
      const c = Math.cos(rad(o.rot)), s = Math.sin(rad(o.rot));
      const Ox = o.cx - (sgn[0] * o.w / 2) * c + (sgn[1] * o.h / 2) * s, Oy = o.cy - (sgn[0] * o.w / 2) * s - (sgn[1] * o.h / 2) * c;
      const px = o.rot === 0 ? snap(x, e) : x, py = o.rot === 0 ? snap(y, e) : y;
      const vx = px - Ox, vy = py - Oy;
      const lx = vx * c + vy * s, ly = -vx * s + vy * c;
      f.w = Math.max(2, sgn[0] * lx); f.h = Math.max(2, sgn[1] * ly);
      if (e.shiftKey) { const m = Math.max(f.w, f.h); f.w = f.h = m; }
      f.cx = Ox + (sgn[0] * f.w / 2) * c - (sgn[1] * f.h / 2) * s; f.cy = Oy + (sgn[0] * f.w / 2) * s + (sgn[1] * f.h / 2) * c;
    }
  } else if (f.type === 'path') {
    const i = +hd.id.slice(1);
    if (hd.ctl) {   // a curve handle; the other handle of the point turns with it (a smooth point), unless Alt is held
      const o = hd.id[0] === 'o' ? 2 : 0, q = 2 - o, H = f.ctl, dx = x - f.pts[2 * i], dy = y - f.pts[2 * i + 1];
      H[4 * i + o] = dx; H[4 * i + o + 1] = dy;
      const L = Math.hypot(H[4 * i + q], H[4 * i + q + 1]), d = Math.hypot(dx, dy);
      if (!e.altKey && L > 0 && d > 0) { H[4 * i + q] = -dx / d * L; H[4 * i + q + 1] = -dy / d * L; }
    } else { f.pts[2 * i] = snap(x, e); f.pts[2 * i + 1] = snap(y, e); }
  }
  stay3(f, o);
  markGeom();
}
// (pl: drawn through an eye, where a unit in space shows larger or smaller: as many pixels as it has there)
function draftFrom(type, x0, y0, x1, y1, e, pl = null) {
  const d = newFixture(type), u = pl ? pl.K.s : 1;
  if (type === 'line') Object.assign(d, { x1: x0, y1: y0, x2: x1, y2: y1, pixels: drawnPixels(Math.hypot(x1 - x0, y1 - y0) / u, 2, 1) });
  if (type === 'dot') Object.assign(d, { cx: x1, cy: y1, size: d.size * u });   // it follows the pointer while dragging
  if (type === 'circle') { const r = Math.max(4, Math.hypot(x1 - x0, y1 - y0)); Object.assign(d, { cx: x0, cy: y0, r, pixels: drawnPixels(2 * Math.PI * r / u, 3) }); }
  if (type === 'matrix') {
    let w = Math.abs(x1 - x0), hh = Math.abs(y1 - y0);
    if (e && e.shiftKey) w = hh = Math.max(w, hh);
    const k = Math.min(1 / u, Math.sqrt(MAX_FX_PIXELS * 100 / Math.max(1, w * hh))), cols = drawnPixels(w * k, 1), rows = Math.min(drawnPixels(hh * k, 1), Math.floor(MAX_FX_PIXELS / cols));
    Object.assign(d, { cx: x0 + Math.sign(x1 - x0 || 1) * w / 2, cy: y0 + Math.sign(y1 - y0 || 1) * hh / 2, w: Math.max(2, w), h: Math.max(2, hh), cols, rows });
  }
  return d;
}
// A fixture of the default size centred on x, y: a line 200 long, a circle of radius 60, a 160 × 160 matrix, a dot
function defaultFixtureAt(type, x, y) {
  if (type === 'dot') return draftFrom('dot', x, y, x, y);
  return type === 'line' ? draftFrom('line', x - 100, y, x + 100, y) : type === 'circle' ? draftFrom('circle', x, y, x + 60, y) : draftFrom('matrix', x - 80, y - 80, x + 80, y + 80);
}

/* ---------- pointer ---------- */
function evPos(e) { const r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
const over3 = () => shows3() && pane === pane3();   // whether the canvas in use shows the 3D
// On either canvas, the one the pointer is on in use
for (const p of PANES) for (const [type, fn] of Object.entries({ contextmenu: e => e.preventDefault(), pointerdown: stageDown, pointermove: stageMove, pointerup: endDrag, pointercancel: endDrag, pointerleave: stageLeave, dblclick: stageDouble, wheel: stageWheel })) {
  p.cv.addEventListener(type, e => { usePane(p); fn(e); }, type === 'wheel' ? { passive: false } : undefined);
}
function stageDown(e) {
  cv.focus({ preventScroll: true });
  const [sx, sy] = evPos(e), [x, y] = toC(sx, sy);
  cv.setPointerCapture(e.pointerId);
  workIn(over3());
  if (over3()) { down3(e, sx, sy); return; }
  if (e.button === 1 || e.button === 2 || spaceHeld) { drag = { kind: 'pan', sx, sy, vx: ui.view.x, vy: ui.view.y, button: e.button, space: spaceHeld }; cv.style.cursor = 'grabbing'; return; }
  if (e.button !== 0) return;
  if (ui.outputMode === 'pixel' && !spaceHeld) { const hp = hoverPixel(x, y); if (hp) { pickPixel(hp.f, hp.i); return; } }
  if (mappingLocked()) {   // an operator selects to look; nothing moves
    const f = hitFixture(x, y);
    if (f) ui.sel = new Set(stagePick(f)); else ui.sel.clear();
    onSelection();
    return;
  }
  const tool = ui.tool;
  if (tool === 'zone') {
    // handles resize the selected zone, a label moves its zone, a drag anywhere else draws a new zone, a click selects
    const hd = hitZoneHandle(sx, sy), sz = selZone();
    if (hd) { drag = { kind: 'zoneSize', z: sz, hd, o: { x: sz.x, y: sz.y, w: sz.w, h: sz.h }, changed: false }; return; }
    const lz = hitZoneLabel(sx, sy);
    if (lz) { if (ui.zone !== lz.id) selectZone(lz); drag = { kind: 'zoneMove', z: lz, x0: x, y0: y, o: { x: lz.x, y: lz.y }, changed: false }; return; }
    drag = { kind: 'zoneNew', x0: snapV(x, e), y0: snapV(y, e), sx, sy, pick: hitZone(x, y) };
    return;
  }
  // in a zone with a mapping, through its eye (planeSeen, ui-draw3.js); where the mapping bends the picture nothing is drawn by hand
  const there = tool !== 'select' && !pathDraft ? heldAt(x, y) || (!zoneOn(x, y) && zoneBy(x, y)) : null;
  if (there && !eyeOf(there)) { placedAsk(there); return; }
  const pl = there && planeSeen(there);
  if (tool === 'line' || tool === 'circle' || tool === 'matrix' || tool === 'dot') {
    const from = landOn(pl, x, y, e), [px, py] = from.at;
    if (pl) beginOn(pl, from);
    drag = { kind: 'create', type: tool, x0: px, y0: py, pl, from, to: from, moved: false };
    draft = draftFrom(tool, px, py, px, py, e, pl);
    return;
  }
  if (tool === 'path' || tool === 'pen') {
    if (pathDraft && pathDraft.plane) return;   // (one begun in 3D goes on there)
    if (!pathDraft) pathDraft = { pts: [], ctl: [], pen: tool === 'pen', pl, spots: [] };
    if (pathDraft.pen && pathDraft.pts.length >= 4) { // a click on the first point closes the path
      const [fx, fy] = toS(pathDraft.pts[0], pathDraft.pts[1]);
      if (Math.hypot(sx - fx, sy - fy) <= 8) { pathDraft.closed = true; finishPath(); return; }
    }
    const spot = landOn(pathDraft.pl, x, y, e, pathDraft.spots[pathDraft.spots.length - 1]);
    if (pl) beginOn(pl, spot);
    pathDraft.pts.push(...spot.at); pathDraft.ctl.push(0, 0, 0, 0); pathDraft.spots.push(spot);
    if (pathDraft.pen) drag = { kind: 'pen', k: pathDraft.pts.length / 2 - 1, sx, sy };   // dragging pulls out its handles
    return;
  }
  const hd = hitHandle(sx, sy);
  if (hd && hd.selrot) {
    holdEyes();
    const list = rotatable(), F = selFrame(list);
    drag = { kind: 'rotsel', list, origs: asTheyAre(list), px: F.cx, py: F.cy, fa: selAngle(list), a0: Math.atan2(y - F.cy, x - F.cx), deg: 0, changed: false };
    cv.style.cursor = 'grabbing';
    return;
  }
  if (hd && hd.selscale) {
    holdEyes();
    const list = rotatable(), F = selFrame(list);
    drag = { kind: 'scalesel', list, origs: asTheyAre(list), F, gx: hd.gx, gy: hd.gy, changed: false };
    return;
  }
  if (hd) {
    holdEyes();
    const f = selected()[0], K = eyeOn(f), o = snapshotGeom(f);
    drag = { kind: 'handle', f, hd, o, changed: false };
    if (K) Object.assign(drag, { K, x0: x, y0: y, ends: hd.ctl ? [] : ends2(K, g => g !== f), at: { f, kind: hd.kind, k: hd.k, i: hd.i, hd: hd.hd, o, orig: keep3(f) } });
    return;
  }
  const f = hitFixture(x, y);
  if (f) {
    const pick = stagePick(f);   // the whole group, or inside a group just this fixture
    const had = new Set(ui.sel);
    if (e.shiftKey || e.metaKey || e.ctrlKey) {
      if (ui.sel.has(f.id)) { pick.forEach(id => ui.sel.delete(id)); onSelection(); return; }
      pick.forEach(id => ui.sel.add(id));
    } else if (!ui.sel.has(f.id)) ui.sel = new Set(pick);
    // a press on what is already selected starts a drag: the lists and the Inspector stay as they are (a few hundred
    // fixtures take long to draw), the Inspector only comes forward from another tab
    // (changed: other fixtures than before, not only another number of them, so one strip after another redraws it)
    const changed = ui.sel.size !== had.size || [...ui.sel].some(id => !had.has(id));
    if (changed || !ui.sel.has(f.id) || pick.some(id => !ui.sel.has(id)) || e.shiftKey || e.metaKey || e.ctrlKey) onSelection();
    else if (ui.rightTab !== 'inspector') onSelection();
    holdEyes();
    const list = rotatable(), K = eyeOn(f);
    drag = { kind: 'move', x0: x, y0: y, sx, sy, held: byHand(f) ? null : f, origs: asTheyAre(list), changed: false };   // (held: where a mapping bends the picture)
    if (K) { const ids = new Set(list.map(g => g.id)); Object.assign(drag, { mine: ends2(K, g => ids.has(g.id)), ends: ends2(K, g => !ids.has(g.id)) }); }
    return;
  }
  if (!(e.shiftKey || e.metaKey || e.ctrlKey)) { if (ui.sel.size) { ui.sel.clear(); onSelection(); } }
  drag = { kind: 'marquee', base: new Set(ui.sel) };
  marquee = { x0: x, y0: y, x1: x, y1: y };
}
function stageMove(e) {
  const [sx, sy] = evPos(e), [x, y] = toC(sx, sy);
  if (over3()) { move3d(e, sx, sy); return; }
  ui.cursor = [x, y];
  if (!drag) {
    const was = [ui.hoverFx, ui.hoverPx && ui.hoverPx.f, ui.hoverPx && ui.hoverPx.i];
    if (ui.tool !== 'select') toolHint(false);
    if (pathDraft && !pathDraft.plane) { pathDraft.cursor = landOn(pathDraft.pl, x, y, e, pathDraft.spots[pathDraft.spots.length - 1]).at; redrawStage(); }
    if (ui.tool === 'zone' && !spaceHeld) {
      const hd = hitZoneHandle(sx, sy);
      cv.style.cursor = hd ? ZONE_CURSORS[hd] : hitZoneLabel(sx, sy) ? 'move' : 'crosshair';
    } else if (ui.tool === 'select' && !spaceHeld) {
      const hd = hitHandle(sx, sy);
      const f = hd ? null : hitFixture(x, y);
      ui.hoverFx = f ? f.id : null;
      cv.style.cursor = hd ? (hd.rot ? 'grab' : hd.selscale ? selCursor(hd) : 'crosshair') : !f ? 'default' : byHand(f) ? 'move' : 'pointer';
    } else cv.style.cursor = spaceHeld ? 'grab' : 'crosshair';
    ui.hoverPx = hoverPixel(x, y, ui.hoverFx != null && fxById(ui.hoverFx)); if (ui.hoverPx) ui.hoverPx.on = pane;
    if (was[0] !== ui.hoverFx || was[1] !== (ui.hoverPx && ui.hoverPx.f) || was[2] !== (ui.hoverPx && ui.hoverPx.i)) redrawStage();
    return;
  }
  if (drag.kind === 'pen') {   // a point just added with the pen: dragging pulls out its two handles, in line
    const d = pathDraft, k = drag.k;
    if (d && Math.hypot(sx - drag.sx, sy - drag.sy) > 3) { const ox = x - d.pts[2 * k], oy = y - d.pts[2 * k + 1]; d.ctl.splice(4 * k, 4, -ox, -oy, ox, oy); }
    if (d) d.cursor = null;
    return;
  }
  if (drag.kind === 'pan') { ui.view.x = drag.vx + sx - drag.sx; ui.view.y = drag.vy + sy - drag.sy; return; }
  if (drag.kind === 'zoneMove') { Object.assign(drag.z, { x: drag.o.x + snapV(x - drag.x0, e), y: drag.o.y + snapV(y - drag.y0, e) }); clampZone(drag.z); drag.changed = true; syncInspector(); return; }
  if (drag.kind === 'zoneSize') { resizeZone(drag.z, drag.o, drag.hd, snapV(x, e), snapV(y, e)); drag.changed = true; syncInspector(); return; }
  if (drag.kind === 'zoneNew') { if (zoneDraft || Math.hypot(sx - drag.sx, sy - drag.sy) > 4) zoneDraft = rectOf(drag.x0, drag.y0, snapV(x, e), snapV(y, e)); return; }
  if (drag.kind === 'create') {
    drag.moved = drag.moved || Math.hypot(x - drag.x0, y - drag.y0) * ui.view.zoom > 4;
    drag.to = drag.type === 'line' && e.shiftKey ? spot2(drag.pl, ...snap45(drag.x0, drag.y0, x, y)) : landOn(drag.pl, x, y, e, drag.from);
    draft = draftFrom(drag.type, drag.x0, drag.y0, ...drag.to.at, e, drag.pl);
    return;
  }
  if (drag.kind === 'handle') { if (drag.K) pull2(drag, x, y, e); else dragHandle(drag.f, drag.o, drag.hd, x, y, e); drag.changed = true; syncInspector(); return; }
  if (drag.kind === 'rotsel') {   // Shift: in steps of 15°
    let deg = (Math.atan2(y - drag.py, x - drag.px) - drag.a0) * 180 / Math.PI;
    deg = wrap180(deg);
    if (e.shiftKey) deg = Math.round(deg / 15) * 15;
    drag.deg = deg;
    eachOf(drag.origs, (f, o, K) => turnBy(f, o, K, drag.px, drag.py, deg));
    setSelAngle(drag.list, drag.fa + deg);
    drag.changed = true; markGeom(); syncInspector();
    return;
  }
  if (drag.kind === 'scalesel') {   // from the opposite side of the frame; Shift keeps the proportions
    const { F, gx, gy } = drag, t = rad(F.angle), dx = x - F.cx, dy = y - F.cy;
    const u = dx * Math.cos(t) + dy * Math.sin(t), v = -dx * Math.sin(t) + dy * Math.cos(t), pad = 10 / ui.view.zoom;
    const ax = -gx * F.w / 2, ay = -gy * F.h / 2;
    let sx = gx ? Math.max(0.01, ((u - ax) * gx - pad) / F.w) : 1, sy = gy ? Math.max(0.01, ((v - ay) * gy - pad) / F.h) : 1;
    if (e.shiftKey) { const k = !gy ? sx : !gx ? sy : Math.abs(sx - 1) > Math.abs(sy - 1) ? sx : sy; sx = sy = k; }
    drag.sx = sx; drag.sy = sy;
    eachOf(drag.origs, (f, o, K) => stretchBy(f, o, K, F, ax, ay, sx, sy));
    drag.changed = true; markGeom(); syncInspector();
    return;
  }
  if (drag.kind === 'move') {
    if (drag.held) { if (Math.hypot(sx - drag.sx, sy - drag.sy) > 6) { const z = placedBy(drag.held); drag = null; freeEyes(); placedAsk(z); } return; }
    let dx = x - drag.x0, dy = y - drag.y0;
    if (e.shiftKey) { if (Math.abs(dx) > Math.abs(dy)) dy = 0; else dx = 0; }
    dx = snapV(dx, e); dy = snapV(dy, e);
    if (drag.ends && !e.altKey && !e.shiftKey) {   // through an eye, an end of what moves close to one of the rest: onto it, as in 3D
      let best = null;
      for (const m of drag.mine) { const hit = nearestEnd(drag.ends, m.x + dx, m.y + dy, 10 / ui.view.zoom); if (hit && (!best || hit.d < best.d)) best = { d: hit.d, by: [hit.e.x - m.x, hit.e.y - m.y] }; }
      if (best) [dx, dy] = best.by;
    }
    eachOf(drag.origs, (f, o, K) => moveBy(f, o, K, dx, dy));
    drag.changed = drag.changed || dx !== 0 || dy !== 0;
    markGeom(); syncInspector();
    return;
  }
  if (drag.kind === 'marquee') {
    marquee.x1 = x; marquee.y1 = y;
    const r = { x0: Math.min(marquee.x0, x), y0: Math.min(marquee.y0, y), x1: Math.max(marquee.x0, x), y1: Math.max(marquee.y0, y) };
    const s = new Set(drag.base), groups = new Set();
    for (const f of project.fixtures) {
      if (f.locked) continue;
      const b = shownBox(f);
      if (b.x1 >= r.x0 && b.x0 <= r.x1 && b.y1 >= r.y0 && b.y0 <= r.y1) { s.add(f.id); if (f.group != null) groups.add(f.group); }
    }
    if (groups.size) for (const f of project.fixtures) if (groups.has(f.group)) s.add(f.id);   // groups are taken whole
    ui.sel = s;
  }
}
function endDrag(e) {
  if (drag3) { up3(e, ...evPos(e)); return; }
  if (!drag) return;
  const d = drag; drag = null;
  cv.style.cursor = '';
  if (freeEyes() && d.changed) markGeom();
  if (d.kind === 'move' && !d.changed && e) clickPixel(hoverPixel(...toC(...evPos(e))));
  if (d.kind === 'create') {
    const f = d.moved ? draft : defaultFixtureAt(d.type, d.x0, d.y0);   // (a click without a drag: the usual size, its middle there)
    draft = null;
    if (d.pl) add3(...(d.moved ? [drawn3(d.type, d.pl, d.from.p, d.to.p, e), [d.from, d.to]] : usual3(d.type, d.pl, d.from.p)), d.pl);
    else { f.name = nextName(d.type); addFixture(f); toast(`${f.name} added: ${pixelCount(f)} pixels`); }
    if (d.type !== 'dot') setTool('select');   // dots are placed one after another, until Esc or another tool
  } else if (d.kind === 'handle' || d.kind === 'move' || d.kind === 'rotsel' || d.kind === 'scalesel' || d.kind === 'zoneMove' || d.kind === 'zoneSize') {
    // fixtures moved, turned or resized: the fixture list and the dock show nothing of that (zones: the dock does),
    // unless a fixture with its pitch locked got more or fewer pixels
    const counted = d.kind === 'handle' ? d.o.pixels !== d.f.pixels
      : d.kind === 'scalesel' && [...d.origs].some(([id, { o }]) => { const f = fxById(id); return f && o.pixels !== f.pixels; });
    if (d.changed && d.kind === 'handle' && d.K) stayIn(d.f, d.o);
    if (d.changed && d.kind === 'scalesel') eachOf(d.origs, (f, o, K) => { if (K) stayIn(f, o); });
    if (d.changed) { commit({ lists: d.kind === 'zoneMove' || d.kind === 'zoneSize' || counted }); renderRight(); }
  } else if (d.kind === 'zoneNew') {
    const r = zoneDraft; zoneDraft = null;
    if (r && r.w * ui.view.zoom >= 8 && r.h * ui.view.zoom >= 8) addZone(r);
    else if (!r && d.pick) selectZone(d.pick);
  } else if (d.kind === 'marquee') {
    marquee = null; onSelection();
  } else if (d.kind === 'pan' && d.button === 2 && !d.space && e.type === 'pointerup') {
    const [sx, sy] = evPos(e);
    if (Math.hypot(sx - d.sx, sy - d.sy) < 4) stageMenu(e, sx, sy);   // a right-click, not a right-drag
  }
}
// What was right-clicked on the stage: a zone (with the Zone tool), a fixture, or empty canvas
function stageMenu(e, sx, sy) {
  const [x, y] = toC(sx, sy);
  if (pathDraft || mappingLocked()) return;
  if (ui.tool === 'zone') { const z = hitZoneLabel(sx, sy) || hitZone(x, y); return z ? zoneMenu(e, z) : canvasMenu(e, x, y); }
  const f = hitFixture(x, y);
  if (f) return fixtureMenu(e, f, stagePick(f));
  canvasMenu(e, x, y);
}
function stageLeave() { if (!drag3) drawRest3(); if (!drag) { ui.hoverFx = null; ui.hoverPx = null; ui.cursor = null; hot3 = ''; redrawStage(); } }
function stageDouble(e) {
  if (pathDraft && !pathDraft.plane === !over3()) {   // a double-click on the last point ends the path: its second click added one more there
    dropPoint();
    if (pathDraft && pathDraft.pts.length >= 4) finishPath();
    return;
  }
  if (over3()) { dbl3(...evPos(e)); return; }
  if (ui.tool === 'zone') {
    const [sx, sy] = evPos(e), [x, y] = toC(sx, sy), z = hitZoneLabel(sx, sy) || hitZone(x, y);
    if (z) { selectZone(z); ui.rightTab = 'content'; renderRight(); }
    return;
  }
  if (ui.tool !== 'select') return;
  const hd = hitHandle(...evPos(e)), one = selected()[0];
  if (hd && one && one.type === 'path' && hd.id[0] === 'v') { toggleSmooth(one, +hd.id.slice(1)); return; }
  const [x, y] = toC(...evPos(e));
  const f = hitFixture(x, y);
  if (f) pickOne(f);
}
function stageWheel(e) {
  e.preventDefault();
  if (over3()) { wheel3(e); return; }
  const [sx, sy] = evPos(e);
  if (e.ctrlKey || Math.abs(e.deltaY) >= Math.abs(e.deltaX)) zoomAt(sx, sy, Math.exp(-e.deltaY * (e.ctrlKey ? 0.01 : 0.0015)));
  else { ui.view.x -= e.deltaX; }
}
// The last point of the path being drawn taken back
function dropPoint() {
  const d = pathDraft;
  d.pts.splice(-2); d.ctl.splice(-4); if (d.spots) d.spots.pop();
  if (!d.pts.length) pathDraft = null;
  redrawStage();
}
// The path being drawn becomes a fixture (a pen path keeps its curve handles), with about one pixel per 10 units
function pathFromDraft() {
  const d = pathDraft;
  if (d.plane || d.pl) { pathDraft = null; return pathIn3(d.plane ? d : pathSeen(d)); }
  const f = newFixture('path', { pts: d.pts.slice(), closed: !!d.closed });
  if (d.pen && d.ctl.some(v => v)) f.ctl = d.ctl.slice();
  f.pixels = drawnPixels(pathLength(f), 2, f.closed ? 0 : 1);
  pathDraft = null;
  addFixture(f);
  return f;
}
// A point of a path becomes smooth, with handles along the line through its neighbours (a third of the way to each),
// or, if it has handles, a corner again
function toggleSmooth(f, k) {
  if (f.each) return;
  const P = f.pts, n = P.length / 2, H = f.ctl ? f.ctl.slice() : new Array(n * 4).fill(0), o = snapshotGeom(f);
  if (H[4 * k] || H[4 * k + 1] || H[4 * k + 2] || H[4 * k + 3]) H.fill(0, 4 * k, 4 * k + 4);
  else {
    const prev = k > 0 ? k - 1 : f.closed ? n - 1 : -1, next = k < n - 1 ? k + 1 : f.closed ? 0 : -1;
    const x = P[2 * k], y = P[2 * k + 1], px = prev < 0 ? x : P[2 * prev], py = prev < 0 ? y : P[2 * prev + 1], nx = next < 0 ? x : P[2 * next], ny = next < 0 ? y : P[2 * next + 1];
    const tl = Math.hypot(nx - px, ny - py) || 1, tx = (nx - px) / tl, ty = (ny - py) / tl;
    const din = Math.hypot(x - px, y - py) / 3, dout = Math.hypot(nx - x, ny - y) / 3;
    H.splice(4 * k, 4, -tx * din, -ty * din, tx * dout, ty * dout);
  }
  if (H.some(v => v)) f.ctl = H; else delete f.ctl;
  stay3(f, o);
  markGeom(); commit(); renderRight();
}
function finishPath() {
  if (pathDraft && pathDraft.pts.length >= 4) { const three = pathDraft.plane || pathDraft.pl, f = pathFromDraft(); if (!three) toast(`${f.name} added: ${f.pixels} pixels`); }
  else pathDraft = null;
  setTool('select');
}
function setTool(t) {
  if (mappingLocked()) t = 'select';
  if (t === 'zone' && !shows2()) set3dView(false);   // (zones are drawn in 2D)
  if (pathDraft && t !== ui.tool) { if (pathDraft.pts.length >= 4) pathFromDraft(); else pathDraft = null; }
  // what is being dragged out with the tool before (Esc, or another one, meanwhile) is let go of
  if (drag && (drag.kind === 'create' || drag.kind === 'zoneNew')) drag = draft = zoneDraft = null;
  if (drag3 && drag3.kind === 'draw') drag3 = null;
  ui.tool = t;
  drawRest3();
  $$('#rail button').forEach(b => b.classList.toggle('on', b.dataset.tool === t));
  toolHint();
  cv.style.cursor = t === 'select' ? 'default' : 'crosshair';
  if (project && ui.rightTab === 'inspector') renderRight();
}
const HINTS2 = {
  line: 'Drag to draw a strip · Shift snaps to 45° · click for a default strip',
  matrix: 'Drag a rectangle · Shift for a square · click for a 16 × 16 default',
  circle: 'Drag from the centre outwards · click for a default ring',
  path: 'Click to add points · double-click or Enter to finish · Backspace removes a point · Esc cancels',
  pen: 'Click for a corner, drag for a curve · click the first point to close · double-click or Enter to finish · Backspace removes a point · Esc cancels',
  zone: 'Drag to draw a zone · click to select · drag a label to move, handles to resize · double-click to edit its layers',
};
// What the tool in hand does, at the foot of the stage: in the 2D, or in the 3D (three), where it also says on which plane
function toolHint(three = in3d()) {
  const el = $('#hint'), t = ui.tool, say = three && HINTS3[t] ? `${PLANES3[(plane3 || planeNow()).q]}: ${HINTS3[t]} · Alt + drag turns the view` : HINTS2[t] || '';
  if (el.textContent !== say) el.textContent = say;
  el.hidden = !say;
}

/* ---------- guide image ---------- */
function loadGuide() {
  guideImg = null;
  const src = project.guide && project.guide.src;
  $('#vGuide').parentElement.hidden = !src;   // (with no guide there is nothing to show or hide)
  if (src) { guideImg = new Image(); guideImg.src = lastGuide = src; }
}
async function setGuideFile(file) {
  const src = await new Promise((res, rej) => { const r = new FileReader(); r.onload = () => res(r.result); r.onerror = rej; r.readAsDataURL(file); });
  project.guide = { src, name: file.name };
  loadGuide(); ui.showGuide = true; $('#vGuide').checked = true;
  commit(); renderRight();
  toast('Guide image loaded: ' + file.name);
}
