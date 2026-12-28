# Makes the example projects in examples/ with the app itself (so they are always in the current file format),
# then opens each one again and checks it: no page errors, every fixture patched without conflicts, every scene
# plays, the output has light in it, and every playlist plays its steps.   python3 make_examples.py [port] [name…] [--check]
# (some named: only those are made again; --check: none is)
import os, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
args = [a for a in sys.argv[1:] if not a.startswith('--')]
PORT = int(args[0]) if args else 8154
CHECK = '--check' in sys.argv
EX = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'examples')
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + str(detail)[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

# Each builder runs in the page and returns the project; helpers: F (add a fixture), C (add a controller), L (a layer),
# S (a scene), Z (a zone, its first scene on), P (a playlist of a zone's scenes, by name: [scene, play time, own fade]);
# in space: SH (a ready-made shape's strips, in a group), S3 (a scene with its zone's mapping), RUNS (strips on a controller's outputs in runs).
HELPERS = """
  const F = (t, p) => { const f = newFixture(t, p); project.fixtures.push(f); return f; };
  const C = p => { const c = newController(p); project.controllers.push(c); return c; };
  const G = (name, list) => { const g = { id: uid(), name, tag: '', open: true }; list.forEach(f => { f.group = g.id; }); project.groups.push(g); return g; };
  const L = (src, o = {}) => Object.assign(newLayer(src), o, { params: o.params ? { [src]: o.params } : {} });
  const S = (name, fade, layers) => ({ id: uid(), name, fade, layers });
  const Z = p => { const z = newZone(p); z.scene = z.scenes[0].id; z.layers = cloneLayers(z.scenes[0].layers); if (z.scenes[0].space) setSpaceOf(z, z.scenes[0].space); return z; };
  const SH = (id, set, name) => { const list = shapeFixtures(shapeStrips(id, set).strips, set.px); project.fixtures.push(...list); G(name, list); return list; };
  const S3 = (name, fade, space, layers) => Object.assign(S(name, fade, layers), { space });
  const RUNS = (c, list, cap) => { rebuildGeometry(); c.chains = suggestRuns(list, c.outputs, cap).map(run => run.map(s => { if (s.flip) s.f.reverse = !s.f.reverse; return s.f.id; })); while (c.chains.length < c.outputs) c.chains.push([]); };
  const RED = [1, 0.06, 0.05, 1], WHITE = [1, 1, 1, 1], DEEP = [0.35, 0, 0, 1], FAINT = [0.25, 0.25, 0.25, 1];   // (faint: what isn't lit stays in sight)
  const P = (z, name, steps, o = {}) => { const pl = newPlaylist(Object.assign({ name, steps: steps.map(([n, t, f]) => newStep(z.scenes.find(s => s.name === n).id, t, f ?? null)) }, o)); z.playlists.push(pl); return pl; };
"""
EXAMPLES = {
  '01-led-bars.json': """
    project = blankProject('LED bars');
    // twelve 1 m bars, 60 pixels each, standing on a 1000 × 640 stage; even bars are wired from the top
    const bars = []; for (let i = 0; i < 12; i++) bars.push(F('line', { name: 'Bar ' + (i + 1), x1: 115 + i * 70, y1: 560, x2: 115 + i * 70, y2: 80, pixels: 60, reverse: i % 2 === 1 }));
    G('Left', bars.slice(0, 6)); G('Right', bars.slice(6));
    const c = C({ name: 'Bar controller', ip: '10.0.0.50', outputs: 4, upo: 2, startUniverse: 0 });
    c.chains = [bars.slice(0, 3), bars.slice(3, 6), bars.slice(6, 9), bars.slice(9)].map(l => l.map(f => f.id));
    project.zones = [Z({ name: 'Bars', scenes: [
      S('Scanner', 1, [L('b-scanner', { params: { count: 2, angle: 0, rainbow: true } })]),
      S('Rain', 2, [L('b-rain', { params: { angle: 90, color: [0.3, 0.7, 1, 1] } })]),
      S('Equalizer', 0.5, [L('b-equalizer', { params: { count: 12, angle: 90 } })]),
      S('Fire', 3, [L('b-fire')]),
      S('Strobe hit', 0, [L('b-strobe', { params: { rate: 6 } })]),
    ] })];
    // a show that runs by itself when the project opens
    P(project.zones[0], 'Show', [['Scanner', 30], ['Rain', 30], ['Equalizer', 20], ['Fire', 30], ['Strobe hit', 3, 0]], { autoplay: true });
  """,
  '02-matrix-wall.json': """
    project = blankProject('Matrix wall');
    project.settings.compW = 1280; project.settings.compH = 640;
    // four 32 × 32 panels side by side, snaking rows, on two controllers
    const panels = [0, 1, 2, 3].map(i => F('matrix', { name: 'Panel ' + 'ABCD'[i], cx: 160 + i * 320, cy: 320, w: 300, h: 300, cols: 32, rows: 32, start: i % 2 ? 'TR' : 'TL', dir: 'H', snake: true }));
    G('Wall', panels);
    const a = C({ name: 'Left controller', ip: '10.0.0.60', outputs: 2, upo: 8, startUniverse: 0 });
    const b = C({ name: 'Right controller', ip: '10.0.0.61', outputs: 2, upo: 8, startUniverse: 16 });
    a.chains = [[panels[0].id], [panels[1].id]]; b.chains = [[panels[2].id], [panels[3].id]];
    project.zones = [
      Z({ name: 'Whole wall', w: 1280, h: 640, scenes: [
        S('Spiral', 2, [L('b-spiral', { params: { rainbow: true, arms: 3 } })]),
        S('Mirror ball', 2, [L('b-mirrorball')]),
        S('Lava', 3, [L('b-lava')]),
        S('Plasma + stars', 2, [L('b-plasma'), L('b-stars', { blend: 'add', opacity: 0.8 })]),
      ] }),
      Z({ name: 'Panel B only', x: 330, y: 170, w: 300, h: 300, opacity: 0, scenes: [
        S('Checker', 1, [L('b-checker', { params: { size: 0.25 } })]),
      ] }),
    ];
  """,
  '03-rings-and-arcs.json': """
    project = blankProject('Rings and arcs');
    // full rings, half-ring arcs, an oval and a ring wired the other way round
    const rings = [0, 1, 2].map(i => F('circle', { name: 'Ring ' + (i + 1), cx: 200 + i * 300, cy: 220, r: 120, pixels: 72 }));
    const arcs = [0, 1].map(i => F('circle', { name: 'Arc ' + (i + 1), cx: 350 + i * 300, cy: 460, r: 110, pixels: 40, start: 270, sweep: 180, ccw: i === 1 }));
    const oval = F('circle', { name: 'Oval', cx: 500, cy: 560, r: 200, ry: 50, pixels: 90 });
    const back = F('circle', { name: 'Ring CCW', cx: 900, cy: 520, r: 70, pixels: 48, ccw: true, order: 'GRB' });
    G('Rings', rings); G('Arcs', arcs);
    const c = C({ name: 'Ring controller', ip: '10.0.0.70', outputs: 4, upo: 2, startUniverse: 0 });
    c.chains = [rings.map(f => f.id), arcs.map(f => f.id), [oval.id], [back.id]];
    project.zones = [Z({ name: 'All', scenes: [
      S('Pulse rings', 1, [L('b-pulse', { params: { frequency: 6 } })]),
      S('Radar', 1.5, [L('b-sweep', { params: { arms: 2 } })]),
      S('Comets', 1, [L('b-comet', { params: { mode: 2, count: 4 } })]),
      S('Aurora', 4, [L('b-aurora')]),
    ] })];
  """,
  '04-stage-mixed.json': """
    project = blankProject('Stage, mixed fixtures');
    project.settings.gamma = 2.2; project.settings.fps = 44; project.settings.fade = 1.5;
    // a back truss of RGBW strips, a floor path, a centre matrix, side rings; advanced patch and trims
    const truss = [0, 1, 2, 3].map(i => F('line', { name: 'Truss ' + (i + 1), x1: 60 + i * 230, y1: 60, x2: 270 + i * 230, y2: 60, pixels: 72, order: 'GRBW', gamma: 2.2 }));
    const pts = []; for (let i = 0; i <= 30; i++) pts.push(80 + i * 28, 590 - Math.sin(i / 30 * Math.PI) * 60);
    const floor = F('path', { name: 'Floor curve', pts, pixels: 150, gamma: 2.2 });
    const centre = F('matrix', { name: 'Centre panel', cx: 500, cy: 300, w: 240, h: 240, rot: 45, cols: 16, rows: 16, start: 'BL', dir: 'V', snake: true, gamma: 2.2 });
    // the rings are 16-bit: the left one dims on a square-law curve, the right one on a steeper S curve (strength 150 %)
    const sides = [0, 1].map(i => F('circle', { name: (i ? 'Right' : 'Left') + ' ring', cx: 170 + i * 660, cy: 320, r: 90, pixels: 60, dimmer: 0.8, trim: [1, 0.85, 0.7, 1], gamma: 2.2, bits: 16, curve: i ? 'scurve' : 'square', strength: i ? 1.5 : 1 }));
    const spare = F('line', { name: 'Spare strip (locked, off)', x1: 400, y1: 470, x2: 600, y2: 470, pixels: 30, enabled: false, locked: true });
    G('Truss', truss); G('Rings', sides);
    const c = C({ name: 'Main controller', ip: '10.0.0.80', outputs: 4, upo: 4, startUniverse: 0, split: true });
    c.chains = [truss.map(f => f.id), [floor.id], [centre.id], sides.map(f => f.id).concat(spare.id)];
    sides[1].addr = { u: c.startUniverse + 3 * c.upo + 1, ch: 1 };   // the right ring starts on the second universe of its output (advanced patch)
    project.zones = [
      Z({ name: 'Everything', scenes: [
        S('Warm wash', 3, [L('b-breathe', { params: { colorA: [1, 0.5, 0.15, 1], colorB: [1, 0.85, 0.5, 1] } })]),
        S('Clouds', 4, [L('b-clouds')]),
        S('Confetti', 0.5, [L('b-confetti')]),
      ] }),
      Z({ name: 'Truss', x: 40, y: 30, w: 940, h: 60, scenes: [
        S('Wipe', 1, [L('b-wipe', { params: { mode: 1 } })]),
        S('Hits', 0, [L('b-hits', { params: { bpm: 128 } })]),
      ] }),
      Z({ name: 'Centre', x: 330, y: 130, w: 340, h: 340, opacity: 0.85, scenes: [
        S('Shape over noise', 2, [L('b-noise'), L('b-shape', { blend: 'multiply', params: { shape: 1 } })]),
        S('Disco', 0.5, [L('b-discodots', { params: { bpm: 124 } })]),
      ] }),
    ];
    // two playlists on the whole stage, Party handing back to Evening; the truss alternates on its own
    const [whole, trussZone] = project.zones;
    const evening = P(whole, 'Evening', [['Warm wash', 90], ['Clouds', 60], ['Warm wash', 90, 8]]);
    P(whole, 'Party', [['Confetti', 20], ['Clouds', 10], ['Confetti', 20]], { fade: 0.5, end: evening.id });
    P(trussZone, 'Hits', [['Wipe', 8], ['Hits', 4, 0]]);
  """,
  '08-tunnel-3d.json': """
    project = blankProject('Tunnel');
    // ten arches one behind the other, wired there and back. Unroll makes each a line of the picture, the front one first
    const arches = SH('arches', { w: 360, h: 330, d: 900, n: 10, px: 90 }, 'Arches');
    const c = C({ name: 'Tunnel controller', ip: '10.0.0.90', mode: 'pixels', outputs: 4, pxOut: 340 });
    RUNS(c, arches, 340);
    const unroll = { map: 'unroll' };
    project.zones = [Z({ name: 'Tunnel', scenes: [
      S3('Through', 3, unroll, [L('b-bars', { params: { color: RED, background: FAINT, count: 2, width: 0.45, softness: 0.4, speed: 0.4, angle: 90 } })]),
      S3('Round', 3, unroll, [L('b-bars', { params: { color: WHITE, background: DEEP, count: 3, width: 0.25, softness: 0.3, speed: 0.35, angle: 0 } })]),
      S3('Helix', 3, unroll, [L('b-bars', { params: { color: RED, background: FAINT, count: 2, width: 0.4, softness: 0.2, speed: 0.4, angle: 45 } })]),
      S3('From the front', 4, { map: 'flat', axis: 'z' }, [L('b-sweep', { params: { color: WHITE, speed: 0.25, tail: 0.5, arms: 2 } })]),
    ] })];
    P(project.zones[0], 'Show', [['Through', 20], ['Round', 20], ['Helix', 20], ['From the front', 15]]);
  """,
  '09-cube-3d.json': """
    project = blankProject('Cube');
    // a cube's twelve edges in four runs of three, each one continuous cable, every strip turned the way its run goes
    const edges = SH('cube', { w: 400, h: 400, d: 400, px: 48 }, 'Cube');
    const c = C({ name: 'Cube controller', ip: '10.0.0.91', mode: 'pixels', outputs: 4, pxOut: 150 });
    RUNS(c, edges, 150);
    project.zones = [Z({ name: 'Cube', scenes: [
      S3('Rings through it', 3, { map: 'flat', axis: 'z' }, [L('b-pulse', { params: { color: RED, background: FAINT, frequency: 2, width: 0.45, softness: 0.5, speed: 0.4 } })]),
      S3('Wrapped', 3, { map: 'cylinder' }, [L('b-bars', { params: { color: WHITE, background: [0.45, 0, 0, 1], count: 3, width: 0.3, softness: 0.3, speed: 0.4, angle: 45 } })]),
      S3('From above', 3, { map: 'flat', axis: 'y' }, [L('b-sweep', { params: { color: RED, speed: 0.4, tail: 0.6, arms: 2 } })]),
      S3('Falling', 2, { map: 'flat', axis: 'x' }, [L('b-wipe', { params: { mode: 0, colorA: RED, colorB: WHITE, speed: 0.4, hold: 0.2, softness: 0.3, angle: 90 } })]),
    ] })];
    P(project.zones[0], 'Show', [['Rings through it', 20], ['Wrapped', 20], ['From above', 15], ['Falling', 15]]);
  """,
  '10-dome-3d.json': """
    project = blankProject('Dome');
    // a geodesic dome of 65 struts, in runs over eight outputs
    const struts = SH('dome', { w: 600, n: 2, px: 20 }, 'Dome');
    const c = C({ name: 'Dome controller', ip: '10.0.0.92', mode: 'pixels', outputs: 8, pxOut: 200 });
    RUNS(c, struts, 200);
    project.zones = [Z({ name: 'Dome', scenes: [
      S3('Round it', 3, { map: 'sphere' }, [L('b-bars', { params: { color: RED, background: FAINT, count: 3, width: 0.45, softness: 0.4, speed: 0.4, angle: 30 } })]),
      S3('From above', 3, { map: 'flat', axis: 'y' }, [L('b-pulse', { params: { color: WHITE, background: [0.35, 0, 0, 1], frequency: 3, width: 0.3, softness: 0.4, speed: 0.4 } })]),
      S3('Embers', 4, { map: 'sphere' }, [L('b-embers', { params: { colorA: [0.5, 0, 0, 1], colorB: WHITE } })]),
    ] })];
    P(project.zones[0], 'Show', [['Round it', 20], ['From above', 20], ['Embers', 30]]);
  """,
}

bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 900})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected")
    if not CHECK:
        only = [a for a in args[1:] if a in EXAMPLES]   # (named: just those)
        for name, body in EXAMPLES.items():
            if only and name not in only: continue
            data = pg.evaluate("() => { const saved = project; try {" + HELPERS + body + " return JSON.parse(JSON.stringify(project, replacer)); } finally { project = saved; } }")
            with open(os.path.join(EX, name), 'w', encoding='utf-8') as fh: json.dump(data, fh, indent=1); fh.write('\n')
            print('wrote', name)
    for name in sorted(n for n in os.listdir(EX) if n.endswith('.json')):
        data = json.load(open(os.path.join(EX, name), encoding='utf-8'))
        r = pg.evaluate("""p => { olm.loadProject(p); const P = olm.project; olm.computePatch();
          const unpatched = P.fixtures.filter(f => f.enabled && !f._patch).map(f => f.name);
          const bad = P.fixtures.filter(f => f._patch && (f._patch.overflow || f._patch.overlap || f._patch.outside)).map(f => f.name);
          return { n: P.fixtures.length, unpatched, bad, scenes: P.zones.reduce((a, z) => a + z.scenes.length, 0), unis: olm.universes().length }; }""", data)
        check(f"{name}: opens, {r['n']} fixtures, {r['unis']} universes, all patched", r['n'] > 0 and not r['unpatched'] and not r['bad'], r)
        lit = []
        for zi, z in enumerate(data['zones']):
            for s in z['scenes']:
                pg.evaluate("([zi, id]) => { const z = olm.project.zones[zi]; olm.goScene(z, z.scenes.find(s => s.id === id), true); }", [zi, s['id']])
                light = 0
                for _ in range(30):   # a strobe is dark between flashes: look often (faster than it flashes)
                    time.sleep(0.03); light = max(light, pg.evaluate("olm.universes().reduce((a, u) => a + u.data.reduce((x, v) => x + v, 0), 0)"))
                lit.append((s['name'], light))
        check(f"{name}: every scene plays and lights the pixels", all(v > 0 for _, v in lit), [n for n, v in lit if not v])
        lists = sum(len(z.get('playlists', [])) for z in data['zones'])
        if lists:
            r = pg.evaluate("""() => olm.project.zones.flatMap(z => z.playlists.map(pl => { playPlaylist(z, pl.id); const ok = [];
              for (let i = 0; i < pl.steps.length; i++) { stepPlaylist(z, i ? 1 : 0); ok.push(z.scene === pl.steps[i].scene); } stopPlaylist(z); return [pl.name, ok.every(Boolean)]; }))""")
            check(f"{name}: its {lists} playlist{'s' if lists > 1 else ''} play their steps", all(ok for _, ok in r), r)
    # the other example files: an SVG layout, a custom ISF shader, a short video
    pg.evaluate("olm.loadProject(JSON.parse(JSON.stringify(blankProject('Imports'))))")
    pg.set_input_files("#fileSvg", os.path.join(EX, "05-facade.svg")); pg.click(".modal button:has-text('Import')"); time.sleep(0.8)
    names = pg.evaluate("olm.project.fixtures.map(f => f.name + ':' + f.type)")
    want = ["Roof", "Edge left", "Edge right", "Rose window", "Window 1", "Window 5", "Door arch", "Fountain"]
    check("05-facade.svg imports its 11 shapes as named fixtures, with the guide", len(names) == 11 and all(any(n.startswith(w + ':') for n in names) for w in want) and pg.evaluate("!!olm.project.guide"), names)
    check("its circle is a circle and its ellipse an oval", any(n == "Rose window:circle" for n in names) and pg.evaluate("olm.project.fixtures.some(f => f.name === 'Fountain' && f.type === 'circle' && f.ry > 0 && f.ry !== f.r)"), names)
    n0 = pg.evaluate("olm.project.sources.length")
    pg.set_input_files("#fileIsf", os.path.join(EX, "06-GradientBounce.fs")); time.sleep(0.8)
    src = pg.evaluate("(() => { const s = olm.project.sources.at(-1); return { kind: s.kind, name: s.name, ins: isfInputs(s).map(i => i.NAME) }; })()")
    check("06-GradientBounce.fs adds a shader source with its six controls", pg.evaluate("olm.project.sources.length") == n0 + 1 and src["ins"] == ["colorA", "colorB", "speed", "softness", "angle", "mirror"], src)
    pg.evaluate("(() => { const z = olm.project.zones[0]; z.layers = [newLayer(olm.project.sources.at(-1).id)]; })()"); time.sleep(0.5)
    check("and it renders without shader errors", not [e for e in errs if 'shader' in e.lower() or 'isf' in e.lower()], errs[:3])
    pg.set_input_files("#fileMedia", os.path.join(EX, "07-test-clip.webm")); time.sleep(3)
    check("07-test-clip.webm adds a video source", pg.evaluate("olm.project.sources.at(-1).kind") == "video", pg.evaluate("[...document.querySelectorAll('.toast')].map(t => t.textContent).join(' | ')"))
    check("no page errors", not errs, errs[:5])
    br.close()
finally:
    bridge.terminate()
print("FAILED:", fails or "none")
