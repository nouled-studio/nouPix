# The interface behaving the same everywhere: every window over the page (Esc, a click outside, a press inside let go
# outside, Enter, one over another, the page's keys resting under it), every menu (what deletes last, in red), no text a
# person can't read (null, undefined, NaN) with devices of every kind, several fixtures' output in the Inspector, the
# stage's bar and names in the 3D view, its floor still under a drag, a scene's ⋯, a message said twice, the same keys in
# every window nouPix opens, and on the stage no more text than a zone has room for, nor squares on a ring's many points.
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8335
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:400] if detail != "" else ""), flush=True); ok or fails.append(name)

# The demo with some of everything: controllers of every kind, playlists, cue lists, a timeline, a palette
RICH = """() => {
  olm.loadProject(demoProject());
  const P = project, z = P.zones[2], add = (t, p) => { const f = newFixture(t, p); P.fixtures.push(f); return f; };
  const a = add('line', { name: 'Upper bar', x1: 60, y1: 40, x2: 330, y2: 40, pixels: 60, order: 'GRBW' }), b = add('line', { name: 'Lower bar', x1: 60, y1: 600, x2: 330, y2: 600, pixels: 60, bits: 16 });
  add('dot', { name: 'PAR 1', cx: 900, cy: 600, size: 26 });
  const kinds = [{ name: 'WLED', protocol: 'ddp', outputs: 1 }, { name: 'Node', protocol: 'sacn', mode: 'universes', outputs: 2 }, { name: 'By address', mode: 'manual' }];
  const C = kinds.map((k, i) => { const c = newController(Object.assign({ ip: '10.0.0.' + (i + 10) }, k)); P.controllers.push(c); return c; });
  assign(a.id, C[0], 0); assign(b.id, C[1], 0);
  z.playlists.push(newPlaylist({ name: 'Warm up', steps: [newStep(z.scenes[0].id, 30), newStep(z.scenes[1].id, 45, 4)] }));
  P.cueLists.push(newCueList({ name: 'Show', cues: [newCue({ num: '1', name: 'Opening', actions: [newCueAction(z.id, { scene: z.scenes[0].id })] }), newCue({ num: '2', name: 'Out', actions: [newCueAction(z.id, { kind: 'stop' })] })] }));
  const T = newTimeline({ name: 'Intro', length: 60 });
  T.tracks[z.id] = [newClip(z.scenes[0].id, 0, 14), newClip(z.scenes[1].id, 13, 18)];
  T.tracks[z.id][1].curves = [{ id: uid(), kind: 'level', keys: [{ t: 2, v: 0.4, ease: 'linear' }, { t: 9, v: 1, ease: 'ease' }] }];
  T.markers.push({ id: uid(), t: 13, name: 'Drop', color: TAGS[0] });
  P.timelines.push(T); P.palettes.push({ id: uid(), name: 'Sunset', colors: [{ id: uid(), name: 'Amber', hex: '#ff9a2e' }] });
  olm.loadProject(JSON.parse(JSON.stringify(P, replacer)));
}"""
WINDOWS = {
  'package': "packageDialog()", 'triggers': "httpDialog()", 'output settings': "openOutputSettings()", 'discovery': "openDiscovery()", 'stream': "streamPicker(null, 'ndi')", 'palettes': "openPalettes()",
  'new playlist': "newPlaylistDialog(z)", 'edit playlist': "newPlaylistDialog(z, null, z.playlists[0])", 'timeline': "timelineDialog(T)", 'marker': "markerDialog(T, T.markers[0])",
  'key': "keyDialog(T, T.tracks[z.id][1], T.tracks[z.id][1].curves[0], T.tracks[z.id][1].curves[0].keys[0])", 'slow': "slowDialog()", 'how patching works': "patchHelp()", 'clean library': "cleanLibraryDialog()",
  'update': "updateDialog('1.9.0', '1.7.2', { tag_name: 'v1.9.0', body: 'x', html_url: '', assets: [] })", 'support': "supportAsk()", 'a cue list in Scenes': "setTile(P.cueLists[0], true); tileOptions(P.cueLists[0], 'cues')",
  'note': "noteBox('A title', 'What it says.')", 'confirm': "confirmBox('Sure?', 'It goes.', 'Delete', () => {})", 'edit scene': "editScene(z.scenes[0])", 'cue list': "renameCueList(P.cueLists[0])",
  'choose': "chooseBox('Which way?', 'Text', [{ label: 'A', note: 'x', fn() {} }, { label: 'B', fn() {} }])", 'X-Fader': "P.xfade.a = P.zones[1].id; P.xfade.b = z.id; P.xfade.on = true; xfFitAdvice()",
  'OSC addresses': "oscHelp()", 'shape': "shapeDialog('cube')", 'pixel type': "const c = newController({ mode: 'pixels', chPx: 4 }); P.controllers.push(c); pixelTypeCheck([P.fixtures[0].id], c)",
}
MENUS = {   # each and what it deletes with, None where nothing is
  'project': ("projectMenu(at)", None), 'highlight': ("highlightMenu(at)", None), 'canvas': ("ui.sel.clear(); canvasMenu(E, 100, 100)", None),
  'fixture': ("ui.sel = new Set([P.fixtures[1].id]); fixtureMenu(E, P.fixtures[1])", 'Delete'), 'fixtures': ("ui.sel = new Set(P.fixtures.slice(0, 5).map(f => f.id)); fixtureMenu(E, P.fixtures[1])", 'Delete'),
  'group': ("const g = P.groups[0]; groupMenu(E, g, P.fixtures.filter(f => f.group === g.id))", 'Delete group and its fixtures'), 'zone': ("zoneMenu(E, z)", 'Delete zone'), 'layer': ("layerMenu(E, z, z.layers[0])", 'Delete layer'),
  'controller': ("controllerMenu(E, P.controllers[0])", 'Delete controller'), 'scene': ("sceneMenu(at, z, z.scenes[0])", 'Delete'), 'playlist': ("playlistMenu(at, z, z.playlists[0])", 'Delete playlist'),
  'cue': ("cueMenu(at, P.cueLists[0], P.cueLists[0].cues[0])", 'Delete'), 'cue list': ("cueListMenu(at, P.cueLists[0])", 'Delete'), 'clip': ("clipMenu(at, T, z, T.tracks[z.id][1])", 'Delete'), 'timeline': ("timelineMenu(at, T)", 'Delete'),
  'lane': ("T.lanes[z.id] = 2; laneMenu(at, T, z, 0)", 'Delete lane and its 2 clips'), 'a place on a lane': ("trackMenu(at, T, z, 0, 50)", None),
  'audio track': ("audioMenu(at, T, newTlAudio({ name: 'beat.wav' }))", 'Remove'),
}
WITH = "const E = { clientX: 620, clientY: 260, preventDefault() {}, stopPropagation() {}, currentTarget: document.body }, P = project, z = P.zones[2], T = P.timelines[0], at = $('#btnFile'); "

bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_context(viewport={"width": 1440, "height": 950}).new_page()
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate; key = pg.keyboard.press
    wait = lambda ms=60: pg.wait_for_timeout(ms)
    n = lambda: pg.locator('.modal-bg').count()
    clear = lambda: ev("() => $$('.modal-bg, .menu').forEach(m => m.remove())")
    ev(RICH); wait(500)

    # ---- 1. every window over the page closes the same way
    bad = {'Esc': [], 'outside': [], 'inside': [], 'keys': []}
    def opened(name): ev("async () => { " + WITH + WINDOWS[name] + "; }"); pg.wait_for_selector('.modal-bg', timeout=3000); wait(30)
    for name in WINDOWS:
        opened(name)
        if name != 'update' and not ev("() => !!document.activeElement.closest('.modal')"): bad['keys'].append(name)
        key('Escape'); wait(30)
        if n(): bad['Esc'].append(name); clear()
        opened(name); b = pg.locator('.modal').bounding_box(); pg.mouse.move(b['x'] + 30, b['y'] + 20); pg.mouse.down(); pg.mouse.move(20, 500, steps=2); pg.mouse.up(); wait(30)
        if not n(): bad['inside'].append(name); opened(name)
        pg.mouse.click(20, 500); wait(30)
        if n(): bad['outside'].append(name); clear()
    check(f"each of the {len(WINDOWS)} windows closes with Esc", not bad['Esc'], bad['Esc'] or '')
    check("each with a click outside it", not bad['outside'], bad['outside'] or '')
    check("none by a press inside it let go outside", not bad['inside'], bad['inside'] or '')
    check("each opens with the keys in it", not bad['keys'], bad['keys'] or '')
    ev("() => editScene(project.zones[2].scenes[0])"); pg.keyboard.type('First of all'); key('Enter'); wait()
    check("Enter in a field presses its red button", ev("project.zones[2].scenes[0].name") == 'First of all' and n() == 0)
    ev("() => { window.done = 0; confirmBox('Sure?', 'It goes.', 'Delete', () => { window.done++; }); }"); key('Enter'); wait(); check("and in a question, once", ev("window.done") == 1 and n() == 0)
    ev("() => { openPalettes(); confirmBox('Over it', 'x', 'OK', () => {}); }"); wait(); both = [n()]
    for _ in range(2): key('Escape'); wait(); both.append(n())
    check("a window over another closes by itself first", both == [2, 1, 0], both)
    k = ev("() => { ui.sel = new Set([project.fixtures[0].id]); onSelection(); noteBox('A', 'b'); return project.fixtures.length; }"); key('Delete'); key('v'); key('ArrowLeft'); wait()
    check("the page's keys rest under a window", ev("project.fixtures.length") == k and n() == 1); key('Enter'); wait(); check("Enter says OK to it", n() == 0)

    # ---- 2. menus: what deletes is last, in red, after a line
    bad = []
    for name, (js, last) in MENUS.items():
        ev("() => { " + WITH + js + "; }"); wait(30)
        m = ev("() => { const m = $('.menu'); return m && { last: m.lastElementChild.firstChild.textContent, line: m.lastElementChild.previousElementSibling.tagName, red: $$('button.danger', m).map(b => b.firstChild.textContent), text: m.textContent }; }")
        if not m: bad.append([name, 'no menu']); continue
        if last and not (m['last'] == last and m['line'] == 'HR' and m['red'][-1:] == [last]): bad.append([name, m['last'], m['line'], m['red']])
        if not last and m['red']: bad.append([name, m['red']])
        if re.search(r'\bnull\b|undefined|NaN', m['text']): bad.append([name, m['text']])
        key('Escape'); wait(20)
        if pg.locator('.menu').count(): bad.append([name, 'open after Esc']); clear()
    check(f"each of the {len(MENUS)} menus: what deletes last, in red, after a line; Esc closes it", not bad, bad or '')

    # ---- 3. nothing a person can't read, whatever is chosen
    broken = """() => { const out = [], w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { const e = n.parentElement;
      if (e && !/^(SCRIPT|STYLE)$/.test(e.tagName) && /(^|[\\s·(])(null|undefined|NaN)($|[\\s·).,])/.test(n.nodeValue)) out.push(e.className + ': ' + n.nodeValue.trim().slice(0, 60)); } return out; }"""
    seen = []
    def look(what): wait(40); seen.extend([what, t] for t in ev(broken))
    tab = lambda t: ev("t => { ui.rightTab = t; renderRight(); }", t)
    for i in range(ev("project.controllers.length")):
        ev("i => { ui.selCtrl = project.controllers[i].id; ui.selCtrls = new Set(); ui.dockTab = 'patch'; renderDock(); }", i); look('Patch, ' + ev("i => project.controllers[i].name", i))
    for t in ('scenes', 'cues', 'timeline'): ev("t => { ui.dockTab = t; renderDock(); }", t); look(t)
    tab('inspector')
    for i in range(ev("project.fixtures.length")): ev("i => { ui.sel = new Set([project.fixtures[i].id]); onSelection(); }", i); look('Inspector, ' + ev("i => project.fixtures[i].name", i))
    ev("() => { ui.sel = new Set(project.fixtures.map(f => f.id)); onSelection(); }"); look('all selected'); tab('settings'); look('Settings')
    for i in range(ev("project.sources.length")): ev("i => { const z = project.zones[2]; z.layers = [newLayer(project.sources[i].id)]; ui.zone = z.id; ui.rightTab = 'content'; renderRight(); }", i); look('Content, ' + ev("i => project.sources[i].name", i))
    check("no null, undefined or NaN in any panel: every device, fixture, effect and tab", not seen, seen[:6] or '')
    ev(RICH); wait(300)

    # ---- 4. several fixtures' output in the Inspector
    tab('inspector')
    ev("() => { const L = project.fixtures.filter(f => f._patch), a = L[0], b = L.find(f => f._patch.ctrl !== a._patch.ctrl); ui.sel = new Set([a.id, b.id]); onSelection(); }"); wait(100)
    out = lambda: ev("() => { const s = l => $(`select[aria-label=\"${l}\"]`), g = $$('.panelhost button, .pbody button, aside button').find(b => /^Patch \\d+ fixtures/.test(b.textContent)); return [s('Controller').selectedOptions[0].textContent, s('Output').selectedOptions[0].textContent, g && g.disabled]; }")
    o = out(); check("on two controllers: Several, and nothing to patch until one is chosen", o == ['Several', 'Several', True], o)
    pg.select_option('select[aria-label="Controller"]', index=2); wait(80); o = out(); check("a controller chosen: its outputs, ready to patch", o[0] != 'Several' and o[1].startswith('OUT') and o[2] is False, o)
    was = ev("() => [...ui.sel].map(id => fxById(id)._patch.ctrl.name)"); check("nothing moved by choosing", len(set(was)) == 2, was)

    # ---- 5. the stage's bar and the names in the 3D view
    bar = lambda: ev("() => $$('.stagebar label, .stagebar > button, .stagebar input[type=range]').filter(e => e.offsetWidth && getComputedStyle(e).visibility !== 'hidden').map(e => (e.dataset.tip || e.title || e.getAttribute('aria-label') || e.textContent).split('|')[0].split(' ·')[0].trim())")
    names = """() => { const real = ctx.fillText, said = []; ctx.fillText = function (t) { said.push(String(t)); return real.apply(this, arguments); }; try { drawView(); } finally { ctx.fillText = real; } return said; }"""
    ev("() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Rig'), replacer))); ui.seen3 = true; ui.showLabels = true; project.guide = { src: 'data:image/gif;base64,R0lGODlhAQABAAAAACw=' }; loadGuide(); set3dView(false); }"); wait(200); flat = bar()
    ev("() => { set3dView(true); addShape('cube', {}); addShape('pyramid', {}); ui.sel.clear(); onSelection(); }"); wait(300); deep = bar()
    check("the canvas's own switches (content, guide, grid, zones) are not on the 3D view's bar", {'Content', 'Guide', 'Grid', 'Zones'} <= set(flat) and not {'Content', 'Guide', 'Grid', 'Zones'} & set(deep) and 'Fit' in deep, [flat, deep])
    said = ev(names); check("in space, one name for each shape, not one for each strip", said.count('Cube') == 1 and said.count('Pyramid') == 1 and not any(t.startswith(('Front', 'Back', 'Edge', 'Base')) for t in said), said)
    one = ev("() => { const f = project.fixtures[0]; ui.sel = new Set([f.id]); onSelection(); return f.name; }"); said = ev(names); check("a strip picked out of its group says its own", one in said, [one, said])
    low = ev("""n => { let at = null; const real = ctx.fillText; ctx.fillText = function (t, x, y) { if (t === n) at = [x + ctx.measureText(t).width / 2, y]; return real.apply(this, arguments); }; try { drawView(); } finally { ctx.fillText = real; }
      const s = shown3.list.find(s => s.f.name === n), m = s.n >> 1; return [at[0] - s.sp[2 * m], at[1] - s.sp[2 * m + 1], hold3(cam3(), camM(cam3())).R]; }""", one); check("under its arrows and rings, not over them", abs(low[0]) < 2 and low[1] > low[2], low)
    ev("() => { ui.sel = new Set(project.fixtures.filter(f => f.group === project.groups[0].id).map(f => f.id)); onSelection(); fit3d(); }"); wait(200)
    floor = "() => { drawView(); return [floor3.y, floor3.step]; }"
    before = ev(floor); ev("() => { const L = selected(); drag3 = { kind: 'move' }; for (const f of L) move3(f, [0, -300, 400]); markGeom(); rebuildGeometry(); }"); during = ev(floor); ev("() => { drag3 = null; }"); after = ev(floor)
    check("its floor stays where it is while something is dragged and once let go", before == during == after, [before, during, after])

    # ---- 6. a scene's button: its name, its ⋯ once pointed at; a message said twice
    ev(RICH); wait(300); ev("() => { ui.dockTab = 'scenes'; renderDock(); }"); wait(100); pg.mouse.move(700, 300); wait(100)
    tile = pg.locator('#dock .scene').first; dots = tile.locator('.x'); see = lambda: dots.evaluate("e => +getComputedStyle(e).opacity")
    a = see(); tile.hover(); wait(250); b = see(); check("a scene's ⋯ shows once it is pointed at", a == 0 and b == 1, [a, b])
    playing = "project.zones.map(z => z.scene)"; was = ev(playing); dots.click(); wait(); check("and opens its menu, the scene not played by it", pg.locator('.menu').count() == 1 and ev(playing) == was); key('Escape')
    said = ev("() => { $$('.toast').forEach(t => t.remove()); toast('Saved.'); toast('Saved.'); toast('Something else.'); return $$('.toast').map(t => t.textContent); }"); check("a message said again takes its own place", said == ['Saved.', 'Something else.'], said)
    check("a message lets the mouse through; one with a button doesn't", ev("() => { const t = $('.toast'), b = toast('Undo it?'); b.append(h('button', { class: 'btn' }, 'Undo')); return [getComputedStyle(t).pointerEvents, getComputedStyle(b).pointerEvents]; }") == ['none', 'auto'])

    # ---- 7. the windows it opens: undo, redo and save in all of them; a field typed in keeps its own undo
    ev(RICH); wait(300); ev("() => { window.real = [undo, redo, saveProjectFile]; window.did = []; undo = () => did.push('undo'); redo = () => did.push('redo'); saveProjectFile = as => did.push(as ? 'save as' : 'save'); }")
    bad, all4 = [], ['undo', 'redo', 'redo', 'save', 'save as']
    for name, opening in [('Control', "openMidiWindow()"), ('Scenes', "openScenesWindow()"), ('Channel monitor', "openMonitor()"), ('Cue lists', "openPanelWindow('cues')"), ('Timeline', "openPanelWindow('timeline')")]:
        with pg.expect_popup() as p: ev(opening)
        w = p.value; w.wait_for_timeout(300); ev("() => { did.length = 0; }")
        for k in ('Control+z', 'Control+Shift+Z', 'Control+y', 'Control+s', 'Control+Shift+S'): w.keyboard.press(k)
        if ev("did") != all4: bad.append([name, ev("did")])
        if name == 'Timeline':
            w.locator('input.tllen, input[type=text], input[type=number]').first.focus(); ev("() => { did.length = 0; }"); w.keyboard.press('Control+z'); w.keyboard.press('Control+s'); typed = ev("did")
        w.close(); wait(100)
    check("undo, redo and save work the same in the five windows", not bad, bad or '')
    check("typing in a field there, its undo is the field's; it saves all the same", typed == ['save'], typed)
    ev("() => { [undo, redo, saveProjectFile] = real; }")

    # ---- 8. on the stage: a zone's label in the room it has; a ring's points
    ev("""() => { const p = blankProject('Zones'), z = p.zones[0]; Object.assign(z, { x: 0, y: 100, w: 600, h: 300, name: 'Back' }); p.zones.push(newZone({ name: 'Front', x: 0, y: 100, w: 600, h: 300, through: true }), newZone({ name: 'Dim', x: 700, y: 100, w: 300, h: 300, opacity: 0.5 }));
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); set3dView(false); ui.showZones = true; }"""); wait(200)
    label = "k => { Object.assign(ui.view, { zoom: k, x: 60, y: 60 }); drawView(); return zoneLabels.map(l => [l.text, l.w <= l.z.w * k + 1]); }"
    near, less, far = ev(label, 1), ev(label, 0.25), ev(label, 0.12)
    check("a zone under another says so while it fits, in fewer words, then only its name; a level always", near[0] == ['Backunder Front, showing where it is see-through', True] and less[0] == ['Backunder Front', True] and far[0][0] == 'Back' and [t[2][0] for t in (near, less, far)] == ['Dim50%'] * 3, [near, less, far])
    pts = ev("() => { set3dView(true); const n = k => { ui.sel.clear(); addShape(k, {}); const f = selected()[0]; return [f.p3.length / 3, points3(camM(cam3()), f).length]; }; return ['rings', 'spiral', 'frames'].map(n); }")
    check("a ring's or a spiral's many points are no squares over it; a frame's four corners are", pts[0][0] > 24 and pts[0][1] == 0 and pts[1][0] > 24 and pts[1][1] == 0 and pts[2] == [4, 4], pts)
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
