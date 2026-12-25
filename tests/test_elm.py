# Pixels for ENTTEC ELM (Project → Export pixels (CSV) → For ELM), every file checked by ELM's own rules, as its manual lists
# them (it refuses a file with one fault in it): a rig in space as the list of a 3D stage (its columns, axes, universes on
# Art-Net and sACN, pixel types, 16 bits, a strip per fixture with its pixels in order), a flat one as the LEDs of a 2D stage; what
# ELM can't take left out and said (not patched, on DDP, over the end of a universe, on channels another has); nothing to
# export; read back the same; the menu; a big one.
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8329
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

# ---- ELM's rules, from its manual (Import a 3D stage from CSV; Settings: project, Import CSV LEDs)
TYPES = {**dict.fromkeys('RGB RBG BGR BRG GRB GBR'.split(), 3), **dict.fromkeys('RGBW RGBWmax RBGW GRBW WRGB WBGR RGBA'.split(), 4), 'RGBWA': 5, 'RGBAW': 5, 'WhiteSingle': 1, 'WhiteDual': 2, 'WhiteTriple': 3}
SPACE = 'x,y,z,protocol,universe,address,type,bits,strip,order,name'; FLAT = 'X,Y,Protocol,Type,Universe,Address,Group1,Group2'
def rows(text):
    L = text.split('\r\n'); head = L[0].lower().split(',')
    return [dict(zip(head, l.split(','))) for l in L[1:] if l]
def faults(text):
    """What ELM would refuse the file for (or warn of, in the order of a run)"""
    L = text.split('\r\n'); head = L[0].lower().split(','); used, places, runs = set(), set(), {}
    bad = [f'no {k}' for k in (('x', 'y', 'z', 'protocol', 'universe', 'address', 'type', 'bits') if 'z' in head else ('x', 'y', 'protocol', 'type', 'universe', 'address')) if k not in head]
    for n, l in enumerate(L[1:], 2):
        if not l: continue
        r = dict(zip(head, l.split(',')))
        if len(l.split(',')) != len(head) or '"' in l: bad.append(f'line {n}: its fields'); continue
        try: xyz = [float(r[k]) for k in 'xyz' if k in r]; u, a, bits = int(r['universe']), int(r['address']), int(r.get('bits', 8))
        except ValueError: bad.append(f'line {n}: not a number'); continue
        if r['protocol'] not in ('ArtNet', 'sACN', 'KiNetV1', 'KiNetV2'): bad.append(f"line {n}: protocol {r['protocol']}")
        if r['type'] not in TYPES or bits not in (8, 16): bad.append(f"line {n}: type {r['type']} {bits}"); continue
        one, w = r['protocol'] != 'ArtNet', TYPES[r['type']] * bits // 8
        if not one <= u <= 32767 + one or not 1 <= a <= 512: bad.append(f'line {n}: universe {u}, address {a}')
        if a + w - 1 > 512: bad.append(f'line {n}: past the end of universe {u}')
        for c in range(a, a + w):
            if (r['protocol'], u, c) in used: bad.append(f'line {n}: shares channel {u}.{c}'); break
            used.add((r['protocol'], u, c))
        if 'strip' in r:
            if (r['strip'], r['order']) in places: bad.append(f'line {n}: the same place on strip {r["strip"]}')
            places.add((r['strip'], r['order'])); runs.setdefault(r['strip'], []).append((int(r['order']), r['protocol'], r['name']))
    for s, run in runs.items():
        if [o for o, _, _ in run] != list(range(1, len(run) + 1)) or len({(p, n) for _, p, n in run}) != 1: bad.append(f'strip {s}: gaps, or two protocols or names')
    return bad

