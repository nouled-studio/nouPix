# 3D: fixtures placed in space (a strip by its two ends, anything else placed and turned), the 3D view (2D and 3D on the
# stage bar; orbit, its points of view in the corner, the floor, pick, move), the mapping onto the rig in the Content tab (No mapping, Flat,
# Cylinder, Sphere), a cube from + Add 3D (the other shapes: test_shapes.py), patching through Patch to (in the order clicked,
# in runs over a controller's outputs), the Output run, the Inspector's place in space, files and their repair. What is drawn in
# the three views, and the tools in 3D: test_views.py. Scenes and their mappings: test_scenemap.py.
import math, os, sys, time, json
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
    # (straight to a point of view, or to an angle of its own, with perspective, where a test isn't about getting there)
    pg.add_init_script("window.VIEW = v => { const C = cam3(); [C.yaw, C.pitch] = v === 'angle' ? [-35, 25] : CAM_VIEWS[v].at; C.deep = 1; redrawStage(); };")
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected")
    ev = pg.evaluate
    frame = lambda: pg.wait_for_timeout(120)
    menu_click = lambda text: pg.locator('.menu button[role=menuitem]', has_text=text).last.click()

    # ---- 1. a project from before: a flat rig, the canvas as it was, nothing new on screen
    ev("""(() => { const p = blankProject('Before');
      p.fixtures.push(newFixture('line', { id: 'L', x1: 100, y1: 100, x2: 300, y2: 100, pixels: 10 }), newFixture('matrix', { id: 'M', cx: 600, cy: 300, w: 100, h: 100, cols: 4, rows: 4 }));
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); ui.rightTab = 'content'; renderRight(); })()""")
    frame()
    check("a project from before: the canvas mapping, nothing placed in space", ev("!mapped() && project.zones.every(z => !z.space) && project.fixtures.every(f => !has3(f))"))
    check("its pixels take their colours where they are drawn", ev("project.fixtures.every(f => placesIn(project.zones[0], f) === f._pts)"))
    check("in 2D nothing is worked out in space: a flat project costs nothing more on a drag", ev("project.fixtures.every(f => f._p3 === null)"))
    check("asked for, each pixel is in space flat where drawn (X right, Y up, the canvas's middle at 0)",
          ev("(() => { const f = fxById('L'); f._p3 = fx3(f, f._pts); const W = project.settings.compW, H = project.settings.compH; return Math.abs(f._p3[0] - (100 - W / 2)) < 1e-3 && Math.abs(f._p3[1] - (H / 2 - 100)) < 1e-3 && f._p3[2] === 0; })()"))
    on = lambda: ev("$$('#views .on').map(b => b.dataset.view).join()")
    check("the stage bar has three small icons, 2D, on, both and 3D, and nothing else new; three tabs on the right", ev("$$('.stagebar #views button').filter(b => $('svg', b) && b.offsetWidth < 30).map(b => b.getAttribute('aria-label')).join()") == '2D,2D and 3D,3D (beta)' and on() == '2d' and ev("$$('#rightTabs button[data-tab]').length") == 3, on())
    check("no Mapping in the Content tab while the rig is flat", not ev("!!$('#mapping')"))
    check("the Inspector has no In space for a flat fixture on the canvas", (ev("ui.sel = new Set(['L']); ui.rightTab = 'inspector'; renderRight(); 0") or 0) == 0 and pg.locator('#rightBody .sec h3', has_text='In space').count() == 0)

    check("nor anything written in its place", ev("[...$('#rightBody').childNodes].every(n => n.nodeType === 1)"))

    # ---- 2. the 3D view
    right_at = pg.locator('#btnRight').bounding_box()['x']
    pg.click('#views [data-view="3d"]'); frame()
    check("the 3D marked β, and what that means on pointing at it", pg.locator('#views [data-view="3d"] #v3dBeta').inner_text() == 'β' and ev("$('#views [data-view=\"3d\"]').dataset.tip").startswith('3D (beta)|'))
    check("the stage bar's buttons stay where they are", pg.locator('#btnRight').bounding_box()['x'] == right_at, [right_at, pg.locator('#btnRight').bounding_box()['x']])
    tools = lambda: ev("$$('#rail button').filter(b => b.offsetWidth).map(b => b.dataset.tool)")
    check("3D shows the rig in space alone, with the drawing tools but the Zone's", on() == '3d' and ev("in3d() && !$('#view3').offsetWidth") and tools() == ['select', 'line', 'matrix', 'circle', 'dot', 'path', 'pen'], tools())
    check("what is the canvas's only is out of the way: the content and its slider, the guide, the grid and the zones", ev("['vContent', 'vContentOp', 'vGuide', 'vGrid', 'vSnap', 'vLabels', 'vWiring', 'vZones'].filter(i => ($('#' + i).closest('label') || $('#' + i)).offsetWidth)") == ['vSnap', 'vLabels', 'vWiring'])
    check("its hint once, saying beta", ev("ui.seen3") is True and ev("$$('.toast').some(t => t.textContent.startsWith('3D (beta): '))"), ev("$$('.toast').map(t => t.textContent)"))
    check("its numbers with the decimals there is room for", ev("[341.333, -341.333, 12.345, -1234.56, 0].map(short3)") == ['341.3', '-341', '12.35', '-1235', '0'], ev("[341.333, -341.333, 12.345, -1234.56, 0].map(short3)"))
    check("the Inspector shows a fixture's place in space in the 3D view", pg.locator('#rightBody .sec h3', has_text='In space').count() == 1)
    ev("setTool('line')"); frame()
    check("a drawing tool stays in the 3D, and says on which plane it draws", ev("in3d()") and ev("ui.tool") == 'line' and pg.inner_text('#hint').startswith('On the front: '), pg.inner_text('#hint'))
    ev("setTool('zone')"); frame()
    check("the Zone tool goes back to the 2D", not ev("in3d()") and ev("ui.tool") == 'zone' and tools()[-1] == 'zone')
    ev("setTool('select')")

    # ---- 3. a cube from + Add 3D
    ev("olm.loadProject(JSON.parse(JSON.stringify(blankProject('Cube'), replacer)))"); frame()
    flat_how = pg.inner_text('#fxList'); ev("set3dView(true)"); frame(); how = pg.inner_text('#fxList')
    seen = ev("(() => { drawView(); const c = $('#view'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height * 0.8 | 0).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] > 45) n++; return n; })()")
    check("nothing in it yet: a floor in the 3D view, and how to begin there, on the canvas its tools", seen > 1500 and '+ Add 3D' in how and 'pick a tool' in flat_how, [seen, how, flat_how])
    pg.click('#btnAddFx'); frame(); menu_click('Cube')
    pg.fill('.modal input[aria-label="Pixels each"]', '30'); pg.click('#shapeOk'); frame(); ev("set3dView(false)"); frame()
    cube = ev("project.fixtures.map(f => ({ n: f.name, a: f.a3, b: f.b3, px: f.pixels, g: f.group }))")
    check("+ Add 3D → Cube: twelve strips of the pixels asked, as one group named Cube", len(cube) == 12 and all(c['px'] == 30 for c in cube) and len({c['g'] for c in cube}) == 1
          and ev("groupById(project.fixtures[0].group).name") == 'Cube', cube[:2])
    corners = {}
    for c in cube:
        for p in (tuple(c['a']), tuple(c['b'])): corners[p] = corners.get(p, 0) + 1
    check("its strips run corner to corner: 8 corners, 3 strips at each, 400 across", len(corners) == 8 and all(v == 3 for v in corners.values())
          and all(abs(abs(x) - 200) < 1e-6 for p in corners for x in p), corners)
    check("its 2D sketch sits on the canvas", ev("project.fixtures.every(f => [f.x1, f.x2].every(x => x > 0 && x < project.settings.compW) && [f.y1, f.y2].every(y => y > 0 && y < project.settings.compH))"))

    # ---- 4. the mapping, in the Content tab
    ev("ui.sel.clear(); onSelection(); ui.rightTab = 'content'; renderRight()"); frame()
    check("in 2D the Content tab has no Mapping, though the rig is in space", pg.locator('#mapping').count() == 0)
    ev("set3dView(true)"); frame()
    names = ev("[...$('#mapping').options].map(o => o.textContent)"); check("with the 3D, Mapping shows in the Content tab under the zones: a list of five, No mapping at first", names == ['No mapping', 'Flat', 'Cylinder', 'Sphere', 'Unroll'] and ev("$('#mapping').value") == 'layout'
          and ev("$$('#rightBody .sec').findIndex(s => s.contains($('#mapping'))) === 1"))
    inside = "project.fixtures.every(f => { const P = placesIn(project.zones[0], f); for (let i = 0; i < P.length; i += 2) if (!(P[i] >= 0 && P[i] <= project.settings.compW && P[i + 1] >= 0 && P[i + 1] <= project.settings.compH)) return false; return true; })"
    same = lambda name: f"(() => {{ const P = placesIn(project.zones[0], project.fixtures.find(f => f.name === '{name}')); let d = 0; for (let i = 2; i < P.length; i += 2) d = Math.max(d, Math.hypot(P[i] - P[0], P[i + 1] - P[1])); return d; }})()"
    pg.select_option('#mapping', 'flat'); frame()
    check("Flat, chosen in the Content tab: from the front at first", ev("project.zones[0].space") == {'map': 'flat', 'axis': 'z'}, ev("project.zones[0].space"))
    has = lambda: ev("(() => { const s = $('#mapping').closest('.sec'); return [$$('.row .lbl', s).map(l => l.textContent), $$('button, input', s).map(b => b.textContent)]; })()")
    check("with only what it needs: From, and its four", has() == [['From'], ['Front', 'Side', 'Top', 'View']], has())
    check("Flat from the front: a strip running front to back lands on one point, one across spreads", ev(same('Bottom left')) < 0.01 and ev(same('Bottom front')) > 100, (ev(same('Bottom left')), ev(same('Bottom front'))))
    check("every pixel on the canvas", ev(inside))
    pg.locator('#rightBody .row', has_text='From').locator('button', has_text='Side').click(); frame()
    check("Flat from the side: the strip across is now one point", ev(same('Bottom front')) < 0.01 and ev(same('Bottom left')) > 100)
    pg.locator('#rightBody .row', has_text='From').locator('button', has_text='Top').click(); frame()
    check("Flat from the top: a post is one point", ev(same('Front left post')) < 0.01)
    for m in ['cylinder', 'sphere', 'unroll', 'flat']:
        pg.select_option('#mapping', m); frame()
        check(f"{m}: every pixel on the canvas" + ('' if m == 'flat' else ', nothing to set'), ev("project.zones[0].space.map") == m and ev(inside) and (m == 'flat' or has() == [[], []]), has())
    look = lambda: ev("[spaceOf(project.zones[0]).axis, viewOf(project.zones[0]).yaw, viewOf(project.zones[0]).pitch]"); from_view = lambda: (pg.locator('#rightBody .row', has_text='From').locator('button', has_text='View').click(), frame())
    ev("Object.assign(cam3(), { yaw: 60, pitch: 10 })"); from_view(); a = look(); at_view = ev(inside); ev("Object.assign(cam3(), { yaw: 20, pitch: 5 })"); frame(); b = look(); from_view(); c = look()
    check("Flat from the View: the 3D's point of view as it is then, not as it turns; pressed again, the new one", a == ['view', 60, 10] and at_view and b == a and c == ['view', 20, 5], [a, b, c])
    ev("undo(); undo()"); frame(); check("each a step of undo", look()[0] != 'view', look()); ev("VIEW('persp'); fit3d()")
    # the picture as it reads from there: as one of the points of view in the corner shows the rig, neither turned over nor upside down
    ways = ev("""() => { const C = cam3(), z = project.zones[0], out = {}; for (const [v, axis] of [['front', 'z'], ['side', 'x'], ['top', 'y'], ['persp', 'view']]) {
        setSpace({ map: 'flat', axis }, z, axis === 'view' ? { yaw: CAM_VIEWS.persp.at[0], pitch: CAM_VIEWS.persp.at[1] } : null); [C.yaw, C.pitch] = CAM_VIEWS[v].at; C.deep = 0; fit3d(); drawView();
        let far = 0; const k = pick3.map(s => { const P = placesIn(z, s.f); return Array.from({ length: s.n }, (_, i) => [s.sp[2 * i], s.sp[2 * i + 1], P[2 * i], P[2 * i + 1]]); }).flat(), a = k[0], b = k.reduce((m, p) => (Math.hypot(p[2] - a[2], p[3] - a[3]) > Math.hypot(m[2] - a[2], m[3] - a[3]) ? p : m), a), s = Math.hypot(b[0] - a[0], b[1] - a[1]) / Math.hypot(b[2] - a[2], b[3] - a[3]);
        for (const p of k) far = Math.max(far, Math.hypot(p[0] - a[0] - s * (p[2] - a[2]), p[1] - a[1] - s * (p[3] - a[3]))); out[v] = +far.toFixed(2); } C.deep = 1; return out; }""")
    check("Front, Side, Top and View: the picture on the rig as it is seen from there", len(ways) == 4 and max(ways.values()) < 1, ways)
    ev("setSpace({ map: 'cylinder' })"); frame()
    mid = lambda name: ev(f"(() => {{ const f = project.fixtures.find(f => f.name === '{name}'), P = placesIn(project.zones[0], f), i = f._n >> 1; return [P[2 * i] / project.settings.compW, P[2 * i + 1] / project.settings.compH]; }})()")
    front, back, up, down = mid('Bottom front'), mid('Bottom back'), mid('Top front'), mid('Bottom front')
    check("Cylinder: the picture's middle at the front, its edges meeting at the back, the right way up", abs(front[0] - .5) < .02 and min(back[0], 1 - back[0]) < .02 and up[1] < .01 and down[1] > .99, [front, back, up])
    ev("setSpace({ map: 'flat' })"); frame()
    ev("(() => { const z = project.zones[0]; z.layers = [newLayer('b-rainbow')]; commit(); })()")
    pg.wait_for_timeout(600)
    spread = lambda name: ev(f"(() => {{ const f = project.fixtures.find(f => f.name === '{name}'), c = f._col; let d = 0; for (let i = 3; i < c.length; i += 3) d = Math.max(d, Math.abs(c[i] - c[0]) + Math.abs(c[i + 1] - c[1]) + Math.abs(c[i + 2] - c[2])); return d; }})()")
    check("on the LEDs: the strip front to back one colour, the one across a gradient", spread('Bottom left') < 12 and spread('Bottom front') > 150, (spread('Bottom left'), spread('Bottom front')))
    sk = ev("project.fixtures.map(f => [f.x1, f.y1, Array.from(f._pts.slice(0, 2))])")
    check("the mapping leaves the 2D drawing as it is: only where the LEDs take their colours changes", all(abs(x - p[0]) < 0.01 and abs(y - p[1]) < 0.01 for x, y, p in sk) and ev(same('Bottom left')) < 0.01, sk[:2])

    # ---- 5. the 3D view: points of view, pick, move, orbit
    ev("set3dView(true); ui.sel.clear(); onSelection(); fit3d()"); frame(); frame()
    def at(name, k=0.5):
        return ev(f"(() => {{ const s = pick3.find(s => s.f.name === '{name}'), r = cv.getBoundingClientRect(), i = Math.round((s.f._n - 1) * {k}); return [r.left + s.sp[2 * i], r.top + s.sp[2 * i + 1]]; }})()")
    fly = lambda: pg.wait_for_timeout(420)
    # in the corner, X, Y and Z turning with the view and a small still cube for each point of view: a click goes there, with all in view
    go = lambda v: pg.click(f'#views3 [data-v={v}]'); lit = lambda: ev("$$('#views3 .on').map(b => b.dataset.v)"); still = lambda: ev("$$('#views3 button').map(b => b.innerHTML).join()")
    cam = lambda: ev("(() => { const C = cam3(), W = whole3(); return { yaw: C.yaw, pitch: C.pitch, deep: C.deep, whole: Math.abs(C.dist - W.dist) < .01 && C.t.every((v, q) => Math.abs(v - W.t[q]) < .01) }; })()"); persp = dict(yaw=40, pitch=20, deep=1, whole=True)
    names = lambda: ev("$$('#views3 button').filter(b => b.offsetWidth).map(b => [b.getAttribute('aria-label'), b.offsetWidth <= 28, $$('path', b).length, $$('.face', b).length])")
    ev("set3dView(false)"); frame(); flat = names(); ev("set3dView(true); VIEW('persp'); fit3d()"); frame()
    check("in the 3D view's corner four small cubes: in perspective, and from the front, the side and the top, that side of each filled; the one the 3D opens with lit",
          flat == [] and names() == [['Perspective', True, 3, 0], ['Front', True, 3, 1], ['Side', True, 3, 1], ['Top', True, 3, 1]] and lit() == ['persp'], [flat, names(), lit()])
    # beside them X, Y and Z as they point in the view: where each line ends, and the letters there is room for
    axes = lambda: ev("$$('#views3 .axes g').map(g => { const [x, y] = g.firstChild.getAttribute('d').split('L')[1].split(' ').map(Number); return [Math.round(x), Math.round(y), g.lastChild.style.display ? '' : g.textContent]; })"); a0 = axes()
    check("and beside them X, Y and Z: X to the right, Z to the left, both towards the eye, Y up", [x[2] for x in a0] == ['X', 'Y', 'Z'] and a0[0][0] > 10 and a0[0][1] > 0 and a0[1][1] < -15 and abs(a0[1][0]) <= 1 and a0[2][0] < -10 and a0[2][1] > 0, a0)
    pics = still(); pg.hover('#views3 [data-v=front]'); pg.mouse.wheel(0, -900); frame(); before = cam(); go('front'); pg.wait_for_timeout(90); moving = still(); fly(); c = cam()
    sq = ev("(() => { drawView(); const p = (n, k) => { const s = pick3.find(s => s.f.name === n), i = k ? s.n - 1 : 0; return [s.sp[2 * i], s.sp[2 * i + 1]]; }; return [p('Top front', 0), p('Top back', 0), p('Top front', 1), p('Top back', 1)]; })()")
    check("Front from near (the wheel works over them too): the whole rig from the front, flat: what is behind right behind, that cube lit", not before['whole'] and c == dict(yaw=0, pitch=0, deep=0, whole=True) and math.dist(sq[0], sq[1]) < .01 and math.dist(sq[2], sq[3]) < .01 and lit() == ['front'], [before, c, sq, lit()])
    check("the axes as they are from the front, X across, Y up; the cubes stay as they are", axes() == [[22, 0, 'X'], [0, -22, 'Y'], [0, 0, '']] and pics == moving == still(), axes())
    go('top'); fly(); c = cam(); check("Top: from above, flat", c['pitch'] > 89 and c['deep'] == 0 and c['whole'] and lit() == ['top'], [c, lit()])
    go('side'); half = []
    for _ in range(4): pg.wait_for_timeout(40); half.append(ev("[ui.cam3.yaw, ui.cam3.pitch]"))
    fly(); check("it goes there turning, not at once; the side is the right one, its front to the left", any(5 < p < 85 for _, p in half) and cam()['yaw'] == 90 and lit() == ['side'] and axes()[2][0] == -22, [half, cam(), axes()])
    go('persp'); fly(); check("Perspective: as the 3D opens", cam() == persp and lit() == ['persp'], [cam(), lit()])
    pg.dblclick('#views3 [data-v=front]'); fly(); fly(); check("a double-click goes there and stays", lit() == ['front'] and cam()['yaw'] == 0, [lit(), cam()])
    # the floor: always the floor, a grid seen from above, one line from the front or the side, never a wall behind the rig
    floor = lambda yaw, pitch, deep: ev("""([yaw, pitch, deep]) => { const C = cam3(), was = { ...C }; Object.assign(C, { yaw, pitch, deep }); const L = [], real = { m: ctx.moveTo, l: ctx.lineTo }; let p = null;
      ctx.moveTo = (x, y) => { p = [x, y]; }; ctx.lineTo = (x, y) => { L.push([...p, x, y]); }; try { drawFloor(C, camM(C), layFloor(bounds3(project.fixtures))); } finally { delete ctx.moveTo; delete ctx.lineTo; Object.assign(C, was); }
      const y = L.map(l => [l[1], l[3]]).flat(), x = L.map(l => [l[0], l[2]]).flat(); return [L.length, Math.max(...y) - Math.min(...y), Math.max(...x) - Math.min(...x)]; }""", [yaw, pitch, deep])
    way = [floor(40 * k, 20 * k, k) for k in (1, .75, .5, .25, .1, .02, 0)]; side = floor(90, 0, 0); top = floor(0, 89.9, 0)
    check("the floor sinks into one line on the way to Front, and is one from the side; from above, a grid", all(a[1] > b[1] for a, b in zip(way, way[1:])) and way[-1][1] < .5 and way[-1][2] > 100 and side[1] < .5 and top[0] > 16 and abs(top[1] - top[2]) < 2, [way, side, top])
    clear = "(() => { const a = $('#views3 svg').getBoundingClientRect(), b = $('#rail').getBoundingClientRect(); return [a.left >= b.right || a.top >= b.bottom, Math.round(a.left - b.left)]; })()"; tall = ev(clear); pg.set_viewport_size({"width": 1440, "height": 640}); frame(); low = ev(clear); pg.set_viewport_size({"width": 1440, "height": 950}); frame()
    check("on a low window they stand beside the tools, not under them", tall == [True, 0] and low[0] and low[1] > 40, [tall, low])
    # flat, what is under the pointer is still what is picked, and a drag moves it as far as the pointer
    go('front'); fly(); x, y = at('Top front', .3); under = ev("([x, y]) => { const b = cv.getBoundingClientRect(), r = ray3(x - b.left, y - b.top), f = project.fixtures.find(f => f.name === 'Top front'), p = onPlane(r, f.a3, [0, 0, 1]), i = Math.round((f._n - 1) * .3), P = f._p3; return Math.hypot(p[0] - P[3 * i], p[1] - P[3 * i + 1]); }", [x, y])
    check("flat, a point on the stage is that point in space", under < .5, under)
    pg.mouse.move(400, 200); pg.mouse.down(); pg.mouse.move(402, 200); pg.mouse.up(); frame(); still = cam(); pg.mouse.down(); pg.mouse.move(470, 220, steps=6); fly(); c = cam(); pg.mouse.up()
    check("a click there leaves it as it is; turning the view brings the perspective back", still == dict(yaw=0, pitch=0, deep=0, whole=True) and c['deep'] == 1 and c['yaw'] < -20 and lit() == [], [still, c, lit()])
    go('front'); pg.wait_for_timeout(60); pg.mouse.move(*at('Front left post')); pg.mouse.wheel(0, -120); fly(); check("the wheel on the way takes over", not cam()['whole'], cam())
    keys = []
    for k in ('Numpad1', 'Numpad3', 'Numpad7', 'Numpad0'): pg.keyboard.press(k); fly(); keys.append((lit() or ['-'])[0])
    check("the number pad's 1, 3, 7 and 0, as in Blender", keys == ['front', 'side', 'top', 'persp'] and cam() == persp, [keys, cam()])
    pg.hover('#views3 [data-v=top]'); pg.wait_for_timeout(500); tip = ev("(() => { const t = $('.tip:not([hidden])'), b = t.getBoundingClientRect(); return [t.textContent, b.top >= 0 && b.bottom <= innerHeight]; })()"); check("each says what it shows, and its key", tip[0].startswith('Top · Num 7') and tip[1], tip)
    pg.mouse.move(700, 350)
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
    ev("() => { VIEW('angle'); fit3d(); }"); frame(); b = ev("(() => { const b = cv.getBoundingClientRect(); return [b.left, b.top]; })()"); led = lambda: ev("(() => { drawView(); const s = pick3.find(s => s.f.name === 'Front left post'); return [s.sp[0], s.sp[1]]; })()")
    p0 = led(); d0 = ev("ui.cam3.dist"); pg.mouse.move(round(b[0] + p0[0]), round(b[1] + p0[1])); ptr = [round(b[0] + p0[0]) - b[0], round(b[1] + p0[1]) - b[1]]
    for _ in range(5): pg.mouse.wheel(0, -240); frame()
    p1 = led(); d1 = ev("ui.cam3.dist"); near = ev("(() => { const f = project.fixtures.find(f => f.name === 'Front left post'); return Math.hypot(...f.a3.map((v, q) => v - ui.cam3.t[q])); })()")
    check("towards what is under the pointer, as on the canvas; turning then goes round it", d1 < d0 / 5 and math.dist(ptr, p1) < math.dist(ptr, p0) * d0 / d1 + 1 and near < 80, [d0, d1, ptr, p0, p1, near])
    for _ in range(12): pg.mouse.wheel(0, 600)
    frame(); lost = ev("(() => { drawView(); const L = pick3, x = Math.max(...L.map(s => s.x1)) - Math.min(...L.map(s => s.x0)); return [ui.cam3.dist / whole3().dist, x, L.every(s => s.x0 > 0 && s.y0 > 0 && s.x1 < VW && s.y1 < VH)]; })()")
    check("as far as the rig still shows, no further", 9 < lost[0] <= 10.01 and lost[1] > 15 and lost[2], lost)
    fit = ev("""() => { const C = cam3(), was = [C.yaw, C.pitch], room = [], share = []; fit3d();
      for (let yaw = 0; yaw < 360; yaw += 30) for (const pitch of [-60, 0, 25, 85]) { C.yaw = yaw; C.pitch = pitch; drawView(); const L = shown3.list, m = k => Math.min(...L.map(s => s[k])), M = k => Math.max(...L.map(s => s[k]));
        room.push(m('x0'), m('y0'), VW - M('x1'), VH - M('y1')); share.push((M('y1') - m('y0')) / VH); } [C.yaw, C.pitch] = was; drawView(); return [Math.round(Math.min(...room)), +Math.min(...share).toFixed(2), +Math.max(...share).toFixed(2)]; }""")
    check("Fit: the rig fills the stage, all of it in view however it is turned", fit[0] >= 10 and fit[1] > 0.4 and fit[2] > 0.65, fit)

    # handles: a strip's end dragged onto another's corner clicks onto it; an arrow moves along its axis only
    ev("ui.sel = new Set([project.fixtures.find(f => f.name === 'Top front').id]); onSelection(); VIEW('angle'); fit3d()"); frame(); frame()
    r0 = ev("(() => { const b = cv.getBoundingClientRect(); return [b.left, b.top]; })()")
    hd = ev("handles3.filter(h => h.kind === 'end').map(h => [h.k, h.x, h.y])")
    check("a strip selected in the 3D view: three arrows and its two ends as handles", len(hd) == 2 and ev("handles3.filter(h => h.kind === 'axis').length") >= 2, hd)
    tgt = ev("(() => { const f = project.fixtures.find(f => f.name === 'Back left post'), C = cam3(); const [x, y] = proj3(C, camM(C), f.b3); return [x, y, f.b3]; })()")
    k, ex, ey = [x for x in hd if x[0] == 'b3'][0]
    pg.mouse.move(r0[0] + ex, r0[1] + ey); pg.mouse.down(); pg.mouse.move(r0[0] + ex + 30, r0[1] + ey + 30, steps=4); pg.mouse.move(r0[0] + tgt[0] + 5, r0[1] + tgt[1] - 4, steps=4); pg.mouse.up(); frame()
    check("its end dragged near another strip's corner lands exactly on it, one step of undo", ev("project.fixtures.find(f => f.name === 'Top front').b3") == tgt[2], (ev("project.fixtures.find(f => f.name === 'Top front').b3"), tgt[2]))
    ev("undo()"); frame(); frame()
    a0 = ev("project.fixtures.find(f => f.name === 'Top front').a3.slice()")
    ya = ev("(() => { const h = handles3.find(h => h.kind === 'axis' && h.q === 1); return [h.x1, h.y1]; })()")
    letters = lambda: ev("() => { const out = [], f = ctx.fillText; ctx.fillText = function (t, ...a) { out.push(t); return f.call(this, t, ...a); }; drawView(); delete ctx.fillText; return out.filter(t => /^[XYZ]\\b/.test(t)); }"); none = letters()
    pg.mouse.move(r0[0] + ya[0], r0[1] + ya[1]); frame(); one = letters(); pg.mouse.down(); pg.mouse.move(r0[0] + ya[0] + 15, r0[1] + ya[1] - 50, steps=5); two = letters(); pg.mouse.up(); frame()
    check("an arrow says which axis it is, pointed at and dragged", [none, one, two] == [[], ['Y'], ['Y']], [none, one, two])
    a1 = ev("project.fixtures.find(f => f.name === 'Top front').a3")
    check("the Y arrow moves it straight up, nothing else", a1[1] > a0[1] and a1[0] == a0[0] and a1[2] == a0[2], (a0, a1))
    ev("undo()"); frame()
    size = ev("""() => { const C = cam3(), d = C.dist, t = C.t, out = []; C.t = bounds3(selected()).c; for (const k of [9, 0.7, 0.55, 0.42, 0.05]) { C.dist = d * k; const H = hold3(C, camM(C)); out.push([H.R, H.R / (far3(H.list, H.c) * H.at[3])]); } C.dist = d; C.t = t; drawView(); return [out, Math.min(VW, VH)]; }""")
    share = [x[1] for x in size[0][1:4]]; check("the arrows and rings come nearer and go further with what is selected, from the least one can take hold of to a sixth of the stage",
          size[0][0][0] == 20 and max(share) - min(share) < .001 and size[0][3][0] > size[0][1][0] * 1.5 and abs(size[0][4][0] - size[1] / 6) < .01, size)
    ends = ev("() => { const C = cam3(), d = C.dist, n = () => { drawView(); return handles3.filter(h => h.kind === 'end').length; }, near = n(); C.dist = d * 9; const far = n(); C.dist = d; drawView(); return [near, far]; }")
    check("a strip that small on screen: its arrows and rings, not its ends over them", ends == [2, 0], ends)
    # rings: turning by dragging, about the axes that do something
    rings = lambda: ev("handles3.filter(h => h.kind === 'turn').map(h => 'XYZ'[h.q])")
    strip = "project.fixtures.find(f => f.name === 'Top front')"; of = lambda: ev(f"[...{strip}.a3, ...{strip}.b3]")
    check("a strip lying along X: a ring to turn it about Y and one about Z, none about itself", rings() == ['Y', 'Z'], rings())
    def ring(axis, off):   # a point of an axis's ring, so many degrees from the one closest to the eye
        return ev("([q, off]) => { const h = handles3.find(h => h.kind === 'turn' && h.q === q), C = cam3(), M = camM(C), at = a => proj3(C, M, ringAt(h.c, q, h.r, a * Math.PI / 180)); let a = 0; for (let i = 0; i < 360; i += 5) if (at(i)[2] < at(a)[2]) a = i; return at(a + off).slice(0, 2); }", ['XYZ'.index(axis), off])
    s0 = of(); x, y = ring('Y', 25); h0 = ev("hist.idx")
    pg.mouse.move(r0[0] + x, r0[1] + y); frame(); hot = ev("[hot3, cv.style.cursor]")
    pg.mouse.down(); pg.mouse.move(r0[0] + x + 10, r0[1] + y, steps=4); pg.mouse.move(r0[0] + x + 22, r0[1] + y - 2, steps=4); frame()
    during = ev("[drag3.deg, handles3.length]"); word = letters(); pg.mouse.up(); frame(); s1 = of(); mid = lambda s: [(s[i] + s[i + 3]) / 2 for i in range(3)]; length = lambda s: math.dist(s[:3], s[3:])
    check("pointed at, the ring lights up; dragged, it turns the strip about Y round its middle, as long as before, one step of undo", hot == ['turn1', 'grab'] and 10 < abs(during[0]) < 90 and s1[1] == s0[1] and s1[4] == s0[4]
          and math.dist(mid(s0), mid(s1)) < .01 and abs(length(s1) - length(s0)) < .01 and s1[2] != s0[2] and ev("hist.idx") == h0 + 1, [hot, during, s1])
    want = abs(math.degrees(math.atan2(s1[5] - s1[2], s1[3] - s1[0]))); check("by the angle it said, in whole degrees, after its axis", abs(want - abs(during[0])) < .1 and during[0] == round(during[0]) and word == [f'Y {during[0]}°'] and rings() == ['X', 'Y', 'Z'], [want, during, rings()])
    ev("undo()"); frame(); check("undo turns it back", of() == s0, of())
    took = ev("""() => { const out = [], dir = h => { const L = Math.hypot(h.x1 - h.x0, h.y1 - h.y0); return [L, (h.x1 - h.x0) / L, (h.y1 - h.y0) / L]; };
      for (const h of handles3.filter(h => h.kind === 'axis')) { const [L, u, v] = dir(h), at = (k, off) => { const g = hitHandle3(h.x0 + u * k - v * off, h.y0 + v * k + u * off); return !!g && g.kind + g.q === 'axis' + h.q; }; out.push(at(L + 5, 0), at(L, 3)); }
      return [out, handles3.filter(h => h.kind === 'turn').map(h => h.near.filter(g => { const t = hitHandle3(g[0], g[1]); return t && t.kind === 'turn' && t.q === h.q; }).length / h.near.length)]; }""")
    check("an arrow is taken by its head and its line, a ring all along but where something crosses it", all(took[0]) and len(took[1]) == 2 and min(took[1]) > .8, took)
    x, y = ring('Z', 25); pg.mouse.move(r0[0] + x, r0[1] + y); pg.keyboard.down('Shift'); pg.mouse.down(); degs = []
    for i in range(12): pg.mouse.move(r0[0] + x + 2 * i, r0[1] + y - 3 * i); degs.append(ev("drag3.deg"))
    pg.mouse.up(); pg.keyboard.up('Shift'); frame(); check("with Shift, in steps of 15°", len(set(degs)) >= 3 and all(d % 15 == 0 for d in degs) and of()[2] == s0[2], degs)
    ev("undo(); VIEW('front'); fit3d()"); frame(); frame()
    x, y = ring('Y', 30); pg.mouse.move(r0[0] + x, r0[1] + y); pg.mouse.down(); pg.mouse.move(r0[0] + x + 15, r0[1] + y, steps=5); pg.mouse.move(r0[0] + x + ev("hold3(cam3(), camM(cam3())).R"), r0[1] + y + 2, steps=8); frame(); e1 = ev("drag3.deg")
    pg.mouse.move(r0[0] + x, r0[1] + y, steps=8); frame(); e0 = ev("drag3.deg"); h0 = ev("hist.idx"); pg.mouse.up(); frame()
    check("a ring seen from its edge turns evenly along its line, about a radian for its radius; back where it was held, nothing changed nor kept", 45 <= abs(e1) <= 60 and e0 == 0 and of() == s0 and ev("hist.idx") == h0, [e1, e0, of()])
    ev("VIEW('angle'); ui.sel = new Set(project.fixtures.filter(f => f.group).map(f => f.id)); onSelection(); fit3d()"); frame(); frame(); all_rings = rings()
    held = lambda: ev("hold3(cam3(), camM(cam3())).R"); was = held()
    g0 = ev("project.fixtures.filter(f => f.group).map(f => f.a3.concat(f.b3))"); x, y = ring('X', 25); pg.mouse.move(r0[0] + x, r0[1] + y); pg.mouse.down(); pg.mouse.move(r0[0] + x + 2, r0[1] + y + 20, steps=6); frame(); turning = held(); pg.mouse.up(); frame()
    check("a ring keeps its size while it turns them, and after", abs(turning - was) < .01 and abs(held() - was) < 1, [was, turning, held()])
    g1 = ev("project.fixtures.filter(f => f.group).map(f => f.a3.concat(f.b3))"); same_x = all(abs(a[0] - b[0]) < .01 and abs(a[3] - b[3]) < .01 for a, b in zip(g0, g1))
    check("a group: a ring for each axis, all of it turned together about X", all_rings == ['X', 'Y', 'Z'] and g1 != g0 and same_x and all(abs(length(a) - length(b)) < .02 for a, b in zip(g0, g1)), all_rings)
    ev("undo()"); frame()
    ev("() => { project.fixtures.push(newFixture('dot', { id: 'DOT', cx: 500, cy: 300, size: 10, t3: { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0 } })); ui.sel = new Set(['DOT']); markGeom(); rebuildGeometry(); onSelection(); }"); frame(); frame()
    check("a dot has nothing to turn: arrows only", rings() == [] and ev("handles3.filter(h => h.kind === 'axis').length") >= 2)
    # a drawing that lies flat: a handle of it pressed and let go changes nothing, dragged it is placed in space
    h1 = ev("hist.idx"); ev("() => { project.fixtures = project.fixtures.filter(f => f.id !== 'DOT'); addFixture(newFixture('circle', { id: 'FLAT', name: 'Flat', cx: 500, cy: 300, r: 60, pixels: 30 })); fit3d(); }"); frame(); frame()
    was = [ev("serialize()"), ev("hist.idx")]; x, y = ev("(() => { const h = handles3.find(h => h.kind === 'point'); return [h.x, h.y]; })()")
    pg.mouse.move(r0[0] + x, r0[1] + y); pg.mouse.down(); pg.mouse.up(); frame(); pressed = [ev("serialize()"), ev("hist.idx")]
    pg.mouse.move(r0[0] + x, r0[1] + y); pg.mouse.down(); pg.mouse.move(r0[0] + x + 40, r0[1] + y + 5, steps=4); pg.mouse.up(); frame()
    check("a handle pressed and let go changes nothing; dragged, the drawing is placed in space, one step of undo", pressed == was and ev("[has3(fxById('FLAT')), fxById('FLAT').r > 60, hist.idx]") == [True, True, was[1] + 1], ev("[has3(fxById('FLAT')), fxById('FLAT').r, hist.idx]"))
    ev("h => { while (hist.idx > h) undo(); }", h1)
    ev("() => { ui.sel = new Set([project.fixtures.find(f => f.name === 'Top front').id]); markGeom(); rebuildGeometry(); onSelection(); VIEW('angle'); fit3d(); }"); frame()
    ev("ui.rightTab = 'content'; renderRight()"); pg.wait_for_timeout(200)
    check("the Content tab's Mapping: a list with its small pictures, then the canvas beside the rig in its light", pg.locator('#rightBody .mapsel > svg').count() == 1 and pg.locator('#mapping option svg').count() == 5 and pg.locator('#rightBody .mapprev canvas:visible').count() == 1
          and ev("(() => { const c = $('#rightBody .mapprev canvas'), d = c.getContext('2d').getImageData(c.width / 2 + 4, 0, c.width / 2 - 4, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] > 120) n++; return n; })()") > 50)

    # ---- 6. the Inspector: typed, turned, laid flat
    ev("ui.sel = new Set(project.fixtures.filter(f => f.group).map(f => f.id)); onSelection()"); frame()
    heads = lambda: [h.lower() for h in pg.locator('#rightBody .sec h3').all_inner_texts()]
    val = lambda label: float(pg.locator(f'#rightBody input[aria-label="{label}"]').input_value())
    check("in the 3D view the Inspector arranges in space only: no Arrange nor Geometry of the canvas", 'in space' in heads() and 'arrange' not in heads() and 'geometry' not in heads(), heads())
    check("a cube selected: its middle and its size", [val(f'Position {q}') for q in 'XYZ'] == [0, 0, 0] and [val(f'Size {q}') for q in 'WHD'] == [400, 400, 400], [val(f'Size {q}') for q in 'WHD'])
    P0 = ev("JSON.stringify(project.fixtures.map(f => [f.a3, f.b3]))"); flat0 = ev("JSON.stringify(project.fixtures.map(f => [f.x1, f.y1, f.x2, f.y2]))")
    i = pg.locator('#rightBody input[aria-label="Size H"]'); i.click(); i.press('ControlOrMeta+A'); i.type('200', delay=40); i.press('Enter'); frame()
    B = ev("bounds3(selected())"); check("its height typed: half as high, standing where it stood, as wide and deep as before, to the last decimal", B['lo'] == [-200, -200, -200] and B['hi'] == [200, 0, 200], B)
    check("the canvas's drawing left as it is", ev("JSON.stringify(project.fixtures.map(f => [f.x1, f.y1, f.x2, f.y2]))") == flat0)
    ev("undo()"); frame(); check("one step of undo", ev("JSON.stringify(project.fixtures.map(f => [f.a3, f.b3]))") == P0)
    i = pg.locator('#rightBody input[aria-label="Position X"]'); i.fill('150'); i.press('Enter'); frame()
    check("its place typed moves all of it", ev("bounds3(selected()).c") == [150, 0, 0], ev("bounds3(selected()).c")); ev("undo()"); frame()
    i = pg.locator('#rightBody input[aria-label="Turn by, in degrees"]'); i.fill('45'); i.press('Enter'); pg.click('#rightBody .turn3 button:has-text("Y")'); frame()
    w = ev("bounds3(selected()).size"); check("turned 45° about Y: its corners to the front, its height the same", abs(w[0] - 565.685) < .01 and abs(w[2] - 565.685) < .01 and w[1] == 400, w); ev("undo(); turn3By.deg = 90"); frame()
    ev("ui.sel = new Set([project.fixtures.find(f => f.name === 'Top front').id]); onSelection()"); frame()
    i = pg.locator('#rightBody input[aria-label="Length in space"]'); was = i.input_value(); i.fill('100'); i.press('Enter'); frame(); L = ev("(() => { const f = project.fixtures.find(f => f.name === 'Top front'); return [f.a3, f.b3]; })()")
    check("a strip's length typed: from its start, the same way", was == '400' and L == [[-200, 200, 200], [-100, 200, 200]], [was, L]); ev("undo()"); frame()
    check("its pitch is the one in space, in a row of its own with its lock", pg.locator('#rightBody input[aria-label="Pitch"]').input_value() == '13.79' and pg.locator('#rightBody .pitchlock').count() == 1, ev("project.fixtures[0]._n"))
    S0 = ev("JSON.stringify(project.zones[0].space)"); ev("set3dView(false)"); frame(); check("in 2D with Flat: Arrange, with how large it shows, nothing of the 3D", 'in space' not in heads() and 'arrange' in heads() and 'geometry' not in heads() and pg.locator('#rightBody input[aria-label="Width of the selection"]').count() == 1 and pg.locator('#rightBody input[aria-label*="Z"]').count() == 0, heads())
    ev("setSpace(null); renderRight()"); frame(); H2 = heads(); one_line = ev("(() => { const y = $$('.rotbtns .rotb').map(b => Math.round(b.getBoundingClientRect().top)); return new Set(y).size === 1; })()"); ev("s => { setSpace(JSON.parse(s)); set3dView(true); }", S0); frame()
    check("with no mapping as well: Arrange and Geometry, as in a project with nothing in space; the four turns on one line", 'in space' not in H2 and all(k in H2 for k in ('arrange', 'geometry')) and one_line, [H2, one_line])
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
    # on a controller of 8 outputs of 680 pixels: only as many outputs as it takes (a cube needs four runs to be continuous)
    big = ev("(() => { const c = newController({ id: 'C8', mode: 'pixels', outputs: 8, pxOut: 680 }); project.controllers.push(c); for (const f of project.fixtures) unassign(f.id); suggestRunsOn(c); return [c.chains.map(ch => ch.length), countJumps(c)]; })()")
    check("In runs uses as few outputs as continuous runs need, not all of them", big[0] == [3, 3, 3, 3, 0, 0, 0, 0] or (sorted(big[0], reverse=True)[:4] and sum(1 for n in big[0] if n) == 4 and big[1] == 0), big)
    ev("(() => { const f = project.fixtures.find(f => f.name === 'Top front'); f.pixels = 900; markGeom(); rebuildGeometry(); suggestRunsOn(ctrlById('C8')); })()"); frame()
    check("a strip longer than an output takes is said so", 'longer than an output takes' in ev("[...document.querySelectorAll('.toast')].map(t => t.textContent).join(' | ')"), ev("[...document.querySelectorAll('.toast')].map(t => t.textContent).slice(-1)"))
    # what doesn't touch: each on to the nearest one, turned so the cables between are short, and shared out in that order
    runs = ev("""() => { const made = (id, set, dx = 0) => { const r = shapeStrips(id, set); return shapeFixtures(r.strips, r.set.px, [dx, 0, 0]).map(f => { f._pts = computePoints(f); f._n = f._pts.length / 2; return f; }); };
      const say = (L, outs, cap) => suggestRuns(L, outs, cap).filter(r => r.length).map(r => r.map(s => (L.indexOf(s.f) + 1) + (s.flip ? "'" : '')).join(' ')), arches = made('arches', { w: 360, h: 330, d: 900, n: 10, px: 90 }), col = n => ({ w: 200, h: 400, n, px: 60 });
      return { arches: say(arches, 4, 340), mixed: say([9, 2, 5, 0, 7, 1, 8, 3, 6, 4].map(k => arches[k]), 4, 340), alone: say(arches, 16, 680), rings: say(made('rings', { w: 440, h: 380, n: 7, px: 140 }), 4, 340), column: say(made('column', { w: 260, h: 480, n: 16, px: 70 }), 4, 340),
        sphere: say(made('sphere', { w: 440, n: 18, px: 70 }), 8, 340), cone: say(made('cone', { w: 300, h: 480, n: 12, px: 50 }), 4, 680), apart: say(made('column', col(10)).concat(made('column', col(4), 1500)), 2, 680) }; }""")
    check("In runs with a tunnel's arches: 1 to 3, 4 to 6, 7 and 8, 9 and 10, from one side to the other and back", runs['arches'] == ["1 2' 3", "4 5' 6", "7 8'", "9 10'"], runs['arches'])
    names = ['10', '3', '6', '1', '8', '2', '9', '4', '7', '5']; told = [[int(names[int(w.strip("'")) - 1]) for w in r.split()] for r in runs['mixed']]
    check("the same picked in any order: the ones next to each other together", all(abs(b - a) == 1 for r in told for a, b in zip(r, r[1:])) and sorted(len(r) for r in told) == [2, 2, 3, 3], told)
    check("with an output for each, one each in their order, none turned", runs['alone'] == [str(k) for k in range(1, 11)], runs['alone'])
    check("rings, closed: in their order, none turned; a column's strips up and down", runs['rings'] == ['1 2', '3 4', '5 6', '7'] and runs['column'] == ["1 2' 3 4'", "5 6' 7 8'", "9 10' 11 12'", "13 14' 15 16'"], [runs['rings'], runs['column']])
    check("a sphere's and a cone's, that all meet at one place: each on to the one beside it", runs['sphere'] == ["1 2' 3 4'", "5 6' 7 8'", "9 10' 11 12'", "13 14' 15 16'", "17 18'"] and runs['cone'] == ["1 2' 3 4'", "5 6' 7 8'", "9 10'", "11 12'"], [runs['sphere'], runs['cone']])
    check("two columns far apart on two outputs: one each, not a cable from one to the other", runs['apart'] == ["1 2' 3 4' 5 6' 7 8' 9 10'", "11 12' 13 14'"], runs['apart'])
    # a second rig on the same controller, outputs that take different amounts, dots and matrices, and one with no room
    on = ev("""() => { const was = JSON.stringify(project, replacer), out = {}, c = () => project.controllers[0], told = () => c().chains.map(ch => ch.map(id => fxById(id).name.replace(/^\\D+/, '') + (fxById(id).reverse ? "'" : '')).join(' '));
      const start = o => { olm.loadProject(blankProject('Runs')); set3dView(true); project.controllers = [newController(Object.assign({ id: 'R', name: 'Runs' }, o))]; ensureChains(c()); markPatch(); commit(); }, go = () => { suggestRunsOn(c(), selected()); rebuildGeometry(); ensurePatch(); };
      start({ mode: 'pixels', outputs: 8, pxOut: 680 }); addShape('rings', { n: 4, px: 300 }); go(); out.first = told(); addShape('arches', { w: 300, h: 300, d: 600, n: 6, px: 90 }); go(); out.second = told(); go(); out.again = told();
      start({ mode: 'universes', outputs: 4, upo: 4, same: false, upos: [4, 4, 3, 3] }); addShape('column', { w: 300, h: 500, n: 14, px: 144 }); go(); out.own = told(); out.over = project.fixtures.filter(f => f._patch.overflow).length;
      start({ mode: 'pixels', outputs: 2, pxOut: 200 }); const L = []; for (let i = 0; i < 12; i++) L.push(newFixture('dot', { name: 'P' + (i + 1), cx: 500 + 200 * Math.cos(i * 7 * Math.PI / 6), cy: 320 + 200 * Math.sin(i * 7 * Math.PI / 6), size: 10 })); for (let i = 0; i < 3; i++) L.push(newFixture('matrix', { name: 'M' + (20 + i), cx: 60 + 80 * i, cy: 600, w: 60, h: 60, cols: 8, rows: 8 }));
      project.fixtures.push(...L); markGeom(); rebuildGeometry(); commit(); ui.sel = new Set(L.map(f => f.id)); go(); out.dots = told(); out.left = project.fixtures.filter(f => !f._patch).length;
      start({ mode: 'pixels', outputs: 2, pxOut: 96 }); addShape('cube', { px: 16 }); go(); addShape('rings', { n: 2, px: 20 }); go(); out.full = [told().join(' ').split(' ').length, document.querySelectorAll('.toast')[document.querySelectorAll('.toast').length - 1].textContent]; olm.loadProject(JSON.parse(was)); set3dView(true); return out; }"""); frame()
    check("In runs for a second rig: on the outputs with nothing on them, and the same ones when asked again", on['first'] == ['1', '2', '3', '4', '', '', '', ''] and on['second'] == ['1', '2', '3', '4', "1 2'", "3 4'", '5', '6'] == on['again'], [on['first'], on['second'], on['again']])
    check("outputs that take different amounts each get what they take", on['own'] == ["1 2' 3 4'", "5 6' 7 8'", "9 10' 11", "12 13' 14"] and on['over'] == 0, [on['own'], on['over']])
    seq = [int(w) for w in ' '.join(on['dots']).split() if int(w) < 20]; step = [min((b - a) * 7 % 12, (a - b) * 7 % 12) for a, b in zip(seq, seq[1:])]
    check("dots and matrices go in too: the dots of a ring each on to the next, nothing turned nor left out", on['left'] == 0 and len(seq) == 12 and sum(1 for s in step if s != 1) <= 2 and "'" not in ''.join(on['dots']), on['dots'])
    check("a controller with no room left says so", on['full'][0] == 12 and 'no room left' in on['full'][1], on['full'])
    ev("(() => { project.fixtures.find(f => f.name === 'Top front').pixels = 30; project.controllers = project.controllers.filter(c => c.id !== 'C8'); markGeom(); markPatch(); rebuildGeometry(); commit(); })()"); frame()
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
    # a right-click on nothing: what can be added there; dragged, it pans as before
    box = pg.locator('#view').bounding_box(); x, y = box['x'] + box['width'] - 40, box['y'] + 40
    pg.mouse.click(x, y, button='right'); frame(); items = [t.split('\n')[0] for t in pg.locator('.menu button[role=menuitem]').all_inner_texts()]
    check("a right-click on nothing in the 3D view: shapes, paste, select all, fit, imports", items == ['Add a shape…', 'Paste', 'Select all', 'Fit to view', 'Import 3D model (beta)…', 'Import pixels (CSV)…'], items)
    menu_click('Add a shape'); frame(); check("Add a shape… shows them drawn", pg.locator('.mgrid button').count() == 12); pg.keyboard.press('Escape'); frame()
    was = ev("ui.cam3.t.slice()"); pg.mouse.move(x, y); pg.mouse.down(button='right'); pg.mouse.move(x - 60, y + 30, steps=4); pg.mouse.up(button='right'); frame()
    check("a right-drag there pans, with no menu", ev("ui.cam3.t.slice()") != was and pg.locator('.menu').count() == 0); ev("fit3d()"); frame()
    # with Wiring, as on the canvas: the marks in red, the light as it is, no colours of its own; OUT n where each output begins
    look = lambda hover: ev("""hover => { const f = hover && project.fixtures.find(f => f.name === hover), was = ui.hoverFx, real = ctx.fillText, said = []; ui.hoverFx = f ? f.id : null;
      ctx.fillText = function (t, x, y) { said.push([String(t), ctx.fillStyle, x, y, ctx.measureText(t).width]); return real.apply(this, arguments); };
      try { drawView(); } finally { ctx.fillText = real; }
      const d = ctx.getImageData(0, 0, cv.width, cv.height).data; let red = 0, other = 0, light = 0;
      for (let i = 0; i < d.length; i += 4) { const r = d[i], g = d[i + 1], b = d[i + 2]; if (Math.max(r, g, b) - Math.min(r, g, b) > 50) { if (r > 1.6 * g && r > 1.6 * b) red++; else other++; } else if (g > 110) light++; }
      const outs = said.filter(s => /^OUT /.test(s[0])), at = outs.map(s => { const p = project.controllers[0].chains[+s[0].slice(4) - 1].map(id => pick3.find(q => q.f.id === id))[0]; return p ? Math.hypot(Math.max(s[2] - p.sp[0], p.sp[0] - s[2] - s[4], 0), p.sp[1] - s[3]) : 999; });
      ctx.fillStyle = SC.canvasSel; const lit = outs.filter(s => s[1] === ctx.fillStyle).map(s => s[0]); ui.hoverFx = was; return { outs: outs.map(s => s[0]).sort(), at, lit, red, other, light }; }""", hover)
    layers = ev("() => { const L = project.zones.map(z => z.layers); project.zones.forEach(z => { z.layers = []; }); ui.sel.clear(); onSelection(); window.kept = L; return L.length; }"); frame(); frame(); plain = look(None)
    ev("ui.showWiring = true; redrawStage()"); frame(); frame(); w = look(None); used = ev("project.controllers[0].chains.map((c, i) => c.length ? 'OUT ' + (i + 1) : null).filter(Boolean).sort()"); hov = ev("fxById(project.controllers[0].chains.find(c => c.length > 1)[1]).name"); on = look(hov)
    check("with Wiring: where each output begins, by its mark; the marks in red, nothing painted in colours", w['outs'] == used and max(w['at']) < 30 and w['red'] > plain['red'] + 100 and w['other'] <= plain['other'] + 20 and not errs, [plain, w, used, errs[:3]])
    check("a strip pointed at: all of its output stands out, line and name", len(on['lit']) == 1 and not w['lit'] and on['light'] > w['light'] + 200, [w, on, hov])
    along = ev("""() => { const real = arrowHead, got = [], keep = project.fixtures, C = cam3(), was = [C.yaw, C.pitch]; ui.showWiring = false; project.fixtures = [newFixture('circle', { id: 'ROUND', cx: 500, cy: 300, r: 100, pixels: 60 })]; ui.sel = new Set(['ROUND']);
      markGeom(); rebuildGeometry(); VIEW('front'); fit3d(); window.arrowHead = (x, y, a) => got.push([x, y, a]); try { drawView(); } finally { window.arrowHead = real; }
      const s = pick3[0], cx = (s.x0 + s.x1) / 2, cy = (s.y0 + s.y1) / 2, off = got.map(([x, y, a]) => Math.abs(Math.cos(a - Math.atan2(y - cy, x - cx)))); project.fixtures = keep; ui.sel.clear(); [C.yaw, C.pitch] = was; markGeom(); rebuildGeometry(); fit3d(); ui.showWiring = true; drawView(); return off; }""")
    check("the arrow of a ring points along it", len(along) == 1 and along[0] < .1, along)
    ev("() => { project.zones.forEach((z, i) => { z.layers = window.kept[i]; }); }"); frame()

    # ---- 8. the Output run, from Highlight
    ev("(() => { const c = project.controllers[0]; c.chains = [[], [], [], []]; markPatch(); commit(); suggestRunsOn(c); })()"); frame()
    ev("setHighlight(true, 'run')"); pg.wait_for_timeout(300)
    lit = ev("project.controllers[0].chains.map(ch => ch.map(fxById).reduce((a, f) => { for (let i = 0; i < f._n; i++) if (f._col[3 * i] + f._col[3 * i + 1] + f._col[3 * i + 2]) a++; return a; }, 0))")
    check("Highlight → Output run: a short dot runs on each output", all(1 <= n <= 6 for n in lit), lit)
    ev("setHighlight(false)")

    # ---- 9. files
    back = ev("(() => { const p = hydrate(JSON.parse(serialize())); return { map: p.zones[0].space.map, a: p.fixtures[0].a3, b: p.fixtures[0].b3 }; })()")
    check("the file keeps the mapping and every strip's ends", back['map'] == 'flat' and back['a'] == cube[0]['a'] and back['b'] == cube[0]['b'], back)
    rep = ev("""(() => { const p = hydrate({
      fixtures: [{ type: 'line', x1: 0, y1: 0, x2: 10, y2: 0, pixels: 3, a3: [1, 2], b3: [0, 0, 0] }, { type: 'matrix', cx: 5, cy: 5, w: 10, h: 10, cols: 2, rows: 2, t3: { x: 1, y: 'b' } },
        { type: 'circle', cx: 5, cy: 5, r: 4, pixels: 8, t3: { x: 1, y: 2, z: 3, rx: 270, ry: 0, rz: 0 } }] });
      return { a: 'a3' in p.fixtures[0] || 'b3' in p.fixtures[0], t: 't3' in p.fixtures[1], c: p.fixtures[2].t3 }; })()""")
    check("a file's 3D repaired: half a strip's ends dropped, a broken placement dropped, angles taken round", not rep['a'] and not rep['t'] and rep['c']['rx'] == -90, rep)
    ev("setSpace(null)"); frame()
    check("back to No mapping: colours where drawn, the places in space kept", ev("project.fixtures.every(f => placesIn(project.zones[0], f) === f._pts && has3(f))"))
    # ---- 10. 3D models: OBJ, STL, glTF, DXF
    import struct, base64, tempfile
    tmp = tempfile.mkdtemp()
    C8 = [(x, y, z) for x in (0, 1) for y in (0, 1) for z in (0, 1)]   # a cube of 1 m
    quads = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    tris = [t for q in quads for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3]))]
    def put(name, data):
        path = os.path.join(tmp, name); open(path, 'wb' if isinstance(data, bytes) else 'w').write(data); return path
    obj = "o Cube\n" + "".join(f"v {x} {y} {z}\n" for x, y, z in C8) + "".join("f " + " ".join(str(i + 1) for i in q) + "\n" for q in quads)
    obj += "o Arc\n" + "".join(f"v {2 + __import__('math').cos(a / 10 * 3.1416)} {__import__('math').sin(a / 10 * 3.1416)} 0\n" for a in range(11)) + "l " + " ".join(str(9 + i) for i in range(11)) + "\n"
    obj += "o Points\n" + "v 3 0 0\nv 3 1 0\nv 3 0 1\np -3 -2 -1\n"
    stl = b"\0" * 80 + struct.pack("<I", len(tris)) + b"".join(struct.pack("<12fH", 0, 0, 0, *[c * 1000 for i in t for c in C8[i]], 0) for t in tris)   # in mm
    posb = b"".join(struct.pack("<3f", *v) for v in C8); idxb = b"".join(struct.pack("<H", i) for t in tris for i in t)
    gltf = json.dumps({"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}], "nodes": [{"name": "Box", "mesh": 0, "translation": [5, 0, 0]}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}], "buffers": [{"byteLength": len(posb) + len(idxb), "uri": "data:application/octet-stream;base64," + base64.b64encode(posb + idxb).decode()}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(posb)}, {"buffer": 0, "byteOffset": len(posb), "byteLength": len(idxb)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"}, {"bufferView": 1, "componentType": 5123, "count": len(tris) * 3, "type": "SCALAR"}]})
    edges = [(a, b) for a in range(8) for b in range(a + 1, 8) if sum(C8[a][q] != C8[b][q] for q in range(3)) == 1]
    dxf = "0\nSECTION\n2\nENTITIES\n" + "".join(f"0\nLINE\n8\n{'Top' if C8[a][2] and C8[b][2] else 'Rest'}\n10\n{C8[a][0] * 1000}\n20\n{C8[a][1] * 1000}\n30\n{C8[a][2] * 1000}\n11\n{C8[b][0] * 1000}\n21\n{C8[b][1] * 1000}\n31\n{C8[b][2] * 1000}\n" for a, b in edges) + "0\nENDSEC\n0\nEOF\n"
    def load(path):
        ev("olm.loadProject(JSON.parse(JSON.stringify(blankProject('M'), replacer)))"); frame()
        pg.set_input_files('#file3d', path); pg.wait_for_selector('.m3imp', timeout=5000); frame()
    load(put('cube.obj', obj))
    parts = pg.locator('.m3part .m3name').all_inner_texts()
    check("OBJ: its objects as parts, a cube's faces as its 12 edges, a line as one strip, points as dots", len(parts) == 3 and '12 strips · 720 px' in parts[0] and '1 strip' in parts[1] and '3 dots' in parts[2] and 'Strip' not in pg.locator('.m3part').nth(2).inner_text(), parts)
    check("its size in the file's units (OBJ in metres, Y up)", '3 × 1 × 1 m' in pg.locator('.m3imp .mb p').first.inner_text(), pg.locator('.m3imp .mb p').first.inner_text())
    check("60 pixels a metre: 12 strips of 60, the arc about 188, 3 dots", '911 pixels' in pg.inner_text('.m3imp .note') or '912 pixels' in pg.inner_text('.m3imp .note'), pg.inner_text('.m3imp .note'))
    pg.click('#m3ok'); frame()
    got = ev("project.fixtures.map(f => f.type + (f.a3 ? 'a' : '') + (f.p3 ? 'p' : '') + (f.t3 ? 't' : '') + ':' + pixelCount(f))")
    check("imported: 12 strips by their ends, the arc a strip through its points, 3 dots in space", got.count('linea:60') == 12 and any(g.startswith('pathp:') for g in got) and got.count('dott:1') == 3, got)
    check("each part a group, the 3D view showing them, one step of undo", ev("project.groups.map(g => g.name).join()") == 'Cube,Arc,Points' or ev("project.groups.length") >= 2 and ev("in3d()"), ev("project.groups.map(g => g.name)"))
    check("the cube's edges meet at its corners in space, 3 at each", ev("(() => { const m = new Map(); for (const f of project.fixtures.filter(f => f.a3)) for (const p of [f.a3, f.b3]) { const k = p.join(); m.set(k, (m.get(k) || 0) + 1); } return [...m.values()].join(); })()") == '3,3,3,3,3,3,3,3')
    sk = ev("""(() => { const W = project.settings.compW, H = project.settings.compH, E = project.fixtures.filter(f => f.type === 'line'), near = (a, b) => Math.abs(a - b) < 0.01;
      return [E.every(f => near(f.x2 - f.x1, f.b3[0] - f.a3[0] - (f.b3[2] - f.a3[2]) * 0.365) && near(f.y2 - f.y1, f.a3[1] - f.b3[1] + (f.b3[2] - f.a3[2]) * 0.21)), new Set(E.map(f => [f.x1, f.y1, f.x2, f.y2].map(v => v.toFixed(1)).join())).size,
        project.fixtures.every(f => f._pts.every((v, i) => v > (i % 2 ? H : W) * 0.099 && v < (i % 2 ? H : W) * 0.901))]; })()""")
    check("drawn on the canvas as the ready-made shapes are: from the front, what is further back up and to the right, as large as in space, the cube's 12 edges apart", sk == [True, 12, True], sk)
    ev("undo()"); frame()
    check("undo takes the import back", ev("project.fixtures.length") == 0)
    load(put('cube.stl', stl))
    check("STL (binary): 12 triangles, only the 12 edges where they fold", '12 strips' in pg.locator('.m3part .m3name').first.inner_text() and ev("$$('.m3imp .seg button.on')[0].textContent") == 'Z')
    pg.fill('.m3part input', '10'); frame()
    check("10 per metre in mm: a strip of 1000 mm takes 10", '120 pixels' in pg.inner_text('.m3imp .note'), pg.inner_text('.m3imp .note'))
    pg.click('#m3ok'); frame()
    check("its strips 10 pixels each", ev("project.fixtures.length === 12 && project.fixtures.every(f => pixelCount(f) === 10)"))
    load(put('box.gltf', gltf))
    check("glTF with its data inside: the mesh named by its node, 12 strips", 'Box' in pg.locator('.m3part .m3name').first.inner_text() and '12 strips' in pg.locator('.m3part .m3name').first.inner_text())
    pg.locator('.m3part .seg button', has_text='Dots').first.click(); frame()
    pg.click('#m3ok'); frame()
    check("as dots: one at each of its 8 corners", ev("project.fixtures.length === 8 && project.fixtures.every(f => f.type === 'dot' && f.t3)"))
    load(put('cube.dxf', dxf))
    names = pg.locator('.m3part .m3name b').all_inner_texts()
    check("DXF: a part per layer, its lines", sorted(names) == ['Rest', 'Top'], names)
    pg.locator('.m3part').filter(has_text='Rest').locator('.seg button', has_text='Skip').click(); pg.locator('.m3part').filter(has_text='Top').locator('.seg button', has_text='each').click()
    pg.locator('.m3part').filter(has_text='Top').locator('input').fill('24'); frame()
    pg.click('#m3ok'); frame()
    check("a part skipped, the other 24 pixels each: the top square's 4 strips", ev("project.fixtures.length === 4 && project.fixtures.every(f => pixelCount(f) === 24)"))
    pg.set_input_files('#file3d', put('bad.stl', b'not a model')); frame(); frame()
    check("a file that is no model said so, nothing made", pg.locator('.m3imp').count() == 0 and ev("project.fixtures.length") == 4)
    # ---- 10. the floor: under the rig when the 3D opens, and there it stays, whatever is moved
    fl = lambda: ev("() => { drawView(); return ['y', 'step', 'x0', 'x1', 'z0', 'z1'].map(k => +floor3[k].toFixed(3)); }"); lows = lambda js='project.fixtures': ev("+bounds3(%s).lo[1].toFixed(3)" % js)
    ev("() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Floor'), replacer))); set3dView(false); set3dView(true); }"); frame(); empty = fl()
    ev("() => addShape('tubes', {})"); frame(); a = fl(); check("the first of a rig: the floor is under it", empty[0] == -200 and a[0] == lows() == -150, [empty, a])
    ev("() => { const f = project.fixtures[0]; ui.sel = new Set([f.id]); onSelection(); VIEW('angle'); }"); frame()
    x, y = ev("() => { const s = shown3.list.find(s => s.f === project.fixtures[0]), r = cv.getBoundingClientRect(), k = 2 * (s.n - 4); return [r.left + s.sp[k], r.top + s.sp[k + 1]]; }")
    pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x - 30, y + 90, steps=5); frame(); held = fl(); pg.mouse.up(); frame()
    check("one of them dragged below it: the floor doesn't move, nor once let go", held == a == fl() and lows() < a[0] - 20, [a, held, fl(), lows()])
    pg.keyboard.press('ArrowDown'); pg.keyboard.press('ArrowDown'); pg.wait_for_timeout(450); ev("undo()"); frame(); check("nor with the keys, nor undone", fl() == a, fl())
    ev("() => { move3Sel([900, 0, 0]); commit(); }"); frame(); b = fl()
    check("one taken past its edge: more of it there, in the same steps, as high as it was", b[:3] == a[:3] and b[3] > a[3] and (b[3] - a[3]) % a[1] == 0 and b[3] >= ev("bounds3(project.fixtures).hi[0]") and b[4:] == a[4:], [a, b])
    ev("() => { undo(); ui.sel = new Set(project.fixtures.map(f => f.id)); onSelection(); move3Sel([0, 200, 0]); commit(); }"); frame(); check("all of them lifted: they hang over it", fl() == b and lows() > b[0] + 20, [fl(), lows()])
    ev("() => addShape('pyramid', {})"); frame(); check("what is added next stands on it", lows("selected()") == b[0] and fl()[0] == b[0], [lows("selected()"), fl()])
    ev("() => duplicateSel()"); frame(); check("a copy, beside it and as high", lows("selected()") == b[0] and fl()[0] == b[0], lows("selected()"))
    ev("() => { set3dView(false); set3dView(true); }"); frame(); check("the 3D opened again: under the rig as it is by then", fl()[0] == lows(), [fl(), lows()])
    ev("() => { olm.loadProject(demoProject()); set3dView(false); set3dView('both'); }"); frame(); a = fl(); H = ev("project.settings.compH")
    ev("() => { const f = project.fixtures.find(f => f.type === 'line'); moveFixture(f, snapshotGeom(f), 0, 300); markGeom(); commit(); }"); frame()
    check("a rig drawn on the canvas: the floor is its bottom edge, whatever is moved on it", a[0] == -H / 2 and fl() == a, [a, H, fl()]); ev("set3dView(false)")
    check("no page errors", not errs, errs[:5])
    br.close()
finally:
    bridge.terminate()
print("FAILED: " + (", ".join(fails) if fails else "none"))
