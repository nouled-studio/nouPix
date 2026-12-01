# Paint: interactive content painted with light. The built-in (found as interactive, a lit thumbnail), nothing painted
# when it starts, strokes from a pad lighting the zone's fixtures in their colour (red over red stays red, never white),
# the brushes and the eraser, the layers below showing where nothing is painted, Motion (Still keeps it, Fade takes it
# away, Drift moves it, Pulse breathes), Clear, nothing of it in the project file; the Content tab's section; the
# Interact window as the Paint pad (the dock, the colour wheel, painting with the mouse, Clear held, Done); the Remote
# page's Interact on a zone playing Paint (the pad, a stroke reaching the computer, Motion both ways), an HTTP trigger
# refused.
import os, sys, time, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, start_bridge, app_error
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8276
RP = PORT + 1
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:300] if detail != "" else ""), flush=True); ok or fails.append(name)

bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); pg = br.new_page(viewport={"width": 1440, "height": 950})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e))); pg.on("console", lambda m: errs.append(m.text) if app_error(m) else None)
    pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected")
    ev = pg.evaluate
    time.sleep(0.3)

    # ---------- the built-in
    s = ev("(() => { const s = srcById('b-paint'); return s && [s.kind, s.name, isTouchSource(s), srcTags(s).includes('interactive'), srcFacets(s).type]; })()")
    check("Paint is a built-in source, interactive, among the generators", s == ["paint", "Paint", True, True, "generator"], s)
    ev("drawThumb(srcById('b-paint'), true)"); time.sleep(0.3)
    lit = ev("(() => { const c = thumbs.get('b-paint'), d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] + d[i + 1] + d[i + 2] > 120) n++; return n; })()")
    check("its thumbnail shows a few strokes of light", lit > 100, lit)

    # ---------- a zone that plays it: nothing painted at first
    # one zone over the whole canvas, playing Paint alone
    ev("""(() => { olm.loadProject(demoProject()); const s = olm.project.settings, z = olm.project.zones[0]; olm.project.zones = [z];
      Object.assign(z, { x: 0, y: 0, w: s.compW, h: s.compH, opacity: 1 }); z.layers = [newLayer('b-paint')]; z.scene = null; ui.zone = z.id; ui.rightTab = 'content'; commit(); renderAll(); })()""")
    time.sleep(0.6)
    Z = "olm.project.zones[0]"
    zid = ev(Z + ".id")
    painted = lambda: ev(f"(() => {{ const P = paintOfZone({Z}), d = P.x.getImageData(0, 0, P.w, P.h).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 20) n++; return n; }})()")
    litFx = lambda: ev("(() => { let n = 0, r = 0, g = 0, b = 0; for (const f of olm.project.fixtures) for (let i = 0; i < f._n; i++) { const R = f._col[3 * i], G = f._col[3 * i + 1], B = f._col[3 * i + 2]; if (R + G + B > 60) { n++; r = Math.max(r, R); g = Math.max(g, G); b = Math.max(b, B); } } return [n, r, g, b]; })()")
    check("the zone plays Paint, and nothing is painted when it starts", ev(f"zonePaints({Z})") and painted() == 0 and ev(f"paintLife({Z})") == "still", painted())
    check("…so its fixtures stay dark", litFx()[0] == 0, litFx())

    # ---------- strokes
    stroke = lambda b, pts, fresh=1, fid=1: ev(f"paintInput('{zid}', {json.dumps({'b': b, 'f': [[fid, fresh, pts]], 'up': [fid]})}, 'test')")
    across = [0.1 + i * 0.04 for i in range(21)]
    line = lambda y: sum(([x, y] for x in across), [])
    for k in range(5): stroke({"c": "#ff0000", "k": "glow", "s": 4}, line(0.5))
    time.sleep(0.5)
    mx = ev(f"(() => {{ const P = paintOfZone({Z}), d = P.x.getImageData(0, 0, P.w, P.h).data; let r = 0, g = 0, b = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) {{ r = Math.max(r, d[i]); g = Math.max(g, d[i + 1]); b = Math.max(b, d[i + 2]); }} return [r, g, b]; }})()")
    check("five red strokes over each other: still red, never white", mx[0] == 255 and mx[1] < 10 and mx[2] < 10, mx)
    f = litFx()
    check("the fixtures under the stroke light up in red", f[0] > 10 and f[1] > 150 and f[2] < 40 and f[3] < 40, f)
    n0 = painted()
    stroke({"c": "#00e1ff", "k": "neon", "s": 2}, line(0.2))
    stroke({"c": "rainbow", "k": "smoke", "s": 3}, line(0.8))
    time.sleep(0.6)
    check("Neon and Smoke paint too", painted() > n0, (n0, painted()))
    n1 = painted()
    stroke({"c": "#ffffff", "k": "glow", "s": 5, "e": 1}, line(0.5))
    check("the eraser wipes what it goes over", painted() < n1 - 500, (n1, painted()))
    # the layers below show through where nothing is painted
    ev(f"(() => {{ const z = {Z}; z.layers = [newLayer('b-rainbow'), newLayer('b-paint')]; commit(); }})()"); time.sleep(0.4)
    a = ev(f"(() => {{ renderSource(srcById('b-paint'), {{ params: {{}} }}, 64, 40, {Z}); const d = mctx.getImageData(0, mediaCanvas.height - 40, 64, 40).data; let clear = 0; for (let i = 3; i < d.length; i += 4) if (d[i] === 0) clear++; return clear; }})()")
    check("where nothing is painted it is see-through, so the layers below show", a > 500, a)
    ev(f"(() => {{ const z = {Z}; z.layers = [newLayer('b-paint')]; commit(); }})()")

    # ---------- Motion
    ev(f"paintInput('{zid}', {{ clear: 1 }})")
    check("Clear wipes it all", painted() == 0)
    stroke({"c": "#00ff3c", "k": "glow", "s": 4}, line(0.5)); time.sleep(1.5)
    n2 = painted()
    check("Still: it stays as painted", n2 > 1000 and abs(painted() - n2) < 50, (n2, painted()))
    ev(f"paintInput('{zid}', {{ life: 'drift' }})")
    snap = f"(() => {{ const P = paintOfZone({Z}); return Array.from(P.x.getImageData(0, 0, P.w, P.h).data.filter((v, i) => i % 4 === 3)); }})()"
    a0 = ev(snap); time.sleep(2.5); a1 = ev(snap)
    moved = sum(1 for u, v in zip(a0, a1) if abs(u - v) > 40)
    check("Drift: it moves and swirls by itself, slowly (a line still a line, not a cloud)", moved > 500 and painted() < n2 * 2.5, (moved, n2, painted()))
    ev(f"paintInput('{zid}', {{ life: 'pulse' }})")
    br_ = ev(f"[0, 0.25, 0.5].map(p => Math.round(paintBright(paintOfZone({Z}), p) * 100))")
    check("Pulse: full on the beat, dim between", br_[0] == 100 and br_[2] < 40, br_)
    ev(f"paintInput('{zid}', {{ life: 'fade' }})")
    time.sleep(7)
    check("Fade: it goes away by itself, to nothing", painted() == 0, painted())
    check("none of it is saved in the project", "paint" not in json.dumps([L for z in json.loads(ev("serialize()"))["zones"] for L in z["layers"] if L.get("src") != "b-paint"]) and '"life"' not in ev("serialize()"))
    ev(f"paintInput('{zid}', {{ life: 'still' }})")

    # ---------- the Content tab
    ev("(() => { ui.rightTab = 'content'; renderRight(); })()"); time.sleep(0.3)
    sec = pg.locator("#rightBody .sec", has_text="Motion")
    check("the Content tab: Paint's Motion, Interact and Clear", sec.count() == 1 and sec.locator("button", has_text="Interact").count() == 1 and sec.locator("button", has_text="Clear").count() == 1)
    sec.locator(".seg button", has_text="Drift").click(); time.sleep(0.2)
    check("…Motion set there is the painting's", ev(f"paintLife({Z})") == "drift")
    ev(f"paintInput('{zid}', {{ life: 'still' }})")

    # ---------- the Interact window: the Paint pad
    with pg.expect_popup() as pi: pg.locator("#rightBody .sec button", has_text="Interact").click()
    win = pi.value; time.sleep(0.8)
    win.set_viewport_size({"width": 900, "height": 560}); time.sleep(0.3)
    dock = win.locator(".ppad .pp-dock .pp-db")
    check("Interact opens the Paint pad: Color, Brush, Size, Motion, Erase; Done and Clear", [t.strip().upper() for t in dock.all_inner_texts()] == ["COLOR", "BRUSH", "SIZE", "MOTION", "ERASE"]
          and win.locator(".pp-top .pp-tb", has_text="Done").count() == 1 and win.locator(".pp-clear").count() == 1, dock.all_inner_texts())
    check("…nothing painted on it at first", painted() == 0)
    win.locator(".pp-db[data-k=color]").click(); time.sleep(0.3)
    wb = win.locator(".pp-wheel").bounding_box()
    win.mouse.click(wb["x"] + wb["width"] * 0.985, wb["y"] + wb["height"] * 0.5); time.sleep(0.2)
    hexv = win.locator(".pp-hex").inner_text()
    check("the colour wheel: its right edge is red", hexv.lower().startswith("#ff") and int(hexv[3:5], 16) < 40 and int(hexv[5:7], 16) < 40, hexv)
    ab = win.locator(".pp-area").bounding_box()
    win.mouse.click(ab["x"] + 20, ab["y"] + 20); time.sleep(0.3)   # a tap on the pad closes the sheet
    check("a tap on the pad closes the sheet", win.locator(".pp-sheet.on").count() == 0)
    win.mouse.move(ab["x"] + ab["width"] * 0.25, ab["y"] + ab["height"] * 0.5); win.mouse.down()
    for k in range(20): win.mouse.move(ab["x"] + ab["width"] * (0.25 + k * 0.02), ab["y"] + ab["height"] * 0.5); time.sleep(0.02)
    win.mouse.up(); time.sleep(0.4)
    mx = ev(f"(() => {{ const P = paintOfZone({Z}), d = P.x.getImageData(0, 0, P.w, P.h).data; let r = 0, g = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 3] > 200) {{ r = Math.max(r, d[i]); g = Math.max(g, d[i + 1]); }} return [painted(), r, g]; }})()".replace("painted()", "0"))
    check("dragging the mouse on it paints the zone, in the colour picked", painted() > 300 and mx[1] > 200 and mx[2] < 60, (painted(), mx))
    shown = win.evaluate("(() => { const c = document.querySelector('.pp-area canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 150 && d[i + 1] < 80) n++; return n; })()")
    check("…and the pad shows the painting", shown > 100, shown)
    win.locator(".pp-db[data-k=life]").click(); time.sleep(0.2)
    win.locator(".pp-sheet .pp-tile[data-v=fade]").click(); time.sleep(0.2)
    check("Motion from the pad: the painting's", ev(f"paintLife({Z})") == "fade")
    ev(f"paintInput('{zid}', {{ life: 'still' }})"); time.sleep(0.1)
    cb = win.locator(".pp-clear").bounding_box()
    win.mouse.move(cb["x"] + cb["width"] / 2, cb["y"] + cb["height"] / 2); win.mouse.down(); time.sleep(0.15); win.mouse.up(); time.sleep(0.2)
    check("a short press on Clear wipes nothing (it says to hold)", painted() > 300 and "Hold" in win.locator(".pp-hint").inner_text())
    win.mouse.down(); time.sleep(0.8); win.mouse.up(); time.sleep(0.2)
    check("held half a second, Clear wipes it", painted() == 0)
    win.locator(".pp-db[data-k=erase]").click(); time.sleep(0.1)
    check("Erase is a switch, lit while on", "on" in (win.locator(".pp-db[data-k=erase]").get_attribute("class") or ""))
    win.locator(".pp-top .pp-tb", has_text="Done").click(); time.sleep(0.5)
    check("Done closes the window", win.is_closed())

    # ---------- the Remote page
    ev(f"(() => {{ remote.cfg = {{ on: true, port: {RP}, password: 'x' }}; remoteConfigure(); }})()")
    pg.wait_for_function("remote.status && remote.status.on", timeout=8000)
    st = ev("remoteState().zones.map(z => [z.id, z.touch, z.paint])")
    mine = [x for x in st if x[0] == zid][0]
    check("the phones are told the zone plays Paint, with its Motion and shape", mine[1] and mine[2] and mine[2]["life"] == "still" and mine[2]["aspect"] > 0, mine)
    ph = br.new_page(viewport={"width": 390, "height": 800}, has_touch=True)
    ph.on("pageerror", lambda e: errs.append("phone: " + str(e)))
    ph.goto(f"http://127.0.0.1:{RP}/remote")
    ph.wait_for_function("document.querySelectorAll('.zone').length > 0", timeout=10000); time.sleep(0.4)
    card = ph.locator(f".zone[data-id='{zid}']")
    card.locator(".tint").click(); time.sleep(0.6)
    check("Interact on the phone opens the Paint pad", ph.locator(".ppad .pp-dock").is_visible() and ph.locator(".tpadr").count() == 0)
    ab = ph.locator(".pp-area").bounding_box()
    ph.mouse.move(ab["x"] + ab["width"] * 0.2, ab["y"] + ab["height"] * 0.5); ph.mouse.down()
    for k in range(20): ph.mouse.move(ab["x"] + ab["width"] * (0.2 + k * 0.03), ab["y"] + ab["height"] * 0.5); time.sleep(0.03)
    ph.mouse.up()
    ok = True
    try: pg.wait_for_function(f"(() => {{ const P = paintOfZone(olm.project.zones[0]), d = P.x.getImageData(0, 0, P.w, P.h).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 20) n++; return n > 300; }})()", timeout=4000)
    except Exception: ok = False
    check("a stroke on the phone paints the zone on the computer", ok, painted())
    local = ph.evaluate("(() => { const c = document.querySelector('.pp-area canvas'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i + 2] > 150) n++; return n; })()")
    check("…and shows on the phone's pad as it is drawn", local > 100, local)
    ph.locator(".pp-db[data-k=life]").click(); time.sleep(0.2)
    ph.locator(".pp-sheet .pp-tile[data-v=drift]").click(); time.sleep(0.5)
    check("Motion from the phone sets the painting's", ev(f"paintLife({Z})") == "drift")
    ev(f"(() => {{ paintInput('{zid}', {{ life: 'pulse' }}); remoteChanged(); }})()")
    ok = True
    try: ph.wait_for_function("document.querySelector('.pp-db[data-k=life] svg').innerHTML.includes('M3 12h4')", timeout=4000)
    except Exception: ok = False
    check("…and the computer's Motion shows on the phone", ok)
    r = ev(f"(() => {{ paintInput('{zid}', {{ clear: 1 }}); remoteFromDevice('c9', 'http', {{ op: 'paint', zone: '{zid}', f: [[1, 1, [0.5, 0.5, 0.6, 0.5]]] }}); const P = paintOfZone(olm.project.zones[0]), d = P.x.getImageData(0, 0, P.w, P.h).data; let n = 0; for (let i = 3; i < d.length; i += 4) if (d[i] > 20) n++; return n; }})()")
    check("an HTTP trigger can't paint", r == 0, r)
    ph.locator(".pp-top .pp-tb", has_text="Done").click(); time.sleep(0.3)
    check("Done closes the phone's pad", ph.locator(".ppad").count() == 0)
    ev("(() => { remote.cfg.on = false; remoteConfigure(); })()")

    check("no errors in the page", not errs, errs[:3])
    br.close()
finally:
  bridge.terminate()
print("FAILED: " + (", ".join(fails) if fails else "none"))
