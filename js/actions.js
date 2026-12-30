// nouPix · js/actions.js
// What the user can do to the project, whichever button, key or menu asks: add, delete, duplicate, group, lock,
// nudge, align, turn and resize fixtures; copy and paste; zones, layers and scenes; adding sources from files.

/* ---------- adding fixtures ---------- */
// (drawn: with a tool of the canvas, so it takes its colours where it is drawn, also where a mapping lays out the others)
function addFixture(f, { drawn = false } = {}) {
  project.fixtures.push(f);
  markGeom();
  ui.sel = new Set([f.id]);
  rebuildGeometry();
  if (drawn) for (const z of project.zones) if (mapped(z) && z._lay.map.has(f)) setHand(z, f, { drawn: true });
  commit();
  renderRight();
}

/* ---------- zones ---------- */
// Zones are listed top first: dropping a zone above another puts it over that one
function moveZoneTo(id, target, after) {
  const z = zoneById(id);
  if (!z || z === target) return;
  flipRows('.zones li[data-id]', () => {
    const shown = project.zones.slice().reverse().filter(x => x !== z);
    shown.splice(shown.indexOf(target) + (after ? 1 : 0), 0, z);
    project.zones = shown.reverse();
    commit(); renderRight();
  }, [z.id]);
}

/* ---------- groups and locks ---------- */
// The Group button in the Fixtures header: Group with two or more fixtures selected, Ungroup when the selection is
// a group or one fixture inside a group, dimmed otherwise
function groupAction(sel = selected()) {
  if (wholeGroup(sel) || (sel.length === 1 && sel[0].group != null)) return 'ungroup';
  return sel.length >= 2 ? 'group' : null;
}
// The Lock button beside Group: locks the selection (fixtures, or whole groups), or unlocks it when all of it is
// locked already. Locked fixtures can't be moved, nudged, aligned or deleted.
function lockAction(sel = selected()) { return !sel.length ? null : sel.every(f => f.locked) ? 'unlock' : 'lock'; }
function toggleLockSel() {
  const sel = selected(), a = lockAction(sel), g = wholeGroup(sel);
  if (!a) return;
  sel.forEach(f => { f.locked = a === 'lock'; });
  commit(); renderRight();
  const what = g ? groupName(g) : sel.length === 1 ? sel[0].name : `${sel.length} fixtures`;
  toast(a === 'lock' ? `${what} locked: ${g || sel.length > 1 ? 'they' : 'it'} can't be moved or deleted until unlocked.` : `${what} unlocked.`);
}

/* ---------- sources ---------- */
function removeSource(s) {
  releaseMedia(s.id); dropRuntime(s.id); thumbs.delete(s.id); forgetDevice(s.id);
  project.sources = project.sources.filter(x => x !== s);
  for (const z of project.zones) for (const L of z.layers.concat(...z.scenes.map(sc => sc.layers))) if (L.src === s.id) L.src = null;
  renderSrcList(); renderRight(); commit();
}

/* ---------- zones ---------- */
const lookEdited = () => { commitSoft(); refreshScenes(); };
function nextZoneName() { let n = 1; while (project.zones.some(z => z.name === 'Zone ' + n)) n++; return 'Zone ' + n; }
function selectZone(z) {
  if (ui.zone !== z.id) { ui.zone = z.id; ui.layer = null; }
  renderRight(); renderSrcList(); refreshScenes();
}
// The first zone above zones[i] that overlaps it and shows: it covers zones[i] there
function zoneAbove(i) {
  const zs = project.zones, z = zs[i];
  for (let j = zs.length - 1; j > i; j--) { const o = zs[j]; if (zoneLevel(o) > 0 && o.x < z.x + z.w && z.x < o.x + o.w && o.y < z.y + z.h && z.y < o.y + o.h) return o; }
  return null;
}
// New zones go under the others: zones higher in the list cover the ones below
function addZone(rect) {
  const z = newZone(Object.assign({ name: nextZoneName() }, rect));
  z.macros = fixMacros(project.macros);   // its macros start as All zones' are now
  const from = selZone();
  if (from && mapped(from)) { setSpaceOf(z, from.space); if (from.view) z.view = { ...from.view }; }   // and its mapping as the zone's it was added from
  clampZone(z);
  project.zones.unshift(z);
  ui.zone = z.id; ui.layer = null;
  commit(); renderRight(); renderSrcList();
  const over = zoneAbove(0);
  toast(over ? (over.through ? `${z.name} added under ${over.name}: it shows where ${over.name} is see-through, or move ${z.name} up.` : `${z.name} added under ${over.name}. Lower ${over.name}'s opacity in the Scenes tab to see it, or move ${z.name} up.`) : `${z.name} added`);
  return z;
}
function fixtureRect(list, pad = 0) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const f of list) { const P = f._pts || computePoints(f); for (let i = 0; i < P.length; i += 2) { x0 = Math.min(x0, P[i]); x1 = Math.max(x1, P[i]); y0 = Math.min(y0, P[i + 1]); y1 = Math.max(y1, P[i + 1]); } }
  return x1 < x0 ? null : { x: Math.floor(x0 - pad), y: Math.floor(y0 - pad), w: Math.ceil(x1 - x0 + 2 * pad), h: Math.ceil(y1 - y0 + 2 * pad) };
}
function newZoneFromUI() {
  const r = fixtureRect(selected(), 6) || { x: 0, y: 0, w: project.settings.compW, h: project.settings.compH };
  addZone(r);
  setTool('zone');
}
function fitZone(z) { const r = fixtureRect(selected(), 6); if (!r) return; Object.assign(z, r); clampZone(z); commit(); renderRight(); }
function moveZone(z, d) {
  const i = project.zones.indexOf(z), j = i + d;
  if (j < 0 || j >= project.zones.length) return;
  flipRows('.zones li[data-id]', () => { project.zones.splice(i, 1); project.zones.splice(j, 0, z); commit(); renderRight(); }, [z.id]);
}
function duplicateZone(z) {
  const c = Object.assign(JSON.parse(JSON.stringify(z, replacer)), { id: uid(), name: nextCopyName(z.name, new Set(project.zones.map(x => x.name))), scene: null });
  const ids = new Map();
  c.scenes.forEach(sc => { const id = uid(); ids.set(sc.id, id); sc.id = id; });
  c.playlists.forEach(pl => pl.steps.forEach(st => { st.id = uid(); st.scene = ids.get(st.scene); }));   // the copy's playlists play the copy's scenes
  const off = Math.max(project.settings.grid, 10) * 2;
  if (c.x + c.w + off <= project.settings.compW && c.y + c.h + off <= project.settings.compH) { c.x += off; c.y += off; }
  project.zones.splice(project.zones.indexOf(z), 0, c);
  ui.zone = c.id; ui.layer = null;
  commit(); renderRight(); renderSrcList();
}
function deleteZone(z) {
  if (!z) return;
  project.zones = project.zones.filter(x => x !== z);
  dropZone(z);
  keepGoneZone(z);   // an undo brings it back with what plays there and its macros as they were
  if (mixer.ok) mixer.prune(new Set(project.zones.map(x => x.id)));
  if (ui.zone === z.id) { ui.zone = null; ui.layer = null; }
  syncMedia(); commit(); renderRight(); renderSrcList();
  toast(`${z.name} deleted. ${MOD}Z brings it back.`);
}
// Where a zone's content is see-through: black, or the zones below it (a step of undo)
function setZoneThrough(z, on) {
  z.through = !!on;
  commit({ lists: false });
  renderRight();
}
// The opacity of a zone is its master. Every slider for it (Content tab, Scenes tab, Inspector) stays in step. On the
// X-Fader's zones it is the most the zone reaches: the fader mixes within it (zoneLevel).
function setZoneOpacity(z, v, from) {
  z.opacity = v;
  if (REMOTE_CLIENT && from) remoteOp({ op: 'opacity', zone: z.id, value: v });   // live on the main computer while it moves
  showZoneOpacity(z, from);
}
function showZoneOpacity(z, from) {
  for (const d of [document, scenesDoc()]) if (d) {   // here and in the Scenes window
    for (const el of $$(`[data-zone-op="${z.id}"]`, d)) if (el !== from) el.value = z.opacity;
    for (const el of $$(`[data-zone-pct="${z.id}"]`, d)) el.textContent = pct(z.opacity);
    for (const el of $$(`[data-zone-eff="${z.id}"]`, d)) el.textContent = pct(zoneLevel(z));   // on the X-Fader's strip: as it shows
  }
}
// The crossfader's position, from its slider, a MIDI control or a device: 0 is all A, 1 all B. It moves even while
// the crossfader is off (a MIDI fader stays mapped), and sets the zones only while it is on.
function setXfade(x, from) {
  const X = project.xfade;
  X.x = clamp(x, 0, 1);
  if (REMOTE_CLIENT && from) remoteOp({ op: 'xfade', value: X.x });   // live on the main computer while it moves
  xfApply();
  for (const d of [document, scenesDoc()]) if (d) for (const el of $$('[data-xf]', d)) if (el !== from) el.value = X.x;
}
// The X-Fader moved, or its zones or mode changed: A and B show through it (zoneLevel), their own levels untouched;
// what shows them is redrawn
function xfApply() {
  const p = xfZones();
  if (!p) return;
  showZoneOpacity(p[0]); showZoneOpacity(p[1]);
}
// On or off. On needs two zones: A and B are the first two unless two others were chosen. Off, A and B show at their
// own levels again.
function setXfadeOn(on) {
  const X = project.xfade, zs = project.zones;
  if (on) {
    if (zs.length < 2) { toast('The X-Fader needs two zones. Add another in the Content tab.'); return; }
    if (!zoneById(X.a)) X.a = zs.find(z => z.id !== X.b).id;
    if (!zoneById(X.b) || X.b === X.a) X.b = zs.find(z => z.id !== X.a).id;
  }
  X.on = !!on;
  xfApply();
  commit(); renderRight();
  if (on) xfFitAdvice();
}
// Zones over the whole canvas
function coverCanvas(...zs) {
  for (const z of zs) Object.assign(z, { x: 0, y: 0, w: project.settings.compW, h: project.settings.compH });
  commit(); renderRight();
}
// The crossfader works best when A and B both cover the whole canvas, so each lights every fixture: if they don't,
// say so, with a way to do it now
function xfFitAdvice() {
  const p = xfZones(), s = project.settings;
  const part = p && p.filter(z => z.x !== 0 || z.y !== 0 || z.w !== s.compW || z.h !== s.compH);
  if (!part || !part.length) return;
  const fill = () => { coverCanvas(...p); toast(`${p[0].name} and ${p[1].name} cover the whole canvas. ${MOD}Z undoes.`); };
  openBox('X-Fader', [
    h('p', null, 'The X-Fader mixes two zones with one fader: A on the left, B on the right. Live, it fades from one look to the next (a DJ set, a concert).'),
    h('p', null, `Make ${p[0].name} (A) and ${p[1].name} (B) full size, so the fade reaches every light?`)],
  [['Not now'], !mappingLocked() && ['Make both full size', fill, 'main']]);
}
// How it fades: mix, dip or cut (XF_MODES)
function setXfadeMode(mode) {
  if (!XF_MODES.some(m => m[0] === mode) || project.xfade.mode === mode) return;
  project.xfade.mode = mode;
  xfApply();
  commit();
}
// Which zone is A or B (which: 'a' or 'b'); the zone already on the other side swaps over
function setXfadeZone(which, id) {
  const X = project.xfade, other = which === 'a' ? 'b' : 'a';
  if (!zoneById(id) || X[which] === id) return;
  if (X[other] === id) X[other] = X[which];
  X[which] = id;
  xfApply();
  commit(); renderRight();
}
// A group's dimmer, from its slider or a MIDI control; every slider showing it follows
function setGroupLevel(g, v, from) {
  v = clamp(v, 0, 1);
  if (v < 1) g.level = v; else delete g.level;
  for (const el of $$(`[data-group-lv="${g.id}"]`)) if (el !== from) el.value = v;
  for (const el of $$(`[data-group-pct="${g.id}"]`)) { el.textContent = pct(v); if (el.classList.contains('gdim')) el.hidden = v >= 1; }
}
function fixturesInZone(z) {
  const out = [];
  let px = 0;
  for (const f of project.fixtures) {
    let k = 0;
    eachIn(z, f, () => k++);
    if (k) { out.push(f); px += k; }
  }
  return { list: out, px };
}

