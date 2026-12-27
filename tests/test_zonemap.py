# A mapping per zone (3D): what a zone plays reaches only the fixtures drawn in it, whatever its mapping. Two zones side by side
# and one under the other, red and blue: every mapping, no fixture taking the other's colour; each zone with its own, a new zone
# as the one it was added from; the picture around the zone's own fixtures (a strip's end over the edge doesn't count); zones laid
# over zones LED by LED exactly as over the canvas (levels, see-through, solid, the X-Fader's modes, zones off); zones moved and
# their order; the chase, Fixture Colors, the pads and a zone's fixtures; Mapping only in the 3D view, for the zone picked, its
# picture; the stage saying it; undo, files (one mapping for the whole project before) and their repair; devices' roles.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8331
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:320] if detail != "" else ""), flush=True); ok or fails.append(name)
bridge = start_bridge(PORT)
# ten rings drawn along the lower part (Zone 1), in space one behind the other; a wall of posts drawn above them (Zone 2)
RIG = """over => { const p = blankProject('Zones'), solid = c => { const L = newLayer('b-solid'); L.params['b-solid'] = { color: c }; return L; };
  p.zones = [newZone({ id: 'z2', name: 'Zone 2', w: 1000, h: over ? 640 : 460, layers: [solid([0, 0, 1, 1])] }), newZone({ id: 'z1', name: 'Zone 1', y: 460, w: 1000, h: 180, layers: [solid([1, 0, 0, 1])] })];
  for (let i = 0; i < 10; i++) p.fixtures.push(newFixture('circle', { id: 'R' + i, name: 'Ring ' + (i + 1), cx: 60 + 95 * i, cy: 550, r: 40, pixels: 30, t3: { x: 0, y: 0, z: 60 * i, rx: 0, ry: 0, rz: 0 } }));
  for (let i = 0; i < 12; i++) p.fixtures.push(newFixture('line', { id: 'P' + i, name: 'Post ' + (i + 1), x1: 200 + 40 * i, y1: 100, x2: 200 + 40 * i, y2: 400, pixels: 20, a3: [300 + 30 * i, 150, 0], b3: [300 + 30 * i, -150, 0] }));
  olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); ui.seen3 = true; ui.zone = 'z1'; set3dView(false); }"""
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 950})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected")
    ev = pg.evaluate; wait = lambda ms=200: pg.wait_for_timeout(ms)
    # a frame drawn now, its colours read at once (the output's own clock goes on)
    ev("() => { window.now = () => { freshLayout(); mapVersion++; geomVersion++; sizeContent(); renderContent(); }; window.who = ids => { const n = {}; for (const id of ids) { const c = fxById(id)._col; for (let i = 0; i < c.length; i += 3) { const k = c[i] > 200 && c[i + 2] < 60 ? 'red' : c[i + 2] > 200 && c[i] < 60 ? 'blue' : c[i] + c[i + 1] + c[i + 2] < 12 ? 'dark' : 'other'; n[k] = (n[k] || 0) + 1; } } return n; }; }")
    rings, posts = [f'R{i}' for i in range(10)], [f'P{i}' for i in range(12)]
    play = lambda: ev("([a, b]) => { now(); return [who(a), who(b)]; }", [rings, posts])

    # ---- 1. each zone keeps to its own fixtures
    for over, how in ((False, 'side by side'), (True, 'one going on under the other')):
        ev(RIG, over); wait(); got = {}
        for m in ('layout', 'flat', 'view', 'cylinder', 'sphere'):
            ev("m => { for (const z of project.zones) setSpace({ map: m === 'view' ? 'flat' : m, axis: m === 'view' ? m : spaceMapOf(m).axis || 'z', scale: 1 }, true, z); }", m); got[m] = play()
        check(f"two zones {how}: the rings drawn in Zone 1 play Zone 1, the posts in Zone 2 play Zone 2, whatever the mapping", all(g == [{'red': 300}, {'blue': 240}] for g in got.values()), got)
    ev(RIG, True)
    ev("() => { setSpace({ map: 'cylinder', axis: 'z' }, true, zoneById('z1')); setSpace({ map: 'flat', axis: 'view' }, true, zoneById('z2')); }")
    check("each zone its own mapping: Cylinder for the rings, Flat from the view for the posts", play() == [{'red': 300}, {'blue': 240}] and ev("project.zones.map(z => spaceOf(z).map)") == ['flat', 'cylinder'], ev("project.zones.map(z => spaceOf(z).map)"))
    ev("() => { delete zoneById('z1').space; }"); check("a zone without one plays as drawn, beside one that has", play() == [{'red': 300}, {'blue': 240}] and ev("fxById('R3') && placesIn(zoneById('z1'), fxById('R3')) === fxById('R3')._pts"))
    ev("ui.zone = 'z2'"); n = ev("() => { const z = addZone({ x: 0, y: 0, w: 300, h: 300 }); const s = spaceOf(z).map; z.space.scale = 3; return [s, spaceOf(zoneById('z2')).scale]; }"); check("a new zone starts with the mapping of the zone it was added from, its own from then on", n == ['flat', 1], n)

    # ---- 2. the picture fits around the zone's own fixtures
    ev(RIG, False); ev("() => { setSpace({ map: 'flat', axis: 'z' }, true, zoneById('z2')); now(); }")
    box = "z => { const q = zoneById(z); let a = [1e9, 1e9, -1e9, -1e9]; for (const f of project.fixtures) eachIn(q, f, (x, y) => { a = [Math.min(a[0], x), Math.min(a[1], y), Math.max(a[2], x), Math.max(a[3], y)]; }); return a.map(Math.round); }"
    b = ev(box, 'z2'); check("Flat from the front: the posts, 330 × 300 in space, as large as fits in Zone 2, in the middle", b[1] == 1 and b[3] == 459 and abs((b[0] + b[2]) / 2 - 500) <= 1 and abs((b[2] - b[0]) / 458 - 1.1) < .02, b)
    ev("() => { const f = fxById('P0'); f.y2 = 470; setSpace({ map: 'cylinder', axis: 'z' }, true, zoneById('z1')); markGeom(); now(); }")
    b2, stray = ev(box, 'z1'), ev("() => { const P = placesIn(zoneById('z1'), fxById('P0')); let n = 0, off = 0; for (let i = 0; i < P.length; i += 2) if (P[i] > -Infinity) { n++; if (P[i + 1] < 460 || P[i + 1] > 640) off++; } return [n, off]; }")
    u = ev("() => { const z = zoneById('z1'), U = []; eachIn(z, fxById('R4'), x => U.push(x)); return [Math.min(...U), Math.max(...U)]; }")
    check("a post's end over the edge plays Zone 1 there, and the rings keep the picture all round them", stray == [1, 0] and u[0] < 60 and u[1] > 940 and play()[1] == {'blue': 239, 'red': 1}, [stray, u, b2])
    ev(RIG, False); ev("() => { setSpace({ map: 'flat', axis: 'view' }, true, zoneById('z2')); const f = fxById('P11'); f.x1 = f.x2 = 1200; markGeom(); now(); }")
    check("a fixture drawn off the canvas, as copies in space may be, still plays (the zone nearest)", ev("who(['P11'])") == {'blue': 20}, ev("who(['P11'])"))
    ev("() => { setSpace({ scale: 0.5 }, true, zoneById('z2')); now(); }"); g = ev("who(['P0', 'P1', 'P11', 'P10'])"); check("Scale 0.5: the picture half as large as the posts, dark past its edges", g.get('dark', 0) > 20 and set(g) == {'dark', 'blue'}, g)

    # ---- 3. zones over zones, LED by LED, exactly as over the canvas
    ev("""() => { const p = blankProject('Over'), lay = (src, params, o = {}) => { const L = newLayer(src); L.params[src] = params; return Object.assign(L, o); };
      p.zones = [newZone({ id: 'a', name: 'A', w: 1000, h: 640, layers: [lay('b-gradient', {})] }), newZone({ id: 'b', name: 'B', x: 200, y: 100, w: 500, h: 400, layers: [lay('b-solid', { color: [1, 0.2, 0, 0.6] })] }),
        newZone({ id: 'c', name: 'C', x: 600, y: 50, w: 350, h: 500, through: false, opacity: 0.7, layers: [lay('b-checker', {})] }), newZone({ id: 'd', name: 'D', x: 0, y: 0, w: 30, h: 30, layers: [] })];
      for (let r = 0; r < 12; r++) p.fixtures.push(newFixture('line', { id: 'L' + r, x1: 5, y1: 20 + 52 * r, x2: 995, y2: 40 + 50 * r, pixels: 120 }));
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); for (const z of project.zones) for (const L of z.layers) if ('speed' in (L.params[L.src] || {})) L.params[L.src].speed = 0; }"""); wait(600)
    # the same moment both ways: read off the canvas, then zone by zone (D, which no fixture is drawn in, mapped from space)
    both = """setup => { eval(setup); const all = () => project.fixtures.flatMap(f => Array.from(f._col)), t = clockT; samplePick.gpu = true; samplePick.at = 1e15;
      delete zoneById('d').space; now(); clockT = t; now(); const A = all(); zoneById('d').space = Object.assign(fixSpace(), { map: 'flat' }); const n = byZone; clockT = t; now(); clockT = t; now(); const B = all(); delete zoneById('d').space;
      let off = 0, lit = 0; A.forEach((v, i) => { off = Math.max(off, Math.abs(v - B[i])); if (v > 20) lit++; }); return [off, lit, new Set(A).size, byZone - n]; }"""
    ev("() => { window.byZone = 0; const f = mixer.ledsRead; mixer.ledsRead = () => { byZone++; return f(); }; }")
    r = ev(both, ""); check("three zones over each other, see-through at 60%, solid at 70%: each LED the same as read off the canvas", r[0] <= 1 and r[1] > 1000 and r[2] > 40 and r[3] == 2, r)
    for name, setup in (("a zone off", "zoneById('b').opacity = 0"), ("a zone at 30%", "zoneById('b').opacity = 0.3"), ("the solid one at full", "zoneById('c').opacity = 1"), ("the order changed", "project.zones.splice(1, 0, project.zones.splice(2, 1)[0])"),
                        ("the X-Fader between B and C, in the middle", "zoneById('b').opacity = 1; project.xfade = { on: true, a: 'b', b: 'c', x: 0.5, mode: 'mix', own: true }"), ("…at a quarter, dipping through black", "project.xfade.x = 0.25; project.xfade.mode = 'dip'"),
                        ("…all A", "project.xfade.x = 0; project.xfade.mode = 'mix'"), ("…with A over B", "project.xfade.a = 'c'; project.xfade.b = 'b'; project.xfade.x = 0.4"), ("the X-Fader between A and B", "project.xfade.a = 'a'; project.xfade.b = 'b'; project.xfade.x = 0.6")):
        r = ev(both, setup); check(f"{name}: the same", r[0] <= 1 and r[1] > 300 and r[3] == 2, r)
    ev("() => { project.xfade.on = false; zoneById('a').space = Object.assign(fixSpace(), { map: 'flat', axis: 'z' }); zoneById('b').space = Object.assign(fixSpace(), { map: 'cylinder', axis: 'y' }); }")
    k = ev("() => { now(); const a = placesIn(zoneById('a'), fxById('L4')), b = placesIn(zoneById('b'), fxById('L4')); return [Array.from(a).every(v => v > -Infinity), b.filter(v => v !== v).length > 0, a[120] !== b[120]]; }"); check("an LED in two zones takes each one's picture where that zone's mapping puts it", k == [True, True, True], k)

    # ---- 4. a zone moved or its order changed: followed at once, without the layout worked out again
    ev(RIG, False); ev("() => { for (const z of project.zones) setSpace({ map: 'flat', axis: 'view' }, true, z); now(); }"); wait(300)
    g0 = ev("() => { window.g0 = [geomVersion, mapVersion]; const z = zoneById('z1'); z.y = 300; z.h = 340; return g0; }"); wait(500)
    g = ev("([a, b]) => [geomVersion === g0[0], mapVersion > g0[1], who(a), who(b)]", [rings, posts]); check("a zone dragged over the posts' feet: those LEDs change to it", g[0] and g[1] and g[2] == {'red': 300} and g[3].get('red', 0) == 84, g)
    ev("() => { project.zones.reverse(); }"); wait(400); g = ev("([a, b]) => [who(a), who(b)]", [rings, posts]); check("moved under the other: the posts back to theirs", g == [{'red': 300}, {'blue': 240}], g)

    # ---- 5. what else uses a zone's fixtures
    ev(RIG, True); ev("() => { for (const z of project.zones) setSpace({ map: 'flat', axis: 'view' }, true, z); now(); }")
    f = ev("() => [fixturesInZone(zoneById('z1')).list.length, fixturesInZone(zoneById('z1')).px, fixturesInZone(zoneById('z2')).list.length, chaseSteps(Object.assign({}, CHASE_DEFAULT, { by: 'fixtures' }), zoneById('z1')).length]"); check("a zone's fixtures are the ones drawn in it, for its Inspector and the chase", f == [10, 300, 22, 10], f)
    ev("() => { const L = newLayer('b-fxcolors'); L.params['b-fxcolors'] = { by: 'fixtures', colors: { R0: [1, 0, 0, 1], R9: [0, 0, 1, 1] }, background: [0, 0, 0, 1] }; const z = zoneById('z1'); z.layers = [L]; setSpace({ map: 'flat', axis: 'x' }, true, z); now(); }")
    g = ev("() => [who(['R0']), who(['R9']), who(['R4'])]"); check("Fixture Colors on a mapped zone: each ring its own colour (seen from the side, one behind the other)", g == [{'red': 30}, {'blue': 30}, {'dark': 30}], g)
    t = ev("() => { const m = touchMap(zoneById('z1')); return [m.length, Math.min(...m), Math.max(...m)]; }"); check("the pads show where the zone's own LEDs take their colours", t[0] == 600 and 0 <= t[1] and t[2] <= 1, t)
    r = ev("() => { ui.sel = new Set(['R0', 'R1']); return fixtureRect(selected(), 0); }"); check("a zone around the selection goes round where they are drawn", abs(r['x'] - 20) <= 1 and abs(r['w'] - 175) <= 2 and abs(r['y'] - 510) <= 1, r)

    # ---- 6. on screen: with the 3D only, for the zone picked
    ev(RIG, True); ev("() => { setSpace({ map: 'flat', axis: 'view' }, false, zoneById('z2')); ui.rightTab = 'content'; ui.zone = 'z2'; renderRight(); }"); wait(300)
    check("in 2D the Content tab has no Mapping, though the zone has one", pg.locator('#mapping').count() == 0 and pg.locator('.mapprev').count() == 0)
    ev("() => { $$('.toast').forEach(t => t.click()); ui.sel = new Set(['P3']); nudge(5, 0); }"); wait(200); t = ev("$$('.toast').map(t => t.textContent).join()"); check("moved by hand there, it says where to: 3D on, above the stage", 'Flat mapping puts it' in t and 'Turn 3D on, above the stage' in t and 'No mapping' in t, t); ev("ui.sel.clear(); onSelection(); ui.rightTab = 'content'; renderRight()")
    ev("() => { ui.showZones = true; window.said = []; const f = ctx.fillText.bind(ctx); ctx.fillText = (t, ...a) => { said.push(t); return f(t, ...a); }; drawView(); }"); s = ev("said"); check("the stage says it beside the zone's name", any('Flat' in x for x in s) and 'Zone 2' in s, s[:12])
    pg.click('#views [data-view="3d"]'); wait(400)
    look = "() => { const c = $('.mapprev canvas'), x = c.getContext('2d'), d = x.getImageData(0, 0, c.width, c.height).data, m = mapPrev.plan.half * devicePixelRatio; const n = { left: [0, 0], right: [0, 0] }; for (let i = 0; i < d.length; i += 4) { const k = (i / 4 % c.width) < m ? 'left' : 'right'; if (d[i] > 60 && d[i + 2] < 40) n[k][0]++; if (d[i + 2] > 60 && d[i] < 40) n[k][1]++; } return n; }"
    n = ev(look); head = lambda: pg.locator('.sec:has(#mapping) h3').inner_text().lower(); cap = head()
    check("in the 3D view: Mapping, the zone's; its picture and the rig with only its fixtures lit", ev("$('#mapping').value") == 'flat' and 'zone 2' in cap and n['left'][1] > 500 and n['left'][0] == 0 and n['right'][1] > 100 and n['right'][0] == 0, [cap, n])
    ev("selectZone(zoneById('z1'))"); wait(400); n = ev(look); check("another zone picked: its own mapping (none) and picture", ev("$('#mapping').value") == 'layout' and 'zone 1' in head() and n['left'][0] > 300 and n['left'][1] == 0 and n['right'][0] > 60 and n['right'][1] == 0, n)
    pg.select_option('#mapping', 'cylinder'); wait(300); z = ev("project.zones.map(z => spaceOf(z).map)"); check("chosen there, only that zone's changes", z == ['flat', 'cylinder'] and pg.locator('#rightBody .row .lbl', has_text='Seam').count() == 1, [z, pg.locator('#rightBody .row .lbl').all_inner_texts()[:8]])
    ev("undo()"); wait(200); z = ev("project.zones.map(z => spaceOf(z).map)"); check("one step of undo", z == ['flat', 'layout'], z)
    ev("selectZone(zoneById('z2'))"); wait(200)
    ev("() => { const r = [...$$('#rightBody .row')].find(r => /Scale/.test(r.textContent)).querySelector('input[type=range]'); r.value = 2; r.dispatchEvent(new Event('input', { bubbles: true })); r.dispatchEvent(new Event('change', { bubbles: true })); }"); wait(200)
    check("its Scale dragged is that zone's", ev("[spaceOf(zoneById('z2')).scale, spaceOf(zoneById('z1')).scale]") == [2, 1])
    pg.click('#views [data-view="2d"]'); wait(300); ev("selectZone(zoneById('z1'))"); wait(200); check("back in 2D it is out of the way, and the lights stay as mapped", pg.locator('#mapping').count() == 0 and play() == [{'red': 300}, {'blue': 240}] and ev("mapped()"))

    # ---- 7. files
    b = ev("() => { const p = hydrate(JSON.parse(serialize())); return [p.zones.map(z => (z.space || {}).map || ''), p.zones[0].space.scale, 'space' in p]; }"); check("a file keeps each zone's mapping, and nothing for one without", b == [['flat', ''], 2, False], b)
    b = ev("() => { const p = JSON.parse(serialize()); for (const z of p.zones) delete z.space; p.space = { map: 'sphere', axis: 'x', turn: 40, scale: 1.5 }; const q = hydrate(p); return [q.zones.map(z => [z.space.map, z.space.axis, z.space.turn, z.space.scale]), 'space' in q, q.zones[0].space !== q.zones[1].space]; }")
    check("a file with one mapping for the whole project: every zone's", b == [[['sphere', 'x', 40, 1.5]] * 2, False, True], b)
    b = ev("() => { const p = blankProject('x'); p.zones = [Object.assign(newZone(), { space: { map: 'warp', turn: 9 } }), Object.assign(newZone(), { space: { map: 'flat', axis: 'w', turn: 9999, scale: -1, cam: { yaw: 'a', pitch: 300 } } }), Object.assign(newZone(), { space: 'x' })]; return hydrate(p).zones.map(z => z.space || null); }")
    check("repaired: an unknown mapping dropped, the rest kept in range", b[0] is None and b[2] is None and b[1]['map'] == 'flat' and b[1]['axis'] == 'z' and b[1]['turn'] == 360 and b[1]['scale'] == 0.05 and b[1]['cam'] == {'yaw': -30, 'pitch': 90}, b)
    b = ev("() => { const p = blankProject('x'); p.zones = [{ map: 'frontal', cam: { yaw: 40, pitch: 10 } }, { map: 'cubic' }, { map: 'cylinder', axis: 'view' }].map(space => Object.assign(newZone(), { space })); return hydrate(p).zones.map(z => z.space ? [z.space.map, z.space.axis, z.space.cam.yaw] : null); }")
    check("the first files with 3D: Frontal is Flat from that point of view, Cubic no mapping; only Flat has one", b == [['flat', 'view', 40], None, ['cylinder', 'z', -30]], b)
    b = ev("() => { const d = JSON.parse(serialize()); for (const z of d.zones) z.space = { map: 'sphere' }; const q = JSON.parse(contentOf(JSON.stringify(d))); return q.zones.map(z => (z.space || {}).map || ''); }"); check("an operator's copy doesn't change the mapping", b == ['flat', ''], b)
    d = ev("() => { duplicateZone(zoneById('z2')); const c = project.zones.find(z => z.name !== 'Zone 1' && z.name !== 'Zone 2'); c.space.scale = 1; return [c.space.map, zoneById('z2').space.scale]; }"); check("a zone duplicated keeps its mapping, its own", d == ['flat', 2], d)
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
