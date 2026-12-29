# Files broken at random (the same ones every time, by a seed: test_broken_files.py <port> [seed]) and files that are odd on
# purpose, given to everything that reads one: projects, 3D models, lists of pixels, SVG and .mad. The page makes the light, so none
# may stop it: nothing thrown but what the message says, no long wait, no number lost, and a project opened from whatever
# was in the file is one that draws, plays, is undone and is the same once saved and opened again.
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8353
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:500] if detail and not ok else ""), flush=True); ok or fails.append(name)

# ---------- in the page: numbers at random, a value or a stretch of text changed, and what is wrong with something
HELP = r"""() => {
  let s = 1; const R = () => { s = (s * 1103515245 + 12345) & 0x7fffffff; return s / 0x7fffffff; }, int = (a, b) => a + Math.floor(R() * (b - a + 1)), of = a => a[int(0, a.length - 1)];
  const ODD = [null, '', 'abc', -1, 0, 1e12, -1e12, 1e308, 0.5, true, false, [], {}, [[]], [null], ['x', 3], { a: 1 }, '1e9', '-5', 'NaN', '#zzz', '__proto__', 'constructor', 32768, 3.7];
  const places = (o, path = '', out = []) => { for (const k in o) { out.push([o, k, path + '.' + k]); if (o[k] && typeof o[k] === 'object') places(o[k], path + '.' + k, out); } return out; };
  window.broken = {
    seed: n => { s = n * 7919 + 13; },
    json: (p, n) => { const did = []; for (let i = 0; i < n; i++) {
      const all = places(p); if (!all.length) break;
      const [o, k, path] = of(all), how = int(0, 8);
      if (how <= 4) o[k] = JSON.parse(JSON.stringify(of(ODD)));
      else if (how === 5) { if (Array.isArray(o)) o.splice(+k, 1); else delete o[k]; }
      else if (how === 6) { const [q, j] = of(all); o[k] = JSON.parse(JSON.stringify(q[j] ?? null)); }
      else if (how === 7 && Array.isArray(o)) o.push(...Array.from({ length: int(1, 5) }, () => JSON.parse(JSON.stringify(o[k] ?? null))));
      else if (typeof o[k] === 'number') o[k] = of([o[k] * 1e6, -o[k], o[k] + 1e9, String(o[k]), o[k] / 1e9]);
      did.push(path + '=' + String(JSON.stringify(o[k])).slice(0, 40));
    } return did; },
    text: t => { const how = int(0, 4), at = int(0, t.length - 1), L = t.split('\n');
      if (how === 0) return t.slice(0, at);
      if (how === 1) return t.slice(0, at) + t.slice(at + int(1, 400));
      if (how === 2) return t.replace(/-?\d+(\.\d+)?/g, m => (R() < 0.03 ? of(['1e308', '-1e20', 'NaN', '', '99999999', '-1', '0', '1e-300', 'abc']) : m));
      if (how === 3) { for (let k = int(1, 20); k--;) L.splice(int(0, L.length - 1), 1); return L.join('\n'); }
      for (let k = int(1, 6); k--;) { const i = int(0, L.length - 1); L.splice(int(0, L.length - 1), 0, ...L.slice(i, i + int(1, 20))); } return L.join('\n'); },
    lost: o => places(o).filter(([q, k]) => typeof q[k] === 'number' && !isFinite(q[k])).map(x => x[2]),
    diff: (a, b, path = '') => { if (a === b) return ''; if (typeof a !== 'object' || typeof b !== 'object' || !a || !b) return path + ': ' + String(JSON.stringify(a)).slice(0, 60) + ' | ' + String(JSON.stringify(b)).slice(0, 60);
      for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const d = broken.diff(a[k], b[k], path + '.' + k); if (d) return d; } return ''; },
    buf: t => new TextEncoder().encode(t).buffer,
  };
  return true;
}"""
# a project with something of everything in it
RICH = r"""() => {
  const p = demoProject(); olm.loadProject(JSON.parse(JSON.stringify(p, replacer)));
  const z = project.zones[0], z2 = project.zones[1], f = project.fixtures;
  project.controllers.push(newController({ name: 'W', ip: '10.0.0.6', protocol: 'sacn', mode: 'pixels' }), newController({ name: 'M', ip: '10.0.0.7', mode: 'manual' }), newController({ name: 'D', ip: '10.0.0.8', protocol: 'ddp', mode: 'pixels' }));
  addShape('cube', {}); addShape('cone', {}); $$('.modal-bg').forEach(e => e.remove());
  f.push(newFixture('path', { name: 'Points', pts: [1, 2, 30, 40, 50, 6], each: true, pixels: 3, p3: [0, 0, 0, 1, 2, 3, 4, 5, 6] }), newFixture('path', { name: 'Curve', pts: [10, 20, 130, 40, 250, 60], ctl: [10, 20, 20, 20, 120, 40, 140, 40, 240, 60, 250, 60], pixels: 30, closed: true }));
  f[0].pitchLock = 5; f[1].bits = 16; f[2].order = 'RGBW'; f[3].dimmer = 0.4; f[4].addr = { u: 2, ch: 30 };
  ui.sel = new Set(f.slice(0, 3).map(x => x.id)); groupSel(); project.groups.at(-1).tag = TAGS[1]; project.groups.at(-1).level = 0.5;
  setSpace({ map: 'cylinder' }, z); storeScene(z); setSpace({ map: 'flat', axis: 'view' }, z, { yaw: 20, pitch: 10 });
  for (const s of ['b-plasma', 'b-fxcolors', 'b-fxchase', 'b-rainbow']) { z.layers[0].src = s; storeScene(z); }
  z.layers.push(newLayer('b-solid')); storeScene(z); storeScene(z2); setZoneThrough(z, true); z.tag = TAGS[3];
  addPlaylist(z, { name: 'Evening', steps: z.scenes.slice(0, 3).map(s => newStep(s.id, 1, 2)) });
  addCueList(); const L = project.cueLists[0]; recordCue(L); recordCue(L); L.cues[1].actions.push({ zone: z.id, kind: 'param', src: 'b-plasma', ctl: 'speed', value: 0.4, fade: 2 }, { zone: z.id, kind: 'stop', fade: 1, level: 0.3 });
  addTimeline(); const T = project.timelines[0]; addClip(T, z, z.scenes[0].id, 2); addClip(T, z, z.scenes[1].id, 20); addMarker(T, 5, 'Drop');
  T.audios = [{ id: 'a1', name: 'x.wav', start: 2, trim: 1, dur: 9, vol: 0.5, curves: [{ kind: 'level', keys: [{ t: 0, v: 1 }, { t: 3, v: 0, ease: 'in' }] }] }];
  T.tracks[z.id][0].curves = [{ kind: 'level', keys: [{ t: 0, v: 1 }, { t: 2, v: 0.2, ease: 'hold' }] }, { kind: 'param', src: 'b-plasma', ctl: 'speed', keys: [{ t: 0, v: 0 }, { t: 1, v: 1 }] }];
  setTile(L, true); setTile(T, true); addPalette('Wave', ['#ff0040', '#0040ff']); setXfadeOn(true); $$('.modal-bg').forEach(e => e.remove());
  project.midi.maps.push(newMidiMap('midi:Pad:1:cc:7', 'master'), newMidiMap('osc:/a/b', 'xf'), newMidiMap('dmx:0:5', 's:' + z.id + ':' + z.scenes[0].id));
  project.sources.push({ id: 'st', kind: 'stream', proto: 'ndi', stream: 'X (Y)', name: 'N' }, { id: 'cam', kind: 'camera', name: 'C', device: 'd', label: 'L', proc: { flipH: true } });
  commit(); window.rich = serialize(false); return rich.length > 20000;
}"""
OPEN = r"""([seed, n]) => {
  broken.seed(seed); const p = JSON.parse(rich), did = broken.json(p, n), text = JSON.stringify(p), out = [], t0 = performance.now(), trial = (name, fn) => { try { fn(); } catch (e) { out.push(name + ': ' + e.message + String(e.stack).split('\n').slice(1, 3).join(' ')); } };
  trial('read', () => { const a = hydrate(JSON.parse(text)); broken.lost(JSON.parse(JSON.stringify(a, replacer))).slice(0, 1).forEach(x => out.push('a number lost: ' + x));
    const s1 = JSON.stringify(a, replacer), s2 = JSON.stringify(hydrate(JSON.parse(s1)), replacer); if (s1 !== s2) out.push('not the same once saved: ' + broken.diff(JSON.parse(s1), JSON.parse(s2))); });
  trial('opened', () => { olm.loadProject(JSON.parse(text)); tick(); drawView(); });
  for (const f of project.fixtures) if (!f._pts || [...f._pts, ...(f._p3 || [])].some(v => !isFinite(v))) { out.push('an LED nowhere: ' + JSON.stringify(f, replacer).slice(0, 160)); break; }
  trial('looked at', () => {
    for (const t of ['inspector', 'content', 'settings']) { ui.rightTab = t; ui.sel = new Set(project.fixtures.slice(0, 1).map(f => f.id)); renderRight(); }
    ui.sel = new Set(project.fixtures.map(f => f.id)); ui.rightTab = 'inspector'; renderRight(); ui.sel.clear(); renderRight();
    for (const t of ['scenes', 'cues', 'timeline', 'patch']) { ui.dockTab = t; renderDock(); }
    set3dView('both'); drawView(); set3dView(false); });
  trial('played', () => { const z = project.zones[0], L = project.cueLists[0], T = project.timelines[0];
    if (z && z.scenes.length) goScene(z, z.scenes.at(-1), true); if (L && L.cues.length) cueGo(L); if (T) { tlPlay(T); tlSeek(T, 3); } tick(); if (T) tlStop(T); tick(); commit(); undo(); tick(); });
  const words = [...document.querySelectorAll('#rightBody, #dockBody, #fxList')].map(e => e.innerText).join(' '), w = /\b(NaN|undefined|null|\[object)\b/.exec(words); if (w) out.push('it says ' + words.slice(Math.max(0, w.index - 40), w.index + 40));
  if (performance.now() - t0 > 8000) out.push('slow: ' + Math.round(performance.now() - t0) + ' ms');
  $$('.modal-bg').forEach(e => e.remove()); return out.map(o => o + ' after ' + did.join(', '));
}"""
# a model read as its window does: what it gives, or what it says; [ms, what]
MODEL = r"""([name, text]) => { const t0 = performance.now(); let r; try { const m = readModel(name, broken.buf(text)), rows = modelRows(modelShapes(m.parts)); r = broken.lost(JSON.parse(JSON.stringify(rows), (k, v) => (v === null ? NaN : v))).filter(p => /\.\d+$/.test(p)).length ? 'numbers lost' : rows.length ? 'read' : 'nothing in it'; } catch (e) { r = 'says ' + e.message; } return [Math.round(performance.now() - t0), r]; }"""
sect = lambda blocks, ents: f"0\nSECTION\n2\nBLOCKS\n{blocks}0\nENDSEC\n0\nSECTION\n2\nENTITIES\n{ents}0\nENDSEC\n0\nEOF\n"
arc = lambda a, b: f"0\nARC\n8\n0\n10\n0\n20\n0\n40\n5\n50\n{a}\n51\n{b}\n"
self_block = "0\nBLOCK\n2\nA\n10\n0\n20\n0\n0\nLINE\n8\n0\n10\n0\n20\n0\n11\n1\n21\n1\n" + "0\nINSERT\n2\nA\n10\n1\n20\n1\n" * 3 + "0\nENDBLK\n"
nested = "".join(f"0\nBLOCK\n2\n{b}\n10\n0\n20\n0\n0\nPOINT\n8\n0\n10\n0\n20\n0\n" + (f"0\nINSERT\n2\n{chr(ord(b) + 1)}\n10\n1\n20\n1\n70\n500\n71\n500\n44\n1\n45\n1\n" if b < "J" else "") + "0\nENDBLK\n" for b in "ABCDEFGHIJ")
HARD = {
    "a DXF block that holds itself": ("self.dxf", sect(self_block, "0\nINSERT\n2\nA\n10\n0\n20\n0\n"), "read"),
    "DXF blocks in blocks, 500 × 500 each time": ("nested.dxf", sect(nested, "0\nINSERT\n2\nA\n10\n0\n20\n0\n"), "says its blocks repeat too many times"),
    "an arc's angles far from a turn": ("arc.dxf", sect("", arc("1e20", "10") + arc("-30", "1000000000")), "read"),
    "an oval that goes round for ever": ("oval.dxf", sect("", "0\nELLIPSE\n8\n0\n10\n0\n20\n0\n11\n5\n21\n0\n40\n0.5\n41\n0\n42\n1e12\n"), "read"),
    "a glTF node inside itself": ("loop.gltf", json.dumps({"asset": {"version": "2.0"}, "scenes": [{"nodes": [0]}], "nodes": [{"children": [1]}, {"children": [0]}]}), "nothing in it"),
    "an STL with commas for points": ("commas.stl", "solid a\nfacet normal 0 0 1\nouter loop\nvertex 0,5 0,5 0\nvertex 1,5 0,5 0\nvertex 1,5 1,5 0\nendloop\nendfacet\nendsolid a\n", "nothing in it"),
    "an OBJ of 20,000 groups": ("groups.obj", "\n".join(f"g part {i}\nv {i} 0 0\nv {i} 1 0\nl -1 -2" for i in range(20000)), "read"),
    "an empty file": ("empty.obj", "", "nothing in it"),
    "a glTF that is no JSON": ("text.gltf", "hello", "says "),
}
CUBE = "o Cube\n" + "".join(f"v {x} {y} {z}\n" for x in (0, 1) for y in (0, 1) for z in (0, 1)) + "f 1 2 4 3\nf 5 6 8 7\nf 1 2 6 5\nf 3 4 8 7\nf 1 3 7 5\nf 2 4 8 6\no Bar\nv 3 0 0\nv 9 0 0\nl 9 10\n"
DRAWN = sect(self_block.replace("0\nINSERT\n2\nA\n10\n1\n20\n1\n" * 3, ""), "0\nINSERT\n2\nA\n10\n4\n20\n0\n41\n2\n50\n30\n" + arc(350, 80) + "0\nCIRCLE\n8\nring\n10\n9\n20\n9\n40\n2\n0\nLWPOLYLINE\n8\npoly\n70\n1\n10\n0\n20\n0\n42\n0.4\n10\n5\n20\n0\n10\n5\n20\n5\n0\nSPLINE\n8\nwave\n70\n8\n71\n3\n" + "".join(f"40\n{k}\n" for k in (0, 0, 0, 0, 1, 1, 1, 1)) + "10\n0\n20\n0\n10\n1\n20\n3\n10\n2\n20\n-3\n10\n3\n20\n0\n")
TRI = "solid t\n" + "".join(f"facet normal 0 0 1\nouter loop\nvertex {i} 0 0\nvertex {i + 1} 0 0\nvertex {i} 1 {i}\nendloop\nendfacet\n" for i in range(12)) + "endsolid t\n"