/* ---------- layers ---------- */
function addLayer(z) {
  const L = newLayer(), cur = selLayer();
  z.layers.splice(cur ? z.layers.indexOf(cur) + 1 : z.layers.length, 0, L);
  ui.layer = L.id; ui.rightTab = 'content';
  commit(); renderRight(); renderSrcList();
}
function moveLayer(z, L, d) {
  const i = z.layers.indexOf(L), j = i + d;
  if (j < 0 || j >= z.layers.length) return;
  flipRows('.layers li[data-id]', () => {
    z.layers.splice(i, 1); z.layers.splice(j, 0, L);
    commit(); renderRight(); renderSrcList();
  }, [L.id]);
}
// A layer dropped on another one in the list (shown top first): it goes just above or below it
function moveLayerTo(z, id, target, after) {
  const L = z.layers.find(x => x.id === id);
  if (!L || L === target) return;
  flipRows('.layers li[data-id]', () => {
    const shown = z.layers.slice().reverse().filter(x => x !== L);
    shown.splice(shown.indexOf(target) + (after ? 1 : 0), 0, L);
    z.layers = shown.reverse();
    commit(); renderRight(); renderSrcList();
  }, [L.id]);
}
function duplicateLayer(z, L) {
  const c = Object.assign(cloneLayers([L])[0], { id: uid() });
  z.layers.splice(z.layers.indexOf(L) + 1, 0, c);
  ui.layer = c.id;
  commit(); renderRight(); renderSrcList();
}
function removeLayer(z, L) {
  const src = srcById(L.src);
  z.layers = z.layers.filter(x => x !== L);
  ui.layer = null;
  syncMedia(); commit(); renderRight(); renderSrcList();
  toast(`${src ? src.name + ' layer' : 'Empty layer'} removed from ${z.name}. ${MOD}Z brings it back.`);
}

/* ---------- controllers ---------- */
// The fixtures on it become unpatched; undo brings it back
function deleteController(c) { deleteControllers([c]); }
function deleteControllers(list) {
  const gone = new Set(list);
  if (!gone.size) return;
  project.controllers = project.controllers.filter(x => !gone.has(x));
  ui.selCtrl = null; ui.selCtrls = new Set(); markPatch(); commit(); renderRight();
  toast(`${gone.size === 1 ? list[0].name : gone.size + ' controllers'} deleted. ${MOD}Z brings ${gone.size === 1 ? 'it' : 'them'} back.`);
}
// Asks first: deleting controllers unpatches their fixtures
function askDeleteControllers(list) {
  if (!list.length) return;
  const n = list.reduce((a, c) => a + c.chains.flat().filter(fxById).length, 0);
  confirmBox(list.length === 1 ? `Delete ${list[0].name}?` : `Delete ${list.length} controllers?`,
    n ? `Their ${n} patched fixture${n === 1 ? '' : 's'} become unpatched. ${MOD}Z brings everything back.` : `${MOD}Z brings ${list.length === 1 ? 'it' : 'them'} back.`,
    'Delete', () => deleteControllers(list));
}

/* ---------- the selection ---------- */
function deleteSel() {
  const ids = new Set(ui.sel);
  if (!ids.size) return;
  const keep = selected().filter(f => f.locked).length;
  if (keep === ids.size) { toast(`Locked, so not deleted. Unlock ${keep === 1 ? 'it' : 'them'} first (${MOD}L).`, 'warn'); return; }
  if (keep) toast(`${keep} locked fixture${keep === 1 ? '' : 's'} kept. Unlock ${keep === 1 ? 'it' : 'them'} to delete ${keep === 1 ? 'it' : 'them'} too.`, 'warn');
  project.fixtures = project.fixtures.filter(f => !ids.has(f.id) || f.locked);
  normalizeGroups();   // a group with nothing left goes too
  for (const id of ids) if (!fxById(id)) unassign(id);
  tidyHands();
  ui.sel.clear();
  markGeom(); markPatch(); computeBB();
  commit(); renderRight();
}
// How far a copy moves in space for so much to the right and down on the canvas: in the 3D to the right and the front, staying as high as it is
const aside3 = (dx, dy) => (in3d() ? [dx, 0, dy] : [dx, -dy, 0]);
// A whole group is copied as a new group. A fixture of a group copied on its own joins that group.
// When the originals are on one output, the copies go on it after the fixtures already there, while they fit
// (one that doesn't fit is left unpatched). When the originals are spread over several outputs, the copies are
// left unpatched: there is no telling which outputs they are meant for.
function duplicateSel() {
  ensurePatch();
  const out = [], pairs = [];
  const off = Math.max(project.settings.grid, 10) * 2, names = new Set(project.fixtures.map(f => f.name));
  for (const u of selUnits()) {
    const ng = u.g && { id: uid(), name: nextCopyName(groupName(u.g), new Set(project.groups.map(x => groupName(x)))), tag: u.g.tag, open: true, ...(u.g.rot ? { rot: u.g.rot } : {}) };   // a turned group's copy keeps its frame
    if (ng) project.groups.push(ng);
    for (const f of u.list) {
      const g = JSON.parse(JSON.stringify(snapshotGeom(f)));
      g.id = uid(); g.name = nextCopyName(f.name, names); names.add(g.name); g.locked = false; delete g.addr;
      if (ng) g.group = ng.id;
      moveFixture(g, JSON.parse(JSON.stringify(g)), off, off);
      const K = in3d() ? null : eyeOn(f);
      if (has3(g)) move3(g, K ? alongEye(K, off * K.s, off * K.s) : aside3(off, off));   // a copy placed in space moves as far there
      copyHands(f.id, g.id);
      project.fixtures.push(g); out.push(g.id); pairs.push([f._patch, g]);
    }
  }
  if (!out.length) return;
  normalizeGroups(); markGeom(); rebuildGeometry();
  const outs = new Set(pairs.filter(([p]) => p).map(([p]) => p.ctrl.id + ':' + p.out));
  let copies = outs.size === 1 ? pairs.filter(([p]) => p).map(([, g]) => g) : [];
  const all = copies.length;
  if (all) {
    const { ctrl, out: o } = pairs.find(([p]) => p)[0], chain = ctrl.chains[o], before = chain.slice();
    for (const g of copies) { if (ctrl.mode === 'manual') g.addr = manualNextFree(ctrl, g); chain.push(g.id); }
    // all at once; while one doesn't fit, it goes, and with it those after it that are as large
    for (;;) {
      markPatch(); computePatch();
      const k = copies.findIndex(g => !g._patch || g._patch.first < 0 || g._patch.overflow), big = copies[k];
      if (!big) break;
      copies = copies.filter((g, i) => i < k || (i > k && !(BPP(g) === BPP(big) && g._n >= big._n)));
      chain.splice(0, Infinity, ...before, ...copies.map(g => g.id));
    }
  }
  const placed = copies.length, left = all - placed;
  onPatchChanged();
  ui.sel = new Set(out);
  commit(); renderRight();
  if (outs.size > 1) toast(`The copies aren't patched: the originals use ${outs.size} outputs. Right-click → Patch to.`);
  else if (placed && pairs.some(([p]) => p && p.ctrl.mode === 'manual')) toast(`${placed === 1 ? 'The copy is' : placed + ' copies are'} patched at the next free address.`);
  else if (placed || left) toast((placed ? `${placed === 1 ? 'The copy is' : placed + ' copies are'} patched after the others on the same output.` : '') +
    (left ? ` ${left === 1 ? 'One copy does' : left + ' copies do'} not fit on the output and ${left === 1 ? 'is' : 'are'} not patched.` : ''));
}
// The selected fixtures go into a new group, where the first of them is in the list
function groupSel() {
  const sel = selected(), same = wholeGroup(sel);
  if (sel.length < 2) { toast('Select two or more fixtures to group them.'); return; }
  if (same) { toast(`${groupName(same)} is a group already.`); return; }
  const g = { id: uid(), name: nextGroupName(), tag: '', open: true };
  const before = project.fixtures.slice(0, project.fixtures.indexOf(sel[0])).filter(f => !ui.sel.has(f.id)).length;
  const rest = project.fixtures.filter(f => !ui.sel.has(f.id));
  rest.splice(before, 0, ...sel);
  const a = selAngle(sel);
  if (a) g.rot = a;   // a selection turned before grouping keeps its frame
  sel.forEach(f => { f.group = g.id; });
  project.fixtures = rest; project.groups.push(g);
  normalizeGroups(); markGeom(); commit(); renderRight();
  toast(`${g.name}: ${sel.length} fixtures. Rename it in the Inspector.`);
}
// The selected fixtures leave their groups; they stay where they are in the list, after what is left of the group
function ungroupSel() {
  const leaving = new Set(selected().filter(f => f.group != null).map(f => f.id));
  if (!leaving.size) return;
  const out = [], done = new Set();
  for (const f of project.fixtures) {
    if (f.group == null) { out.push(f); continue; }
    if (done.has(f.group)) continue;
    done.add(f.group);
    const m = project.fixtures.filter(x => x.group === f.group);
    out.push(...m.filter(x => !leaving.has(x.id)), ...m.filter(x => leaving.has(x.id)));
  }
  for (const f of out) if (leaving.has(f.id)) delete f.group;
  project.fixtures = out;
  normalizeGroups(); markGeom(); commit(); renderRight();
}
// Into a group (after its last fixture), or out of one (right after it)
function setFixtureGroup(f, gid) {
  if ((f.group ?? '') === gid) return;
  const old = f.group, rest = project.fixtures.filter(x => x !== f);
  if (gid) f.group = gid; else delete f.group;
  const last = rest.map(x => x.group).lastIndexOf(gid || old);
  rest.splice(last >= 0 ? last + 1 : rest.length, 0, f);
  project.fixtures = rest;
  normalizeGroups(); markGeom(); commit(); renderRight();
}
function toggleIdentify() { toggleHighlight(); }
function nudge(dx, dy) {
  const sel = rotatable();
  if (!sel.length) return;
  arrive2();
  moveAll(asTheyAre(sel), dx, dy);
  syncInspector(); commitSoft();
}

