# Scenes keep their zone's mapping (3D), and the fixtures travel from one scene's to the next. Played by a clock held by hand,
# with a picture that says where it is taken (red across it, green up it), so each LED's light tells its place: a scene stored
# with the mapping its zone has, another mapping chosen saved only when asked (the tile's edited button, + Store), Flat's own point of
# view the zone's; recalled over a fade every LED goes from where it was to where that scene puts it, gently, in the 2D and in its
# light alike, or at once with a cut, in the 2D too, on from where it is when another comes meanwhile; a playlist, a cue, the timeline, Flash,
# a Remote operator; what must not move (the drawing, the places in space, another zone, content by fixture); undo and redo,
# also under a cue; files, those from before and their repair.
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, FAKE_MIDI, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8343
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:500] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)
CLOCK = "(() => { const real = performance.now.bind(performance); let at = null; performance.now = () => (at == null ? real() : at); window.clk = { hold() { if (at == null) at = real(); }, go(ms) { at += ms; }, free() { at = null; } }; })();"
S = r"""() => { window.S = {
  // eight posts round a column and two rings about it, drawn in rows by hand; a zone of its own beside with one strip
  rig(scenes = true) {
    const p = blankProject('Scenes'), lay = (src, params, o) => Object.assign(newLayer(src), { params: { [src]: params } }, o);
    const where = () => [lay('b-gradient', { colorA: [0, 0, 0, 1], colorB: [1, 0, 0, 1], angle: 0, speed: 0, mirror: true }), lay('b-gradient', { colorA: [0, 0, 0, 1], colorB: [0, 1, 0, 1], angle: 90, speed: 0, mirror: true }, { blend: 'add' })];
    for (let i = 0; i < 8; i++) { const a = i * Math.PI / 4 + .2, x = r3(300 * Math.sin(a)), z = r3(300 * Math.cos(a)); p.fixtures.push(newFixture('line', { id: 'P' + i, name: 'Post ' + (i + 1), x1: 60 + 60 * i, y1: 60, x2: 60 + 60 * i, y2: 260, pixels: 20, a3: [x, 200, z], b3: [x, -200, z] })); }
    for (let i = 0; i < 2; i++) p.fixtures.push(newFixture('circle', { id: 'R' + i, name: 'Ring ' + (i + 1), cx: 160 + 220 * i, cy: 460, r: 80, pixels: 30, t3: { x: 0, y: 100 - 200 * i, z: 0, rx: 90, ry: 0, rz: 0 } }));
    p.fixtures.push(newFixture('line', { id: 'W', name: 'Wall', x1: 850, y1: 100, x2: 850, y2: 500, pixels: 20, a3: [500, 200, 0], b3: [500, -200, 0] }));
    p.zones = [newZone({ id: 'z', name: 'Zone 1', w: 760, h: 640, layers: where() }), newZone({ id: 'w', name: 'Wall', x: 760, w: 240, h: 640, layers: where() })];
    if (scenes) {
      const z = p.zones[0], sc = (id, name, fade, space, layers = where()) => ({ id, name, fade, layers, space });
      z.scenes = [sc('n', 'Drawn', 2, null), sc('f', 'Front', 2, { map: 'flat', axis: 'z' }), sc('c', 'Column', 2, { map: 'cylinder' }), sc('v', 'Half', .5, { map: 'flat', axis: 'view' }), sc('s', 'Ball', 0, { map: 'sphere' })];
      z.scene = 'n'; z.view = { yaw: 40, pitch: 25 };
    }
    p.controllers = [newController({ id: 'k', mode: 'universes', outputs: 1, upo: 4 })]; p.controllers[0].chains[0] = p.fixtures.map(f => f.id);
    lastTickTook = 0; olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); ui.seen3 = true; ui.zone = 'z'; ui.outputMode = 'content'; ui.blackout = false; samplePick.gpu = true; samplePick.at = 1e15; S.tick(0);
  },
  tick(ms = 50) { clk.go(ms); tick(); tick(); },   // (the colours come a frame later: the same moment twice)
  run(s) { for (let i = Math.round(s * 20); i > 0; i--) S.tick(); },
  go: (id, cut) => goScene(zoneById('z'), S.sc(id), cut), sc: id => zoneById('z').scenes.find(s => s.id === id),
  at: () => project.fixtures.map(f => Array.from(f._at, v => Math.round(v * 100) / 100)),
  // where a scene's mapping puts every LED, nothing on its way
  of(id) { const z = zoneById('z'), was = z.space, go = z._go; z._go = null; setSpaceOf(z, id && S.sc(id).space); mapZones(); const A = S.at(); setSpaceOf(z, was); z._go = go; mapZones(); return A; },
  far: (A, B) => Math.max(...A.map((P, i) => Math.max(...P.map((v, k) => Math.abs(v - B[i][k]))))),
  // how far every LED is from a place on its way, e of it done
  off: (A, B, e) => S.far(S.at(), A.map((P, i) => P.map((v, k) => v + (B[i][k] - v) * e))),
  // how far an LED's light is from the picture's where it takes it, at most
  light() {
    let most = 0; const mir = x => 1 - Math.abs(((x * .5) % 1 + 1) % 1 * 2 - 1);
    for (const z of project.zones) for (const f of project.fixtures) eachIn(z, f, (x, y, i) => { const X = (Math.floor(x - z.x) + .5) / z.w, Y = (Math.floor(y - z.y) + .5) / z.h, c = f._col; most = Math.max(most, Math.abs(c[3 * i] - 255 * mir((X - .5) * z.w / z.h + .5)), Math.abs(c[3 * i + 1] - 255 * mir(1 - Y))); });
    return Math.round(most * 10) / 10;
  },
  dmx: () => universes.flatMap(U => Array.from(U.data)),
}; }"""
EASE = lambda t: t * t * (3 - 2 * t)
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); ctx = br.new_context(viewport={"width": 1440, "height": 900}); ctx.add_init_script(CLOCK); ctx.add_init_script(FAKE_MIDI); pg = ctx.new_page(); pg.set_default_timeout(6000)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate; wait = lambda ms=150: pg.wait_for_timeout(ms)
    ev(S); ev("() => { clk.hold(); ticker.terminate(); ticker = { postMessage() {} }; }")   # (the frames are the test's own)
    maps = lambda: ev("zoneById('z').scenes.map(s => ('space' in s ? (s.space || { map: 'none' }).map : '-'))"); now = lambda: ev("spaceOf(zoneById('z')).map"); tile = lambda name: pg.locator('.scene[data-zone=z]', has_text=name)
    toasts = lambda: ev("$$('.toast').map(t => t.textContent).join(' | ')")

    # ---- 1. stored with the mapping the zone has; another one chosen is saved only when asked
    ev("S.rig(false)"); ev("() => { ui.dockTab = 'scenes'; ui.rightTab = 'content'; showRight(true); renderDock(); renderRight(); }"); wait()
    store = lambda: (pg.locator('.zhead', has_text='Zone 1').locator('.zstore').click(), wait())
    store(); check("a project that never had a mapping: a scene stored says nothing of one", maps() == ['-'] and 'space' not in ev("JSON.stringify(JSON.parse(serialize()).zones)"), maps())
    ev("set3dView('both')"); wait(); pg.select_option('#mapping', 'cylinder'); wait(); had = maps()
    check("Cylinder chosen while Scene 1 plays: the scene stays as it was, and shows edited", had == ['none'] and now() == 'cylinder' and tile('Scene 1').locator('.edited').count() == 1, [had, now()])
    store(); check("stored as another one: Scene 2 with Cylinder, Scene 1 still with none", maps() == ['none', 'cylinder'] and pg.locator('.scene .edited').count() == 0, maps())
    pg.select_option('#mapping', 'flat'); wait(); pg.locator('#rightBody .row', has_text='From').locator('button', has_text='Side').click(); wait()
    check("Flat from the side chosen: Scene 2 keeps Cylinder until it is saved there", maps() == ['none', 'cylinder'] and ev("spaceOf(zoneById('z')).axis") == 'x' and tile('Scene 2').locator('.edited').count() == 1, maps())
    save = lambda: (tile('Scene 2').locator('.edited').click(), wait(), pg.keyboard.press('Enter'), wait())
    tip = tile('Scene 2').locator('.edited').get_attribute('title'); save(); check("its edited button saves it there", maps() == ['none', 'flat'] and pg.locator('.scene .edited').count() == 0 and 'another mapping' in tip and 'Scene 2 updated' in toasts(), [maps(), tip, toasts()])
    ev("undo()"); wait(); a = [maps(), now()]; ev("undo()"); ev("undo()"); wait(); b = [maps(), now()]; ev("redo()"); ev("redo()"); ev("redo()"); wait()
    check("each a step of undo, there and back", a == [['none', 'cylinder'], 'flat'] and b == [['none', 'cylinder'], 'cylinder'] and [maps(), now()] == [['none', 'flat'], 'flat'], [a, b, maps(), now()])
    ev("() => { setSpace({ map: 'sphere' }); zoneById('z').layers[0].opacity = .5; commit(); }"); wait(); a = ev("zoneById('z').scenes[1].layers[0].opacity")
    tile('Scene 2').locator('.edited').click(); wait(); box = pg.inner_text('.modal, .pmodal'); pg.keyboard.press('Enter'); wait(); b = ev("[zoneById('z').scenes[1].layers[0].opacity, zoneById('z').scenes[1].space.map]")
    check("edited, nothing goes in by itself; its button saves the layers and the mapping", a == 1 and b == [.5, 'sphere'] and 'its layers, their values and its mapping' in box, [a, b, box])
    pg.select_option('#mapping', 'layout'); wait(); pg.locator('.scene[data-zone=z]').nth(1).click(button='right'); pg.locator('.menu button', has_text='Update').first.click(); wait(); check("and Update in its menu, back to none", maps() == ['none', 'none'] and now() == 'layout', [maps(), now()])
    a = [ev("zoneById('z').scenes[1].space")]
    for v in ('flat', 'cylinder', 'sphere', 'unroll'): pg.select_option('#mapping', v); wait(); save(); a.append(ev("zoneById('z').scenes[1].space"))
    check("a scene keeps the mapping by its name, for Flat from which side, nothing of where the fixtures are", a == [None, {'map': 'flat', 'axis': 'z'}, {'map': 'cylinder'}, {'map': 'sphere'}, {'map': 'unroll'}], a)
    # the point of view of Flat's View is the zone's: corrected in one scene, right in the next one with it
    ev("() => { S.rig(); const z = zoneById('z'); z.scenes.push({ id: 'v2', name: 'Half 2', fade: 0, layers: cloneLayers(z.layers), space: { map: 'flat', axis: 'view' } }); commit(); S.go('v', true); setSpace({ map: 'flat', axis: 'view' }, z, { yaw: 10, pitch: 5 }); S.go('c', true); S.go('v2', true); S.tick(); }")
    a = ev("() => { const z = zoneById('z'), A = S.at().flat(), v = z.view; z.view = { yaw: 40, pitch: 25 }; mapZones(); const B = S.at().flat(); z.view = v; mapZones(); return [v, S.sc('v').space, S.sc('v2').space, Math.max(...A.map((w, i) => Math.abs(w - B[i]))) > 20]; }")
    check("the view Flat is seen from is the zone's, one for all its scenes", a == [{'yaw': 10, 'pitch': 5}, {'map': 'flat', 'axis': 'view'}, {'map': 'flat', 'axis': 'view'}, True], a)
    ev("takeSoft(); while (viewOf(zoneById('z')).yaw === 10) undo()"); a = [ev("viewOf(zoneById('z'))")]; ev("redo()"); a.append(ev("viewOf(zoneById('z'))")); check("undone and redone", a == [{'yaw': 40, 'pitch': 25}, {'yaw': 10, 'pitch': 5}], a)

    # ---- 2. recalled: every LED travels, gently, in the 2D and in its light
    ev("S.rig()"); ev("set3dView('both')"); still = "JSON.stringify(project.fixtures.map(f => [f.cx, f.cy, f.x1, f.y1, f.x2, f.y2, f.a3, f.b3, f.t3]))"; F0 = ev(still); ev("() => { window.N = S.of('n'); window.F = S.of('f'); window.C = S.of('c'); window.V = S.of('v'); window.B = S.of('s'); }")
    apart = ev("[S.far(N, F), S.far(F, C), S.far(C, V)]"); check("the mappings put them well apart", min(apart) > 100, apart); check("each LED's light says where it takes it", ev("S.light()") <= 3, ev("S.light()"))
    for a, b, i, j in (('N', 'F', 'n', 'f'), ('F', 'C', 'f', 'c'), ('C', 'N', 'c', 'n')):
        ev(f"S.go('{i}', true)"); ev("S.tick(0)"); ev(f"S.go('{j}')"); ev("S.tick(0)"); off, lit, w = [ev(f"S.off({a}, {b}, 0)")], [ev("S.light()")], []
        for q in range(1, 11): ev("S.run(.2)"); off.append(ev("([e]) => S.off(%s, %s, e)" % (a, b), [EASE(q / 10)])); lit.append(ev("S.light()")); w.append(ev("S.far([project.fixtures[10]._at], [project.fixtures[10]._pts])"))
        ev("S.tick()")
        check(f"{ev(f'S.sc({json.dumps(i)}).name')} to {ev(f'S.sc({json.dumps(j)}).name')} over 2 s: from the one place to the other, slowly at first and at the end", max(off) < 1.5 and off[-1] < .02 and not ev("gliding()"), off)
        check("   each LED's light is the picture's where it is, all the way", max(lit) <= 4, lit); check("   the other zone's stay where they are", max(w) == 0, w)
    check("back to none: the drawing itself, nothing of the mapping left", ev("project.fixtures.every(f => f._at === f._pts) && !zoneMaps.size && !('space' in zoneById('z'))"))
    ev("S.go('v')"); ev("S.run(.25)"); half = ev("S.off(N, V, .5)"); ev("S.run(.3)"); check("as long as that scene's own fade", half < 1.5 and ev("S.off(N, V, 1)") < .02 and not ev("gliding()"), half)
    ev("S.go('s')"); ev("S.tick(0)"); a = ev("S.off(V, B, 1)"); ev("S.go('c', true)"); ev("S.tick(0)"); check("no fade, or a cut (Shift): there at once", a < .02 and ev("S.off(V, C, 1)") < .02 and ev("S.light()") <= 3, a)
    ev("S.go('n')"); ev("S.run(.8)"); ev("() => { window.M = S.at(); S.go('f'); }"); ev("S.tick(0)"); a = ev("S.off(M, F, 0)"); ev("S.run(1)"); b = ev("S.off(M, F, .5)"); ev("S.run(1)")
    check("another scene on the way: on from where they are, no jump", a < .02 and b < 1.5 and ev("S.off(M, F, 1)") < .02, [a, b, ev("S.off(M, F, 1)")])
    # what the hand did to a mapping in the 2D is its zone's: every scene with it goes there, as gently
    ev("() => { S.go('c', true); S.tick(0); ui.sel = new Set(project.fixtures.filter(f => inZone(f) === zoneById('z')).slice(0, 4).map(f => f.id)); set3dView(false); const F = selFrame(selected()); resizeSel(F.w * .6, F.h * .5); flipSel(false); freshLayout(); window.H = S.at(); S.go('n', true); S.tick(0); S.go('c'); S.tick(0); }"); a = [ev("S.far(C, H)")]; ev("S.run(1)"); a.append(ev("S.off(N, H, .5)")); ev("S.run(1)"); a.append(ev("S.off(N, H, 1)")); a.append(ev("S.light()")); a.append(ev("pg => { const sc = zoneById('z').scenes.map(s => Object.keys(s.space || {}).join()); return [sc.join('|'), pg]; }", 0)[0])
    check("a mapping changed by hand in the 2D: recalled, over its fade, each LED to where the hand left it; the scene keeps its name only", a[0] > 20 and a[1] < 1.5 and a[2] < .02 and a[3] <= 4 and 'hand' not in a[4], a); ev("() => { delete zoneById('z').hand; handVersion++; set3dView('both'); commit(); }")
    ev("S.go('n')"); ev("S.run(.6)"); ev("() => { window.M = S.at(); setSpace({ map: 'cylinder' }); }"); ev("S.tick(0)"); check("a mapping chosen by hand on the way: that one, at once", ev("S.off(M, C, 1)") < .02 and not ev("gliding()"))
    check("the drawing and the places in space are as they were", ev(still) == F0)
    ev("S.go('f', true)"); ev("S.tick(0)"); ev("S.go('c')"); ev("S.run(1)"); ev("() => { const f = fxById('P2'); f.a3[0] += 40; f.b3[0] += 40; markGeom(); }"); ev("S.run(1)"); a = ev("S.off(C, S.of('c'), 1)"); check("the rig moved on the way: they arrive where it is now", a < .02 and not ev("gliding()"), a)

    # what the 2D draws on the way: the fixtures there, no flight of its own on top
    ev("S.rig()"); ev("() => { set3dView(false); drawView(); S.go('f'); S.run(1); drawView(); }"); a = ev("[project.fixtures.some(f => f._fly), S.far(project.fixtures.map(f => Array.from(shownAt(f))), S.at()) < .01, gliding()]"); ev("() => { S.run(1.1); drawView(); }")
    check("the 2D shows them on the way, and there", a == [False, True, True] and ev("!project.fixtures.some(f => f._fly) && S.far(project.fixtures.map(f => Array.from(shownAt(f))), S.of('f')) < .01"), a)
    # cut in, they are there at once, in the 2D too: by hand, by a playlist, the timeline; chosen by hand or undone, they fly there in the 2D
    flies = lambda js: ev("js => { drawView(); (0, eval)(js); S.tick(0); drawView(); const f = project.fixtures.some(f => f._fly), at = S.far(project.fixtures.map(f => Array.from(shownAt(f))), project.fixtures.map(f => Array.from(f._at))) < .01; clk.go(600); drawView(); return [f, at]; }", js)
    a = [flies(js) for js in ("S.go('c', true)", "S.go('s')", "S.go('n', true)", "S.sc('v').fade = 0; S.go('v')", "S.go('f'); S.run(.5); S.go('c', true)", "zoneById('z').playlists = [newPlaylist({ id: 'pl', steps: [newStep('f', 1, 0), newStep('n', 1, 0)] })]; playPlaylist(zoneById('z'), 'pl')", "S.run(1.1)")]
    b = [flies("pausePlaylist(zoneById('z')); commit(); setSpace({ map: 'sphere' })"), flies("undo()")]; check("cut in: there at once in the 2D too, no flight; chosen by hand or undone, they fly there", a == [[False, True]] * 7 and b == [[True, False]] * 2 and ev("zoneById('z').scene") == 'n', [a, b, ev("zoneById('z').scene")])
    # content by fixture: each its own colour, whatever the way
    ev("""() => { const z = zoneById('z'); for (const id of ['n', 'f']) { const L = newLayer('b-fxcolors'); L.params['b-fxcolors'] = { by: 'fixtures', colors: Object.fromEntries(project.fixtures.map((f, i) => [f.id, [(i % 3) / 2, (i % 5) / 4, 1, 1]])), background: [0, 0, 0, 1] }; S.sc(id).layers = [L]; } S.go('n', true); S.tick(0); S.tick(0); }""")
    own = "() => { let bad = 0; project.fixtures.forEach((f, i) => { if (f.id === 'W') return; const w = [(i % 3) / 2, (i % 5) / 4, 1].map(v => Math.round(v * 255)); for (let k = 0; k < f._n; k++) if (w.some((v, q) => Math.abs(f._col[3 * k + q] - v) > 2)) bad++; }); return bad; }"
    a = [ev(own)]; ev("S.go('f')")
    for _ in range(5): ev("S.run(.4)"); a.append(ev(own))
    check("Fixture Colors: each fixture its own colour all the way", a == [0] * 6, a)

    # ---- 3. by themselves: a playlist, a cue, the timeline; Flash
    ev("() => { S.rig(); const z = zoneById('z'); z.playlists = [newPlaylist({ id: 'pl', steps: [newStep('n', 1, .5), newStep('c', 3, 1)] })]; playPlaylist(z, 'pl'); }"); ev("S.tick(0)")
    for _ in range(80):
        ev("S.tick()")
        if ev("zoneById('z').scene") == 'c' and ev("gliding()"): break
    d = ev("zoneById('z')._go && zoneById('z')._go.dur"); at = ev("[zoneById('z')._go.start, clockT]"); t = (at[1] - at[0]) / d; a = ev("([e]) => S.off(N, C, e)", [EASE(t)]); ev("S.run(1)"); check("a playlist's step takes them there over its fade", abs(d - 1) < 1e-6 and a < 1.5 and ev("S.off(N, C, 1)") < .02, [d, t, a])
    ev("() => { S.rig(); project.cueLists = [newCueList({ id: 'L', cues: [newCue({ num: '1', actions: [newCueAction('z', { scene: 'c', fade: 1 })] }), newCue({ num: '2', actions: [newCueAction('z', { scene: 'f', fade: .4 })] })] })]; cueGo(project.cueLists[0]); }"); ev("S.tick(0)"); ev("S.run(.5)")
    a = ev("S.off(N, C, .5)"); ev("S.run(.5)"); b = ev("S.off(N, C, 1)"); ev("cueGo(project.cueLists[0])"); ev("S.run(.2)"); c = ev("S.off(C, F, .5)"); ev("S.run(.2)"); check("a cue's action over its own", a < 1.5 and b < .02 and c < 1.5 and ev("S.off(C, F, 1)") < .02, [a, b, c])
    ev("() => { S.rig(); const T = newTimeline({ id: 'T', length: 10 }); T.tracks.z = [newClip('f', 0, 3, { fadeIn: 0 }), newClip('c', 2, 3, { lane: 1, fadeIn: 1 })]; T.lanes.z = 2; project.timelines = [T]; tlPlay(T); }"); ev("S.run(1.5)"); a = ev("S.off(N, F, 1)"); ev("S.run(1)"); g = ev("zoneById('z')._go && [clockT - zoneById('z')._go.start, zoneById('z')._go.dur]"); b = ev("([e]) => S.off(F, C, e)", [EASE(g[0] / g[1])]) if g else None; ev("S.run(1)")
    check("the timeline: a clip's from the one before, over its fade-in", a < .02 and g and .3 < g[0] / g[1] < .7 and b < 1.5 and ev("S.off(F, C, 1)") < .02, [a, g, b])
    ev("() => { S.rig(); S.go('f', true); S.tick(0); window.backTo = zoneBack(zoneById('z')); S.go('v'); S.run(.6); }"); a = ev("S.off(N, V, 1)"); ev("backTo()"); ev("S.run(.25)"); b = ev("S.off(V, F, .5)"); ev("S.run(.3)"); check("Flash let go: back to where they were before it", a < .02 and b < 1.5 and ev("S.off(V, F, 1)") < .02 and now() == 'flat', [a, b, now()])

    # ---- 4. undo and redo, by hand and under a cue
    ev("S.rig()"); ev("() => { commit(); S.go('c', true); commit(); S.go('f', true); commit(); S.tick(0); undo(); S.tick(0); }"); a = [ev("zoneById('z').scene"), now(), ev("S.off(N, C, 1)")]; ev("() => { undo(); S.tick(0); }"); b = [ev("zoneById('z').scene"), now(), ev("S.off(N, N, 1)")]; ev("() => { redo(); redo(); S.tick(0); }")
    check("undone: the scene before with its mapping, and back", a[:2] == ['c', 'cylinder'] and a[2] < .02 and b[:2] == ['n', 'layout'] and b[2] < .02 and [ev("zoneById('z').scene"), now()] == ['f', 'flat'] and ev("S.off(N, F, 1)") < .02, [a, b])
    ev("() => { S.rig(); project.cueLists = [newCueList({ id: 'L', cues: [newCue({ num: '1', actions: [newCueAction('z', { scene: 'c', fade: 1 })] })] })]; commit(); fxById('W').x1 = 860; markGeom(); commit(); cueGo(project.cueLists[0]); S.run(.5); }"); ev("() => { window.M = S.at(); undo(); }"); a = ev("S.far(M.slice(0, 10), S.at().slice(0, 10))"); ev("S.tick(0)"); b = ev("S.off(N, C, .5)"); ev("S.run(.55)")
    check("an edit undone while a cue takes them somewhere: they go on their way", a < .02 and b < 1.5 and ev("fxById('W').x1") == 850 and ev("zoneById('z').scene") == 'c' and ev("S.off(N, C, 1)") < .02 and now() == 'cylinder', [a, b, now(), ev("fxById('W').x1")])
    ev("() => { S.rig(); commit(); setSpace({ map: 'sphere' }); project.cueLists = [newCueList({ id: 'L', cues: [newCue({ num: '1', actions: [newCueAction('z', { scene: 'f', fade: .2 })] })] })]; cueGo(project.cueLists[0]); S.run(.4); undo(); S.tick(0); }")
    check("a mapping chosen before a cue, undone after it: the cue's scene and its mapping stay", ev("zoneById('z').scene") == 'f' and now() == 'flat' and ev("S.off(N, F, 1)") < .02, [ev("zoneById('z').scene"), now()])

    # ---- 5. files, scenes moved, a device
    a = ev("() => { S.rig(); const p = JSON.parse(serialize()), q = hydrate(p), of = z => JSON.stringify([z.scenes.map(s => s.space), z.view]); return [of(q.zones[0]), of(project.zones[0]), 'space' in q.zones[1], 'view' in q.zones[1]]; }"); check("a file keeps each scene's, and the zone's point of view", a[0] == a[1] and '"yaw":40' in a[0] and a[2:] == [False, False], a)
    fix = lambda js: ev("js => { S.rig(); const p = JSON.parse(serialize()), z = p.zones[0]; delete z.view; (0, eval)('(z, p) => {' + js + '}')(z, p); const q = hydrate(p).zones[0], say = s => (s ? s.map + (s.axis ? ' ' + s.axis : '') : null); return [say(q.space), q.scenes.map(s => ('space' in s ? say(s.space) : '-')), q.view || null, 'spaces' in q, Object.keys(Object.assign({}, q.space, ...q.scenes.map(s => s.space))).sort().join()]; }", js)
    a = fix("z.space = { map: 'cylinder', axis: 'y' }; for (const s of z.scenes) delete s.space;"); check("a file from the first 3D, one mapping for the zone: every scene has it", a == ['cylinder', ['cylinder'] * 5, None, False, 'map'], a)
    a = fix("for (const s of z.scenes) delete s.space;"); check("one that never had any: nothing added", a == [None, ['-'] * 5, None, False, ''], a)
    a = fix("z.scenes[0].space = 'x'; z.scenes[1].space = { map: 'cubic' }; z.scenes[2].space = { map: 'frontal', scale: 'big' }; z.scenes[3].space = { map: 'flat', axis: 'w', scale: 1e9 }; delete z.scenes[4].space;"); check("one edited by hand: none, or the nearest that makes sense", a == [None, [None, None, 'flat view', 'flat z', '-'], None, False, 'axis,map'], a)
    a = fix("z.space = { map: 'cylinder', axis: 'x', turn: 15, scale: 1, cam: { yaw: 1, pitch: 2 } }; z.spaces = [{ map: 'flat', axis: 'view', turn: 0, scale: 2, cam: { yaw: 70, pitch: 12 } }]; z.scenes[1].space = { map: 'flat', axis: 'x', turn: 20, scale: 2 }; z.scenes[2].space = { map: 'cylinder', axis: 'y', turn: 99, scale: 3 }; z.scenes[3].space = { map: 'flat', axis: 'view', cam: { yaw: 3, pitch: 4 } };")
    check("one from when a mapping had an axis, a turn, a seam and a scale: which it is and from where is kept, upright, the rest gone", a == ['cylinder', [None, 'flat x', 'cylinder', 'flat view', 'sphere'], {'yaw': 70, 'pitch': 12}, False, 'axis,map'], a)
    a = fix("z.scenes[3].space = { map: 'flat', axis: 'view', cam: { yaw: 400, pitch: 'x' } };"); check("the point of view of a scene that kept its own: the zone's, in range", a[2] == {'yaw': 40, 'pitch': 20}, a)
    a = ev("() => { S.rig(); const w = zoneById('w'), z = zoneById('z'); w.scenes = [{ id: 'q', name: 'Q', fade: 0, layers: cloneLayers(w.layers) }]; moveScene('w:q', z, 0); return [z.scenes[0].id, z.scenes[0].space]; }"); check("a scene from a zone that never had one: with none", a == ['q', None], a)
    a = ev("() => { duplicateZone(zoneById('z')); const d = project.zones.find(x => x.id !== 'z' && x.scenes.length > 1); return d && d.scenes.map(s => (s.space || {}).map || ''); }"); check("a zone duplicated: its scenes with theirs", a == ['', '', 'flat', 'cylinder', 'flat', 'sphere'], a)
    a = ev("() => { S.rig(); S.go('f', true); const d = JSON.parse(serialize()); d.zones[0].scene = 'c'; d.zones[0].layers = d.zones[0].scenes[2].layers; const q = hydrate(JSON.parse(contentOf(JSON.stringify(d)))).zones[0]; d.zones[0].scene = 'n'; const n = hydrate(JSON.parse(contentOf(JSON.stringify(d)))).zones[0]; return [q.scene, q.space.map, n.scene, 'space' in n]; }")
    check("an operator's undo of a scene: the scene's mapping with it", a == ['c', 'cylinder', 'n', False], a)
    ev("() => { S.rig(); renderDock(); }"); wait(); t = [tile(n).get_attribute('title') for n in ('Drawn', 'Front', 'Column')]; check("a scene's tile says its mapping on pointing at it", 'mapping' not in t[0] and 'Flat mapping' in t[1] and 'Cylinder mapping' in t[2], t)

    # ---- 6. the same bytes as a zone with that mapping and no scene
    a = ev("() => { S.rig(); S.go('c'); S.run(2.1); const a = S.dmx(); S.rig(false); zoneById('z').space = { map: 'cylinder' }; S.tick(); S.tick(); const b = S.dmx(); return [a.length, a.filter((v, i) => v !== b[i]).length, new Set(a).size]; }"); check("arrived, the LEDs send just what that mapping sends", a[0] >= 512 and a[1] == 0 and a[2] > 50, a)
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
