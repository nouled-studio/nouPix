# A timeline's lanes, and its clips copied and pasted, by hand. Lanes: + adds one on top, the clips there staying where they are; one dragged
# by its number above or below another (a line where it goes, its clips and their control tracks with it, gliding there, one step of undo),
# never onto another zone's; its menu (Move up, Move down, Add a lane above and below, Delete lane and its clips); − the highest empty one;
# what the zone shows following at once while the timeline is paused there, back and again with undo and redo, a crossfade while it plays.
# Copy and paste: a clip with its fades and keys at the playhead, again after the one just pasted, on the next lane up where its own has no room,
# a new one on top when none has; cut; Paste here on a lane, in another zone (its scene of that name), another timeline, another project, a
# folded zone, the timeline's own window; an audio track; what the keys are for: the last picked, a clip or a fixture; a field being typed in;
# a clipboard with nonsense in it.
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import CHROME_ARGS, app_error, start_bridge
from playwright.sync_api import sync_playwright
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8372
fails = []
def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("  " + " ".join(str(detail).split())[:700] if detail != "" and not ok else ""), flush=True); ok or fails.append(name)
RIG = r"""() => {
  const solid = (id, name, c) => ({ id, name, fade: 0, layers: [Object.assign(newLayer('b-solid'), { id: 'L' + id, params: { 'b-solid': { color: c } } })] });
  window.Q = {
    // two zones, Wall over Floor in the list, a strip in each; the clips given as [scene, start, dur, lane, more] on Wall
    rig(clips = [], lanes = 1) {
      const p = blankProject('Lanes'); p.settings.transition = 0; p.settings.fade = 0; p.settings.sceneShots = false;
      p.fixtures = [newFixture('line', { id: 'F', name: 'On the floor', x1: 50, y1: 500, x2: 400, y2: 500, pixels: 10 }), newFixture('line', { id: 'W', name: 'On the wall', x1: 50, y1: 100, x2: 400, y2: 100, pixels: 10 })];
      p.zones = [newZone({ id: 'floor', name: 'Floor', x: 0, y: 320, w: 1000, h: 320, layers: [], scenes: [solid('fr', 'Red', [0.5, 0, 0, 1]), solid('fg', 'Green', [0, 1, 0, 1])] }),
        newZone({ id: 'wall', name: 'Wall', x: 0, y: 0, w: 1000, h: 320, layers: [], scenes: [solid('b', 'Blue', [0, 0, 1, 1]), solid('r', 'Red', [1, 0, 0, 1]), solid('w', 'White', [1, 1, 1, 1])] })];
      const T = newTimeline({ id: 'T', name: 'Song', length: 40 }); p.timelines = [T];
      T.tracks.wall = clips.map(([scene, start, dur, lane = 0, more = {}]) => newClip(scene, start, dur, Object.assign({ id: scene + start, fadeIn: 0, fadeOut: 0, lane }, more)));
      if (lanes > 1) T.lanes.wall = lanes;
      olm.loadProject(JSON.parse(JSON.stringify(p, replacer)));
      Object.assign(ui, { dockTab: 'timeline', dockCollapsed: false, dockH: 520, tlZoom: 20, tlRowH: 50, tlZFold: [], tlAudioFold: false, tlOpen: [], tlSel: null }); ui.sel.clear(); store.set('noupix.clip', null); clip = null;
      if (panelWinOpen('timeline')) closePanelWindow('timeline'); setPanelPlace('timeline', 'bottom'); ui.dockTab = 'timeline'; renderAll(); renderDock();
      const s = $('.tlscroll'); s.scrollLeft = s.scrollTop = 0;
    },
    T: () => shownTimeline(), of: (z = 'wall') => (Q.T().tracks[z] || []).map(c => [zoneById(z).scenes.find(s => s.id === c.scene).name, Math.round(c.start * 100) / 100, Math.round(c.dur * 100) / 100, c.lane || 0]),
    n: (z = 'wall') => lanesOf(Q.T(), zoneById(z)), steps: () => hist.idx,
    // the lanes as drawn, from the top: their numbers and the scenes on each
    drawn: (z = 'wall', root = document) => $$(`.tlset[data-zone="${z}"]`, root).map(s => s.querySelector('.tlln').textContent + ':' + $$('.tlclip .tlhdr', s).map(e => e.textContent).join('+')),
    light: () => Array.from(fxById('W')._col.slice(0, 3)), said: () => { const t = $$('#toasts .toast', uiDocNow()); return t.length ? t[t.length - 1].textContent : ''; }, hush: () => { for (const t of $$('.toast')) t.remove(); },
    full: id => Object.values(Q.T().tracks).flat().find(c => c.id === id), sel: () => $$('.tlclip.sel').map(e => e.dataset.clip || e.dataset.audio),
  };
}"""
bridge = start_bridge(PORT)
try:
  with sync_playwright() as pw:
    br = pw.chromium.launch(args=CHROME_ARGS); ctx = br.new_context(viewport={"width": 1400, "height": 1000}); ctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=f"http://127.0.0.1:{PORT}")
    pg = ctx.new_page(); pg.set_default_timeout(6000); errs = []
    def watch(p): p.on("pageerror", lambda e: errs.append(str(e))); p.on("console", lambda m: errs.append(m.text) if app_error(m) and 'Not in the media library' not in m.text else None)
    watch(pg); pg.goto(f"http://127.0.0.1:{PORT}/"); pg.wait_for_function("window.olm && olm.bridge.connected"); ev = pg.evaluate; ev(RIG)
    wait = lambda ms=120: pg.wait_for_timeout(ms); key = lambda *k: ([pg.keyboard.press(x) for x in k], wait())
    rig = lambda clips=(), lanes=1: (ev("([c, n]) => Q.rig(c, n)", [list(clips), lanes]), wait(200))
    lane = lambda k, z='wall': f".tlset[data-zone='{z}'][data-lane='{k}']"
    num = lambda k, z='wall': pg.locator(lane(k, z) + " .tllanel")
    def drag(k, to, below, z='wall', drop=True):   # lane k by its number, held over the upper or the lower part of another
        a, b = num(k).bounding_box(), pg.locator(lane(to, z)).bounding_box()
        pg.mouse.move(a["x"] + 50, a["y"] + a["height"] / 2); pg.mouse.down(); y = b["y"] + (b["height"] - 6 if below else 6)
        pg.mouse.move(b["x"] + 90, y - 3, steps=6); pg.mouse.move(b["x"] + 92, y); wait(60); on = ev("$$('.tlset').filter(e => e.matches('.drop-before, .drop-after')).map(e => e.dataset.zone + e.dataset.lane + (e.matches('.drop-after') ? ' below' : ' above'))")
        if drop: pg.mouse.up(); wait(80)
        return on
    def item(where, text, **o): where.click(button="right", **o); wait(60); pg.locator(".menu button", has_text=text).first.click(); wait()
    ruler = lambda t: (pg.locator(".tlruler").click(position={"x": t * 20, "y": 14}), wait())
    head = lambda: ev("Math.round((tl.id === Q.T().id ? tlPos() : 0) * 100) / 100")

    # ---- 1. lanes: a new one on top
    rig([['b', 0, 10], ['r', 12, 6]])
    r = [ev("Q.drawn()"), num(0).get_attribute("draggable"), pg.locator(lane(0) + " .pgrip").count()]; pg.locator("button[aria-label='Add a lane to Wall']").click(); wait()
    check("one lane: nothing to put in order. + adds one on top, the clips where they were", r == [['1:Blue+Red'], None, 0] and ev("Q.drawn()") == ['2:', '1:Blue+Red'] and ev("Q.of()") == [['Blue', 0, 10, 0], ['Red', 12, 6, 0]], [r, ev("Q.drawn()"), ev("Q.of()")])
    pg.locator(lane(1) + " .tltrack").dblclick(position={"x": 40, "y": 25}); wait(); pg.locator(".menu button", has_text="White").click(); wait(); ruler(4); wait(250)
    check("a scene put on it shows over what is under", ev("Q.drawn()") == ['2:White', '1:Blue+Red'] and ev("zoneById('wall').scene") == 'w', [ev("Q.drawn()"), ev("zoneById('wall').scene")])

    # ---- 2. dragged into another order
    rig([['b', 0, 10], ['r', 2, 6, 1], ['w', 20, 5, 2]], 3); ruler(4); wait(250); n0 = ev("Q.steps()"); lit = ev("Q.light()"); live = lambda: ev("$$('.tlclip.live').map(e => e.dataset.clip)"); marks = [live()]
    on = drag(1, 0, True); glide = ev("$$('.tlset').some(e => e.getAnimations().length)"); wait(350); r = [ev("Q.drawn()"), ev("Q.of()"), ev("Q.steps()") - n0, ev("zoneById('wall').scene"), ev("Q.light()")]
    check("a lane dragged under the one below: a line shows where, its clips go with it, gliding, in one step", on == ['wall0 below'] and glide and r[0] == ['3:White', '2:Blue', '1:Red'] and r[1] == [['Blue', 0, 10, 1], ['Red', 2, 6, 0], ['White', 20, 5, 2]] and r[2] == 1, [on, glide, r])
    marks.append(live()); ev("tlZoomTo(30); tlZoomTo(20)"); wait(); marks.append(live()); ev("undo()"); wait(300); marks.append(live()); a = [ev("Q.drawn()"), ev("zoneById('wall').scene"), ev("Q.light()")]; ev("redo()"); wait(300); b = [ev("Q.drawn()"), ev("zoneById('wall').scene"), ev("Q.light()")]
    check("paused there, the zone shows the one on top now, at once; undone and redone, that one again", lit[0] > 200 and lit[2] < 20 and r[3] == 'b' and r[4][2] > 200 and r[4][0] < 20 and a == [['3:White', '2:Red', '1:Blue'], 'r', lit] and b == [r[0], 'b', r[4]], [lit, r, a, b])
    check("its clip marked as the one showing, also drawn again (zoomed)", marks == [['r2'], ['b0'], ['b0'], ['r2']], marks)
    rig([['b', 0, 10], ['r', 2, 6, 1], ['w', 20, 5, 2]], 3); n0 = ev("Q.steps()"); out = []
    for k, to, below in ((2, 0, True), (0, 2, False), (0, 2, True), (1, 1, False), (1, 0, False), (2, 1, True)): drag(k, to, below); wait(320); out.append([ev("Q.drawn()"), ev("Q.steps()") - n0])
    check("from top to bottom, from the bottom to the top, in between; onto itself or where it is, nothing", out == [[['3:Red', '2:Blue', '1:White'], 1], [['3:White', '2:Red', '1:Blue'], 2], [['3:White', '2:Blue', '1:Red'], 3], [['3:White', '2:Blue', '1:Red'], 3], [['3:White', '2:Blue', '1:Red'], 3], [['3:Blue', '2:White', '1:Red'], 4]], out)
    rig([['b', 0, 10], ['r', 2, 6, 1, {"curves": [{"kind": "param", "src": "b-solid", "ctl": "color", "keys": [{"t": 0, "v": [1, 0, 0, 1], "ease": "linear"}, {"t": 6, "v": [1, 1, 0, 1], "ease": "linear"}]}]}], ['w', 20, 5, 2]], 3)
    ev("() => { ui.tlOpen = ['r2']; refreshTimeline(); }"); wait(); H = ev("$$('.tlset').map(e => e.querySelectorAll('.tlkrow').length)"); on = drag(2, 1, True); wait(320)
    check("under a lane whose clip shows its controls: under those too, and they go with their lane", H == [0, 1, 0, 0] and on == ['wall1 below'] and ev("Q.drawn()") == ['3:Red', '2:White', '1:Blue'] and ev("$$('.tlset').map(e => e.querySelectorAll('.tlkrow').length)") == [1, 0, 0, 0], [H, on, ev("Q.drawn()")])
    on = drag(2, 0, True, 'floor'); wait(200)
    check("never onto another zone's", on == [] and ev("Q.drawn()") == ['3:Red', '2:White', '1:Blue'] and ev("Q.n('floor')") == 1, on)

    # ---- 3. a lane's menu, and −
    rig([['b', 0, 10], ['r', 2, 6, 1], ['w', 20, 5, 1]], 2); num(1).click(button="right"); wait(60)
    M = ev("$$('.menu > *').map(e => e.tagName === 'HR' ? '-' : e.textContent + (e.disabled ? ' (off)' : '') + (e.matches('.danger') ? ' (red)' : ''))"); key("Escape")
    check("its menu", M == ['Wall · lane 2', 'Move up (off)', 'Move down', '-', 'Add a lane above', 'Add a lane below', '-', 'Delete lane and its 2 clips (red)'], M)
    item(num(1), "Move down"); wait(300); a = ev("Q.drawn()"); item(num(0), "Move up"); wait(300); b = ev("Q.drawn()"); item(num(0), "Add a lane above"); c = ev("Q.drawn()"); item(num(0), "Add a lane below"); d = ev("Q.drawn()")
    check("moved down and up, one added above and one below", [a, b, c, d] == [['2:Blue', '1:Red+White'], ['2:Red+White', '1:Blue'], ['3:Red+White', '2:', '1:Blue'], ['4:Red+White', '3:', '2:Blue', '1:']], [a, b, c, d])
    minus = pg.locator("button[aria-label='Remove a lane from Wall']"); minus.click(); wait(); a = ev("Q.drawn()"); minus.click(); wait(); b = ev("Q.drawn()"); ev("Q.hush()"); minus.click(); wait(); c = [ev("Q.drawn()"), ev("Q.said()")]
    check("− takes off the highest empty one, wherever it is; with none, it says so", a == ['3:Red+White', '2:Blue', '1:'] and b == ['2:Red+White', '1:Blue'] == c[0] and 'all have clips' in c[1], [a, b, c])
    n0 = ev("Q.steps()"); item(num(1), "Delete lane"); a = [ev("Q.drawn()"), ev("Q.said()"), ev("Q.steps()") - n0]; ev("undo()"); wait(150)
    check("deleted with its clips: it says so, and one undo brings it all back", a[0] == ['1:Blue'] and 'deleted with its 2 clips' in a[1] and a[2] == 1 and ev("Q.drawn()") == ['2:Red+White', '1:Blue'], [a, ev("Q.drawn()")])
    num(0, 'floor').click(button="right"); wait(60); M = pg.locator(".menu button").all_inner_texts(); key("Escape"); ev("() => { for (let i = 0; i < 20; i++) addLane(Q.T(), zoneById('floor')); }")
    check("with one lane, only what adds one; 16 at most", M == ['Add a lane above', 'Add a lane below'] and ev("Q.n('floor')") == 16, M)

    # ---- 4. while it plays; folded; saved
    rig([['b', 0, 20], ['r', 0, 20, 1, {"fadeIn": 2}]], 2); ruler(6); ev("tlPlay(Q.T())"); wait(200); a = ev("zoneById('wall').scene"); ev("moveLane(Q.T(), zoneById('wall'), 1, 0)"); wait(150); b = ev("[zoneById('wall').scene, !!zoneById('wall')._fade]")
    ev("moveLane(Q.T(), zoneById('wall'), 0, 1)"); wait(150); c = ev("(() => { const z = zoneById('wall'); return [z.scene, z._fade && Math.round(z._fade.dur * 10) / 10, z.opacity]; })()"); ev("tlPause()")
    check("moved while it plays: the zone goes to the one on top, over its fade-in, at full level", a == 'r' and b == ['b', False] and c == ['r', 2, 1], [a, b, c])
    ev("goScene(zoneById('wall'), zoneById('wall').scenes[2], true)"); wait(100); ev("moveLane(Q.T(), zoneById('wall'), 1, 0)"); wait(150)
    check("a zone taken by hand stays with the hand", ev("zoneById('wall').scene") == 'w', ev("zoneById('wall').scene"))
    check("saved and opened again, the lanes are the same", ev("() => { const a = JSON.stringify([Q.T().lanes, Q.T().tracks]), p = hydrate(JSON.parse(serialize())); return a === JSON.stringify([p.timelines[0].lanes, p.timelines[0].tracks]); }"))

    # ---- 5. copied and pasted with the keys
    KEYS = {"fadeIn": 1, "fadeOut": 2, "fadeInEase": "in", "curves": [{"kind": "level", "keys": [{"t": 0, "v": 1, "ease": "linear"}, {"t": 6, "v": 0.4, "ease": "hold"}]}, {"kind": "param", "src": "b-solid", "ctl": "color", "keys": [{"t": 1, "v": [1, 0, 0, 1], "ease": "ease"}]}]}
    rig([['b', 0, 10], ['r', 12, 6, 0, KEYS]]); red = pg.locator(".tlclip[data-clip='r12']"); red.click(position={"x": 20, "y": 8}); ev("Q.hush()"); n0 = ev("Q.steps()"); key("Control+c"); said = ev("Q.said()"); ruler(20); key("Control+v")
    r = ev("() => { const [a, b] = [Q.full('r12'), Q.full(ui.tlSel)], bare = c => JSON.stringify(Object.assign({}, c, { id: 0, start: 0 })); return [bare(a) === bare(b), a.id !== b.id, a.curves !== b.curves, Q.sel().length]; }")
    check("a clip copied and pasted: at the playhead, the same with its fades and keys, picked, in one step; and it says how", ev("Q.of()") == [['Blue', 0, 10, 0], ['Red', 12, 6, 0], ['Red', 20, 6, 0]] and r == [True, True, True, 1] and ev("Q.steps()") - n0 == 1 and 'Copied Red' in said and 'playhead' in said and head() == 20, [ev("Q.of()"), r, said, head()])
    key("Control+v", "Control+v")
    check("again and again: one after the other", ev("Q.of()")[2:] == [['Red', 20, 6, 0], ['Red', 26, 6, 0], ['Red', 32, 6, 0]], ev("Q.of()"))
    SEEN = "() => { const s = $('.tlscroll'), S = s.getBoundingClientRect(), b = $('.tlclip.sel').getBoundingClientRect(); return [b.left >= S.left + 132, b.right <= S.right, b.top >= S.top + 24, b.bottom <= S.bottom, Math.round(s.scrollLeft)]; }"
    a = ev(SEEN); ev("tlZoomTo(60)"); wait(); ev("$('.tlscroll').scrollLeft = 1500"); ruler_at = "tlSeek(Q.T(), 1)"; ev(ruler_at); wait(); key("Control+v"); b = [ev("Q.full(ui.tlSel).start"), ev("Q.full(ui.tlSel).lane"), ev(SEEN)]; ev("undo()"); wait(); ev("tlZoomTo(20); tlSeek(Q.T(), 20)"); wait()
    check("what is pasted is in view: the tracks go there when it isn't, later on or back", a == [True] * 4 + [80] and b[:2] == [1, 1] and b[2] == [True] * 4 + [48], [a, b])
    ev("Q.hush()"); key("Control+v"); a = [len(ev("Q.of()")), ev("Q.of()")[-1]]; ev("Q.hush()"); key("Control+v"); b = [len(ev("Q.of()")), ev("Q.said()")]
    check("at the end, as long as there is room; with none, it says so", a == [6, ['Red', 38, 2, 0]] and b[0] == 6 and 'no room at the end' in b[1], [a, b])
    rig([['b', 0, 10], ['r', 12, 6]]); red.click(position={"x": 20, "y": 8}); key("Control+c"); ruler(3); key("Control+v"); a = [ev("Q.drawn()"), ev("Q.of()")]; ruler(7); key("Control+v"); b = [ev("Q.drawn()"), ev("Q.of()")[2]]
    check("over another clip: on a new lane on top, whole, over it; there is a lane with room next time", a == [['2:Red', '1:Blue+Red'], [['Blue', 0, 10, 0], ['Red', 3, 6, 1], ['Red', 12, 6, 0]]] and b == [['3:Red', '2:Red', '1:Blue+Red'], ['Red', 7, 6, 2]], [a, b])
    ruler(9.8); key("Control+v"); a = [ev("Q.n()"), ev("Q.of()")]
    check("a hair before a clip's end: at its end; no room before the next one there, so over it on the lane above", a[0] == 3 and ['Red', 10, 6, 1] in a[1], a)
    rig([['b', 0, 10], ['r', 12, 6]]); red.click(position={"x": 20, "y": 8}); ev("Q.hush()"); key("Control+x"); a = [ev("Q.of()"), ev("Q.said()")]; ruler(25); key("Control+v"); b = ev("Q.of()"); ev("undo(); undo()"); wait(150)
    check("cut and pasted: moved; two undos bring it back", a[0] == [['Blue', 0, 10, 0]] and 'Cut Red' in a[1] and b == [['Blue', 0, 10, 0], ['Red', 25, 6, 0]] and ev("Q.of()") == [['Blue', 0, 10, 0], ['Red', 12, 6, 0]], [a, b])

    # ---- 6. with the menus, elsewhere
    rig([['b', 0, 10], ['r', 12, 6]]); item(red, "Copy", position={"x": 20, "y": 8}); item(pg.locator(lane(0) + " .tltrack"), "Paste here", position={"x": 22 * 20 + 3, "y": 25}); a = ev("Q.of()")[-1]
    item(pg.locator(lane(0, 'floor') + " .tltrack"), "Paste here", position={"x": 5 * 20, "y": 25}); b = [ev("Q.of('floor')"), ev("Q.T().tracks.floor[0].scene")]
    check("Paste here on a lane: there, on the grid; on another zone's, its scene of that name", a == ['Red', 22.5, 6, 0] and b == [[['Red', 5, 6, 0]], 'fr'], [a, b])
    item(pg.locator(".tlclip[data-clip='b0']"), "Cut", position={"x": 20, "y": 8}); ev("Q.hush()"); item(pg.locator(lane(0, 'floor') + " .tltrack"), "Paste here", position={"x": 20 * 20, "y": 25}); a = [len(ev("Q.of('floor')")), ev("Q.said()")]
    check("…and with no scene of that name, it says so", a[0] == 1 and 'Floor has no scene called Blue' in a[1], a)
    pg.locator(lane(0) + " .tltrack").click(button="right", position={"x": 34 * 20, "y": 25}); wait(60); pg.locator(".menu button", has_text="Add a scene").click(); wait(60); pg.locator(".menu button", has_text="White").click(); wait()
    check("Add a scene from the same menu", ev("Q.of()")[-1][:2] == ['White', 34], ev("Q.of()"))
    ev("() => { tlFoldZone(zoneById('wall')); addTimeline(); }"); wait(150); key("Control+v"); a = [ev("Q.T().name"), ev("Q.of()"), ev("tlZFolded(zoneById('wall'))")]
    check("on another timeline, at its start (its playhead), its zone unfolded to show it", a[0] != 'Song' and a[1] == [['Blue', 0, 10, 0]] and a[2] is False, a)
    ev("""() => { const p = blankProject('Other'); p.zones[0].name = 'Hall'; p.zones[0].scenes = [{ id: 'o1', name: 'Blue', fade: 0, layers: [] }]; p.timelines = [newTimeline({ id: 'T2', name: 'Other song' })]; olm.loadProject(JSON.parse(JSON.stringify(p, replacer))); renderDock(); }"""); wait(200); key("Control+v")
    check("in another project: on the zone with a scene of that name", ev("Object.values(Q.T().tracks).flat().map(c => [c.scene, c.start, c.dur])") == [['o1', 0, 10]], ev("Q.T().tracks"))

    # ---- 7. what the keys are for
    rig([['b', 0, 10], ['r', 12, 6]]); ev("() => { ui.sel = new Set(['W']); onSelection(); }"); red.click(position={"x": 20, "y": 8}); key("Control+c"); a = ev("clip.noupix"); ev("() => { ui.sel = new Set(['F']); onSelection(); }"); wait(); b = [ev("ui.tlSel"), ev("Q.sel()")]; ev("Q.hush()"); key("Control+c"); c = [ev("clip.noupix"), ev("Q.said()")]
    pg.mouse.move(700, 990); key("Delete"); d = [ev("project.fixtures.map(f => f.id)"), len(ev("Q.of()"))]; ev("undo()"); wait(150)
    check("the last one picked: the clip, or, picked after it, the fixture, also for Delete", a == 'timeline' and b == [None, []] and c[0] == 'fixtures' and 'On the floor' in c[1] and d == [['W'], 2], [a, b, c, d])
    ev("() => { ui.sel = new Set(['W']); onSelection(); fitView(); }"); wait(200); red.click(position={"x": 20, "y": 8}); a = ev("ui.tlSel"); b = ev("(() => { const f = fxById('W'), r = PANES[0].cv.getBoundingClientRect(), p = toS(f.x1 + 60, f.y1); return [r.left + p[0], r.top + p[1]]; })()"); pg.mouse.click(*b); wait(); c = [ev("ui.tlSel"), ev("[...ui.sel]")]
    red.click(position={"x": 20, "y": 8}); ev("noteBox('A title', 'x')"); key("Delete", "m", "Control+x"); d = [len(ev("Q.of()")), pg.locator(".modal-bg").count()]; key("Escape")
    check("a fixture picked already, pressed again on the stage, is the last one too; a window over the page has the keys", a == 'r12' and c == [None, ['W']] and d == [2, 1], [a, b, c, d])
    red.click(position={"x": 20, "y": 8}); key("Control+c"); f = pg.locator(".tllen input"); f.click(); f.press("Control+a"); f.press("Control+v"); a = [f.input_value()[:9], len(ev("Q.of()"))]; f.press("Escape"); wait()
    check("a field being typed in keeps its keys", a == ['{"noupix"', 2], a)
    ev("() => { ui.sel = new Set(['W']); onSelection(); }"); key("Control+c"); ev("Q.hush()"); item(pg.locator(lane(0) + " .tltrack"), "Paste here", position={"x": 22 * 20, "y": 25}); a = [len(ev("Q.of()")), ev("project.fixtures.length"), ev("Q.said()")]
    red.click(position={"x": 20, "y": 8}); key("Control+c"); ev("setPanelPlace('timeline', 'bottom'); ui.dockTab = 'scenes'; renderDock()"); wait(); ev("Q.hush()"); key("Control+v"); b = [ev("Q.T().tracks.wall.length"), ev("Q.said()")]; ev("ui.dockTab = 'timeline'; renderDock()"); wait()
    check("fixtures copied aren't for a lane, nor a clip with no timeline shown: it says so", a[:2] == [2, 2] and 'copy a clip first' in a[2] and b[0] == 2 and 'Open a timeline' in b[1], [a, b])

    # ---- 8. an audio track; nonsense on the clipboard
    ev("""() => { const T = Q.T(); T.audios.push(newTlAudio({ id: 'A', name: 'beat.wav', media: '0123456789abcdef0123456789abcdef.wav', start: 2, trim: 1, dur: 25, vol: 0.5, curves: [{ kind: 'level', keys: [{ t: 0, v: 0.2, ease: 'linear' }] }] })); commit(); refreshTimeline(); }"""); wait(150)
    pg.locator(".tlaclip[data-audio='A']").click(position={"x": 20, "y": 8}); key("Control+c"); ruler(20); key("Control+v"); a = ev("Q.T().audios.map(A => [A.name, A.media, A.start, A.trim, A.dur, A.vol, A.curves[0].keys[0].v])"); b = [ev("Q.T().length"), ev("Q.sel()") == ev("[Q.T().audios[1].id]"), ev("Q.T().audios[0].id !== Q.T().audios[1].id")]
    check("an audio track: another one at the playhead, its trim, volume and keys too, the timeline as long as it needs", a == [['beat.wav', '0123456789abcdef0123456789abcdef.wav', s, 1, 25, .5, .2] for s in (2, 20)] and b == [45, True, True], [a, b])
    r = ev("""() => { const out = [], all = () => Object.values(Q.T().tracks).flat().length, n = all(), put = d => { const dt = new DataTransfer(); dt.setData('text/plain', typeof d === 'string' ? d : JSON.stringify(d)); document.body.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); out.push(all() - n); };
      put('hello'); put({ noupix: 'timeline' }); put({ noupix: 'timeline', name: 'Red', clip: [1] }); put({ noupix: 'timeline', name: 7, clip: {} }); put({ noupix: 'timeline', name: 'Nowhere', zone: 'gone', clip: { scene: 'gone' } });
      put({ noupix: 'timeline', name: 'Red', zone: { id: 1 }, clip: { scene: 'constructor', start: 'x', dur: null, fadeIn: -4, fadeOut: 1e99, lane: 1e9, curves: [{ kind: 'level', keys: [{ t: 'now', v: 9 }] }, { kind: 'param' }, 5] } });
      const c = Q.full(ui.tlSel); return [out, [c.start, c.dur, c.fadeIn, c.fadeOut, c.lane, c.curves], JSON.stringify(hydrate(JSON.parse(serialize())).timelines) === JSON.stringify(JSON.parse(serialize()).timelines)]; }""")
    check("nonsense on the clipboard: nothing, or put right as a file's is", r == [[0, 0, 0, 0, 0, 1], [20, 4, 0, 4, 0, [{"kind": "level", "keys": [{"t": 0, "v": 1, "ease": "linear"}]}]], True], r)

    # ---- 9. in a window of its own
    rig([['b', 0, 10], ['r', 12, 6]], 2)
    with pg.expect_popup() as pi: ev("setPanelPlace('timeline', 'window')")
    W = pi.value; watch(W); W.wait_for_selector(".tlset"); W.wait_for_timeout(300); W.locator(".tlclip[data-clip='r12']").click(position={"x": 20, "y": 8}); W.keyboard.press("Control+c"); W.locator(".tlruler").click(position={"x": 24 * 20, "y": 14}); W.wait_for_timeout(100); W.keyboard.press("Control+v"); W.wait_for_timeout(200)
    a = [ev("Q.of()"), W.locator(".tlclip").count()]; x, y = W.locator(".tlset[data-zone='wall'][data-lane='0'] .tllanel").bounding_box(), W.locator(".tlset[data-zone='wall'][data-lane='1']").bounding_box()
    W.mouse.move(x["x"] + 50, x["y"] + 20); W.mouse.down(); W.mouse.move(y["x"] + 60, y["y"] + 9, steps=6); W.mouse.move(y["x"] + 62, y["y"] + 6); W.mouse.up(); W.wait_for_timeout(300); b = ev("Q.drawn('wall', panelWinRoot('timeline'))"); W.keyboard.press("Control+x"); W.wait_for_timeout(200); c = ev("Q.of()")
    check("in a window of its own: copied, pasted, a lane dragged, cut", a == [[['Blue', 0, 10, 0], ['Red', 12, 6, 0], ['Red', 24, 6, 0]], 3] and b == ['2:Blue+Red+Red', '1:'] and c == [['Blue', 0, 10, 1], ['Red', 12, 6, 1]], [a, b, c])
    W.close(); wait(300)
    check("no errors on the page", not errs, errs[:4]); br.close()
finally:
    bridge.terminate()
print("FAILED:", ", ".join(fails) if fails else "none")
sys.exit(1 if fails else 0)