/* ---------- align, distribute, turn and resize ---------- */
function boxAround(bs) {
  const o = { x0: Infinity, y0: Infinity, x1: -Infinity, y1: -Infinity };
  for (const b of bs) { o.x0 = Math.min(o.x0, b.x0); o.y0 = Math.min(o.y0, b.y0); o.x1 = Math.max(o.x1, b.x1); o.y1 = Math.max(o.y1, b.y1); }
  return o;
}
const boxOf = list => boxAround(list.map(fixtureBounds));
// What is arranged, each where the canvas shows it: single fixtures and whole groups (of one group, its fixtures); strips that make one
// line of Unroll, as one
function arrangeUnits(sel = selected()) {
  const lists = [], all = new Set(sel), done = new Set();
  for (const list of wholeGroup(sel) ? sel.map(f => [f]) : selUnits(sel).map(u => u.list)) {
    const line = list.length === 1 ? lineOf(list[0]) : [];
    if (line.length < 2 || !line.every(f => all.has(f))) lists.push(list);
    else if (!done.has(line[0])) { done.add(line[0]); lists.push(line); }
  }
  return lists.map(list => ({ list, locked: list.some(f => f.locked), b: boxAround(list.map(shownBox)) }));
}
function freeUnits() { arrive2(); return arrangeUnits().filter(u => !u.locked); }
const shiftUnit = (u, dx, dy) => { if (dx || dy) byHand(asTheyAre(u.list), [1, 0, 0, 1, dx, dy], f => shiftFixture(f, dx, dy)); };
const arranged = () => { markGeom(); commit(); syncInspector(); };
// What one alone is aligned with, and all are centred in: the canvas, or, where a mapping shows them, their zone
function roomOf(units) {
  const z = zoneOfAll(units.flatMap(u => u.list)), s = project.settings;
  return z ? { x0: z.x, y0: z.y, x1: z.x + z.w, y1: z.y + z.h } : { x0: 0, y0: 0, x1: s.compW, y1: s.compH };
}
// Several fixtures align to the box around all of them, a single one to the canvas. Locked fixtures stay put,
// but still count for the box, so the others can be lined up with one that is locked.
// With one whole group selected, its fixtures are lined up with each other. Otherwise each whole group in the
// selection moves as one block (a block holding a locked fixture stays put), and the other fixtures one by one.
function alignSel(edge) { // l, cx, r: left edges, centres, right edges; t, cy, b likewise vertically
  const free = freeUnits(), units = arrangeUnits();
  if (!free.length) return;
  const box = units.length > 1 ? boxAround(units.map(u => u.b)) : roomOf(units);
  for (const u of free) {
    const b = u.b;
    const dx = { l: box.x0 - b.x0, cx: (box.x0 + box.x1 - b.x0 - b.x1) / 2, r: box.x1 - b.x1 }[edge] || 0;
    const dy = { t: box.y0 - b.y0, cy: (box.y0 + box.y1 - b.y0 - b.y1) / 2, b: box.y1 - b.y1 }[edge] || 0;
    shiftUnit(u, dx, dy);
  }
  arranged();
}
// The first and last stay; the ones between get the same spacing between centres
function distributeSel(axis) {
  const free = freeUnits();
  if (free.length < 3) return;
  const mid = b => (axis === 'x' ? b.x0 + b.x1 : b.y0 + b.y1) / 2;
  const items = free.map(u => ({ u, c: mid(u.b) })).sort((a, b) => a.c - b.c);
  const first = items[0].c, step = (items[items.length - 1].c - first) / (items.length - 1);
  items.forEach((it, i) => { const d = first + i * step - it.c; shiftUnit(it.u, axis === 'x' ? d : 0, axis === 'y' ? d : 0); });
  arranged();
}
// Move the selection as a group, so that together they sit in the middle of the canvas (or their zone: roomOf)
function centreSel() {
  const free = freeUnits();
  if (!free.length) return;
  const b = boxAround(free.map(u => u.b)), R = roomOf(free), dx = (R.x0 + R.x1 - b.x0 - b.x1) / 2, dy = (R.y0 + R.y1 - b.y0 - b.y1) / 2;
  free.forEach(u => shiftUnit(u, dx, dy));
  arranged();
}
// Several fixtures selected have a frame that turns with them: a whole group keeps its angle (in the project),
// any other selection until the selection changes. Locked fixtures stay where they are.
const rotatable = () => selected().filter(f => !f.locked);
const selKey = list => { const z = list.map(inZone).find(Boolean); return list.map(f => f.id).sort().join(',') + (z ? `|${z.id}|${handKey(z)}` : ''); };
// One circle or oval: its frame follows the oval's own axes
const framed = f => f.type === 'circle' || f.type === 'path';
// Of what a mapping shows, whose own angles are its drawing's, none until it is turned there
function selAngle(list) {
  const drawn = !list.some(inZone), g = drawn && wholeGroup(list);
  if (drawn && list.length === 1 && list[0].type === 'circle') return ovalRot(list[0]);
  if (g) return numOr(g.rot, 0);
  return ui.selRot && ui.selRot.key === selKey(list) ? ui.selRot.a : 0;
}
function setSelAngle(list, a) {
  const drawn = !list.some(inZone), g = drawn && wholeGroup(list);
  if (drawn && list.length === 1 && list[0].type === 'circle') return;
  a = r3(wrap180(a));
  if (g) { if (a) g.rot = a; else delete g.rot; }
  else ui.selRot = { key: selKey(list), a };
}
const selFrame = (list, angle = selAngle(list)) => frameOf(list, angle, f => (inZone(f) ? shownPts(f, angle) : outlinePts(f)));
// The one zone whose mapping shows them all, or null
const zoneOfAll = list => { const z = list.length ? inZone(list[0]) : null; return z && list.every(f => inZone(f) === z) ? z : null; };
function rotateSel(deg) {
  arrive2();
  const list = rotatable();
  if (!list.length || !deg) return;
  const F = selFrame(list), a = selAngle(list);
  turnAll(asTheyAre(list), F.cx, F.cy, deg);
  setSelAngle(list, a + deg);
  commit(); renderRight();
}
// Locks a strip's or circle's pitch at its spacing now (snapped to whole pixels), or unlocks it
function setPitchLock(f, on) {
  if (on) { f.pitchLock = r3(pitchOf(f)); fitPitch(f); } else delete f.pitchLock;
  markGeom(); commit(); renderRight();
}
// Resizes the selection to w × h along its frame, from its centre
function resizeSel(w, h) {
  arrive2();
  const list = rotatable();
  if (!list.length) return;
  const F = selFrame(list), sx = F.w > 1e-6 && w > 0 ? w / F.w : 1, sy = F.h > 1e-6 && h > 0 ? h / F.h : 1;
  if (sx === 1 && sy === 1) return;
  stretchAll(asTheyAre(list), F, 0, 0, sx, sy);
  commit(); renderRight();
}
// The selection as in a mirror, along its frame: across (what is at its left goes to its right) or up and down; where a mapping shows it
function flipSel(across) {
  arrive2();
  const list = rotatable().filter(inZone);
  if (!list.length) return;
  stretchAll(asTheyAre(list), selFrame(list), 0, 0, across ? -1 : 1, across ? 1 : -1);
  commit({ lists: false }); renderRight();
}
// Fixtures back where their mapping lays them out, as before the hand moved, turned or resized them there
function resetHand(z, list = project.fixtures) {
  if (!handsOf(z)) return;
  for (const f of list) setHand(z, f, null);
  freshLayout(); fly2(last2.at);   // (going there, so one sees which goes where)
  commit({ lists: false }); renderRight();
}

