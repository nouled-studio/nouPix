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
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
