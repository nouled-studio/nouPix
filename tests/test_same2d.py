# The 3D changes nothing of what the 2D does: the last version without it (REF) and this one side by side with the same project, the
# same done by hand in both, and after each thing the same project, the same selected and the same bytes on their way to the lights.
# How the 2D looks is not compared: it goes on getting better.
# REF is taken from this repository's git; where its tag isn't there, there is nothing to compare with and the test says so.
#     python3 test_same2d.py [port] [part ...]     (the parts: hand tools play; with none, all, at once)
import difflib, json, os, re, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness
from harness import CHROME_ARGS, ROOT, app_error
REF = 'v1.7.2'
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8359
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:900] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)

# the project both have: something of everything the 2D has, its content standing still
PROJECT = r"""() => {
  localStorage.clear();
  const P = blankProject('Both'), saved = project; project = P; P.id = 'proj'; Object.assign(P.settings, { fps: 40, sceneShots: false, fade: 0 });
  const F = (type, name, o) => { P.fixtures.push(newFixture(type, Object.assign({ id: 'f' + P.fixtures.length, name }, o))); }, id = n => P.fixtures.find(f => f.name === n).id;
  F('line', 'Strip A', { x1: 60, y1: 60, x2: 360, y2: 60, pixels: 31 }); F('line', 'Strip B', { x1: 60, y1: 100, x2: 360, y2: 160, pixels: 31, order: 'GRB', reverse: true });
  [[60, 220], [120, 230], [230, 220], [260, 260]].forEach(([x, y], i) => F('line', 'Bar ' + (i + 1), { x1: x, y1: y, x2: x, y2: y + 200, pixels: 21 }));
  F('matrix', 'Screen', { cx: 540, cy: 160, w: 240, h: 160, cols: 24, rows: 16, snake: true }); F('circle', 'Ring', { cx: 780, cy: 140, r: 70, pixels: 48 }); F('circle', 'Oval', { cx: 900, cy: 330, r: 80, ry: 40, rot: 20, pixels: 60 });
  F('dot', 'PAR 1', { cx: 440, cy: 330, size: 40 }); F('dot', 'PAR 2', { cx: 500, cy: 330, size: 40 }); F('path', 'Path', { pts: [420, 420, 520, 470, 620, 410, 700, 480], pixels: 40 }); F('path', 'Curve', { pts: [400, 560, 560, 540, 720, 590], ctl: [0, 0, 40, -40, -40, 0, 40, 0, -40, 20, 0, 0], pixels: 50 });
  F('line', 'Locked', { x1: 820, y1: 520, x2: 960, y2: 520, pixels: 15, locked: true }); F('line', 'Off', { x1: 820, y1: 560, x2: 960, y2: 560, pixels: 15, enabled: false }); F('line', 'Sixteen', { x1: 820, y1: 600, x2: 960, y2: 600, pixels: 15, bits: 16, curve: 'square' });
  F('line', 'White', { x1: 60, y1: 560, x2: 360, y2: 560, pixels: 30, order: 'RGBW' }); F('line', 'Tunable', { x1: 60, y1: 600, x2: 360, y2: 600, pixels: 30, order: 'WC' }); F('line', 'Pitched', { x1: 60, y1: 500, x2: 360, y2: 500, pixels: 31, pitchLock: 10 });
  P.groups.push({ id: 'gbars', name: 'Bars', tag: '#ff4d4d', open: true }, { id: 'gpar', name: 'PARs', tag: '', open: false, level: 0.6 });
  for (const f of P.fixtures) if (f.name.startsWith('Bar')) f.group = 'gbars'; else if (f.name.startsWith('PAR')) f.group = 'gpar';
  const C = (o, ...outs) => P.controllers.push(newController(Object.assign({ outputs: outs.length, chains: outs.map(l => l.map(id)) }, o)));
  C({ id: 'c1', name: 'Front', ip: '10.0.0.50', upo: 2 }, ['Strip A', 'Strip B'], ['Bar 1', 'Bar 2'], ['Bar 3', 'Bar 4'], ['Screen']); C({ id: 'c2', name: 'Pixels', ip: '10.0.0.51', mode: 'pixels', pxOut: 100, startUniverse: 20 }, ['Ring', 'Oval'], ['Path']);
  C({ id: 'c3', name: 'Pars', ip: '10.0.0.52', mode: 'manual', startUniverse: 40 }, ['PAR 1', 'PAR 2']); C({ id: 'c4', name: 'WLED', ip: '10.0.0.53', protocol: 'ddp', mode: 'pixels', pxOut: 300, startUniverse: 0 }, ['Curve']); C({ id: 'c5', name: 'Stage', ip: '10.0.0.54', protocol: 'sacn', upo: 1, startUniverse: 60 }, ['White'], ['Sixteen']);
  let k = 0; const L = (src, params, o) => Object.assign(newLayer(src), { id: 'l' + ++k, params: params ? { [src]: params } : {} }, o || {}), S = (id, name, layers, o) => Object.assign({ id, name, fade: 0, layers }, o);
  const Z = P.zones[0]; Object.assign(Z, { id: 'z0', name: 'All', tag: '' });
  Z.scenes = [S('s1', 'Blue wash', [L('b-solid', { color: [0, 0.2, 1, 1] })]), S('s2', 'Warm', [L('b-gradient', { speed: 0 })], { fade: 2 }), S('s3', 'Bars and shape', [L('b-bars', { speed: 0 }), L('b-shape', { shape: 3 }, { opacity: 0.6, blend: 'add' })], { fade: 1.5 }), S('s4', 'Checks', [L('b-checker', { rate: 0, scroll: 0 })])];
  Z.layers = cloneLayers(Z.scenes[2].layers); Z.scene = 's3';
  P.zones.push(newZone({ id: 'z1', name: 'Left', x: 40, y: 200, w: 240, h: 280, opacity: 0.8, layers: [L('b-solid', { color: [1, 0.3, 0, 0.5] })], scenes: [S('t1', 'Orange', [L('b-solid', { color: [1, 0.3, 0, 0.5] })]), S('t2', 'Green', [L('b-solid', { color: [0, 1, 0.2, 1] })])] }));
  P.zones.push(newZone({ id: 'z2', name: 'Right', x: 700, y: 60, w: 280, h: 340, through: false, layers: [L('b-rainbow', { speed: 0 })], scenes: [] }));
  P.cueLists.push(newCueList({ id: 'q', name: 'Show', cues: [newCue({ id: 'q1', num: '1', name: 'Doors', actions: [newCueAction('z0', { scene: 's1', level: 0.7, fade: 0 }), newCueAction('z1', { kind: 'stop', fade: 0 })] }), newCue({ id: 'q2', num: '2', name: 'Opening', actions: [newCueAction('z0', { scene: 's4', level: 1, fade: 0 })] })] }));
  const J = JSON.stringify(P, replacer); project = saved; olm.loadProject(JSON.parse(J));
  Object.assign(ui, { rightHidden: false, leftHidden: false, srcFilter: '', showWiring: false, rightTab: 'inspector', dockTab: 'scenes', dockCollapsed: false, zone: 'z0', layer: null });
  ui.sel.clear(); renderAll(); onSelection(); fitView();
  window.PICK = (...ns) => { ui.sel = new Set(ns.map(n => project.fixtures.find(f => f.name === n).id)); onSelection(); };
}"""
SEED = "(() => { let s = 12345; Math.random = () => { s = (s * 16807) % 2147483647; return s / 2147483647; }; })();"

