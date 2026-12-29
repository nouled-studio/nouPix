# The Unroll mapping (3D): every ring, arc and strip a line of the zone's picture, one under the other. Rings one behind the other,
# each turned and wired its own way: by their light, a white bar across is the same stretch of every one of them, evenly by length, the top in
# the middle and the same way round, and a bar down goes from the front to the back; rings lying level from the top down, a
# tunnel sideways from the left; arcs from end to end, a garland as it hangs; an arch of three strips, a ring of four arcs with gaps, strips
# in a row, each one line, and what must not be joined (arches close together, two strips side by side, a cube's corners, two open
# rings); arms round a middle (a wheel, an umbrella of bent bars, a star, a fan, a flat cone, rays round a ring, several of them, with a rim, wired any
# way): from the middle outwards, one after the other round it, and what is none of that as it was; dots in rings, an arc, a row; a matrix behind
# the rings, as seen from the front; rings one inside another; what is drawn over the edge of its zone; the Content tab's list, the 2D (its lines,
# moved by hand), scenes, undo, files and their repair.
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8367
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:700] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)
CLOCK = "(() => { const real = performance.now.bind(performance); let at = null; performance.now = () => (at == null ? real() : at); window.clk = { hold() { if (at == null) at = real(); }, go(ms) { at += ms; } }; })();"
U = r"""() => {
  const BAR = `/*{ "CATEGORIES": ["Test"], "INPUTS": [ { "NAME": "at", "TYPE": "float", "MIN": 0, "MAX": 1, "DEFAULT": 0.5 }, { "NAME": "wide", "TYPE": "float", "MIN": 0, "MAX": 1, "DEFAULT": 0.1 }, { "NAME": "down", "TYPE": "bool", "DEFAULT": false } ] }*/
    void main() { vec2 p = isf_FragNormCoord; float x = down ? 1.0 - p.y : p.x; gl_FragColor = vec4(vec3(step(abs(x - at), wide * 0.5)), 1.0); }`;
  window.U = {
    // fixtures in space, unrolled in one zone that fills the canvas, or as said
    rig(list, zones) {
      const p = blankProject('Unroll'); p.fixtures = list.map((o, i) => newFixture(o.type || 'line', Object.assign({ id: 'F' + i, name: 'F' + i, pixels: 30, x1: 100, y1: 100, x2: 200, y2: 100, cx: 300, cy: 300 }, o)));
      p.sources.push({ id: 'bar', kind: 'isf', name: 'Bar', code: BAR }); if (zones) p.zones = zones.map(z => newZone(z)); else Object.assign(p.zones[0], { id: 'z', name: 'Zone 1', space: { map: 'unroll' } });
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); ui.seen3 = true; ui.zone = 'z'; set3dView(false); samplePick.gpu = true; samplePick.at = 1e15; freshLayout();
    },
    at3: (x, y, z, o = {}) => ({ t3: Object.assign({ x, y, z, rx: 0, ry: 0, rz: 0 }, o) }), strip: (a, b, o = {}) => Object.assign({ a3: a, b3: b }, o),
    path: (pts, o = {}) => Object.assign({ type: 'path', pts: [100, 100, 200, 100], p3: pts.flat().map(r3) }, o),
    arc: (from, to, r, z, n = 24) => Array.from({ length: n + 1 }, (_, i) => { const a = (from + (to - from) * i / n) * Math.PI / 180; return [r * Math.sin(a), r * Math.cos(a), z]; }),   // (clockwise from the top, seen from the front)
    // which line each fixture is on, from the top, and from where to where, in hundredths of the way across
    lines() {
      freshLayout(); const z = zoneById('z'), ys = [], out = {}, X = v => Math.round((v - z.x - 1) / (z.w - 2) * 100);
      for (const f of project.fixtures) { const y = Math.round(placesIn(z, f)[1]); if (!ys.includes(y)) ys.push(y); } ys.sort((a, b) => a - b);
      for (const f of project.fixtures) { const P = placesIn(z, f); out[f.name] = [ys.indexOf(Math.round(P[1])), X(P[0]), X(P[2 * f._n - 2])]; } U.gaps = ys.slice(1).map((y, i) => y - ys[i]); return out;
    },
    // the bar at a place: for each fixture, which of its LEDs it lights
    lit(at, down = false, wide = 0.1) {
      zoneById('z').layers = [Object.assign(newLayer('bar'), { params: { bar: { at, wide, down } } })]; clk.go(50); tick(); tick();
      return project.fixtures.map(f => { const on = []; for (let i = 0; i < f._n; i++) if (f._col[3 * i] > 128) on.push(i); return on; });
    },
    // the same by where they are on their ring: the least and the most degrees clockwise from the top, seen from the front
    angles: (...a) => U.lit(...a).map((on, k) => { const Q = project.fixtures[k]._p3, d = on.map(i => Math.round(Math.atan2(Q[3 * i], Q[3 * i + 1]) * 180 / Math.PI)); return d.length ? [Math.min(...d), Math.max(...d), d.length] : null; }),
  };
}"""
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); ctx = br.new_context(viewport={"width": 1440, "height": 900}); ctx.add_init_script(CLOCK); pg = ctx.new_page(); pg.set_default_timeout(6000)
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate; wait = lambda ms=150: pg.wait_for_timeout(ms)
    ev(U); ev("() => { clk.hold(); ticker.terminate(); ticker = { postMessage() {} }; }")   # (the frames are the test's own)
    lines = lambda js, zones='undefined': ev("([l, z]) => { U.rig(eval('(' + l + ')'), eval('(' + z + ')')); return U.lines(); }", [js, zones])

    # ---- 1. a tunnel of rings, each turned and wired its own way, by its light
    TUNNEL = "Array.from({ length: 6 }, (_, i) => Object.assign({ type: 'circle', r: 60 + 20 * i, pixels: 72, reverse: i % 2 === 1, start: 40 * i }, U.at3(0, 0, 100 - 80 * i, { rz: 47 * i })))"
    l = lines(TUNNEL); check("rings one behind the other: a line each, evenly one under the other, the front one at the top", [l[f'F{i}'][0] for i in range(6)] == list(range(6)) and max(ev("U.gaps")) - min(ev("U.gaps")) <= 1, [l, ev("U.gaps")])
    bad = []
    for at in (0.1, 0.25, 0.5, 0.8, 0.95):
        c = round((at - 0.5) * 360); got = ev("a => U.angles(a)", at); bad += [(at, g) for g in got if not (g and abs(g[0] - (c - 18)) <= 5 and abs(g[1] - (c + 18)) <= 5 and 6 <= g[2] <= 9)]
    check("a white bar across is the same stretch of every ring, whatever its turn, its size and its wiring: the top in the middle, clockwise as it goes right, a tenth of the picture 36° of them", bad == [], bad)
    n = [sum(bool(r) for r in ev("a => U.lit(a, true, 0.12)", (k + .5) / 6)) for k in range(6)]; on = [[bool(r) for r in ev("a => U.lit(a, true, 0.12)", (k + .5) / 6)].index(True) for k in range(6)]
    check("one that goes down runs through the tunnel, ring after ring, all of each", n == [1] * 6 and on == list(range(6)) and len(ev("U.lit(0.5 / 6, true, 0.12)[0]")) == 72, [n, on])
    a = ev("() => { const P = placesIn(zoneById('z'), project.fixtures[0]), L = Array.from({ length: 72 }, (_, i) => P[2 * i]).sort((a, b) => a - b); return [Math.max(...L.slice(1).map((x, i) => Math.abs(x - L[i] - 998 / 72))), L[0], 999 - L[71]]; }")
    check("evenly by length, and round from one edge onto the other", a[0] < .01 and abs(a[1] + a[2] - 998 / 72 - 1) < .1, a)

    # ---- 2. which way they go
    l = lines("[0, 1, 2].map(i => Object.assign({ type: 'circle', r: 100, pixels: 72 }, U.at3(0, 150 - 100 * i, 0, { rx: 90 })))"); top = ev("U.lit(0.5).map((on, k) => on.map(i => project.fixtures[k]._p3[3 * i + 2]).every(z => z > 90))"); right = ev("U.lit(0.75).map((on, k) => on.map(i => project.fixtures[k]._p3[3 * i]).every(x => x > 90))")
    check("rings lying level: from the top down, the front of each in the middle, its right to the right", [l[f'F{i}'][0] for i in range(3)] == [0, 1, 2] and all(top) and all(right), [l, top, right])
    l = lines("[0, 1, 2].map(i => Object.assign({ type: 'circle', r: 100, pixels: 72 }, U.at3(200 - 150 * i, 0, 0, { ry: 90 })))"); top = ev("U.lit(0.5).map((on, k) => on.map(i => project.fixtures[k]._p3[3 * i + 1]).every(y => y > 90))")
    check("a tunnel from side to side: from the left, the top in the middle", [l[f'F{i}'][0] for i in range(3)] == [2, 1, 0] and all(top), [l, top])
    l = lines("[0, 1, 2].map(i => Object.assign({ type: 'circle', r: 100, pixels: 40 }, U.at3(80 * i, 0, 100 - 80 * i, { ry: -45 })))"); check("one at an angle: from its front end on", [l[f'F{i}'][0] for i in range(3)] == [0, 1, 2], l)

    # ---- 3. arcs and strips, from end to end
    l = lines("[U.path(U.arc(-90, 90, 100, 100)), U.path(U.arc(90, -90, 100, 0)), U.path(U.arc(-90, 90, 100, -100), { reverse: true }), U.path(U.arc(270, 90, 100, -200))]")
    check("arcs, either way drawn or wired: from the left end to the right one, over the whole width; one that hangs too", l == {'F0': [0, 0, 100], 'F1': [1, 100, 0], 'F2': [2, 100, 0], 'F3': [3, 0, 100]}, l)
    got = ev("() => { U.rig([U.path(U.arc(-90, 90, 100, 0), { pixels: 90 })]); return U.angles(0.25); }"); check("evenly by length: a quarter of the way across is a quarter of the arc", got and abs(got[0][0] + 54) <= 3 and abs(got[0][1] + 36) <= 3, got)
    l = lines("[U.strip([0, 100, 0], [0, -100, 0]), U.strip([50, -100, 0], [50, 100, 0]), U.strip([100, 0, -100], [100, 0, 100]), U.strip([300, 0, 0], [200, 0, 0])]")
    check("strips: from the left, upright ones from the top down, those that go deep from the front", l == {'F0': [0, 0, 100], 'F1': [1, 100, 0], 'F2': [2, 100, 0], 'F3': [3, 100, 0]}, l)

    # ---- 4. several that go on one into another are one line
    ARCH = "(k, z, gap = 0, any = false) => { const l = U.strip([-200, -200, z], [-200, 200 - gap, z], { name: 'left' + k }), t = U.strip([200, 200, z], [-200, 200, z], { name: 'top' + k, pixels: 60 }), r = U.strip([200, 200 - gap, z], [200, -200, z], { name: 'right' + k }); return any ? [r, l, t] : [l, t, r]; }"
    whole = lambda l, n, ends: all(l[f'left{k}'] == [k, 0, ends[0]] and l[f'top{k}'] == [k, ends[2], ends[1]] and l[f'right{k}'] == [k, ends[3], 100] for k in range(n))
    l = lines(f"[0, 1, 2].flatMap(k => ({ARCH})(k, 100 - 100 * k, 0, k === 1))"); check("arches of three strips each, whatever their order and wiring: a line each, one strip after the other", whole(l, 3, (33, 33, 67, 67)), l)
    l = lines(f"[0, 1, 2].flatMap(k => ({ARCH})(k, 100 - 8 * k))"); check("the same with the arches close together: never one into the next", whole(l, 3, (33, 33, 67, 67)), l)
    l = lines(f"[0, 1].flatMap(k => ({ARCH})(k, 100 - 100 * k, 25))"); check("corners that don't quite touch, as in a model: still one line, the gaps left dark", all(l[f'left{k}'][0] == l[f'top{k}'][0] == l[f'right{k}'][0] == k and 30 <= l[f'left{k}'][2] < l[f'top{k}'][2] <= 35 for k in range(2)), l)
    l = lines("[0, 1].flatMap(k => [0, 1, 2, 3].map(q => U.path(U.arc(90 * q + 5, 90 * q + 85, 100, -100 * k), { name: 'r' + k + q, reverse: q % 2 === 1 })))"); got = ev("U.lit(0.5).map(a => a.length > 0)")
    check("a ring of four arcs with gaps between them: one ring, cut at the bottom, the bar at its top on the two that meet there", [l[f'r{k}{q}'][0] for k in range(2) for q in range(4)] == [0] * 4 + [1] * 4 and got == [True, False, False, True] * 2, [l, got])
    l = lines("[0, 1, 2].map(k => U.strip([-300 + 210 * k, 0, 0], [-100 + 210 * k, 0, 0]))"); check("strips in a row, end to end: one line", l == {'F0': [0, 0, 32], 'F1': [0, 34, 66], 'F2': [0, 68, 100]}, l)
    l = lines("[U.strip([-200, 0, 0], [200, 0, 0]), U.strip([-200, -5, 0], [200, -5, 0])]"); check("two strips along each other, close: a line each, not there and back", l == {'F0': [0, 0, 100], 'F1': [1, 0, 100]}, l)
    l = lines("[0, 1].map(k => Object.assign({ type: 'circle', r: 100, sweep: 320, start: 20, pixels: 60 }, U.at3(0, 0, -40 * k)))"); check("two rings open at the top, near each other: each its own line", l == {'F0': [0, 0, 100], 'F1': [1, 0, 100]}, l)
    ev("() => { U.rig([]); addShape('cube', {}); setSpace({ map: 'unroll' }); }"); l = ev("U.lines()"); check("a cube, three strips at each corner: a line for each strip, the front ones first", sorted(v[0] for v in l.values()) == list(range(12)) and all({v[1], v[2]} == {0, 100} for v in l.values()) and all(v[0] < 4 for k, v in l.items() if 'ront' in k), l)

    # ---- 4b. arms round a middle: from it outwards, one after the other round it
    # n arms of m bars each from r0 to r1 about c, the way at(angle, r) says; each wired as it comes, in any order
    ARMS = """(n, o = {}) => { const list = [], { from = 0, to = 360, m = 1, r0 = 40, r1 = 240, c = [0, 0, 0], at = (t, r) => [r * Math.sin(t), r * Math.cos(t), 0], name = 'a' } = o;
      for (let k = 0; k < n; k++) for (let j = 0; j < m; j++) { const t = (from + (to - from) * k / (to - from === 360 ? n : n - 1)) * Math.PI / 180, r = q => r0 + (r1 - r0) * (j + q) / m, p = [0, 1].map(q => at(t, r(q)).map((v, i) => r3(v + c[i]))); if ((k * 5 + j * 3) % 7 < 3) p.reverse(); list.push(U.strip(p[0], p[1], { name: `${name}${k}.${j}`, pixels: 20 })); }
      return list.map((s, i) => [(i * 7919) % 101, s]).sort((a, b) => a[0] - b[0]).map(a => a[1]); }"""
    # each arm's line, and whether it goes outwards (its bars' ends nearer the middle more to the left), by the arm's number
    outs = lambda c='[0, 0, 0]', name='a': ev("""([c, name]) => { freshLayout(); c = eval(c); const z = zoneById('z'), ys = [...new Set(project.fixtures.map(f => Math.round(placesIn(z, f)[1])))].sort((a, b) => a - b), out = {}; let good = true;
      for (const f of project.fixtures) { if (!f.name.startsWith(name)) continue; const P = placesIn(z, f), Q = f._p3, n = f._n, d = i => Math.hypot(Q[3 * i] - c[0], Q[3 * i + 1] - c[1], Q[3 * i + 2] - c[2]), k = +f.name.slice(name.length).split('.')[0]; if ((d(0) < d(n - 1)) !== (P[0] < P[2 * n - 2])) good = false; (out[k] || (out[k] = new Set())).add(ys.indexOf(Math.round(P[1]))); }
      return [good, Object.keys(out).map(k => [...out[k]])]; }""", [c, name])
    inturn = lambda o, n, first=0: o == [True, [[(k + first) % n] for k in range(n)]]
    rig = lambda js: ev("l => U.rig(eval('(' + l + ')'))", js)
    rig(f"({ARMS})(20)"); a = outs(); got = [ev("a => U.lit(a).map((on, k) => on.map(i => Math.round(Math.hypot(...project.fixtures[k]._p3.slice(3 * i, 3 * i + 2)))))", at) for at in (.25, .75)]; far = [[min(map(min, g)), max(map(max, g))] for g in got]
    check("a wheel of twenty arms, wired either way: from the middle outwards, all of them, the first line the one at the top, then clockwise; a bar across is a ring that grows", inturn(a, 20) and all(all(g) for g in got) and 75 <= far[0][0] <= far[0][1] <= 105 and 175 <= far[1][0] <= far[1][1] <= 205, [a, far])
    RIB = "at: (t, r) => { const k = (r - 40) / 200; return [r * Math.sin(t), 90 * Math.sin(Math.PI * Math.min(1, k * 1.15)) - 120 * k * k, r * Math.cos(t)]; }"
    rig(f"({ARMS})(20, {{ m: 5, {RIB} }})"); a = outs('[0, 40, 0]'); check("an umbrella of twenty ribs, five bars each, lying level: a line each, from the middle outwards, the first one at the front, then to the right", inturn(a, 20), a)
    rig(f"({ARMS})(3, {{ r0: 0 }})"); a = outs(); rig(f"({ARMS})(5, {{ r0: 0, from: 36, to: 396 }})"); b = outs(); check("a star of three that meet in the middle, one of five", inturn(a, 3) and inturn(b, 5), [a, b])
    rig(f"({ARMS})(9, {{ from: -90, to: 90 }})"); a = outs(); rig(f"({ARMS})(7, {{ from: 30, to: 150 }})"); b = outs(); check("a fan, up or to the side: from its first arm to its last", inturn(a, 9) and inturn(b, 7), [a, b])
    rig(f"({ARMS})(12, {{ r0: 20, r1: 200, at: (t, r) => [r * Math.sin(t), -r * 0.5, r * Math.cos(t)] }})"); a = outs('[0, 0, 0]'); check("a flat cone: from its top down, round it from the front", inturn(a, 12), a)
    rig(f"[...({ARMS})(12, {{ r0: 200, r1: 300 }}), Object.assign({{ type: 'circle', r: 180, pixels: 90, name: 'ring' }}, U.at3(0, 0, 0))]"); a = outs(); check("rays round a ring, and the ring: its line first, then the rays in turn, outwards", a[0] and a[1] == [[k + 1] for k in range(12)] and ev("U.lines().ring[0]") == 0, a)
    rig(f"[...({ARMS})(10, {{ c: [-320, 0, 0], name: 'l' }}), ...({ARMS})(10, {{ c: [320, 0, 0], name: 'r' }}), ...({ARMS})(6, {{ c: [0, 0, -500], name: 'b' }})]"); a = outs('[-320, 0, 0]', 'l'); b = outs('[320, 0, 0]', 'r'); c = outs('[0, 0, -500]', 'b')
    check("two wheels side by side and one behind: each its own, one after the other", a == [True, [[k] for k in range(10)]] and b == [True, [[10 + k] for k in range(10)]] and c == [True, [[20 + k] for k in range(6)]], [a, b, c])
    rig(f"({ARMS})(8, {{ m: 4, at: (t, r) => [r * Math.sin(t + r / 400), r * Math.cos(t + r / 400), 0] }})"); a = outs(); check("arms that curve, as a turbine's: outwards all the same", a[0] and sorted(k[0] for k in a[1]) == list(range(8)) and all(len(k) == 1 for k in a[1]), a)
    # what is no wheel is as it was: from left to right, else from the top down, else from the front
    keep = lambda js: (rig(js), ev("() => { freshLayout(); const z = zoneById('z'), was = findHubs, a = JSON.stringify(U.lines()); findHubs = () => {}; markGeom(); const b = JSON.stringify(U.lines()); findHubs = was; markGeom(); return a === b; }"))[1]
    k = {n: keep(js) for n, js in {'a cross': "[U.strip([-200, 0, 0], [200, 0, 0]), U.strip([0, -200, 0], [0, 200, 0])]", 'a comb': "Array.from({ length: 9 }, (_, i) => U.strip([0, 40 * i, 0], [160, 40 * i, 0]))", 'tubes hanging round a circle': "Array.from({ length: 12 }, (_, i) => U.strip([200 * Math.sin(i), 100, 200 * Math.cos(i)], [200 * Math.sin(i), -100, 200 * Math.cos(i)]))",
      'a window': "[-1, 0, 1].flatMap(i => [U.strip([100 * i, -150, 0], [100 * i, 150, 0]), U.strip([-150, 100 * i, 0], [150, 100 * i, 0])])", 'a ladder': "[U.strip([-50, -300, 0], [-50, 300, 0]), U.strip([50, -300, 0], [50, 300, 0]), ...Array.from({ length: 8 }, (_, i) => U.strip([-50, -260 + 70 * i, 0], [50, -260 + 70 * i, 0]))]"}.items()}
    for s in ('cube', 'pyramid', 'diamond', 'frames', 'arches', 'rings', 'column', 'spiral', 'sphere', 'dome', 'tubes'): ev("s => { U.rig([]); addShape(s, {}); setSpace({ map: 'unroll' }); }", s); k[s] = ev("() => { const was = findHubs, a = JSON.stringify(U.lines()); findHubs = () => {}; markGeom(); const b = JSON.stringify(U.lines()); findHubs = was; markGeom(); return a === b; }")
    check("a cross, a comb, a window, a ladder, tubes round a circle and the ready-made shapes: no arms in them, as they were", all(k.values()), k)

    # ---- 5. dots, a matrix, rings one inside another
    l = lines("[0, 1, 2].flatMap(k => Array.from({ length: 12 }, (_, i) => Object.assign({ type: 'dot', name: k + '.' + i, size: 20 }, U.at3(200 * Math.sin(i * Math.PI / 6), 200 * Math.cos(i * Math.PI / 6), 100 - 100 * k))))")
    check("dots in rings: a line for each ring, each dot where it is round it", all(l[f'{k}.{i}'][0] == k and abs(l[f'{k}.{i}'][1] - (50 + 100 * i / 12) % 100) <= 1 or l[f'{k}.{i}'][1] == 100 for k in range(3) for i in range(12)), l)
    l = lines("[...Array.from({ length: 7 }, (_, i) => Object.assign({ type: 'dot', size: 20 }, U.at3(200 * Math.sin((i - 3) * Math.PI / 6), 200 * Math.cos((i - 3) * Math.PI / 6), 0))), ...[3, 0, 4, 1, 2].map(i => Object.assign({ type: 'dot', size: 20 }, U.at3(100 * i, 0, -200)))]")
    check("in an arc and in a row: from the left end to the right one, in any order", [l[f'F{i}'][1] for i in range(7)] == [0, 17, 33, 50, 67, 83, 100] and [l[f'F{i}'][1] for i in range(7, 12)] == [75, 0, 100, 25, 50] and l['F0'][0] == 0 and l['F7'][0] == 1, l)
    ev("() => U.rig([...[0, 1, 2].map(k => Object.assign({ type: 'circle', r: 100, pixels: 40 }, U.at3(0, 0, -80 * k))), Object.assign({ type: 'matrix', w: 200, h: 100, cols: 20, rows: 10 }, U.at3(0, 0, -300, { ry: 180 }))])")
    m = ev("() => { const f = project.fixtures[3], z = zoneById('z'), P = placesIn(z, f), Q = f._p3; let ok = true; for (let i = 0; i < f._n; i++) for (const [a, b] of [[P[2 * i], Q[3 * i]], [-P[2 * i + 1], Q[3 * i + 1]]]) if (i && Math.sign(Math.round(a - (b === Q[3 * i] ? P[0] : -P[1]))) !== Math.sign(Math.round(b - (b === Q[3 * i] ? Q[0] : Q[1])))) ok = false; const y = Array.from(P).filter((_, k) => k % 2); return [ok, Math.min(...y), Math.max(...y), z.h * 3 / 4]; }")
    check("a matrix behind them: the picture it is, as seen from the front, in the last quarter", m[0] and m[1] > m[3] and m[2] < 640, m)
    l = lines("[60, 140, 100].map(r => ({ type: 'circle', r, pixels: 40 }))"); check("rings one inside another, on the canvas: the outer one first", [l[f'F{i}'][0] for i in range(3)] == [2, 0, 1], l)
    ok = ev("""() => { U.rig([Object.assign({ type: 'circle', r: 0.001, pixels: 8 }, U.at3(0, 0, 0)), U.strip([10, 10, 10], [10, 10, 10]), Object.assign({ type: 'dot', size: 5 }, U.at3(0, 0, 0)), Object.assign({ type: 'matrix', w: 2, h: 2, cols: 1, rows: 1 }, U.at3(0, 0, 0))]);
      return project.fixtures.every(f => placesIn(zoneById('z'), f).every(v => v > -Infinity)); }"""); check("what has no size at all still has a place", ok)

    # ---- 6. a zone's own only
    l = ev("""() => { U.rig([0, 1, 2].map(i => Object.assign({ type: 'circle', cx: 150, cy: 100 + 200 * i, r: 60, pixels: 40 }, U.at3(0, 0, -80 * i))).concat([U.strip([500, 0, 0], [900, 0, 0], { x1: 380, y1: 300, x2: 900, y2: 300, pixels: 40 })]),
      [{ id: 'z', w: 400, h: 640, space: { map: 'unroll' }, layers: [] }, { id: 'o', name: 'Other', x: 400, w: 600, h: 640, space: { map: 'flat', axis: 'z' }, layers: [] }]); const P = placesIn(zoneById('z'), project.fixtures[3]); return [U.lines(), Array.from(P).filter(v => v > -Infinity).length / 2, P[1]]; }""")
    check("a strip whose end comes over the edge has no line of its own there: that end is at the picture's foot", [l[0][f'F{i}'][0] for i in range(3)] == [0, 1, 2] and l[1] == 2 and l[2] == 639, l)

    # ---- 7. in the interface
    ev(f"() => {{ U.rig({TUNNEL}); setSpace(null); zoneById('z').layers = [Object.assign(newLayer('bar'), {{}})]; ui.sel.clear(); onSelection(); set3dView('both'); ui.rightTab = 'content'; renderRight(); }}"); wait(300); h0 = ev("hist.idx")
    pg.select_option('#mapping', 'unroll'); wait(200); sec = pg.locator('#rightBody .sec', has=pg.locator('#mapping'))
    check("chosen in the Content tab's list, with nothing else to set: a step of undo", ev("project.zones[0].space") == {'map': 'unroll'} and sec.locator('.row').count() == 0 and sec.locator('.mapsel svg').count() >= 1 and ev("hist.idx") == h0 + 1, [ev("project.zones[0].space"), ev("hist.idx") - h0])
    ev("() => { set3dView(false); ui.sel.clear(); onSelection(); }"); wait(600); ev("() => { flight2 = 0; for (const f of project.fixtures) f._fly = null; drawView(); }")
    x, y = ev("() => { const r = cv.getBoundingClientRect(), P = placesIn(zoneById('z'), project.fixtures[2]), [x, y] = toS(P[20], P[21]); return [r.left + x, r.top + y]; }"); pg.mouse.click(x, y); wait(); sel = ev("[...ui.sel]"); P0 = ev("Array.from(placesIn(zoneById('z'), project.fixtures[2]))"); D = ev("JSON.stringify(project.fixtures.map(f => [f.cx, f.cy, f.t3]))"); pg.mouse.move(x, y); pg.mouse.down(); pg.mouse.move(x + 60, y + 20, steps=4); pg.mouse.up(); wait(); P1 = ev("(freshLayout(), Array.from(placesIn(zoneById('z'), project.fixtures[2])))"); w = ev("project.zones[0].w - 2"); g = ev("60 / ui.view.zoom")
    off = max(abs(((q - p - g + 1.5 * w) % w) - w / 2) for p, q in zip(P0[::2], P1[::2])); check("the 2D shows the lines: one clicked is picked, and dragged it goes with the pointer, turning as the ring it is; the rig as it was", sel == ['F2'] and off < 12 and P1[1] > P0[1] + 5 and ev("JSON.stringify(project.fixtures.map(f => [f.cx, f.cy, f.t3]))") == D and pg.locator('.modal').count() == 0, [sel, off, P0[:2], P1[:2]]); ev("undo()"); wait()
    s = ev("() => { const z = zoneById('z'), a = U.lines(); storeScene(z); setSpace(null); const b = z.space || null; goScene(z, z.scenes[0], true); return [z.scenes[0].space, b, z.space, JSON.stringify(U.lines()) === JSON.stringify(a)]; }"); check("a scene keeps it and brings it back", s == [{'map': 'unroll'}, None, {'map': 'unroll'}, True], s)
    f = ev("() => { const a = JSON.stringify(U.lines()), t = serialize(); olm.loadProject(JSON.parse(t)); const b = JSON.stringify(U.lines()); return [a === b, serialize().length === t.length, fixSpace({ map: 'unroll', axis: 'x', turn: 3 }), fixSpace({ map: 'unrolled' })]; }"); check("saved and opened again, the same; what a file says of it repaired", f == [True, True, {'map': 'unroll'}, None], f)
    e = ev("() => { const a = JSON.stringify(U.lines()); project.fixtures.reverse(); markGeom(); return JSON.stringify(Object.entries(U.lines()).sort()) === JSON.stringify(Object.entries(JSON.parse(a)).sort()); }"); check("the order of the fixtures in the list doesn't matter", e)
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
