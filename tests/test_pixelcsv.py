# Pixels as a CSV in MADRIX's columns: read in (a list as MADRIX exports it, one as a CAD tool writes it with tabs, metres
# and 1.10 addresses, RGBW over universes, points in space, separators, quotes, UTF-16, rows of several pixels, a file
# that is none), each pixel at the universe and channel its row says; MADRIX's other columns left alone; ENTTEC ELM's lists (what its 3D stages import, as its manual and its article give it, what its 2D stages export):
# universes as ELM counts them, its axes, runs, pixel types, KiNet, strips on the same addresses; written out with only what nouPix uses, and read back the same; undo, files.
import csv, io, math, os, re, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8321
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)
HEAD = "Identifier,Manufacturer,Fixture,Display Name,Type,Mode,Channel Count,Color Depth,Universe,Channel,Groups,Position X,Position Y,Position Z,Rotation X,Rotation Y,Rotation Z,Flip H,Flip V"
def madrix(pts, per=3, uni=1, ch=1, group=""):
    """Rows as MADRIX exports them, a pixel each, addressed one after the other from uni.ch; and those addresses"""
    out, at = [HEAD], []
    for i, (x, y, z) in enumerate(pts):
        if ch + per - 1 > 512: uni += 1; ch = 1
        out.append(f"{i + 1},!generic,{'RGBW' if per == 4 else 'RGB'} Light,{'RGBW' if per == 4 else 'RGB'}_light #{i + 1:04d},DMX,1 pixel,{per},{per},{uni},{ch},{group},{x},{y},{z},0,0,0,0,0"); at.append([uni, ch]); ch += per
    return "\r\n".join(out) + "\r\n", at

