# 3D models as artists draw them (Import 3D model (beta)…): solid bars, bent tubes, rings, a profile, a spiral, a corner, small balls,
# a panel, a cut-out letter, a cube, each as what lights (the line along its middle, a dot, an outline, its edges), in one
# mesh, as loose triangles (STL), turned any way, touching each other, drawn on both sides; copies as one row; Edges, the
# units guessed, a part's own name, many of them in good time. DXF's curves, bulges, blocks and planes at the places they
# say; glTF's sparse and compressed meshes.
import math, os, struct, sys, tempfile, json, base64
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8327
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

# ---- made-up solids: a cross-section carried along a path, its corners mitred
def sub(a, b): return [x - y for x, y in zip(a, b)]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def unit(a): l = math.hypot(*a) or 1; return [x / l for x in a]
def sweep(path, section, closed=False, up=(0, 0, 1)):
    n, m, V, F = len(path), len(section), [], []
    for i, p in enumerate(path):
        d1 = unit(sub(p, path[i - 1])) if closed or i else None; d2 = unit(sub(path[(i + 1) % n], p)) if closed or i < n - 1 else None
        d1 = d1 or d2; d2 = d2 or d1; t = unit([a + b for a, b in zip(d1, d2)]); side = unit(cross(up, t)); top = unit(cross(t, side)); k = 1 / max(.2, sum(a * b for a, b in zip(d1, t)))
        for x, y in section: V.append([p[q] + side[q] * x * k + top[q] * y for q in range(3)])
    for i in range(n if closed else n - 1):
        for j in range(m): F.append([i * m + j, i * m + (j + 1) % m, (i + 1) % n * m + (j + 1) % m, (i + 1) % n * m + j])
    if not closed: F += [list(range(m))[::-1], [(n - 1) * m + j for j in range(m)]]
    return V, F
disc = lambda r, k=8: [(r * math.cos(math.tau * i / k), r * math.sin(math.tau * i / k)) for i in range(k)]
square = lambda s: [(-s / 2, -s / 2), (s / 2, -s / 2), (s / 2, s / 2), (-s / 2, s / 2)]
def ball(c, r, k=8, rows=6):
    V = [[c[0], c[1] + r, c[2]]] + [[c[0] + r * math.sin(math.pi * i / rows) * math.cos(math.tau * j / k), c[1] + r * math.cos(math.pi * i / rows), c[2] + r * math.sin(math.pi * i / rows) * math.sin(math.tau * j / k)] for i in range(1, rows) for j in range(k)] + [[c[0], c[1] - r, c[2]]]
    F = [[0, 1 + (j + 1) % k, 1 + j] for j in range(k)] + [[len(V) - 1, 1 + (rows - 2) * k + j, 1 + (rows - 2) * k + (j + 1) % k] for j in range(k)] + [[1 + i * k + j, 1 + i * k + (j + 1) % k, 1 + (i + 1) * k + (j + 1) % k, 1 + (i + 1) * k + j] for i in range(rows - 2) for j in range(k)]
    return V, F
def one(parts):
    V, F = [], []
    for v, f in parts: o = len(V); V += v; F += [[i + o for i in q] for q in f]
    return V, F
def obj(objs):
    out, n = [], 0
    for name, (V, F) in objs: out += ['o ' + name] + ['v %.6f %.6f %.6f' % tuple(v) for v in V] + ['f ' + ' '.join(str(i + 1 + n) for i in f) for f in F]; n += len(V)
    return '\n'.join(out) + '\n'
def stl(objs, k=1000):
    T = [(V[f[0]], V[f[i]], V[f[i + 1]]) for _, (V, F) in objs for f in F for i in range(1, len(f) - 1)]
    return b'\0' * 80 + struct.pack('<I', len(T)) + b''.join(struct.pack('<12fH', 0, 0, 0, *[c * k for v in t for c in v], 0) for t in T)