/* ---------- timelines ---------- */
function addTimeline() {
  let n = project.timelines.length + 1;
  while (project.timelines.some(T => T.name === 'Timeline ' + n)) n++;
  const T = newTimeline({ name: 'Timeline ' + n });
  project.timelines.push(T);
  ui.tlId = T.id; ui.tlSel = null;
  commit({ lists: false }); refreshTimeline();
  return T;
}
function deleteTimeline(T) {
  if (tl.id === T.id) { tlHalt(); tl.id = null; }
  project.timelines = project.timelines.filter(o => o !== T);
  if (ui.tlId === T.id) ui.tlId = null;
  rowGone('tl');
  commit({ lists: false }); refreshTimeline();
  toast(`${T.name} deleted. ${MOD}Z brings it back.`);
}
// Its length: never shorter than its clips; the loop's region kept inside
function setTimelineLength(T, len) {
  const ends = Object.values(T.tracks).flat().reduce((m, c) => Math.max(m, c.start + c.dur), 0);
  T.length = clamp(Math.max(+len || T.length, ends), 1, 36000);
  T.loop.b = Math.min(T.loop.b, T.length); T.loop.a = Math.min(T.loop.a, T.loop.b - 0.1);
}
// An audio file plays with it, on a track of its own from a time (or in place of a track's file): copied into the
// media library (played from the file meanwhile); as long as the file, and the timeline at least as long as it
function addTimelineAudio(T, file, start = 0, A = null) {
  tlHalt();
  const props = { name: file.name, _url: URL.createObjectURL(file) };
  if (A) { delete A.media; Object.assign(A, props, { trim: 0 }); }
  else { A = newTlAudio(Object.assign(props, { start: clamp(start, 0, T.length - 0.1) })); T.audios.push(A); }
  // its tempo found once it is read (ui-timeline.js), when it is the timeline's only audio
  if (T.audios.length === 1) A._detect = true;
  ui.tlSel = A.id;
  storeMedia(A, file);
  const a = new Audio(A._url);
  a.addEventListener('loadedmetadata', () => {
    if (!isFinite(a.duration)) return;
    A.dur = Math.round(Math.max(0.1, a.duration - A.trim) * 1000) / 1000;
    if (A.start + A.dur > T.length) setTimelineLength(T, Math.ceil(A.start + A.dur));
    commit({ lists: false }); refreshTimeline();
  });
  commit({ lists: false }); refreshTimeline();
  return A;
}
function removeTimelineAudio(T, A) {
  T.audios = T.audios.filter(x => x !== A);
  tlAudioGone(A.id);
  if (ui.tlSel === A.id) ui.tlSel = null;
  tlAudioSync(T, tlPos(), tlPlaying(T));
  commit({ lists: false }); refreshTimeline();
}
// A clip of one of a zone's scenes at a time: as long as there is room before the next clip (8 s at most)
function addClip(T, z, sceneId, t, lane = 0) {
  const clips = T.tracks[z.id] || (T.tracks[z.id] = []), mine = clips.filter(c => (c.lane || 0) === lane);
  t = clamp(t, 0, T.length - 0.1);
  if (mine.some(c => c.start <= t && t < c.start + c.dur)) { toast('There is a clip there already: drop it on an empty part of the lane, or on another lane.', 'warn'); return null; }
  const next = mine.filter(c => c.start > t).reduce((m, c) => Math.min(m, c.start), T.length);
  const sc = z.scenes.find(s => s.id === sceneId), dur = Math.min(8, next - t);
  if (!sc || dur < 0.1) return null;
  const c = newClip(sceneId, t, dur, { fadeIn: Math.min(1, dur / 4), fadeOut: Math.min(1, dur / 4), lane });
  clips.push(c); clips.sort((a, b) => a.start - b.start);
  ui.tlSel = c.id; tl.clips[z.id] = undefined;
  commit({ lists: false }); refreshTimeline();
  return c;
}
// A zone's lanes: another number of them (n), each clip's lane as to(lane) says; a step of undo
const lanesOf = (T, z) => (T.lanes && T.lanes[z.id]) || 1;
function setLanes(T, z, n, to) {
  const lanes = T.lanes || (T.lanes = {});
  for (const c of T.tracks[z.id] || []) c.lane = to(c.lane || 0);
  if (n > 1) lanes[z.id] = n; else delete lanes[z.id];
  commit({ lists: false }); refreshTimeline();
}
// One more: on top of those there are, whose clips stay where they are (it shows over them), or at a place, the ones from there up one higher
function addLane(T, z, at = lanesOf(T, z)) {
  const n = lanesOf(T, z);
  if (n >= 16) { toast('A zone has 16 lanes at most.', 'warn'); return; }
  setLanes(T, z, n + 1, k => (k >= at ? k + 1 : k));
}
// One put in another place, with its clips
function moveLane(T, z, from, to) {
  const order = [...Array(lanesOf(T, z)).keys()];
  to = clamp(to, 0, order.length - 1);
  if (from === to || !(from in order)) return;
  order.splice(to, 0, ...order.splice(from, 1));
  // (each known by where it goes, so it glides there)
  for (const el of $$('.tlset')) if (el.dataset.zone === z.id) el.dataset.id = z.id + ':' + order.indexOf(+el.dataset.lane);
  flipRows('.tlset', () => setLanes(T, z, order.length, k => order.indexOf(k)), [z.id + ':' + to]);
  tlFollow(T, z);
}
// One taken off, with its clips; with none said, the highest empty one
function removeLane(T, z, k) {
  const n = lanesOf(T, z), on = j => (T.tracks[z.id] || []).filter(c => (c.lane || 0) === j);
  if (n <= 1) return;
  if (k == null) {
    for (k = n - 1; k >= 0 && on(k).length; k--);
    if (k < 0) { toast('Its lanes all have clips: right-click one to delete it with them.', 'warn'); return; }
  }
  const gone = on(k);
  if (gone.length) {
    T.tracks[z.id] = T.tracks[z.id].filter(c => !gone.includes(c));
    if (!T.tracks[z.id].length) delete T.tracks[z.id];
    toast(`Lane ${k + 1} of ${z.name} deleted with ${gone.length === 1 ? 'its clip' : `its ${gone.length} clips`}. ${MOD}Z brings it back.`);
  }
  setLanes(T, z, n - 1, j => (j > k ? j - 1 : j));
}
function deleteClip(T, z, c) {
  const clips = T.tracks[z.id] || [];
  T.tracks[z.id] = clips.filter(o => o !== c);
  if (!T.tracks[z.id].length) delete T.tracks[z.id];
  if (ui.tlSel === c.id) ui.tlSel = null;
  tl.clips[z.id] = undefined;
  commit({ lists: false }); refreshTimeline();
}
function duplicateClip(T, z, c) {
  const d = addClip(T, z, c.scene, c.start + c.dur, c.lane || 0);
  if (d) {
    d.dur = Math.min(c.dur, d.dur); d.fadeIn = Math.min(c.fadeIn, d.dur); d.fadeOut = Math.min(c.fadeOut, d.dur - d.fadeIn);
    for (const k of ['fadeInEase', 'fadeOutEase']) if (c[k]) d[k] = c[k];
    if (c.curves) d.curves = JSON.parse(JSON.stringify(c.curves));
    commit({ lists: false }); refreshTimeline();
  }
}
// A clip ({ z, c }) or an audio track ({ A }) copied, to paste at another time, on another lane, timeline or project
const isTlCopy = d => isObj(d) && d.noupix === 'timeline' && typeof d.name === 'string' && (isObj(d.clip) || isObj(d.audio));
function copyOnTimeline({ z, c, A }, e, done = 'Copied') {
  if (A && !A.media) { toast(`${A.name} is still going into the media library: try again in a moment.`, 'warn'); return false; }
  const sc = c && z.scenes.find(s => s.id === c.scene), name = A ? A.name : sc ? sc.name : '';
  keepCopy(JSON.parse(JSON.stringify({ noupix: 'timeline', version: 1, name, ...(A ? { audio: A } : { zone: z.id, clip: c }) }, replacer)), e);
  toast(`${done} ${name}. ${MOD}V pastes it at the playhead.`);
  return true;
}
function cutOnTimeline(T, p, e) {
  if (!copyOnTimeline(p, e, 'Cut')) return;
  if (p.A) removeTimelineAudio(T, p.A); else deleteClip(T, p.z, p.c);
}
// Pasted at t, all of it: a clip on its zone (or the one given: the scene called the same, in another zone or project), on its lane
// (or the one given), or the next one up with room for it there, a new one on top when none has; on a clip it is a copy of, after that one
function pasteOnTimeline(T, d, t, on = null, lane = null) {
  if (d.audio) {
    const A = fixTlAudio({ ...d.audio, id: null, name: d.name, start: t }, T.length, new Set());
    T.audios.push(A); ui.tlSel = A.id;
    if (A.start + A.dur > T.length) setTimelineLength(T, Math.ceil(A.start + A.dur));
    commit({ lists: false }); refreshTimeline();
    return A;
  }
  const sceneIn = z => z && (z.scenes.find(s => s.id === d.clip.scene) || z.scenes.find(s => s.name === d.name));
  const z = on || [zoneById(d.zone), ...project.zones].find(sceneIn), sc = sceneIn(z);
  if (!sc) { toast(`${on ? on.name : 'No zone'} has ${on ? 'no' : 'a'} scene called ${d.name}: a clip plays a scene of its own zone.`, 'warn'); return null; }
  const c = fixClip({ ...d.clip, id: null, scene: sc.id }, T.length, new Set()), clips = T.tracks[z.id] || [], n = lanesOf(T, z);
  const mine = k => clips.filter(x => (x.lane || 0) === k), off = q => Math.abs(q - t);
  let k = Math.min(lane ?? c.lane, n - 1);
  // (a hair off another's edge: at it)
  const edge = mine(k).flatMap(x => [x.start, tlEndOf(x)]).sort((a, b) => off(a) - off(b))[0];
  if (tlSnap && edge != null && off(edge) < 8 / ui.tlZoom) t = edge;
  for (let x; (x = mine(k).find(x => x.start <= t + 1e-6 && t < tlEndOf(x) - 1e-6)) && x.scene === c.scene && Math.abs(x.dur - Math.min(c.dur, T.length - x.start)) < 1e-3;) t = tlEndOf(x);
  const dur = Math.min(c.dur, T.length - t);
  if (dur < 0.1) { toast('There is no room at the end of the timeline: click the ruler where it goes.', 'warn'); return null; }
  while (k < n && mine(k).some(x => x.start < t + dur - 1e-6 && t < tlEndOf(x) - 1e-6)) k++;
  if (k > 15) { toast('No lane has room for it there.', 'warn'); return null; }
  Object.assign(c, { start: t, dur, lane: k, fadeIn: Math.min(c.fadeIn, dur) });
  c.fadeOut = Math.min(c.fadeOut, dur - c.fadeIn);
  T.tracks[z.id] = clips.concat(c).sort((a, b) => a.start - b.start);
  if (k === n) (T.lanes || (T.lanes = {}))[z.id] = n + 1;
  ui.tlSel = c.id; tl.clips[z.id] = undefined;
  commit({ lists: false }); refreshTimeline();
  return c;
}
// Markers on the audio: a flag at a time with a name ("Drop", "Break"…) and a colour
function addMarker(T, t, name, color = '') {
  const m = { id: uid(), t: clamp(t, 0, T.length), name: name || 'Marker ' + ((T.markers || []).length + 1), color };
  (T.markers || (T.markers = [])).push(m); T.markers.sort((a, b) => a.t - b.t);
  commit({ lists: false }); refreshTimeline();
  return m;
}
function deleteMarker(T, m) {
  T.markers = T.markers.filter(x => x !== m);
  commit({ lists: false }); refreshTimeline();
}
// Keyframes on a clip: a curve added (the level, or a control of its scene's effects, from where it is in the scene),
// removed; a key set at a time (where a key is, it takes the value), removed
function addCurve(T, z, c, cv, quiet) {
  const sc = z && z.scenes.find(s => s.id === c.scene), L = sc && cv.kind === 'param' && sc.layers.find(l => l.src === cv.src);
  const s = cv.kind === 'param' && srcById(cv.src), inp = tlCurveInput(cv);
  if (!inp) return null;
  const v = cv.kind === 'level' ? 1 : L && s ? paramValue(L, s, inp) : paramValue({ params: {} }, s, inp);
  const k = v => (Array.isArray(v) ? v.slice() : v);
  const curve = Object.assign({}, cv, { keys: [{ t: 0, v: k(v), ease: 'linear' }, { t: c.dur, v: k(v), ease: 'linear' }] });
  (c.curves || (c.curves = [])).push(curve);
  if (!quiet) { commit({ lists: false }); tlKeysChanged(T); }
  return curve;
}
function removeCurve(T, c, cv) {
  c.curves = (c.curves || []).filter(x => x !== cv);
  if (!c.curves.length) delete c.curves;
  commit({ lists: false }); tlKeysChanged(T);
}
function setKey(T, c, cv, t, v, ease) {
  t = clamp(t, 0, c.dur);
  let k = cv.keys.find(x => Math.abs(x.t - t) < 0.01);
  if (k) k.v = v; else { k = { t, v, ease: ease || 'linear' }; cv.keys.push(k); tlSortKeys(cv); }
  commit({ lists: false }); tlKeysChanged(T);
  return k;
}
// Several keys at once (each { c, cv, k }): a curve left with none goes
function deleteKeys(T, items) {
  for (const { c, cv, k } of items) {
    cv.keys = cv.keys.filter(x => x !== k);
    if (!cv.keys.length) c.curves = (c.curves || []).filter(x => x !== cv);
    if (c.curves && !c.curves.length) delete c.curves;
  }
  commit({ lists: false }); tlKeysChanged(T);
}
// What shows follows at once when the timeline is the one playing or paused
function tlKeysChanged(T) {
  if (tl.id === T.id) { tlApply(T, tlPos(), false); tlAudioSync(T, tlPos(), tl.playing, false); }
  refreshTimeline();
}

/* ---------- cue lists ---------- */
function addCueList() {
  let n = project.cueLists.length + 1;
  while (project.cueLists.some(L => L.name === 'Cue list ' + n)) n++;
  const L = newCueList({ name: 'Cue list ' + n });
  project.cueLists.push(L);
  ui.cueList = L.id; ui.cueSel = null;
  commit({ lists: false }); refreshCues();
  return L;
}
function deleteCueList(L) {
  project.cueLists = project.cueLists.filter(o => o !== L);
  cueRun.delete(L.id);
  if (ui.cueList === L.id) ui.cueList = null;
  rowGone('cues');
  commit({ lists: false }); refreshCues();
  toast(`${L.name} deleted. ${MOD}Z brings it back.`);
}
// The number after the highest whole number in the list
const nextCueNum = L => String(Math.floor(L.cues.reduce((m, c) => Math.max(m, parseFloat(c.num) || 0), 0)) + 1);
// A new cue after the one picked (or at the end), picked and on standby
function insertCue(L, c) {
  // after the cue open, or else the one on standby
  const at = L.cues.findIndex(o => o.id === (ui.cueSel || (cueRun.get(L.id) || {}).standby));
  L.cues.splice(at >= 0 ? at + 1 : L.cues.length, 0, c);
  ui.cueSel = c.id;
  commit({ lists: false }); cueStandby(L, c);
  return c;
}
const addCue = L => insertCue(L, newCue({ num: nextCueNum(L) }));
// What every zone shows now: its scene and its level
const actionsNow = () => project.zones.slice().reverse().map(z => newCueAction(z.id, { scene: z.scene || '', level: z.opacity, fade: project.settings.fade }));
function recordCue(L) {
  const c = insertCue(L, newCue({ num: nextCueNum(L), actions: actionsNow() }));
  toast(`Cue ${c.num}: what every zone shows now. Click it to change its actions and fades.`);
  return c;
}
// Its zones as they show now (their scene and level), keeping each action's fade
function updateCueFromNow(c) {
  for (const a of c.actions) { const z = zoneById(a.zone); if (z && a.kind === 'scene') { a.scene = z.scene || ''; a.level = z.opacity; } }
  commit({ lists: false }); refreshCues();
}
function moveCue(L, c, d) {
  const i = L.cues.indexOf(c), j = i + d;
  if (i < 0 || j < 0 || j >= L.cues.length) return;
  L.cues.splice(i, 1); L.cues.splice(j, 0, c);
  commit({ lists: false }); refreshCues();
}
function duplicateCue(L, c) {
  const d = JSON.parse(JSON.stringify(c));
  d.id = uid(); d.num = nextCueNum(L);
  ui.cueSel = c.id;
  insertCue(L, d);
}
function deleteCue(L, c) {
  L.cues = L.cues.filter(o => o !== c);
  for (const o of L.cues) if (o.then === 'goto' && o.target === c.id) { o.then = 'wait'; o.target = ''; }
  if (ui.cueSel === c.id) ui.cueSel = null;
  commit({ lists: false }); refreshCues();
  toast(`Cue ${c.num} deleted. ${MOD}Z brings it back.`);
}