bridge = start_bridge(PORT)
tmp = tempfile.mkdtemp()
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    wait = lambda ms=200: pg.wait_for_timeout(ms)
    fresh = lambda: ev("() => { $$('.modal-bg').forEach(m => m.remove()); olm.loadProject(JSON.parse(JSON.stringify(blankProject('Big show'), replacer))); ui.seen3 = true; set3dView(false); $$('.toast').forEach(t => t.remove()); }")
    def back(text):
        """The file read by nouPix"""
        fresh(); p = os.path.join(tmp, 'back.csv'); open(p, 'wb').write(text.encode('utf-8')); pg.set_input_files('#file3d', p); pg.wait_for_selector('#csvOk'); pg.click('#csvOk'); wait()
    # each pixel at its address: its fixture's name and group, color order, bits, and where it is, as a share of the rig's size
    STATE = """() => { ensurePatch(); const L = project.fixtures.map(f => ({ f, P: f._p3 || fx3(f, f._pts) })), lo = [0, 1, 2].map(q => Math.min(...L.flatMap(({ P }) => Array.from(P).filter((_, i) => i % 3 === q)))), hi = [0, 1, 2].map(q => Math.max(...L.flatMap(({ P }) => Array.from(P).filter((_, i) => i % 3 === q)))), k = Math.max(...hi.map((v, q) => v - lo[q])), out = {};
      for (const { f, P } of L) for (let i = 0; i < f._n; i++) { const l = f._out ? f._out.lin[i] : -1; if (l < 0) continue; const a = addrOf(f._patch, l), g = project.groups.find(g => g.id === f.group); out[`${f._patch.ctrl.protocol} ${a.u}.${a.ch}`] = [f.name, g ? g.name : '', f.order, fxBits(f), ...lo.map((v, q) => (P[3 * i + q] - v) / k)]; }
      return out; }"""
    same = lambda a, b: a.keys() == b.keys() and all(a[k][:4] == b[k][:4] and max(abs(p - q) for p, q in zip(a[k][4:], b[k][4:])) < 2e-3 for k in a)

    # ---- 1. a rig in space, on Art-Net and sACN, of several kinds of pixel
    fresh(); ev("""() => { addShape('pyramid', { px: 40 }); addShape('rings', { n: 2, px: 90 });
      const f = project.fixtures, L = newController({ name: 'Left', outputs: 8, upo: 1, startUniverse: 3 }), R = newController({ name: 'Rings', protocol: 'sacn', outputs: 2, upo: 2, startUniverse: 10 }), X = newController({ name: 'Rest', protocol: 'artnet', outputs: 1, upo: 8, startUniverse: 40 });
      project.controllers = [L, R, X];
      f.push(newFixture('line', { id: 'F', name: 'Façana,  "nord"', x1: 0, y1: 0, x2: 90, y2: 0, pixels: 30, order: 'GRBW', bits: 16, a3: [-900, 0, 300], b3: [-900, 0, -300] }), newFixture('line', { id: 'M', name: 'Mono', x1: 0, y1: 9, x2: 90, y2: 9, pixels: 60, order: 'W' }), newFixture('line', { id: 'T', name: 'Tunable', x1: 0, y1: 19, x2: 90, y2: 19, pixels: 20, order: 'WC', reverse: true }));
      f.forEach((x, i) => (i < 8 ? assign(x.id, L, i) : i < 10 ? assign(x.id, R, i - 8) : assign(x.id, X, 0))); markGeom(); markPatch(); commit(); rebuildGeometry(); ensurePatch(); }""")
    E = ev("(() => { const e = elmCsv(); return { text: e.text, solid: e.solid, n: e.n }; })()"); R = rows(E['text']); n = 8 * 40 + 2 * 90 + 30 + 60 + 20
    check("a rig in space: the columns of a 3D stage's list, a row per pixel", E['text'].split('\r\n')[0] == SPACE and E['solid'] and len(R) == E['n'] == n, [E['text'].split('\r\n')[0], len(R)])
    check("nothing in it that ELM refuses", faults(E['text']) == [], faults(E['text'])[:4])
    a = R[0]; check("a pixel's row: Art-Net's universe from 0, its channel, type, bits, its strip and place on it, its group and name", [a[k] for k in SPACE.split(',')[3:]] == ['ArtNet', '3', '1', 'RGB', '8', '1', '1', 'Pyramid / Base 1'], a)
    s = [r for r in R if r['name'] == 'Rings / Ring 2']; check("sACN's universe from 1, as on the wire", len(s) == 90 and s[0]['protocol'] == 'sACN' and s[0]['universe'] == '13' and s[0]['strip'] == '10', s[:1])
    kind = {r['name']: (r['type'], r['bits']) for r in R[-110:]}; check("16-bit GRBW, one white, warm and cold white by ELM's names; a name with nothing that breaks the row", kind == {'Façana nord': ('GRBW', '16'), 'Mono': ('WhiteSingle', '8'), 'Tunable': ('WhiteDual', '8')}, kind)
    P = ev("() => project.fixtures.flatMap(f => { const P = f._p3 || fx3(f, f._pts), o = []; for (let i = 0; i < P.length; i += 3) o.push([P[i], P[i + 1], P[i + 2]]); return o; })"); lo, hi = [min(p[q] for p in P) for q in range(3)], [max(p[q] for p in P) for q in range(3)]
    off = max(max(abs(float(r['x']) - (p[0] - lo[0])), abs(float(r['y']) - (p[1] - lo[1])), abs(float(r['z']) - (hi[2] - p[2]))) for r, p in zip(R, P)); check("each where it is, X to the right, Y up, Z away from the front, none under 0", off < 2e-3 and min(float(r[k]) for r in R for k in 'xyz') == 0, off)
    was = ev(STATE); back(E['text']); now = ev(STATE)
    check("read back by nouPix: every pixel at its universe and channel, its place, its fixture's name, group, color order and bits", same({k: [v[0].replace(',  "nord"', ' nord'), v[1] or 'back', *v[2:]] for k, v in was.items()}, now), [len(was), len(now), next(((k, was[k], now.get(k)) for k in was if k not in now or was[k][2:4] != now[k][2:4]), '')])

    # ---- 2. what ELM can't take stays out, and it is said why
    fresh(); ev("""() => { const mk = (id, name, px, z) => newFixture('line', { id, name, x1: 0, y1: z, x2: 90, y2: z, pixels: px, a3: [0, 0, z], b3: [500, 0, z] });
      project.fixtures.push(mk('A', 'A', 200, 0), mk('B', 'B', 50, 40), mk('C', 'C', 40, 80), mk('D', 'D', 30, 120));
      project.controllers = [newController({ id: 'c1', name: 'Packed', outputs: 1, upo: 2, startUniverse: 0, split: true }), newController({ id: 'c2', name: 'Second', ip: '10.0.0.77', outputs: 1, upo: 1, startUniverse: 0 }), newController({ id: 'c3', name: 'Tape', protocol: 'ddp', mode: 'pixels', outputs: 1 })];
      ['A', 'B', 'C'].forEach((id, i) => assign(id, project.controllers[i], 0)); markGeom(); markPatch(); commit(); }"""); wait()
    with pg.expect_download() as dl: ev("exportElm()")
    text = open(dl.value.path(), encoding='utf-8', newline='').read(); said = pg.inner_text('.modal.note'); names = [r['name'] for r in rows(text)]
    check("a pixel over the end of its universe, a second controller on the same universe, DDP and no patch left out: the rest is a file ELM takes", len(names) == 199 and set(names) == {'A'} and faults(text) == [], [len(names), set(names), faults(text)[:3]])
    check("said, each with what to do", all(t in said for t in ('has 199 of the 320 pixels', 'Not patched: 30 pixels.', 'On DDP: 40 pixels.', 'Over the end of a universe: 1 pixel, on Packed. Tick Skip ch 511–512', 'On channels other pixels have: 50 pixels, on Second.', '3D stages → Import…')), said)
    ev("$$('.modal-bg').forEach(m => m.remove())"); ev("() => { const [a, b] = project.controllers; a.split = false; b.startUniverse = 5; markPatch(); commit(); }"); wait()
    e = ev("(() => { const e = elmCsv(); return [e.text, e.n, e.out.over, e.out.same]; })()"); check("done as it says, they are in", e[1:] == [250, 0, 0] and faults(e[0]) == [], e[1:])
    got = []; pg.on("download", lambda d: got.append(d.suggested_filename)); ev("() => { project.controllers = []; markPatch(); commit(); exportElm(); }"); wait(400)
    check("nothing patched: no file, and why", not got and 'Nothing to export' in pg.inner_text('.modal.note') and 'Not patched: 320 pixels.' in pg.inner_text('.modal.note'), [got, pg.inner_text('.modal.note')])
    pg.keyboard.press('Escape'); fresh(); ev("exportElm()"); wait(100); check("no fixtures: said", not got and 'No fixtures' in pg.inner_text('#toasts'))

    # ---- 3. a flat rig: the LEDs of a 2D stage
    fresh(); ev("""() => { project.groups.push({ id: 'g', name: 'Wall', tag: '', open: true }); const c = newController({ name: 'C', outputs: 1, upo: 8, startUniverse: 7 }); project.controllers = [c];
      project.fixtures.push(newFixture('line', { id: 'A', name: 'Top', group: 'g', x1: 100, y1: 40, x2: 400, y2: 40, pixels: 31 }), newFixture('matrix', { id: 'B', name: 'Panel', group: 'g', cx: 300, cy: 300, w: 80, h: 40, cols: 8, rows: 4 }), newFixture('line', { id: 'C', name: 'Alone', x1: 600, y1: 100, x2: 600, y2: 500, pixels: 41, order: 'GRB' }));
      ['A', 'B', 'C'].forEach(id => assign(id, c, 0)); markGeom(); markPatch(); commit(); rebuildGeometry(); ensurePatch(); }""")
    E = ev("(() => { const e = elmCsv(); return [e.text, e.solid, e.n]; })()"); R = rows(E[0]); a, c = R[0], R[-1]
    check("a flat rig: the columns of a 2D stage's LEDs, nothing ELM refuses", E[0].split('\r\n')[0] == FLAT and not E[1] and len(R) == 31 + 32 + 41 and faults(E[0]) == [], [E[0].split('\r\n')[0], faults(E[0])[:3]])
    check("where they are on the canvas, Y down from the top; their group and name, or the name alone", [a[k] for k in FLAT.lower().split(',')] == ['100', '40', 'ArtNet', 'RGB', '7', '1', 'Wall', 'Top'] and (c['x'], c['y'], c['type'], c['group1'], c['group2']) == ('600', '500', 'GRB', 'Alone', ''), [a, c])
    was = ev(STATE); back(E[0]); now = ev(STATE); check("read back: flat, each at its address and place, the group with its fixtures by name", same({k: ['Alone 1' if v[0] == 'Alone' else v[0], v[1] or 'Alone', *v[2:]] for k, v in was.items()}, now) and not ev("in3d()"), [sorted({(v[0], v[1]) for v in now.values()}), len(was), len(now)])
    fresh(); ev("""() => { const c = newController({ outputs: 1, upo: 2 }); project.controllers = [c]; project.fixtures.push(newFixture('line', { id: 'A', x1: -50, y1: -20, x2: 50, y2: 80, pixels: 11 })); assign('A', c, 0); markGeom(); markPatch(); commit(); }""")
    R = rows(ev("elmCsv().text")); check("one drawn over the canvas's edge: moved in, none under 0", (R[0]['x'], R[0]['y'], R[-1]['x'], R[-1]['y']) == ('0', '0', '100', '100'), [R[0], R[-1]])
    ev("() => { project.fixtures[0].bits = 16; project.fixtures[0].order = 'CW'; markPatch(); commit(); }"); t = ev("elmCsv().text"); check("16-bit, which a 2D stage's list can't say: the 3D one, flat", t.split('\r\n')[0] == SPACE and faults(t) == [] and {r['z'] for r in rows(t)} == {'0'}, t[:160])

    # ---- 4. from the menu
    pg.click('#btnFile'); wait(100); pg.locator('.menu button[role=menuitem]', has_text='Export pixels').click(); wait(100); L = pg.locator('.menu').last.locator('button').all_inner_texts()
    check("Project → Export pixels (CSV): for nouPix or MADRIX, or for ELM", L == ['For nouPix or MADRIX', 'For ELM'], L)
    with pg.expect_download() as dl: pg.locator('.menu button[role=menuitem]', has_text='For ELM').click()
    wait(100); said = pg.inner_text('#toasts'); check("named after the project; how to open it there, and the cold white first said", dl.value.suggested_filename == 'Big-show-ELM.csv' and '11 pixels exported for ELM' in said and '3D stages → Import…' in said and 'White 1' in said, [dl.value.suggested_filename, said])
    fresh(); t = ev("""() => { const c = newController({ mode: 'pixels', outputs: 8, pxOut: 4000 }); project.controllers = [c];
      for (let i = 0; i < 8; i++) { project.fixtures.push(newFixture('line', { id: 'S' + i, x1: 0, y1: i, x2: 900, y2: i, pixels: 2500, a3: [0, 0, i * 10], b3: [900, 0, i * 10] })); assign('S' + i, c, i); } markGeom(); markPatch(); rebuildGeometry(); ensurePatch();
      const t0 = performance.now(), e = elmCsv(); return [e.n, performance.now() - t0, e.text]; }"""); check("20,000 pixels in good time", t[0] == 20000 and t[1] < 3000 and faults(t[2]) == [], f'{t[1]:.0f} ms')
    check("no errors on the page", not errs, errs[:3]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
