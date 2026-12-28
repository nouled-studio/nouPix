# 3D with everything else nouPix does, LED by LED. A rig of every kind of fixture stands in space: a cube of strips, rings one
# over the other, a turned matrix, a path, two dots and a tunable white strip, in groups, with gamma, curves, 16 bits, trims,
# RGBW, turned round, dimmed or disabled. Each show is played twice by the same held clock: on that rig, its zones mapped from
# space, and on its flat twin, the same project with each LED drawn on the canvas just where the mapping puts it and no
# mapping. What goes out must be the same, channel by channel, at every step: scenes and their fades, a cue list, a timeline
# with its lanes and keyframes, a playlist, the X-Fader, levels, macros, zones over zones, gamma and curves, every Highlight,
# content by fixture, music, touch and paint, an undo. Then: Fixture Colors and the Fixture Chase give each LED its own
# fixture's colour with any mapping, also where one stands behind another, and on the canvas where they cross; the rig changed
# while a scene or a timeline plays sends what the same project opened afresh sends; a project opened again starts from the
# beginning; a strip's locked pitch counts in space; what the 3D view shows of Highlight, the Pixel finder and an undo.
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8337
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:400] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)

# the page's clock, held and moved on by hand
CLOCK = "(() => { const real = performance.now.bind(performance); let at = null; performance.now = () => (at == null ? real() : at); window.clk = { hold() { if (at == null) at = real(); }, go(ms) { at += ms; }, free() { at = null; } }; })();"
T = r"""() => { window.T = {
  rig(map) {
    const p = blankProject('Rig'); p.settings.compW = 500; p.settings.compH = 320;
    const F = (t, o) => { const f = newFixture(t, o); p.fixtures.push(f); return f; }, G = (id, name) => p.groups.push({ id, name, open: false, tag: '' });
    G('cube', 'Cube'); G('rings', 'Rings'); G('wall', 'Wall');
    const c = [-1, 1], E = [];
    for (const a of c) for (const b of c) E.push([[-1, a, b], [1, a, b]], [[a, -1, b], [a, 1, b]], [[a, b, -1], [a, b, 1]]);
    E.forEach(([a, b], i) => F('line', { id: 'S' + i, name: 'Strip ' + i, x1: 40 + 20 * i, y1: 40, x2: 60 + 20 * i, y2: 500, pixels: 24, a3: a.map(v => v * 150), b3: b.map(v => v * 150), group: 'cube', gamma: [1, 2.2, 1.8][i % 3], dimmer: i === 3 ? 0.5 : 1, reverse: i % 4 === 1, trim: i === 5 ? [1, 0.6, 0.8, 1] : [1, 1, 1, 1], order: ['RGB', 'GRB', 'GRBW'][i % 3] }));
    for (let i = 0; i < 4; i++) F('circle', { id: 'R' + i, name: 'Ring ' + i, cx: 350 + 120 * i, cy: 200, r: 50, pixels: 20, t3: { x: 320, y: 60 * i - 90, z: 0, rx: 90, ry: 0, rz: 0 }, group: 'rings', bits: 16, curve: ['gamma', 's', 'linear', 'gamma'][i], gamma: 2.4 });
    F('matrix', { id: 'M', name: 'Panel', cx: 700, cy: 450, w: 200, h: 200, cols: 8, rows: 8, snake: true, t3: { x: -300, y: 0, z: 40, rx: 0, ry: 60, rz: 10 }, group: 'wall', gamma: 2 });
    F('path', { id: 'P', name: 'Path', pts: [100, 560, 300, 600, 500, 560], pixels: 40, p3: [-200, -160, 200, 0, 220, 260, 200, -160, 100, 300, 0, 0], group: 'wall' });
    F('dot', { id: 'D0', name: 'PAR 1', cx: 900, cy: 100, size: 30, t3: { x: 0, y: 260, z: 0, rx: 0, ry: 0, rz: 0 }, order: 'RGBW' });
    F('dot', { id: 'D1', name: 'Off', cx: 900, cy: 300, size: 30, t3: { x: 0, y: -260, z: 0, rx: 0, ry: 0, rz: 0 }, enabled: false });
    F('line', { id: 'W', name: 'Tunable', x1: 30, y1: 610, x2: 400, y2: 610, pixels: 20, order: 'WC', a3: [-150, 230, 100], b3: [150, 230, -100] });
    const lay = T.lay, sc = (id, name, layers, fade = 0.4) => ({ id, name, fade, layers }), W = p.settings.compW, H = p.settings.compH;
    const A = newZone({ id: 'A', name: 'A', w: W, h: H, through: false }), B = newZone({ id: 'B', name: 'B', w: W, h: H, opacity: 0, through: true });
    A.scenes = [sc('a1', 'Plasma', [lay('b-plasma', { speed: 0.5 })]), sc('a2', 'Rainbow', [lay('b-rainbow', { speed: 0.4 })]), sc('a3', 'Bars', [lay('b-bars', {}), lay('b-solid', { color: [1, 0.3, 0, 0.5] }, { blend: 'multiply', opacity: 0.7 })]), sc('a4', 'Solid', [lay('b-solid', { color: [0.5, 0.25, 0.75, 1] })]),
      sc('f1', 'Colours', [lay('b-plasma', { speed: 0.3 }), lay('b-fxcolors', { by: 'fixtures', colors: Object.fromEntries(p.fixtures.filter((f, i) => i % 4 !== 2).map((f, i) => [f.id, [(i % 3) / 2, (i % 5) / 4, (i % 7) / 6, i % 6 ? 1 : 0.5]])), background: [0, 0, 0, 0] })]),
      sc('f2', 'By groups', [lay('b-fxcolors', { by: 'groups', colors: { cube: [1, 0, 0, 1], rings: [0, 1, 0, 1], wall: [0, 0, 1, 1] }, background: [0.2, 0.2, 0.2, 1] })]),
      sc('f3', 'Chase', [lay('b-fxchase', { by: 'fixtures', every: 1, order: 'pingpong', mode: 'one', fade: 0.5, color: [1, 0.8, 0.2, 1], background: [0, 0, 0.1, 1] })]),
      sc('m1', 'Beat', [lay('b-beatpulse', {}), lay('b-beatsteps', {}, { opacity: 0.5 })]), sc('m2', 'Touch', [lay('b-touchblobs', {})]), sc('m3', 'Paint', [lay('b-paint', {})]), sc('m4', 'Ambilight', [lay('b-ambilight', { from: 'b-rainbow' })])];
    B.scenes = [sc('b1', 'Checker', [lay('b-checker', {})]), sc('b2', 'Half red', [lay('b-solid', { color: [1, 0, 0, 0.5] })]), sc('b3', 'Noise', [lay('b-noise', { speed: 0.6 })])];
    for (const z of [A, B]) { z.scene = z.scenes[0].id; z.layers = cloneLayers(z.scenes[0].layers); if (map !== 'layout') z.space = fixSpace({ map: map === 'view' ? 'flat' : map, axis: { flat: 'x', view: 'view' }[map] }); if (map === 'view') z.view = { yaw: -30, pitch: 20 }; }
    A.playlists = [newPlaylist({ id: 'pl', steps: [newStep('a1', 0.4, 0.1), newStep('a3', 0.5, 0.2), newStep('a2', 0.4, 0)] })];
    p.zones = [A, B];
    const act = newCueAction, clip = newClip;
    p.cueLists = [newCueList({ id: 'cl', cues: [newCue({ id: 'q1', num: '1', actions: [act('A', { scene: 'a3', level: 0.6, fade: 0.5 }), act('B', { scene: 'b1', level: 0.4, fade: 0.3 })] }),
      newCue({ id: 'q2', num: '2', actions: [act('A', { scene: 'a4', fade: 0.2 }), { zone: 'A', kind: 'param', src: 'b-solid', ctl: 'color', value: [0, 1, 0.5, 1], fade: 0.5 }], then: 'next', wait: 0.6 }),
      newCue({ id: 'q3', num: '3', actions: [act('A', { scene: 'a2', level: 1, fade: 0.3 }), act('B', { kind: 'stop', fade: 0.4, level: 0 })] })] })];
    const L = newTimeline({ id: 'tl', length: 4 }); L.lanes.A = 2;
    L.tracks.A = [clip('a1', 0, 1.4, { fadeIn: 0.3, fadeOut: 0.3 }), clip('a2', 1.4, 1.2, { fadeIn: 0.3 }), clip('a4', 0.8, 1, { lane: 1, fadeIn: 0.2, fadeOut: 0.2 })];
    L.tracks.A[0].curves = [{ id: 'k1', kind: 'level', keys: [{ t: 0.2, v: 0.3, ease: 'ease' }, { t: 0.7, v: 1, ease: 'linear' }] }];
    L.tracks.A[2].curves = [{ id: 'k2', kind: 'param', src: 'b-solid', ctl: 'color', keys: [{ t: 0.1, v: [1, 0, 0, 1], ease: 'linear' }, { t: 0.8, v: [0, 0, 1, 1], ease: 'linear' }] }];
    L.tracks.B = [clip('b3', 0.5, 1.5, { fadeIn: 0.5, fadeOut: 0.5 })]; p.timelines = [L];
    const C = newController({ id: 'c', mode: 'universes', outputs: 4, upo: 2 }); p.controllers = [C]; p.fixtures.forEach((f, i) => C.chains[i % 4].push(f.id));
    return T.copy(p);
  },
  lay: (src, params, o) => { const L = newLayer(src); L.params[src] = params; return Object.assign(L, o); },
  copy: p => JSON.parse(JSON.stringify(p, replacer)),
  // opened with everything that runs by itself at its start: the frame clock, the effects' own, fingers, paint
  load(p) {
    lastTickTook = 0; lastTick = performance.now(); olm.loadProject(T.copy(p)); project.settings.fps = 40; ui.outputMode = 'content'; ui.blackout = false; ui.sel.clear(); tempo.fixed = null; touches.clear(); paints.clear();
    T.tick(0); clockT = 100; speedClocks.clear(); ambiPast.clear(); samplePick.gpu = true; samplePick.at = 1e15; T.tick(0);
  },
  tick(ms = 25) { clk.go(ms); tick(); tick(); },   // (the colours come a frame later: the same moment twice)
  dmx: () => universes.flatMap(U => Array.from(U.data)),
  // the project as it is, each LED drawn flat where zone A's mapping puts it, no zone mapped
  flat() {
    freshLayout(); const p = T.copy(project), z = zoneById('A');
    for (const f of p.fixtures) {
      const P = placesIn(z, fxById(f.id));
      for (const k of ['a3', 'b3', 't3', 'p3', 'ctl', 'cx', 'cy', 'x1', 'x2', 'y1', 'y2']) delete f[k];
      Object.assign(f, { type: 'path', each: true, closed: false, reverse: false, pts: Array.from(P, v => Math.floor(v) + 0.5) });
    }
    for (const q of p.zones) { delete q.space; for (const sc of q.scenes) delete sc.space; }
    return p;
  },
  // a show played: what happens at each step, the channels after it
  play(p, show, n) { T.load(p); const out = []; for (let i = 0; i < n; i++) { if (show[i]) (0, eval)(show[i]); if (tempo.fixed != null) tempo.fixed = i * 0.17; T.tick(); out.push(T.dmx()); } return out; },
  both(p, flat, show, n) {
    const a = T.play(p, show, n), b = T.play(flat, show, n), seen = new Set(); let off = 0, at = null, moves = 0;
    a.forEach((A, i) => { A.forEach((v, k) => { if (v !== b[i][k]) { off++; at = at || [i, k, v, b[i][k]]; } seen.add(v); }); if (i && A.some((v, k) => v !== a[i - 1][k])) moves++; });
    return { off, at, values: seen.size, moves, of: n };
  },
  // the LEDs that don't show the colour their fixture should, of those a zone lights (drawn off the canvas, with no mapping: none)
  wrong(want) { let n = 0, all = 0; for (const f of project.fixtures) { const w = want(f), P = f._pts; for (let i = 0; i < f._n; i++) { if (!mapped() && !(P[2 * i] >= 0 && P[2 * i + 1] >= 0 && P[2 * i] < project.settings.compW && P[2 * i + 1] < project.settings.compH)) continue; all++; if (w.some((v, q) => Math.abs(Math.round(v * 255) - f._col[3 * i + q]) > 2)) n++; } } return [n, all]; },
}; }"""
Z = "const A = zoneById('A'), B = zoneById('B'), S = id => project.zones.flatMap(z => z.scenes).find(s => s.id === id), L = project.cueLists[0], TL = project.timelines[0];"
SHOWS = {   # what happens at which step, how many steps, how many of them change what goes out at least
  'scenes with fades, one cut into another': ({4: "goScene(A, S('a2'))", 12: "goScene(A, S('a3'))", 18: "goScene(A, S('a1'))", 30: "goScene(A, S('a4'), true)"}, 45, 20),
  'a cue list: scenes, levels, a control, one going by itself, a stop': ({2: "cueGo(L)", 26: "cueGo(L)", 80: "cueBack(L)"}, 100, 60),
  'a timeline: lanes, crossfades, keyframes, a seek': ({1: "tlPlay(TL)", 90: "tlSeek(TL, 0.9)", 130: "tlStop(TL)"}, 140, 100),
  'a playlist': ({2: "playPlaylist(A, 'pl')", 60: "stepPlaylist(A, 1)", 75: "pausePlaylist(A)"}, 90, 60),
  'the X-Fader: mix, dip, cut': ({1: "B.opacity = 1; Object.assign(project.xfade, { a: 'A', b: 'B', on: true, mode: 'mix' }); setXfade(0.3)", 8: "setXfade(0.8)", 14: "project.xfade.mode = 'dip'; setXfade(0.4)", 20: "project.xfade.mode = 'cut'; setXfade(0.6)", 26: "project.xfade.on = false"}, 32, 12),
  'levels: group dimmers, a zone, the master, blackout, a fixture off': ({2: "setGroupLevel(groupById('cube'), 0.4)", 6: "setGroupLevel(groupById('rings'), 0.7)", 10: "setZoneOpacity(A, 0.5)", 14: "project.settings.master = 0.6", 18: "toggleBlackout()", 21: "toggleBlackout()", 24: "fxById('M').enabled = false; fxById('S0').dimmer = 0.2"}, 30, 20),
  'macros: speed, intensity, saturation, colours, one zone': ({2: "setMacro('speed', { on: true, v: 0.9 })", 8: "setMacro('intensity', { on: true, v: 0.5 })", 14: "setMacro('saturation', { on: true, v: 0.3 })", 20: "goScene(A, S('a4'), true); setMacro('color1', { on: true, h: 200, s: 1, v: 1 })", 26: "setMacro('intensity', { v: 1 }, 'A')"}, 34, 15),
  'a see-through zone over the other': ({2: "goScene(B, S('b2'), true); setZoneOpacity(B, 1)", 8: "setZoneOpacity(B, 0.5)", 14: "B.through = false", 20: "goScene(B, S('b3'))"}, 40, 25),
  'gamma, curves and 16 bits changed as it plays': ({3: "fxById('S0').gamma = 2.8; fxById('M').gamma = 1", 8: "fxById('R0').curve = 's'; fxById('R2').curve = 'gamma'; fxById('R2').gamma = 2.8", 14: "fxById('S1').bits = 16; fxById('S1').curve = 'gamma'; markPatch()"}, 24, 15),
  'every Highlight': ({2: "ui.outputMode = 'trace'", 10: "ui.outputMode = 'run'", 20: "ui.outputMode = 'flood'", 24: "ui.outputMode = 'color'", 28: "ui.sel = new Set(['S1', 'R2']); ui.outputMode = 'spot'", 32: "ui.outputMode = 'pixel'; ui.pickPx = { fid: 'M', i: 5 }", 36: "ui.pickPx = null; ui.sel.clear(); ui.outputMode = 'content'"}, 42, 15),
  'content by fixture: over other content, by groups, a chase, fades between them': ({1: "tempo.fixed = 0; goScene(A, S('f1'), true)", 8: "goScene(A, S('f2'))", 24: "goScene(A, S('a2'))", 30: "goScene(A, S('f3'))", 60: "goScene(A, S('a1'))", 80: "tempo.fixed = null"}, 82, 50),
  'the beat, a finger, a brush, an Ambilight': ({1: "tempo.fixed = 0; goScene(A, S('m1'), true)", 14: "goScene(A, S('m4'), true)", 22: "goScene(A, S('m2'), true); touchInput('A', [[1, 0.4, 0.5]], 'x')", 24: "touchInput('A', [[1, 0.6, 0.5]], 'x')", 26: "touchInput('A', [[1, 0.7, 0.3]], 'x')", 32: "goScene(A, S('m3'), true); paintInput('A', { b: { c: '#ff8800', k: 'glow', s: 4 }, f: [[1, true, [0.1, 0.2, 0.9, 0.8]]] }, 'y')", 40: "tempo.fixed = null; paintInput('A', { clear: 1 }, 'y')"}, 44, 20),
  'an undo and a redo': ({2: "goScene(A, S('a2'), true); commit()", 10: "A.layers[0].opacity = 0.4; commit()", 16: "undo()", 22: "redo()"}, 28, 15),
}
FULL = 'view'   # (Flat from a point of view) every show; with the other mappings, those that change what the LEDs take the most
MAPS = {'flat': ['a timeline', 'content by fixture'], 'cylinder': ['a playlist', 'the X-Fader'], 'sphere': ['a see-through', 'levels'], 'unroll': ['a cue list', 'content by fixture'], 'layout': ['content by fixture', 'an undo']}

