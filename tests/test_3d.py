# 3D: fixtures placed in space (a strip by its two ends, anything else placed and turned), the 3D view (one toggle on
# the stage bar; orbit, the axes as points of view, pick, move), the mapping onto the rig in the Content tab (Canvas,
# Flat, Frontal, Cubic, Cylindrical, Spherical), a cube of strips from + Add, patching through Patch to (in the order
# clicked, in runs over a controller's outputs), the Output run, the Inspector's place in space, files and their repair.
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8293
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 950})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected")
    ev = pg.evaluate
    frame = lambda: pg.wait_for_timeout(120)
    menu_click = lambda text: pg.locator('.menu button[role=menuitem]', has_text=text).last.click()

    # ---- 1. a project from before: a flat rig, the canvas as it was, nothing new on screen
    ev("""(() => { const p = blankProject('Before'); delete p.space;
      p.fixtures.push(newFixture('line', { id: 'L', x1: 100, y1: 100, x2: 300, y2: 100, pixels: 10 }), newFixture('matrix', { id: 'M', cx: 600, cy: 300, w: 100, h: 100, cols: 4, rows: 4 }));
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); ui.rightTab = 'content'; renderRight(); })()""")
    frame()
    check("a project from before: the canvas mapping, nothing placed in space", ev("project.space.map === 'layout' && project.fixtures.every(f => !has3(f))"))
    check("its pixels are where they are drawn", ev("project.fixtures.every(f => f._pts === f._lay)"))
    check("each pixel is also in space, flat where drawn (X right, Y up, the canvas's middle at 0)",
          ev("(() => { const f = fxById('L'), W = project.settings.compW, H = project.settings.compH; return Math.abs(f._p3[0] - (100 - W / 2)) < 1e-3 && Math.abs(f._p3[1] - (H / 2 - 100)) < 1e-3 && f._p3[2] === 0; })()"))
    check("the stage bar has one 3D toggle and nothing else new; three tabs on the right", ev("$$('.stagebar #v3d').length === 1 && !$('#v3bar') && $$('#rightTabs button[data-tab]').length === 3"))
    check("no Mapping in the Content tab while the rig is flat", not ev("!!$('#mapping')"))
    check("the Inspector has no In space for a flat fixture on the canvas", (ev("ui.sel = new Set(['L']); ui.rightTab = 'inspector'; renderRight(); 0") or 0) == 0 and pg.locator('#rightBody .sec h3', has_text='In space').count() == 0)

    # ---- 2. the 3D view
    pg.click('.stagebar label:has(#v3d)'); frame()
    check("the toggle shows the rig in space, the drawing tools hidden", ev("in3d() && $('#v3d').checked && $('#rail').classList.contains('in3d')"))
    check("its hint once", ev("ui.seen3") is True)
    check("the Inspector shows a fixture's place in space in the 3D view", pg.locator('#rightBody .sec h3', has_text='In space').count() == 1)
    ev("setTool('line')"); frame()
    check("a drawing tool goes back to the canvas", not ev("in3d()") and ev("ui.tool") == 'line')
    ev("setTool('select')")
    pg.click('.stagebar label:has(#v3d)'); frame()
    ev("setTool('zone')"); frame()
    check("so does the Zone tool", not ev("in3d()") and ev("ui.tool") == 'zone')
    ev("setTool('select')")

    # ---- 3. a cube from + Add
    ev("olm.loadProject(JSON.parse(JSON.stringify(blankProject('Cube'), replacer)))"); frame()
    pg.click('#btnAddFx'); frame(); menu_click('Cube of strips')
    pg.fill('.modal input[aria-label="Pixels per strip"]', '30'); pg.click('#cubeOk'); frame()
    cube = ev("project.fixtures.map(f => ({ n: f.name, a: f.a3, b: f.b3, px: f.pixels, g: f.group }))")
    check("+ Add → Cube of strips: twelve strips of the pixels asked, as one group named Cube", len(cube) == 12 and all(c['px'] == 30 for c in cube) and len({c['g'] for c in cube}) == 1
          and ev("groupById(project.fixtures[0].group).name") == 'Cube', cube[:2])
    corners = {}
    for c in cube:
        for p in (tuple(c['a']), tuple(c['b'])): corners[p] = corners.get(p, 0) + 1
    check("its strips run corner to corner: 8 corners, 3 strips at each, 400 across", len(corners) == 8 and all(v == 3 for v in corners.values())
          and all(abs(abs(x) - 200) < 1e-6 for p in corners for x in p), corners)
    check("its 2D sketch sits on the canvas", ev("project.fixtures.every(f => [f.x1, f.x2].every(x => x > 0 && x < project.settings.compW) && [f.y1, f.y2].every(y => y > 0 && y < project.settings.compH))"))

    # ---- 4. the mapping, in the Content tab
    ev("ui.sel.clear(); onSelection(); ui.rightTab = 'content'; renderRight()"); frame()
    check("with the rig in space, Mapping shows in the Content tab under the zones, Canvas at first", ev("$('#mapping') && $('#mapping').value") == 'layout'
          and ev("$$('#rightBody .sec').findIndex(s => s.contains($('#mapping'))) === 1"))
    inside = "project.fixtures.every(f => { const P = f._pts; for (let i = 0; i < P.length; i += 2) if (!(P[i] >= 0 && P[i] <= project.settings.compW && P[i + 1] >= 0 && P[i + 1] <= project.settings.compH)) return false; return true; })"
    same = lambda name: f"(() => {{ const P = project.fixtures.find(f => f.name === '{name}')._pts; let d = 0; for (let i = 2; i < P.length; i += 2) d = Math.max(d, Math.hypot(P[i] - P[0], P[i + 1] - P[1])); return d; }})()"
    pg.select_option('#mapping', 'flat'); frame()
    check("Flat, chosen in the Content tab: from the front at first, one step of undo", ev("project.space.map === 'flat' && project.space.axis === 'z'"))
    check("only what Flat needs shows: From, Turn, Scale", pg.locator('#rightBody .row .lbl', has_text='From').count() == 1 and pg.locator('#rightBody .row', has_text='Scale').count() == 1)
    check("Flat from the front: a strip running front to back lands on one point, one across spreads", ev(same('Bottom left')) < 0.01 and ev(same('Bottom front')) > 100, (ev(same('Bottom left')), ev(same('Bottom front'))))
    check("every pixel on the canvas", ev(inside))
    ev("setSpace({ axis: 'x' })"); frame()
    check("Flat from the side: the strip across is now one point", ev(same('Bottom front')) < 0.01 and ev(same('Bottom left')) > 100)
    ev("setSpace({ axis: 'y' })"); frame()
    check("Flat from the top: a post is one point", ev(same('Front left post')) < 0.01)
    for m in ['cubic', 'cylinder', 'sphere', 'frontal']:
        pg.select_option('#mapping', m); frame()
        check(f"{m}: every pixel on the canvas", ev("project.space.map") == m and ev(inside))
    check("Frontal offers Use the 3D view", pg.locator('#rightBody button', has_text='Use the 3D view').count() == 1)
    ev("setSpace({ map: 'cylinder', axis: 'y', turn: 0 })"); frame()
    a = ev("Array.from(project.fixtures.find(f => f.name === 'Bottom front')._pts.slice(0, 2))")
    ev("setSpace({ turn: 90 })"); frame()
    b = ev("Array.from(project.fixtures.find(f => f.name === 'Bottom front')._pts.slice(0, 2))")
    w4 = ev("(project.settings.compW - 2) / 4"); dx = abs(b[0] - a[0])
    check("Cylindrical: the seam moves round with its slider", min(abs(dx - w4), abs(dx - 3 * w4)) < 4, (a, b, w4))
    ev("setSpace({ map: 'flat', axis: 'z', turn: 0, scale: 2 })"); frame()
    s2 = ev(same('Bottom front')); ev("setSpace({ scale: 1 })"); frame()
    check("Scale 2: the picture twice as big on the rig", abs(s2 * 2 - ev(same('Bottom front'))) < 1, (s2, ev(same('Bottom front'))))
    ev("(() => { const z = project.zones[0]; z.layers = [newLayer('b-rainbow')]; commit(); })()")
    pg.wait_for_timeout(600)
    spread = lambda name: ev(f"(() => {{ const f = project.fixtures.find(f => f.name === '{name}'), c = f._col; let d = 0; for (let i = 3; i < c.length; i += 3) d = Math.max(d, Math.abs(c[i] - c[0]) + Math.abs(c[i + 1] - c[1]) + Math.abs(c[i + 2] - c[2])); return d; }})()")
    check("on the LEDs: the strip front to back one colour, the one across a gradient", spread('Bottom left') < 12 and spread('Bottom front') > 150, (spread('Bottom left'), spread('Bottom front')))
    ev("ui.view3 = false; update3dUI(); setTool('line')")
    check("on a canvas the mapping fills from space, fixtures can't be drawn", ev("ui.tool") == 'select' and ev("$('#rail').classList.contains('frozen')"))

    # ---- 5. the 3D view: points of view, pick, move, orbit
    ev("set3dView(true); ui.sel.clear(); onSelection(); fit3d()"); frame(); frame()
    def at(name, k=0.5):
        return ev(f"(() => {{ const s = pick3.find(s => s.f.name === '{name}'), r = cv.getBoundingClientRect(), i = Math.round((s.f._n - 1) * {k}); return [r.left + s.sp[2 * i], r.top + s.sp[2 * i + 1]]; }})()")
    def axis(v):
        return ev(f"(() => {{ const g = gizmo3.find(q => q.v === '{v}'), r = cv.getBoundingClientRect(); return [r.left + g.x, r.top + g.y]; }})()")
    pg.mouse.click(*axis('front')); frame()
    check("Z in the corner looks from the front", ev("ui.cam3.yaw === 0 && ui.cam3.pitch === 0"))
    pg.mouse.click(*axis('top')); frame()
    check("Y looks from above", ev("ui.cam3.pitch") > 89)
    pg.mouse.click(*axis('side')); frame()
    check("X looks from the side", ev("ui.cam3.yaw === -90 && ui.cam3.pitch === 0"))
    pg.mouse.click(*axis('iso')); frame(); frame()
    check("the middle looks at an angle", ev("ui.cam3.yaw === -35 && ui.cam3.pitch === 25"))
    x, y = at('Front right post'); pg.mouse.click(x, y); frame()
    check("a click on a strip selects it (its group first)", len(ev("selected()")) in (1, 12))
    ev("ui.sel = new Set([project.fixtures.find(f => f.name === 'Front right post').id]); onSelection()"); frame()
    check("the Inspector shows Start and End in X, Y, Z on one line each", pg.locator('#rightBody .sec h3', has_text='In space').count() == 1 and ev("$$('#rightBody input[aria-label=\"Start Z\"], #rightBody input[aria-label=\"End Z\"]').length") == 2)
    h0 = ev("hist.idx"); a0 = ev("project.fixtures.find(f => f.name === 'Front right post').a3.slice()")
    ev("ui.snap = false")
    x, y = at('Front right post'); pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x + 40, y, steps=4); pg.mouse.move(x + 80, y, steps=4); pg.mouse.up(); frame()
    a1 = ev("project.fixtures.find(f => f.name === 'Front right post').a3")
    check("dragging it moves it in space, one step of undo, the others stay", a1 != a0 and ev("hist.idx") == h0 + 1 and ev("project.fixtures.find(f => f.name === 'Front left post').a3") == [-200, -200, 200], (a0, a1))
    ev("undo()"); frame()
    check("undo puts it back", ev("project.fixtures.find(f => f.name === 'Front right post').a3") == a0)
    yaw = ev("ui.cam3.yaw")
    pg.mouse.move(400, 200); pg.mouse.down(); pg.mouse.move(460, 220, steps=5); pg.mouse.up(); frame()
    check("dragging empty space turns the view", ev("ui.cam3.yaw") != yaw)
    d0 = ev("ui.cam3.dist"); pg.mouse.move(700, 350); pg.mouse.wheel(0, 300); frame()
    check("scrolling zooms", ev("ui.cam3.dist") > d0)

    # ---- 6. the Inspector: typed, turned, laid flat
    ev("ui.sel = new Set([project.fixtures.find(f => f.name === 'Top front').id]); onSelection()"); frame()
    z = pg.locator('#rightBody input[aria-label="Start Z"]')
    z.fill('150'); z.press('Enter'); frame()
    check("typing its start's Z moves that end", ev("project.fixtures.find(f => f.name === 'Top front').a3[2]") == 150)
    ev("undo()"); frame()
    pg.click('#rightBody .turn3 button:has-text("Y")'); frame()
    tf = ev("project.fixtures.find(f => f.name === 'Top front')")
    check("Turn 90° about Y: across becomes front to back, about its middle", abs(tf['a3'][0]) < 1e-6 and abs(tf['b3'][0]) < 1e-6 and abs(abs(tf['a3'][2] - tf['b3'][2]) - 400) < 1e-6, (tf['a3'], tf['b3']))
    ev("undo()"); frame()
    ev("(() => { const m = newFixture('matrix', { id: 'MX', cx: 500, cy: 320, w: 100, h: 100, cols: 2, rows: 2 }); addFixture(m); })()"); frame()
    ev("ui.sel = new Set(['MX']); onSelection(); turn3Sel('x', 90)"); frame()
    mx = ev("Array.from(fxById('MX')._p3)")
    check("a matrix turned 90° about X lies on the floor, its Rotation 90° about X", max(mx[1::3]) - min(mx[1::3]) < 1e-3 and max(mx[2::3]) - min(mx[2::3]) > 40 and ev("fxById('MX').t3.rx") == 90, mx)
    pg.click('#rightBody .turn3 button:has-text("Flat")'); frame()
    check("Flat lays it back as drawn", ev("!has3(fxById('MX'))"))
    ev("ui.sel = new Set(['MX']); deleteSel()"); frame()

    # ---- 7. patching through Patch to
    ev("(() => { const c = newController({ id: 'C', outputs: 4, upo: 1 }); project.controllers.push(c); commit(); renderRight(); })()"); frame()
    ev("ui.sel = new Set(project.fixtures.map(f => f.id)); onSelection()"); frame()
    x, y = at('Top front'); pg.mouse.click(x, y, button='right'); frame()
    menu_click('Patch to'); frame(); menu_click('In runs over its 4 outputs'); frame()
    check("Patch to → In runs: four continuous runs of three strips, one universe each", ev("project.controllers[0].chains.map(c => c.length)") == [3, 3, 3, 3] and ev("countJumps(project.controllers[0])") == 0,
          ev("project.controllers[0].chains.map(c => c.length)"))
    check("every strip turned the way its run goes: each starts where the one before ends", ev("project.controllers[0].chains.every(ch => ch.map(fxById).every((f, k, L) => !k || !jumpBetween(L[k - 1], f)))"))
    ev("(() => { const c = project.controllers[0]; c.chains = [[], [], [], []]; markPatch(); commit(); ui.sel.clear(); onSelection(); })()"); frame()
    order = ['Front right post', 'Bottom front']
    # in a group: a double-click picks just the one, Shift-clicks add the next ones inside it
    x, y = at(order[0]); pg.mouse.dblclick(x, y); frame()
    x, y = at(order[1]); pg.keyboard.down('Shift'); pg.mouse.click(x, y); pg.keyboard.up('Shift'); frame()
    check("a double-click picks one strip of the cube, Shift-click adds the next", ev("[...ui.sel].map(id => fxById(id).name)") == order, ev("[...ui.sel].map(id => fxById(id).name)"))
    x, y = at('Bottom front'); pg.mouse.click(x, y, button='right'); frame()
    menu_click('Patch to'); frame(); pg.locator('.menu button[role=menuitem]', has_text='OUT 2').last.click(); frame()
    check("in the 3D view, Patch to puts them on in the order they were clicked", ev("project.controllers[0].chains[1].map(id => fxById(id).name)") == order,
          ev("project.controllers[0].chains[1].map(id => fxById(id).name)"))
    ev("ui.showWiring = true; redrawStage()"); frame(); frame()
    check("with Wiring the patch is drawn over the rig without trouble", not errs, errs[:3])

    # ---- 8. the Output run, from Highlight
    ev("(() => { const c = project.controllers[0]; c.chains = [[], [], [], []]; markPatch(); commit(); suggestRunsOn(c); })()"); frame()
    ev("setHighlight(true, 'run')"); pg.wait_for_timeout(300)
    lit = ev("project.controllers[0].chains.map(ch => ch.map(fxById).reduce((a, f) => { for (let i = 0; i < f._n; i++) if (f._col[3 * i] + f._col[3 * i + 1] + f._col[3 * i + 2]) a++; return a; }, 0))")
    check("Highlight → Output run: a short dot runs on each output", all(1 <= n <= 6 for n in lit), lit)
    ev("setHighlight(false)")

    # ---- 9. files
    back = ev("(() => { const p = hydrate(JSON.parse(serialize())); return { map: p.space.map, a: p.fixtures[0].a3, b: p.fixtures[0].b3 }; })()")
    check("the file keeps the mapping and every strip's ends", back['map'] == 'flat' and back['a'] == cube[0]['a'] and back['b'] == cube[0]['b'], back)
    rep = ev("""(() => { const p = hydrate({ space: { map: 'warp', axis: 'w', turn: 9999, scale: -1, cam: { yaw: 'a', pitch: 300 } },
      fixtures: [{ type: 'line', x1: 0, y1: 0, x2: 10, y2: 0, pixels: 3, a3: [1, 2], b3: [0, 0, 0] }, { type: 'matrix', cx: 5, cy: 5, w: 10, h: 10, cols: 2, rows: 2, t3: { x: 1, y: 'b' } },
        { type: 'circle', cx: 5, cy: 5, r: 4, pixels: 8, t3: { x: 1, y: 2, z: 3, rx: 270, ry: 0, rz: 0 } }] });
      return { s: p.space, a: 'a3' in p.fixtures[0] || 'b3' in p.fixtures[0], t: 't3' in p.fixtures[1], c: p.fixtures[2].t3 }; })()""")
    check("a file's 3D repaired: a known mapping, axis and ranges, half a strip's ends dropped, a broken placement dropped, angles taken round",
          rep['s']['map'] == 'layout' and rep['s']['axis'] == 'z' and rep['s']['turn'] == 360 and rep['s']['scale'] == 0.05
          and rep['s']['cam']['pitch'] == 90 and not rep['a'] and not rep['t'] and rep['c']['rx'] == -90, rep)
    ev("setSpace({ map: 'layout' })"); frame()
    check("back to the Canvas mapping: the sketch as drawn, the places in space kept", ev("project.fixtures.every(f => f._pts === f._lay && has3(f))"))
    check("no page errors", not errs, errs[:5])
    br.close()
finally:
    bridge.terminate()
print("FAILED: " + (", ".join(fails) if fails else "none"))