def plain(p):   # a project as text, its made-up ids by their order
    ids = {}
    def walk(v):
        for k, x in v.items() if isinstance(v, dict) else enumerate(v):
            if k == 'id' and isinstance(x, str): ids.setdefault(x, f'#{len(ids)}')
            if isinstance(x, (dict, list)): walk(x)
    p = dict(p, sources=[s for s in p.get('sources', []) if not s.get('builtin')]); walk(p); t = json.dumps(p, sort_keys=True, indent=0)
    for a, b in ids.items(): t = t.replace(f'"{a}"', f'"{b}"')
    return t.split('\n')

class Both:   # REF's page and this one's, the same done in each
    def __init__(self, br):
        self.pages = []
        for port in PORTS:
            pg = br.new_context(viewport={"width": 1440, "height": 900}).new_page(); pg.add_init_script(SEED); pg.errs = []
            pg.on("pageerror", lambda e, pg=pg: pg.errs.append(str(e))); pg.on("console", lambda m, pg=pg: pg.errs.append(m.text[:300]) if app_error(m) else None)
            pg.goto(f"http://127.0.0.1:{port}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); self.pages.append(pg)
        self.ev(PROJECT); self.wait(700); self.same("the project as it opens")
    def ev(self, js, arg=None): return [pg.evaluate(js, arg) for pg in self.pages]
    def do(self, fn): [fn(pg) for pg in self.pages]
    def wait(self, ms=200): self.pages[0].wait_for_timeout(ms); self.pages[1].wait_for_timeout(60)
    def key(self, *ks): self.do(lambda pg: [pg.keyboard.press(k) for k in ks]); self.wait(420)
    def other(self):   # how many bytes differ in the frame each sends
        return self.pages[1].evaluate("b => { const u = outFrame.u8; if (u.length !== b.length) return `${b.length} and ${u.length} bytes`; let n = 0; for (let i = 0; i < b.length; i++) if (u[i] !== b[i]) n++; return n; }", self.pages[0].evaluate("() => Array.from(outFrame.u8)"))
    def same(self, name):   # the project, what is selected, the tool, and every byte for the lights
        a, b = (plain(json.loads(pg.evaluate("serialize()"))) for pg in self.pages); s = self.ev("() => [[...ui.sel].map(id => fxById(id).name).sort().join(), ui.tool, ui.rightTab]")
        d = [l for l in difflib.unified_diff(a, b, lineterm='', n=0) if l[:3] not in ('---', '+++') and l[:2] != '@@'] + ([s] if s[0] != s[1] else []); n = self.other()
        if n: self.wait(500); n = self.other()   # (a frame still on its way)
        check(name, not d and n == 0, [d[:8], f'of the light: {n}'])
    def at(self, x, y): return self.pages[0].evaluate("([x, y]) => { const r = cv.getBoundingClientRect(), [a, b] = toS(x, y); return [r.left + a, r.top + b]; }", [x, y])
    def drag(self, p, q, *keys):
        (x0, y0), (x1, y1) = self.at(*p), self.at(*q)
        for pg in self.pages: pg.mouse.move(x0, y0); pg.mouse.down(); [pg.keyboard.down(k) for k in keys]; pg.mouse.move(x1, y1, steps=5); pg.mouse.up(); [pg.keyboard.up(k) for k in keys]
        self.wait(430)
    def click(self, x, y, n=1): X, Y = self.at(x, y); self.do(lambda pg: pg.mouse.click(X, Y, click_count=n)); self.wait(120)
    def pick(self, *names): self.ev("n => PICK(...n)", list(names)); self.wait(90)
    def end(self, what): errs = [pg.errs[:3] for pg in self.pages]; check(f"no errors on either page ({what})", not any(errs), errs); [pg.context.close() for pg in self.pages]

# ---------- the parts
def hand(br):
    B = Both(br)
    B.click(200, 60); B.same("a strip clicked"); B.drag((200, 60), (243, 97)); B.same("dragged"); B.drag((243, 97), (300, 60), 'Shift'); B.same("dragged with Shift"); B.drag((260, 60), (283, 71), 'Alt'); B.same("with Alt")
    B.key('Control+z'); B.same("undone"); B.key('Control+z', 'Control+y'); B.same("undone and redone"); B.pick('Strip B'); B.drag((360, 160), (390, 230)); B.same("an end dragged"); B.drag((60, 100), (71, 133), 'Shift'); B.same("an end with Shift")
    B.pick('Pitched'); B.drag((360, 500), (433, 500)); B.same("a locked pitch, by its end"); B.pick('Screen'); B.drag((660, 240), (700, 280)); B.same("a matrix, by its corner"); B.pick('Ring'); B.drag((850, 140), (880, 140)); B.same("a ring, by its frame"); B.pick('Oval'); B.drag((900, 330), (850, 300)); B.same("an oval moved")
    B.pick('Path'); B.drag((520, 470), (533, 433)); B.same("a point of a path"); B.pick('Curve'); B.drag((560, 540), (571, 511)); B.same("a point of a curve"); B.click(571, 511, 2); B.same("a point double-clicked"); B.key('Escape')
    B.drag((30, 200), (290, 480)); B.same("a frame drawn round some"); B.drag((60, 300), (95, 312)); B.same("all moved together"); B.key('ArrowRight', 'ArrowDown', 'Shift+ArrowLeft'); B.same("the arrow keys"); B.key('r'); B.same("R"); B.key('Shift+R'); B.same("Shift R")
    B.key('Control+d'); B.same("duplicated"); B.key('Control+c', 'Control+v'); B.same("copied and pasted"); B.key('Control+g'); B.same("grouped"); B.key('Control+Shift+G'); B.same("ungrouped"); B.key('Delete'); B.same("deleted"); B.key('Control+z', 'Control+z'); B.same("undone twice"); B.key('Control+a'); B.same("all selected"); B.key('Escape')
    for a in ('left', 'hcenter', 'right', 'top', 'vcenter', 'bottom'): B.pick('Bar 2', 'Bar 3', 'Strip A'); B.ev("a => alignSel(a)", a); B.wait(); B.same(f"aligned {a}")
    for a in ('h', 'v'): B.pick('Bar 1', 'Bar 2', 'Bar 3', 'Strip A'); B.ev("a => distributeSel(a)", a); B.wait(); B.same(f"distributed {a}")
    B.pick('Ring'); B.ev("() => alignSel('left')"); B.wait(); B.same("one aligned with the canvas"); B.end('by hand')

def tools(br):
    B = Both(br)
    for t, p, q in (('line', (100, 480), (333, 441)), ('matrix', (420, 400), (560, 520)), ('circle', (640, 300), (700, 341)), ('dot', (640, 300), (663, 320))):
        B.ev("t => setTool(t)", t); B.drag(p, q); B.same(f"a {t} drawn"); B.ev("t => setTool(t)", t); B.click(700, 520); B.wait(); B.same(f"a click with the {t} tool"); B.ev("() => setTool('select')")
    B.ev("() => setTool('path')"); [B.click(*p) for p in ((420, 60), (640, 83), (560, 260))]; B.key('Backspace'); B.click(500, 300); B.key('Enter'); B.same("a path"); B.ev("() => setTool('pen')"); B.drag((420, 60), (450, 90)); B.drag((640, 80), (670, 40)); B.click(560, 260); B.key('Enter'); B.same("a curve")
    B.ev("() => setTool('zone')"); B.drag((420, 203), (621, 420)); B.same("a zone drawn"); B.key('Delete'); B.same("deleted"); B.key('Control+z'); B.same("and undone"); B.ev("() => selectZone(zoneById('z1'))"); B.drag((280, 480), (301, 502)); B.same("a zone resized"); B.ev("() => setTool('select')")
    for lab, v in (('Pixels', '40'), ('Length', '400')): B.pick('Strip A'); B.do(lambda pg: (pg.locator(f"#rightBody input[aria-label='{lab}']").first.fill(v), pg.keyboard.press('Enter'))); B.wait(430); B.same(f"{lab} typed")
    B.pick('Strip A', 'Strip B', 'Ring'); B.do(lambda pg: pg.locator("#rightBody button:has-text('90°')").first.click()); B.wait(); B.same("turned by its button"); B.do(lambda pg: pg.click('#btnGroup')); B.wait(430); B.same("grouped by its button"); B.do(lambda pg: pg.click('#btnLock')); B.wait(430); B.same("locked by its button")
    B.do(lambda pg: pg.locator("#fxList li[data-id]").nth(2).click()); B.do(lambda pg: pg.locator("#fxList li[data-id]").nth(6).click(modifiers=['Shift'])); B.wait(); B.same("a run of the list"); B.do(lambda pg: pg.locator("#fxList li.grp").first.click()); B.wait(); B.same("a group of the list"); B.click(780, 70, 2); B.same("a fixture double-clicked"); B.end('the tools')

def play(br):
    B = Both(br); z = "const Z = project.zones[0], [Y, X] = project.zones.slice(1); "
    for name, js in {
      'a scene cut in': "goScene(Z, Z.scenes[0], true)", "a zone's level": "setZoneOpacity(Z, 0.4)", 'one over another': "goScene(Y, Y.scenes[1], true)", 'see-through onto the zones below': "setZoneThrough(X, true); X.layers[0].opacity = 0.5", 'the X-Fader': "Object.assign(project.xfade, { on: true, a: 'z0', b: 'z1' }); setXfade(0.3)",
      'the master': "project.xfade.on = false; project.settings.master = 0.5", "a group's dimmer": "setGroupLevel(project.groups[0], 0.3)", 'a fixture dimmed, another curve': "project.fixtures[0].dimmer = 0.5; project.fixtures[1].curve = 'square'", 'blackout': "toggleBlackout()", 'and back': "toggleBlackout(); project.settings.master = 1",
      'a cue': "cueGo(project.cueLists[0])", 'the next one': "cueGo(project.cueLists[0])", 'a zone stopped': "stopZone(X)", 'Highlight: Spotlight': "PICK('Strip A'); setHighlight(true, 'spot')", 'Flood': "setHighlight(true, 'flood')", 'Highlight off': "setHighlight(false)", 'a colour macro': "goScene(Z, Z.scenes[0], true); setMacro('color1', { on: true, h: 30, s: 1, v: 1 })" }.items():
        B.ev("() => { " + z + js + "; }"); B.wait(700); B.same(name)
    B.end('playing')

PARTS = {'hand': hand, 'tools': tools, 'play': play}
def ref_tree(to):
    try: subprocess.run(f'git archive {REF} | tar -x -C "{to}"', shell=True, cwd=ROOT, check=True, stderr=subprocess.DEVNULL); return os.path.exists(os.path.join(to, 'noupix.py'))
    except (OSError, subprocess.CalledProcessError): return False

if len(sys.argv) > 2:
    from playwright.sync_api import sync_playwright
    PORTS, bridges = [PORT, PORT + 1], []
    with tempfile.TemporaryDirectory() as tmp:
        if not ref_tree(tmp): sys.exit(f"FAILED: no {REF} in this repository's git")
        try:
            for tree, port in zip((tmp, ROOT), PORTS): harness.WEFT = tree; bridges.append(harness.start_bridge(port))
            with sync_playwright() as pw:
                br = pw.chromium.launch(args=CHROME_ARGS); [PARTS[p](br) for p in sys.argv[2:]]; br.close()
        finally: [b.terminate() for b in bridges]
else:
    with tempfile.TemporaryDirectory() as tmp: there = ref_tree(tmp)
    if not there: print(f"PASS skipped: no {REF} in this repository's git to compare with")
    runs = [subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), str(PORT + 2 * i), p], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8') for i, p in enumerate(PARTS if there else [])]
    for r in runs:
        t = r.communicate()[0]; print('\n'.join(l for l in t.split('\n') if not l.startswith('FAILED:')).strip(), flush=True)
        fails += re.findall(r'^FAIL (.*?)(?:  |$)', t, re.M) or ([] if r.returncode == 0 else ['a part that did not finish'])
print("FAILED: " + (", ".join(fails) if fails else "none"))
sys.exit(1 if fails else 0)
