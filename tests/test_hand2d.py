# By hand in the 2D where Flat shows a rig in space: the canvas's tools are always there and nothing of the 3D's, and what they do is
# done in space along what one sees, as far from the eye as it was: align, distribute, centre, turn, sizes, the frame's handles, dragging
# (the picture held meanwhile and fitted around the rig again once let go), the arrow keys, a strip's ends (onto another's, by 45°), a
# matrix's corners, a curve's points; drawing with every tool, the menus' Add, copies and paste; from the front, the side, the top and a
# point of view; in a zone of its own; the light always what the picture shows under each LED; Cylinder and Sphere: a window, Use Flat.
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8355
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:600] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)

# four rows of four hanging tubes, one behind the other (T0 to T15: across, then back), and a bar over the front row
RIG = """(o = {}) => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Hand'), replacer))); ui.seen3 = true; ui.snap = false; ui.showLabels = true;
  const list = [];
  for (let q = 0; q < 4; q++) for (let i = 0; i < 4; i++) list.push(newFixture('line', { id: 'T' + (4 * q + i), name: 'Tube ' + (4 * q + i + 1), x1: 200 + 30 * (4 * q + i), y1: 200, x2: 200 + 30 * (4 * q + i), y2: 400, pixels: 21, a3: [-150 + 100 * i, 100, 150 - 100 * q], b3: [-150 + 100 * i, -100, 150 - 100 * q] }));
  list.push(newFixture('line', { id: 'BAR', name: 'Bar', x1: 200, y1: 100, x2: 500, y2: 100, pixels: 31, a3: [-150, 200, 150], b3: [150, 200, 150] }));
  project.fixtures = list; const z = project.zones[0]; if (o.zone) Object.assign(z, o.zone); z.layers = [newLayer('b-rainbow')]; z.layers[0].params['b-rainbow'] = { speed: 0 }; ui.zone = z.id;
  markGeom(); rebuildGeometry(); commit(); ui.sel.clear(); onSelection(); set3dView(!!o.both && 'both'); if (o.axis !== null) setSpace({ map: 'flat', axis: o.axis || 'z' }, z, o.view); ui.rightTab = 'inspector'; showRight(true); renderRight(); fitView(); $$('.toast').forEach(t => t.click()); }"""
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 860})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate; wait = lambda ms=150: pg.wait_for_timeout(ms)
    still = lambda: (ev("() => { freshLayout(); drawView(); }"), pg.wait_for_function("!flight2", timeout=5000))   # (drawn: whatever travels sets off; then there)
    fresh = lambda **o: (ev(RIG, o), wait(100), still())
    pick = lambda *ids: (ev("ids => { ui.sel = new Set(ids); onSelection(); }", list(ids)), wait(60))
    heads = lambda: [h.lower() for h in pg.locator('#rightBody .sec h3').all_inner_texts()]
    labels = lambda: ev("$$('#rightBody input').filter(i => i.offsetWidth).map(i => i.getAttribute('aria-label')).filter(Boolean)")
    space = lambda *ids: ev("ids => ids.map(id => { const f = fxById(id); return f.a3 ? [f.a3, f.b3] : f.p3 ? f.p3 : f.t3; })", list(ids))
    # where a place on the canvas is on screen; where a fixture shows: its box, its first and last LED
    scr = lambda x, y: ev("([x, y]) => { const r = PANES[0].cv.getBoundingClientRect(), [a, b] = toS(x, y); return [r.left + a, r.top + b]; }", [x, y])
    box = lambda i: ev("id => { const b = shownBox(fxById(id)); return [b.x0, b.y0, b.x1, b.y1]; }", i)
    ends = lambda i: ev("id => { const P = shownAt(fxById(id)), n = P.length; return [[P[0], P[1]], [P[n - 2], P[n - 1]]]; }", i)
    K = lambda: ev("eyeOf(project.zones[0])")
    near = lambda a, b, t=.02: all(abs(x - y) <= t for x, y in zip(a, b)) and len(a) == len(b)
    def drag(a, b, keys=(), steps=5, up=True):
        pg.mouse.move(*a); pg.mouse.down(); [pg.keyboard.down(k) for k in keys]; pg.mouse.move(*b, steps=steps)
        if up: pg.mouse.up(); [pg.keyboard.up(k) for k in keys]; wait(80); still()
    # each LED sends what the picture shows where the 2D shows it
    lit = lambda: ev("""() => new Promise(r => setTimeout(() => { const c = document.createElement('canvas'); c.width = project.settings.compW; c.height = project.settings.compH; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(mixer.canvas, 0, 0); let bad = 0, n = 0;
      for (const f of project.fixtures) { const A = placeOf2(f); for (let i = 0; i < f._n; i++) { const u = Math.floor(A[2 * i]), v = Math.floor(A[2 * i + 1]); if (u < 0 || v < 0 || u >= c.width || v >= c.height) continue; const d = x.getImageData(u, v, 1, 1).data; n++; if (Math.max(...[0, 1, 2].map(k => Math.abs(d[k] - f._col[3 * i + k]))) > 12) bad++; } } r([bad, n]); }, 350))""")

    # ---- 1. the Inspector goes by the view: in the 2D nothing of the 3D, whatever the mapping
    fresh(); three = {'Start Z', 'End Z', 'Position Z', 'Size D', 'Turn by, in degrees', 'Length in space'}
    seen = {}
    for m in ("{ map: 'flat' }", "{ map: 'flat', axis: 'view' }", "{ map: 'cylinder' }", "{ map: 'sphere' }", "{ map: 'unroll' }", "null"):
        ev("m => { setSpace(eval('(' + m + ')')); }", m); still()
        for who in (['T0'], ['T0', 'T1', 'T2']): pick(*who); seen[m, len(who)] = [heads(), sorted(three & set(labels()))]
    check("2D: Arrange always, In space never, with any mapping or none, one or several, though all of it is placed in space", all('arrange' in h and 'in space' not in h and not l for h, l in seen.values()), seen)
    pick('T0'); one = labels(); ev("setSpace({ map: 'flat' })"); still(); flat = labels()
    check("one strip: with no mapping where it is drawn; with Flat its length and its angle as it shows, no place of the canvas", {'X', 'Y', 'Angle °', 'Length'} <= set(one) and {'Angle °', 'Length'} <= set(flat) and not {'X', 'Y'} & set(flat), [one, flat])
    ev("set3dView(true)"); wait(200); a = heads(); pick('T0', 'T1'); b = heads(); check("3D: In space, no Arrange", all('in space' in h and 'arrange' not in h for h in (a, b)), [a, b]); ev("set3dView(false)"); wait(200)
    ev("() => { const f = fxById('T0'); ui.pxOpen = new Set([f.id]); ui.sel = new Set([f.id]); showPixel(f, 3); }"); wait(); two = pg.inner_text('#rightBody').split('Position')[1][:40] if 'Position' in pg.inner_text('#rightBody') else ''
    ev("set3dView(true); renderRight()"); wait(200); thr = pg.inner_text('#rightBody').split('Position')[1][:40]; ev("set3dView(false); ui.pickPx = null")
    check("a pixel's place: across and down in the 2D, and how deep in the 3D only", 'X' in two and 'Y' in two and 'Z' not in two and 'Z' in thr, [two, thr])

    # ---- 2. align, distribute, centre: as seen, in space, no nearer nor further
    fresh(); pick('T0', 'T1', 'T2', 'T3'); ev("() => { [0, 37, -20, 0].forEach((d, i) => move3(fxById('T' + i), [d, 5 * i, 0])); markGeom(); commit(); renderRight(); }"); wait(); still()
    h0 = ev("hist.idx"); pg.click('#rightBody button[aria-label^="Distribute horizontally"]'); wait(); still(); s = space('T0', 'T1', 'T2', 'T3')
    check("Distribute horizontally: the same spacing across, up and deep as they were", near([p[0][0] for p in s], [-150, -50, 50, 150]) and near([p[0][1] for p in s], [100, 105, 110, 115]) and all(p[0][2] == p[1][2] == 150 for p in s) and ev("hist.idx") == h0 + 1, s)
    x = [(b[0] + b[2]) / 2 for b in map(box, ('T0', 'T1', 'T2', 'T3'))]; check("and so they show, the ones behind where they were", abs((x[1] - x[0]) - (x[2] - x[1])) < .05 and abs((x[2] - x[1]) - (x[3] - x[2])) < .05 and near(space('T5')[0][0], [-50, 100, 50]), x)
    ev("undo()"); wait(); still(); check("one step of undo", near([p[0][0] for p in space('T0', 'T1', 'T2', 'T3')], [-150, -13, 30, 150])); ev("undo()"); wait(); still()
    out = {}
    for label, get in (('Align left', lambda b: b[0]), ('Align right', lambda b: b[2]), ('Align top', lambda b: b[1]), ('Align bottom', lambda b: b[3]), ('Align centres horizontally', lambda b: b[0] + b[2]), ('Align centres vertically', lambda b: b[1] + b[3])):
        ev("() => { [0, 37, -20, 11].forEach((d, i) => move3(fxById('T' + i), [d, 5 * i, 0])); markGeom(); commit(); }"); pick('T0', 'T1', 'T2'); d0 = [p[0][2] for p in space('T0', 'T1', 'T2')]
        pg.click(f'#rightBody button[aria-label="{label}"]'); wait(60); still(); v = [get(box(i)) for i in ('T0', 'T1', 'T2')]; out[label] = max(v) - min(v) < .05 and [p[0][2] for p in space('T0', 'T1', 'T2')] == d0; ev("undo(); undo()"); wait(60); still()
    check("Align left, right, top, bottom and centres, each as seen", all(out.values()), out)
    fresh(zone={'x': 500, 'y': 100, 'w': 400, 'h': 300}); ev("() => { for (const f of project.fixtures) for (const k of ['x1', 'x2']) f[k] = f[k] * .4 + 500; for (const f of project.fixtures) for (const k of ['y1', 'y2']) f[k] = f[k] * .5 + 100; markGeom(); commit(); }"); wait(); still()
    pick('T1', 'T2'); pg.click('#rightBody button[aria-label^="Centre them"]'); wait(); still(); b = [box('T1'), box('T2')]
    check("in a zone of its own, centred in it", abs((b[0][0] + b[1][2]) / 2 - 700) < .1 and abs((b[0][1] + b[0][3]) / 2 - 250) < .1, b); ev("undo()"); wait(); still()
    pick('T1'); pg.click('#rightBody button[aria-label="Align left"]'); wait(); still(); check("one alone goes to the edge of what shows there, and the rest stay as they were", near([box('T1')[0]], [box('T0')[0]], .01) and near(space('T1')[0][0], [-150, 100, 150]) and near(space('T0')[0][0], [-150, 100, 150]), [box('T1'), box('T0'), space('T1')])

    # ---- 3. dragged: under the pointer, the picture held; then fitted around the rig again
    fresh(); pick('T1'); s0 = space('T1')[0]; k0 = K(); a = scr(*ends('T1')[0]); a = [a[0], a[1] + 60]; z = ev("ui.view.zoom"); far = [a[0] - 260 * z, a[1] + 90 * z]
    others = ev("project.fixtures.filter(f => f.id !== 'T1').map(f => Array.from(f._at))"); drag(a, far, ['Alt'], up=False); wait(200)
    s1 = space('T1')[0]; e1 = ends('T1'); mid = ev("project.fixtures.filter(f => f.id !== 'T1').map(f => Array.from(f._at))")
    check("dragged past the rest, it goes with the pointer and the rest stay put", near([e1[0][0], e1[0][1]], [ends('T5')[0][0] - 260, ends('T5')[0][1] + 90], .6) and others == mid and K() == k0, [e1, ends('T5'), K(), k0])
    check("in space along what one sees, as deep as it was", near(s1[0], [s0[0][0] - 260 / k0['s'], s0[0][1] - 90 / k0['s'], 150], .3) and abs(s1[1][1] - s1[0][1] + 200) < .01, [s0, s1])
    l = lit(); check("its light what shows under it, meanwhile", l[0] == 0 and l[1] > 300, l)
    pg.mouse.up(); pg.keyboard.up('Alt'); way = ev("() => new Promise(r => { let n = 0; const t0 = performance.now(), look = () => { if (project.fixtures.some(f => f._fly)) n++; if (performance.now() - t0 < 900) requestAnimationFrame(look); else r(n); }; look(); })"); still(); k1 = K()
    b = ev("() => { const B = boxAround(project.fixtures.map(shownBox)); return [B.x0, B.y0, B.x1, B.y1]; }")
    check("let go, the picture is fitted around all of them again, and they travel there", way > 2 and k1['s'] < k0['s'] and b[0] >= 1 - .01 and b[1] >= 1 - .01 and b[2] <= 999.01 and b[3] <= 639.01 and space('T1')[0] == s1 and not ev("project.zones.some(z => z._held)"), [way, k0, k1, b])
    l = lit(); check("and its light with it", l[0] == 0, l); ev("undo()"); wait(); still(); check("undone: back, and the picture as it was", space('T1')[0] == s0 and abs(K()['s'] - k0['s']) < 1e-6)
    pick('T1', 'T6'); s = space('T1', 'T6'); a = scr(*ends('T1')[0]); drag([a[0], a[1] + 60], [a[0] + 40 * z, a[1] + 60 + 25 * z], ['Alt']); t = space('T1', 'T6'); d = [[round(q - p, 2) for p, q in zip(u[0], v[0])] for u, v in zip(s, t)]
    check("several together, whichever is pressed: all of them as far, each as deep as it was", d[0] == d[1] and d[0][0] > 5 and d[0][1] < -5 and d[0][2] == 0, d); ev("undo()"); wait(); still()
    ev("ui.snap = true"); pick('T1'); s0 = space('T1')[0]; a = scr(*ends('T1')[0]); drag([a[0], a[1] + 60], [a[0] + 33 * z, a[1] + 60 + 3 * z]); s1 = space('T1')[0]; check("on the canvas's grid, in steps from where it was: across only, not a bit down", s1[0][1] == s0[0][1] and near([(s1[0][0] - s0[0][0]) * k0['s']], [30], .1), [s0, s1]); ev("undo()"); wait(); still()
    # an end of what moves onto an end of another
    a = scr(*ends('T1')[0]); b = scr(*ends('BAR')[0]); pick('T1'); drag([a[0], a[1] + 60], [b[0] + 5, b[1] + 60 - 4]); s1 = space('T1')[0]; check("an end of it close to another's end clicks onto it: here joined in space too", near(s1[0], [-150, 200, 150]), s1); ev("undo()"); wait(); still()
    # the arrow keys
    pg.mouse.move(700, 300); pick('T1', 'T6'); s = space('T1', 'T6'); pg.keyboard.press('ArrowRight'); pg.keyboard.press('Shift+ArrowUp'); wait(700); t = space('T1', 'T6'); check("the arrow keys: one in space, ten with Shift", all(near([q - p for p, q in zip(u[0], v[0])], [1, 10, 0]) for u, v in zip(s, t)), [s, t])

    # ---- 4. turned and resized
    fresh(); pick('BAR'); pg.mouse.move(700, 300); pg.keyboard.press('r'); wait(); still(); s = space('BAR')[0]; check("R: 90° clockwise as seen, round its middle", near(s[0], [0, 350, 150]) and near(s[1], [0, 50, 150]), s); ang = ev("strip3Of(fxById('BAR')).angle"); check("its angle in the Inspector as it shows: down", ang == 90 and pg.locator('#rightBody input[aria-label="Angle °"]').input_value() == '90', ang)
    i = pg.locator('#rightBody input[aria-label="Angle °"]'); i.fill('45'); i.press('Enter'); wait(); still(); s = space('BAR')[0]; check("typed, it turns round its start", near(s[0], [0, 350, 150]) and near(s[1], [212.132, 137.868, 150]), s)
    i = pg.locator('#rightBody input[aria-label="Length"]'); v = i.input_value(); i.fill('100'); i.press('Enter'); wait(); still(); s = space('BAR')[0]; check("its length typed: as long in space, from its start", v == '300' and near(s[0], [0, 350, 150]) and near(s[1], [70.711, 279.289, 150]), [v, s])
    fresh(); pick(*[f'T{i}' for i in range(4)]); val = lambda l: float(pg.locator(f'#rightBody input[aria-label="{l}"]').input_value()); wh = [val('Width of the selection'), val('Height of the selection')]; ev("() => { ui.keepRatio = false; }")
    i = pg.locator('#rightBody input[aria-label="Width of the selection"]'); i.fill('600'); i.press('Enter'); wait(); still(); s = space('T0', 'T3'); check("the size of several: as large as in space, typed", wh == [300, 200] and near(s[0][0], [-300, 100, 150]) and near(s[1][1], [300, -100, 150]) and val('Width of the selection') == 600, [wh, s]); ev("() => { ui.keepRatio = true; undo(); }"); wait(); still()
    hs = lambda: ev("inPane(PANES[0], () => selHandles().map(h => ({ id: h.id, x: h.x, y: h.y, gx: h.gx, gy: h.gy, rot: !!h.selrot })))")
    H = {h['id']: h for h in hs()}; check("the frame round them with its eight handles and the one to turn it", len(H) == 9 and 'selrot' in H, list(H))
    s = space('T0', 'T1', 'T2', 'T3'); k = K()['s']; E = next(h for h in H.values() if h['gx'] == 1 and h['gy'] == 0); a = scr(E['x'], E['y']); drag(a, [a[0] - 100 * z, a[1]], ['Alt']); t = space('T0', 'T1', 'T2', 'T3'); check("its right side dragged: narrower, the left side where it was, as high and as deep", near(t[0][0], s[0][0]) and t[3][0][0] < 130 and near([p[0][1] for p in t], [100] * 4) and all(p[0][2] == 150 for p in t) and abs((t[1][0][0] - t[0][0][0]) - (t[3][0][0] - t[2][0][0])) < .02, t); ev("undo()"); wait(); still()
    R = next(h for h in hs() if h['rot']); F = ev("selFrame(selected())"); a = scr(R['x'], R['y']); c = scr(F['cx'], F['cy']); drag(a, [c[0] + (c[1] - a[1]), c[1]]); t = space('T0', 'T3'); check("the round one dragged a quarter round: they lie across", near(t[0][0], [100, 150, 150], .6) and near(t[0][1], [-100, 150, 150], .6), t); ev("undo()"); wait(); still(); check("undone as they were", space('T0', 'T1', 'T2', 'T3') == s)

    # ---- 5. one strip by its ends
    fresh(); pick('BAR'); P = ev("inPane(PANES[0], () => handles2(fxById('BAR')).map(h => [h.id, h.x, h.y]))"); e = ends('BAR'); check("a strip's two ends, where they show", len(P) == 2 and near(P[0][1:], e[0], .1) and near(P[1][1:], e[1], .1), [P, e])
    a = scr(*e[1]); drag(a, [a[0] - 80 * z, a[1] + 40 * z], ['Alt']); s = space('BAR')[0]; k = K()['s']; check("one dragged, the other stays, both as deep", near(s[0], [-150, 200, 150]) and near(s[1], [150 - 80 / k0['s'], 200 - 40 / k0['s'], 150], .4), s); ev("undo()"); wait(); still()
    a = scr(*ends('BAR')[1]); b = scr(*ends('T3')[1]); drag(a, [b[0] + 4, b[1] - 5]); s = space('BAR')[0]; check("onto another's end: just there", near(s[1], [150, -100, 150]), s); ev("undo()"); wait(); still()
    a = scr(*ends('BAR')[1]); drag(a, [a[0] - 330 * z, a[1] + 285 * z], ['Shift']); s = space('BAR')[0]; d = [q - p for p, q in zip(*s)]; check("with Shift by 45°", abs(abs(d[0]) - abs(d[1])) < .02 and d[2] == 0 and near(s[0], [-150, 200, 150]), s); ev("undo()"); wait(); still()
    ev("() => { const f = fxById('BAR'); setPitchLock(f, true); }"); a = scr(*ends('BAR')[1]); drag(a, [a[0] - 100 * z, a[1]], ['Alt']); s = space('BAR')[0]; n = ev("fxById('BAR')._n"); check("its pitch locked: fewer pixels, the same space between them", n < 28 and abs((s[1][0] - s[0][0]) / (n - 1) - 10) < .01, [n, s])

    # ---- 6. drawings placed in space: a matrix, a circle, a curve, facing the eye or not
    DRAW = """() => { const m = newFixture('matrix', { id: 'M', name: 'Matrix', cx: 600, cy: 300, w: 80, h: 60, cols: 8, rows: 6 }), c = newFixture('circle', { id: 'C', name: 'Circle', cx: 700, cy: 300, r: 40, pixels: 24 }), p = newFixture('path', { id: 'P', name: 'Curve', pts: [600, 420, 660, 400, 720, 440], ctl: [0, 0, 20, -20, -20, 0, 20, 0, -10, -10, 0, 0], pixels: 20 });
      m.t3 = { x: 50, y: -20, z: 100, rx: 0, ry: 0, rz: 0 }; c.t3 = { x: -80, y: 40, z: 50, rx: 0, ry: 0, rz: 0 }; p.t3 = { x: 0, y: 100, z: 0, rx: 0, ry: 0, rz: 0 }; project.fixtures.push(m, c, p); markGeom(); rebuildGeometry(); commit(); renderRight(); }"""
    fresh(); ev(DRAW); wait(); still(); k = K()['s']; got = {}
    for i, pt in (('M', [0, 0]), ('C', None), ('P', None)):
        pick(i); t0 = space(i)[0]; e = ends(i)[0]; a = scr(*e); drag(a, [a[0] + 50 * z, a[1] - 30 * z], ['Alt']) if i != 'P' else drag(scr(*ev("(() => { const P = shownAt(fxById('P')); return [P[10], P[11]]; })()")), (lambda q: [q[0] + 50 * z, q[1] - 30 * z])(scr(*ev("(() => { const P = shownAt(fxById('P')); return [P[10], P[11]]; })()"))), ['Alt']); t = space(i)[0]; got[i] = near([t['x'] - t0['x'], t['y'] - t0['y'], t['z'] - t0['z']], [50 / k, 30 / k, 0], .3); ev("undo()"); wait(); still()
    check("a matrix, a circle and a curve dragged", all(got.values()), got)
    pick('M'); q = ev("inPane(PANES[0], () => handles2(fxById('M')).map(h => [h.id, h.x, h.y]))"); a = scr(*q[2][1:]); corner = ev("placeOf3(fxById('M'), 560, 270)"); drag(a, [a[0] + 60 * z, a[1] + 30 * z], ['Alt']); f = ev("(() => { const f = fxById('M'); return [f.w, f.h, placeOf3(f, f.cx - f.w / 2, f.cy - f.h / 2), f.t3.z]; })()")
    check("a matrix by a corner: the opposite one stays where it is", len(q) == 4 and abs(f[0] - 80 - 60 / k) < .4 and abs(f[1] - 60 - 30 / k) < .4 and near(f[2], corner, .02) and f[3] == 100, [q, f, corner]); ev("undo()"); wait(); still()
    pg.mouse.move(700, 300); pg.keyboard.press('r'); wait(); still(); t = space('M')[0]; b = box('M'); check("turned with R: as a turn about the line of sight", near([t['rx'], t['ry'], t['rz']], [0, 0, -90]) and b[3] - b[1] > b[2] - b[0], [t, b]); ev("undo()"); wait(); still()
    pick('C'); H = hs(); E = next(h for h in H if h['gx'] == 1 and h['gy'] == 0); a = scr(E['x'], E['y']); drag(a, [a[0] + 40 * z, a[1]], ['Alt']); f = ev("(() => { const f = fxById('C'); return [f.r, ryOf(f), f.t3]; })()"); check("a circle by the side of its frame: an oval, as wide as it was drawn to", abs(f[0] - 40 - 20 / k) < 1 and f[1] == 40 and f[2]['z'] == 50, f); ev("undo()"); wait(); still()
    pick('P'); q = ev("inPane(PANES[0], () => handles2(fxById('P')).map(h => [h.id, h.x, h.y]))"); v = next(h for h in q if h[0] == 'v1'); p0 = ev("[0, 2].map(i => placeOf3(fxById('P'), fxById('P').pts[2 * i], fxById('P').pts[2 * i + 1]))"); a = scr(*v[1:]); drag(a, [a[0] + 10 * z, a[1] + 40 * z], ['Alt']); p1 = ev("[0, 2].map(i => placeOf3(fxById('P'), fxById('P').pts[2 * i], fxById('P').pts[2 * i + 1]))"); w = ev("inPane(PANES[0], () => handles2(fxById('P')).map(h => [h.id, h.x, h.y]))"); check("a point of a curve: only that one, its handles there too", {'v0', 'v1', 'v2'} <= {h[0] for h in q} and len(q) > 3 and all(near(x, y, .02) for x, y in zip(p0, p1)), [q, p0, p1]); ev("undo()"); wait(); still()
    # from an angle: what doesn't face the eye is moved and turned as seen all the same
    ev("() => { fxById('M').t3.ry = 60; markGeom(); commit(); }"); wait(); still(); pick('M'); k = K()['s']; t0 = space('M')[0]; a = scr(*ends('M')[0]); drag(a, [a[0] - 40 * z, a[1]], ['Alt']); t = space('M')[0]; check("one that stands aslant: moved as seen", near([t['x'] - t0['x'], t['y'] - t0['y'], t['z'] - t0['z'], t['ry']], [-40 / k, 0, 0, 60], .3), [t0, t]); ev("undo()"); wait(); still()
    c0 = ev("shownPts(fxById('M'), 1)"); ev("rotateSel(90)"); wait(); still(); c1 = ev("shownPts(fxById('M'), 1)"); m = [sum(p[q] for p in c0) / len(c0) for q in (0, 1)]; m1 = [sum(p[q] for p in c1) / len(c1) for q in (0, 1)]; k1 = K()['s']; r = max(max(abs((y[0] - m1[0]) / k1 + (x[1] - m[1]) / k), abs((y[1] - m1[1]) / k1 - (x[0] - m[0]) / k)) for x, y in zip(c0, c1)); check("and turned, each LED of it a quarter round on the canvas", r < .05, r)

    # ---- 7. from the side, the top and a point of view
    for name, o, along in (('the side', {'axis': 'x'}, [0, -1, -1]), ('the top', {'axis': 'y'}, [1, 0, 1]), ('a point of view', {'axis': 'view', 'view': {'yaw': 30, 'pitch': 25}}, None)):
        fresh(**o); k = K(); pick('T6'); s0 = space('T6')[0]; e0 = ends('T6')[0]; a = scr(*[(p + q) / 2 for p, q in zip(*ends('T6'))]); drag(a, [a[0] + 45 * z, a[1] + 20 * z], ['Alt']); s1 = space('T6')[0]; d = [q - p for p, q in zip(s0[0], s1[0])]
        on = lambda v: [k['s'] * sum(x * y for x, y in zip(k[w], v)) for w in ('a', 'b')]; n = [k['a'][1] * k['b'][2] - k['a'][2] * k['b'][1], k['a'][2] * k['b'][0] - k['a'][0] * k['b'][2], k['a'][0] * k['b'][1] - k['a'][1] * k['b'][0]]
        check(f"from {name}: dragged as seen, no nearer nor further", near(on(d), [45, 20], .6) and abs(sum(x * y for x, y in zip(n, d))) < .01 and (along is None or all((x > .5) == (w > 0) and (x < -.5) == (w < 0) for x, w in zip(d, along))), [d, on(d)])
        ev("undo()"); wait(); still(); pick('T0', 'T5', 'T10', 'T15'); y0 = [box(i)[1] for i in ('T0', 'T5', 'T10', 'T15')]; ev("move3(fxById('T5'), [13, 0, 29]); markGeom(); commit()"); wait(); still(); k = K(); ev("distributeSel('x')"); wait(); still(); c = sorted((box(i)[0] + box(i)[2]) / 2 for i in ('T0', 'T5', 'T10', 'T15')); g = [c[i + 1] - c[i] for i in range(3)]; check(f"from {name}: distributed as seen", max(g) - min(g) < .1, g)

    # ---- 8. drawing there: each just where it is drawn, in space, lit by its zone
    last = lambda: ev("(() => { const f = project.fixtures[project.fixtures.length - 1], b = shownBox(f), D = fixtureBounds(f), z = project.zones[0]; return { type: f.type, a3: f.a3, b3: f.b3, t3: f.t3, p3: f.p3, r: f.r, w: f.w, h: f.h, n: f._n, sel: [...ui.sel].join() === f.id, tool: ui.tool, box: [b.x0, b.y0, b.x1, b.y1], drawn: D.x0 >= z.x && D.y0 >= z.y && D.x1 <= z.x + z.w && D.y1 <= z.y + z.h }; })()")
    fresh(); k0 = K(); inside = lambda x, y: [k0['x'] + k0['s'] * x, k0['y'] - k0['s'] * y]; S = lambda x, y: scr(*inside(x, y)); mid = 0   # (its rig's middle: from Z -150 to 150)
    pg.keyboard.press('l'); drag(S(-120, 150), S(80, 40), ['Alt']); f = last(); check("a strip: from where one presses to where one lets go, at the middle of the rig's depth", f['type'] == 'line' and near(f['a3'], [-120, 150, mid], .7) and near(f['b3'], [80, 40, mid], .7) and f['n'] == 24 and f['sel'] and f['tool'] == 'select' and f['drawn'] and K() == k0, f)
    n = ev("hist.idx"); ev("undo()"); wait(); still(); check("one step of undo", ev("project.fixtures.length") == 17 and ev("hist.idx") == n - 1)
    pg.keyboard.press('l'); a = S(*[-150, 200]); b = S(150, -100); drag([a[0] + 4, a[1] - 3], [b[0] - 5, b[1] + 2]); f = last(); check("begun and ended close to others' ends it joins them, in space too, the nearest ones", near(f['a3'], [-150, 200, 150], .001) and near(f['b3'], [150, -100, 150], .001), f); ev("undo()"); wait(); still()
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('c'); drag(S(0, 50), S(60, 50), ['Alt']); f = last(); check("a circle from its middle, facing the eye", f['type'] == 'circle' and abs(f['r'] - 60) < .7 and near([f['t3'][q] for q in ('x', 'y', 'z', 'rx', 'ry', 'rz')], [0, 50, mid, 0, 0, 0], .7) and f['n'] == 38 and near(f['box'], inside(-60, 110) + inside(60, -10), 1.6), f); ev("undo()"); wait(); still()
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('m'); drag(S(-100, 80), S(20, 0), ['Alt']); f = last(); check("a matrix, as many pixels as so large in space", f['type'] == 'matrix' and abs(f['w'] - 120) < .7 and abs(f['h'] - 80) < .7 and f['n'] == 96 and near([f['t3'][q] for q in ('x', 'y', 'z')], [-40, 40, mid], .7), f); ev("undo()"); wait(); still()
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('d'); pg.mouse.click(*S(30, 60)); wait(); still(); f = last(); check("a dot, the tool still in hand", f['type'] == 'dot' and near([f['t3'][q] for q in ('x', 'y', 'z')], [30, 60, mid], .7) and f['tool'] == 'dot', f); pg.keyboard.press('Escape'); ev("undo()"); wait(); still()
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('p'); [(pg.mouse.click(*S(x, y)), wait(40)) for x, y in ((-100, 100), (0, 160), (90, 60))]; pg.keyboard.press('Enter'); wait(); still(); f = last(); check("a path through its places", f['type'] == 'path' and f['p3'] and near(f['p3'], [-100, 100, mid, 0, 160, mid, 90, 60, mid], 3.2) and f['drawn'], f); ev("undo()"); wait(); still()
    ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('n'); drag(S(-100, 0), S(-60, 60), ['Alt']); drag(S(60, 0), S(100, -40), ['Alt']); pg.keyboard.press('Enter'); wait(); still(); f = last(); q = ev("(() => { const f = project.fixtures[project.fixtures.length - 1]; return [f.pts.length, f.ctl && f.ctl.length, [0, 1].map(i => seenAt(eyeOf(project.zones[0]), placeOf3(f, f.pts[2 * i], f.pts[2 * i + 1])))]; })()"); check("a curve with its handles", f['type'] == 'path' and f['t3'] and q[0] == 4 and q[1] == 8 and K() == k0 and near(q[2][0], inside(-100, 0), 1) and near(q[2][1], inside(60, 0), 1), [f, q]); ev("undo()"); wait(); still()
    pick('T4'); pg.keyboard.press('l'); drag(S(-20, 150), S(20, 150), ['Alt']); f = last(); check("with one selected: as deep as that one", near([f['a3'][2], f['b3'][2]], [50, 50], .01), f); ev("undo()"); wait(); still()
    pg.keyboard.press('l'); pg.mouse.click(*S(0, 150)); wait(); still(); f = last(); check("a click: one of the usual size, its middle there", near(f['a3'], [-100, 150, f['a3'][2]], .7) and near(f['b3'], [100, 150, f['a3'][2]], .7), f); ev("undo()"); wait(); still()
    ev("ui.sel.clear(); onSelection()"); pg.mouse.click(*S(20, 160), button='right'); wait(); pg.locator('.menu button', has_text='Add a ring here').click(); wait(); still(); f = last(); check("Add a ring here, from the menu", f['type'] == 'circle' and near([f['t3']['x'], f['t3']['y']], [20, 160], 6) and pg.locator('.modal').count() == 0, f); ev("undo()"); wait(); still()

    # ---- 9. copies
    pick('T1'); ev("ui.snap = true; duplicateSel()"); wait(); still(); f = last(); check("a copy: 20 to the right and down in space", near(f['a3'], [-30, 80, 150]), f); ev("undo()"); wait(); still()
    pick('T1'); ev("copySel(); ui.snap = false"); ev("(p) => pasteFixtures(clip, p)", inside(60, 60)); wait(); still(); f = last(); check("pasted at a place there: that is where it shows", near(f['a3'], [60, 160, 150], .02) and near(f['b3'], [60, -40, 150], .02), f); ev("undo()"); wait(); still()

    # ---- 10. beside the 3D: what is dragged in one moves in the other, the Inspector by the one worked in
    fresh(both=True); pick('T1'); a = scr(*ends('T1')[0]); z = ev("ui.view.zoom"); pg.mouse.click(a[0], a[1] + 40); wait(); h2 = heads(); s0 = space('T1')[0]; drag([a[0], a[1] + 40], [a[0] + 60 * z, a[1] + 40], ['Alt']); s1 = space('T1')[0]; b = ev("() => { const r = pane3().cv.getBoundingClientRect(), s = pick3.find(s => s.f.id === 'T1'); return [r.left + s.sp[20], r.top + s.sp[21]]; }"); pg.mouse.click(*b); wait(); h3 = heads()
    check("side by side, dragged in the 2D it moves in the 3D too; Arrange in one, In space in the other", s1[0][0] > s0[0][0] + 5 and 'arrange' in h2 and 'in space' not in h2 and 'in space' in h3 and 'arrange' not in h3, [s0, s1, h2, h3])

    # ---- 11. where a mapping bends the picture: a window, and Flat as the way out
    said = {}
    for m, name in (('cylinder', 'Cylinder'), ('sphere', 'Sphere'), ('unroll', 'Unroll')):
        fresh(); ev("m => setSpace({ map: m })", m); still(); pick('T0', 'T1', 'T2'); s0 = space('T0', 'T1', 'T2')
        for what, do in (('distribute', lambda: pg.click('#rightBody button[aria-label^="Distribute horizontally"]')), ('align', lambda: pg.click('#rightBody button[aria-label="Align left"]')), ('turn', lambda: pg.keyboard.press('r')), ('arrows', lambda: pg.keyboard.press('ArrowLeft'))):
            do(); wait(); t = pg.locator('.modal').inner_text() if pg.locator('.modal').count() else ''; pg.keyboard.press('Escape'); wait(); said[m, what] = f'{name} mapping' in t and 'Flat' in t
        said[m, 'nothing moved'] = space('T0', 'T1', 'T2') == s0
    check("Cylinder, Sphere and Unroll: every tool says why it can't, and nothing moves", all(said.values()), said)
    pg.keyboard.press('ArrowLeft'); wait(); h0 = ev("hist.idx"); pg.click(".modal button:has-text('Use Flat')"); wait(); still(); a = [ev("project.zones[0].space"), pg.locator('.modal').count(), ev("hist.idx") - h0]; pg.keyboard.press('ArrowLeft'); wait(700); s1 = space('T0', 'T1', 'T2')
    check("Use Flat: one step of undo, and from then on by hand", a == [{'map': 'flat', 'axis': 'z'}, 0, 1] and all(near([p[0][0] - 1], [q[0][0]]) for p, q in zip(s0, s1)) and pg.locator('.modal').count() == 0, [a, s0, s1])

    check("no page errors", not errs, errs[:4])
    br.close()
finally: bridge.terminate()
print("FAILED:", fails if fails else "none")