bridge = start_bridge(PORT)
tmp = tempfile.mkdtemp()
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    fresh = lambda: ev("() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('CSV'), replacer))); ui.seen3 = true; set3dView(false); $$('.toast').forEach(t => t.remove()); }")
    def give(name, data):
        p = os.path.join(tmp, name); open(p, 'wb').write(data if isinstance(data, bytes) else data.encode('utf-8')); pg.set_input_files('#file3d', p); pg.wait_for_timeout(250)
    def load(name, data, ip=None, order=None, up=None):
        fresh(); give(name, data); text = pg.inner_text('.m3imp .mb')
        if up: pg.locator('.m3imp .seg button').filter(has_text=re.compile('^' + up + '$')).click()
        if order: pg.select_option('.m3imp select', order)
        if ip: pg.fill('#csvIp', ip)
        pg.click('#csvOk'); pg.wait_for_timeout(250); return text
    # each pixel's universe and channel as the patch has them, universes counted as the file does (from 1)
    addrs = lambda: ev("() => { ensurePatch(); return project.fixtures.flatMap(f => Array.from(f._out ? f._out.lin : [], l => { const a = addrOf(f._patch, l); return l < 0 ? null : [a.u + 1, a.ch]; })); }")
    kinds = lambda: ev("project.fixtures.map(f => [f.type, f._n, f.order])")

    # ---- 1. a list as MADRIX exports it
    text, at = madrix([(i, 0, 0) for i in range(16)])
    said = load('strip.csv', text, ip='10.0.0.5')
    check("the window says what is in it: pixels, fixtures, universes; nothing to assign", '16 pixels in 1 fixture, on 1 universe' in said, said)
    check("16 RGB lights in a row are one strip of 16 pixels", kinds() == [['line', 16, 'RGB']], kinds())
    check("each at its universe and channel", addrs() == at, addrs()[:4])
    check("on a Manual controller with the IP typed, its universes shown from 1 as in the file", ev("project.controllers.map(c => [c.mode, c.ip, !!c.from1, c.name])") == [['manual', '10.0.0.5', True, 'strip']])
    check("flat: in the 2D view, nothing placed in space", ev("!in3d() && !project.fixtures.some(has3)"))
    ev("undo()"); check("one step of undo takes it all away", ev("[project.fixtures.length, project.controllers.length, project.groups.length]") == [0, 0, 0])
    load('grb.csv', text, order='GRB'); check("the color order, which the file doesn't say, as chosen", kinds() == [['line', 16, 'GRB']], kinds())
    check("with no IP: the Patch tab's to type, said", 'Type the controller' in pg.inner_text('#toasts'))

    # ---- 2. RGBW over several universes, Y from the top, several strips
    grid = [(x, y, 0) for y in range(5) for x in range(40)]; text, at = madrix(grid, 4, 3, 1, 'Wall')
    load('wall.csv', text)
    check("rows of RGBW: a strip each, 40 pixels, in the group the file names", kinds() == [['line', 40, 'RGBW']] * 5 and ev("project.groups.map(g => g.name)") == ['Wall'], kinds())
    check("each pixel at its address, on into the next universe", addrs() == at, [addrs()[127:130], at[127:130]])
    check("the first row on top, as MADRIX counts Y", ev("project.fixtures[0].y1 < project.fixtures[4].y1"))
    load('wall.csv', text, up='Y'); check("−Y, Y or Z up: turned over when asked", ev("project.fixtures[0].y1 > project.fixtures[4].y1") and addrs() == at)

    # ---- 3. points in space: a face made of points, one fixture with a pixel at each
    pts = [(round(20 * math.sin(t) * math.cos(p), 2), round(30 * p, 2), round(20 * math.cos(t) * math.cos(p), 2)) for p in [k * .1 - 1 for k in range(21)] for t in [j * .13 - 1.3 for j in range(21)]]
    pts = [p for i in range(21) for p in (pts[21 * i:21 * i + 21][::-1] if i % 2 else pts[21 * i:21 * i + 21])]
    text, at = madrix(pts); load('face.csv', text)
    check("441 points in space: one fixture, a pixel at each point", ev("project.fixtures.map(f => [f.type, f._n, !!f.each, f.p3.length])") == [['path', 441, True, 1323]], kinds())
    check("shown in the 3D view", ev("in3d()"))
    check("each at its address", addrs() == at)
    shape = ev("""() => { const P = project.fixtures[0]._p3, d = (a, b) => Math.hypot(P[3*a] - P[3*b], P[3*a+1] - P[3*b+1], P[3*a+2] - P[3*b+2]); return [d(0, 200) / d(0, 1), d(5, 440) / d(0, 1), P[1] > P[3 * 440 + 1], Math.sign(P[3 * 10 + 2] - P[2])]; }""")
    D = lambda a, b: math.dist(pts[a], pts[b])
    check("where the file has them: the same distances, Y down from the top, Z away from the front", abs(shape[0] - D(0, 200) / D(0, 1)) < .05 and abs(shape[1] - D(5, 440) / D(0, 1)) < .05 and shape[2] and shape[3] == -(1 if pts[10][2] > pts[0][2] else -1), shape)
    pg.evaluate("() => { ui.rightTab = 'inspector'; ui.sel = new Set([project.fixtures[0].id]); onSelection(); renderRight(); }")
    check("the Inspector says one at each point, with no count to type", 'one at each point' in pg.inner_text('#rightBody'))
    # its pixels in the list, unfolded as a group is
    row = pg.locator('#fxList li[data-id]'); lines = lambda: pg.locator('#fxList .px').all_inner_texts(); wait = lambda ms=150: pg.wait_for_timeout(ms)
    check("in the list it is one line, folded, with an arrow", row.count() == 1 and row.locator('.chev.shut').count() == 1 and not lines())
    row.locator('.chev').click(); wait(); L = [x.split('\n') for x in lines()]
    check("unfolded: a line per pixel with its universe and channels, only the ones in view made", L[0] == ['1', 'U 1 ch 1–3'] and L[1] == ['2', 'U 1 ch 4–6'] and 10 < len(L) < 25, L[:2])
    ev("() => { $('#fxList .pxbox').scrollTop = 199 * 22; }"); wait()
    pg.locator('#fxList .px[data-i="200"]').click(); wait(); u, c = at[200]; t = ' '.join(pg.inner_text('#rightBody').split())
    check("one picked: the Inspector says its universe, each colour's channel, its controller and place", f"Universe {u} " in t and f"R {c} · G {c + 1} · B {c + 2}" in t and 'of 441' in t and 'Position X' in t, t[:260])
    check("marked in the list and on the stage", pg.locator('#fxList .px.on').get_attribute('data-i') == '200' and ev("pixelMarks().some(m => m.i === 200 && m.pick)"))
    pg.keyboard.press('ArrowDown'); wait()
    check("the arrow keys go to the next, moving nothing", ev("ui.pickPx.i") == 201 and ev("!!project.fixtures[0].p3 && Math.abs(project.fixtures[0]._p3[0] - project.fixtures[0].p3[0]) < 0.01"))
    n = pg.locator('input[aria-label="Pixel number"]'); n.fill('441'); n.press('Enter'); wait()
    check("its number typed goes there, brought into view in the list", ev("ui.pickPx.i") == 440 and pg.locator('#fxList .px.on').get_attribute('data-i') == '440' and pg.locator('#fxList .px.on').is_visible())
    p3 = ev("JSON.stringify(project.fixtures[0].p3)")
    x, y, i = ev("""() => { ui.cam3.yaw = 0; ui.cam3.pitch = 0; drawView(); const b = cv.getBoundingClientRect(), s = pick3[0], C = cam3(), c = proj3(C, camM(C), bounds3([s.f]).c);
      const k = [...Array(s.n).keys()].find(j => Math.hypot(s.sp[2 * j] - c[0], s.sp[2 * j + 1] - c[1]) > 90); return [b.x + s.sp[2 * k], b.y + s.sp[2 * k + 1], k]; }""")
    pg.mouse.move(x, y); wait(400); s = pg.inner_text('#status'); check("pointed at in the 3D view, its address in the status bar", 'U ' in s and 'px ' in s and '/441' in s, s)
    pg.mouse.click(x, y); wait()
    check("clicked in the 3D view, picked in the list; nothing moved", ev("i => { const s = pick3[0], j = ui.pickPx.i; return Math.hypot(s.sp[2 * i] - s.sp[2 * j], s.sp[2 * i + 1] - s.sp[2 * j + 1]) < 3; }", i) and ev("JSON.stringify(project.fixtures[0].p3)") == p3, [i, ev("ui.pickPx.i")])
    k = ev("ui.pickPx.i"); pg.click('#pxLight'); wait(300)
    lit = ev("() => { const D = project.fixtures[0]._disp; return [...Array(441).keys()].filter(i => D[3 * i]); }"); check("Light only this one: just that LED on", lit == [k], [lit[:5], k])
    pg.click('#pxLight'); wait(); check("back to the content, still picked", ev("ui.outputMode") == 'content' and ev("ui.pickPx.i") == k)
    ev("() => { project.fixtures[0].addr = { u: 4, ch: 100 }; markPatch(); commit(); }"); ev("() => { $('#fxList .pxbox').scrollTop = 0; }"); wait(400)
    check("the address changed, the lines follow", lines()[0].split('\n')[1] == 'U 5 ch 100–102', lines()[0]); ev("undo()"); wait(250)
    pg.locator('#fxList li[data-id] .chev').click(); wait(); check("folded again, nothing marked", not lines() and ev("pixelMarks().length") == 0)
    ev("() => { project.fixtures.push(newFixture('line', { id: 'ST', name: 'Strip', x1: 10, y1: 10, x2: 200, y2: 10, pixels: 5, order: 'GRBW', bits: 16 })); assign('ST', project.controllers[0], 0); markGeom(); markPatch(); commit(); ensurePatch(); }"); wait()
    check("a strip has no arrow until asked", pg.locator('#fxList li[data-id="ST"] .chev').count() == 0)
    pg.locator('#fxList li[data-id="ST"]').click(button='right'); wait(); pg.locator('.menu button[role=menuitem]', has_text='Show its pixels').click(); wait()
    pg.locator('#fxList .px[data-i="1"]').click(); wait(); t = ' '.join(pg.inner_text('#rightBody').split()); a = ev("(() => { const f = fxById('ST'); return addrOf(f._patch, f._out.lin[1]); })()")
    check("Show its pixels, in its menu: 16-bit, two channels for each colour", len(lines()) == 5 and f"G {a['ch']}+{a['ch'] + 1} · R {a['ch'] + 2}+{a['ch'] + 3}" in t, t[:200])
    ev("() => { ui.sel = new Set(['ST']); deleteSel(); ui.sel = new Set([project.fixtures[0].id]); onSelection(); }"); wait()
    before = ev("Array.from(project.fixtures[0]._p3)"); ev("() => { project.fixtures[0].reverse = true; markGeom(); rebuildGeometry(); }")
    after = ev("Array.from(project.fixtures[0]._p3)"); check("reversed, its last point is the first pixel", after[:3] == before[-3:] and after[-3:] == before[:3])
    ev("() => { project.fixtures[0].reverse = false; olm.loadProject(JSON.parse(serialize())); }")
    check("a file keeps it", ev("project.fixtures.map(f => [f._n, f.each, f.p3.length])") == [[441, True, 1323]] and addrs() == at)
    ev("() => { const p = JSON.parse(serialize()); p.fixtures[0].p3.pop(); p.fixtures[0].p3.pop(); p.fixtures[0].p3.pop(); p.fixtures.push({ ...newFixture('line'), each: 'x' }); olm.loadProject(p); }")
    check("a file with a point missing in space: flat where drawn, not half there", ev("!project.fixtures[0].p3 && project.fixtures[0]._n === 441"))

    # ---- 4. a list from a CAD tool: tabs, metres with a comma, universe.channel together
    ring = [(2 + math.cos(i * math.pi / 6), 1.6 + math.sin(i * math.pi / 6)) for i in range(12)]
    text = "Fixture\tPatch\tDMX Mode\tPosition X\tPosition Y\tPosition Z\r\n" + "".join(f"Generic Par\t5.{1 + 3 * i}\tRGB Mode, 3 chs\t{x:.3f}m\t{y:.3f}m\t0,12m\r\n".replace(".", ",").replace("5,", "5.", 1) for i, (x, y) in enumerate(ring))
    load('cad.csv', text)
    check("tabs, 1,736m and 5.10: twelve lights round, at universe 5", kinds() == [['path', 12, 'RGB']] and addrs() == [[5, 1 + 3 * i] for i in range(12)], [kinds(), addrs()[:3]])
    check("in metres Y goes up from the ground", ev("(() => { const P = project.fixtures[0]._pts; return P[2 * 3 + 1] < P[2 * 9 + 1]; })()"))

    # ---- 5. ways of writing it
    load('semi.csv', "﻿\"Name\";\"X\";\"Y\";\"Universe\";\"Channel\"\n\"a; \"\"1\"\"\";1,5;0;0;1\n\n\"b\";2,5;0;0;4\n\"c\";3,5;0;0;7\n")
    check("semicolons, quotes, a decimal comma, an empty line, universes from 0", kinds() == [['line', 3, 'RGB']] and addrs() == [[1, 1], [1, 4], [1, 7]] and not ev("!!project.controllers[0].from1"), [kinds(), addrs()])
    load('utf16.csv', "X,Y,Universe,Channel\r\n0,0,1,1\r\n1,0,1,4\r\n2,0,1,7\r\n".encode('utf-16'))
    check("UTF-16, as MADRIX also reads", kinds() == [['line', 3, 'RGB']])
    load('plain.csv', "x,y,z\n0,0,0\n1,0,0\n2,1,0\n3,3,0\n"); check("only places: a fixture to patch by hand", kinds() == [['path', 4, 'RGB']] and ev("project.controllers.length") == 0)
    load('full.csv', "X,Y,Universe,Channel\n" + "".join(f"{i},0,{1 + 3 * i // 512},{3 * i % 512 + 1}\n" for i in range(200)))
    check("universes filled to channel 512: a pixel over the end goes on in the next", addrs() == [[1 + 3 * i // 512, 3 * i % 512 + 1] for i in range(200)] and ev("project.controllers[0].split") is True, addrs()[168:173])
    load('gap.csv', "X,Y,Universe,Channel\n0,0,1,1\n1,0,1,4\n2,0,1,7\n3,0,1,100\n4,0,1,103\n5,0,1,106\n"); check("a jump in the addresses: another fixture", kinds() == [['line', 3, 'RGB']] * 2 and addrs()[3] == [1, 100])
    t = load('bars.csv', HEAD + "\n1,x,Bar,Bar 1,DMX,60 pixels,180,3,1,1,,0,0,0,0,0,0,0,0\n2,x,Bar,Bar 2,DMX,60 pixels,180,3,1,181,,0,10,0,0,0,90,0,0\n3,x,Panel 5x5,P,DMX,5x5,75,3,2,1,,50,0,0,0,0,0,0,0\n")
    check("rows of several pixels: strips and a matrix at their middle, turned; said to check them", [k[:2] for k in kinds()] == [['line', 60], ['line', 60], ['matrix', 25]] and 'which way they lie' in t and ev("Math.abs(project.fixtures[1].x1 - project.fixtures[1].x2) < 0.01"), kinds())
    check("…as long as they are, all on the canvas", ev("project.fixtures.every(f => f._pts.every((v, i) => v > 0 && v < (i % 2 ? project.settings.compH : project.settings.compW)))"), ev("project.fixtures.map(f => Object.values(fixtureBounds(f)))"))
    load('deep.csv', HEAD + "\n1,x,Bar,A,DMX,60 pixels,180,3,1,1,,0,0,0,0,0,0,0,0\n2,x,Bar,B,DMX,60 pixels,180,3,1,181,,0,40,0,0,0,90,0,0\n3,x,Panel 5x5,P,DMX,5x5,75,3,2,1,,0,0,80,0,0,0,0,0\n")
    D = ev("(() => { const m = project.fixtures.map(f => { const b = bounds3([f]); return b.lo.map((v, q) => (v + b.hi[q]) / 2); }), F = project.fixtures, c = F.map(center2); return [m, c]; })()"); (a, b, p), (a2, b2, p2) = D; k = (a[1] - b[1]) / 40
    check("rows of several pixels in space: each round the place the file says, drawn with what is further back up and to the right", k > 0 and math.dist(b, [a[0], a[1] - 40 * k, a[2]]) < .05 and math.dist(p, [a[0], a[1], a[2] - 80 * k]) < .05 and math.dist(b2, [a2[0], a2[1] + 40 * k]) < .05 and math.dist(p2, [a2[0] + 80 * k * .365, a2[1] - 80 * k * .21]) < .05, D)
    fresh(); give('none.csv', "a,b\n1,2\n"); check("a file that is none says so, no window", pg.locator('.m3imp').count() == 0 and 'Position X' in pg.inner_text('#toasts'), pg.inner_text('#toasts'))

    # ---- 6. ENTTEC ELM's lists
    raw = lambda: ev("() => { ensurePatch(); return project.fixtures.flatMap(f => Array.from(f._out ? f._out.lin : [], l => { const a = addrOf(f._patch, l); return l < 0 ? null : [uniLabel(a.u, f._patch.ctrl), a.ch]; })); }")   # as the Patch tab shows them
    t = load('article.csv', "x,y,z,pixel_type,bit_depth,protocol,universe,start_channel\n0,0,0,RGB,8,Art-Net,10,1\n0,0,36,RGB,8,Art-Net,10,4\n0,0,72,RGB,8,Art-Net,10,7\n", ip='10.0.0.7')
    check("ELM: its article's example, a strip of 3 on universe 10 as ELM counts it (Art-Net from 0), nothing to choose but the IP", kinds() == [['line', 3, 'RGB']] and raw() == [[10, 1], [10, 4], [10, 7]] and ev("project.controllers[0].startUniverse >= 0 && !project.controllers[0].from1") and 'from ELM' in t and pg.locator('.m3imp select').count() == 0, [t, raw()])
    check("ELM: Z goes away from the front, as its axes do", ev("(() => { const P = project.fixtures[0]._p3; return P[2] > P[8] && P[0] === P[6]; })()"))
    cube = ['# ELM 3D stage. One row per LED.', '# x, y, z: any unit; "type": RGB, RGBW', '#', 'x,y,z,protocol,universe,address,type,bits,strip,order,name']; a = 1
    for r in range(16):
        for k in range(4): cube.append(f"{(r % 4) * 25},{(k if r % 2 == 0 else 3 - k) * 25},{(r // 4) * 25},ArtNet,32,{a},RGB,8,{r + 1},{k + 1},Run {r + 1}"); a += 3
    load('template.csv', "\n".join(cube) + "\n")
    check("ELM: 4 × 4 × 4 in 16 runs, its notes left out: a strip per run with the run's name, one after the other from universe 32", [k[:2] for k in kinds()] == [['line', 4]] * 16 and ev("project.fixtures.map(f => f.name)") == [f"Run {i + 1}" for i in range(16)] and raw() == [[32, 1 + 3 * i] for i in range(64)], kinds()[:3])
    check("ELM: Y up: the first run starts at the bottom, the second at the top", ev("project.fixtures.slice(0, 2).map(f => f.a3[1] < f.b3[1])") == [True, False] and ev("in3d()"))
    cone = ['x;y;z;protocol;universe;address;type;bits']
    for r in range(12):
        for k in range(50): t = math.tau * r / 12; q = 600 * (1 - k / 49); cone.append(";".join(s.replace('.', ',') for s in [f"{q * math.sin(t):.2f}", f"{1800 * k / 49:.2f}", f"{-q * math.cos(t):.2f}"]) + f";sACN;{10 + r};{1 + 6 * k};GRB;16")
    load('cone.csv', "\r\n".join(cone) + "\r\n")
    check("ELM: a cone with semicolons and decimal commas, 16-bit, sACN from universe 10, no strip column: 12 strips of 50", [k for k in kinds()] == [['line', 50, 'GRB']] * 12 and raw() == [[10 + i // 50, 1 + 6 * (i % 50)] for i in range(600)] and ev("project.fixtures.every(f => f.bits === 16) && project.controllers.map(c => c.protocol).join()") == 'sacn', [kinds()[:2], raw()[48:52]])
    two = ['X,Y,Protocol,Type,Universe,Address,Group1,Group2'] + [f"{20 + 6.5 * i:.2f},{40 + 20 * s},ArtNet,RGB,{s // 2},{1 + 180 * (s % 2) + 3 * i},Bar,Left" for s in range(4) for i in range(60)] + [f"{20 + 6.5 * i:.2f},{y},sAcn,RGBW,7,{1 + 4 * i},Shelf," for y in (200, 260) for i in range(30)]
    load('stage.csv', "\n".join(two) + "\n")
    check("ELM: a 2D stage's export: flat, Y down from the top, its groups, named by their sub-groups", not ev("in3d() || project.fixtures.some(has3)") and ev("project.fixtures[0].y1 < project.fixtures[3].y1") and ev("project.groups.map(g => g.name)") == ['Bar', 'Shelf'] and ev("project.fixtures.map(f => f.name)") == ['Left', 'Left 2', 'Left 3', 'Left 4', 'Shelf 1', 'Shelf 2'], ev("project.fixtures.map(f => f.name)"))
    check("ELM: two strips on the same addresses stay two strips", kinds()[4:] == [['line', 30, 'RGBW']] * 2 and raw()[240:270] == raw()[270:300] == [[7, 1 + 4 * i] for i in range(30)], kinds())
    check("ELM: Art-Net and sACN on a controller each, told apart by name", ev("project.controllers.map(c => [c.name, c.protocol])") == [['stage · Art-Net', 'artnet'], ['stage · sACN', 'sacn']], ev("project.controllers.map(c => c.name)"))
    row = lambda i, ty, proto='ArtNet', u=0, ch=1, bits='8': f"{i},0,0,{proto},{u},{ch},{ty},{bits}"; H3 = 'x,y,z,protocol,universe,address,type,bits\n'
    load('types.csv', H3 + "\n".join([row(0, 'WBGR'), row(20, 'RBGW', ch=11), row(40, 'RGBWmax', ch=21), row(60, 'WhiteSingle', ch=31), row(80, 'WhiteDual', ch=41), row(100, 'WhiteTriple', ch=51), row(120, 'RGBA', ch=61)]) + "\n")
    check("ELM: its pixel types as nouPix's color orders", [k[2] for k in kinds()] == ['WBGR', 'RBGW', 'RGBW', 'W', 'WC', 'RGB', 'RGBW'] and [r[1] for r in raw()] == [1, 11, 21, 31, 41, 51, 61], kinds())
    t = load('five.csv', H3 + "\n".join(row(i, 'RGBWA', ch=1 + 5 * i) for i in range(6)) + "\n")
    check("ELM: five colours a pixel, which nouPix hasn't: each on its own, at its address, and said so", kinds() == [['dot', 1, 'RGBW']] * 6 and raw() == [[0, 1 + 5 * i] for i in range(6)] and 'no amber' in t, [kinds(), t])
    t = load('kinet.csv', H3 + "\n".join(row(i, 'RGB', 'KiNetV2', 1, 1 + 3 * i) for i in range(5)) + "\n" + "\n".join(row(i + 10, 'RGB', 'ArtNet', 0, 1 + 3 * i) for i in range(5)) + "\n")
    check("ELM: KiNet comes in unpatched, and it says so; the rest patched", 'KiNet' in t and len(kinds()) == 2 and ev("project.fixtures.map(f => !!f._patch)").count(True) == 1 and raw() == [[0, 1 + 3 * i] for i in range(5)] and ev("project.controllers.length") == 1, [t, raw()])
    load('old.csv', "X,Y,Protocol,Type,Universe,Address,Group\n" + "\n".join(f"{i},5,ArtNet,GRB16,2,{1 + 6 * i},A" for i in range(4)) + "\n"); check("ELM: an older export's GRB16", kinds() == [['line', 4, 'GRB']] and ev("project.fixtures[0].bits") == 16 and raw()[1] == [2, 7])
    load('hash.csv', "#,Name,X,Y\n1,a,0,0\n2,b,1,0\n3,c,2,0\n"); check("a first column called # is no note", kinds() == [['line', 3, 'RGB']], kinds())
    a = ev("(() => { rebuildGeometry(); return bounds3(project.fixtures.map(f => (f._p3 = f._p3 || fx3(f, f._pts), f))).hi[0]; })()"); give('beside.csv', "\n".join(cube) + "\n"); pg.click('#csvOk'); pg.wait_for_timeout(200)
    check("a list in space imported where a rig stands goes beside it", ev("Math.min(...project.fixtures.filter(f => f.name.startsWith('Run')).flatMap(f => [f.a3[0], f.b3[0]]))") > a, a)

    # ---- 7. written out, and read back
    fresh(); ev("""() => { addShape('cube', { w: 200, h: 200, d: 200, px: 20 }); const f = project.fixtures; f[0].order = 'GRB'; f[1].bits = 16; f.push(newFixture('dot', { name: 'Par, "A"', cx: 50, cy: 50, order: 'RGBW' }));
      const c = newController({ name: 'C', ip: '10.0.0.9', mode: 'universes', outputs: 2, upo: 4 }); project.controllers.push(c); ensureChains(c); f.slice(0, 8).forEach(x => assign(x.id, c, 0)); f.slice(8, 12).forEach(x => assign(x.id, c, 1)); markGeom(); markPatch(); commit(); ensurePatch(); }""")
    out = ev("pixelCsv()"); R = list(csv.reader(io.StringIO(out))); H = R[0]
    check("a row per pixel, with only what nouPix uses", H == ['Name', 'Group', 'Color Order', 'Universe', 'Channel', 'Position X', 'Position Y', 'Position Z', 'IP', 'Bits'] and len(R) == 1 + 12 * 20 + 1, [H, len(R)])
    check("a pixel's row: its color order, universe from 1, channel, IP", R[1][1:5] == ['Cube', 'GRB', '1', '1'] and R[1][8:] == ['10.0.0.9', '8'] and R[2][4] == '4' and R[21][9] == '16', R[1])
    check("the resolution only when some fixture isn't 8-bit", 'Bits' not in ev("() => { const f = project.fixtures[1]; f.bits = 8; const t = pixelCsv(); f.bits = 16; return t.split('\\r')[0]; }"))
    P = [tuple(float(r[H.index('Position ' + q)]) for q in 'XYZ') for r in R[1:21]]; check("its neighbours one apart, none under 0", all(abs(math.dist(a, b) - 1) < .01 for a, b in zip(P, P[1:])) and min(min(p) for p in P) >= 0, P[:2])
    was = ev("() => project.fixtures.map(f => [f.name, f.order, fxBits(f), f._n])"); a0 = ev("() => project.fixtures.slice(0, 12).map(f => { const l = Array.from(f._out.lin); return l.map(x => { const a = addrOf(f._patch, x); return [a.u, a.ch]; }); })")
    d0 = ev("(() => { const P = i => fxAt(i), fxAt = i => project.fixtures[i]._p3; const a = fxAt(0) || fx3(project.fixtures[0], project.fixtures[0]._pts), b = fxAt(7) || fx3(project.fixtures[7], project.fixtures[7]._pts); return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) / Math.hypot(a[0] - a[57], a[1] - a[58], a[2] - a[59]); })()")
    load('back.csv', out)
    now = {f[0]: f[1:] for f in ev("() => project.fixtures.map(f => [f.name, f.order, fxBits(f), f._n])")}
    check("read back: the same fixtures, names, color orders, bits and pixels", now == {w[0]: w[1:] for w in was}, [now, was][:1])
    a1 = ev("n => n.map(x => { const f = project.fixtures.find(f => f.name === x); return Array.from(f._out.lin).map(l => { const a = addrOf(f._patch, l); return [a.u, a.ch]; }); })", [w[0] for w in was[:12]]); check("every pixel at the same universe and channel", a1 == a0)
    check("the controller with its IP, nothing to type", ev("project.controllers.map(c => c.ip)") == ['10.0.0.9'])
    d1 = ev("n => { const g = x => project.fixtures.find(f => f.name === x)._p3, a = g(n[0]), b = g(n[1]); return Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) / Math.hypot(a[0] - a[57], a[1] - a[58], a[2] - a[59]); }", [was[0][0], was[7][0]]); check("the same shape in space, its strips strips again", abs(d0 - d1) < .01 and ev("project.fixtures.filter(f => f.type === 'line').length") == 12, [d0, d1])
    with pg.expect_download() as dl: ev("exportPixels()")
    check("Export pixels downloads it", dl.value.suggested_filename.endswith('-pixels.csv'), dl.value.suggested_filename)

    # ---- 8. a big one, and a file dropped on the window
    text, at = madrix([(i % 200, i // 200, (i // 200) % 7) for i in range(20000)]); fresh(); t0 = ev("performance.now()"); give('big.csv', text); pg.wait_for_selector('#csvOk'); pg.click('#csvOk'); pg.wait_for_timeout(200)
    check("20,000 pixels: in, each at its address", addrs() == at, f"{ev('performance.now()') - t0:.0f} ms, {ev('project.fixtures.length')} fixtures")
    fresh(); ev("""t => { const d = new DataTransfer(); d.items.add(new File([t], 'drop.CSV')); document.dispatchEvent(new DragEvent('drop', { dataTransfer: d, bubbles: true, cancelable: true })); }""", madrix([(0, 0, 0), (1, 0, 0), (2, 0, 0)])[0]); pg.wait_for_timeout(250)
    check("dropped on the window, it opens the same", pg.locator('#csvOk').count() == 1); pg.keyboard.press('Escape'); pg.wait_for_timeout(80); check("Esc closes it", pg.locator('#csvOk').count() == 0)

    # ---- 9. a list saved by Windows, in its own letters; a project larger than the browser keeps; undo's memory
    fresh(); give('ansi.csv', "Name,Color Order,Universe,Channel,Position X,Position Y\r\nFaçana,RGB,1,1,0,0\r\nFaçana,RGB,1,4,1,0\r\n".encode('cp1252')); pg.click('#csvOk'); pg.wait_for_timeout(200)
    check("accents as Windows writes them", ev("project.fixtures.map(f => f.name)") == ['Façana'], ev("project.fixtures.map(f => f.name)"))
    ev("() => { $$('.toast').forEach(t => t.remove()); const set = window.__set = Storage.prototype.setItem; Storage.prototype.setItem = function (k, v) { if (k === 'noupix.project') throw new DOMException('full', 'QuotaExceededError'); return set.call(this, k, v); }; project.fixtures[0].name = 'Wall'; commit(); }"); pg.wait_for_timeout(700)
    said = pg.inner_text('#toasts'); ev("() => { $$('.toast').forEach(t => t.remove()); project.fixtures[0].name = 'Wall 2'; commit(); }"); pg.wait_for_timeout(700)
    check("a project too large for the browser to keep: said, once, with what to do", 'too large to keep between sessions' in said and 'save it as a file' in said and 'too large' not in pg.inner_text('#toasts'), said); ev("() => { Storage.prototype.setItem = window.__set; }")
    n = ev("() => { const out = [], big = 'x'.repeat(5e7); for (const list of [Array.from({ length: 160 }, (_, i) => String(i)), Array(10).fill(big), Array(3).fill('x'.repeat(2e8))]) { hist.stack = list; hist.idx = list.length - 1; commit(); out.push(hist.stack.length); } hist.stack = []; hist.idx = -1; pushHistory(); return out; }")
    check("undo keeps 150 steps, fewer of a very large project, one at least", n == [150, 3, 2], n)
    check("no errors on the page", not errs, errs[:3]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
