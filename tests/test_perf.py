# Performance: the LEDs written into one picture (the 3D view, the canvas with a mapping) in the colours they send, their
# glow, what is kept while the view stays still; performance mode; told when the frame rate can't be kept; half the canvas
# with the layout on it; the lists and panels drawn again only where something changed, and once.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8303
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected")
    ev = pg.evaluate
    frame = lambda ms=250: pg.wait_for_timeout(ms)
    # the colour on the stage at a point (css pixels), drawn now with every LED as given
    helpers = lambda: ev("""() => { window.tAt = (x, y) => Array.from(ctx.getImageData(Math.floor(x * DPR), Math.floor(y * DPR), 1, 1).data).slice(0, 3);
      window.tNear = (a, b, d = 12) => a.every((v, i) => Math.abs(v - b[i]) <= d);
      window.tLight = (r, g, b) => { for (const f of project.fixtures) for (let i = 0; i < f._n; i++) { f._disp[3 * i] = r; f._disp[3 * i + 1] = g; f._disp[3 * i + 2] = b; } }; }""")
    helpers()

    # ---- 1. the 3D view's picture
    ev("""() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('P'), replacer))); ui.seen3 = true; ui.showLabels = false;
      addShape('cube', { w: 300, h: 300, d: 300, px: 100 }); ui.sel.clear(); onSelection(); set3dView(true); }"""); frame()
    mid = "(() => { const s = shown3.list[0]; return [s.sp[2 * 50], s.sp[2 * 50 + 1]]; })()"
    check("3D: an LED shows in the colour it sends", ev(f"() => {{ tLight(200, 40, 10); drawView(); const p = {mid}; return tNear(tAt(...p), [200, 40, 10]); }}"))
    dark = ev(f"() => {{ tLight(0, 0, 0); drawView(); return [tAt(...{mid}), SC.dot]; }}")
    check("3D: one that is off shows black, as the look has it", dark[0] == [0, 0, 0] and dark[1] == "#000000", dark)
    check("3D: it follows the next frame's colour", ev(f"() => {{ tLight(10, 60, 220); drawView(); return tNear(tAt(...{mid}), [10, 60, 220]); }}"))
    check("the view and the rig still: where the LEDs are is kept", ev("() => { drawView(); const a = shown3; drawView(); return a === shown3; }"))
    check("the view turned: worked out again, the same as each LED by itself", ev("""() => { const a = shown3; ui.cam3.yaw += 20; drawView();
      const C = cam3(), M = camM(C), s = shown3.list[3], P = s.f._p3, q = proj3(C, M, [P[30], P[31], P[32]]); return a !== shown3 && Math.hypot(q[0] - s.sp[20], q[1] - s.sp[21]) < 0.05; }"""))
    check("a fixture moved: worked out again", ev("() => { const a = shown3; ui.sel = new Set([project.fixtures[0].id]); move3Sel([50, 0, 0]); rebuildGeometry(); drawView(); ui.sel.clear(); return a !== shown3; }"))
    # what is kept from frame to frame (which LED each point shows, what is under them) against the same drawn anew: every point
    # of the stage alike, with colours at random, a quarter of the LEDs off
    same = ev("""() => { const lights = seed => { let s = seed; const rnd = () => (s = (s * 16807) % 2147483647) / 2147483647; for (const f of project.fixtures) for (let i = 0; i < f._n; i++) f._disp.set(rnd() < 0.25 ? [0, 0, 0] : [rnd() * 256, rnd() * 256, rnd() * 256], 3 * i); };
      const pic = () => new Uint32Array(ctx.getImageData(0, 0, cv.width, cv.height).data.buffer), out = {}, one = project.fixtures[5];
      const ways = { still: () => {}, 'a strip pointed at': () => { ui.hoverFx = one.id; }, 'one picked': () => { ui.hoverFx = null; ui.sel = new Set([one.id]); }, 'one off': () => { ui.sel.clear(); one.enabled = false; }, 'the wiring': () => { one.enabled = true; ui.showWiring = true; },
        'the white look': () => { ui.showWiring = false; setTheme('light'); drawView(); }, nearer: () => { setTheme('dark'); ui.cam3.dist *= 0.5; }, further: () => { ui.cam3.dist *= 8; }, 'performance mode': () => { ui.cam3.dist /= 4; ui.perf = true; } };
      for (const w in ways) { ways[w](); lights(7); drawView(); drawView(); drawView(); const kept = [!!dotPic.map, under3.kept]; lights(11); drawView(); const a = pic(); dotPic.still = under3.of = null; drawView(); const b = pic(); let n = 0, lit = 0; for (let k = 0; k < a.length; k++) { if (a[k] !== b[k]) n++; if ((b[k] & 0xffffff) > 0x202020) lit++; } out[w] = [n, lit > 200, ...kept]; }
      ui.perf = false; fit3d(); drawView(); return out; }""")
    check("what is kept while the view stays still shows the same, point by point, as all drawn anew", len(same) == 9 and all(v == [0, True, True, True] for v in same.values()), same)
    # beside the middle of each strip, just past its LEDs, on both sides (the glow is soft: more or less at each): the one in the middle
    beside = """(() => { const all = shown3.list.flatMap(s => { const n = s.n - 1, dx = s.sp[2 * n] - s.sp[0], dy = s.sp[2 * n + 1] - s.sp[1], L = Math.hypot(dx, dy) / (s.r + 2.5); return [-1, 1].map(q => tAt(s.sp[100] - q * dy / L, s.sp[101] + q * dx / L)); }); return [0, 1, 2].map(k => all.map(c => c[k]).sort((a, b) => a - b)[all.length >> 1]); })()"""
    glow = ev(f"() => {{ tLight(255, 0, 0); drawView(); return {beside}; }}")
    check("a soft glow beside the lit strips", glow[0] >= 12 and glow[1] < 5, glow)

    # ---- 2. performance mode
    ev("() => { ui.rightTab = 'settings'; renderRight(); }"); frame()
    check("Settings has Performance mode, off at first", ev("$('#perfMode').checked === false"))
    pg.click('#perfMode'); frame()
    plain = ev(f"() => {{ tLight(255, 0, 0); drawView(); return [{beside}, tAt(...{mid})]; }}")
    check("ticked: no glow, the LEDs as bright", ev("ui.perf") is True and plain[0][0] < 5 and plain[1][0] > 200, [glow, plain])
    check("the stage and previews 20 times a second at most: at 60 fps every third frame, at 40 every second", ev("() => { const p = tickPeriod; tickPeriod = 1000 / 60; const a = viewEvery(); tickPeriod = 25; const b = viewEvery(); tickPeriod = p; return a === 3 && b === 2; }"))
    check("it isn't the project's", '"perf"' not in ev("JSON.stringify(serialize())"))
    pg.reload(); pg.wait_for_function("window.olm && olm.bridge.connected"); frame()
    check("kept on this computer", ev("ui.perf") is True)
    ev("() => setPerf(false)")
    check("off again: every frame up to 60", ev("() => { const p = tickPeriod; tickPeriod = 1000 / 60; const a = viewEvery(); tickPeriod = p; return a === 1; }"))
    helpers()

    # ---- 3. the canvas with a mapping: many LEDs in the colours they send
    ev("() => { ui.sel.clear(); onSelection(); setSpace({ map: 'sphere' }); set3dView(false); fitView(); }"); frame(700)
    ev("() => { ui.view.zoom *= 1.4; const f = project.fixtures[0], p = toS(f._at[100], f._at[101]); ui.view.x += VW / 2 - p[0]; ui.view.y += VH / 2 - p[1]; }"); frame(600)
    got = ev("""() => { drawView(); const out = [];
      for (const f of project.fixtures) for (const i of [20, 35, 50, 65, 80]) { const p = toS(f._at[2 * i], f._at[2 * i + 1]); if (p[0] < 5 || p[1] < 5 || p[0] > VW - 5 || p[1] > VH - 5) continue;
        const c = tAt(...p), D = Array.from(f._disp.slice(3 * i, 3 * i + 3)), m = Math.max(...D), k = Math.max(...c); out.push(m < 30 ? k < 90 : D.indexOf(m) === c.indexOf(k) || tNear(c, D, 60)); } return [out.filter(Boolean).length, out.length, MASK_MIN_DOTS]; }""")
    check("the canvas with a mapping, many LEDs: each in the colour it sends", got[1] >= 12 and got[0] >= 0.85 * got[1], got)
    way = ev("() => { fitView(); setSpace(null); drawView(); return flight2 > 0 && dotsMasked(); }"); frame(700)
    check("no mapping: once each is back where it is drawn, the content through the mask", way and ev("() => { drawView(); return !flight2 && dotsMasked() && dotLayers.levels !== ''; }"))

    # ---- 4. told when the frame rate can't be kept
    fps = ev("project.settings.fps")
    check("nothing said at the frame rate set", ev("() => { slowWatch(1000, project.settings.fps); slowWatch(30000, project.settings.fps); return $('#slowBtn').hidden; }"))
    check("nor for a short dip", ev("() => { slowWatch(31000, 10); slowWatch(36000, 10); slowWatch(37000, project.settings.fps); slowWatch(45000, 10); return $('#slowBtn').hidden; }"))
    ev("() => slowWatch(56000, 10)"); frame()
    check("ten seconds well below it: the status bar says so, a message offers performance mode, no window opens", pg.is_visible('#slowBtn') and pg.locator('.toast .slowmsg button').count() == 1 and pg.locator('.modal').count() == 0)
    pg.click('.toast .slowmsg button'); frame()
    check("its button turns it on, the message gone", ev("ui.perf") is True and pg.locator('.toast .slowmsg').count() == 0)
    ev("() => { setPerf(false); slowWatch(60000, 10); slowWatch(80000, 10); }"); frame()
    check("said once", pg.locator('.toast .slowmsg').count() == 0 and pg.is_visible('#slowBtn'))

    # ---- 5. the window, and half the canvas with the layout on it
    ev("""() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('H'), replacer))); addShape('cube', { w: 300, h: 300, d: 300, px: 12 }); addFixture(newFixture('line', { id: 'LK', x1: 100, y1: 100, x2: 400, y2: 100, pixels: 31, pitchLock: 10 })); addFixture(newFixture('circle', { id: 'CI', cx: 700, cy: 300, r: 80, pixels: 40 }));
      addFixture(newFixture('dot', { id: 'DO', cx: 900, cy: 500, size: 40 })); addFixture(newFixture('matrix', { id: 'MA', cx: 300, cy: 400, w: 100, h: 60, cols: 10, rows: 6 }));
      addZone({ x: 500, y: 0, w: 500, h: 320 }); ui.sel.clear(); onSelection(); commit(); }"""); frame()
    snap = "() => { rebuildGeometry(); return { pts: project.fixtures.map(f => Array.from(f._pts)), p3: project.fixtures.map(f => Array.from(fx3(f, f._pts))), n: project.fixtures.map(f => f._n), z: project.zones.map(z => [z.x, z.y, z.w, z.h]), s: [project.settings.compW, project.settings.compH, project.settings.grid] }; }"
    a = ev(snap); pg.click('#slowBtn'); frame()
    check("the window offers performance mode and half the canvas", pg.locator('#slowPerf').count() == 1 and '500 × 320' in pg.inner_text('#slowHalf'), pg.inner_text('.modal .mb'))
    pg.click('#slowHalf'); frame(); b = ev(snap)
    half = lambda k, tol: all(abs(x / 2 - y) < tol for p, q in zip(a[k], b[k]) for x, y in zip(p, q))
    check("every LED at half its place, on the canvas and in space, none added or lost", b['n'] == a['n'] and half('pts', 0.02) and half('p3', 0.02), [a['n'], b['n']])
    check("the zones and the grid with it", b['z'] == [[v // 2 for v in z] for z in a['z']] and b['s'] == [500, 320, a['s'][2] / 2], [a['z'], b['z'], b['s']])
    check("a pitch locked is half as long, still locked", ev("fxById('LK').pitchLock") == 5)
    pg.keyboard.press('Escape'); frame()
    ev("undo()"); frame(); c = ev(snap)
    check("one step of undo gives it all back", c['z'] == a['z'] and c['s'] == a['s'] and c['pts'] == a['pts'], c['s'])
    check("not offered where LEDs would share a point of the canvas", ev("() => { addFixture(newFixture('line', { x1: 0, y1: 5, x2: 150, y2: 5, pixels: 101 })); rebuildGeometry(); return halfCanvas() === null; }"))
    # ---- 6. the panels: only what changed is drawn again, and once
    ev("""() => { const p = blankProject('L'), c = newController({ id: 'C', mode: 'universes', outputs: 4 }); p.controllers = [c]; p.groups = [{ id: 'G', name: 'Group', open: true, tag: '' }];
      for (let i = 0; i < 40; i++) { p.fixtures.push(newFixture('line', { id: 'F' + i, name: 'Strip ' + i, x1: 20 * i, y1: 20, x2: 20 * i, y2: 300, pixels: 10, ...(i < 10 ? { group: 'G' } : {}) })); c.chains[i % 4].push('F' + i); }
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); const z = project.zones[0]; z.layers = [newLayer('b-solid')]; storeScene(z); storeScene(z); ui.dockTab = 'patch'; ui.dockCollapsed = false; renderDock(); ui.sel.clear(); onSelection();
      window.rows = () => $$('#fxList > li'); window.again = async (fn, sel = '#fxList > li') => { const a = $$(sel); fn(); await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); const b = $$(sel); return [a.length, b.length, b.filter(x => !a.includes(x)).map(x => x.dataset.id || x.dataset.group)]; };
      window.draws = async fn => { const n = [0, 0], a = renderFxList, b = renderDock; renderFxList = (...x) => { n[0]++; a(...x); }; renderDock = (...x) => { n[1]++; b(...x); }; fn(); await new Promise(r => setTimeout(r, 200)); renderFxList = a; renderDock = b; return n; }; }"""); frame()
    check("the list: 40 fixtures and their group", ev("rows().length") == 41)
    r = [ev("again(() => { ui.sel = new Set(['F12']); onSelection(); })"), ev("$$('#fxList li.sel, #dockBody .prow.sel').map(e => e.dataset.id)")]
    check("one picked: marked in the list and in the Patch tab, every row the same one as before", r == [[41, 41, []], ['F12', 'F12']], r)
    r = [ev("again(() => { ui.sel = new Set(['F20']); onSelection(); }, '#dockBody .prow')"), ev("$$('#dockBody .prow.sel').map(e => e.dataset.id)")]; check("…and the Patch tab's rows too", r == [[40, 40, []], ['F20']], r)
    r = ev("again(() => { fxById('F3').name = 'Other'; commit(); })"); check("one renamed: its row alone made again", r == [41, 41, ['F3']] and 'Other' in pg.locator('#fxList li[data-id=F3]').inner_text(), r)
    r = ev("again(() => { ui.sel = new Set(['F30']); deleteSel(); })"); left = ev("rows().map(e => e.dataset.id).filter(Boolean)"); check("one deleted: its row goes, the others stay in their order (those after it on its output with their new address)", r[:2] == [41, 40] and set(r[2]) <= {'F34', 'F38'} and left == [f'F{i}' for i in range(40) if i != 30], r)
    n = ev("draws(() => undo())"); check("an undo, which patches it again, draws the list once and the bottom panel once", n == [1, 1] and ev("rows().length") == 41 and 'OUT 3' in pg.locator('#fxList li[data-id=F30]').inner_text(), n)
    n = ev("draws(() => { assign('F0', project.controllers[0], 1); markPatch(); commit(); })"); check("a fixture patched elsewhere: once too, its new output said", n == [1, 1] and 'OUT 2' in pg.locator('#fxList li[data-id=F0]').inner_text(), n)
    r = ev("() => { const lit = () => project.fixtures.reduce((n, f) => n + f._disp.reduce((a, v) => a + (v > 0), 0), 0), a = lit(); undo(); const b = lit(); redo(); return [a, b, lit()]; }"); check("an undo leaves the LEDs lit until the next frame gives them their colours", r[0] > 0 and r == [r[0]] * 3, r)
    pg.locator('#fxList li[data-id=F0]').click(); pg.keyboard.down('Shift'); pg.locator('#fxList li[data-id=F4]').click(); pg.keyboard.up('Shift'); a = ev("[...ui.sel].sort()"); pg.locator('#fxList li[data-group=G]').click(); b = ev("[ui.sel.size, wholeGroup() && wholeGroup().id, $$('#fxList li.insel').length]")
    check("the rows kept answer as ever after an undo: a range with Shift, the whole group by its name", a == ['F0', 'F1', 'F2', 'F3', 'F4'] and b == [10, 'G', 10], [a, b])
    n = ev("""async () => { ui.dockTab = 'scenes'; renderDock(); addCueList(); const L = project.cueLists[0], z = project.zones[0]; L.cues = z.scenes.map((s, i) => newCue({ id: 'q' + i, num: String(i + 1), actions: [newCueAction(z.id, { scene: s.id, fade: 0 })] })); commit(); await new Promise(r => setTimeout(r, 200)); return draws(() => cueGo(L, L.cues[1])); }""")
    check("a cue draws the Scenes panel once", n[1] == 1 and ev("$$('#dockBody .scene.live').length") == 1, n)
    # sources picked further and further down their list: it stays where it was scrolled to, each time
    ev("() => { ui.srcFilter = ''; renderSrcList(); showLeft(true); }"); frame(400); stays = []
    for y in (0, 260, 640, 1500, 1100, 300):
        ev("y => { $('#srcList').parentElement.scrollTop = y; }", y); frame(150); a = ev("$('#srcList').parentElement.scrollTop"); b = pg.locator('#srcList').locator('..').bounding_box()
        pg.mouse.click(b['x'] + 40, b['y'] + b['height'] * .5); now = []
        for _ in range(4): frame(60); now.append(ev("$('#srcList').parentElement.scrollTop"))
        stays.append([a, max(abs(v - a) for v in now), ev("project.zones[0].layers[0].src")])
    check("the source list stays where it was scrolled to when one is picked", max(s[1] for s in stays) <= 1 and len({s[2] for s in stays}) >= 4 and stays[3][0] > 1000, stays)
    ev("() => slowWatch(90000, project.settings.fps)"); frame()
    check("back at the frame rate: the button gone", ev("$('#slowBtn').hidden"))
    check("no errors on the page", not errs, errs[:3])
    br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
