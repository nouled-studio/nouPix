# What fades out keeps moving, LED by LED, with the clock held by hand: one content into another (its light is what it would show by itself at
# that moment, less and less of it); another picked while the first fade is still on its way (both go on moving as they go, the first gone
# when it was to be, the second from as much as it showed, nothing stops nor jumps), and back to the first; many in a row; the same
# effect at another speed, each at its own; a zone stopped and a content picked by hand with macros moved (no flash); a zone with a
# mapping and one over another; a video that plays until it is gone; an undo on the way; and one fade alone, the same bytes as before.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8371
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:700] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)
CLOCK = "(() => { const real = performance.now.bind(performance); let at = null; performance.now = () => (at == null ? real() : at); window.clk = { hold() { if (at == null) at = real(); }, go(ms) { at += ms; } }; })();"
F = r"""() => { window.F = {
  lay: (src, params = {}, o = {}) => Object.assign(newLayer(src), { id: 'l-' + src, params: { [src]: params } }, o),
  rig(layers, more = () => {}) {
    const p = blankProject('Fades'); Object.assign(p.settings, { transition: 2, fade: 2, sceneShots: false, compW: 330, compH: 200 });   // (small, so its many frames take little)
    for (let i = 0; i < 16; i++) p.fixtures.push(newFixture('line', { id: 'S' + i, x1: 15 + 20 * i, y1: 5, x2: 15 + 20 * i, y2: 195, pixels: 50 }));
    Object.assign(p.zones[0], { id: 'z', name: 'Zone 1', w: 330, h: 200, layers }); more(p); olm.loadProject(JSON.parse(JSON.stringify(p, replacer)));
    Object.assign(ui, { zone: 'z', layer: layers[0] && layers[0].id, outputMode: 'content', blackout: false }); samplePick.gpu = true; samplePick.at = 1e15; F.go(100);
  },
  go(ms = 50) { clk.go(ms); tick(); tick(); },   // (the colours come a frame later: the same moment twice)
  run(ms) { for (let i = Math.round(ms / 50); i > 0; i--) F.go(); },
  light: () => project.fixtures.flatMap(f => Array.from(f._col)),
  // what a content shows by itself at this very moment, in the zone as it is
  alone(layers, follows) { const z = zoneById('z'), was = [z.layers, z._fade, z.scene]; z.layers = layers; z._fade = null; if (follows === false) z.scene = null; tick(); tick(); const A = F.light(); [z.layers, z._fade, z.scene] = was; tick(); tick(); return A; },
  far: (A, B) => { let d = 0; for (let i = 0; i < A.length; i++) d = Math.max(d, Math.abs(A[i] - B[i])); return Math.round(d * 10) / 10; },
  mix: (...parts) => { const out = new Float64Array(parts[0][1].length); for (const [k, A] of parts) for (let i = 0; i < out.length; i++) out[i] += k * A[i]; return Array.from(out); },
  sum: A => A.reduce((a, v) => a + v, 0) / A.length, at: () => { const f = zoneById('z')._fade; return f ? Math.min(1, (clockT - f.start) / f.dur) : 1; },
  put(layers) { const z = zoneById('z'); startFade(z, 2); z.layers = layers; syncMedia(); },
}; }"""
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); ctx = br.new_context(viewport={"width": 1440, "height": 900}); ctx.add_init_script(CLOCK); pg = ctx.new_page(); pg.set_default_timeout(6000)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
    ev(F); ev("() => { clk.hold(); ticker.terminate(); ticker = { postMessage() {} }; }")   # (the frames are the test's own)
    RAIN, BARS, BLACK = "F.lay('b-rain', { speed: 1.5, density: 1 })", "F.lay('b-bars', { speed: 1, color: [1, 0.3, 0, 1] })", "F.lay('b-solid', { color: [0, 0, 0, 1] })"

    # ---- 1. one content into another
    r = ev(f"""() => {{ const R = [{RAIN}], out = []; F.rig(R); F.run(500); const first = F.alone(R); loadSource('b-solid'); zoneById('z').layers[0].params['b-solid'] = {{ color: [0, 0, 0, 1] }};
      for (let k = 0; k < 7; k++) {{ F.run(250); const L = F.light(), now = F.alone([{RAIN}]), t = F.at(); out.push([F.far(L, F.mix([1 - t, now])), F.far(now, first)]); }} F.run(300); return [out, zoneById('z')._fade, F.sum(F.light())]; }}""")
    check("a content picked: the rain goes on falling as it goes, each LED what the rain by itself shows then, less and less of it", all(a <= 3 and b > 60 for a, b in r[0]) and len(r[0]) == 7 and r[1] is None and r[2] == 0, r)

    # ---- 2. another picked with the first still on its way
    r = ev(f"""() => {{ const R = [{RAIN}], B = [{BARS}], K = [{BLACK}], out = []; F.rig(R); F.run(500); F.put(B); F.run(800); const before = F.light(), t1 = F.at(); F.put(K); tick(); tick(); const after = F.light();
      for (let k = 0; k < 6; k++) {{ const r0 = F.alone([{RAIN}]), b0 = F.alone([{BARS}]); F.run(250); const t = F.at(), r1 = F.alone([{RAIN}]), b1 = F.alone([{BARS}]); out.push([F.far(F.light(), F.mix([Math.max(0, 1 - t1 - t), r1], [(1 - t) * t1, b1])), F.far(r0, r1), F.far(b0, b1)]); }}
      return [F.far(before, after), t1, out, F.sum(before)]; }}""")
    check("another picked before that: at that moment, the same light", r[0] <= 1 and abs(r[1] - .4) < .01 and r[3] > 20, r)
    check("then both go on moving as they go out: the rain gone when it was to be, the bars from as much as they showed", all(a <= 4 and b > 60 and c > 60 for a, b, c in r[2]), r[2])
    r = ev(f"""() => {{ const out = []; F.rig([{RAIN}]); F.run(500); F.put([{BARS}]); F.run(1000); const t1 = F.at(); F.put([{RAIN}]);
      for (let k = 0; k < 7; k++) {{ F.run(250); const t = F.at(); out.push(F.far(F.light(), F.mix([1 - t1 * (1 - t), F.alone([{RAIN}])], [t1 * (1 - t), F.alone([{BARS}])]))); }} return [out, zoneById('z')._fade.from.length]; }}""")
    check("back to the first one halfway: the rain, which never stopped, comes back up", all(a <= 4 for a in r[0]) and r[1] == 2, r)

    # ---- 3. many in a row
    r = ev(f"""() => {{ const srcs = ['b-plasma', 'b-solid', 'b-bars', 'b-rainbow', 'b-gradient', 'b-rain', 'b-solid', 'b-checker'], jumps = []; let most = 0; F.rig([{RAIN}]); F.run(500);
      for (const s of srcs) {{ F.run(200); const a = F.sum(F.light()); F.put([F.lay(s)]); tick(); tick(); jumps.push(Math.round(Math.abs(F.sum(F.light()) - a) * 10) / 10); most = Math.max(most, zoneById('z')._fade.from.length); }}
      const last = zoneById('z').layers; F.run(350); const n = zoneById('z')._fade.from.filter(o => stillOut(o) > 0).length; F.run(1800); return [most, jumps, n, zoneById('z')._fade, F.far(F.light(), F.alone(last))]; }}""")
    check("eight in a row, five a second: no jump in the light, a few drawn at once and three once it settles, and the last one there at the end", r[0] <= 6 and max(r[1]) <= .6 and r[2] <= 3 and r[3] is None and r[4] == 0, r)
    r = ev(f"() => {{ F.rig([{RAIN}]); F.run(500); F.put([{BARS}]); F.put([{BLACK}]); const a = zoneById('z')._fade.from.map(o => o.layers[0].src); F.run(300); F.put([]); F.put([{BARS}]); return [a, zoneById('z')._fade.from.map(o => o.layers.map(L => L.src).join())]; }}")
    check("two picked at the same moment: the one never seen isn't drawn", r == [['b-rain'], ['b-rain', 'b-solid']], r)

    # ---- 4. the same effect at another speed; the macros
    r = ev(f"""() => {{ const slow = () => [F.lay('b-bars', {{ speed: 0, color: [0, 0, 1, 1] }})], fast = () => [F.lay('b-bars', {{ speed: 1, color: [1, 0, 0, 1] }})], red = A => A.filter((_, i) => i % 3 === 0), blue = A => A.filter((_, i) => i % 3 === 2), out = []; F.rig(fast()); F.run(500); F.put(slow()); F.run(100);
      let a = F.light(); for (let k = 0; k < 5; k++) {{ F.run(150); const b = F.light(), up = A => {{ const m = Math.max(...A); return A.map(v => Math.round(v / m * 255)); }}; out.push([F.far(up(red(a)), up(red(b))), F.far(up(blue(a)), up(blue(b)))]); a = b; }} return out; }}""")
    check("the same effect, still in what comes in: what goes out keeps its own speed, and what comes in stays still", all(x > 60 and y <= 12 for x, y in r), r)
    MAC = "p => { p.zones[0].scenes = [{ id: 's1', name: 'One', fade: 2, layers: [%s] }, { id: 's2', name: 'Two', fade: 2, layers: [%s] }]; p.zones[0].scene = 's1'; }"
    r = ev(f"""() => {{ F.rig([{BARS}], {MAC % (BARS, RAIN)}); setMacro('intensity', {{ v: 0.4 }}); setMacro('speed', {{ v: 2 }}); F.run(500); const z = zoneById('z'), a = F.sum(F.light()); stopZone(z); tick(); tick(); const b = F.sum(F.light()); F.run(500); const c = F.sum(F.light());
      return [a, b, c, zoneFollows(z)]; }}""")
    check("a zone stopped, Intensity at 40%: from there down to black, no flash", r[0] > 5 and abs(r[1] - r[0]) < .5 and r[2] < r[0] and r[3] is False, r)
    r = ev(f"""() => {{ F.rig([{BARS}], p => {{ p.zones[0].scenes = [{{ id: 's2', name: 'Two', fade: 2, layers: [{BLACK}] }}]; }}); setMacro('intensity', {{ v: 0.3 }}); F.run(500); const z = zoneById('z'), a = F.sum(F.light()); goScene(z, z.scenes[0]); tick(); tick(); return [a, F.sum(F.light()), zoneFollows(z)]; }}""")
    check("a scene picked over content that was in none, which the macros leave alone: no dip either", r[0] > 10 and abs(r[1] - r[0]) < .5 and r[2] is True, r)

    # ---- 5. a mapping, zones over zones, a video, an undo
    r = ev(f"""() => {{ const out = []; F.rig([{RAIN}], p => {{ p.fixtures.forEach((f, i) => {{ const a = i / 16 * 2 * Math.PI; f.a3 = [200 * Math.sin(a), 200, 200 * Math.cos(a)]; f.b3 = [200 * Math.sin(a), -200, 200 * Math.cos(a)]; }}); p.zones[0].space = {{ map: 'cylinder' }}; }}); F.run(500); F.put([{BARS}]); F.run(600); const t1 = F.at(); F.put([{BLACK}]);
      for (let k = 0; k < 4; k++) {{ F.run(250); const t = F.at(); out.push(F.far(F.light(), F.mix([Math.max(0, 1 - t1 - t), F.alone([{RAIN}])], [(1 - t) * t1, F.alone([{BARS}])]))); }} return [out, mapped()]; }}""")
    check("the same in a zone with a mapping", all(a <= 4 for a in r[0]) and r[1] is True, r)
    r = ev(f"""() => {{ F.rig([{RAIN}], p => {{ p.zones.unshift(newZone({{ id: 'u', name: 'Under', w: 330, h: 200, layers: [F.lay('b-solid', {{ color: [0, 0.5, 0, 1] }}, {{ id: 'under' }})] }})); p.zones[1].through = true; }}); F.run(500); const see = () => [F.lay('b-solid', {{ color: [1, 0, 0, 0.5] }})]; F.put(see()); F.run(1000); const a = F.light(); F.put([]); tick(); tick(); const b = F.light(); F.run(2100); const c = F.light();
      return [F.far(a, b), [...new Set(c)].sort((x, y) => x - y)]; }}""")
    check("see-through over another zone, interrupted: the same light at that moment, and the zone below at the end", r[0] <= 1 and len(r[1]) == 2 and r[1][0] == 0 and 126 <= r[1][1] <= 129, r)
    r = ev(f"""() => {{ F.rig([F.lay('vid'), {RAIN}], p => p.sources.push({{ id: 'vid', kind: 'video', name: 'Clip' }})); const el = document.createElement('video'), said = []; let on = true; Object.defineProperty(el, 'paused', {{ get: () => !on }}); el.play = () => {{ on = true; return Promise.resolve(); }}; el.pause = () => {{ on = false; }};
      mediaEls.set('vid', el); syncMedia(); said.push(on); F.put([{BARS}]); said.push(on); F.run(600); F.put([{BLACK}]); syncMedia(); said.push(on); F.run(2100); said.push(on); mediaEls.delete('vid'); return said; }}""")
    check("a video goes on playing until it is gone", r == [True, True, True, False], r)
    r = ev(f"""() => {{ F.rig([{RAIN}], {MAC % (RAIN, BARS)}); const z = zoneById('z'); commit(); goScene(z, z.scenes[1]); F.run(600); goScene(z, z.scenes[0]); F.run(300); commit(); const f = project.fixtures[0]; f.name = 'Other'; commit(); const a = F.light(), n = zoneById('z')._fade.from.length; undo(); tick(); tick(); const b = F.light(); return [F.far(a, b), n, (zoneById('z')._fade || {{ from: [] }}).from.length, project.fixtures[0].name]; }}""")
    check("an undo of something else on the way: the fade goes on", r[0] <= 1 and r[1] == r[2] == 2 and r[3] != 'Other', r)
    check("nothing of it is saved", ev(f"() => {{ F.rig([{RAIN}]); F.put([{BARS}]); F.run(300); return !/clocks|share|goingOut/.test(serialize()); }}"))
    # ---- another plays the zone: from a row's master, or from a stop on its way, its light never jumps
    ev("""() => { const one = (id, c) => ({ id, name: id, fade: 2, layers: [F.lay('b-solid', { color: c }, { id: 'l-' + id })] });
      F.rig([], p => { const z = p.zones[0]; z.scenes = [one('red', [1, 0, 0, 1]), one('blue', [0, 0, 1, 1])]; p.masters = { cues: 1, tl: 0.3 };
        const T = newTimeline({ id: 'T', name: 'T', tile: { stop: false, keep: [] } }); T.tracks.z = [newClip('red', 0, 50, { fadeIn: 0, fadeOut: 0 })]; p.timelines.push(T);
        const L = newCueList({ id: 'L', name: 'L', tile: { stop: false, keep: [] } }); L.cues = [newCue({ num: '1', actions: [newCueAction('z', { scene: 'blue', fade: 2 })] }), newCue({ num: '2', actions: [newCueAction('z', { kind: 'stop', fade: 2 })] })]; p.cueLists.push(L); });
      // the red and the blue light: before, right after, and every 0.2 s for 2.4 s
      F.taken = (go, first = () => {}) => { const z = zoneById('z'); stopZone(z); F.run(2500); z.opacity = 1; project.masters.tl = 0.3; tlTilePlay(project.timelines[0]); F.run(300); first(); const rb = () => { const A = F.light(); return [A[30], A[32]].map(Math.round); }, out = [rb()]; go(zoneById('z')); F.go(0); out.push(rb()); for (let i = 0; i < 12; i++) { F.run(200); out.push(rb()); } return out; }; }""")
    near = lambda a, b, d=2: all(abs(x - y) <= d for x, y in zip(a, b))
    falls = lambda S: all(S[i + 1][0] <= S[i][0] + 1 for i in range(len(S) - 1))
    for name, go in [("■ on the Timelines row", "() => stopRow('tl')"), ("the zone stopped", "z => stopZone(z)"), ("a cue's Stop scene", "() => cueGo(project.cueLists[0], project.cueLists[0].cues[1])")]:
        S = ev(f"() => F.taken({go})"); check(f"{name}, its row's master at 30%: down from there to black, never up", near(S[0], [77, 0]) and near(S[0], S[1]) and falls(S) and S[-1] == [0, 0], S)
    for name, go in [("a scene picked by hand", "z => goScene(z, z.scenes[1])"), ("a cue", "() => cueGo(project.cueLists[0], project.cueLists[0].cues[0])"), ("a scene picked with a stop on its way", "z => goScene(z, z.scenes[1])"), ("a cue with a stop on its way", "() => cueGo(project.cueLists[0], project.cueLists[0].cues[0])")]:
        S = ev(f"() => F.taken({go}, {'() => { zoneFadeStop(zoneById(`z`), 2); F.run(1500); }' if 'stop on' in name else 'undefined'})")
        check(f"{name}: on from 30% (or what the stop left), the new one up to full, no jump", near(S[0], S[1]) and 10 < S[0][0] < 80 and falls(S) and all(abs(S[i + 1][1] - S[i][1]) < 30 for i in range(1, len(S) - 1)) and S[-1] == [0, 255], S)
    S = ev("() => F.taken(z => goScene(z, z.scenes[1], true))"); check("a cut: there at once, at full", S[1:] == [[0, 255]] * 13, S)
    S = ev("() => F.taken(() => tlStop(project.timelines[0]))"); check("the timeline stopped: the zone left as it is lit, said by its own level", all(near(x, [77, 0]) for x in S) and abs(ev("zoneById('z').opacity") - 0.3) < 1e-6, S)
    S = ev("() => F.taken(z => { loadSource('b-solid'); z.layers[0].params['b-solid'] = { color: [0, 1, 0, 1] }; }, () => { zoneFadeStop(zoneById('z'), 2); F.run(1000); })")
    check("a content picked with a stop on its way: it stays", ev("zoneById('z').layers.length") == 1 and near(S[0], S[1]), S)
    S = ev("() => F.taken(() => setTile(project.timelines[0], false))"); check("the Timelines row gone, and its master with it: full again, over the fade", near(S[0], S[1]) and S[-1] == [255, 0] and ev("project.masters.tl") == 1, S)
    r = ev("""() => { F.taken(z => { z.playlists = [newPlaylist({ id: 'p', name: 'P', steps: [newStep('blue')] })]; playPlaylist(z, 'p'); }); const z = zoneById('z'); return [tl.playing, z.scene, z._by, z.opacity]; }""")
    check("a playlist started by hand while the timeline plays: the zone is the playlist's, not taken back", r == [True, "blue", None, 1], r)
    S = ev("() => F.taken(z => { z.playlists = [newPlaylist({ id: 'p', name: 'P', steps: [newStep('blue')] })]; playPlaylist(z, 'p'); })"); check("…on from 30% up to full, no jump", near(S[0], S[1]) and falls(S) and S[-1] == [0, 255], S)
    r = ev("""() => { const p = JSON.parse(serialize()); p.masters = { cues: 0.2, tl: 0.2 }; const h = hydrate(JSON.parse(JSON.stringify(p))).masters; p.midi.maps = [newMidiMap('midi:a:1:cc:1', 'vm:tl')]; return [h, hydrate(p).masters]; }""")
    check("files: a row's master with no row and nothing driving it is full", r == [{"cues": 0.2, "tl": 1}, {"cues": 0.2, "tl": 0.2}], r)

    # ---- a night at random, the same one every time (test_fades.py <port> [seed…]): scenes, stops, cues, playlists, the timeline, contents,
    # rows, one on top of the other. None of them makes the light jump (what is meant to cut, the timeline played and the masters, aside)
    for seed in [int(a) for a in sys.argv[2:]] or [1]:
        out = ev("""([seed, n]) => { let q = seed; const rnd = () => (q = (q * 1664525 + 1013904223) >>> 0) / 4294967296, any = a => a[Math.floor(rnd() * a.length)];
      const one = (id, c) => ({ id, name: id, fade: 1 + (id.length % 3), layers: [F.lay('b-solid', { color: c }, { id: 'l-' + id })] });
      F.rig([], p => { const a = p.zones[0]; a.w = 330; const b = newZone('Zone 2', { x: 100, y: 0, w: 230, h: 200 }); b.id = 'y'; p.zones.push(b); a.through = b.through = true;
        for (const z of p.zones) { const s = z.id; z.scenes = [one(s + 'r', [1, 0, 0, 1]), one(s + 'gg', [0, 1, 0, 1]), one(s + 'bbb', [0, 0, 1, 1]), one(s + 'w', [1, 1, 1, 1])]; z.playlists = [newPlaylist({ id: s + 'p', name: 'P', steps: z.scenes.map(c => newStep(c.id)) })]; }
        p.masters = { cues: 0.5, tl: 0.3 }; const T = newTimeline({ id: 'T', name: 'T', tile: { stop: false, keep: [] } }); T.tracks.z = [newClip('zr', 0, 50, { fadeIn: 0, fadeOut: 0 })]; T.tracks.y = [newClip('yw', 0, 50, { fadeIn: 0, fadeOut: 0 })]; p.timelines.push(T);
        const L = newCueList({ id: 'L', name: 'L', tile: { stop: false, keep: [] } }); L.cues = [['z', { scene: 'zbbb', fade: 2 }], ['z', { kind: 'stop', fade: 2 }], ['y', { scene: 'yr', fade: 1, level: 0.6 }], ['y', { kind: 'stop', fade: 1.5, level: 0.8 }], ['z', { level: 0.4, fade: 1 }], ['y', { level: 1, fade: 1 }]].map(([z, a], i) => newCue({ num: String(i + 1), actions: [newCueAction(z, a)] })); p.cueLists.push(L); });
      const Z = () => any(project.zones), C = () => project.cueLists[0], ops = {
        scene: () => { const z = Z(); goScene(z, any(z.scenes)); }, stop: () => stopZone(Z()), cue: () => cueGo(C(), any(C().cues)), rowstop: () => stopRow(any(['tl', 'cues'])), playlist: () => { const z = Z(); playPlaylist(z, z.playlists[0].id, Math.floor(rnd() * 4)); }, next: () => stepPlaylist(Z(), 1), pause: () => pausePlaylist(Z()),
        tlstop: () => tlStop(project.timelines[0]), tlpause: () => tlPause(), source: () => { ui.zone = Z().id; const z = selZone(); ui.layer = z.layers[0] && z.layers[0].id; loadSource(any(['b-plasma', 'b-solid', 'b-bars'])); }, tile: () => { const T = project.timelines[0]; setTile(T, !T.tile); }, commit: () => commit(), cuestop: () => cueStop(C()) };
      const cuts = { play: () => tlTilePlay(project.timelines[0]), masters: () => { project.masters = { cues: 0.2 + rnd() * 0.8, tl: 0.2 + rnd() * 0.8 }; } };   // (these may)
      const bad = {}, trail = []; let ops_ = 0;
      for (let i = 0; i < n; i++) { if (rnd() < 0.12) { const k = any(Object.keys(cuts)); cuts[k](); trail.push(k); F.go(0); F.run(any([50, 300, 2000])); continue; }
        F.go(0); const a = F.light(), k = any(Object.keys(ops)), who = project.zones.map(z => [z._by || '-', z._stopping ? 'stopping' : '', z._fade ? 'fading' : '', z.scene]).join(); ops[k](); F.go(0); const d = F.far(a, F.light()); ops_++; trail.push(k); if (d > 6) (bad[k] = bad[k] || []).push([Math.round(d), who, trail.slice(-4).join('>')]); const t = any([50, 200, 500, 900, 2500]); trail.push(t); F.run(t); }
      return [ops_, Object.fromEntries(Object.entries(bad).map(([k, v]) => [k, [v.length, v[0], v[1]]]))]; }""", [seed, 160])
        check(f"at random (seed {seed}): {out[0]} things done live, no jump in the light", out[0] > 100 and not out[1], out[1])
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