def turned(objs, ax=.37, ay=.81, az=-.52):
    def t(p):
        x, y, z = p; y, z = y * math.cos(ax) - z * math.sin(ax), y * math.sin(ax) + z * math.cos(ax); x, z = x * math.cos(ay) + z * math.sin(ay), -x * math.sin(ay) + z * math.cos(ay)
        return [x * math.cos(az) - y * math.sin(az), x * math.sin(az) + y * math.cos(az), z]
    return [(n, ([t(v) for v in V], F)) for n, (V, F) in objs]
arch = [[math.cos(math.pi * i / 32), math.sin(math.pi * i / 32), 1] for i in range(33)]; ring = [[.8 * math.cos(math.tau * i / 48), .8 * math.sin(math.tau * i / 48), 3] for i in range(48)]
helix = [[7 + .4 * math.cos(math.tau * i / 24), .4 * math.sin(math.tau * i / 24), i / 24 * .4] for i in range(97)]; star = [[(1 if i % 2 == 0 else .45) * math.sin(math.pi * i / 5), (1 if i % 2 == 0 else .45) * math.cos(math.pi * i / 5) - 3, 0] for i in range(10)]
U = [(-.012, 0), (.012, 0), (.012, .02), (.010, .02), (.010, .002), (-.010, .002), (-.010, .02), (-.012, .02)]
long = lambda P, closed=False: sum(math.dist(a, b) for a, b in zip(P, P[1:] + (P[:1] if closed else [])))
SCENE = [('Bars', one([sweep([[-1, y, 0], [1, y, 0]], square(.03)) for y in (-1, 0, 1, 2)])), ('Arch', sweep(arch, disc(.02))), ('Ring', sweep(ring, disc(.015), True)), ('Corner', sweep([[2, 0, 0], [3, 0, 0], [3, 1, 0]], square(.04))),
         ('Balls', one([ball([-2 + .15 * (i % 8), 3 + .15 * (i // 8), 0], .025) for i in range(40)])), ('Panel', sweep([[4, 1, 0], [4, 1.5, 0]], [(-.5, -.01), (.5, -.01), (.5, .01), (-.5, .01)])), ('Box', sweep([[5.5, 0, 0], [5.5, .5, 0]], square(.5))),
         ('Ribbon', ([[-3, 1, 0], [-1.5, 1, 0], [-1.5, 1.01, 0], [-3, 1.01, 0]], [[0, 1, 2, 3]])), ('Profile', sweep([[-3, 0, 1], [-1, 0, 1]], U)), ('Spiral', sweep(helix, disc(.02, 6))), ('Star', sweep(star, square(.03), True))]
LONG = {'Bars': 2, 'Arch': long(arch), 'Ring': long(ring, True), 'Corner': 2, 'Panel': 3, 'Ribbon': 1.5, 'Profile': 2, 'Spiral': long(helix), 'Star': long(star, True)}
GIVES = {'Bars': (4, 0), 'Arch': (1, 0), 'Ring': (1, 0), 'Corner': (1, 0), 'Balls': (0, 40), 'Panel': (1, 0), 'Box': (12, 0), 'Ribbon': (1, 0), 'Profile': (1, 0), 'Spiral': (1, 0), 'Star': (1, 0)}

bridge = start_bridge(PORT)
tmp = tempfile.mkdtemp()
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 950})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    wait = lambda ms=150: pg.wait_for_timeout(ms)
    def give(name, data):
        ev("() => { $$('.modal-bg').forEach(m => m.remove()); $$('.toast').forEach(t => t.remove()); olm.loadProject(JSON.parse(JSON.stringify(blankProject('Models'), replacer))); ui.seen3 = true; }")
        p = os.path.join(tmp, name); open(p, 'wb').write(data if isinstance(data, bytes) else data.encode()); pg.set_input_files('#file3d', p); pg.wait_for_selector('.m3imp, .toast', timeout=12000); wait(100)
    said = lambda: {t.split('\n')[0]: t.split('\n')[1] for t in pg.locator('.m3part .m3name').all_inner_texts()}
    total = lambda: pg.inner_text('.m3imp .note')
    # what the parts give, straight from the reader: how many strips and dots, where each strip runs and how long it is
    def shapes(name, data):
        return ev("""([name, b64]) => { const s = atob(b64), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); const m = readModel(name, u.buffer); return modelShapes(m.parts).map(s => ({ n: s.P.name, s: s.strips.length, d: s.dots.length, closed: s.strips.map(q => q.closed), pts: s.strips.map(q => q.p.length),
          long: s.strips.map(q => { let L = q.closed ? v3.far(q.p[0], q.p[q.p.length - 1]) : 0; for (let i = 1; i < q.p.length; i++) L += v3.far(q.p[i], q.p[i - 1]); return L; }), p: s.strips.map(q => q.p), dots: s.dots, edges: s.edges ? s.edges.length : null })); }""", [name, base64.b64encode(data if isinstance(data, bytes) else data.encode()).decode()])

    # ---- 1. solids as what lights
    G = {g['n']: g for g in shapes('a.obj', obj(SCENE))}
    check("each solid as what lights: bars, a bent tube, a ring, a corner, a ribbon, a profile, a spiral, a star one line each; balls dots; a panel its outline; a box its 12 edges", {n: (g['s'], g['d']) for n, g in G.items()} == GIVES, {n: (g['s'], g['d']) for n, g in G.items() if (g['s'], g['d']) != GIVES[n]})
    near = {n: (round(max(G[n]['long']), 3), round(L, 3)) for n, L in LONG.items() if abs(max(G[n]['long']) - L) > .015 * L}
    check("each as long as it is along its middle, within 1.5%", not near, near)
    check("rings and outlines go round, the others have two ends", {n: g['closed'][0] for n, g in G.items() if g['s']} == {n: n in ('Ring', 'Star', 'Panel') for n in GIVES if GIVES[n][0]}, {n: g['closed'][:1] for n, g in G.items()})
    b = G['Bars']['p'][0]; c = G['Corner']['p'][0]
    check("a bar exactly from the middle of one end to the middle of the other, left to right", math.dist(b[0], [-1, -1, 0]) < 1e-6 and math.dist(b[1], [1, -1, 0]) < 1e-6, b)
    check("a corner stays sharp: three points, the corner where the middles meet", len(c) == 3 and math.dist(c[1], [3, 0, 0]) < .01 and math.dist(c[0], [2, 0, 0]) < .01 and math.dist(c[2], [3, 1, 0]) < .01, c)
    off = max(min(math.dist(p, q) for q in arch) for p in G['Arch']['p'][0]); check("a bent tube's line runs along its middle", off < .055, off)
    check("a ball's dot is its middle", any(math.dist(d, [-2, 3, 0]) < 1e-6 for d in G['Balls']['dots']), G['Balls']['dots'][0])
    want = (sum(g[0] for g in GIVES.values()), 40)
    for name, data in [('all in one mesh', obj([('Everything', one([m for _, m in SCENE]))])), ('turned some way', obj([('T', one([m for _, m in turned(SCENE)]))])), ('as loose triangles, in mm (STL)', stl(SCENE))]:
        g = shapes('a.stl' if isinstance(data, bytes) else 'a.obj', data); check(f"the same {name}", (g[0]['s'], g[0]['d']) == want, [(x['s'], x['d']) for x in g])
    # touching, drawn on both sides, a sheet letter
    def slab(a, b): X = list(zip(a, b)); V = [[x, y, z] for x in X[0] for y in X[1] for z in X[2]]; F = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]]; return V, F + [f[::-1] for f in F]
    w = .03; g = shapes('t.obj', obj([('Touch', one([slab([0, 0, 0], [1, w, w]), slab([0, w, 0], [w, 1, w]), slab([1 - w, w, 0], [1, 1, w]), slab([0, 1, 0], [1, 1 + w, w])]))]))[0]
    check("four bars sharing their corners, each face drawn twice: four strips", g['s'] == 4 and sorted(round(l, 2) for l in g['long']) == [.97, .97, 1, 1], g['long'])
    k = 24; V = [[r * math.cos(math.tau * i / k), r * math.sin(math.tau * i / k), z] for z in (0, .01) for r in (.5, .2) for i in range(k)]; F = [f for i in range(k) for j in [(i + 1) % k] for f in ([i, k + i, k + j, j], [2 * k + i, 2 * k + j, 3 * k + j, 3 * k + i], [i, j, 2 * k + j, 2 * k + i], [k + i, 3 * k + i, 3 * k + j, k + j])]
    g = shapes('o.obj', obj([('O', (V, F))]))[0]; check("a letter cut out of a sheet: its outline and its hole, once each, half way through", g['s'] == 2 and all(g['closed']) and all(abs(p[2] - .005) < 1e-9 for q in g['p'] for p in q), [g['s'], g['pts']])

    # ---- 2. the window
    give('scene.obj', obj(SCENE)); S = said()
    check("each part says what it gives", S['Bars'] == '4 strips · 480 px' and S['Balls'] == '40 dots' and S['Box'].startswith('12 strips') and S['Arch'] == '1 strip · 188 px', S)
    seg = lambda part: pg.locator('.m3part').filter(has=pg.locator('b', has_text=part)).locator('.seg').first.locator('button').all_inner_texts()
    check("Edges only where they are something else", seg('Bars') == ['Strips', 'Edges', 'Dots', 'Skip'] and seg('Box') == ['Strips', 'Dots', 'Skip'] and seg('Balls') == ['Dots', 'Skip'], [seg('Bars'), seg('Box'), seg('Balls')])
    pg.locator('.m3part').filter(has=pg.locator('b', has_text='Bars')).locator('.seg button', has_text='Edges').click(); wait(80); check("Edges: a bar's twelve, each bar", said()['Bars'].startswith('48 strips'), said()['Bars'])
    pg.locator('.m3part').filter(has=pg.locator('b', has_text='Bars')).locator('.seg button', has_text='Strips').click(); pg.locator('.m3part').filter(has=pg.locator('b', has_text='Box')).locator('.seg button', has_text='Skip').click(); wait(80)
    check("the total follows", total().startswith('12 strips, 40 dots'), total())
    pg.click('#m3ok'); wait(300); N = ev("project.fixtures.map(f => [f.name, f.type, f._n, !!f.closed])")
    check("imported: a fixture each, one alone with its part's own name, several numbered", len(N) == 52 and ['Arch', 'path', 188, False] in N and any(n[0] == 'Ring' and n[2] in (301, 302) and n[3] for n in N) and [n[0] for n in N[:4]] == ['Bars 1', 'Bars 2', 'Bars 3', 'Bars 4'], N[:7])
    check("the parts of several a group each", ev("project.groups.map(g => g.name)") == ['Bars', 'Balls'], ev("project.groups.map(g => g.name)"))
    right = ev("Math.max(...project.fixtures.flatMap(f => { const o = []; for (let i = 0; i < f._p3.length; i += 3) o.push(f._p3[i]); return o; }))"); pg.set_input_files('#file3d', os.path.join(tmp, 'scene.obj')); pg.wait_for_selector('.m3imp'); pg.click('#m3ok'); wait(300)
    check("imported again, it stands beside the first", ev("n => Math.min(...project.fixtures.slice(n).flatMap(f => { const o = []; for (let i = 0; i < f._p3.length; i += 3) o.push(f._p3[i]); return o; }))", 52) > right and ev("new Set(project.fixtures.map(f => f.name)).size === project.fixtures.length"))

    # ---- 3. copies, units, time
    bars = [(f'Bar.{i + 1:03d}', sweep([[(i % 20) * .3, 0, (i // 20) * .3], [(i % 20) * .3, 2, (i // 20) * .3]], disc(.02, 12))) for i in range(300)]; bent = [(f'Hoop{i + 1}', sweep([[x + 7, y, z + i * .3] for x, y, z in arch], disc(.02, 12))) for i in range(60)]
    t = ev("performance.now()"); give('many.obj', obj(bars + bent + [('Frame_1', bars[0][1]), ('Frame_2', bars[1][1])])); t = ev("performance.now()") - t; S = said()
    check("300 copies of a bar and 60 of a hoop are a row each, two Frames their own", list(S) == ['Bar', 'Hoop', 'Frame_1', 'Frame_2'] and S['Bar'].startswith('300 objects: 300 strips') and S['Hoop'].startswith('60 objects: 60 strips'), S)
    check("…in good time", t < 6000, f"{t:.0f} ms"); pg.click('#m3ok'); wait(300)
    check("…each fixture with its object's name, a group for the row", ev("[project.fixtures[7].name, project.fixtures[301].name, project.groups.map(g => g.name).join()]") == ['Bar.008', 'Hoop2', 'Bar,Hoop'], ev("[project.fixtures[7].name, project.fixtures[301].name, project.groups.map(g => g.name).join()]"))
    # one of very many points, as a scan is (more than a function takes at once): said while it is read, then its window
    n = 380; grid = 'o Scan\n' + ''.join(f'v {i * .01:.2f} {math.sin(i * .05) * math.cos(j * .07) * .3:.4f} {j * .01:.2f}\n' for i in range(n) for j in range(n)) + ''.join(f'f {i * n + j + 1} {i * n + j + 2} {(i + 1) * n + j + 2} {(i + 1) * n + j + 1}\n' for i in range(n - 1) for j in range(n - 1))
    fast = ev("performance.now()"); give('scan.obj', grid); said_so = 'Reading scan.obj' in pg.inner_text('#toasts'); pg.wait_for_selector('.m3imp', timeout=15000); fast = ev("performance.now()") - fast
    pg.locator('.m3part .seg button', has_text='Dots').click(); check("a model of 144,400 points opens, saying it is being read; as dots, a pixel at each", said_so and said()['Scan'].startswith('144,400 dots'), [said_so, said(), f'{fast:.0f} ms'])
    give('dots.obj', 'o Cloud\n' + ''.join(f'v {i % 80} {i // 80} 0\n' for i in range(4000)) + 'p ' + ' '.join(str(i + 1) for i in range(4000))); pg.click('#m3ok'); wait(300)
    check("4,000 dots: each a name of its own, in order", ev("[project.fixtures.length, new Set(project.fixtures.map(f => f.name)).size, project.fixtures[0].name, project.fixtures[3999].name]") == [4000, 4000, 'Cloud 1', 'Cloud 4000'], ev("project.fixtures.slice(0, 3).map(f => f.name)"))
    unit_of = lambda: pg.locator('.m3imp select').input_value(); cm = [(n, ([[c * 100 for c in v] for v in V], F)) for n, (V, F) in SCENE[:4]]
    give('cm.obj', obj(cm)); a = unit_of(); give('m.obj', obj(SCENE[:4])); b = unit_of(); give('mm.stl', stl(SCENE[:4])); c = unit_of(); give('m.stl', stl(SCENE[:4], 1)); d = unit_of()
    check("the units guessed from the size: 400 across in an OBJ is cm, 4 is m; 4000 in an STL is mm, 4 is m", [a, b, c, d] == ['cm', 'm', 'mm', 'm'], [a, b, c, d])

    # ---- 4. DXF: what is drawn as curves, in blocks, on planes of their own
    E = lambda kind, layer, *g: f"0\n{kind}\n8\n{layer}\n" + "".join(f"{a}\n{b}\n" for a, b in zip(g[::2], g[1::2]))
    dxf = "0\nSECTION\n2\nBLOCKS\n0\nBLOCK\n8\n0\n2\nBAR\n10\n100\n20\n0\n30\n0\n" + E('LINE', '0', 10, 100, 20, 0, 30, 0, 11, 1100, 21, 0, 31, 0) + E('LINE', 'Own', 10, 100, 20, 0, 30, 0, 11, 100, 21, 50, 31, 0) + "0\nENDBLK\n0\nENDSEC\n0\nSECTION\n2\nENTITIES\n" \
        + E('CIRCLE', 'Circle', 10, 1000, 20, 0, 30, 50, 40, 300) + E('ARC', 'Arc', 10, 0, 20, 0, 30, 0, 40, 500, 50, 270, 51, 90) + E('CIRCLE', 'Side', 10, 0, 20, 0, 30, 700, 40, 200, 210, 1, 220, 0, 230, 0) \
        + E('LWPOLYLINE', 'Bulge', 90, 2, 70, 0, 10, 0, 20, 0, 42, 1, 10, 400, 20, 0) + E('ELLIPSE', 'Oval', 10, 0, 20, 0, 30, 0, 11, 500, 21, 0, 31, 0, 40, .5, 41, 0, 42, math.tau) \
        + E('SPLINE', 'Spline', 70, 8, 71, 3, 72, 8, 73, 4, *[x for k in (0, 0, 0, 0, 1, 1, 1, 1) for x in (40, k)], *[x for p in ((0, 0), (0, 300), (900, 300), (900, 0)) for x in (10, p[0], 20, p[1], 30, 0)]) \
        + E('INSERT', 'Put', 2, 'BAR', 10, 2000, 20, 0, 30, 0, 41, 2, 42, 2, 43, 2, 50, 90) + E('POLYLINE', 'Mesh', 66, 1, 70, 64) + "".join(E('VERTEX', 'Mesh', 10, x * 500, 20, y * 500, 30, 0, 70, 192) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))) + E('VERTEX', 'Mesh', 10, 0, 20, 0, 30, 0, 70, 128, 71, 1, 72, 2, 73, 3, 74, 4) + "0\nSEQEND\n8\nMesh\n0\nENDSEC\n0\nEOF\n"
    G = {g['n']: g for g in shapes('c.dxf', dxf)}; all_on = lambda n, f, tol=.5: all(abs(f(p)) < tol for p in G[n]['p'][0])
    check("a circle and an arc, round their middles", all_on('Circle', lambda p: math.hypot(p[0] - 1000, p[1]) - 300) and G['Circle']['closed'] == [True] and G['Circle']['p'][0][0][2] == 50 and all_on('Arc', lambda p: math.hypot(p[0], p[1]) - 500) and all(p[0] > -1 for p in G['Arc']['p'][0]) and abs(G['Arc']['long'][0] - 500 * math.pi) < 2, G['Arc']['long'])
    check("a circle on the side plane stands upright, 700 along X", all_on('Side', lambda p: p[0] - 700) and all_on('Side', lambda p: math.hypot(p[1], p[2]) - 200))
    check("a bulge of 1 is half a circle", abs(G['Bulge']['long'][0] - math.pi * 200) < 1 and min(p[1] for p in G['Bulge']['p'][0]) < -199, [G['Bulge']['long'], min(p[1] for p in G['Bulge']['p'][0])])
    check("an ellipse", all_on('Oval', lambda p: (p[0] / 500) ** 2 + (p[1] / 250) ** 2 - 1, .01) and G['Oval']['closed'] == [True])
    m = min(G['Spline']['p'][0], key=lambda p: abs(p[0] - 450)); check("a spline by its control points: from its first to its last, half way up between", G['Spline']['p'][0][0] == [0, 0, 0] and G['Spline']['p'][0][-1] == [900, 0, 0] and abs(m[1] - 225) < 3, m)
    p, o = G['Put']['p'][0], G['Own']['p'][0]
    check("a block put twice as big and turned 90°: on the layer it is put on, what has its own on its own", math.dist(p[0], [2000, 0, 0]) < 1e-6 and math.dist(p[1], [2000, 2000, 0]) < 1e-6 and math.dist(o[1], [1900, 0, 0]) < 1e-6, [p, o])
    check("a mesh's face, not a line through its corners", G['Mesh']['s'] == 1 and G['Mesh']['closed'] == [True] and G['Mesh']['pts'] == [4], G['Mesh']['pts'])
    old = "0\nSECTION\n2\nENTITIES\n" + E('LINE', 'Façana', 10, 0, 20, 0, 11, 1, 21, 0) + E('LINE', 'Dal\\U+00E7', 10, 0, 20, 1, 11, 1, 21, 1) + "0\nENDSEC\n0\nEOF\n"
    check("a layer's accents, in a DXF from Windows and as \\U+00E7", [g['n'] for g in shapes('old.dxf', old.encode('cp1252'))] == ['Façana', 'Dalç'], [g['n'] for g in shapes('old.dxf', old.encode('cp1252'))])
    # what lies flat is drawn facing it: a floor plan from above, a wall from the front, one at the side from the side
    three = lambda *ends: ''.join(f'v {x} {y} {z}\n' for e in ends for x, y, z in e) + ''.join(f'l {2 * i + 1} {2 * i + 2}\n' for i in range(len(ends)))
    drawn = lambda: ev("project.fixtures.map(f => [f.x2 - f.x1, f.y2 - f.y1, f.b3.map((v, q) => v - f.a3[q])])"); fits = lambda D, dx, dy: len(D) == 3 and all(abs(a - dx(d)) < .01 and abs(b - dy(d)) < .01 for a, b, d in D)
    def bring(name, data): ev("olm.loadProject(JSON.parse(JSON.stringify(blankProject('Flat'), replacer)))"); give(name, data); pg.click('#m3ok'); wait(200); return drawn()
    D = bring('plan.dxf', "0\nSECTION\n2\nENTITIES\n" + E('LINE', 'Plan', 10, 0, 20, 0, 11, 8000, 21, 0) + E('LINE', 'Plan', 10, 0, 20, 0, 11, 0, 21, 5000) + E('LINE', 'Plan', 10, 8000, 20, 0, 11, 2000, 21, 5000) + "0\nENDSEC\n0\nEOF\n")
    check("a floor plan is drawn from above, the front at the bottom, not as a line", fits(D, lambda d: d[0], lambda d: d[2]) and D[0][0] > 500 and D[1][1] < -300 and all(abs(d[2][1]) < .01 for d in D), D)
    D = bring('wall.obj', three([(0, 0, 2), (4, 0, 2)], [(0, 0, 2), (0, 3, 2)], [(4, 0, 2), (1, 3, 2)])); check("a wall as it is, from the front", fits(D, lambda d: d[0], lambda d: -d[1]) and D[1][1] < -300, D)
    D = bring('side.obj', three([(2, 0, 0), (2, 0, 4)], [(2, 0, 0), (2, 3, 0)], [(2, 0, 4), (2, 3, 1)])); check("one at the side, from the side", fits(D, lambda d: -d[2], lambda d: -d[1]) and D[0][0] < -300 and D[1][1] < -300, D)
    give('solid.dxf', "0\nSECTION\n2\nENTITIES\n" + E('3DSOLID', '0', 1, 'xyz') + "0\nENDSEC\n0\nEOF\n"); check("a DXF with nothing but solids says what to do", pg.locator('.m3imp').count() == 0 and 'OBJ or glTF' in pg.inner_text('#toasts'), pg.inner_text('#toasts'))

    # ---- 5. glTF: some points given apart, compressed meshes
    pos = b''.join(struct.pack('<3f', *v) for v in ([0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0])); idx = struct.pack('<2H', 0, 3); val = struct.pack('<6f', -5, 0, 0, -5, 1, 0)
    gl = {"asset": {"version": "2.0"}, "scenes": [{"nodes": [0]}], "nodes": [{"name": "Line", "mesh": 0}], "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "mode": 2}]}], "buffers": [{"byteLength": len(pos + idx + val), "uri": "data:;base64," + base64.b64encode(pos + idx + val).decode()}],
          "bufferViews": [{"buffer": 0, "byteLength": 48}, {"buffer": 0, "byteOffset": 48, "byteLength": 4}, {"buffer": 0, "byteOffset": 52, "byteLength": 24}], "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3", "sparse": {"count": 2, "indices": {"bufferView": 1, "componentType": 5123}, "values": {"bufferView": 2}}}]}
    g = shapes('s.gltf', json.dumps(gl))[0]; check("glTF with some of its points given apart", g['closed'] == [True] and [p[0] for p in g['p'][0]] == [-5, 1, 1, -5], g['p'])
    give('d.gltf', json.dumps({**gl, "extensionsRequired": ["KHR_draco_mesh_compression"]})); check("a compressed one says how to export it", 'compress' in pg.inner_text('#toasts'), pg.inner_text('#toasts'))
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
