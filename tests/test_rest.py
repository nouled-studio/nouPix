# What no other suite presses: the Inspector's buttons and choices (a circle's, a matrix's, a path's, tunable white, where a
# fixture is patched, Manual's addresses, several at once), a zone's and a layer's buttons, the fixture list's Shift-click, cue
# lists', timelines' and palettes' own menus, a camera's and a video's settings, OSC's other addresses and what it answers to a
# wrong one, glTF as a .glb with every way of writing triangles and numbers, DXF's curves through points and its meshes, the login page.
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import start_bridge, CHROME_ARGS, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8378
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:600] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1500, "height": 1000}); pg.set_default_timeout(5000)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e) + str(e.stack)[:300])); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    R = pg.locator("#rightBody")
    settle = lambda s=0.15: time.sleep(s)
    def press(text, n=0): R.get_by_role("button", name=text, exact=True).nth(n).click(); settle()
    def pick(ids, tab="inspector"): ev("([ids, tab]) => { ui.sel = new Set(ids); ui.rightTab = tab; onSelection(); renderRight(); }", [ids, tab]); settle()
    F = lambda id, k: ev("([i, k]) => { const f = fxById(i), v = k.split('.').reduce((o, q) => o == null ? o : o[q], f); return v === undefined ? null : v; }", [id, k])

    # ---------- the Inspector
    ev("""() => { const p = blankProject('Rest'); const add = (id, type, o) => p.fixtures.push(newFixture(type, Object.assign({ id, name: id }, o)));
      add('S', 'line', { x1: 50, y1: 50, x2: 350, y2: 50, pixels: 30 }); add('C', 'circle', { cx: 200, cy: 200, r: 60, pixels: 40 }); add('O', 'circle', { cx: 400, cy: 200, r: 60, ry: 30, rot: 20, pixels: 40 });
      add('M', 'matrix', { cx: 600, cy: 200, w: 100, h: 60, cols: 10, rows: 6, snake: false }); add('P', 'path', { pts: [100, 400, 300, 400, 300, 500], pixels: 30 }); add('T', 'line', { x1: 50, y1: 600, x2: 350, y2: 600, pixels: 20, order: 'WC' }); add('U', 'line', { x1: 50, y1: 650, x2: 350, y2: 650, pixels: 20 });
      p.controllers = [newController({ id: 'K', name: 'K', ip: '10.0.0.5', outputs: 2, upo: 1, startUniverse: 0 }), newController({ id: 'H', name: 'H', ip: '10.0.0.6', mode: 'manual', startUniverse: 0 })]; olm.loadProject(p); }""")
    pts = lambda id: ev("id => { rebuildGeometry(); return [...fxById(id)._pts].map(v => Math.round(v * 10) / 10); }", id)
    pick(["C"]); a = pts("C"); press("Counter-CW"); b = pts("C")
    check("a circle's Direction: the other way round, from the same first pixel", F("C", "ccw") is True and a[:2] == b[:2] and a[2:4] != b[2:4])
    pick(["O"]); press("Make it round"); check("an oval made round", F("O", "ry") is None and F("O", "rot") is None and R.locator("[aria-label='Vertical radius']").count() == 1)
    pick(["M"]); a = pts("M"); press("BR"); b = pts("M"); check("a matrix's First pixel: bottom-right", F("M", "start") == "BR" and b[:2] == a[-2:], (a[:2], a[-2:], b[:2]))
    press("Columns"); b = pts("M"); check("…its runs along the columns", F("M", "dir") == "V" and b[0] == b[2] and b[1] != b[3])
    R.get_by_text("Zigzag (snake) wiring").click(); settle(); c = pts("M"); check("…in a snake: the second run back from where the first ends", F("M", "snake") is True and c[13] == c[11], c[8:16])
    pick(["P"]); a = ev("fixtureLength(fxById('P'))"); R.get_by_text("Closed loop").click(); settle(); check("a path closed: longer by the way back", F("P", "closed") is True and ev("fixtureLength(fxById('P'))") > a + 200)
    R.locator("select[aria-label='Color order']").select_option("GRB"); settle(); check("its color order", F("P", "order") == "GRB")
    pick(["T"]); press("Cold, Warm"); check("tunable white: the cold channel first", F("T", "order") == "CW")
    press("Shared"); a = F("T", "twMix"); press("Both full"); check("…on white Shared, and Both full again (the bytes: test_patchmodes)", a == "even" and F("T", "twMix") is None, a)

    # where it is patched
    pick(["S"]); R.locator("select[aria-label=Controller]").select_option("K"); settle(); check("a controller chosen: on its first output", F("S", "_patch.out") == 0)
    ev("() => { assign('C', ctrlById('K'), 0); assign('U', ctrlById('K'), 0); commit(); }"); chain = lambda: ev("() => { ensurePatch(); return ctrlById('K').chains[0]; }")
    pick(["U"]); press("Earlier"); a = chain(); press("First"); b = chain(); press("Later"); c = chain(); press("Last"); d = chain()
    check("Earlier, First, Later, Last on its output", [a, b, c, d] == [["S", "U", "C"], ["U", "S", "C"], ["S", "U", "C"], ["S", "C", "U"]], [a, b, c, d])
    R.get_by_text("Set universe and channel").click(); settle(); check("its start set: from where it is", F("U", "addr") == {"u": 0, "ch": 211}, F("U", "addr"))
    ch = R.locator("input[aria-label=Channel]"); ch.fill("100"); ch.press("Enter"); settle(); txt = R.locator(".addr").inner_text(); check("…over the ones before it, said", "overlaps" in txt, txt)
    R.get_by_text("Set universe and channel").click(); settle(); check("…and let go again", F("U", "addr") is None)
    R.locator("select[aria-label=Output]").select_option("1"); settle(); check("another output", F("U", "_patch.out") == 1)
    R.locator("select[aria-label=Controller]").select_option(""); settle(); check("Not patched", F("U", "_patch") is None)
    # Manual, one and several
    pick(["S", "C", "M"]); R.locator("select[aria-label=Controller]").select_option("H"); settle(); R.locator(".actions .btn", has_text="Patch 3 fixtures").click(); settle()
    A = lambda: ev("['S', 'C', 'M'].map(i => { ensurePatch(); const f = fxById(i); return [f.addr.u, f.addr.ch]; })")
    check("three on a Manual controller at once: one after the other", len(set(map(tuple, A()))) == 3 and not ev("project.fixtures.some(f => f._clash)"), A())
    u, c = R.locator("[aria-label='From universe']"), R.locator("[aria-label='From channel']"); u.fill("4"); u.press("Tab"); c.fill("400"); c.press("Tab"); press("Address in sequence")
    check("…from an address: one that doesn't fit in what is left of a universe starts the next", A() == [[4, 400], [5, 1], [5, 121]], A())
    pick(["C"]); x = R.locator("input[aria-label=Channel]"); x.fill("420"); x.press("Enter"); ev("() => { fxById('C').addr.u = 4; markPatch(); commit(); renderRight(); }"); settle()
    check("…two on the same channels, said", "shares channels" in R.locator(".addr").inner_text(), R.locator(".addr").inner_text())
    press("Next free"); check("Next free: after the last of the others", F("C", "addr") == {"u": 5, "ch": 301} and "shares" not in R.locator(".addr").inner_text(), F("C", "addr"))
    # several
    pick(["S", "C", "P"]); R.get_by_role("button", name="Disable all", exact=True).click(); settle(); off = [F(i, "enabled") for i in "SCP"]; R.get_by_role("button", name="Enable all", exact=True).click(); settle()
    check("several off and on at once", off == [False] * 3 and all(F(i, "enabled") for i in "SCP"))
    press("Flip direction"); check("…turned round", all(F(i, "reverse") for i in "SCP"))
    # the list: Shift-click takes all between, Ctrl one more
    li = lambda i: pg.locator(f"#fxList li[data-id={i}]"); li("S").click(); li("M").click(modifiers=["Shift"]); settle(); a = sorted(ev("[...ui.sel]")); li("C").click(modifiers=["Control"]); settle(); li("U").click(modifiers=["Control"]); settle()
    check("the list: Shift-click takes all between, Ctrl-click one off or on", a == ["C", "M", "O", "S"] and sorted(ev("[...ui.sel]")) == ["M", "O", "S", "U"], (a, ev("[...ui.sel]")))

    # ---------- a zone and its layers
    ev("() => { addZone({ x: 100, y: 100, w: 300, h: 200 }); setTool('zone'); ui.sel.clear(); ui.rightTab = 'inspector'; renderRight(); }"); settle()
    zs = lambda: ev("project.zones.map(z => z.id)"); a = zs(); up = ev("project.zones.indexOf(selZone())"); press("Down" if up else "Up"); b = zs(); press("Up" if up else "Down"); check("a zone put under the other, and over it", b == a[::-1] and zs() == a, (a, b, zs()))
    R.get_by_role("button", name="Duplicate", exact=True).first.click(); settle(); n = len(zs()); R.get_by_role("button", name="Delete zone", exact=True).click(); settle(); check("a zone duplicated and deleted", n == 3 and len(zs()) == 2)
    ev("() => { ui.sel = new Set(['C']); const z = selZone(); fitZone(z); }"); r = ev("(() => { const z = selZone(), b = fixtureBounds(fxById('C')); return [z.x <= b.x0, z.y <= b.y0, z.x + z.w >= b.x1, z.y + z.h >= b.y1, z.w < 200]; })()"); check("a zone fitted round what is selected", all(r), r)
    ev("() => { setTool('select'); const z = selZone(); z.layers = []; addLayer(z); addLayer(z); loadSource('b-plasma'); ui.rightTab = 'content'; renderRight(); }"); settle()
    n = ev("selZone().layers.length"); L = R.locator(".layers li"); L.first.locator(".eye").click(); settle(); check("a layer off by its eye", n == 2 and ev("selZone().layers.filter(l => !l.on).length") == 1)
    L.last.click(); settle(); check("another layer picked", ev("ui.layer") in ev("selZone().layers.map(l => l.id)"))

    # ---------- cue lists, timelines, palettes
    r = ev("""() => { const z = project.zones[0]; z.layers = [newLayer('b-plasma')]; storeScene(z); z.layers = [newLayer('b-bars')]; storeScene(z); const L = newCueList({ id: 'Q', name: 'Q' }); project.cueLists.push(L);
      recordCue(L); recallScene(z, z.scenes[0], 0); recordCue(L); const c = L.cues[0]; duplicateCue(L, c); const nums = L.cues.map(c => c.num); moveCue(L, c, 1); const moved = L.cues.indexOf(c); updateCueFromNow(c); const now = c.actions.find(a => a.zone === z.id).scene === z.scenes[0].id;
      const T = newTimeline({ id: 'W', name: 'W' }); project.timelines.push(T); commit(); tlPlay(T); deleteTimeline(T); const gone = [project.timelines.length, tl.playing]; undo(); const back = project.timelines.length; deleteCueList(project.cueLists[0]); const q = project.cueLists.length; undo(); return [nums, moved, now, gone, back, q, project.cueLists.length]; }""")
    check("a cue duplicated (after it, the next number), moved, updated; a timeline that plays and a cue list deleted, back with undo", r == [["1", "3", "2"], 1, True, [0, False], 1, 0, 1], r)
    r = ev("""() => { const A = addPalette('A', [['One', '#ff0000']]), B = addPalette('B', []); movePalette(B, -1); renamePalette(B, ' Bee '); addPaletteColor(B, '', '#00ff00'); const s = project.palettes.map(P => P.name + P.colors.map(c => c.name + c.hex)); movePalette(B, -1); removePalette(A); const n = project.palettes.length; undo(); return [s, n, project.palettes.length]; }""")
    check("palettes: their order, names, one removed and back", r == [["BeeColour 1#00FF00", "AOne#FF0000"], 1, 2], r)

    # ---------- OSC: its other addresses, and what it says to a wrong one
    r = ev("""() => { const z = project.zones[0]; z.name = 'Main'; z.playlists = [newPlaylist({ id: 'pl', name: 'Show', steps: z.scenes.map(s => newStep(s.id)) })]; project.groups.push({ id: 'G', name: 'Front', open: true }); fxById('S').group = 'G'; const o = (a, ...v) => oscCommand(a.split('/'), v), out = {};
      out.zone = [o('zone/Main/playlist/Show'), !!(z._play && z._play.on), o('zone/Main/playlist/Show', 0), z._play.on, o('zone/Main/playlist/Show/stop'), playingList(z) ? 1 : 0].map(x => (x && x.error) || (typeof x === 'object' && x ? 'ok' : x));
      o('group/front/level', 0.25); out.group = groupById('G').level; o('macro/speed', 0.75); out.macro = [project.macros.speed.on, project.macros.speed.v !== undefined]; o('cue/Q/go', 0); out.idle = cueState(project.cueLists[0]).cur; o('cue/1/go'); out.go = !!cueState(project.cueLists[0]).cur; o('cue/Q/stop'); o('timeline/W/play'); const p = tl.playing; o('timeline/W/pause'); out.tl = [p, tl.playing];
      out.no = ['cue/None/go', 'cue', 'cue/Q/jump', 'timeline/None', 'timeline', 'timeline/W/jump', 'zone', 'zone/None', 'zone/Main/jump', 'zone/Main/scene/None', 'zone/Main/scene', 'zone/Main/playlist/None', 'zone/Main/playlist', 'group/None/level', 'group', 'macro/None', 'macro', 'macro/colorA', 'nothing', 'master', ''].map(a => oscCommand(a.split('/'), []).error || 'NONE ' + a); return out; }""")
    check("OSC: a playlist on, off and stopped; a group; a macro; a cue list; a timeline", r["zone"] == ["ok", True, "ok", False, "ok", 0] and r["group"] == 0.25 and r["idle"] is None and r["go"] and r["tl"] == [True, False], r)
    check("…every wrong address told why, in words", all(not x.startswith("NONE") and "undefined" not in x and "null" not in x and x.endswith(".") for x in r["no"]), r["no"])

    # ---------- a glTF in one binary file: a strip and a fan of triangles, lines of each kind, points; numbers as bytes and shorts, scaled; a matrix
    r = ev("""() => { const parts = []; let at = 0; const views = [], acc = [], put = (arr, kind, type, count, more = {}) => { while (at % 4) { parts.push(new Uint8Array(1)); at++; } const b = new Uint8Array(arr.buffer); views.push({ buffer: 0, byteOffset: at, byteLength: b.length }); parts.push(b); at += b.length; acc.push(Object.assign({ bufferView: views.length - 1, componentType: kind, count, type }, more)); return acc.length - 1; };
      const sq = [0, 0, 0, 1, 0, 0, 0, 1, 0, 1, 1, 0], f = put(new Float32Array(sq), 5126, 'VEC3', 4), s = put(new Int16Array(sq.map(v => v * 32767)), 5122, 'VEC3', 4, { normalized: true }), y = put(new Int8Array(sq.map(v => v * 127)), 5120, 'VEC3', 4, { normalized: true }), i = put(new Uint32Array([0, 1, 2, 3]), 5125, 'SCALAR', 4), zero = acc.push({ componentType: 5126, count: 4, type: 'VEC3' }) - 1;
      const pr = [[f, 5], [s, 6], [y, 1], [f, 3], [f, 2], [f, 0], [zero, 4]].map(([p, mode]) => ({ primitives: [{ attributes: { POSITION: p }, indices: i, mode }] }));
      const json = { asset: { version: '2.0' }, buffers: [{ byteLength: at }], bufferViews: views, accessors: acc, meshes: pr, nodes: pr.map((_, k) => ({ mesh: k, matrix: [2, 0, 0, 0, 0, 2, 0, 0, 0, 0, 2, 0, 10, 0, 0, 1] })) };
      let t = JSON.stringify(json); while (t.length % 4) t += ' '; const J = new TextEncoder().encode(t), bin = new Uint8Array(at); let o = 0; for (const p of parts) { bin.set(p, o); o += p.length; }
      const out = new Uint8Array(12 + 8 + J.length + 8 + at), d = new DataView(out.buffer); d.setUint32(0, 0x46546C67, true); d.setUint32(4, 2, true); d.setUint32(8, out.length, true); d.setUint32(12, J.length, true); d.setUint32(16, 0x4E4F534A, true); out.set(J, 20); d.setUint32(20 + J.length, at, true); d.setUint32(24 + J.length, 0x004E4942, true); out.set(bin, 28 + J.length);
      return readModel('a.glb', out.buffer).parts.map(P => [P.faces.length, P.lines.map(l => l.length), P.points.length, P.pts[3].map(v => Math.round(v * 100) / 100)]); }""")
    at = [12, 2, 0]; check("a .glb: a strip and a fan of triangles, lines two by two, on, and round, points; shorts and bytes; its nodes' matrix; numbers not there as zeros",
          r == [[2, [], 0, at], [2, [], 0, at], [0, [2, 2], 0, at], [0, [4], 0, at], [0, [5], 0, at], [0, [], 4, at], [1, [], 0, [10, 0, 0]]], r)
    # ---------- DXF: a curve given by the points it goes through; a grid of faces; a four-sided SOLID
    r = ev("""() => { const e = (t, ...g) => [0, t, 8, t, ...g].map(String), w = [...Array(9).keys()].map(i => [i * 10, Math.round(1000 * Math.sin(i * Math.PI / 4)) / 100]);
      const ents = [e('SPLINE', 71, 3, 74, 9, ...w.flatMap(([x, y]) => [11, x, 21, y, 31, 0])), e('SPLINE', 71, 3, ...[0, 10].flatMap(x => [11, x, 21, 0, 31, 0])), e('SOLID', 10, 0, 20, 0, 11, 4, 21, 0, 12, 0, 22, 3, 13, 4, 23, 3),
        [...e('POLYLINE', 66, 1, 70, 16, 71, 3, 72, 2), ...[0, 1, 2].flatMap(i => [0, 1].flatMap(j => e('VERTEX', 70, 64, 10, i, 20, j, 30, 0))), ...e('SEQEND')]];
      const P = readModel('a.dxf', new TextEncoder().encode([0, 'SECTION', 2, 'ENTITIES', ...ents.flat(), 0, 'ENDSEC', 0, 'EOF'].join('\\n')).buffer).parts, by = n => P.filter(p => p.name === n), S = by('SPLINE')[0];
      const far = w.map(([x, y]) => Math.min(...S.pts.slice(0, -2).map((p, i, a) => { if (!i) return 1e9; const [ax, ay] = a[i - 1], dx = p[0] - ax, dy = p[1] - ay, t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1))); return Math.hypot(ax + t * dx - x, ay + t * dy - y); })));
      return [Math.max(...far) < 0.1, S.lines.length, by('SOLID')[0].faces.length, by('SOLID')[0].pts.map(p => p.slice(0, 2)), by('POLYLINE')[0].faces.length]; }""")
    check("DXF: a curve through its points, a straight one of two, a SOLID's corners in order, a grid of faces", r == [True, 2, 1, [[0, 0], [4, 0], [4, 3], [0, 3]], 2], r)

    # ---------- the login page, as a person uses it
    ev("() => { remote.cfg.on = true; remote.cfg.port = %d; remote.cfg.password = 'open'; remoteConfigure(); }" % (PORT + 30)); pg.wait_for_function("remote.status && remote.status.on && remote.status.port", timeout=8000)
    base = "http://127.0.0.1:%d" % ev("remote.status.port"); dev = br.new_context(viewport={"width": 420, "height": 800}).new_page(); dev.on("pageerror", lambda e: errs.append("login: " + str(e)))
    dev.goto(base + "/"); dev.wait_for_function("document.querySelector('#ver').textContent.length > 1"); check("the login page: nothing to press until a role is chosen", dev.locator("#go").is_disabled())
    dev.click(".role[data-role=programmer]"); dev.fill("#pw", "wrong"); dev.press("#pw", "Enter"); dev.wait_for_function("document.querySelector('#msg').classList.contains('err')"); m = dev.locator("#msg").inner_text()
    check("…a wrong password said, and typed again", "assword" in m and dev.locator("#go").is_enabled(), m)
    time.sleep(1.2); dev.fill("#pw", "open"); dev.click("#go"); dev.wait_for_url("**/app", timeout=8000); dev.wait_for_function("window.olm && project.fixtures.length === 7", timeout=15000); check("…the right one: the interface, with the project", ev("project.fixtures.length") == 7)
    dev.goto(base + "/"); dev.wait_for_function("!document.querySelector('#go').disabled"); check("…back there: the last role chosen already", dev.locator(".role.on").get_attribute("data-role") == "programmer")
    dev.click(".role[data-role=operator]"); dev.click("#go"); dev.wait_for_url("**/app", timeout=8000); dev.goto(base + "/"); dev.click(".role[data-role=remote]"); dev.click("#go"); dev.wait_for_url("**/remote", timeout=8000)
    dev.wait_for_function("document.querySelector('#pname').textContent.length > 0", timeout=8000); check("…operator, and the phone's page", True)

    check("nothing broken on the way: the project opens again as it is", ev("() => { const a = serialize(); return serialize() === a && JSON.stringify(hydrate(JSON.parse(a)), replacer).length > 1000; }"))
    check("no errors on the page", not errs, errs[:4]); br.close()
finally: bridge.terminate()
print("FAILED:", ", ".join(fails) or "none")