/* ---------- scenes ---------- */
// Each zone has its own scenes. A scene is a copy of the zone's layers; recalling it crossfades that zone to it.
const lookOf = layers => JSON.stringify(layers.map(L => [L.src, L.on, L.opacity, L.blend, L.params[L.src] || {}, (L.own && L.own[L.src]) || [], (L.pal && L.pal[L.src]) || {}]));
// (a layer's values and palette links for the source it plays, not those of sources it played before)
const snapshotLayers = z => cloneLayers(z.layers).map(L => {
  Object.assign(L, { params: L.src && L.params[L.src] ? { [L.src]: L.params[L.src] } : {} });
  if (L.pal) { if (L.src && L.pal[L.src]) L.pal = { [L.src]: L.pal[L.src] }; else delete L.pal; }
  return L;
});
// A scene picked by hand: the zone fades to it over the scene's own fade, and its playlist pauses
function goScene(z, sc, cut = false) {
  if (REMOTE_CLIENT) remoteOp({ op: 'scene', zone: z.id, scene: sc.id, cut });   // the main computer fades its output too
  else playlistManual(z, sc.id);
  tlRelease(z); playedBy(z, null);   // (by hand: no cue list's or timeline's any more)
  recallScene(z, sc, cut ? 0 : sc.fade);
  if (ui.zone !== z.id || !z.layers.some(L => L.id === ui.layer)) ui.layer = null;
  ui.zone = z.id;
  syncMedia(); renderSrcList(); renderDock();
  if (ui.rightTab === 'content' || ui.tool === 'zone') renderRight();
  commitSoft();
}
// A zone's content stopped: it fades to black over the fade for new scenes (Settings), its playlist stops; a step of undo
function stopZone(z) {
  if (REMOTE_CLIENT) remoteOp({ op: 'stop', zone: z.id }); else stopPlaylist(z);
  tlRelease(z); playedBy(z, null);
  if (!z.layers.length && !z.scene) { z._stopping = null; return; }
  startFade(z, project.settings.fade, null);
  z.layers = []; z.scene = null;
  if (ui.zone === z.id) ui.layer = null;
  syncMedia(); renderSrcList();
  if (ui.rightTab === 'content') renderRight();
  commit();
}
function storeScene(z) {
  let n = z.scenes.length + 1;
  while (z.scenes.some(s => s.name === 'Scene ' + n)) n++;
  const sc = { id: uid(), name: 'Scene ' + n, fade: project.settings.fade, layers: snapshotLayers(z) };
  keepSpace(z, sc);
  z.scenes.push(sc);
  if (project.settings.sceneShots) sceneShot(z, sc);
  z.scene = sc.id; ui.zone = z.id;
  commit();
  syncContentSoon();   // now a scene: its controls follow the macros, and the Content tab marks them
  toast(`Stored ${sc.name} in ${z.name}. Use ⋯ on its button to rename it or change its fade time.`);
}
// The picture of a scene's own content, 160 wide, in a 2D canvas (null when nothing draws): a snapshot, the clips on a
// timeline's tile
function scenePicture(z, sc) {
  const w = 160, hh = clamp(Math.round(w * z.h / Math.max(1, z.w)), 24, 160);
  const own = z.scene === sc.id && !z._fade && lookOf(z.layers) === lookOf(sc.layers);
  const was = [z.layers, z._fade];
  if (!own) { z.layers = sc.layers; z._fade = null; }
  // Fixture Colors on top: its colours in bands (tempo.js)
  try { return fxColorShot(z, w, hh) || zonePicture(z, w, hh, !own); } finally { z.layers = was[0]; z._fade = was[1]; }
}
// A scene's picture: its own content, small (160 wide), kept with the scene and shown on its button; drawn from the
// scene's layers whatever the zone plays now (another scene, a fade, something edited), else the zone as it looks.
// False when it shows nothing.
function sceneShot(z, sc) {
  const c = scenePicture(z, sc);
  if (!c) return false;
  sc.thumb = c.toDataURL('image/jpeg', 0.8);
  return true;
}
function takeSceneShot(z, sc) {
  if (!sceneShot(z, sc)) { toast(`${z.name} shows nothing yet: no snapshot taken.`); return; }
  commit();
  toast(`${sc.name} has a snapshot now.`);
}
// What is changed in a zone's layers as it plays a scene, with the same contents (a speed, a colour, a layer's opacity,
// from the Content tab or MIDI), goes into that scene, so recalling it brings it back as it was left. Other contents (a source
// swapped, a layer added or removed) or another mapping don't: the scene shows "edited", and is saved only from there or ⋯ → Update;
// recalled meanwhile, it comes back as it was stored. Run before each step of undo is taken, so the scene and its zone change
// together. Not while the zone fades to it, and only on the main window (a device's copy comes from it).
const sameContents = (a, b) => a.length === b.length && a.every((L, i) => (L.src || null) === (b[i].src || null));
const sceneEdited = (z, sc) => !sameContents(sc.layers, z.layers) || !sameSpace(sc.space, z.space);
function keepScenes() {
  if (REMOTE_CLIENT) return;
  for (const z of project.zones) {
    const sc = z.scene && !z._fade && z.scenes.find(s => s.id === z.scene);
    if (!sc || sceneEdited(z, sc)) continue;
    const now = snapshotLayers(z);
    // (not what a cue or a timeline's keyframes moved, where it is still as they left it: it would end up in the scene)
    eachMoved(z, now, sc.layers, (L, was, src, ctl, v) => { if (sameVal((L.params[src] || {})[ctl], v)) { if (was === undefined) delete L.params[src][ctl]; else L.params[src][ctl] = was; } });
    if (lookOf(now) !== lookOf(sc.layers)) sc.layers = now;
  }
}
// The controls a cue or the timeline moved in the scene a zone plays, in layers of that scene: fn(layer, the control's value in
// the scene's own, the effect, the control, the value it was moved to, when)
function eachMoved(z, layers, own, fn) {
  const A = autoOf(z);
  if (A.moved && A.on === z.scene) for (const [src, ctl, v, at] of A.moved.values()) layers.forEach((L, i) => { if (L.src === src && own[i]) fn(L, (own[i].params[src] || {})[ctl], src, ctl, v, at); });
}
// Updating a scene with the zone's layers (and its picture, with Settings → Scenes → Pictures on)
function updateScene(z, sc) {
  sc.layers = snapshotLayers(z); z.scene = sc.id; keepSpace(z, sc);
  if (project.settings.sceneShots) sceneShot(z, sc);
  commit();
  syncContentSoon();
  toast(`${sc.name} updated`);
}
function deleteScene(z, sc) {
  z.scenes = z.scenes.filter(x => x !== sc);
  if (z.scene === sc.id) z.scene = null;
  const left = dropScene(z, sc.id);
  commit();
  toast(`${sc.name} deleted${left ? `, also from ${left}` : ''}. ${MOD}Z brings it back.`);
}
// Move a scene ('zoneId:sceneId') into a zone: onto a scene it takes that scene's place, onto the row it goes last
function moveScene(d, z, to = z.scenes.length) {
  const [zid, sid] = d.split(':');
  const fz = zoneById(zid), moving = fz && fz.scenes.find(s => s.id === sid);
  if (!moving || (fz === z && fz.scenes[to] === moving)) return;
  fz.scenes.splice(fz.scenes.indexOf(moving), 1);
  if (!('space' in moving) && (mapped(z) || z.scenes.some(s => 'space' in s))) moving.space = null;   // (from a zone that never had a mapping)
  z.scenes.splice(to, 0, moving);
  if (fz !== z && fz.scene === moving.id) fz.scene = null;
  const left = fz !== z && dropScene(fz, moving.id);
  commit();
  if (left) toast(`${moving.name} is ${z.name}’s now: gone from ${left} of ${fz.name}. ${MOD}Z brings it back.`);
}

/* ---------- macros ---------- */
// A macro moved: from its slider, a MIDI control or a device. Moving a colour or a shared control that is off turns
// it on. Like the master, it is saved but not a step of undo, and the devices hear it at once.
// zone: a zone's id for that zone's own macro; none (or '') for All zones, which every zone takes
function setMacro(id, patch, zone = '') {
  const z = zone ? zoneById(zone) : null;
  if (zone && !z) return;
  const M = macroScopeSet(zone), d = macroDef(id);
  if (!d || !M[id] || !isObj(patch)) return;
  if (REMOTE_CLIENT) remoteOp(Object.assign({ op: 'macro', id, patch }, zone ? { zone } : {}));   // the main computer has the last word, and tells every device
  // moved: a value changed, not only its switch or how its sliders read (HSV or RGB)
  const moved = Object.keys(patch).some(k => k !== 'on' && k !== 'mode'), zones = z ? [z] : project.zones;
  const put = S => { const m = S[id], next = Object.assign({}, m, patch); if (moved && 'on' in m && !('on' in patch)) next.on = true; S[id] = fixMacro(d, next); };
  put(M);
  // All zones': what moved goes into every zone, which keeps the rest of its own (All zones' hue leaves a zone's value)
  if (!z) for (const x of zones) if (x.macros && x.macros[id]) put(x.macros);
  // a colour macro moved (its fader, the MIDI window, a device): the layers that kept their own colour take it again
  if (d.kind === 'color' && moved && macroRetake(id, zones)) remoteChanged();
  saveSoon(); remoteLiveChanged(); updateMacrosUI();
}
// Every layer (of these zones) keeping its own value for a control that follows this macro follows it again; whether any did
function macroRetake(id, zones = project.zones) {
  let n = 0;
  for (const z of zones) for (const L of z.layers) {
    if (!L.own) continue;
    for (const [sid, names] of Object.entries(L.own)) {
      const src = srcById(sid);
      if (!src) continue;
      const roles = macroRolesOf(src, effectRt(src));
      for (const name of names) if (roles[name] === id) { setOwnCtl(L, sid, name, false); n++; }
    }
  }
  return n > 0;
}
// Part i of a colour macro (hue, saturation, value; or red, green, blue) set to x, from 0 to 1
function setMacroPart(id, i, x, zone = '') { const m = macroScopeSet(zone)[id]; if (m && macroDef(id).kind === 'color') setMacro(id, macroPartPatch(m, i, clamp(x, 0, 1)), zone); }
// Which macro a control of an effect follows (a macro's id, or '' for none), for that effect wherever it plays. What
// its name makes it follow is the default, and isn't kept.
function setMacroLink(src, name, id) {
  const rt = effectRt(src), o = Object.assign({}, project.macroLinks[src.id]);
  if (id === ((rt.roles && rt.roles[name]) || '')) delete o[name]; else o[name] = id;
  project.macroLinks = Object.assign({}, project.macroLinks, { [src.id]: o });
  if (!Object.keys(o).length) delete project.macroLinks[src.id];
  commit(); renderRight(); updateMidiUI();
}
function resetMacroLinks(src) {
  const all = Object.assign({}, project.macroLinks);
  delete all[src.id];
  project.macroLinks = all;
  commit(); renderRight(); updateMidiUI();
}

/* ---------- effects ---------- */
// One control of an effect, set in every layer that plays it now (a MIDI fader on it). A scene played afterwards
// brings its own value back.
function setEffectControl(src, name, v) {
  let n = 0;
  for (const z of project.zones) if (zoneFollows(z)) for (const L of z.layers) if (L.src === src.id) { setParam(L, src, name, v); n++; }
  if (!n) return;
  remoteChanged(); commitSoft(); syncContentSoon();
}