bridge = start_bridge(PORT)
try:
    with sync_playwright() as pw:
        br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1400, "height": 900})
        errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text[:300]) if app_error(m) else None)
        pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate
        ev(HELP); check("a project with something of everything", ev(RICH))

        # ---------- projects
        bad = []
        for i in range(60): bad += ev(OPEN, [SEED * 1000 + i, 1 + i % 5])
        check("60 projects broken at random: each opens as one that draws, plays, is undone and is the same once saved", not bad, bad[:3])
        r = ev("""() => { const p = JSON.parse(rich); Object.assign(p.fixtures[0], { type: 'line', x1: 1e308, y1: -1e15, x2: 40, y2: '1e9', pixels: 1e15 }); p.fixtures[1].type = 'constructor'; p.zones[0].opacity = null; const n = p.fixtures.length; olm.loadProject(p); tick(); const f = project.fixtures[0]; return [f.x1, f.y1, f.y2, f.pixels, n - project.fixtures.length, project.zones[0].opacity]; }""")
        check("a place absurdly far is brought to a million, a kind there isn't left out, no level is full", r == [1e6, -1e6, 1e6, 1e6, 1, 1], r)
        ev("() => { olm.loadProject(JSON.parse(rich)); ui.sel = new Set([project.fixtures.find(f => f.type === 'line').id]); ui.rightTab = 'inspector'; renderRight(); }")
        x = pg.locator("#rightBody .inp:has(b:text-is('X')) input").first
        if x.count():
            x.fill("99999999999"); x.press("Enter"); time.sleep(0.3)
            check("typed, it is the same", ev("Math.max(...project.fixtures.flatMap(f => [Math.abs(f.x1 || 0), Math.abs(f.cx || 0)])) <= 1e6 && (() => { const s = serialize(false); return JSON.stringify(hydrate(JSON.parse(s)), replacer).length === JSON.stringify(project, replacer).length; })()"))

        # ---------- 3D models
        for name, (file, text, want) in HARD.items():
            ms, r = ev(MODEL, [file, text]); check(f"{name}: {want.strip() or 'said'}, in good time", r.startswith(want) and ms < 5000, [r, ms])
        bad = []
        for i in range(240):
            file, text = [("cube.obj", CUBE), ("drawn.dxf", DRAWN), ("tri.stl", TRI)][i % 3]
            ms, r = ev("([seed, file, text]) => { broken.seed(seed); return (" + MODEL + ")([file, broken.text(text)]); }", [SEED * 1000 + i, file, text])
            if r == "numbers lost" or ms > 4000: bad.append([i, file, r, ms])
        check("240 models broken at random: none takes long, no point without its numbers", not bad, bad[:4])
        check("as they are, they are read", [ev(MODEL, [f, t])[1] for f, t in (("cube.obj", CUBE), ("drawn.dxf", DRAWN), ("tri.stl", TRI))] == ["read"] * 3)

        # ---------- lists of pixels
        LIST = r"""text => { const t0 = performance.now(); let r; try { const d = readPixelCsv(text), c = csvRuns(d); r = d.rows.some(x => [...x.p, x.n, x.rot].some(v => !isFinite(v)) || x.n > MAX_FX_PIXELS) ? 'numbers lost' : 'read'; } catch (e) { r = 'says ' + e.message; } return [Math.round(performance.now() - t0), r]; }"""
        rows = "Name,Universe,Channel,Position X,Position Y,Position Z,Channel Count\n"
        for name, text in {"30,000 pixels on two addresses": rows + "\n".join(f"P{i},1,{4 if i % 2 else 1},{i},0,0,3" for i in range(30000)), "a fixture of a million million channels": rows + "A,1,1,0,0,0,900000000000\nB,1,4,1,0,0,3",
                           "a quote never closed": rows + '"A,1,1,0,0,0,3\nB,1,4,1,0,0,3\n' * 2000}.items():
            ms, r = ev(LIST, text); check(f"{name}: read in good time", r == "read" and ms < 6000 or r.startswith("says"), [r, ms])
        ev("() => { olm.loadProject(JSON.parse(rich)); window.list = pixelCsv(); }"); bad = []
        for i in range(120):
            ms, r = ev("seed => { broken.seed(seed); return (" + LIST + ")(broken.text(list)); }", SEED * 1000 + i)
            if r == "numbers lost" or ms > 4000: bad.append([i, r, ms])
        check("120 lists broken at random: none takes long, no pixel without its place", not bad and ev(LIST, ev("list"))[1] == "read", bad[:4])
        r = ev("""() => { const b = new ArrayBuffer(68), d = new DataView(b); d.setUint32(0, 4); [0, 0, 1, 0, 1, 1, 0, 1].forEach((v, i) => d.setFloat64(4 + 8 * i, v)); const s = (w, h) => ({ type: 'fixturegrid', name: 'G', positions: new Uint8Array(b), fixture: { width: w, height: h, type: 'RGB', pixelMapping: '' } });
          const t0 = performance.now(), r = madRig({ surfaces: [s(60000, 60000), s(4, 3)] }); return [r.fixtures.length, r.notes[0], performance.now() - t0 < 2000]; }""")
        check("a .mad grid of more pixels than there can be: left out and said, the others in", r[0] == 1 and "left out" in r[1] and r[2], r)

        r = ev("""() => { const p = blankProject('P'); p.zones[0].layers = [{ src: 'b-bars', params: { 'b-bars': '#zzz', 'b-plasma': [1], 'b-rain': { angle: 90 } } }]; loadProject(p); tick();
          let b; try { b = fixtureBounds({ type: 'path', each: true, pts: Array.from({ length: 400000 }, (_, i) => i % 1000) }); } catch (e) { b = String(e); } return [Object.keys(project.zones[0].layers[0].params), b]; }""")
        check("an effect's controls that are no controls: gone; a path of 200,000 points has its bounds", r == [["b-rain"], {"x0": 0, "y0": 1, "x1": 998, "y1": 999}], r)

        # ---------- SVG
        r = ev("""async () => { olm.loadProject(blankProject('S')); window.ran = 0; const svg = (vb, more = '') => new File([`<svg xmlns="http://www.w3.org/2000/svg" ${vb} onload="window.ran++"><script>window.ran++</script><line x1="10" y1="10" x2="900" y2="40"/><circle cx="300" cy="300" r="100" onclick="1"/>${more}</svg>`], 'a.svg', { type: 'image/svg+xml' });
          const out = []; for (const vb of ['viewBox="0 0 0 0"', 'viewBox="0 0 -5 1000"', 'viewBox="a b c d" width="-3"', 'width="1000" height="1000"']) { project.fixtures = []; await importSvg(svg(vb), { fixtures: true, guide: false, pitch: 10 }); tick(); out.push([project.fixtures.length, project.fixtures.every(f => [...f._pts].every(isFinite))]); }
          project.fixtures = []; await importSvg(svg('width="1000" height="1000"'), { fixtures: true, guide: false, pitch: 1e-6 }); out.push(Math.max(...project.fixtures.map(pixelCount))); await new Promise(r => setTimeout(r, 300)); out.push(ran); return out; }""")
        check("an SVG with no size, or a strange one, is still drawn; its pixels no more than a fixture has; nothing in it runs", r == [[2, True]] * 4 + [20000, 0], r)
        time.sleep(0.5); errs = [e for e in errs if "<svg> attribute" not in e]   # (the browser's own word on those SVGs)
        check("no errors on the page", not errs, errs[:3])
        br.close()
finally: bridge.terminate(); bridge.communicate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