bridge = start_bridge(PORT)
errs = []
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); ctx = br.new_context(viewport={"width": 1280, "height": 800}); ctx.add_init_script(CLOCK); pg = ctx.new_page()
    pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    ev(T); ev("() => { ui.seen3 = true; clk.hold(); ticker.terminate(); ticker = { postMessage() {} }; }")   # (the frames are the test's own)

    # ---- 1. the same show on the rig in space and on its flat twin
    for m, only in [(FULL, None), *MAPS.items()]:
        ev("m => { T.p3 = T.rig(m); T.load(T.p3); T.p2 = T.flat(); }", m)
        for name, (show, n, least) in SHOWS.items():
            if only is not None and not any(name.startswith(o) for o in only): continue
            r = ev("([show, n]) => T.both(T.p3, T.p2, show, n)", [{str(k): "(() => { %s %s; })()" % (Z, js) for k, js in show.items()}, n])
            check(f"{m}: {name}", r['off'] == 0 and r['moves'] >= least and r['values'] > 8, r)

    # ---- 2. content by fixture: each LED its own fixture's colour, however the mapping lays them over each other
    ev("""() => { T.colours = Object.fromEntries(T.rig('layout').fixtures.map((f, i) => [f.id, [((i * 5) % 12) / 11, ((i * 7) % 12) / 11, ((i * 11) % 12) / 11, 1]]));
      T.byFixture = (map, axis, layers, z = 'A') => { const p = T.rig('layout'); p.zones[0].layers = []; p.zones[0].scene = null; T.load(p); setSpace({ map, axis }, zoneById(z)); zoneById(z).layers = layers; T.tick(); T.tick(); }; }""")
    for m, axis in (('layout', 'z'), ('flat', 'z'), ('flat', 'x'), ('flat', 'y'), ('flat', 'view'), ('cylinder', 'y'), ('sphere', 'y'), ('unroll', 'y')):
        r = ev("([m, a]) => { T.byFixture(m, a, [T.lay('b-fxcolors', { by: 'fixtures', colors: T.colours, background: [0, 0, 0, 1] })]); return T.wrong(f => T.colours[f.id].slice(0, 3)); }", [m, axis])
        c = ev("""([m, a]) => { tempo.fixed = 0; const bad = []; T.byFixture(m, a, [T.lay('b-fxchase', { by: 'fixtures', every: 1, order: 'forward', mode: 'one', fade: 0, color: [1, 0.5, 0, 1], background: [0, 0, 1, 1] })]);
          const steps = chaseSteps({ by: 'fixtures', skip: [] }, zoneById('A')); for (const k of [0, 5, 13, 18]) { tempo.fixed = k; T.tick(); T.tick(); const on = steps[k % steps.length].fx[0], w = T.wrong(f => (f === on ? [1, 0.5, 0] : [0, 0, 1])); if (w[0]) bad.push([k, ...w]); } tempo.fixed = null; return bad; }""", [m, axis])
        check(f"{m}{' ' + axis.upper() if m == 'flat' else ''}: Fixture Colors gives every LED its own fixture's colour, the Chase lights only the step's", r[0] == 0 and r[1] > 200 and c == [], [r, c])
    r = ev("""() => { const p = blankProject('Flat'); p.fixtures = [newFixture('dot', { id: 'P', cx: 300, cy: 300, size: 200 }), newFixture('line', { id: 'L', x1: 180, y1: 290, x2: 420, y2: 310, pixels: 40 }), newFixture('line', { id: 'X', x1: 300, y1: 100, x2: 300, y2: 500, pixels: 60 })];
      const c = { P: [1, 0, 0, 1], L: [0, 1, 0, 1], X: [0, 0, 1, 1] }; p.zones[0].layers = [T.lay('b-fxcolors', { by: 'fixtures', colors: c, background: [0, 0, 0, 1] })]; T.load(p); T.tick(); return [T.wrong(f => c[f.id].slice(0, 3)), mapped()]; }""")
    check("on the canvas, without a mapping: strips crossing and one over a big Dot, each its own colour", r == [[0, 101], False], r)
    r = ev("""() => { const c = Object.assign({}, T.colours); delete c.S2; T.byFixture('flat', 'z', [T.lay('b-solid', { color: [0.2, 0.4, 0.6, 1] }), T.lay('b-fxcolors', { by: 'fixtures', colors: c, background: [0, 0, 0, 0] })]); return T.wrong(f => (c[f.id] || [0.2, 0.4, 0.6]).slice(0, 3)); }""")
    check("a fixture with no colour shows the layer below, also behind one that has", r[0] == 0, r)
    r = ev("""() => { T.byFixture('flat', 'z', [T.lay('b-fxcolors', { by: 'fixtures', colors: T.colours, background: [0, 0, 0, 1] })]); const L = zoneById('A').layers[0], a = renderSource(srcById(L.src), L, 500, 320, zoneById('A')), was = dotPics.get(L).lit;
      T.tick(); T.tick(); const kept = dotPics.get(L).lit === was && renderSource(srcById(L.src), L, 500, 320, zoneById('A')) === a; L.params[L.src].colors.S0 = [1, 1, 1, 1]; T.tick(); T.tick(); return [kept, dotPics.get(L).lit !== was, T.wrong(f => (f.id === 'S0' ? [1, 1, 1] : T.colours[f.id].slice(0, 3)))[0]]; }""")
    check("a look that stays is drawn once, one colour changed draws it again", r == [True, True, 0], r)

    # ---- 3. the rig changed while a scene or a timeline plays: what is sent then, as the same project opened afresh sends it
    ev(r"""() => {
      T.still = p => { const st = (id, layers) => ({ id, name: id, fade: 0.2, layers }), A = p.zones[0], bars = () => T.lay('b-bars', { speed: 0 });
        A.scenes = [st('a1', [bars()]), st('a2', [bars(), T.lay('b-fxcolors', { by: 'fixtures', colors: Object.fromEntries(p.fixtures.map((f, i) => [f.id, [(i % 3) / 2, (i % 5) / 4, (i % 7) / 6, i % 6 ? 1 : 0.5]])), background: [0, 0, 0.2, 0.5] })])]; A.playlists = []; A.scene = 'a1'; A.layers = cloneLayers(A.scenes[0].layers);
        const L = p.timelines[0]; L.tracks.A = [newClip('a1', 0, 1), newClip('a2', 1, 2, { fadeIn: 0.2, fadeOut: 0 })]; L.tracks.B = []; return T.copy(p); };
      T.changed = (map, how, js) => { T.load(T.still(T.rig(map))); hist.stack.length = 0; hist.idx = -1; commit(); const TL = project.timelines[0];
        if (how === 'timeline') { tlPlay(TL); for (let i = 0; i < 60; i++) T.tick(); } else { goScene(zoneById('A'), zoneById('A').scenes[1], true); for (let i = 0; i < 4; i++) T.tick(); }
        (0, eval)(js); T.tick(); T.tick(); if (how === 'timeline') tlPause(); T.tick();
        const was = T.dmx(), p = T.copy(project), pos = tl.pos; T.load(p); if (how === 'timeline') { tlSeek(project.timelines[0], pos); T.tick(); } T.tick(); const now = T.dmx();
        return { off: was.length === now.length ? was.filter((v, i) => v !== now[i]).length : 'length', lit: was.filter(v => v).length }; }; }""")
    CHANGES = {
      'a strip moved in space': "move3(fxById('S2'), [40, 10, -30]); markGeom(); commit()", 'a ring turned': "turn3(fxById('R1'), 'x', 30, [320, -30, 0]); markGeom(); commit()",
      'one drawn elsewhere on the canvas': "Object.assign(fxById('S4'), { x1: 200, y1: 100, x2: 260, y2: 180 }); markGeom(); commit()", 'one deleted': "ui.sel = new Set(['S6']); deleteSel()",
      'a group duplicated': "ui.sel = new Set(project.fixtures.filter(f => f.group === 'rings').map(f => f.id)); duplicateSel()", 'an undo': "move3(fxById('S3'), [50, 0, 0]); markGeom(); commit(); T.tick(); undo()",
      'more pixels on one': "fxById('S1').pixels = 40; markGeom(); commit()", 'its mapping': "(z => { setSpace({ map: 'cylinder' }, z); for (const sc of z.scenes) keepSpace(z, sc); commit(); })(zoneById('A'))", 'its zone smaller': "Object.assign(zoneById('A'), { x: 40, y: 20, w: 300, h: 260 }); commit()",
      'its zone duplicated': "duplicateZone(zoneById('A'))", 'one locked, one off, a group dimmed': "fxById('S0').locked = true; fxById('S8').enabled = false; setGroupLevel(groupById('cube'), 0.6); commit()",
      'a group taken apart': "ui.sel = new Set(project.fixtures.filter(f => f.group === 'cube').map(f => f.id)); ungroupSel()", 'the canvas half as large': "scaleCanvas(0.5)", 'all flat again': "ui.sel = new Set(project.fixtures.map(f => f.id)); layFlatSel()",
    }
    for how in ('scene', 'timeline'):
        bad = [(n, r) for n, js in CHANGES.items() for r in [ev("([h, js]) => T.changed('view', h, js)", [how, js])] if r['off'] != 0 or r['lit'] < 50]
        check(f"changed while a {how} plays ({', '.join(CHANGES)}): as opened afresh", not bad, bad)

    # ---- 4. a project opened again: nothing of what played goes on
    r = ev("""() => { const p = T.rig('view'); T.load(p); const L = () => project.cueLists[0]; cueGo(L()); T.tick(); cueGo(L()); T.tick(); tlPlay(project.timelines[0]); for (let i = 0; i < 20; i++) T.tick(); const was = [cueProgress(L()).cur.id, tl.playing, !!cueState(L()).auto];
      T.load(p); for (let i = 0; i < 40; i++) T.tick(); const P = cueProgress(L()); return [was, P.cur ? P.cur.id : null, P.standby.id, tl.playing, tl.id, zoneById('A').scene]; }""")
    check("opened again: its cue lists from the first cue, none going by itself, its timeline stopped", r == [['q2', True, True], None, 'q1', False, None, 'a1'], r)

    # ---- 5. a strip's pitch locked, once it is in space
    ev("""() => { clk.free(); ticker = null; startClock(); olm.loadProject(JSON.parse(JSON.stringify(blankProject('P'), replacer))); project.fixtures.push(newFixture('line', { id: 'L', name: 'Strip', x1: 200, y1: 300, x2: 500, y2: 300, pixels: 31 })); markGeom(); commit(); ui.sel = new Set(['L']); onSelection(); setPitchLock(fxById('L'), true); showRight(true); ui.rightTab = 'inspector'; set3dView(true); move3Sel([0, 100, 0]); commit(); renderRight(); }""")
    w = lambda ms=150: pg.wait_for_timeout(ms); lab = lambda t: pg.locator(f'#rightBody input[aria-label="{t}"]')
    st = lambda: ev("() => { rebuildGeometry(); const f = fxById('L'), L = f.a3 ? v3.far(f.a3, f.b3) : fixtureLength(f); return [f._n, +L.toFixed(1), +(L / (f._n - 1)).toFixed(2), +fixtureLength(f).toFixed(1)]; }")
    def typ(t, v): i = lab(t); i.fill(str(v)); i.press('Enter'); w()
    w(300); typ('Length in space', 450); a = st(); typ('Pixels', 61); b = st(); typ('Pitch', 5); c = st()
    check("locked at 10: longer in space, more pixels; more pixels, longer; another pitch, as many of them", a == [46, 450, 10, 300] and b == [61, 600, 10, 300] and c == [61, 300, 5, 300], [a, b, c])
    typ('End Z', 200); d = st(); check("its end typed: a whole number of pixels there, what the Inspector shows with it", d == [73, 360, 5, 300] and [lab('Pixels').input_value(), lab('Length in space').input_value(), lab('Pitch').input_value()] == ['73', '360', '5'], d)
    ev("() => { Object.assign(cam3(), { yaw: 0, pitch: 0, deep: 1 }); fit3d(); }"); w(300); hd = ev("() => { const b = cv.getBoundingClientRect(), h = handles3.find(h => h.kind === 'end' && h.k === 'b3'); return [b.left + h.x, b.top + h.y]; }"); h0 = ev("hist.idx")
    pg.mouse.move(*hd); pg.mouse.down(); pg.mouse.move(hd[0] - 60, hd[1] - 20, steps=5); w(80); live = st(); pg.mouse.up(); w(); e = st(); check("its end dragged in the 3D view: pixels come off as it shortens, one step of undo", live[0] < 73 and e[2] == 5 and e[0] == live[0] and ev("hist.idx") == h0 + 1, [live, e]); ev("undo()"); w()
    ev("set3dView(false)"); w(); typ('Length', 120); f = st(); check("on the canvas its drawing is only a drawing: shorter there, as many pixels, its Pitch the one in space", f == [73, 360, 5, 120] and lab('Pitch').input_value() == '5', f)
    ev("set3dView(true)"); w(); pg.locator('#rightBody button', has_text='Flat').first.click(); w(); g = st(); check("laid flat again: as many as its drawing takes", g[0] == 25 and g[2] == 5, g)

    # ---- 6. the 3D view: Highlight, the Pixel finder, the camera on an undo
    ev("() => { olm.loadProject(JSON.parse(JSON.stringify(blankProject('Q'), replacer))); set3dView(true); addShape('cube', { w: 300, h: 300, d: 300, px: 20 }); ui.sel.clear(); onSelection(); }"); w(300)
    lit = lambda: ev("() => project.fixtures.reduce((n, f) => { for (let i = 0; i < f._n; i++) if (f._disp[3 * i] + f._disp[3 * i + 1] + f._disp[3 * i + 2]) n++; return n; }, 0)")
    ev("setHighlight(true, 'pixel')"); w(200); p = ev("() => { const s = pick3[pick3.length - 1], b = cv.getBoundingClientRect(); return [s.f.id, b.left + s.sp[10], b.top + s.sp[11]]; }")
    pg.mouse.click(p[1], p[2]); w(150); a = [ev("[ui.pickPx.fid, ui.pickPx.i]"), lit()]; pg.keyboard.press('ArrowRight'); pg.keyboard.press('ArrowRight'); w(150); b = [ev("[ui.pickPx.fid, ui.pickPx.i]"), lit()]
    check("the Pixel finder in the 3D view: the LED clicked lights alone, → steps along, said in one message at a time", a == [[p[0], 5], 1] and b == [[p[0], 7], 1] and pg.locator('.toast', has_text='pixel 8 of 20').count() == 1 and pg.locator('.toast', has_text='pixel 6 of 20').count() == 0, [a, b])
    ev("setHighlight(false)"); w(200)
    ev("() => { const L = newLayer('b-fxcolors'); project.zones[0].layers = [L]; ui.layer = L.id; ui.rightTab = 'content'; commit(); renderRight(); }"); w(); at = lambda n: ev("n => { drawView(); const s = pick3.find(s => s.f.name === n), b = cv.getBoundingClientRect(); return [b.left + s.sp[16], b.top + s.sp[17]]; }", n)
    pg.mouse.dblclick(*at('Front left post')); w(200); pg.keyboard.down('Shift'); pg.mouse.click(*at('Top front')); pg.keyboard.up('Shift'); w(200); got = [ev("[...ui.sel].map(id => fxById(id).name)"), ev("ui.rightTab"), pg.locator('#rightBody .row', has_text='Selected (2)').count()]
    check("with Fixture Colors open, strips picked out of their group in the 3D view are there to be coloured", got == [['Front left post', 'Top front'], 'content', 1], got); ev("ui.sel.clear(); onSelection()")
    cam = "() => { const C = cam3(); return [C.yaw, C.pitch, Math.round(C.dist), ...C.t.map(Math.round)]; }"; ev("() => { Object.assign(cam3(), { yaw: 10, dist: 900, t: [50, 20, 0] }); redrawStage(); }"); w(); c0 = ev(cam)
    ev("() => { ui.sel = new Set([project.fixtures[0].id]); onSelection(); deleteSel(); }"); w(); ev("undo()"); w(); c1 = [ev(cam), ev("project.fixtures.length")]; ev("duplicateSel()"); w(); c2 = ev(cam); ev("undo(); redo()"); w(); c3 = ev(cam)
    check("an undo, and a copy that is in view, leave the camera where it is", c1 == [c0, 12] and c2 == c0 and c3 == c0, [c0, c1, c2, c3])
    ev("() => { cam3().dist = 120; redrawStage(); }"); w(); ev("() => { ui.sel = new Set(project.fixtures.map(f => f.id)); duplicateSel(); }"); w(); check("a copy out of view is brought into it", ev("cam3().dist") > 500, ev(cam))
    ev("addShape('column', {})"); w(); check("a shape added: the rig in view with it", ev("() => project.fixtures.every(f => { const M = camM(cam3()); for (let i = 0; i < f._p3.length; i += 3) { const [x, y] = proj3(cam3(), M, f._p3.slice(i, i + 3)); if (x < 0 || y < 0 || x > VW || y > VH) return false; } return true; })"))
    br.close()
finally:
    bridge.terminate()
check("no page errors", not errs, errs[:4])
print("FAILED:", ", ".join(fails) if fails else "none")