/* ---------- playlists ---------- */
// Play, pause, next… of a playlist, from any button, menu or key. On a device they go to the main computer, which
// plays the playlists.
function playlistDo(z, pl, what, i = 0) {
  if (REMOTE_CLIENT) { remoteOp({ op: 'playlist', zone: z.id, list: pl ? pl.id : null, do: what, i }); return; }
  if (what === 'toggle') togglePlaylist(z, pl.id);
  else if (what === 'start') startPlaylist(z, pl.id);
  else if (what === 'play') playPlaylist(z, pl.id, i);
  else if (what === 'pause') pausePlaylist(z);
  else if (what === 'resume') resumePlaylist(z);
  else if (what === 'next') stepPlaylist(z, 1);
  else if (what === 'prev') stepPlaylist(z, -1);
  else if (what === 'stop') stopPlaylist(z);
}
function nextPlaylistName(z) { let n = 1; while (z.playlists.some(p => p.name === 'Playlist ' + n)) n++; return 'Playlist ' + n; }
// A new playlist opens in the Scenes panel. One playlist per zone plays when the project opens.
function addPlaylist(z, props = {}) {
  const pl = newPlaylist(Object.assign({ name: nextPlaylistName(z) }, props));
  if (pl.autoplay) z.playlists.forEach(o => { o.autoplay = false; });
  z.playlists.push(pl);
  ui.playlistOpen[z.id] = pl.id;
  if (ui.zone !== z.id) { ui.zone = z.id; ui.layer = null; renderRight(); renderSrcList(); }
  commit();
  return pl;
}
function duplicatePlaylist(z, pl) {
  const c = Object.assign(JSON.parse(JSON.stringify(pl)), { id: uid(), name: nextCopyName(pl.name, new Set(z.playlists.map(p => p.name))), autoplay: false });
  c.steps.forEach(st => { st.id = uid(); });
  z.playlists.splice(z.playlists.indexOf(pl) + 1, 0, c);
  ui.playlistOpen[z.id] = c.id;
  commit();
  toast(`${pl.name} copied as ${c.name}.`);
}
function deletePlaylist(z, pl) {
  z.playlists = z.playlists.filter(p => p !== pl);
  for (const p of z.playlists) if (p.end === pl.id) p.end = 'stop';   // one that led to it stops at its end instead
  if (z._play && z._play.list === pl.id) stopPlaylist(z);
  if (ui.playlistOpen[z.id] === pl.id) delete ui.playlistOpen[z.id];
  commit();
  toast(`${pl.name} deleted. ${MOD}Z brings it back.`);
}
// One playlist per zone plays when the project opens: turning one on turns the others off
function setPlaylistAutoplay(z, pl, on, save = true) { if (on) z.playlists.forEach(o => { o.autoplay = false; }); pl.autoplay = !!on; if (save) commit(); }
// The id of the step playing, when pl is the zone's current playlist: it stays the one playing when steps move
const playingStepId = (z, pl) => { const p = z._play; return p && p.list === pl.id && pl.steps[p.i] ? pl.steps[p.i].id : null; };
function addToPlaylist(z, pl, sceneId, at = pl.steps.length, time = 30) {
  const keep = playingStepId(z, pl);
  pl.steps.splice(clamp(at, 0, pl.steps.length), 0, newStep(sceneId, time));
  playlistEdited(z, pl, keep);
  commit();
}
// A step dropped on another takes its place
function moveStep(z, pl, id, to) {
  const keep = playingStepId(z, pl), from = pl.steps.findIndex(st => st.id === id);
  if (from < 0 || from === to) return;
  const [st] = pl.steps.splice(from, 1);
  pl.steps.splice(clamp(to, 0, pl.steps.length), 0, st);
  playlistEdited(z, pl, keep);
  commit();
}
function removeStep(z, pl, st) {
  const keep = playingStepId(z, pl);
  pl.steps = pl.steps.filter(x => x !== st);
  playlistEdited(z, pl, keep === st.id ? null : keep);
  commit();
}
// A scene that leaves its zone (deleted, or moved to another zone) leaves all that played it there, as in a file without it: the
// zone's playlists, the cues (what is left of their action is the zone's level) and the timelines' clips. Said: from what besides
// the playlists
function dropScene(z, sceneId) {
  for (const pl of z.playlists) {
    const keep = playingStepId(z, pl), n = pl.steps.length;
    pl.steps = pl.steps.filter(st => st.scene !== sceneId);
    if (pl.steps.length !== n) playlistEdited(z, pl, keep);
  }
  const acts = project.cueLists.flatMap(L => L.cues).flatMap(c => c.actions).filter(a => a.zone === z.id && a.scene === sceneId);
  for (const a of acts) a.scene = '';
  let clips = 0;
  for (const T of project.timelines) {
    const had = T.tracks[z.id] || [], left = had.filter(c => c.scene !== sceneId);
    clips += had.length - left.length;
    if (left.length === had.length) continue;
    if (left.length) T.tracks[z.id] = left; else delete T.tracks[z.id];
    if (tl.id === T.id) tl.clips[z.id] = undefined;
  }
  const some = (n, what) => n && `${n} ${what}${n === 1 ? '' : 's'}`;
  return [some(acts.length, 'cue'), some(clips, 'clip')].filter(Boolean).join(' and ');
}
// A zone deleted: the cues' actions on it and its track on the timelines go with it
function dropZone(z) {
  for (const o of [...project.cueLists, ...project.timelines]) if (o.tile) o.tile.keep = o.tile.keep.filter(id => id !== z.id);
  for (const L of project.cueLists) for (const c of L.cues) c.actions = c.actions.filter(a => a.zone !== z.id);
  for (const T of project.timelines) { delete T.tracks[z.id]; if (T.lanes) delete T.lanes[z.id]; }
}

/* ---------- adding sources from files and screens ---------- */
async function addIsfFile(file) {
  const code = await file.text();
  const src = { id: uid(), kind: 'isf', name: file.name.replace(/\.(fs|glsl|txt)$/i, ''), code };
  project.sources.push(src);
  const rt = runtimeOf(src);
  loadSource(src.id);
  ui.rightTab = 'content';
  commit(); renderSrcList(); renderRight();
  toast(rt.error ? 'Shader loaded with an error: see the Content tab' : `Loaded ${src.name}`, rt.error ? 'err' : '');
}
let mediaTarget = null;
function pickMedia(src) { mediaTarget = src || null; $('#fileMedia').click(); }
async function addMediaFile(file) {
  const target = mediaTarget;
  mediaTarget = null;
  let probe;
  try { probe = await probeMedia(file); } catch (e) { toast(e.message, 'err'); return; }
  let src = target && project.sources.includes(target) ? target : null;
  const isNew = !src;
  if (isNew) { src = { id: uid(), kind: probe.kind, name: file.name, fit: 'fit', rate: 1 }; project.sources.push(src); }
  attachMedia(src, probe);
  storeMedia(src, file);
  if (isNew) loadSource(src.id);
  syncMedia(); ui.rightTab = 'content';
  commit(); renderSrcList(); renderRight();
  if (probe.kind === 'video') toast(`${src.name}: ${probe.w} × ${probe.h}, ${fmtDur(probe.duration)}`);
}
// A file added: copied into the media library (sources.js), so it opens again by itself
function storeMedia(src, file) {
  if (!libraryOk()) return;
  const big = file.size > 50e6;
  if (big) toast(`Copying ${file.name} into the media library, so it opens again by itself…`);
  libraryPut('/media?name=' + encodeURIComponent(file.name), file)
    .then(r => { src.media = r.name; delete src._mediaGone; commitSoft(); if (big) toast(`${file.name} is in the media library.`); })
    .catch(e => toast(`${file.name} couldn't go into the media library (${e.message}): relink it next time.`, 'warn'));
}
async function startCapture(src) {
  try {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getDisplayMedia) throw new Error('not supported');
    const stream = await navigator.mediaDevices.getDisplayMedia({ video: { frameRate: 60 }, audio: false });
    const el = document.createElement('video');
    Object.assign(el, { muted: true, playsInline: true, autoplay: true });
    el.srcObject = stream;
    await el.play().catch(() => {});
    stream.getVideoTracks()[0].addEventListener('ended', () => { if (mediaEls.get(src.id) === el) releaseMedia(src.id); renderSrcList(); if (ui.rightTab === 'content') renderRight(); });
    releaseMedia(src.id); // a capture started twice
    mediaEls.set(src.id, el);
    markThumb(src);
    renderSrcList(); renderRight();
  } catch (e) {
    toast(e && e.name === 'NotAllowedError' ? 'Screen capture was blocked or cancelled. It works when nouPix is opened from noupix.py in a desktop browser.' : 'Screen capture is not available in this browser.', 'warn');
  }
}
function stopCapture(src) {
  releaseMedia(src.id);
  markThumb(src);
  renderSrcList(); renderRight();
}
function addScreenSource() {
  const src = { id: uid(), kind: 'screen', name: 'Screen capture', fit: 'stretch' };
  project.sources.push(src);
  loadSource(src.id); ui.rightTab = 'content';
  commit(); renderSrcList(); renderRight();
  startCapture(src);
}

// A camera or a video input (a capture card): a new source, opened at once on the first device of its kind
function addDeviceSource(kind) {
  const n = project.sources.filter(s => s.kind === kind).length, base = kind === 'camera' ? 'Camera' : 'Video input';
  const src = fixDeviceSource({ id: uid(), kind, name: n ? `${base} ${n + 1}` : base });
  project.sources.push(src);
  loadSource(src.id); ui.rightTab = 'content';
  commit(); renderSrcList(); renderRight();
  startDevice(src);
}
// Another device for it: closed and opened again on that one
function setSourceDevice(src, id) {
  const d = devices.list.find(x => x.deviceId === id);
  src.device = id; src.label = d ? d.label : '';
  releaseMedia(src.id); devState(src).off = false;
  commit(); startDevice(src);
}
// Its size or rate asked again: it opens again with them
function setDeviceFormat(src, key, v) {
  src[key] = v; commit();
  restartDevice(src);
}

// A stream from the network (NDI or OMT): a new source, or another stream for one already there
function setStreamSource(src, proto, name) {
  if (!src) {
    src = { id: uid(), kind: 'stream', proto, stream: name, name: name.replace(/^.*\((.*)\)$/, '$1') || name, hq: false, fit: 'stretch' };
    project.sources.push(src);
    loadSource(src.id);
  } else Object.assign(src, { proto, stream: name });
  syncStreams(); markThumb(src); ui.rightTab = 'content';
  commit(); renderSrcList(); renderRight();
  return src;
}
function setStreamQuality(src, hq) {
  if (!!src.hq === hq) return;
  src.hq = hq; syncStreams(); commit(); renderRight();
}

// The scene a zone plays when the project opens (one per zone; a playlist set to play on open goes first)
function setSceneOnOpen(z, sc, on) {
  for (const x of z.scenes) delete x.onOpen;
  if (on) sc.onOpen = true;
  commit();
  toast(on ? `${sc.name} plays when the project opens.` : `${z.name} plays no scene by itself when the project opens.`);
}

// Emptying the media library of all but this project's files (other projects that use them then ask to relink)
function cleanLibraryDialog() {
  const keep = [...new Set(project.sources.map(s => s.media).concat(project.timelines.flatMap(T => T.audios.map(A => A.media))).filter(Boolean))];
  const go = async () => {
    try {
      const r = await (await fetch('/media/clean', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ keep }) })).json();
      toast(`Removed ${r.removed} file${r.removed === 1 ? '' : 's'} from the media library (${fmtBytes(r.freed)}).`); renderRight();
    } catch (e) { toast('Could not clean the media library: ' + e.message, 'err'); }
  };
  openBox('Clean the media library', h('p', null, `This removes every image and video in the library that ${project.name} doesn't use. Other projects that use them will ask to relink them (or open from their package). Your original files aren't touched.`),
    [['Cancel'], ['Remove', go, 'danger']]);
}

/* ---------- stacking order ---------- */
// The fixtures are drawn in list order, the last on top. A whole group moves as one; fixtures picked out of a
// group move to the top or bottom of their group.
function restackSel(front) {
  const ids = new Set(ui.sel), units = selUnits();
  const move = (arr, pick) => { const a = arr.filter(pick), b = arr.filter(f => !pick(f)); return front ? b.concat(a) : a.concat(b); };
  let F = project.fixtures.slice();
  for (const gid of new Set(units.filter(u => !u.g && u.list[0].group != null).map(u => u.list[0].group))) {
    const at0 = F.findIndex(f => f.group === gid), members = F.filter(f => f.group === gid);
    F.splice(at0, members.length, ...move(members, f => ids.has(f.id)));
  }
  const whole = new Set(units.filter(u => u.g || u.list[0].group == null).flatMap(u => u.list.map(f => f.id)));
  if (whole.size) F = move(F, f => whole.has(f.id));
  project.fixtures = F;
  normalizeGroups(); markGeom(); commit(); renderRight();
}

