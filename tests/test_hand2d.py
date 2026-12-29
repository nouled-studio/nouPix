# By hand in the 2D where a mapping shows a rig in space: the canvas's tools are always there and nothing of the 3D's, and what they do
# changes where in the picture each fixture takes its light, with any mapping: never the rig, and nothing moves by itself once let go.
# Dragged (under the pointer, on the grid, along one axis), the arrow keys, align, distribute, centre, turned, resized and flipped, one or
# several; each LED's light always what the picture shows under it, none outside it; round a column, out at one side and in at the other;
# each mapping keeping its own, back as it was left, in files, with the zone, when the rig changes, for a copy; Reset; over to another zone;
# drawing there with every tool, the menus' Add and paste (with Flat in space just where one sees it), beside the 3D.
#     python3 test_hand2d.py [port] [half]     (a: what the hand does, b: what is kept of it and what is drawn; with none, both at once)
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8355
HALF = sys.argv[2] if len(sys.argv) > 2 else None
if not HALF:
    runs = [subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), str(PORT + 2 * i), h], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8') for i, h in enumerate('ab')]
    lines = [l for r in runs for l in r.communicate()[0].splitlines()]; print('\n'.join(l for l in lines if not l.startswith('FAILED:')))
    bad = [l[8:] for l in lines if l.startswith('FAILED:') and l != 'FAILED: none'] + [f'half {h} did not finish' for r, h in zip(runs, 'ab') if r.returncode]
    print('FAILED:', '; '.join(bad) if bad else 'none'); sys.exit(1 if bad else 0)
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:600] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)

# four rows of four hanging tubes, one behind the other (T0 to T15: across, then back), and a bar over the front row
RIG = """(o = {}) => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Hand'), replacer))); ui.seen3 = true; ui.snap = false; ui.showLabels = true;
  const list = [];
  for (let q = 0; q < 4; q++) for (let i = 0; i < 4; i++) list.push(newFixture('line', { id: 'T' + (4 * q + i), name: 'Tube ' + (4 * q + i + 1), x1: 200 + 30 * (4 * q + i), y1: 200, x2: 200 + 30 * (4 * q + i), y2: 400, pixels: 21, a3: [-150 + 100 * i, 100, 150 - 100 * q], b3: [-150 + 100 * i, -100, 150 - 100 * q] }));
  list.push(newFixture('line', { id: 'BAR', name: 'Bar', x1: 200, y1: 100, x2: 500, y2: 100, pixels: 31, a3: [-150, 200, 150], b3: [150, 200, 150] }));
  project.fixtures = list; const z = project.zones[0]; if (o.zone) Object.assign(z, o.zone); z.layers = [newLayer('b-rainbow')]; z.layers[0].params['b-rainbow'] = { speed: 0 }; ui.zone = z.id;
  markGeom(); rebuildGeometry(); commit(); ui.sel.clear(); onSelection(); set3dView(!!o.both && 'both'); if (o.axis !== null) setSpace(o.map ? { map: o.map } : { map: 'flat', axis: o.axis || 'z' }, z, o.view); ui.rightTab = 'inspector'; showRight(true); renderRight(); fitView(); $$('.toast').forEach(t => t.click()); }"""
