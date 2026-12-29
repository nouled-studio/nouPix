# Hundreds of things done at random through the page's own functions (the same ones every time, by a seed: test_invariants.py
# <port> [seed…]), and what must hold whatever is done:
#  - saved and opened again, the project is the same: what is on screen is what a file, or an undo, brings back;
#  - no number in it lost (NaN, Infinity), each LED somewhere on the canvas and, when something uses it, in space;
#  - the light, each LED's place and address are what the same project opened afresh gives: nothing kept has gone stale;
#  - the 2D, the 3D and both draw what they draw with all they keep thrown away, and so does the Mapping's picture;
#  - undone all the way back and redone all the way forward, each step is what it was.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8351
SEEDS, STEPS = [int(s) for s in sys.argv[2:]] or [1, 2], 120
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:420] if detail and not ok else ""), flush=True); ok or fails.append(name)

# the page's clock, held and moved on by hand
CLOCK = "(() => { const real = performance.now.bind(performance); let at = null; performance.now = () => (at == null ? real() : at); window.clk = { hold() { if (at == null) at = real(); }, go(ms) { at += ms; } }; })();"
DO = r"""seed => {
  let s = seed * 7919 + 13; const R = () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; };
  const int = (a, b) => a + Math.floor(R() * (b - a + 1)), of = l => l[Math.floor(R() * l.length)], some = (l, p = 0.3) => l.filter(() => R() < p), hex = () => '#' + int(0, 0xffffff).toString(16).padStart(6, '0');
  const W = () => project.settings.compW, H = () => project.settings.compH, few = n => project.fixtures.length < n;
  const pick = () => { const l = project.fixtures.filter(f => !f.locked); ui.sel = new Set(some(l, of([0.05, 0.3, 1])).map(f => f.id)); if (!ui.sel.size && l.length) ui.sel.add(of(l).id); };
  const zone = () => { const z = of(project.zones); ui.zone = z.id; return z; }, line = () => of(project.timelines), clip = z => { const T = line(); return [T, T && of(T.tracks[z.id] || [])]; }, cues = () => { const L = of(project.cueLists); return [L, L && of(L.cues)]; };
  const curve = c => c && of((c.curves || []).filter(v => v.kind === 'level')), colour = () => { const P = of(project.palettes || []); return [P, P && of(P.colors)]; };
  const OPS = {
    // fixtures, on the canvas and in space
    shape: () => few(120) && addShape(of(SHAPES3).id, {}),
    draw: () => { if (!few(150)) return; const t = of(['line', 'circle', 'matrix', 'dot']), f = draftFrom(t, int(-40, W()), int(-40, H()), int(0, W()), int(0, H())); f.name = nextName(t); addFixture(f, { drawn: R() < 0.5 }); },
    path: () => { if (!few(150)) return; const pts = Array.from({ length: 2 * int(2, 7) }, (_, i) => int(0, i % 2 ? H() : W())), f = newFixture('path', { pts, closed: R() < 0.3 }); if (R() < 0.5) f.ctl = pts.flatMap(() => [int(-40, 40), int(-40, 40)]); f.pixels = int(1, 60); addFixture(f, { drawn: R() < 0.5 }); },
    path3: () => { if (!few(150)) return; const n = int(2, 9), each = R() < 0.4, f = newFixture('path', { pts: Array.from({ length: 2 * n }, (_, i) => int(0, i % 2 ? H() : W())), p3: Array.from({ length: 3 * n }, () => int(-300, 300)), closed: !each && R() < 0.3, pixels: each ? n : int(1, 80) }); if (each) f.each = true; addFixture(f); },
    move: () => { pick(); nudge(int(-60, 60), int(-60, 60)); }, move3: () => { pick(); move3Sel([int(-80, 80), int(-80, 80), int(-80, 80)]); commit(); }, turn3: () => { pick(); turn3Sel(of(['x', 'y', 'z']), int(-180, 180)); }, flat: () => { pick(); layFlatSel(); },
    rotate: () => { pick(); rotateSel(int(-170, 170)); }, resize: () => { pick(); resizeSel(R() < 0.7 ? int(5, 400) : null, R() < 0.7 ? int(5, 400) : null); }, align: () => { pick(); alignSel(of(['l', 'cx', 'r', 't', 'cy', 'b'])); }, spread: () => { pick(); distributeSel(of(['x', 'y'])); },
    // (with a mapping, these and the arrow keys change where in its picture they take their light)
    flip: () => { pick(); flipSel(R() < 0.5); }, reset: () => { const z = zone(); if (R() < 0.4) resetHand(z, R() < 0.5 ? undefined : some(project.fixtures, 0.4)); }, over: () => { pick(); arrive2(); const was = asTheyAre(rotatable()); moveAll(was, int(-500, 500), int(-400, 400)); leftZone(was); commit(); },
    group: () => { pick(); groupSel(); }, ungroup: () => { pick(); ungroupSel(); }, level: () => { const g = of(project.groups); if (g) { setGroupLevel(g, R()); commit(); } },
    copy: () => { if (few(100)) { pick(); duplicateSel(); } }, paste: () => { if (few(100)) { pick(); const c = clipOfSel(); if (c) pasteFixtures(JSON.parse(JSON.stringify(c)), R() < 0.5 ? [int(0, W()), int(0, H())] : null); } },
    gone: () => { if (!few(7)) { ui.sel = new Set(some(project.fixtures.filter(f => !f.locked), 0.15).map(f => f.id)); if (ui.sel.size) deleteSel(); } },
    pixels: () => { const f = of(project.fixtures); if (!f || f.type === 'matrix' || f.type === 'dot' || f.each) return; if (f.pitchLock) setPixelsAtPitch(f, int(1, 90)); else f.pixels = int(1, 90); markGeom(); markPatch(); commit(); },
    pitch: () => { const f = of(project.fixtures.filter(f => f.type === 'line' || f.type === 'circle')); if (f) setPitchLock(f, !f.pitchLock); },
    set: () => { const f = of(project.fixtures); if (f) { Object.assign(f, of([{ reverse: !f.reverse }, { enabled: !f.enabled }, { dimmer: R() }, { bits: of([8, 16]) }, { order: of(['RGB', 'GRBW', 'WC', 'BGR']) }, { gamma: 1 + 2 * R() }])); markGeom(); markPatch(); commit(); } },
    canvas: () => { if (R() < 0.15) scaleCanvas(of([0.5, 2, 1.25])); },
    // zones, their mappings, scenes and playlists
    zone: () => { if (project.zones.length < 5) addZone({ x: int(0, W() - 40), y: int(0, H() - 40), w: int(30, W()), h: int(30, H()) }); }, zoneTwo: () => { if (project.zones.length < 5) duplicateZone(zone()); }, zoneGone: () => { if (project.zones.length > 2) deleteZone(zone()); },
    zoneSize: () => { const z = zone(); Object.assign(z, { x: int(0, W() - 40), y: int(0, H() - 40), w: int(20, W()), h: int(20, H()) }); clampZone(z); commit(); }, zoneUp: () => moveZone(zone(), of([1, -1])), through: () => setZoneThrough(zone(), R() < 0.5), opacity: () => { setZoneOpacity(zone(), of([0, 0.3, 1, R()])); commit(); },
    map: () => { const z = zone(), s = of([null, { map: 'flat', axis: of(['x', 'y', 'z']) }, { map: 'flat', axis: 'view' }, { map: 'cylinder' }, { map: 'sphere' }, { map: 'unroll' }]); setSpace(s, z, R() < 0.5 ? { yaw: int(-170, 170), pitch: int(-80, 80) } : null); },
    store: () => { const z = zone(); if (z.scenes.length < 6) storeScene(z); }, play: () => { const z = zone(); if (z.scenes.length) goScene(z, of(z.scenes), R() < 0.5); }, save: () => { const z = zone(); if (z.scenes.length) updateScene(z, of(z.scenes)); }, stop: () => stopZone(zone()),
    sceneGone: () => { const z = zone(), sc = of(z.scenes); if (sc && R() < 0.4) deleteScene(z, sc); }, sceneMove: () => { const a = zone(), b = of(project.zones), sc = of(a.scenes); if (sc && R() < 0.5) moveScene(a.id + ':' + sc.id, b, int(0, b.scenes.length)); }, scene: () => { const sc = of(zone().scenes); if (sc) { Object.assign(sc, of([{ fade: int(0, 30) / 10 }, { name: 'S' + int(1, 99) }, { tag: of(TAGS) }])); commit(); } },
    list: () => { const z = zone(); if (z.playlists.length < 3 && z.scenes.length) addPlaylist(z, { steps: some(z.scenes, 0.7).map(x => newStep(x.id, int(1, 60), R() < 0.5 ? null : int(0, 5))) }); }, step: () => { const z = zone(), pl = of(z.playlists), sc = of(z.scenes); if (pl && sc) addToPlaylist(z, pl, sc.id, int(0, pl.steps.length)); }, stepGone: () => { const z = zone(), pl = of(z.playlists), st = pl && of(pl.steps); if (st) (R() < 0.5 ? removeStep(z, pl, st) : moveStep(z, pl, st.id, int(0, pl.steps.length - 1))); }, listGone: () => { const z = zone(), pl = of(z.playlists); if (pl && R() < 0.3) deletePlaylist(z, pl); },
    // what they play
    layer: () => { const z = zone(); if (z.layers.length < 4) addLayer(z); const L = of(z.layers); if (L) { L.src = of(['b-solid', 'b-rainbow', 'b-plasma', 'b-checker', 'b-fxcolors', 'b-fxchase', 'b-gradient', 'b-noise']); if (R() < 0.5) L.opacity = R(); commit(); } }, layerGone: () => { const z = zone(); if (z.layers.length > 1) removeLayer(z, of(z.layers)); },
    param: () => { const L = of(zone().layers); if (!L || !L.src) return; const p = L.params[L.src] || (L.params[L.src] = {}); if (L.src === 'b-solid') p.color = [R(), R(), R(), of([1, 1, 0.5])]; if (L.src === 'b-fxcolors') { p.by = 'fixtures'; p.colors = Object.fromEntries(some(project.fixtures, 0.5).map(f => [f.id, [R(), R(), R(), 1]])); } commit(); },
    macro: () => setMacro(of(MACROS).id, { v: R() }, R() < 0.5 ? zone().id : ''), xfade: () => { if (project.zones.length > 1) { setXfadeOn(R() < 0.6); if (project.xfade.on) setXfadeZone(of(['a', 'b']), zone().id); } },
    palette: () => { if ((project.palettes || []).length < 3) addPalette('P' + int(1, 9), [['Red', '#ff0000'], ['Blue', '#0000ff']]); }, palUse: () => { const c = colour()[1], L = of(zone().layers); if (c && L && L.src === 'b-solid') { setPalLink(L, L.src, 'color', c.id); paletteRepaint(c.id); commit(); } }, palSet: () => { const c = colour()[1]; if (c) setPaletteColor(c.id, hex()); }, palGone: () => { const [P, c] = colour(); if (c && R() < 0.4) (R() < 0.3 ? removePalette(P) : removePaletteColor(c.id)); },
    // cue lists and timelines
    cues: () => { if (project.cueLists.length < 2) addCueList(); }, cue: () => { const L = cues()[0]; if (L && L.cues.length < 8) recordCue(L); }, cueSet: () => { const [L, c] = cues(), a = c && of(c.actions); if (a) { Object.assign(a, of([{ fade: int(0, 40) / 10 }, { level: R() }])); const then = of(['wait', 'next', 'goto']); Object.assign(c, { then, wait: int(0, 5), target: then === 'goto' ? of(L.cues).id : '' }); commit(); } }, cueMove: () => { const [L, c] = cues(); if (c) (R() < 0.6 ? moveCue(L, c, of([1, -1])) : R() < 0.5 ? deleteCue(L, c) : L.cues.length < 8 && duplicateCue(L, c)); }, go: () => { const [L, c] = cues(); if (c) cueGo(L, c); },
    tile: () => { const o = of([...project.cueLists, ...project.timelines]); if (o) { setTile(o, R() < 0.7); setTileOptions(o, R() < 0.5, some(project.zones, 0.5).map(z => z.id)); } },
    timeline: () => { if (project.timelines.length < 2) addTimeline(); }, clip: () => { const T = line(), z = zone(), sc = of(z.scenes); if (T && sc) addClip(T, z, sc.id, R() * T.length, int(0, ((T.lanes || {})[z.id] || 1) - 1)); }, clipTwo: () => { const z = zone(), [T, c] = clip(z); if (c) (R() < 0.6 ? duplicateClip : deleteClip)(T, z, c); }, lane: () => { const T = line(), z = zone(); if (!T) return; const n = lanesOf(T, z), k = () => int(0, n - 1); of([() => addLane(T, z), () => addLane(T, z, int(0, n)), () => moveLane(T, z, k(), k()), () => moveLane(T, z, k(), k()), () => removeLane(T, z), () => removeLane(T, z, k())])(); },
    paste: () => { const z = zone(), [T, c] = clip(z); if (!c) return; if (R() < 0.3) cutOnTimeline(T, { z, c }); else copyOnTimeline({ z, c }); const d = store.get('noupix.clip'), t = R() * T.length; for (let n = int(1, 3); n > 0; n--) pasteOnTimeline(line(), d, t, R() < 0.3 ? zone() : null, R() < 0.3 ? int(0, 3) : null); },
    curve: () => { const z = zone(), [T, c] = clip(z); if (c && !curve(c)) addCurve(T, z, c, { kind: 'level' }); }, key: () => { const [T, c] = clip(zone()), v = curve(c); if (v) (R() < 0.7 ? setKey(T, c, v, R() * c.dur, R(), of(['linear', 'ease', 'in', 'out', 'hold'])) : deleteKeys(T, some(v.keys, 0.4).map(k => ({ c, cv: v, k })))); }, mark: () => { const T = line(); if (T) { if ((T.markers || []).length < 6) addMarker(T, R() * T.length, of(['Drop', '']), of(['', TAGS[0]])); setTimelineLength(T, int(5, 200)); commit(); } },
    // the patch
    controller: () => { if (project.controllers.length < 3) { project.controllers.push(newController({ mode: of(['universes', 'pixels']), outputs: int(1, 8), upo: int(1, 4), pxOut: int(20, 600), startUniverse: int(0, 60), name: 'C' + int(1, 99) })); markPatch(); commit(); } }, mode: () => { const c = of(project.controllers); if (c) setCtrlMode(c, of(['universes', 'pixels', 'manual'])); }, unpatch: () => { for (const f of some(project.fixtures, 0.2)) unassign(f.id); markPatch(); commit(); },
    patch: () => { const c = of(project.controllers); if (c) { const o = int(0, c.chains.length - 1); for (const f of some(project.fixtures, 0.4)) assign(f.id, c, o); markPatch(); commit(); } }, runs: () => { const c = of(project.controllers); if (c && c.mode !== 'manual' && !few(3)) suggestRunsOn(c, project.fixtures.filter(f => f.type === 'line').slice(0, 30)); },
    undo: () => { for (let i = int(1, 3); i--;) undo(); }, redo: () => { for (let i = int(1, 3); i--;) redo(); },
  };
  const names = Object.keys(OPS);
  window.act = () => { const n = of(names); try { OPS[n](); } catch (e) { return n + ' !! ' + (e.stack || e).toString().slice(0, 300); } takeSoft(); return n; };
}"""
LOOK = r"""() => {
  const copy = window.copyOf = () => JSON.parse(JSON.stringify(project, replacer));
  const diff = window.diffOf = (a, b, at = '') => { if (a === b) return ''; if (typeof a !== typeof b || !a || !b || typeof a !== 'object') return `${at}: ${JSON.stringify(a)} | ${JSON.stringify(b)}`.slice(0, 300); for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const d = diff(a[k], b[k], at + '.' + k); if (d) return d; } return ''; };
  window.settle = () => { clk.go(1000 / project.settings.fps); tick(); tick(); };   // (the colours come a frame later: the same moment twice)
  window.HOLDS = {
    'saved and opened, the same project, word for word': () => { const a = copy(), s = JSON.stringify(a), t = JSON.stringify(hydrate(JSON.parse(s)), replacer); let i = 0; while (i < s.length && s[i] === t[i]) i++; return diff(a, JSON.parse(t)) || (i < s.length ? `in another order: ${s.slice(Math.max(0, i - 80), i + 60)} | ${t.slice(Math.max(0, i - 20), i + 60)}` : ''); },
    'no number lost': () => { const bad = [], walk = (v, at) => { if (typeof v === 'number') { if (!isFinite(v)) bad.push(at); } else if (v && typeof v === 'object') for (const k of Object.keys(v)) if (k[0] !== '_') walk(v[k], at + '.' + k); }; walk(project, ''); return bad.slice(0, 3).join(); },
    'each LED somewhere': () => { freshLayout(); const ok = (P, n) => P && P.length === n && P.every(isFinite), used = f => shows3() || project.zones.some(z => mapped(z) && placesIn(z, f) !== NO_PLACES); return project.fixtures.filter(f => !ok(f._pts, 2 * f._n) || !ok(f._at, 2 * f._n) || ((f._p3 || used(f)) && !ok(f._p3, 3 * f._n))).map(f => f.name).slice(0, 3).join(); },
  };
  // the light, the places and the addresses, against the same project opened afresh by the same clock (fades let end first)
  const lights = () => { freshLayout(); ensurePatch(); sizeContent(); renderContent(); renderContent(); buildOutput(); return project.fixtures.map(f => [f.name, Array.from(f._col), Array.from(f._at, v => Math.round(v * 100) / 100), f._patch ? [f._patch.first, f._patch.last, f._patch.overflow] : null]); };
  window.afresh = () => {
    for (const z of project.zones) { z._fade = null; z._go = null; z._lvl = null; z._stopping = null; }
    clk.go(5000); settle(); const was = project, t = clockT, a = lights();
    project = hydrate(copy()); for (const z of project.zones) { const o = was.zones.find(q => q.id === z.id); z._by = o._by; } markGeom(); markPatch(); clockT = t; const b = lights();
    project = was; markGeom(); markPatch(); lights();
    for (let i = 0; i < a.length; i++) for (const [q, what] of [[1, 'colour'], [2, 'place'], [3, 'address']]) if (JSON.stringify(a[i][q]) !== JSON.stringify(b[i][q])) return `${a[i][0]}'s ${what}`;
    return '';
  };
  // what is drawn, against the same with nothing kept (a few points may differ: an edge smoothed another way)
  window.drawn = v => {
    if (ui.view3 !== v) set3dView(v); if (ui.rightTab !== 'content') { ui.rightTab = 'content'; renderRight(); }
    const map = () => mapPrev && mapPrev.cv.isConnected && mapPrev.plan, pics = () => { drawView(); if (map()) drawMapPreview(); return [...panesShown().map(p => p.cv), ...(map() ? [mapPrev.cv] : [])].map(c => c.getContext('2d').getImageData(0, 0, c.width, c.height)); };
    pics(); pics(); const a = pics();
    for (const p of PANES) { p.pic.map = null; p.pic.still = null; p.pic.key = ''; p.glow.to = null; }
    Object.assign(dotLayers, { baseKey: '', view: null, live: new Set(), version: -1, levels: '' }); shown3 = null; Object.assign(under3, { key: '', kept: false, of: null }); if (mapPrev) mapPrev.key = ''; markGeom(); freshLayout();
    pics(); pics(); const b = pics();
    if (a.length !== b.length) return 'another number of pictures';
    return a.map((A, k) => { const B = b[k]; let n = 0; if (A.width !== B.width || A.height !== B.height) return 'another size'; for (let i = 0; i < A.data.length; i += 4) if (Math.max(Math.abs(A.data[i] - B.data[i]), Math.abs(A.data[i + 1] - B.data[i + 1]), Math.abs(A.data[i + 2] - B.data[i + 2])) > 24) n++; return n > 40 ? `picture ${k}: ${n} points` : ''; }).filter(Boolean).join();
  };
  // all the way back, and forward again (the macros and the masters are no steps: they stay where they are)
  window.andBack = () => {
    const lone = () => { const p = copy(); delete p.macros; delete p.masters; delete p.settings.master; for (const z of p.zones) delete z.macros; return p; }, seen = [lone()];
    while (hist.idx > 0) { undo(); seen.push(lone()); }
    for (let k = seen.length - 2; k >= 0; k--) { redo(); const d = diff(seen[k], lone()); if (d) return [seen.length - 1, `${k} from the last: ${d}`]; }
    return [seen.length - 1, ''];
  };
}"""
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1100, "height": 760}); pg.add_init_script(CLOCK)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    ev(LOOK); ev("() => { ticker && ticker.terminate(); clk.hold(); ui.seen3 = true; }")   # (its own frames would come in between)
    for seed in SEEDS:
        ev(DO, seed); ev("""() => { const p = blankProject('Any'); p.settings.compW = 600; p.settings.compH = 400; p.zones = [newZone({ w: 600, h: 400, layers: [newLayer('b-rainbow')] })]; olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); cueRun.clear(); samplePick.gpu = true; samplePick.at = 1e15; settle(); }""")
        found, log = {}, []
        def look(name, got):
            if got and name not in found: found[name] = f"after {log[-5:]}: {got}"
        for i in range(STEPS):
            log.append(ev("act()")); look('nothing thrown', log[-1] if '!!' in log[-1] else ''); ev("settle()")
            for name, got in ev("() => Object.entries(HOLDS).map(([name, f]) => [name, f()])"): look(name, got)
            if i % 8 == 7: look('the light, the places and the addresses as opened afresh', ev("afresh()"))
            if i % 40 == 39: look('what is drawn as with nothing kept', ' '.join(filter(None, (ev("v => drawn(v)", v) for v in (False, 'both', True)))))
        n, back = ev("andBack()"); look('undone and redone, each step as it was', back); look('no errors on the page', errs[:2])
        for name in ('nothing thrown', 'saved and opened, the same project, word for word', 'no number lost', 'each LED somewhere', 'the light, the places and the addresses as opened afresh', 'what is drawn as with nothing kept', 'undone and redone, each step as it was', 'no errors on the page'):
            check(f"{STEPS} things at random (seed {seed}, {n} steps of undo): {name}", name not in found, found.get(name))
    br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