/* ---------- copy and paste ---------- */
// What is copied (fixtures, a timeline's clip) goes on the system clipboard as text, so it pastes into another project, another
// nouPix window, or the desktop app; it is also kept here for a menu's Paste when the clipboard can't be read.
let clip = store.get('noupix.clip', null);
const clipboardNow = () => uiDocNow().defaultView.navigator.clipboard;   // (of the window one works in: another's can't be used)
function keepCopy(d, e) {
  clip = d; store.set('noupix.clip', d);
  const text = JSON.stringify(d);
  if (e && e.clipboardData) e.clipboardData.setData('text/plain', text);
  else if (clipboardNow()) clipboardNow().writeText(text).catch(() => {});
}
// What was copied last, given to then: from the system clipboard, or as kept here
const readCopy = t => { let d = null; try { d = JSON.parse(t); } catch (e) { /* not ours */ } return isClip(d) || isTlCopy(d) ? d : null; };
function fromClipboard(then) {
  const C = clipboardNow();
  if (!C || !C.readText) then(clip);
  else C.readText().then(t => then(readCopy(t) || clip), () => then(clip));
}
const isClip = d => isObj(d) && (d.noupix === 'fixtures' || d.openledmapper === 'fixtures') && Array.isArray(d.fixtures);   // and copies from before the name
function clipOfSel() {
  const sel = selected();
  if (!sel.length) return null;
  const groups = selUnits(sel).filter(u => u.g).map(u => ({ id: u.g.id, name: u.g.name, tag: u.g.tag, ...(u.g.rot ? { rot: u.g.rot } : {}) }));
  const whole = new Set(groups.map(g => g.id));
  const fixtures = sel.map(f => { const c = JSON.parse(JSON.stringify(snapshotGeom(f))); if (!whole.has(c.group)) delete c.group; delete c.addr; return c; });
  return { noupix: 'fixtures', version: 1, fixtures, groups };
}
function copySel(e) {
  const d = clipOfSel();
  if (!d) return false;
  keepCopy(d, e);
  toast(d.fixtures.length === 1 ? `Copied ${d.fixtures[0].name}` : `Copied ${d.fixtures.length} fixtures`);
  return true;
}
// Ctrl V: where they were, moved down and right while that place is taken. Paste here: centred on the point.
function pasteFixtures(d, point) {
  if (!isClip(d)) return;
  const ids = new Set(project.fixtures.map(f => f.id)), names = new Set(project.fixtures.map(f => f.name));
  const gnames = new Set(project.groups.map(g => groupName(g)));
  const gmap = new Map((Array.isArray(d.groups) ? d.groups : []).filter(g => isObj(g) && isId(g.id)).map(g => [String(g.id),
    { id: uid(), name: typeof g.name === 'string' && g.name ? (gnames.has(g.name) ? nextCopyName(g.name, gnames) : g.name) : nextGroupName(), tag: isTag(g.tag) ? g.tag : '', open: true,
      ...(Number.isFinite(g.rot) && g.rot ? { rot: wrap180(g.rot) } : {}) }]));
  const of = new Map(), list = d.fixtures.filter(f => isObj(f) && TYPE_LABEL[f.type]).map((f0, i) => {
    const f = JSON.parse(JSON.stringify(f0));
    delete f.id; delete f.addr; f.locked = false;
    if (typeof f.gamma !== 'number') f.gamma = project.settings.gamma;
    const g = isId(f.group) && gmap.get(String(f.group));
    if (g) f.group = g.id; else delete f.group;
    fixFixture(f, i, ids);
    let n = f.name;
    if (names.has(n)) n = nextCopyName(f.name, names);
    f.name = n; names.add(n);
    of.set(f, f0.id);
    return f;
  });
  if (!list.length) return;
  const b = boxOf(list), off = Math.max(project.settings.grid, 10) * 2;
  let dx = 0, dy = 0;
  if (point) { dx = point[0] - (b.x0 + b.x1) / 2; dy = point[1] - (b.y0 + b.y1) / 2; }
  else {
    const near = (a, b) => typeof a === 'number' ? typeof b === 'number' && Math.abs(a - b) < 0.01 : Array.isArray(a) ? Array.isArray(b) && a.length === b.length && a.every((v, i) => near(v, b[i])) : a === b;
    const at = (f, ox, oy) => { const c = JSON.parse(JSON.stringify(f)); moveFixture(c, JSON.parse(JSON.stringify(f)), ox, oy); return c; };
    const taken = g => project.fixtures.some(f => f.type === g.type && Object.keys(FIXTURE_FIELDS[g.type]).every(k => near(f[k], g[k])));
    for (let k = 0; k < 50 && taken(at(list[0], dx, dy)); k++) { dx += off; dy += off; }
  }
  // those placed in space go as far there; where Flat shows a zone, along what one sees, and pasted at a point there all of them so
  // that they show there; where another mapping does, beside what they are a copy of
  const held = in3d() ? null : heldAt(...(point || [(b.x0 + b.x1) / 2 + dx, (b.y0 + b.y1) / 2 + dy])), K = eyeOf(held);
  let by = K ? alongEye(K, dx * K.s, dy * K.s) : held && point ? aside3(off, off) : aside3(dx, dy);
  if (K && point) {
    const S = boxOf2(list.flatMap(f => { const P = fx3(f, computePoints(f)), out = []; for (let i = 0; i < P.length; i += 3) out.push(...seenAt(K, [P[i], P[i + 1], P[i + 2]])); return out; }));
    by = alongEye(K, point[0] - (S.x0 + S.x1) / 2, point[1] - (S.y0 + S.y1) / 2);
  }
  for (const f of list) { if (has3(f) || (K && point)) move3(f, by); shiftFixture(f, dx, dy); if (isId(of.get(f))) copyHands(String(of.get(f)), f.id); }
  project.groups.push(...[...gmap.values()].filter(g => list.some(f => f.group === g.id)));
  project.fixtures.push(...list);
  ui.sel = new Set(list.map(f => f.id));
  normalizeGroups(); markGeom(); rebuildGeometry();
  const there = held && point ? list.filter(f => inZone(f) === held) : [];
  if (there.length) {   // (laid out with the others there, and from there to the point)
    const s = boxAround(there.map(shownBox)), x = point[0] - (s.x0 + s.x1) / 2, y = point[1] - (s.y0 + s.y1) / 2;
    if (Math.hypot(x, y) > 0.5) { moveAll(asTheyAre(there), x, y); freshLayout(); }
  }
  commit(); onSelection();
  toast(`Pasted ${list.length === 1 ? list[0].name : list.length + ' fixtures'}. Patch ${list.length === 1 ? 'it' : 'them'} with right-click → Patch to.`);
}
const pasteFromClipboard = point => fromClipboard(d => (isClip(d) ? pasteFixtures(d, point) : toast('Nothing to paste: copy fixtures first (right-click → Copy, or ' + MOD + 'C).')));

/* ---------- a controller's patch: by universes, by pixels, or manual ---------- */
// Manual: every fixture keeps an address of its own, so changing one never moves the others (one without would follow
// the fixture before it). Those without get where they are now, or the next free address when they aren't sent.
function manualPin(c) {
  if (c.mode !== 'manual') return;
  ensurePatch();
  for (const id of c.chains[0] || []) {
    const f = fxById(id), p = f && f._patch;
    if (!f || f.addr) continue;
    f.addr = p && p.first >= 0 ? addrOf(p, p.first) : manualNextFree(c, f);
  }
}
// Patch mode: universes per output, pixels per output, or manual (each fixture its own address). Into Manual, every
// fixture keeps the address it has; out of it, they all go on OUT 1 in the order of their addresses.
function setCtrlMode(c, mode) {
  if (c.mode === mode) return;
  ensurePatch();
  const ids = c.chains.flat().filter(fxById);
  if (mode === 'manual') {
    for (const id of ids) { const f = fxById(id), p = f._patch; if (p && p.first >= 0) f.addr = addrOf(p, p.first); }
    c.chains = [ids];
    c.mode = 'manual';
    markPatch(); manualPin(c);
    if (ids.length) toast(`${c.name} is manual now: its ${ids.length} fixture${ids.length > 1 ? 's' : ''} kept their addresses. Change one in the list or in the Inspector.`);
  } else {
    if (c.mode === 'manual') {
      const at = id => { const p = fxById(id)._patch; return p && p.first >= 0 ? p.base * 512 + p.first : 1e12; };
      ids.sort((a, b) => at(a) - at(b));
      for (const id of ids) delete fxById(id).addr;
      c.mode = mode;
      c.chains = [ids];
      ensureChains(c);
      if (ids.length) toast(`${ids.length} fixture${ids.length > 1 ? 's' : ''} on OUT 1, in the order of their addresses: drag them to the outputs they are wired to.`);
    } else c.mode = mode;
  }
  ensureChains(c);
  markPatch(); commit(); renderRight();
}
// Same for all off: each output its own count (the ones it had before, outputs without one starting from the one for
// all); on again: the one for all as it was. Neither overwrites the other, so ticking and unticking loses nothing.
function setOwnCounts(c, own) {
  if (own) {
    c.same = false;
    const fill = (a, v) => { a = Array.isArray(a) ? a : []; while (a.length < c.outputs) a.push(v); return a; };
    c.upos = fill(c.upos, c.upo); c.pxOuts = fill(c.pxOuts, c.pxOut);
  } else delete c.same;
  markPatch(); commit();
}
// How the outputs start, filled from where they are now so nothing moves until a value is changed
function setPxPlace(c, v) {
  if (v === 'typed') c.outAt = ctrlOuts(c).map(x => ({ u: x.base, ch: x.start + 1 }));
  if (v === 'channel') delete c.pxPlace; else c.pxPlace = v;
  markPatch(); commit();
}
// An output's start (Pixels, typed) right after the one before ends, or on the next universe
function outAfterPrevious(c, o, newUni) {
  const P = ctrlOuts(c)[o - 1];
  if (!P) return;
  let abs = P.base * 512 + P.end;
  if (abs % 512 && (newUni || (!c.split && abs % 512 + c.chPx > 512))) abs += 512 - abs % 512;
  c.outAt = c.outAt || [];
  c.outAt[o] = { u: Math.floor(abs / 512), ch: abs % 512 + 1 };
  markPatch(); commit();
}
// Fixtures on a manual controller one after another, from an address (whole pixels: one that would not fit in
// what is left of a universe, but fits in one, starts on the next)
function addressInSequence(ids, from) {
  let lin = from.u * 512 + from.ch - 1;
  for (const id of ids) {
    const f = fxById(id);
    if (!f) continue;
    const w = BPP(f), need = (f._n || pixelCount(f)) * w, s = lin % 512;
    if (s && (s + w > 512 || (need <= 512 && s + need > 512))) lin += 512 - s;
    f.addr = { u: Math.floor(lin / 512), ch: lin % 512 + 1 };
    lin = Math.floor(lin / 512) * 512 + pixelRun(lin % 512, f._n || pixelCount(f), w, false);
  }
  markPatch(); commit(); renderRight();
}

