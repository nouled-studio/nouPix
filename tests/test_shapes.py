# + Add 3D: in the 3D view + Add gives ready-made shapes, drawn, and Import… models and lists of pixels; on the canvas
# they are + Add and SVG… as before. Each shape's strips in space (how many, how big, meeting where they should), its
# window (the numbers, what they make, Enter and Esc, kept for the next), a second one beside the first on its floor, its
# sketch on the canvas, undo, files. The mapping's picture: as fine as the screen, the content on the canvas with the
# strips over it, the rig in the light its LEDs send, following both.
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8325
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_context(viewport={"width": 1440, "height": 950}, device_scale_factor=2).new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    wait = lambda ms=120: pg.wait_for_timeout(ms)
    fresh = lambda on='true': ev("on => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Shapes'), replacer))); ui.seen3 = true; set3dView(on); $$('.toast').forEach(t => t.remove()); }", on == 'true')
    foot = lambda: [t.upper() for t in pg.locator('.fxfoot button').all_inner_texts()[:2]]
    items = lambda: pg.locator('.menu button[role=menuitem]').all_inner_texts()

    # ---- 1. what the buttons are for, on the canvas and in the 3D view
    fresh('false'); wait()
    check("on the canvas: + Add and SVG…", foot() == ['+ ADD', 'SVG…'], foot())
    pg.click('#btnAddFx'); wait()
    check("+ Add: the 2D fixtures, nothing else", items() == ['Line / strip', 'Matrix', 'Circle / ring', 'Dot (one big pixel)', 'Path (draw on stage)'], items()); pg.keyboard.press('Escape')
    pg.click('.stagebar label:has(#v3d)'); wait(200)
    check("in the 3D view: + Add 3D and Import…", foot() == ['+ ADD 3D', 'IMPORT…'], foot())
    with pg.expect_file_chooser(timeout=5000) as fc: pg.click('#btnImportSvg')
    check("Import… opens models and lists of pixels", ev("$('#file3d').accept") == '.obj,.stl,.gltf,.glb,.dxf,.csv'); fc.value.set_files([])
    pg.click('#btnAddFx'); wait(200); names = items()
    check("+ Add 3D: twelve shapes, the pyramid among them", names == ['Cube', 'Pyramid', 'Diamond', 'Frames', 'Arches', 'Rings', 'Column', 'Cone', 'Spiral', 'Sphere', 'Dome', 'Hanging tubes'], names)
    drawn = ev("$$('.mgrid canvas').map(c => { const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 40) n++; return [n, c.width === Math.round(c.clientWidth * devicePixelRatio)]; })")
    check("each drawn, as fine as the screen", all(n > 150 and fine for n, fine in drawn), drawn)
    check("the menu fits in the window", ev("(() => { const b = $('.menu').getBoundingClientRect(); return b.left >= 0 && b.top >= 0 && b.right <= innerWidth && b.bottom <= innerHeight; })()"))
    pg.keyboard.press('Escape')
    menu = ev("(() => { projectMenu($('#btnFile')); const t = $$('.menu button').map(b => b.textContent); $$('.menu').forEach(m => m.remove()); canvasMenu({ clientX: 500, clientY: 300 }, 100, 100); const c = $$('.menu button').map(b => b.textContent); $$('.menu').forEach(m => m.remove()); return [t, c]; })()")
    check("every import in the Project menu; the .mad file there only", [t for t in menu[0] if t.startswith('Import')] == ['Import SVG…', 'Import 3D model (beta)…', 'Import pixels (CSV)…', 'Import .mad file (beta)…'] and not any('.mad' in t for t in menu[1]), menu)

    # ---- 2. a pyramid, through its window
    def shape(name):
        pg.click('#btnAddFx'); wait(80); pg.locator('.mgrid button', has_text=name).click(); wait(150)
    field = lambda label: pg.locator(f'.shape3 input[aria-label="{label}"]')
    shape('Pyramid')
    check("its window: a picture, its size, its sides, the pixels; what it makes", pg.inner_text('.shape3 header') == 'Pyramid' and [i.get_attribute('aria-label') for i in pg.locator('.shape3 input').all()] == ['Size W', 'Size H', 'Sides', 'Pixels each'] and '8 strips · 384 pixels' in pg.inner_text('.shape3 .mb'), pg.inner_text('.shape3 .mb'))
    check("its picture as fine as the screen", ev("(() => { const c = $('.shape3 canvas'), b = c.getBoundingClientRect(); return Math.abs(c.width - (b.width - 2) * devicePixelRatio) <= 1 && c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some(v => v > 200); })()"))
    field('Sides').fill('3'); field('Pixels each').fill('60'); wait(80)
    check("its numbers changed, what it makes follows", '6 strips · 360 pixels' in pg.inner_text('.shape3 .mb'), pg.inner_text('.shape3 .mb'))
    pg.keyboard.press('Escape'); wait(80); check("Esc closes it, nothing added", pg.locator('.shape3').count() == 0 and ev("project.fixtures.length") == 0)
    shape('Pyramid'); check("opened again, its numbers as left", field('Sides').input_value() == '3')
    field('Sides').fill('4'); field('Size W').fill('200'); field('Size H').fill('150'); field('Pixels each').fill('20'); pg.keyboard.press('Enter'); wait(200)
    P = ev("project.fixtures.map(f => [f.name, f.type, f._n, f.a3, f.b3])"); top = [p for p in P if p[0].startswith('Edge')]
    check("Enter adds it: four strips round its base, four up to its tip, a group, all selected", len(P) == 8 and all(p[1] == 'line' and p[2] == 20 for p in P) and ev("project.groups.map(g => g.name)") == ['Pyramid'] and ev("ui.sel.size") == 8, P[:2])
    check("the edges meet at the tip, over the middle", len({tuple(p[4]) for p in top}) == 1 and top[0][4] == [0, 75, 0], [p[4] for p in top])
    check("its base as wide as asked, level", all(abs(math.dist(p[3], p[4]) - 200) < .01 and p[3][1] == p[4][1] == -75 for p in P if p[0].startswith('Base')))
    check("in view: the 3D view fits it", ev("(() => { const C = cam3(), M = camM(C); return project.fixtures.every(f => [f.a3, f.b3].every(p => { const [x, y] = proj3(C, M, p); return x > 0 && y > 0 && x < VW && y < VH; })); })()"))
    box = lambda g: ev("g => { const id = project.groups.find(x => x.name === g).id, B = bounds3(project.fixtures.filter(f => f.group === id)); return [B.lo, B.hi]; }", g)
    a = box('Pyramid'); shape('Pyramid'); pg.click('#shapeOk'); wait(200); b = box('Pyramid 2')
    check("a second one stands beside the first, on the same floor, with a name of its own", b[0][0] > a[1][0] and abs(b[0][1] - a[0][1]) < .01 and abs(b[0][2] - a[0][2]) < .01, [a, b])
    ev("undo()"); wait(); check("one step of undo takes it away", ev("[project.fixtures.length, project.groups.length]") == [8, 1])
    ev("() => { project.fixtures.forEach(f => move3(f, [0, 0, 5000])); markGeom(); commit(); }"); shape('Cube'); pg.click('#shapeOk'); wait(150)
    c = box('Cube'); check("where there is room it stays in the middle", c == [[-200, -200, -200], [200, 200, 200]], c)

    # ---- 3. every shape: its strips, its size, its sketch, what a file keeps
    want = { 'cube': (12, 'line', [400, 400, 400]), 'pyramid': (8, 'line', [400, 300, 400]), 'diamond': (12, 'line', [300, 500, 300]), 'frames': (6, 'path', [400, 300, 600]), 'arches': (6, 'path', [400, 350, 600]), 'rings': (5, 'path', [400, 300, 400]),
             'column': (12, 'line', [300, 450, 300]), 'cone': (12, 'line', [350, 500, 350]), 'spiral': (1, 'path', [300, 450, 300]), 'sphere': (12, 'path', [400, 400, 400]), 'dome': (65, 'line', [500, 250, 475.528]), 'tubes': (36, 'line', [500, 300, 500]) }
    bad = []
    for id, (n, kind, size) in want.items():
        fresh(); got = ev("""id => { addShape(id, shapeOf(id).set); const F = project.fixtures, W = project.settings.compW, H = project.settings.compH, box = boxOf3(F.flatMap(f => f.p3 ? Array.from({ length: f.p3.length / 3 }, (_, i) => f.p3.slice(3 * i, 3 * i + 3)) : [f.a3, f.b3]));
          const inside = F.every(f => { for (let i = 0; i < f._pts.length; i += 2) if (!(f._pts[i] > 0 && f._pts[i] < W && f._pts[i + 1] > 0 && f._pts[i + 1] < H)) return false; return true; });
          const before = serialize(); olm.loadProject(JSON.parse(before)); ensurePatch();
          return { n: F.length, kinds: [...new Set(F.map(f => f.type))], size: box.hi.map((v, q) => v - box.lo[q]), mid: box.lo.map((v, q) => (v + box.hi[q]) / 2), inside, names: new Set(F.map(f => f.name)).size, px: F.every(f => f._n === shapeOf(id).set.px), same: serialize() === before && project.fixtures.every(has3), groups: project.groups.length }; }""", id)
        ok = got['n'] == n and got['kinds'] == [kind] and all(abs(x - y) < 6 for x, y in zip(got['size'], size)) and abs(got['mid'][1]) < .01 and all(abs(got['mid'][q]) < size[q] * .06 for q in (0, 2)) and got['inside'] and got['names'] == n and got['px'] and got['same'] and got['groups'] == (0 if n == 1 else 1)
        if not ok: bad.append([id, got])
    check("all twelve: as many strips, as big as said, round the middle, sketched on the canvas, kept by a file", not bad, bad[:2])
    fresh(); ev("addShape('frames', { w: 200, h: 100, d: 0, n: 1, px: 60 })"); wait()
    check("a frame is one closed strip round its four corners", ev("(() => { const f = project.fixtures[0]; return f.closed && f.p3.length === 12 && closed3(f) && f._n === 60; })()") and abs(ev("(() => { const P = project.fixtures[0]._p3, n = P.length / 3; return Math.hypot(P[0] - P[3 * n - 3], P[1] - P[3 * n - 2], P[2] - P[3 * n - 1]); })()") - 10) < .1)
    ev("addShape('arches', { w: 200, h: 60, d: 0, n: 1, px: 40 })"); wait(); check("an arch lower than half its width is half an oval from the floor", ev("(() => { const f = project.fixtures[1], y = f.p3.filter((_, i) => i % 3 === 1); return f.p3.length === 75 && Math.abs(Math.max(...y) - Math.min(...y) - 60) < 0.01 && y[0] === y[24]; })()"))
    hubs = lambda d: ev("d => { const S = domeStruts(d), k = new Set(S.flat().map(p => p.map(v => v.toFixed(3)).join())); return [S.length, k.size, S.flat().every(p => Math.abs(Math.hypot(...p) - 1) < 1e-9)]; }", d)
    check("the dome's struts and hubs are a geodesic dome's: 25 and 11, 65 and 26, 165 and 61, 250 and 91", [hubs(d) for d in (1, 2, 3, 4)] == [[25, 11, True], [65, 26, True], [165, 61, True], [250, 91, True]], [hubs(d) for d in (1, 2, 3, 4)])
    s = ev("(() => { const { set, strips } = shapeStrips('pyramid', { w: -5, h: 'x', n: 1000, px: 0 }); return [set, strips.length]; })()")
    check("numbers out of range are kept in it", s == [{'w': 10, 'h': 300, 'n': 24, 'px': 1}, 48], s)
    fresh(); ev("addShape('spiral', { t: 0 })"); wait(); check("a spiral to a point: one strip, named Spiral, no group", ev("(() => { const f = project.fixtures[0], n = f.p3.length; return f.name === 'Spiral' && !project.groups.length && Math.hypot(f.p3[n - 3], f.p3[n - 1]) < 0.01; })()"))
    ev("addShape('spiral', {})"); check("…the next Spiral 2", ev("project.fixtures[1].name") == 'Spiral 2')

    # ---- 4. the mapping's picture
    fresh(); ev("() => { addShape('cube', { px: 60 }); ui.sel.clear(); onSelection(); set3dView(true); ui.rightTab = 'content'; setSpace({ map: 'cubic' }); renderRight(); }"); wait(500)
    look = """() => { const c = $('.mapprev canvas'), x = c.getContext('2d'), w = c.width, h = c.height, P = mapPrev.plan, k = devicePixelRatio, D = x.getImageData(0, 0, w, h).data, at = (X, Y) => { const i = 4 * (Math.round(Y * k) * w + Math.round(X * k)); return [D[i], D[i + 1], D[i + 2]]; };
      let lit = 0, white = 0; for (let Y = 0; Y < h; Y++) for (let X = 0; X < w; X++) { const i = 4 * (Y * w + X), m = Math.max(D[i], D[i + 1], D[i + 2]); if (X > P.half * k + 4 && m > 150) lit++; if (X < P.half * k - 4 && Math.min(D[i], D[i + 1], D[i + 2]) > 200) white++; }
      return { w, css: c.getBoundingClientRect().width, lit, white, mid: at(P.x + P.cw * 0.03, P.y + P.ch * 0.1), segs: P.segs.length, box: !!P.box, area: (w - P.half * k) * h }; }"""
    m = ev(look)
    check("as fine as the screen: a point for each of the screen's own", abs(m['w'] - m['css'] * 2) <= 1, [m['w'], m['css']])
    check("the canvas with what plays on it, the strips as white lines over it, the box's six sides", max(m['mid']) > 40 and m['white'] > 300 and m['box'], m)
    check("the rig in thin lines, in light: some of the picture, not blobs", 300 < m['lit'] < m['area'] * .12, m)
    ev("toggleBlackout()"); wait(400); d = ev(look); check("blacked out, the rig's side goes dark; the canvas keeps its content", d['lit'] == 0 and max(d['mid']) > 40, d); ev("toggleBlackout()"); wait(400)
    ev("() => { const z = project.zones[0]; z.layers = []; commit(); }"); wait(500); e = ev(look)
    check("nothing playing: black behind the strips, which still show", max(e['mid']) < 12 and e['white'] > 300 and e['lit'] == 0, e)
    ev("() => { undo(); setSpace({ map: 'flat', axis: 'z' }); drawMapPreview(); }"); wait(300); f = ev(look)
    check("another mapping, another picture: seen from the front, no box", not f['box'] and f['white'] != m['white'], [f['white'], m['white']])
    t = ev("() => { const at = mapPrev.at; return new Promise(r => setTimeout(() => r([at, mapPrev.at, viewFrame !== undefined]), 700)); }"); check("it moves with the output's frames", t[1] > t[0], t)
    # its LEDs from full to black: how bright the rig's side is at each step
    fade = """() => { const c = $('.mapprev canvas'), x = c.getContext('2d'), X = Math.ceil(mapPrev.plan.half * devicePixelRatio) + 2;
      return [255, 200, 128, 64, 32, 16, 10, 8, 7, 6, 5, 3, 1, 0].map(v => { for (const f of project.fixtures) for (let i = 0; i < f._n; i++) f._disp.set([v, v * 0.75, v * 0.45], 3 * i);
        drawMapPreview(); const d = x.getImageData(X, 0, c.width - X, c.height).data; let s = 0; for (let i = 0; i < d.length; i += 4) s += Math.max(d[i], d[i + 1], d[i + 2]); return +(4 * s / d.length).toFixed(3); }); }"""
    down = lambda L: all(a >= b for a, b in zip(L, L[1:])) and L[0] > 2 * L[-1] > 0
    strips = ev(fade); ev("""() => { project.fixtures = Array.from({ length: 40 }, (_, i) => newFixture('dot', { id: 'D' + i, cx: 200 + 12 * i, cy: 300, size: 8, t3: { x: 12 * i - 240, y: 90 * Math.sin(i / 4), z: 60 * Math.cos(i / 4), rx: 0, ry: 0, rz: 0 } }));
      markGeom(); markPatch(); commit(); rebuildGeometry(); renderRight(); }"""); wait(400); dots = ev(fade)
    check("a slow fade sinks into the faint strips, with no flash at its end: the rig's side is never brighter for darker LEDs, strips and dots", down(strips) and down(dots), [strips, dots])
    ev("ui.rightTab = 'inspector'; renderRight()"); wait(300); check("another tab open, it is drawn no more", ev("mapPrev") is None)
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