MAPS = ['flat', 'cylinder', 'sphere', 'unroll']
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
    labels = lambda: ev("$$('#rightBody :is(input, button)').filter(i => i.offsetWidth).map(i => i.getAttribute('aria-label')).filter(Boolean)")
    space = lambda *ids: ev("ids => ids.map(id => { const f = fxById(id); return f.a3 ? [f.a3, f.b3] : f.p3 ? f.p3 : f.t3; })", list(ids))
    rig = lambda: ev("JSON.stringify(project.fixtures.map(f => [f.id, f.a3, f.b3, f.p3, f.t3, f.x1, f.y1, f.x2, f.y2, f.cx, f.cy, f.r, f.ry, f.w, f.h, f.rot, f.pts, f._n]))")   # (where each stands, and its drawing)
    # where a place on the canvas is on screen; where a fixture shows: its box, its first and last LED, all of them
    scr = lambda x, y: ev("([x, y]) => { const r = PANES[0].cv.getBoundingClientRect(), [a, b] = toS(x, y); return [r.left + a, r.top + b]; }", [x, y])
    box = lambda i: ev("id => { const b = shownBox(fxById(id)); return [b.x0, b.y0, b.x1, b.y1]; }", i)
    boxes = lambda *ids: ev("ids => { const b = boxAround((ids.length ? ids.map(fxById) : selected()).map(shownBox)); return [b.x0, b.y0, b.x1, b.y1]; }", list(ids))
    ends = lambda i: ev("id => { const P = shownAt(fxById(id)), n = P.length; return [[P[0], P[1]], [P[n - 2], P[n - 1]]]; }", i)
    at = lambda *ids: ev("ids => (ids.length ? ids.map(fxById) : project.fixtures).map(f => Array.from(shownAt(f)))", list(ids))
    hand = lambda k=None: ev("k => { const H = project.zones[0].hand; return k ? (H && H[k]) || null : H ? Object.keys(H) : null; }", k)
    K = lambda: ev("eyeOf(project.zones[0])")
    near = lambda a, b, t=.02: all(abs(x - y) <= t for x, y in zip(a, b)) and len(a) == len(b)
    far = lambda A, B: max((abs(p - q) for a, b in zip(A, B) for p, q in zip(a, b)), default=0)
    undo = lambda: (ev("undo()"), wait(), still())
    def drag(a, b, keys=(), steps=5, up=True):
        pg.mouse.move(*a); pg.mouse.down(); [pg.keyboard.down(k) for k in keys]; pg.mouse.move(*b, steps=steps)
        if up: pg.mouse.up(); [pg.keyboard.up(k) for k in keys]; wait(80); still()
    # each LED sends what the picture shows where the 2D shows it, and nothing where that is outside its zone: how many don't, how many do, how
    # many are outside
    lit = lambda: ev("""() => new Promise(r => setTimeout(() => { const c = document.createElement('canvas'), z = project.zones[0]; c.width = project.settings.compW; c.height = project.settings.compH; const x = c.getContext('2d', { willReadFrequently: true }); x.drawImage(mixer.canvas, 0, 0); const D = x.getImageData(0, 0, c.width, c.height).data; let bad = 0, n = 0, out = 0;
      for (const f of project.fixtures) { const A = placeOf2(f); for (let i = 0; i < f._n; i++) { const u = Math.floor(A[2 * i]), v = Math.floor(A[2 * i + 1]), off = u < z.x || v < z.y || u >= z.x + z.w || v >= z.y + z.h, k = 4 * (v * c.width + u); if (off) out++; else n++; if (Math.max(...[0, 1, 2].map(q => Math.abs((off ? 0 : D[k + q]) - f._col[3 * i + q]))) > 12) bad++; } } r([bad, n, out]); }, 350))""")

    if HALF == 'a':
      # ---- 1. the Inspector goes by the view: in the 2D nothing of the 3D, whatever the mapping
      fresh(); three = {'Start Z', 'End Z', 'Position Z', 'Size D', 'Turn by, in degrees', 'Length in space'}
      seen = {}
      for m in ("{ map: 'flat' }", "{ map: 'flat', axis: 'view' }", "{ map: 'cylinder' }", "{ map: 'sphere' }", "{ map: 'unroll' }", "null"):
          ev("m => { setSpace(eval('(' + m + ')')); }", m); still()
          for who in (['T0'], ['T0', 'T1', 'T2']): pick(*who); seen[m, len(who)] = [heads(), sorted(three & set(labels()))]
      check("2D: Arrange always, In space never, with any mapping or none, one or several, though all of it is placed in space", all('arrange' in h and 'in space' not in h and not l for h, l in seen.values()), seen)
      pick('T0'); one = set(labels()); ev("setSpace({ map: 'flat' })"); still(); flat = set(labels()); size = {'Width of the selection', 'Height of the selection', 'Flip left to right', 'Flip top to bottom'}
      check("one strip: with no mapping where and how long it is drawn; with one, how large it shows, and its mirrors", {'X', 'Y', 'Angle °', 'Length'} <= one and not size & one and size <= flat and not {'X', 'Y', 'Angle °', 'Length'} & flat, [one, flat])
      ev("set3dView(true)"); wait(200); a = heads(); pick('T0', 'T1'); b = heads(); check("3D: In space, no Arrange", all('in space' in h and 'arrange' not in h for h in (a, b)), [a, b]); ev("set3dView(false)"); wait(200)
      ev("() => { const f = fxById('T0'); ui.pxOpen = new Set([f.id]); ui.sel = new Set([f.id]); showPixel(f, 3); }"); wait(); two = pg.inner_text('#rightBody').split('Position')[1][:40] if 'Position' in pg.inner_text('#rightBody') else ''
      ev("set3dView(true); renderRight()"); wait(200); thr = pg.inner_text('#rightBody').split('Position')[1][:40]; ev("set3dView(false); ui.pickPx = null")
      check("a pixel's place: across and down in the 2D, and how deep in the 3D only", 'X' in two and 'Y' in two and 'Z' not in two and 'Z' in thr, [two, thr])

      # ---- 2. dragged, with every mapping: under the pointer, the rest and the rig as they are, and there it stays
      got, lights = {}, {}
      for m in MAPS:
          fresh(map=m); r0 = rig(); z = ev("ui.view.zoom"); i = 'T9'; pick(i); p0 = at(); e = ends(i); a = scr(*e[0]); d = (-90, 70) if m != 'unroll' else (0, -60); k0 = K(); h0 = ev("hist.idx")
          drag(a, [a[0] + d[0] * z, a[1] + d[1] * z], up=False); wait(200); mid = at(); n = ev("project.fixtures.findIndex(f => f.id === 'T9')")
          pg.mouse.up(); flew = ev("() => new Promise(r => { let n = 0; const t0 = performance.now(), look = () => { if (project.fixtures.some(f => f._fly)) n++; if (performance.now() - t0 < 700) requestAnimationFrame(look); else r(n); }; look(); })"); end = at()
          want = [v + d[k % 2] for k, v in enumerate(p0[n])]; rest = lambda A: [v for k, v in enumerate(A) if k != n]
          got[m] = [round(far([mid[n]], [want]), 2) <= .6, far(rest(mid), rest(p0)) == 0, end == mid, flew == 0, rig() == r0, K() == k0, ev("hist.idx") == h0 + 1]
          lights[m] = lit(); undo(); got[m].append(at() == p0 and hand() is None and rig() == r0)
      check("dragged, with every mapping: it goes with the pointer, the rest stay; let go, nothing moves by itself, and the rig never did; one step of undo", all(all(v) for v in got.values()), got)
      check("its light what the picture shows under it, there", all(l[0] == 0 and l[1] > 300 for l in lights.values()), lights)
      fresh(); pick('T1'); z = ev("ui.view.zoom"); a = scr(*ends('T1')[0]); drag([a[0], a[1] + 60], [a[0] - 420 * z, a[1] + 60]); l = lit(); b = box('T1'); check("dragged out of the picture: no light there", b[2] < 0 and l[0] == 0 and l[2] == 21, [b, l]); undo()
      pick('T1', 'T6'); p0 = at('T1', 'T6'); a = scr(*ends('T1')[0]); drag([a[0], a[1] + 60], [a[0] + 40 * z, a[1] + 60 + 25 * z]); p1 = at('T1', 'T6'); d = [[round(q - p, 1) for p, q in zip(u, v)][:2] for u, v in zip(p0, p1)]; check("several together, whichever is pressed", d[0] == d[1] and near(d[0], [40, 25], .8), d); undo()
      ev("ui.snap = true"); pick('T1'); p0 = at('T1'); a = scr(*ends('T1')[0]); drag([a[0], a[1] + 60], [a[0] + 33 * z, a[1] + 60 + 3 * z]); p1 = at('T1'); check("on the canvas's grid, in steps from where it was: across only, not a bit down", near([p1[0][0] - p0[0][0], p1[0][1] - p0[0][1]], [30, 0]), [p0, p1]); undo(); ev("ui.snap = false")
      a = scr(*ends('T1')[0]); drag([a[0], a[1] + 60], [a[0] + 50 * z, a[1] + 60 + 20 * z], ['Shift']); p1 = at('T1'); check("with Shift along one way only", near([p1[0][0] - p0[0][0], p1[0][1] - p0[0][1]], [50, 0], .7), p1); undo()
      pg.mouse.move(700, 300); keys = {}
      for m in MAPS: fresh(map=m); pick('T1', 'T6'); p0 = at('T1', 'T6'); pg.keyboard.press('ArrowRight'); pg.keyboard.press('Shift+ArrowUp'); wait(700); still(); p1 = at('T1', 'T6'); keys[m] = [far(p1, [[v + (1 if k % 2 == 0 else -10) for k, v in enumerate(u)] for u in p0]) if m == 'flat' else 0, near([p1[0][1] - p0[0][1]], [-10])]
      check("the arrow keys: one on the canvas, ten with Shift, with any mapping", all(v[0] < .01 and v[1] for v in keys.values()), keys)

      # ---- 3. align, distribute, centre: as seen
      out = {}
      for m in ('flat', 'cylinder', 'sphere'):
          fresh(map=m); r0 = rig(); ids = ('T0', 'T5', 'T2', 'T7') if m == 'flat' else ('T0', 'T4', 'T8', 'T12'); pick(*ids); ev("ids => { ids.forEach((id, i) => { setHand(project.zones[0], fxById(id), { by: [[0, .03, -.02, .05][i], [.02, 0, .05, -.03][i]] }); }); freshLayout(); commit(); renderRight(); }", list(ids)); still(); h0 = ev("hist.idx")
          pg.click('#rightBody button[aria-label^="Distribute horizontally"]'); wait(); still(); x = sorted((b[0] + b[2]) / 2 for b in map(box, ids)); g = [x[k + 1] - x[k] for k in range(3)]; out[m, 'distribute'] = max(g) - min(g) < .05 and ev("hist.idx") == h0 + 1; undo()
          for label, get in (('Align left', lambda b: b[0]), ('Align right', lambda b: b[2]), ('Align top', lambda b: b[1]), ('Align bottom', lambda b: b[3]), ('Align centres horizontally', lambda b: b[0] + b[2]), ('Align centres vertically', lambda b: b[1] + b[3])):
              pg.click(f'#rightBody button[aria-label="{label}"]'); wait(60); still(); v = [get(box(i)) for i in ids]; out[m, label] = max(v) - min(v) < .05; undo()
          out[m, 'the rig'] = rig() == r0
      check("Align left, right, top, bottom and centres, and Distribute, each as seen, with Flat, Cylinder and Sphere; the rig as it was", all(out.values()), out)
      Z = {'x': 500, 'y': 100, 'w': 400, 'h': 300}; fresh(zone=Z); ev("() => { for (const f of project.fixtures) for (const k of ['x1', 'x2']) f[k] = f[k] * .4 + 500; for (const f of project.fixtures) for (const k of ['y1', 'y2']) f[k] = f[k] * .5 + 100; markGeom(); commit(); }"); wait(); still()
      pick('T1', 'T2'); pg.click('#rightBody button[aria-label="Centre them together in the zone"]'); wait(); still(); b = boxes('T1', 'T2')
      check("in a zone of its own, centred in it", near([(b[0] + b[2]) / 2, (b[1] + b[3]) / 2], [700, 250], .05), b); undo()
      pick('T1'); pg.click('#rightBody button[aria-label="Align left"]'); wait(); still(); x0 = box('T0'); check("one alone goes to its zone's edge", near([box('T1')[0]], [500], .02) and x0[0] > 520, [box('T1'), x0])

      # ---- 4. turned, resized and flipped: one by itself, several together
      fresh(); r0 = rig(); pick('BAR'); b = box('BAR'); c = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; w = b[2] - b[0]; pg.mouse.move(700, 300); pg.keyboard.press('r'); wait(); still(); e = ends('BAR'); check("R: 90° clockwise as seen, round its middle", near(e[0], [c[0], c[1] - w / 2], .1) and near(e[1], [c[0], c[1] + w / 2], .1), [e, c, w])
      i = pg.locator('#rightBody input[aria-label="Angle to rotate by, in degrees (clockwise)"]'); i.fill('45'); pg.click("#rightBody button:text-is('Rotate')"); wait(); still(); e = ends('BAR'); h = w / 2 * .70711; check("turned by an angle typed", near(e[0], [c[0] + h, c[1] - h], .1) and near(e[1], [c[0] - h, c[1] + h], .1) and rig() == r0, e)
      ev("rotateSel(-135)"); wait(); still(); check("turned back: nothing left of it", hand() is None and near(box('BAR'), b, .001), hand())
      val = lambda l: float(pg.locator(f'#rightBody input[aria-label="{l}"]').input_value()); W, H = 'Width of the selection', 'Height of the selection'
      v = val(W); i = pg.locator(f'#rightBody input[aria-label="{W}"]'); off = pg.locator(f'#rightBody input[aria-label="{H}"]').is_disabled(); i.fill('300'); i.press('Enter'); wait(); still(); check("its width typed, as it shows; it has no height to type", abs(v - w) < .01 and off and near(box('BAR'), [c[0] - 150, c[1], c[0] + 150, c[1]], .05) and rig() == r0, [v, w, off, box('BAR')]); undo()
      pick(*[f'T{i}' for i in range(4)]); b = boxes(); ev("() => { ui.keepRatio = false; renderRight(); }"); i = pg.locator(f'#rightBody input[aria-label="{W}"]'); i.fill('600'); i.press('Enter'); wait(); still(); n = boxes(); check("the size of several typed, from their middle", near(n, [(b[0] + b[2]) / 2 - 300, b[1], (b[0] + b[2]) / 2 + 300, b[3]], .05) and val(W) == 600, [b, n]); ev("() => { ui.keepRatio = true; }"); undo()
      hs = lambda: ev("inPane(PANES[0], () => selHandles().map(h => ({ id: h.id, x: h.x, y: h.y, gx: h.gx, gy: h.gy, rot: !!h.selrot })))")
      G = hs(); check("the frame round them with its eight handles and the one to turn it", len(G) == 9 and any(h['rot'] for h in G), G); z = ev("ui.view.zoom")
      p0 = at(); E = next(h for h in G if h['gx'] == 1 and h['gy'] == 0); a = scr(E['x'], E['y']); drag(a, [a[0] - 100 * z, a[1]]); n = boxes(); x = [box(f'T{i}')[0] for i in range(4)]; check("its right side dragged: narrower, the left side where it was, as high", near([n[0], n[1], n[2], n[3]], [b[0], b[1], b[2] - 100, b[3]], .8) and abs((x[1] - x[0]) - (x[3] - x[2])) < .02 and rig() == r0, [b, n, x]); undo()
      R = next(h for h in hs() if h['rot']); F = ev("selFrame(selected())"); a = scr(R['x'], R['y']); q = scr(F['cx'], F['cy']); drag(a, [q[0] + (q[1] - a[1]), q[1]]); e = ends('T0'); check("the round one dragged a quarter round: they lie across", abs(e[0][1] - e[1][1]) < 1.5 and e[0][0] > e[1][0] + 100, e); undo(); check("undone as they were", at() == p0 and rig() == r0)
      pick('T0', 'T1'); b = boxes(); e = ends('T0') + ends('T1'); pg.click('#rightBody button[aria-label="Flip left to right"]'); wait(); still(); f = ends('T0') + ends('T1'); pg.click('#rightBody button[aria-label="Flip top to bottom"]'); wait(); still(); g = ends('T0') + ends('T1')
      check("flipped, as in a mirror: across, then up and down", all(near(q, [b[0] + b[2] - p[0], p[1]], .02) for p, q in zip(e, f)) and all(near(q, [p[0], b[1] + b[3] - p[1]], .02) for p, q in zip(f, g)) and rig() == r0, [e, f, g]); pg.click('#rightBody button[aria-label="Flip left to right"]'); pg.click('#rightBody button[aria-label="Flip top to bottom"]'); wait(); still(); check("and back: nothing left of it", hand() is None and at() == p0, hand())
      # one drawn: with no mapping there is nothing of this
      ev("setSpace(null)"); still(); pick('T0', 'T1'); check("with no mapping, no mirrors: as ever", pg.locator('#rightBody button[aria-label="Flip left to right"]').count() == 0)

      # ---- 5. drawings placed in space: a matrix, a circle, a curve, facing the eye or not, and a dot
      DRAW = """() => { const m = newFixture('matrix', { id: 'M', name: 'Matrix', cx: 600, cy: 300, w: 80, h: 60, cols: 8, rows: 6 }), c = newFixture('circle', { id: 'C', name: 'Circle', cx: 700, cy: 300, r: 40, pixels: 24 }), p = newFixture('path', { id: 'P', name: 'Curve', pts: [600, 420, 660, 400, 720, 440], ctl: [0, 0, 20, -20, -20, 0, 20, 0, -10, -10, 0, 0], pixels: 20 }), d = newFixture('dot', { id: 'D', name: 'Dot', cx: 640, cy: 200 });
        m.t3 = { x: 50, y: -20, z: 100, rx: 0, ry: 50, rz: 0 }; c.t3 = { x: -80, y: 40, z: 50, rx: 0, ry: 0, rz: 0 }; p.t3 = { x: 0, y: 100, z: 0, rx: 0, ry: 0, rz: 0 }; d.t3 = { x: 110, y: 60, z: 160, rx: 0, ry: 0, rz: 0 }; project.fixtures.push(m, c, p, d); markGeom(); rebuildGeometry(); commit(); renderRight(); }"""
      got = {}
      for m in MAPS:
          fresh(map=m); ev(DRAW); wait(); still(); r0 = rig(); z = ev("ui.view.zoom")
          for i in 'MCPD':
              pick(i); p0 = at(i)[0]; e = p0[10:12] if i != 'D' else p0[:2]; a = scr(*e); ev("ids => { ui.sel = new Set(ids); }", [i]); drag(a, [a[0] + (50 * z if m != 'cylinder' and m != 'sphere' else 0), a[1] - 30 * z]); p1 = at(i)[0]; dx = 50 if m == 'flat' or (m == 'unroll' and i != 'C') else None
              got[m, i] = near([q - p for p, q in zip(p0[1::2], p1[1::2])], [-30] * (len(p0) // 2), .8) and (dx is None or near([q - p for p, q in zip(p0[::2], p1[::2])], [dx] * (len(p0) // 2), .8)); undo()
          got[m, 'handles'] = [[len([h for h in (pick(i), hs())[1] if not h['rot']]) > 0, len([h for h in hs() if h['rot']])] for i in 'MCP'] == [[True, 1]] * 3 and (pick('D'), hs())[1] == []
          got[m, 'the rig'] = rig() == r0
      check("a matrix, a circle, a curve and a dot dragged with every mapping, their frames with the handles, none for a dot; the rig as it was", all(got.values()), got)
      fresh(); ev(DRAW); wait(); still(); r0 = rig(); pick('M'); own = [l for l in labels() if l in ('W', 'H', 'C', 'R', 'Columns', 'Rows')]; b = boxes(); E = next(h for h in hs() if h['gx'] == 1 and h['gy'] == 1); a = scr(E['x'], E['y']); drag(a, [a[0] + 60 * z, a[1] + 30 * z]); n = boxes(); check("a matrix by a corner of its frame: the opposite one stays where it is; its own size is the 3D's", near(n, [b[0], b[1], b[2] + 60, b[3] + 30], .9) and rig() == r0 and 'W' not in own and {'Columns', 'Rows'} <= set(own), [b, n, own]); undo()
      p0 = at('M')[0]; ev("rotateSel(90)"); wait(); still(); p1 = at('M')[0]; m0 = [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]; check("one that stands aslant turned: each LED of it a quarter round on the canvas", max(max(abs(p1[k] - m0[0] + (p0[k + 1] - m0[1])), abs(p1[k + 1] - m0[1] - (p0[k] - m0[0]))) for k in range(0, len(p0), 2)) < .02, [p0[:4], p1[:4]]); undo()
      pick('M'); pg.mouse.move(*scr(*m0)); pg.mouse.click(*scr(b[0] + 14, b[1] + 11)); wait(); check("a matrix is picked all over, between its LEDs too", ev("[...ui.sel].join()") == 'M')

      # ---- 6. from the side, the top and a point of view
      for name, o in (('the side', {'axis': 'x'}), ('the top', {'axis': 'y'}), ('a point of view', {'axis': 'view', 'view': {'yaw': 30, 'pitch': 25}})):
          fresh(**o); r0 = rig(); k = K(); pick('T6'); p0 = at('T6')[0]; e = ends('T6'); a = scr(*[(p + q) / 2 for p, q in zip(*e)]); drag(a, [a[0] + 45 * z, a[1] + 20 * z]); p1 = ev("Array.from(shownAt(selected()[0]))"); i = ev("selected()[0].id"); was = ev("i => { const f = fxById(i), P = f._p3, K = eyeOf(project.zones[0]); return seenAt(K, [P[0], P[1], P[2]]); }", i)
          check(f"from {name}: dragged as seen, the eye and the rig as they were", near([p1[0] - was[0], p1[1] - was[1]], [45, 20], .8) and K() == k and rig() == r0 and list(hand()) == [{'the side': 'flat-x', 'the top': 'flat-y', 'a point of view': 'flat-view'}[name]], [p1[:2], was, hand()])
          undo(); ids = ('T0', 'T1', 'T2', 'T3') if name != 'the side' else ('T0', 'T4', 'T8', 'T12'); pick(*ids); ev("ids => { setHand(project.zones[0], fxById(ids[1]), { by: [.04, 0] }); freshLayout(); commit(); }", list(ids)); still(); ev("distributeSel('x')"); wait(); still(); c = sorted((box(i)[0] + box(i)[2]) / 2 for i in ids); g = [c[i + 1] - c[i] for i in range(3)]; check(f"from {name}: distributed as seen", max(g) - min(g) < .05, g)

      # ---- 7. round a column, a ball and the rings of Unroll: out at one side, in at the other
      for m in ('cylinder', 'sphere'):
          fresh(map=m); r0 = rig(); ev("selectAll()"); wait(); p0 = at(); a = scr(*ends('T3')[0]); drag(a, [a[0] + 300 * z, a[1]]); p1 = at(); w = ev("project.zones[0].w - 2")
          off = max(abs(((q - p - 300 + 1.5 * w) % w) - w / 2) for u, v in zip(p0, p1) for p, q in zip(u[::2], v[::2])); inside = all(1 - .01 <= q <= w + 1.01 for v in p1 for q in v[::2]); l = lit()
          check(f"{m}: all of it moved across turns the picture round it: what goes out at the right comes in at the left, all lit", off < .8 and inside and far([v[1::2] for v in p0], [v[1::2] for v in p1]) < .8 and l[0] == 0 and l[2] == 0 and rig() == r0, [off, inside, l])
          b = boxes(); ev("() => { ui.keepRatio = false; resizeSel(400, selFrame(selected()).h); ui.keepRatio = true; }"); wait(); still(); p2 = at(); c = (b[0] + b[2]) / 2; s = 400 / (b[2] - b[0]); check(f"{m}: then made narrower, as it shows", far(p2, [[c + (v - c) * s if k % 2 == 0 else v for k, v in enumerate(u)] for u in p1]) < .02, [b, boxes()])
      ev("""() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Rings'), replacer))); ui.seen3 = true; ui.snap = false; for (let i = 0; i < 3; i++) project.fixtures.push(newFixture('circle', { id: 'R' + i, name: 'Ring ' + i, cx: 300 + 60 * i, cy: 320, r: 100, pixels: 40, t3: { x: 0, y: 0, z: -80 * i, rx: 0, ry: 0, rz: 0 } })); project.fixtures.push(newFixture('line', { id: 'S', name: 'Strip', x1: 300, y1: 500, x2: 500, y2: 500, pixels: 21, a3: [-100, 0, -400], b3: [100, 0, -400] })); markGeom(); rebuildGeometry(); setSpace({ map: 'unroll' }); selectAll(); set3dView(false); }"""); wait(); still(); p0 = at()
      a = scr(p0[0][20], p0[0][21]); z = ev("ui.view.zoom"); drag(a, [a[0] + 200 * z, a[1]]); p1 = at(); w = 998; turned = max(abs(((q - p - 200 + 1.5 * w) % w) - w / 2) for u, v in zip(p0[:3], p1[:3]) for p, q in zip(u[::2], v[::2])); check("Unroll: rings moved across turn, all of them in the picture; a strip goes across, out of it", turned < .8 and all(0 < q < 1000 for v in p1[:3] for q in v[::2]) and near([q - p for p, q in zip(p0[3][::2], p1[3][::2])], [200] * 21, .8), [turned, p1[3][:4]])

      # ---- 8. a line of Unroll made of several strips
      ARMS = """() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Arms'), replacer))); ui.seen3 = true; ui.snap = false; const g = { id: 'G', name: 'Arms', tag: '', open: false }; project.groups.push(g);
        for (let k = 0; k < 6; k++) for (let j = 0; j < 3; j++) { const t = k * Math.PI / 3, at = r => [r * Math.sin(t), r * Math.cos(t), 0].map(r3), a = at(60 + 60 * j), b = at(120 + 60 * j); project.fixtures.push(newFixture('line', { id: `A${k}${j}`, name: `Arm ${k + 1}.${j + 1}`, x1: 500 + a[0], y1: 320 - a[1], x2: 500 + b[0], y2: 320 - b[1], pixels: 11, a3: a, b3: b, group: 'G' })); }
        markGeom(); rebuildGeometry(); project.zones[0].layers = [newLayer('b-rainbow')]; project.zones[0].layers[0].params['b-rainbow'] = { speed: 0 }; setSpace({ map: 'unroll' }); ui.sel.clear(); set3dView(false); ui.rightTab = 'inspector'; onSelection(); fitView(); }"""
      ev(ARMS); wait(); still(); r0 = rig(); sel = lambda: sorted(ev("[...ui.sel]")); on = lambda i, k=5: scr(*at(i)[0][2 * k:2 * k + 2]); arm = lambda k: [f'A{k}{j}' for j in range(3)]
      pg.mouse.click(*on('A21')); wait(450); a = sel(); pg.mouse.dblclick(*on('A21')); wait(450); b = sel(); pg.mouse.click(*on('A40')); wait(450); c = sel(); pg.keyboard.down('Shift'); pg.mouse.click(*on('A02')); pg.keyboard.up('Shift'); wait(450); d = sel(); pg.mouse.dblclick(*on('A21')); wait(450); e = sel(); pg.mouse.click(*on('A40')); wait(450); f = sel()
      check("a click picks the group, a double-click a line of it, all its strips; then a click another line, Shift one more; a double-click then one strip of it, and from then on a click one", len(a) == 18 and b == arm(2) and c == arm(4) and d == sorted(arm(4) + arm(0)) and e == ['A21'] and f == ['A40'], [len(a), b, c, d, e, f])
      pg.mouse.dblclick(*on('A21')); wait(450); p0 = at(); pg.mouse.move(700, 200); pg.keyboard.press('r'); pg.keyboard.press('r'); wait(); still(); p1 = at(); n = [ev("i => project.fixtures.findIndex(f => f.id === i)", i) for i in arm(2)]; l = lit()
      check("a line turned 180°: the other way round, in its place, the rest as they were", sel() == arm(2) and all(near(q, [1000 - v if k % 2 == 0 else v for k, v in enumerate(p)], .01) if i in n else p == q for i, (p, q) in enumerate(zip(p0, p1))) and rig() == r0 and l[0] == 0, [l, p0[n[0]][:2], p1[n[0]][:2]])
      ev("() => { for (let k = 0; k < 2; k++) { const f = newFixture('circle', { id: 'N' + k, name: 'Ring ' + k, cx: 500, cy: 320, r: 30, pixels: 20, t3: { x: 0, y: 0, z: 200 + 80 * k, rx: 0, ry: 0, rz: 0 } }); project.fixtures.push(f); } markGeom(); commit(); }"); wait(); still(); q = at(*arm(2)); lines = sorted({round(p[1], 1) for p in at()}); check("two rings more in the rig: every line moves up or down, the turned one with them, turned", len(lines) == 8 and all(near(u[::2], v[::2], .01) and u[1] != v[1] for u, v in zip([p1[i] for i in n], q)) and rig() != r0, [lines, q[0][:2]])
      ev(ARMS); wait(); still(); ev("ids => { ui.sel = new Set(ids); onSelection(); }", arm(1) + arm(3) + arm(4)); wait(); p0 = at(); pg.click('#rightBody button[aria-label="Flip left to right"]'); wait(); still(); p1 = at(); check("three lines flipped at once, each in its place", all(near(q, [1000 - v if k % 2 == 0 else v for k, v in enumerate(p)], .01) if i // 3 in (1, 3, 4) else p == q for i, (p, q) in enumerate(zip(p0, p1))))
      ev("ids => { ui.sel = new Set(ids); onSelection(); setHand(project.zones[0], fxById('A10'), null); for (const id of ids.slice(0, 3)) setHand(project.zones[0], fxById(id), { by: [0, .07] }); freshLayout(); commit(); }", arm(1) + arm(3) + arm(4)); wait(); still(); pg.click('#rightBody button[aria-label^="Distribute vertically"]'); wait(); still(); y = [{round(v[1], 2) for v in at(*arm(k))} for k in (1, 3, 4)]; s = sorted(list(v)[0] for v in y); check("each line arranged as one: distributed, its strips still in line", all(len(v) == 1 for v in y) and abs(s[1] - s[0] - (s[2] - s[1])) < .02, y)

    else:
      # ---- 9. each mapping keeps its own: back as it was left, with its zone, in files, when the rig changes
      fresh(); r0 = rig(); pick('T1', 'T5'); KEEP = {}
      for m in ("{ map: 'flat' }", "{ map: 'flat', axis: 'x' }", "{ map: 'cylinder' }", "{ map: 'sphere' }", "{ map: 'unroll' }"):
          ev("m => setSpace(eval('(' + m + ')'))", m); still(); plain = at(); i = len(KEEP); ev("i => { nudge(0, 10 * (i + 1)); rotateSel(15 * (i + 1)); }", i); wait(); still(); KEEP[m] = at(); KEEP[m, 0] = plain
      ev("setSpace(null)"); still(); drawn = at(); back = {}
      for m in list(KEEP):
          if isinstance(m, str): ev("m => setSpace(eval('(' + m + ')'))", m); still(); back[m] = at() == KEEP[m] and KEEP[m] != KEEP[m, 0]
      check("each mapping keeps what was done to it by hand, Flat for each of its sides: back as one left it; with none, where they are drawn", all(back.values()) and near(drawn[1][:2], [230, 200]) and rig() == r0 and hand() == ['flat-z', 'flat-x', 'cylinder', 'sphere', 'unroll'], [back, hand()])
      s0 = ev("serialize(false)"); ok = ev("s => { olm.loadProject(JSON.parse(s)); return serialize(false) === s; }", s0); still(); ev("setSpace({ map: 'cylinder' })"); still(); check("saved and opened again: the same file, word for word, and the same places", ok and at() == KEEP["{ map: 'cylinder' }"])
      ev("() => { const z = project.zones[0]; Object.assign(z, { x: 100, y: 40, w: 500, h: 320 }); commit(); }"); wait(); still()
      # (those drawn in the zone as it is now, against as they were: as far across and down it)
      A = KEEP["{ map: 'cylinder' }"]; ev("() => { const z = project.zones[0]; Object.assign(z, { x: 0, y: 0, w: 1000, h: 640 }); commit(); }"); wait(); still(); check("and the zone back as large as it was: the same", at() == A)
      ev("() => { for (const f of project.fixtures) for (const k of ['x1', 'x2']) f[k] = f[k] * .5 + 10; const z = project.zones[0]; Object.assign(z, { x: 0, y: 0, w: 500, h: 640 }); markGeom(); commit(); }"); wait(); still(); B = at(); check("the zone half as wide, all in it: each as far across it as it was", far([[(v - 1) / 998 if k % 2 == 0 else v / 1000 for k, v in enumerate(u)] for u in A], [[(v - 1) / 498 if k % 2 == 0 else v / 1000 for k, v in enumerate(u)] for u in B]) < .001)
      # several made smaller together stay together when the rig gets larger, though Flat fits all of it again
      fresh(); ev("() => { const at = [[-150, 150], [0, 150], [0, 0], [-150, 0]], g = at.map((p, i) => newFixture('line', { id: 'Q' + i, name: 'Side ' + i, x1: 600 + 10 * i, y1: 100, x2: 600 + 10 * i, y2: 200, pixels: 16, a3: [...p, 200], b3: [...at[(i + 1) % 4], 200] })); project.fixtures.push(...g); markGeom(); rebuildGeometry(); commit(); }"); still(); Q = [f'Q{i}' for i in range(4)]
      joined = lambda: max(max(abs(p - q) for p, q in zip(ends(f'Q{i}')[1], ends(f'Q{(i + 1) % 4}')[0])) for i in range(4)); pick(*Q); ev("() => { resizeSel(120, 120); nudge(-200, 60); rotateSel(30); }"); wait(); still(); j0 = joined(); ev("() => { move3(fxById('T3'), [500, 260, 0]); markGeom(); commit(); }"); wait(); still(); j1 = joined()
      check("a square made smaller, moved and turned as one: its corners still meet when the rig gets larger and Flat fits all of it again", j0 < .01 and j1 < .01, [j0, j1])

      # ---- 10. Reset, and one or several back by the menu
      fresh(both=True); pick('T1', 'T2', 'T9'); p0 = at(); ev("nudge(-30, 40)"); wait(700); still(); ev("() => { ui.rightTab = 'content'; renderRight(); }"); wait(200); h = pg.locator('#mapReset'); n0 = ev("hist.idx"); was = h.count(); way = ev("() => { $('#mapReset').click(); drawView(); return project.fixtures.filter(f => f._fly).length; }"); wait(); still()
      check("Reset, beside the mapping's name, only when something was moved: they go back to where it puts them, seen on their way, one step of undo", was == 1 and way == 3 and at() == p0 and hand() is None and h.count() == 0 and ev("hist.idx") == n0 + 1, [was, way, h.count()]); undo(); check("undone: moved again, and Reset there", hand('flat-z') is not None and len(hand('flat-z')) == 3 and h.count() == 1)
      pick('T1'); pg.mouse.click(*scr(*[(p + q) / 2 for p, q in zip(*ends('T1'))]), button='right'); wait(); it = pg.locator('.menu button', has_text='Back to where Flat puts it'); n = it.count(); it.click(); wait(); still(); check("one back by its menu, the others as they are", n == 1 and sorted(hand('flat-z')) == ['T2', 'T9'] and at('T1')[0] == p0[1], [n, hand('flat-z')])
      pg.mouse.click(*scr(*[(p + q) / 2 for p, q in zip(*ends('T0'))]), button='right'); wait(); n = pg.locator('.menu button', has_text='Back to where').count(); pg.keyboard.press('Escape'); check("not in the menu of one that wasn't moved", n == 0)

      # ---- 11. over to another zone, by dragging it there
      TWO = """m => { const a = project.zones[0], b = newZone({ id: 'ZB', name: 'Right', x: 700, y: 0, w: 300, h: 640 }); b.layers = [newLayer('b-solid')]; b.layers[0].params['b-solid'] = { color: [0, 0, 1, 1] }; a.w = 700; project.zones.push(b); if (m) setSpaceOf(b, { map: m }); commit(); ui.zone = a.id; }"""
      for m in (None, 'cylinder'):
          fresh(); ev(TWO, m); wait(); still(); z = ev("ui.view.zoom"); pick('T2'); s0 = space('T2'); a = scr(*[(p + q) / 2 for p, q in zip(*ends('T2'))]); b = scr(850, 300); drag(a, b); wait(600); still(); f = ev("() => { const f = fxById('T2'), c = [0, 1].map(k => (shownBox(f)[k ? 'y0' : 'x0'] + shownBox(f)[k ? 'y1' : 'x1']) / 2); return { c, by: f._in && f._in.id, light: Array.from(f._col.slice(0, 3)), z: [0, 1].map(i => project.zones[i]).map(z => { let n = 0; eachIn(z, f, () => n++); return n; }), hand: project.zones.some(z => z.hand) }; }"); say = pg.locator('#toasts').inner_text()
          check(f"dragged onto another zone{' with a mapping' if m else ''}: that one's from then on, lit by it{', laid out by it' if m else ', there where it was let go'}; in space where it stood", f['z'] == [0, 21] and f['light'][2] > 200 and f['light'][0] < 5 and space('T2') == s0 and not f['hand'] and 'Tube 3 is lit by Right now' in say and (f['by'] == 'ZB' if m else near(f['c'], [850, 300], 1)), [f, say]); n = ev("hist.idx"); undo(); check("one step of undo", ev("() => { let n = 0; eachIn(project.zones[0], fxById('T2'), () => n++); return n; }") == 21 and ev("hist.idx") == n - 1)
      fresh(); ev(TWO, 'unroll'); wait(); still(); r0 = rig(); pick('T1', 'T5', 'BAR'); a = scr(*ends('BAR')[0]); drag(a, [a[0] + 250 * z, a[1]]); wait(300); still(); a = ev("project.fixtures.filter(f => f._in && f._in.id === 'ZB').length"); check("several dragged partly over it: all still their own zone's, what is outside its picture dark", a == 0 and rig() == r0 and lit()[0] == 0, [a, lit()]); undo()

      # ---- 12. files and their repair, what is deleted, a zone duplicated, an operator's copy
      fresh(); pick('T1', 'T2'); ev("nudge(-30, 40)"); wait(700); still(); r = ev("""() => { const s = JSON.parse(serialize(false)), H = s.zones[0].hand['flat-z'], id = Object.keys(H); Object.assign(H, { GONE: { by: [.1, .1] }, T3: { by: ['x', 1], own: [1, 0, 0] }, T4: { as: [2, 0, 0, 2], by: [0, 0], nonsense: 1 }, T5: { by: [1e9, 0] }, T6: 7, T7: { own: [1, 0, 0, 1] }, T8: { turn: 1.25, drawn: 'yes' }, T10: { by: [NaN, null] } });
        s.zones[0].hand.cone = { T1: { by: [.1, 0] } }; s.zones[0].hand.sphere = []; const p = hydrate(s); return p.zones[0].hand; }""")
      check("a file with nonsense in it: what makes sense stays, the rest goes", list(r) == ['flat-z'] and sorted(r['flat-z']) == ['T1', 'T2', 'T4', 'T8'] and r['flat-z']['T4'] == {'as': [2, 0, 0, 2]} and r['flat-z']['T8'] == {'turn': .25}, r)
      pick('T2'); ev("deleteSel()"); wait(); n = hand('flat-z'); undo(); check("one deleted, what was done to it goes with it, and comes back with an undo", sorted(n) == ['T1'] and sorted(hand('flat-z')) == ['T1', 'T2'], n)
      ev("duplicateZone(project.zones[0])"); wait(); a = ev("project.zones.map(z => z.hand && Object.keys(z.hand['flat-z']))"); undo(); check("a zone duplicated: as it is", a == [['T1', 'T2'], ['T1', 'T2']], a)
      a = ev("() => { const d = JSON.parse(serialize(false)); d.zones[0].hand = { 'flat-z': { T1: { by: [.5, .5] } } }; return JSON.parse(contentOf(JSON.stringify(d))).zones[0].hand; }"); check("an operator's copy leaves it alone", a == ev("project.zones[0].hand"), a)

      # ---- 13. drawing there with Flat: each just where it is drawn, in space, lit by its zone
      last = lambda: ev("(() => { const f = project.fixtures[project.fixtures.length - 1], b = shownBox(f), D = fixtureBounds(f), z = project.zones[0]; return { type: f.type, id: f.id, a3: f.a3, b3: f.b3, t3: f.t3, p3: f.p3, r: f.r, w: f.w, h: f.h, n: f._n, sel: [...ui.sel].join() === f.id, tool: ui.tool, box: [b.x0, b.y0, b.x1, b.y1], drawn: D.x0 >= z.x && D.y0 >= z.y && D.x1 <= z.x + z.w && D.y1 <= z.y + z.h }; })()")
      fresh(); k0 = K(); inside = lambda x, y: [k0['x'] + k0['s'] * x, k0['y'] - k0['s'] * y]; S = lambda x, y: scr(*inside(x, y)); mid = 0   # (its rig's middle: from Z -150 to 150)
      pg.keyboard.press('l'); drag(S(-120, 150), S(80, 40), ['Alt']); f = last(); check("a strip: from where one presses to where one lets go, at the middle of the rig's depth", f['type'] == 'line' and near(f['a3'], [-120, 150, mid], .7) and near(f['b3'], [80, 40, mid], .7) and f['n'] == 24 and f['sel'] and f['tool'] == 'select' and f['drawn'] and K() == k0 and hand() is None, f)
      n = ev("hist.idx"); undo(); check("one step of undo", ev("project.fixtures.length") == 17 and ev("hist.idx") == n - 1)
      pg.keyboard.press('l'); a = S(*[-150, 200]); b = S(150, -100); drag([a[0] + 4, a[1] - 3], [b[0] - 5, b[1] + 2]); f = last(); check("begun and ended close to others' ends it joins them, in space too, the nearest ones", near(f['a3'], [-150, 200, 150], .001) and near(f['b3'], [150, -100, 150], .001), f); undo()
      ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('c'); drag(S(0, 50), S(60, 50), ['Alt']); f = last(); check("a circle from its middle, facing the eye", f['type'] == 'circle' and abs(f['r'] - 60) < .7 and near([f['t3'][q] for q in ('x', 'y', 'z', 'rx', 'ry', 'rz')], [0, 50, mid, 0, 0, 0], .7) and f['n'] == 38 and near(f['box'], inside(-60, 110) + inside(60, -10), 1.6), f); undo()
      ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('m'); drag(S(-100, 80), S(20, 0), ['Alt']); f = last(); check("a matrix, as many pixels as so large in space", f['type'] == 'matrix' and abs(f['w'] - 120) < .7 and abs(f['h'] - 80) < .7 and f['n'] == 96 and near([f['t3'][q] for q in ('x', 'y', 'z')], [-40, 40, mid], .7), f); undo()
      ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('d'); pg.mouse.click(*S(30, 60)); wait(); still(); f = last(); check("a dot, the tool still in hand", f['type'] == 'dot' and near([f['t3'][q] for q in ('x', 'y', 'z')], [30, 60, mid], .7) and f['tool'] == 'dot', f); pg.keyboard.press('Escape'); undo()
      ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('p'); [(pg.mouse.click(*S(x, y)), wait(40)) for x, y in ((-100, 100), (0, 160), (90, 60))]; pg.keyboard.press('Enter'); wait(); still(); f = last(); check("a path through its places", f['type'] == 'path' and f['p3'] and near(f['p3'], [-100, 100, mid, 0, 160, mid, 90, 60, mid], 3.2) and f['drawn'], f); undo()
      ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('n'); drag(S(-100, 0), S(-60, 60), ['Alt']); drag(S(60, 0), S(100, -40), ['Alt']); pg.keyboard.press('Enter'); wait(); still(); f = last(); q = ev("(() => { const f = project.fixtures[project.fixtures.length - 1]; return [f.pts.length, f.ctl && f.ctl.length, [0, 1].map(i => seenAt(eyeOf(project.zones[0]), placeOf3(f, f.pts[2 * i], f.pts[2 * i + 1])))]; })()"); check("a curve with its handles", f['type'] == 'path' and f['t3'] and q[0] == 4 and q[1] == 8 and K() == k0 and near(q[2][0], inside(-100, 0), 1) and near(q[2][1], inside(60, 0), 1), [f, q]); undo()
      pick('T4'); pg.keyboard.press('l'); drag(S(-20, 150), S(20, 150), ['Alt']); f = last(); check("with one selected: as deep as that one", near([f['a3'][2], f['b3'][2]], [50, 50], .01), f); undo()
      pg.keyboard.press('l'); pg.mouse.click(*S(0, 150)); wait(); still(); f = last(); check("a click: one of the usual size, its middle there", near(f['a3'], [-100, 150, f['a3'][2]], .7) and near(f['b3'], [100, 150, f['a3'][2]], .7), f); undo()
      ev("ui.sel.clear(); onSelection()"); pg.mouse.click(*S(20, 160), button='right'); wait(); pg.locator('.menu button', has_text='Add a ring here').click(); wait(); still(); f = last(); check("Add a ring here, from the menu", f['type'] == 'circle' and near([f['t3']['x'], f['t3']['y']], [20, 160], 6) and pg.locator('.modal').count() == 0, f); undo()
      # an end moved there by hand is no corner: what one draws close to it isn't joined to it in space
      pick('BAR'); ev("nudge(40, 90)"); wait(700); still(); e = ends('BAR')[0]; pg.keyboard.press('l'); a = scr(*e); drag([a[0] + 3, a[1] + 2], [a[0] + 90 * z, a[1] + 50 * z]); f = last(); check("where one was moved to by hand, no corner of it to join", f['a3'] != [-150, 200, 150] and near(f['box'][:2], [e[0] + 3 / z, e[1] + 2 / z], 1.5), [f, e])

      # ---- 14. and with the others: it stays where it is drawn, lying flat in space there, and nothing else moves
      got = {}
      for m in ('cylinder', 'sphere', 'unroll'):
          fresh(map=m); p0 = at(); z = ev("ui.view.zoom"); r0 = rig(); one = {}
          for t, key, a, b, want in (('line', 'l', (120, 80), (320, 200), [120, 80, 320, 200]), ('circle', 'c', (600, 400), (680, 400), [520, 320, 680, 480]), ('matrix', 'm', (700, 60), (860, 160), [705, 65, 855, 155]), ('dot', 'd', (420, 500), (420, 500), [420, 500, 420, 500])):
              ev("ui.sel.clear(); onSelection()"); pg.keyboard.press(key); drag(scr(*a), scr(*b), ['Alt']) if t != 'dot' else (pg.mouse.click(*scr(*a)), wait(), still()); f = last(); one[t] = f['type'] == t and near(f['box'], want, 1.5) and not f['a3'] and not f['t3'] and at()[:17] == p0 and hand(m) == {f['id']: {'drawn': True}}; pg.keyboard.press('Escape'); l = lit() if t == 'line' else [0]; one[t] = one[t] and l[0] == 0; undo()
          ev("ui.sel.clear(); onSelection()"); pg.keyboard.press('p'); [(pg.mouse.click(*scr(x, y)), wait(40)) for x, y in ((100, 500), (200, 560), (300, 500))]; pg.keyboard.press('Enter'); wait(); still(); f = last(); one['path'] = f['type'] == 'path' and not f['p3'] and near(f['box'], [100, 500, 300, 560], 3) and at()[:17] == p0; undo()
          pg.mouse.click(*scr(500, 600), button='right'); wait(); pg.locator('.menu button', has_text='Add a strip here').click(); wait(); still(); f = last(); one['menu'] = near(f['box'], [400, 600, 600, 600], 6) and pg.locator('.modal').count() == 0 and at()[:17] == p0
          # dragged, it goes with the hand; back to the mapping, it is laid out as the others
          a = scr((f['box'][0] + f['box'][2]) / 2, f['box'][1]); drag(a, [a[0] + 50 * z, a[1] - 30 * z]); g = last(); one['dragged'] = near([q - p for p, q in zip(f['box'], g['box'])], [50, -30, 50, -30], .8) and at()[:17] == p0
          ev("resetHand(project.zones[0], selected())"); wait(); still(); one['laid out'] = hand() is None and (len({round(v[1], 1) for v in at()}) == 18 if m == 'unroll' else last()['box'] != g['box']); got[m] = one; one['the rig'] = rig().startswith(r0[:-1])
      check("Cylinder, Sphere and Unroll: a strip, a circle, a matrix, a dot, a path and the menu's Add stay where they are drawn, lit there, lying flat in space, nothing else moving; dragged; and laid out as the others when sent back", all(all(v.values()) for v in got.values()), got)

      # ---- 15. copies
      fresh(); pick('T1'); ev("ui.snap = true; duplicateSel()"); wait(); still(); f = last(); check("a copy: 20 to the right and down in space", near(f['a3'], [-30, 80, 150]), f); undo()
      pick('T1'); ev("copySel(); ui.snap = false"); ev("(p) => pasteFixtures(clip, p)", inside(60, 60)); wait(); still(); f = last(); check("pasted at a place there: that is where it shows", near(f['a3'], [60, 160, 150], .02) and near(f['b3'], [60, -40, 150], .02) and hand() is None, f); undo()
      got = {}
      for m in MAPS:
          fresh(map=m); pick('T1'); ev("() => { nudge(0, 30); flipSel(false); }"); wait(700); still(); h = ev("handOf(project.zones[0], fxById('T1'))"); ev("duplicateSel()"); wait(); still(); f = last(); a = ev("id => handOf(project.zones[0], fxById(id))", f['id']); undo()
          pick('T1'); ev("copySel()"); ev("pasteFixtures(clip, [300, 420])"); wait(); still(); g = last(); c = [(g['box'][0] + g['box'][2]) / 2, (g['box'][1] + g['box'][3]) / 2]; got[m] = [a == h, near(c, [300, 420], .6), round(sum((p - q) ** 2 for p, q in zip(g['a3'], [-50, 100, 150])) ** .5) < 400]; undo()
      check("a copy is laid out as its original was by hand, and pasted at a place shows there, with every mapping", all(all(v) for v in got.values()), got)

      # ---- 16. beside the 3D: what is dragged in the 2D stays in the 3D; dragged in the 3D, the 2D follows
      fresh(both=True); r0 = rig(); pick('T1'); a = scr(*ends('T1')[0]); z = ev("ui.view.zoom"); pg.mouse.click(a[0], a[1] + 40); wait(); h2 = heads(); p0 = at('T1'); S3 = "() => { const s = pick3.find(s => s.f.id === 'T1'); return Array.from(s.sp); }"; t0 = ev(S3); drag([a[0], a[1] + 40], [a[0] + 60 * z, a[1] + 40]); p1 = at('T1'); t1 = ev(S3); b = ev("() => { const r = pane3().cv.getBoundingClientRect(), s = pick3.find(s => s.f.id === 'T1'); return [r.left + s.sp[20], r.top + s.sp[21]]; }"); pg.mouse.click(*b); wait(); h3 = heads()
      check("side by side, dragged in the 2D the 3D stays as it is; Arrange in one, In space in the other", near([p1[0][0] - p0[0][0]], [60], .8) and rig() == r0 and t0 == t1 and 'arrange' in h2 and 'in space' not in h2 and 'in space' in h3 and 'arrange' not in h3, [t0[:4], t1[:4], h2, h3])
      k0 = K(); p0 = at('T1')[0]; ev("() => { move3(fxById('T1'), [10, 20, 0]); markGeom(); commit(); }"); wait(); still(); p1 = at('T1')[0]; check("moved in the 3D, the 2D follows: as far as one sees it, from where it was put by hand", K() == k0 and near([p1[0] - p0[0], p1[1] - p0[1]], [10 * k0['s'], -20 * k0['s']], .02), [p0[:2], p1[:2]])

    check("no page errors", not errs, errs[:4])
    br.close()
finally: bridge.terminate()
print("FAILED:", fails if fails else "none")