/* ---------- colour palettes ---------- */
// The show's colours by name (project.palettes; model.js). A palette added from a template is the project's own copy.
function addPalette(name, colors) {
  const P = { id: uid(), name: name || 'Palette ' + ((project.palettes || []).length + 1), colors: (colors || []).map(([n, hex]) => ({ id: uid(), name: n, hex: hex.toUpperCase() })) };
  (project.palettes = project.palettes || []).push(P);
  commit({ lists: false });
  return P;
}
function addPaletteColor(P, name, hex) {
  const c = { id: uid(), name: name || 'Colour ' + (P.colors.length + 1), hex: hex.toUpperCase() };
  P.colors.push(c);
  commit({ lists: false });
  return c;
}
// A palette colour changed: every control linked to it takes it at once. live: while dragging (commitSoft), so the
// drag is one step of undo when it ends.
function setPaletteColor(id, hex, live = false) {
  const hit = palColor(id);
  if (!hit || hit.c.hex === hex.toUpperCase()) return;
  hit.c.hex = hex.toUpperCase();
  paletteRepaint(id);
  if (live) commitSoft(); else commit({ lists: false });
}
// A palette's name, or one of its colours'
function renamePalette(x, name) { if (name && name.trim()) { x.name = name.trim().slice(0, 60); commit({ lists: false }); } }
// Removed: what linked to it keeps its colour, linked to nothing
function removePaletteColor(id) {
  const hit = palColor(id);
  if (!hit) return;
  paletteForget(id);
  hit.P.colors = hit.P.colors.filter(c => c.id !== id);
  commit({ lists: false });
}
function removePalette(P) {
  for (const c of P.colors) paletteForget(c.id);
  project.palettes = project.palettes.filter(x => x !== P);
  commit({ lists: false });
}
function movePalette(P, by) {
  const a = project.palettes, i = a.indexOf(P), j = i + by;
  if (i < 0 || j < 0 || j >= a.length) return;
  a.splice(i, 1); a.splice(j, 0, P);
  commit({ lists: false });
}

/* ---------- cue lists and timelines in the Scenes panel ---------- */
// A cue list or a timeline stored as a scene: a tile in the Scenes panel's Cue lists or Timelines row (o.tile: stop the
// other zones when it starts, and the zones that keep playing then); removed, it goes
function setTile(o, on) {
  if (on && !o.tile) o.tile = { stop: false, keep: [] };
  else if (!on) { delete o.tile; rowGone(project.cueLists.includes(o) ? 'cues' : 'tl'); }
  commit();
}
// The last tile of a row gone, and its master with it: full again, unless a control still drives it, so nothing is dimmed by a
// slider that isn't there. The zones it held come up over the fade for new scenes
function rowGone(k) {
  const m = rowMaster(k);
  if (m > 0.999 || rowUsed(project, k)) return;
  setRowMaster(k, 1);
  for (const z of project.zones) if (z._by === k) z._turn = { r: m * turnNow(z), start: clockT, dur: project.settings.fade };
}
function setTileOptions(o, stop, keep) {
  if (!o.tile) return;
  o.tile.stop = !!stop; o.tile.keep = keep.filter(id => zoneById(id));
  commit();
}
// A row's master: how much of the light of the zones a cue list or the timeline plays shows (zoneRun)
function setRowMaster(k, v, from) {
  project.masters[k] = clamp(v, 0, 1);
  for (const r of scenesRoots().flatMap(root => $$(`[data-vm="${k}"]`, root))) if (r !== from) { r.value = project.masters[k]; rangeFill(r); }
  for (const t of scenesRoots().flatMap(root => $$(`[data-vm-pct="${k}"]`, root))) t.textContent = pct(project.masters[k]);
}
// ■ on a row: what its cue lists or timeline play stops, over the fade for new scenes
function stopRow(k) {
  if (k === 'cues') for (const L of project.cueLists) cueStop(L); else tlPause();
  for (const z of project.zones) if (z._by === k) zoneFadeStop(z, project.settings.fade);
  if (k === 'tl') tlStop(tlOf(tl.id));
  refreshScenes();
}

/* ---------- 3D ---------- */
// The canvas smaller, with everything on it: fixtures (their drawing and their place in space), zones and the grid keep
// their places, so the lights show the same picture from content drawn with fewer pixels. The stage looks the same
function scaleCanvas(k) {
  const s = project.settings, W = s.compW, H = s.compH, F = { cx: 0, cy: 0, angle: 0 };
  s.compW = clamp(Math.round(W * k), 16, 8192); s.compH = clamp(Math.round(H * k), 16, 8192);
  for (const f of project.fixtures) {
    const lock = f.pitchLock;
    delete f.pitchLock;   // its pixels stay as many as they are
    scaleFixture(f, JSON.parse(JSON.stringify(f, replacer)), F, 0, 0, k, k);
    if (lock) f.pitchLock = r3(lock * k);
    if (f.type === 'dot') f.size = r3(f.size * k);
    for (const key of ['a3', 'b3', 'p3']) if (f[key]) f[key] = f[key].map(v => r3(v * k));
    if (f.t3) for (const q of ['x', 'y', 'z']) f.t3[q] = r3(f.t3[q] * k);
  }
  for (const z of project.zones) {
    const x1 = z.x + z.w >= W ? s.compW : Math.round((z.x + z.w) * k), y1 = z.y + z.h >= H ? s.compH : Math.round((z.y + z.h) * k);
    z.x = Math.round(z.x * k); z.y = Math.round(z.y * k); z.w = Math.max(1, x1 - z.x); z.h = Math.max(1, y1 - z.y);
    clampZone(z);
  }
  s.grid = Math.max(1, r3(s.grid * k));
  ui.view.zoom = clamp(ui.view.zoom / k, 0.05, 40);
  if (ui.cam3) { ui.cam3.dist *= k; ui.cam3.t = ui.cam3.t.map(v => v * k); }
  markGeom(); markPatch(); commit(); renderRight(); redrawStage();
}
// Half the canvas, where it still has a point of its own for each LED: its new size, or null
function halfCanvas() {
  const s = project.settings, W = Math.round(s.compW / 2), H = Math.round(s.compH / 2);
  if (Math.max(W, H) < 160 || project.fixtures.some(f => f.type !== 'dot' && f._n > 1 && f._pitch / 2 < 1)) return null;
  return [W, H];
}
// A zone's mapping onto its fixtures in space, or none (null), a step of undo; view: from where, for Flat's View. Each scene keeps
// the one it has: another chosen is saved in the scene playing, or as a new one, when asked (updateScene, storeScene)
function setSpace(space, z = selZone(), view = null) {
  if (!z) return;
  for (const sc of z.scenes) if (!('space' in sc)) sc.space = null;
  z._go = null;
  setSpaceOf(z, space);
  if (view) z.view = fixView(view);
  freshLayout(); commit({ lists: false }); refreshScenes();   // (the scene playing: edited, or no more)
  redrawStage(); renderRight();
}
// A scene's mapping, as its zone has it now (nothing in a zone where none ever had one)
function keepSpace(z, sc) { if (mapped(z) || z.scenes.some(s => 'space' in s)) sc.space = fixSpace(z.space); }
// A ready-made shape (shapes.js), its strips a group in space, beside the rig where one stands there, and sketched on the
// canvas
function addShape(id, given) {
  const { S, set, strips } = shapeStrips(id, given);
  if (geomDirty) rebuildGeometry();
  const list = shapeFixtures(strips, set.px, besideRig(boxOf3(strips.flatMap(s => s.p)), floorY()));
  const same = new RegExp(`^${S.name}( \\d+)?$`), n = Math.max(0, ...project.groups.concat(project.fixtures).filter(x => same.test(x.name)).map(x => +(/\d+$/.exec(x.name) || [1])[0])), name = S.name + (n ? ` ${n + 1}` : '');
  if (list.length > 1) { const g = { id: uid(), name, tag: '', open: false }; project.groups.push(g); for (const f of list) f.group = g.id; } else list[0].name = name;
  project.fixtures.push(...list);
  ui.sel = new Set(list.map(f => f.id));
  markGeom(); rebuildGeometry(); commit(); renderRight();
  if (shows3()) fit3d(); else redrawStage();   // (the whole rig in view, with what came)
  toast(`${name} added: ${list.length === 1 ? `one strip of ${fmtN(set.px)} pixels.` : `${list.length} strips of ${fmtN(set.px)} pixels.`}` + (shows3() ? '' : ' 3D on the stage bar shows it in space.'));
}
function move3Sel(d) {
  const list = selected().filter(f => !f.locked);
  if (!list.length) return;
  for (const f of list) move3(f, d);
  markGeom();
}
// The selection turned by deg about an axis through its middle in space
function turn3Sel(axis, deg) {
  const list = selected().filter(f => !f.locked), B = bounds3(list);
  if (!B) return;
  for (const f of list) turn3(f, axis, deg, B.c);
  markGeom(); commit({ lists: false }); renderRight();
}
function layFlatSel() {
  const list = selected().filter(f => has3(f));
  if (!list.length) return;
  list.forEach(f => { layFlat(f); fitPitch(f); });   // (a locked pitch: as many pixels as its drawing takes)
  markGeom(); commit({ lists: false }); renderRight();
  toast(list.length === 1 ? `${list[0].name} lies flat again, as drawn.` : `${list.length} fixtures lie flat again, as drawn.`);
}
// In runs: the fixtures given (or every one) split into one continuous run per output of the controller, each fixture
// turned the way its run goes
function suggestRunsOn(c, base = project.fixtures) {
  if (!c) return;
  if (c.mode === 'manual') { toast(`${c.name} is patched by hand (Manual): give it outputs to patch in runs.`); return; }
  const list = base.filter(f => f.enabled && f._n);
  if (!list.length) { toast('Nothing to patch in runs: select fixtures, or add some.'); return; }
  // what each output takes, its pixels or its universes' worth of these fixtures' pixels, less what else is on it; the empty
  // ones alone while all of these fit there
  const w = BPP(list[0]), ids = new Set(list.map(f => f.id)), takes = o => (c.mode === 'pixels' ? pxOutOf(c, o) : c.split ? Math.floor(upoOf(c, o) * 512 / w) : upoOf(c, o) * Math.floor(512 / w));
  const outs = c.chains.map((ch, o) => { const other = ch.map(fxById).filter(f => f && !ids.has(f.id)); return { o, empty: !other.length, px: takes(o) - other.reduce((a, f) => a + pixelCount(f), 0) }; }).filter(r => r.px > 0);
  if (!outs.length) { toast(`${c.name} has no room left on its outputs.`, 'warn'); return; }
  const sum = (l, px) => l.reduce((a, x) => a + px(x), 0), empty = outs.filter(r => r.empty), use = empty.length && sum(empty, r => r.px) >= sum(list, f => f._n) ? empty : outs;
  const runs = suggestRuns(list, use.length, use.map(r => r.px));
  for (const f of list) unassign(f.id);
  runs.forEach((run, k) => run.forEach(s => { if (s.flip) s.f.reverse = !s.f.reverse; c.chains[use[k].o].push(s.f.id); }));
  markGeom(); markPatch(); rebuildGeometry(); commit(); renderRight();
  ensurePatch();
  const used = runs.filter(r => r.length), jumps = countJumps(c), over = list.filter(f => f._patch && f._patch.overflow).length, long = Math.min(over, list.filter(f => f._n > Math.max(...use.map(r => takes(r.o)))).length);
  toast(`${list.length} fixtures in ${used.length} run${used.length === 1 ? '' : 's'} on ${c.name}: ${used.map(r => r.length).join(', ')}.`
    + (jumps ? ` ${jumps} jump${jumps === 1 ? '' : 's'} need a longer cable.` : ' Every run is continuous.')
    + (long ? ` ${long} ${long === 1 ? 'is' : 'are'} longer than an output takes: split ${long === 1 ? 'it' : 'them'}, or give the output more pixels.` : over ? ` ${over} ${over === 1 ? 'doesn’t' : 'don’t'} fit on its outputs.` : ''), over ? 'warn' : undefined);
}
// Where one fixture's data ends far from where the next one on its output begins: a longer cable there
function countJumps(c) {
  let n = 0;
  for (const chain of c.chains) chain.map(fxById).filter(f => f && f._n).forEach((f, k, L) => { if (k && jumpBetween(L[k - 1], f)) n++; });
  return n;
}
function jumpBetween(a, b) {
  const P = a._p3 || fx3(a, a._pts), Q = b._p3 || fx3(b, b._pts), n = P.length / 3, d = Math.hypot(P[3 * n - 3] - Q[0], P[3 * n - 2] - Q[1], P[3 * n - 1] - Q[2]);
  const step = R => (R.length >= 6 ? Math.hypot(R[3] - R[0], R[4] - R[1], R[5] - R[2]) : 0);   // its pixels' spacing in space
  return d > Math.max(1, Math.max(step(P), step(Q)) * 3);
}
