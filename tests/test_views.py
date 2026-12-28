# The stage's three views and what is drawn in them: 2D, 3D or both side by side (their widths, the same LED in both, the view
# one works in); the 2D showing each fixture where its zone's mapping puts it (picked there, not moved nor drawn by hand, a window
# saying why with No mapping as the way out, on their way to a new one, the Zone tool showing the drawing); Wiring on the canvas, between
# the fixtures and not along a strip; the guide's icon with a guide only; the drawing tools in 3D (a strip joined to another and
# straight up, a circle, a matrix on the floor, a curve whose plane stays while the view turns, a path, dots, Esc halfway, each lit by the
# zone picked); a curve's points, a matrix's corner, a circle's edge and a path's point dragged in 3D; a double-click ending a path.
import base64, json, math, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8341
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:500] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)

# rings round a column in space, drawn by hand as a pyramid, and four posts across it
RIG = """() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Rings'), replacer))); ui.seen3 = true; ui.showLabels = true; const n = 6, R = 300, list = [];
  for (let q = 0; q < 4; q++) for (let i = 0; i < n; i++) { const a = (i + .5) / n * 2 * Math.PI, k = q * n + i;
    const f = newFixture('circle', { id: 'R' + k, name: 'Ring ' + (k + 1), cx: 0, cy: 0, r: 42, pixels: 48 }); f.t3 = { x: r3(R * Math.sin(a)), y: (1.5 - q) * 200, z: r3(R * Math.cos(a)), rx: 0, ry: r3(a * 180 / Math.PI), rz: 0 }; list.push(f); }
  let k = 0; [3, 5, 7, 9].forEach((m, row) => { for (let i = 0; i < m; i++, k++) { list[k].cx = 500 + (i - (m - 1) / 2) * 104; list[k].cy = 320 + (row - 1.5) * 108; } });
  for (let i = 0; i < 4; i++) list.push(newFixture('line', { id: 'P' + i, name: 'Post ' + (i + 1), x1: 60 + 60 * i, y1: 40, x2: 60 + 60 * i, y2: 120, pixels: 40, a3: [300 * Math.cos(i * 1.571), -400, 300 * Math.sin(i * 1.571)], b3: [300 * Math.cos(i * 1.571 + 1), 400, 300 * Math.sin(i * 1.571 + 1)] }));
  project.fixtures = list; project.zones[0].layers = [newLayer('b-rainbow')]; markGeom(); rebuildGeometry(); commit(); ui.sel.clear(); onSelection(); set3dView(false); ui.rightTab = 'inspector'; showRight(true); renderRight(); }"""
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 860})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate; wait = lambda ms=150: pg.wait_for_timeout(ms)
    # what the stage shows, by its three buttons
    on = lambda: ev("$$('#views .on').map(b => b.dataset.view).join()"); show = lambda v: (pg.click(f'#views [data-view="{v}"]'), wait(250))
    said = lambda: ev("$$('.toast').map(t => t.textContent).join(' | ')"); hush = lambda: ev("$$('.toast').forEach(t => t.click())")
    heads = lambda: [h.lower() for h in pg.locator('#rightBody .sec h3').all_inner_texts()]
    # where a fixture's i-th LED is on screen: on the 2D where it is shown, on the 3D
    on2 = lambda i, k=0: ev("([i, k]) => { const r = PANES[0].cv.getBoundingClientRect(), P = shownAt(fxById(i)), [x, y] = toS(P[2 * k], P[2 * k + 1]); return [r.left + x, r.top + y]; }", [i, k])
    on3 = lambda i, k=0: ev("([i, k]) => { const r = pane3().cv.getBoundingClientRect(), s = pick3.find(s => s.f.id === i); return [r.left + s.sp[2 * k], r.top + s.sp[2 * k + 1]]; }", [i, k])
    def drag(a, b, keys=(), steps=4):
        pg.mouse.move(*a); pg.mouse.down(); [pg.keyboard.down(k) for k in keys]; pg.mouse.move(*b, steps=steps); pg.mouse.up(); [pg.keyboard.up(k) for k in keys]; wait()

    # ---- 1. three views, one at a time
    ev(RIG); wait(300); one = ev("PANES[0].w"); a = [on()]
    for v in ('3d', 'both', 'both', '2d', '3d', '2d'): show(v); a.append([on(), ev("ui.view3")])
    check("2D, both side by side or 3D on the stage bar, one of the three on", a == ['2d', ['3d', True], ['both', 'both'], ['both', 'both'], ['2d', False], ['3d', True], ['2d', False]] and ev("$$('#views button').map(b => b.getAttribute('aria-pressed')).join()") == 'true,false,false', a)
    show('both')
    w = ev("[PANES[0].w, PANES[1].w, stageEl.getBoundingClientRect().width]"); check("both: half each, on two canvases", abs(w[0] - w[1]) <= 1 and abs(w[0] + w[1] - w[2]) <= 1 and w[2] == one, [w, one])
    drawn = lambda: ev("() => { drawView(); return PANES.map(p => { const d = p.ctx.getImageData(0, 0, p.cv.width, p.cv.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (Math.max(d[i], d[i + 1], d[i + 2]) > 150) n++; return n; }); }")
    d = drawn(); check("both drawn: the canvas and the rig", min(d) > 300, d)
    fits = "(() => { const F = fitOf2(); return ['zoom', 'x', 'y'].every(k => Math.abs(F[k] - ui.view[k]) < 0.01); })()"; check("the whole canvas in view in its half", ev(fits))
    b = pg.locator('#paneGrip').bounding_box(); drag((b['x'] + 4, b['y'] + 200), (b['x'] + 154, b['y'] + 200)); w = ev("[PANES[0].w, PANES[1].w, ui.split]")
    check("the line between them dragged: more room for the 2D, all of the canvas still in view", abs(w[0] - one / 2 - 150) <= 3 and ev(fits) and not ev("stageHeld"), w)
    ev("() => { zoomAt(200, 200, 2); }"); m0 = ev("toC(PANES[0].w / 2, 0)[0]"); pg.mouse.dblclick(b['x'] + 154, b['y'] + 200); wait(250); m1 = ev("toC(PANES[0].w / 2, 0)[0]")
    check("a double-click on it: half each; zoomed in, what is in the middle stays there", ev("ui.split") == .5 and abs(m0 - m1) < 1, [m0, m1])
    ev("() => { set3dView(false); fitView(); ui.view.zoom *= .8; ui.view.x += 9; redrawStage(); }"); wait(250); z0 = ev("ui.view.zoom"); show('both'); a = ev(fits); pg.set_viewport_size({"width": 1180, "height": 700}); wait(300); b = ev(fits); ev("() => { ui.view.zoom *= .7; redrawStage(); }"); wait(250); c = ev(fits); pg.set_viewport_size({"width": 1440, "height": 860}); wait(300)
    check("a canvas all in view stays so when the 3D comes beside it or the window gets smaller; zoomed out by hand it stays", a and b and not c and ev(fits), [z0, a, b, c])
    ev("() => { cam3().dist *= 3; }"); pg.mouse.move(700, 300); pg.keyboard.press('f'); wait(); check("F: both in view", ev(fits) and ev("Math.abs(cam3().dist - whole3().dist) < 1"))
    show('3d'); a = ev("[shows2(), PANES[0].w, $('#view3').offsetWidth]"); show('both'); pg.reload(); pg.wait_for_function("window.olm && olm.bridge.connected"); wait(400)
    check("3D alone has all of the stage; side by side is kept on this computer", a == [False, one, 0] and ev("sideBySide()"), a)

    # ---- 2. the same LED in both; the one worked in
    ev(RIG); ev("set3dView('both')"); wait(400); x = on3('P1', 6); pg.mouse.move(x[0] - 1, x[1]); pg.mouse.move(*x); wait()
    k = ev("[ui.hoverPx.f.id, ui.hoverPx.i, inPane(PANES[0], pixelMarks).map(m => m.f.id + ':' + m.i), inPane(PANES[1], pixelMarks).length]"); check("an LED pointed at in 3D is marked in the 2D", k[0] == 'P1' and k[2] == [f'P1:{k[1]}'] and k[3] == 0, k)
    pg.mouse.move(*on2('R2', 5)); wait(); k = ev("[ui.hoverPx.f.id, ui.hoverPx.i, inPane(PANES[1], pixelMarks).map(m => m.f.id + ':' + m.i), inPane(PANES[0], pixelMarks).length]"); check("and the other way round", k[0] == 'R2' and k[2] == [f'R2:{k[1]}'] and k[3] == 0, k)
    pg.mouse.click(*on2('P0', 20)); wait(); h2 = heads(); pg.mouse.click(*on3('P0', 20)); wait(); h3 = heads()
    check("the Inspector goes by the view clicked: the drawing in the 2D, the place in space in the 3D", ev("[...ui.sel].join()") == 'P0' and 'geometry' in h2 and 'arrange' in h2 and 'in space' in h3 and 'geometry' not in h3, [h2, h3])
    was = ev("[fxById('P0').x1, fxById('P0').a3[0]]"); pg.keyboard.press('ArrowRight'); wait(); a = ev("[fxById('P0').x1, fxById('P0').a3[0]]"); pg.mouse.click(*on2('P0', 20)); pg.keyboard.press('ArrowRight'); wait(); c = ev("[fxById('P0').x1, fxById('P0').a3[0]]")
    check("so do the arrow keys", a == [was[0], was[1] + 1] and c == [was[0] + 1, was[1] + 1], [was, a, c])
    pg.mouse.click(*on3('P0', 20), button='right'); wait(); m3 = pg.locator('.menu').inner_text(); pg.keyboard.press('Escape'); pg.mouse.click(*on2('P0', 20), button='right'); wait(); m2 = pg.locator('.menu').inner_text(); pg.keyboard.press('Escape')
    check("and a right-click: what lies over what, and zones, are the 2D's", 'Bring to front' in m2 and 'Bring to front' not in m3)

    # ---- 3. the 2D follows the mapping
    ev(RIG); ev("() => { ui.rightTab = 'content'; set3dView('both'); }"); wait(300); D0 = ev("JSON.stringify(project.fixtures.map(f => [f.cx, f.cy, f.x1, f.y1, f.x2, f.y2]))")
    pg.select_option('#mapping', 'cylinder'); way = ev("() => new Promise(r => { const t0 = performance.now(), look = () => { const f = fxById('R0'), a = f._pts[0], b = f._at[0], v = f._fly && f._fly[0]; if (v > Math.min(a, b) + 1 && v < Math.max(a, b) - 1) r([a, v, b]); else if (performance.now() - t0 < 2000) requestAnimationFrame(look); else r(null); }; look(); })"); pg.mouse.move(700, 250); wait(700)
    check("a mapping chosen: they travel there, from where they are drawn", way and min(way[0], way[2]) < way[1] < max(way[0], way[2]) and not ev("project.fixtures.some(f => f._fly)"), way)
    same = "project.fixtures.every(f => { const P = placesIn(project.zones[0], f), A = shownAt(f); return A !== f._pts && P.every((v, i) => Math.abs(v - A[i]) < 0.01); })"
    check("each LED shown just where it takes its colour, the drawing left as it is", ev(same) and ev("JSON.stringify(project.fixtures.map(f => [f.cx, f.cy, f.x1, f.y1, f.x2, f.y2]))") == D0)
    # what is under an LED on the canvas is what it sends (the posts cross the picture)
    ok = ev("""() => { const c = document.createElement('canvas'); c.width = 1000; c.height = 640; const x = c.getContext('2d', { willReadFrequently: true }); project.zones[0].layers[0].params['b-rainbow'] = { speed: 0 }; return new Promise(r => setTimeout(() => { drawView(); x.drawImage(mixer.canvas, 0, 0); let bad = 0, n = 0;
      for (const id of ['P0', 'P2', 'R7']) { const f = fxById(id), A = shownAt(f); for (let i = 0; i < f._n; i++) { const d = x.getImageData(Math.floor(A[2 * i]), Math.floor(A[2 * i + 1]), 1, 1).data; n++; if (Math.max(...[0, 1, 2].map(k => Math.abs(d[k] - f._col[3 * i + k]))) > 12) bad++; } } r([bad, n]); }, 500)); }""")
    check("what shows under an LED is what it sends", ok[0] == 0 and ok[1] == 128, ok)
    line = ev("() => { const f = fxById('P3'); return [jump2(f._at) < 1000, lineOf2(f) instanceof Path2D]; }"); check("its line is broken where the mapping goes over its seam", line == [True, True], line)
    # by hand there: nothing moves, a window says why and gives the way out
    where = lambda: ev("JSON.stringify(project.fixtures.map(f => [f.cx, f.cy, f.x1, f.y1, f.x2, f.y2]))"); box = lambda: pg.locator('.modal').inner_text() if pg.locator('.modal').count() else ''; shut = lambda: (pg.keyboard.press('Escape'), wait())
    c = on2('R9', 3); pg.mouse.click(*c); wait(); sel = ev("[...ui.sel].join()"); drag(c, (c[0] + 4, c[1] + 2)); none = box(); pg.mouse.move(*c); pg.mouse.down(); pg.mouse.move(c[0] + 60, c[1] + 40, steps=6); wait(); held = box(); pg.mouse.up(); wait()
    check("picked where it is shown; dragged, it stays and a window says why, there still once let go", sel == 'R9' and where() == D0 and none == '' and held == box() and 'Zone 1 has the Cylinder mapping' in held and 'With Flat' in held and pg.locator('.modal').count() == 1, [sel, none, held, box()])
    shut(); a = [pg.locator('.modal').count(), ev("spaceOf(project.zones[0]).map")]; pg.keyboard.press('ArrowLeft'); wait(); b = box(); shut(); check("Cancel leaves it all; the arrow keys say it too", a == [0, 'cylinder'] and 'Placed by its mapping' in b and where() == D0, [a, b]); check("no frame nor handles to turn or resize it there", ev("inPane(PANES[0], () => selHandles().length)") == 0)
    pg.keyboard.press('r'); wait(); b = box(); shut(); check("and R, to turn it", 'Placed by its mapping' in b and where() == D0 and ev("(fxById('R9').rot || 0)") == 0, b)
    n = ev("project.fixtures.length"); pg.keyboard.press('l'); drag(on2('R0'), on2('R5')); b = box(); shut(); check("nothing is drawn by hand there either, and it says so", ev("project.fixtures.length") == n and 'Zone 1 has the Cylinder mapping' in b, b); ev("setTool('select')")
    x, y = ev("() => { const r = PANES[0].cv.getBoundingClientRect(), [x, y] = toS(500, 5); return [r.left + x, r.top + y]; }"); pg.mouse.click(x, y, button='right'); wait(); pg.locator('.menu button', has_text='Add a strip here').click(); wait(); b = box(); shut(); check("nor added from the menu there", ev("project.fixtures.length") == n and 'Placed by its mapping' in b, b)
    drag(c, (c[0] + 60, c[1] + 40)); h0 = ev("hist.idx"); pg.click(".modal button:has-text('Use Flat')"); wait(700); at3 = lambda: ev("(() => { const t = fxById('R9').t3; return [t.x, t.y, t.z]; })()"); a = [ev("[spaceOf(project.zones[0]).map, spaceOf(project.zones[0]).axis]"), pg.locator('.modal').count(), 'arrange' in heads() and 'in space' not in heads(), ev("hist.idx") - h0]; ev("ui.snap = false"); d = at3(); z = ev("ui.view.zoom * eyeOf(project.zones[0]).s"); c = on2('R9', 3); drag(c, (c[0] + 60, c[1] + 40)); b = at3()
    check("Use Flat: as they look from the front, its Inspector with what the canvas has, one step of undo; from then on moved by hand, in space, as deep as it was", a == [['flat', 'z'], 0, True, 1] and abs(b[0] - d[0] - 60 / z) < 1 and abs(b[1] - d[1] + 40 / z) < 1 and b[2] == d[2] and where() == D0 and pg.locator('.modal').count() == 0, [a, b, d, z])
    ev("undo(); undo(); ui.snap = true"); wait(700); check("undone, the mapping back", ev("spaceOf(project.zones[0]).map") == 'cylinder' and where() == D0 and ev(same))
    ev("() => { ui.sel = new Set(['R9']); onSelection(); }"); pg.mouse.click(*on3('R9', 3)); wait(); y0 = ev("fxById('R9').t3.x"); pg.keyboard.press('ArrowRight'); wait(); check("in the 3D it is moved as ever", ev("fxById('R9').t3.x") == y0 + 1 and pg.locator('.modal').count() == 0, [y0, ev("fxById('R9').t3.x")]); ev("undo()"); wait(500)
    pg.mouse.move(700, 300); pg.keyboard.press('z'); wait(600); a = ev("project.fixtures.every(f => shownAt(f) === f._pts)"); pg.keyboard.press('v'); wait(600); check("with the Zone tool, which is about the drawing, each where it is drawn; then back", a and ev(same))
    g = ev("() => { const z = project.zones[0]; ui.zone = z.id; const L = newLayer('b-fxchase'); z.layers.push(L); freshLayout(); const r = project.fixtures.every(f => shownAt(f).every((v, i) => Math.abs(v - spaceMap(z).get(f)[i]) < 0.01)); z.layers.pop(); return r; }"); check("content by fixture moves none of them", g)
    ev("() => { setSpace({ map: 'flat', axis: 'z' }, addZone({ x: 0, y: 610, w: 30, h: 28 })); }"); wait(700); c = on2('R9', 3); drag(c, (c[0] + 60, c[1] + 40)); b = box(); shut()
    check("that window lets go of the picture of a Flat zone beside it too", 'Zone 1 has the Cylinder mapping' in b and ev("project.zones.map(z => !!z._held)") == [False, False], [b, ev("project.zones.map(z => !!z._held)")])

    # ---- 3b. Wiring on the canvas: where data comes in and the cables from one fixture to the next, no line along a strip
    ev("""() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Wires'), replacer))); project.fixtures = [newFixture('line', { id: 'A', x1: 100, y1: 100, x2: 400, y2: 100, pixels: 20 }), newFixture('line', { id: 'B', x1: 500, y1: 200, x2: 800, y2: 200, pixels: 20 }),
      newFixture('circle', { id: 'C', cx: 250, cy: 400, r: 90, pixels: 30 }), newFixture('path', { id: 'P', pts: [500, 300, 700, 340, 900, 300], pixels: 30 }), newFixture('matrix', { id: 'M', cx: 700, cy: 500, w: 200, h: 100, cols: 10, rows: 5 }), newFixture('path', { id: 'E', each: true, pts: [60, 560, 90, 600, 120, 560, 150, 600] })];
      project.controllers = [newController({ id: 'k', outputs: 1, chains: [['A', 'B', 'C', 'P', 'M', 'E']] })]; markGeom(); markPatch(); commit(); ui.showContent = false; set3dView(false); fitView(); }"""); wait(300)
    # what is drawn over the LEDs of each: every line with a stretch from one of its pixels to the next, and the cables
    lines = lambda: ev("""() => { drawView(); const ctx = PANES[0].ctx, P = project.fixtures.map(f => { const S = shownAt(f), n = f._n; return [f.id, Array.from({ length: n }, (_, i) => toS(S[2 * i], S[2 * i + 1]))]; }), along = new Set(), out = []; let path = [], dash = [];
      const real = { b: ctx.beginPath, m: ctx.moveTo, l: ctx.lineTo, s: ctx.stroke, d: ctx.setLineDash }, near = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]) < .5;
      ctx.beginPath = function () { path = []; real.b.call(this); }; ctx.moveTo = function (x, y) { path.push([x, y, 1]); real.m.call(this, x, y); }; ctx.lineTo = function (x, y) { path.push([x, y]); real.l.call(this, x, y); }; ctx.setLineDash = function (d) { dash = d; real.d.call(this, d); };
      ctx.stroke = function (p) { if (!p) for (let i = 1; i < path.length; i++) if (!path[i][2]) { if (dash.length) out.push(path[i]); for (const [id, S] of P) if (S.some((a, k) => k && near(a, path[i]) && near(S[k - 1], path[i - 1]))) along.add(id); } return p ? real.s.call(this, p) : real.s.call(this); };
      try { drawView(); } finally { for (const k of ['beginPath', 'moveTo', 'lineTo', 'stroke', 'setLineDash']) delete ctx[k]; } return [[...along].sort().join(''), out.length]; }""")
    ev("() => { ui.showWiring = false; ui.sel.clear(); onSelection(); }"); off = lines(); ev("() => { ui.showWiring = true; redrawStage(); }"); on_ = lines(); ev("() => { ui.sel = new Set(project.fixtures.map(f => f.id)); onSelection(); }"); picked = lines()
    ev("() => { ui.showWiring = false; redrawStage(); }"); plain = lines()
    check("Wiring: a line through a matrix, whose way isn't plain to see; none along a strip, a circle or a path, picked or not (points of a list have theirs anyway)", off[0] == plain[0] == 'E' and on_[0] == picked[0] == 'EM', [off, on_, picked, plain])
    check("and the cables from each fixture to the next", on_[1] >= off[1] + 5, [off, on_]); ev("() => { ui.showContent = true; ui.sel.clear(); onSelection(); }")
    # ---- 3c. the guide's icon on the stage bar: only while there is a guide
    icon = lambda: ev("[$('#vGuide').closest('label').offsetWidth > 0, !!guideImg]"); PIC = 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
    a = [icon()]; tmp = tempfile.mkdtemp(); open(os.path.join(tmp, 'plan.png'), 'wb').write(base64.b64decode(PIC.split(',')[1])); pg.set_input_files('#fileGuide', os.path.join(tmp, 'plan.png')); wait(400); a.append(icon())
    ev("() => { ui.rightTab = 'settings'; renderRight(); }"); pg.click("button:has-text('Remove guide')"); wait(); a.append(icon()); ev("undo()"); wait(); a.append(icon()); ev("redo()"); wait(); a.append(icon()); ev("undo()"); ev("() => { fxById('A').x1 = 120; markGeom(); commit(); undo(); }"); wait(); a.append(icon()); ev(RIG); wait(); a.append(icon())
    check("the guide's icon: none with no guide image, there with one, gone with it, back with an undo, picture and all", a == [[False, False], [True, True], [False, False], [True, True], [False, False], [True, True], [False, False]], a)

    # ---- 4. the tools in 3D
    fresh = lambda: (ev("() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Draw'), replacer))); ui.seen3 = true; ui.snap = true; project.zones[0].layers = [newLayer('b-solid')]; set3dView(true); VIEW('angle'); fit3d(); }"), wait(400))
    ev("() => { window.VIEW = v => { const [yaw, pitch] = v === 'angle' ? [-35, 25] : CAM_VIEWS[v].at; flight3++; Object.assign(cam3(), { yaw, pitch, deep: 1 }); redrawStage(); }; }")
    to = lambda p: ev("p => { const C = cam3(), r = pane3().cv.getBoundingClientRect(), [x, y] = inPane(pane3(), () => proj3(C, camM(C), p)); return [r.left + x, r.top + y]; }", p)
    last = lambda: ev("() => { const f = project.fixtures[project.fixtures.length - 1]; return f && Object.assign(JSON.parse(JSON.stringify(f, replacer)), { n: f._n, lo: bounds3([f]).lo.map(Math.round), hi: bounds3([f]).hi.map(Math.round), inside: f._pts.every((v, i) => v >= 0 && v <= (i % 2 ? project.settings.compH : project.settings.compW)) }); }")
    near = lambda a, b, t=.01: all(abs(x - y) <= t for x, y in zip(a, b))
    fresh(); pg.keyboard.press('l'); drag(to([-100, 0, 0]), to([100, 0, 0])); f = last()
    check("a strip dragged at an angle lies on the plane that faces the view most, on the grid", f['type'] == 'line' and f['a3'] == [-100, 0, 0] and f['b3'] == [100, 0, 0] and f['pixels'] == 21, [f['a3'], f['b3']])
    check("on the canvas as large, where it is there from the front; selected, with its arrows; the tool put down", [f['x1'], f['y1'], f['x2'], f['y2']] == [400, 320, 600, 320] and ev("[...ui.sel].length === 1 && handles3.length > 3 && ui.tool === 'select'"), f)
    pg.keyboard.press('l'); a = to([100, 0, 0]); drag((a[0] + 5, a[1] - 4), to([100, 150, 0]), ['Shift']); f = last(); check("begun near its end it starts just there; with Shift straight up", f['a3'] == [100, 0, 0] and f['b3'] == [100, 150, 0] and [f['x1'], f['y1'], f['x2'], f['y2']] == [600, 320, 600, 170], [f['a3'], f['b3']])
    pg.keyboard.press('l'); drag(to([100, 0, 0]), to([100, 0, -200]), ['Shift']); f = last(); check("or back, drawn up and to the right on the canvas, from where the other one ends", f['a3'] == [100, 0, 0] and f['b3'][:2] == [100, 0] and abs(f['b3'][2] + 200) <= 10 and [f['x1'], f['y1']] == [600, 320] and f['x2'] > 660 and f['y2'] < 285, [f['b3'], f['x2'], f['y2']])
    ev("undo()"); wait(); check("one step of undo each", ev("project.fixtures.length") == 2)
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('c'); drag(to([0, 0, 0]), to([60, 0, 0])); f = last(); check("a circle from its middle, on the front", f['type'] == 'circle' and abs(f['r'] - 60) < .01 and near([f['t3'][k] for k in ('x', 'y', 'z', 'rx', 'ry', 'rz')], [0, 0, 0, 0, 0, 0]) and f['lo'] == [-60, -60, 0] and f['hi'] == [60, 60, 0], f['t3'])
    ev("ui.sel.clear(); onSelection()"); pg.click('#views3 [data-v=top]'); wait(400); pg.keyboard.press('m'); wait(); hint = pg.inner_text('#hint'); drag(to([-100, 0, -100]), to([0, 0, -40])); f = last(); low = ev("floor3.y")
    check("from above, a matrix lies on the floor, where it was before anything was drawn", low == -200 and 'On the floor' in hint and f['type'] == 'matrix' and [f['w'], f['h']] == [100, 60] and abs(f['t3']['y'] - low) < .01 and f['lo'][1] == f['hi'][1] == round(low) and f['lo'][0] > -100 and f['hi'][2] < -40, [hint, f['t3'], low])
    first = ev("Array.from(fxById(project.fixtures[project.fixtures.length - 1].id)._p3.slice(0, 3))"); check("its first pixel at the back left, as seen from there", first[0] < -90 and first[2] < -90, first)
    # a curve: its points on one plane, however the view turns meanwhile
    ev("ui.sel.clear(); onSelection()"); ev("VIEW('angle')"); wait(400); pg.keyboard.press('n')
    for p, h in (([-150, -50, 0], [-120, 0, 0]), ([0, 50, 0], [60, 50, 0])): a = to(p); b = to(h); pg.mouse.move(*a); pg.mouse.down(); pg.mouse.move(*b, steps=3); pg.mouse.up()
    y0 = ev("cam3().yaw"); pg.keyboard.down('Alt'); a = to([150, 150, 0]); pg.mouse.move(*a); pg.mouse.down(); pg.mouse.move(a[0] - 60, a[1] - 20, steps=4); pg.mouse.up(); pg.keyboard.up('Alt'); y1 = ev("cam3().yaw"); mid = ev("[pathDraft.pts.length / 2, project.fixtures.length]")
    a = to([150, -50, 0]); pg.mouse.dblclick(*a); wait(200); f = last()
    check("a curve half drawn: Alt turns the view and adds nothing to it", abs(y1 - y0) > 10 and mid == [2, 4], [y0, y1, mid])
    check("ended by a double-click: three points, its handles, all on the plane it was begun on", f['type'] == 'path' and len(f['pts']) == 6 and any(f['ctl']) and f['lo'][2] == f['hi'][2] == 0 and f['lo'][0] == -150 and f['hi'][0] >= 150 and ev("ui.tool") == 'select', [f.get('pts'), f['lo'], f['hi']])
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('p'); e = to([100, 150, 0])
    for p in (to([-60, 100, 0]), e): pg.mouse.click(*p); wait(350)
    pg.keyboard.down('Shift'); pg.mouse.click(*to([100, 150, 120])); pg.keyboard.up('Shift'); wait(350); n = ev("project.fixtures.length"); pg.keyboard.press('Backspace'); a = ev("pathDraft.spots.length"); pg.mouse.click(*e); wait(350); pg.keyboard.press('Backspace'); pg.keyboard.down('Shift'); pg.mouse.click(*to([100, 150, 120])); pg.keyboard.up('Shift'); pg.keyboard.press('Enter'); wait(200); f = last()
    check("a path goes through places in space, onto an end and off along Z; Backspace takes the last back, Enter ends it", a == 2 and len(f['p3']) == 9 and f['p3'][3:6] == [100, 150, 0] and f['p3'][6:8] == [100, 150] and abs(f['p3'][8] - 120) <= 10, f.get('p3'))
    pg.keyboard.press('d'); n = ev("project.fixtures.length"); pg.mouse.click(*to([-150, 100, 0])); pg.mouse.click(*to([-150, 140, 0])); wait(); a = ev("[project.fixtures.length, ui.tool]"); pg.keyboard.press('Escape'); check("dots one after another", a == [n + 2, 'dot'])
    pg.keyboard.press('l'); pg.mouse.click(*to([0, -100, 0])); wait(); f = last(); check("a click without a drag: a strip of the usual length there", abs(f['a3'][0] - f['b3'][0]) == 200 and abs(f['a3'][1] - f['b3'][1]) < .01, [f['a3'], f['b3']])
    wait(300); check("every one drawn inside the zone picked, and lit by it", ev("project.fixtures.every(f => f._pts.every((v, i) => v >= 0 && v <= (i % 2 ? 640 : 1000)) && f._col.some(v => v > 100))"), ev("project.fixtures.map(f => [f.name, Math.max(...f._col)])"))
    # Esc, or another tool, while one is being dragged out: it is let go of, there and on the canvas
    left = []
    for three, tools in ((True, 'lmc'), (False, 'lmcz')):
        ev("on => { set3dView(on); fitAll(); }", three); wait(300)
        for t in tools:
            for k in ('Escape', 'v'):
                n = ev("[project.fixtures.length, project.zones.length]"); pg.mouse.move(640, 300); pg.keyboard.press(t); pg.mouse.down(); pg.mouse.move(700, 340, steps=3); pg.keyboard.press(k); pg.mouse.move(740, 380, steps=3); pg.mouse.up(); wait(40)
                now = ev("[[project.fixtures.length, project.zones.length], ui.tool, !drag && !drag3 && !draft && !draft3 && !zoneDraft]")
                if now != [n, 'select', True]: left.append([three, t, k, n, now])
    ev("() => { set3dView(true); fit3d(); }"); wait(300); check("Esc or another tool while one is being drawn: nothing added, in 3D or in 2D", not left, left or '')
    # very far out, or in, each has a number of pixels one can work with
    big = []
    for t in 'mclp':
        ev("() => { Object.assign(cam3(), { dist: 400000 }); redrawStage(); }"); wait(100); pg.mouse.move(900, 300); pg.keyboard.press(t); drag((900, 300), (1100, 420)); pg.mouse.dblclick(960, 520) if t == 'p' else None; wait(100); pg.keyboard.press('Escape'); big.append(ev("(() => { const f = project.fixtures[project.fixtures.length - 1]; return [f.type, f._n || pixelCount(f), Math.round(Math.max(...bounds3([f]).size))]; })()"))
    ev("() => { for (let i = 0; i < 4; i++) undo(); fit3d(); }"); wait(200)
    check("drawn very far out, thousands of units long: 20,000 pixels at most", [b[0] for b in big] == ['matrix', 'circle', 'line', 'path'] and all(b[1] <= 20000 and b[2] > 50000 for b in big), big)
    ev("() => { fresh2 = addZone({ x: 700, y: 400, w: 200, h: 150 }); setTool('select'); set3dView(true); fit3d(); }"); wait(300); pg.keyboard.press('l'); drag(to([-100, 120, 0]), to([100, 120, 0])); f = last(); check("with another zone picked, its drawing goes there", 700 <= min(f['x1'], f['x2']) and max(f['x1'], f['x2']) <= 900 and 400 <= f['y1'] <= 550, [f['x1'], f['y1'], f['x2'], f['y2']])
    # side by side: the tool draws where it is pressed; a path begun in one goes on there
    ev("() => { set3dView('both'); fitAll(); }"); wait(300); pg.keyboard.press('l'); a, b = ev("[toS(100, 600), toS(300, 600)].map(([x, y]) => { const r = PANES[0].cv.getBoundingClientRect(); return [r.left + x, r.top + y]; })"); drag(a, b); f = last(); check("side by side, a strip drawn on the canvas is the canvas's", 'a3' not in f and near([f['x1'], f['x2']], [100, 300], 15), f)
    pg.keyboard.press('p'); pg.mouse.click(*to([0, 0, 0])); wait(350); pg.mouse.click(*a); wait(350); c = ev("pathDraft.spots.length"); pg.mouse.click(*to([50, 50, 0])); pg.keyboard.press('Enter'); wait(); check("a path begun in the 3D goes on there", c == 1 and len(last()['p3']) == 6, c)

    # ---- 5. parts of one dragged in 3D, the rest staying where it is
    ev("""() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Pts'), replacer))); ui.seen3 = true; project.zones[0].layers = [newLayer('b-solid')];
      const side = { q: 0, n: [1, 0, 0], u: [0, 0, -1], v: [0, 1, 0], at: 150 }, front = { q: 2, n: [0, 0, 1], u: [1, 0, 0], v: [0, 1, 0], at: -100 };
      project.fixtures = [stand3(newFixture('path', { id: 'C', pts: [300, 300, 450, 200, 600, 320], ctl: [0, 0, 40, -60, -60, 0, 60, 0, -40, -40, 0, 0], pixels: 50 }), side), stand3(newFixture('matrix', { id: 'M', cx: 400, cy: 480, w: 200, h: 100, cols: 20, rows: 10 }), front),
        newFixture('circle', { id: 'R', cx: 700, cy: 450, r: 120, pixels: 60 }), newFixture('path', { id: 'P', pts: [200, 100, 300, 60, 400, 100], p3: [-300, 200, 0, -100, 260, 100, 300, 200, 0], pixels: 30 })];
      markGeom(); commit(); set3dView(true); VIEW('angle'); ui.showLabels = false; }"""); wait(500)
    st = lambda i: ev("i => { const f = fxById(i), P = Array.from(f._p3), n = P.length; return { a: P.slice(0, 3), b: P.slice(n - 3), w: f.w, h: f.h, r: f.r, t: f.t3, p3: f.p3, ctl: f.ctl, pts: f.pts }; }", i)
    def grab(i, which, dx, dy, keys=()):
        ev("i => { ui.sel = new Set([i]); onSelection(); fit3d(); }", i); ev("() => { const b = bounds3(selected()); Object.assign(cam3(), { t: b.c, dist: 3 * Math.max(...b.size, 100) }); redrawStage(); }"); wait(200)
        at = ev("js => { const r = pane3().cv.getBoundingClientRect(), h = handles3.filter(h => h.kind === 'point').find((0, eval)(js)); return h && [r.left + h.x, r.top + h.y]; }", which)
        if at: drag(at, (at[0] + dx, at[1] + dy), keys)
        return at
    a = st('C'); grab('C', "h => h.hd && h.hd.id === 'v2'", 30, 40); b = st('C'); check("a curve's last point: it moves on the curve's own plane, the first stays", near(a['a'], b['a'], .05) and math.dist(a['b'], b['b']) > 20 and abs(b['b'][0] - 150) < .01, [a['a'], b['a'], a['b'], b['b']])
    grab('C', "h => h.hd && h.hd.id === 'o1'", 25, 30); c = st('C'); H = c['ctl']; check("a point's handle: the other one turns with it, both ends stay", near(c['a'], b['a'], .05) and near(c['b'], b['b'], .05) and H[6:8] != [60, 0] and abs(H[4] * H[7] - H[5] * H[6]) < 1, H)
    at = grab('C', "h => h.hd && h.hd.id === 'v1'", 0, 0); pg.mouse.dblclick(*at); wait(200); d = st('C'); check("a double-click on a point: a corner, the rest where it was", not any(d['ctl'][4:8]) and near(d['a'], c['a'], .05) and near(d['b'], c['b'], .05), d['ctl'])
    corner = lambda: ev("() => { const f = fxById('M'); return placeOf3(f, f.cx - f.w / 2, f.cy - f.h / 2); }"); a, c0 = st('M'), corner(); grab('M', "h => h.hd && h.hd.id === 'k2'", 40, 30); b, c1 = st('M'), corner(); check("a matrix's corner: larger, the opposite corner staying, on its plane", b['w'] > a['w'] and b['h'] > a['h'] and near(c0, c1, .05) and abs(b['t']['z'] + 100) < .01, [a['w'], b['w'], c0, c1])
    a = st('R'); at = grab('R', "h => h.hd", 40, 0); b = st('R'); check("a circle's edge: its radius, its middle staying", at and abs(b['r'] - a['r']) > 5 and near([b['t'][k] for k in 'xyz'], [200, -130, 0], .05), [a['r'], b['r'], b['t']])
    a = st('P'); at = grab('P', "h => h.i === 2", 0, -60, ['Shift']); b = st('P'); check("a path's point, with Shift along one axis; its drawing left as it is", at and b['p3'][:6] == a['p3'][:6] and b['p3'][6] == 300 and b['p3'][8] == 0 and b['p3'][7] > 200 and b['pts'] == a['pts'], [a['p3'], b['p3']])
    ev("undo()"); wait(); check("one step of undo", st('P')['p3'] == a['p3']); check("all still drawn inside the canvas", ev("project.fixtures.every(f => f._pts.every((v, i) => v >= 0 && v <= (i % 2 ? 640 : 1000)))"))
    f = ev("() => { const f = hydrate(JSON.parse(serialize())).fixtures; return JSON.stringify(f.map(x => [x.t3, x.p3, x.ctl, x.pts])) === JSON.stringify(project.fixtures.map(x => [x.t3, x.p3, x.ctl, x.pts])); }"); check("a file keeps them", f)

    # ---- 6. the canvas's own: a double-click ends a path, a point of one placed in space moves only that point there
    ev("() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Dbl'), replacer))); set3dView(false); fitView(); }"); wait(300); xy = lambda x, y: ev("([x, y]) => { const r = PANES[0].cv.getBoundingClientRect(), p = toS(x, y); return [r.left + p[0], r.top + p[1]]; }", [x, y])
    for t in 'pn':
        pg.keyboard.press(t)
        for p in ((200, 200), (400, 300)): pg.mouse.click(*xy(*p)); wait(350)
        pg.mouse.dblclick(*xy(600, 200)); wait(200)
    r = ev("[project.fixtures.length, project.fixtures.map(f => f.pts.length / 2), ui.tool]"); check("on the canvas too, a double-click ends a path or a curve, with no point twice", r == [2, [3, 3], 'select'], r)
    ev("() => { const f = project.fixtures[0]; make3(f); f.t3.ry = 90; markGeom(); commit(); ui.sel = new Set([f.id]); onSelection(); }"); wait(250); a = ev("Array.from(fx3(project.fixtures[0], project.fixtures[0]._pts))"); drag(xy(600, 200), xy(700, 400)); b = ev("Array.from(fx3(project.fixtures[0], project.fixtures[0]._pts))"); check("a point dragged there: its other end stays where it is in space", near(a[:3], b[:3], .05) and math.dist(a[-3:], b[-3:]) > 100, [a[:3], b[:3]])
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
