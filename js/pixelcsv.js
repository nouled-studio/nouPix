// nouPix · js/pixelcsv.js
// Pixels as a CSV: each row a pixel (or a fixture of several) with its name, its color order, its universe and channel
// and its place in space. Read in (importCsvDialog, from the Project menu, Import… in the 3D view or a file dropped), by
// the names its columns have in nouPix, in MADRIX (its Patch Editor's fixture list), in ENTTEC ELM (what its 3D stages
// import, what its 2D stages export: elmRows) and in other programs, whatever else it holds left alone: rows one after
// the other on their addresses become one fixture, a strip where they lie evenly on a line, else a path with a pixel at
// each point (f.each); the patch as Manual controllers, each pixel at the address the file gives it. Written out
// (exportPixels) with only what nouPix uses, places and universes counted as MADRIX does, so it reads them too, or as ELM
// takes them (exportElm).

// What each column may be called: MADRIX's names first, then other programs'
const CSV_NAMES = {
  maker: ['manufacturer'], product: ['fixture', 'product', 'fixturetype'], name: ['displayname', 'name', 'label'], mode: ['mode', 'dmxmode', 'operationmode'],
  count: ['channelcount', 'channels', 'dmxchannels'], depth: ['colordepth'], uni: ['universe', 'dmxuniverse', 'startuniverse', 'uni'],
  ch: ['channel', 'dmxchannel', 'startchannel', 'dmxstartchannel'], addr: ['patch', 'dmxaddress', 'address'], groups: ['groups', 'group'],
  x: ['positionx', 'posx', 'x'], y: ['positiony', 'posy', 'y'], z: ['positionz', 'posz', 'z'], rot: ['rotationz', 'rotz'],
  order: ['colororder', 'colourorder', 'pixeltype', 'order'], bits: ['bits', 'resolution'], ip: ['ip', 'ipaddress', 'controllerip'], proto: ['protocol'],
};
// ELM's: x, y, z, protocol, universe, address, type and bits, and maybe strip, order (the pixel's place along it) and name,
// for a 3D stage; no z, and a group and sub-group, from a 2D one. Lines starting with # are notes.
const ELM_NAMES = {
  x: ['x'], y: ['y'], z: ['z'], proto: ['protocol'], type: ['type', 'pixeltype'], bits: ['bits', 'bitdepth'], uni: ['universe'], ch: ['address', 'startchannel'],
  strip: ['strip'], name: ['name'], groups: ['group1', 'group'], sub: ['group2', 'subgroup'],
};
// ELM's pixel types that nouPix has under another name, or not quite: its color order, its channels, what to say of it
const ELM_TYPES = {
  RGBWMAX: ['RGBW', 4], RGBA: ['RGBW', 4, 'amber'], RGBWA: ['RGBW', 5, 'amber'], RGBAW: ['RGB', 5, 'amber'],
  WHITESINGLE: ['W', 1], WHITE: ['W', 1], WHITECOOL: ['W', 1], WHITENEUTRAL: ['W', 1], WHITEWARM: ['W', 1], WHITEDUAL: ['WC', 2],
  WHITETRIPLE: ['RGB', 3, 'white'], WWA: ['RGB', 3, 'white'], WAW: ['RGB', 3, 'white'], AWW: ['RGB', 3, 'white'],
};

/* ---------- reading ---------- */
// The lines as fields, separated by what the first line has most of; quoted fields may hold separators and line ends
function csvRows(text) {
  const head = text.slice(0, (text.search(/[\r\n]/) + 1 || text.length + 1) - 1), sep = [',', ';', '\t', '|'].map(s => [s, head.split(s).length]).sort((a, b) => b[1] - a[1])[0][0];
  const rows = [];
  let row = [], f = '', q = false;
  const field = () => { row.push(f.trim()); f = ''; }, line = () => { field(); if (row.some(v => v)) rows.push(row); row = []; };
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) { if (c !== '"') f += c; else if (text[i + 1] === '"') { f += '"'; i++; } else q = false; }
    else if (c === '"' && !f.trim()) { q = true; f = ''; }
    else if (c === sep) field();
    else if (c === '\n' || c === '\r') { if (c === '\r' && text[i + 1] === '\n') i++; line(); }
    else f += c;
  }
  if (f || row.length) line();
  return rows;
}
// A length as written: 12, 1.5, 1,736m, 40 cm; in metres when it says its unit
function csvLen(v) {
  const m = /^([+-]?[\d.,]+(?:e[+-]?\d+)?)\s*(mm|cm|m|in|ft|")?$/i.exec(v || '');
  if (!m) return null;
  let s = m[1];
  s = s.includes(',') && s.includes('.') ? (s.lastIndexOf(',') > s.lastIndexOf('.') ? s.replace(/\./g, '').replace(',', '.') : s.replace(/,/g, '')) : s.replace(',', '.');
  const n = parseFloat(s), u = (m[2] || '').toLowerCase();
  return isFinite(n) ? { n: n * ({ mm: 0.001, cm: 0.01, m: 1, in: 0.0254, '"': 0.0254, ft: 0.3048 }[u] || 1), unit: !!u } : null;
}
// Which column each value is in, by the names it may have
function csvCols(head, names) {
  const col = {};
  for (const [k, list] of Object.entries(names)) { const n = list.find(x => head.includes(x)); if (n) col[k] = head.indexOf(n); }
  return col;
}
const csvInt = v => (v === '' || isNaN(parseInt(v, 10)) ? null : parseInt(v, 10));
// The file as rows of { p: x, y, z; n pixels of `per` colours, order, bits; u, ch from 0 (null: no address); … }
function readPixelCsv(text) {
  // the notes before its first line, each starting with # (a first column called # is none)
  const lines = csvRows(text.replace(/^(?:[ \t]*"?#(?!"?[ \t]*[,;\t|][ \t]*"?[^\s,;|"])[^\r\n]*(?:\r\n?|\n|$)|[ \t]*(?:\r\n?|\n))+/, ''));
  if (lines.length < 2) throw new Error('no rows in it');
  const head = lines[0].map(v => v.toLowerCase().replace(/[^a-z0-9]/g, ''));
  if (head.includes('x') && head.includes('protocol') && !head.includes('colororder') && (head.includes('type') || head.includes('pixeltype'))) return elmRows(lines, head);
  const col = csvCols(head, CSV_NAMES);
  if (col.x == null && col.y == null) throw new Error('its first line has no Position X and Position Y');
  const rows = [], get = (r, k) => (col[k] == null ? '' : r[col[k]] || '');
  let units = false, skipped = 0;
  for (const r of lines.slice(1)) {
    const P = ['x', 'y', 'z'].map(k => (get(r, k) === '' ? { n: 0 } : csvLen(get(r, k))));
    if (P.some(v => !v)) { skipped++; continue; }
    units = units || P.some(v => v.unit);
    const mode = get(r, 'mode'), what = `${get(r, 'product')} ${mode}`.toUpperCase(), given = get(r, 'order').toUpperCase().replace(/[^A-Z]/g, '');
    const count = parseInt(get(r, 'count'), 10) || +(/(\d+)\s*CH/.exec(what) || [])[1] || 0, grid = /(\d+)\s*X\s*(\d+)/.exec(what);
    const bits = get(r, 'bits') === '16' || (get(r, 'bits') === '' && /16[\s-]*BIT/.test(what)) ? 16 : 8;
    let per = ORDERS.includes(given) ? given.length : parseInt(get(r, 'depth'), 10) || 0;
    if (!(per >= 1 && per <= 4)) per = /RGBW/.test(what) ? 4 : /RGB/.test(what) ? 3 : count && count <= 4 ? count : count && count % 3 && count % 4 === 0 ? 4 : 3;
    const n = Math.max(1, Math.round((count || per * bits / 8) / (per * bits / 8)));
    let u = get(r, 'uni') === '' ? null : parseInt(get(r, 'uni'), 10), ch = get(r, 'ch') === '' ? null : parseInt(get(r, 'ch'), 10);
    const both = /^(\d+)\D+(\d+)$/.exec(get(r, 'addr'));
    if (u == null && ch == null && both) { u = +both[1]; ch = +both[2]; }
    if (u != null && ch == null) ch = 1;   // as MADRIX reads it: only one of them, the other is 1
    if (ch != null && u == null) u = 1;
    rows.push({ p: P.map(v => v.n), n, per, bits, order: ORDERS.includes(given) ? given : '', u: isFinite(u) ? u : null, ch: isFinite(ch) ? ch : null,
      name: get(r, 'name'), product: get(r, 'product'), kind: `${get(r, 'maker')}|${what}`, group: get(r, 'groups').split(',')[0].trim(), rot: parseFloat(get(r, 'rot').replace(',', '.')) || 0,
      grid: n > 1 && grid && +grid[1] * +grid[2] === n ? [+grid[1], +grid[2]] : null, ip: get(r, 'ip'), proto: /sacn|e1\.?31/i.test(get(r, 'proto')) ? 'sacn' : 'artnet' });
  }
  if (!rows.length) throw new Error('no positions in it');
  // universes and channels count from 1, unless there is a 0
  const at = rows.filter(r => r.u != null), u0 = at.some(r => r.u === 0) ? 0 : 1, c0 = at.some(r => r.ch === 0) ? 0 : 1;
  for (const r of at) { r.u -= u0; r.ch -= c0; csvAddr(r); }
  return { rows, units, skipped, from1: u0 === 1, away: false, up: units ? 'y' : 'down', by: head.includes('identifier') || head.includes('displayname') ? 'MADRIX' : '', notes: [] };
}
const csvAddr = r => { if (r.u == null || r.ch == null || r.u < 0 || r.u > 32767 || r.ch < 0 || r.ch > 511) { r.u = null; r.ch = null; } };
// ELM's: a row per pixel. Universes as ELM shows them: Art-Net's from 0, sACN's and KiNet's from 1. In a 3D stage Y goes up
// and Z away from the front; a 2D one counts Y down from the top. KiNet, which nouPix doesn't send, comes in unpatched
function elmRows(lines, head) {
  const col = csvCols(head, ELM_NAMES), get = (r, k) => (col[k] == null ? '' : r[col[k]] || ''), rows = [], says = new Set(), solid = col.z != null;
  if (col.y == null) throw new Error('its first line has no y');
  let skipped = 0;
  for (const r of lines.slice(1)) {
    if (r[0].startsWith('#')) continue;
    const P = ['x', 'y', 'z'].map(k => (k === 'z' && !solid ? { n: 0 } : csvLen(get(r, k))));
    if (P.some(v => !v)) { skipped++; continue; }
    // the type: letters in their order, or a name (RGBWmax, WhiteDual…); 16 at its end in older files (RGB16)
    const t = get(r, 'type').toUpperCase().replace(/[^A-Z0-9]/g, ''), type = t.replace(/(8|16)$/, ''), known = ELM_TYPES[type], order = known ? known[0] : ORDERS.includes(type) ? type : '';
    const bits = get(r, 'bits') === '16' || (get(r, 'bits') === '' && t.endsWith('16')) ? 16 : 8, per = known ? known[1] : order ? order.length : clamp(type.length || 3, 1, 4);
    if (known && known[2]) says.add(known[2]);
    const p = get(r, 'proto').toLowerCase(), proto = /sacn|e1\.?31/.test(p) ? 'sacn' : /kinet/.test(p) ? 'kinet' : 'artnet';
    if (proto === 'kinet') says.add('kinet');
    const label = get(r, 'name'), cut = col.groups == null ? label.indexOf(' / ') : -1;   // (Group / Fixture, as elmCsv writes it)
    const u = csvInt(get(r, 'uni')), ch = csvInt(get(r, 'ch')), row = { p: P.map(v => v.n), n: 1, per, bits, order, u: u == null ? null : u - (proto === 'artnet' ? 0 : 1), ch: ch == null ? null : ch - 1,
      name: (cut > 0 ? label.slice(cut + 3) : label) || get(r, 'sub') || (get(r, 'strip') && `Strip ${get(r, 'strip')}`), sub: !!get(r, 'sub'), product: '', kind: type, group: cut > 0 ? label.slice(0, cut) : get(r, 'groups'), rot: 0, grid: null, ip: '', proto, strip: get(r, 'strip') };
    csvAddr(row);
    rows.push(row);
  }
  if (!rows.length) throw new Error('no positions in it');
  const notes = [says.has('amber') && 'nouPix has no amber: pixels with it come in without it.', says.has('white') && 'Pixels of three whites come in as RGB.', says.has('kinet') && 'nouPix doesn’t send KiNet: those pixels come in unpatched.'].filter(Boolean);
  return { rows, units: false, skipped, from1: false, away: solid, up: solid ? 'y' : 'down', by: 'ELM', notes };
}

/* ---------- rows into fixtures ---------- */
const csvBase = file => file.replace(/\.[^.]+$/, '').trim() || 'Pixels';
const dist3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
const median = v => (v.length ? v.slice().sort((a, b) => a - b)[v.length >> 1] : 0);
// Runs of pixels one after the other: on their addresses, of one kind, group and controller; broken where the next is
// far from it (another strip), or where the file says another strip begins; in nouPix's own files (they have a Color
// Order), where the name changes. Strips that share their addresses, one the double of the other, stay apart: a pixel
// goes on in the nearest of the runs it would follow
function csvRuns(data) {
  const R = data.rows, wide = r => r.per * r.bits / 8, home = r => `${r.ip}|${r.proto}`;
  // a pixel over the end of a universe goes on in the next one on a controller that fills them to the last channel
  const split = new Set(R.filter(r => r.u != null && r.n === 1 && r.ch + wide(r) > 512).map(home));
  const list = R.map((r, i) => ({ r, i })).sort((a, b) => home(a.r).localeCompare(home(b.r)) || (a.r.u == null) - (b.r.u == null) || (a.r.u == null ? 0 : a.r.u - b.r.u || a.r.ch - b.r.ch) || a.i - b.i).map(x => x.r);
  // where a pixel is on the wire, and where the one after it would be; without addresses, they follow as in the file
  const place = (r, lin) => (r.u == null ? home(r) : `${home(r)}|${lin}`), after = r => { const e = r.u * 512 + r.ch + wide(r); return !split.has(home(r)) && e % 512 + wide(r) > 512 ? e + 512 - e % 512 : e; };
  const named = new Map(); for (const r of list) named.set(r.name, (named.get(r.name) || 0) + 1);
  const goesOn = (a, r) => r.n === 1 && a.n === 1 && r.per <= 4 && a.per === r.per && a.bits === r.bits && a.order === r.order && a.kind === r.kind && a.group === r.group && a.strip === r.strip
    && (a.name === r.name || (named.get(a.name) === 1 && named.get(r.name) === 1));
  const runs = [], open = new Map();   // the runs waiting for a pixel at a place
  for (const r of list) {
    const here = open.get(place(r, r.u * 512 + r.ch)) || [], last = run => run[run.length - 1];
    let run = null;
    for (const g of here) if (g.length < MAX_FX_PIXELS && goesOn(last(g), r) && (!run || dist3(last(g).p, r.p) < dist3(last(run).p, r.p))) run = g;
    if (run) { here.splice(here.indexOf(run), 1); run.push(r); } else runs.push(run = [r]);
    const k = place(r, after(r)), next = open.get(k);
    if (next && r.u != null) next.push(run); else open.set(k, [run]);
  }
  const out = [];
  for (const run of runs) {
    if (run.length < 3 || csvNamed(run)) { out.push(run); continue; }
    const steps = run.slice(1).map((r, i) => dist3(run[i].p, r.p)), far = Math.max(1e-9, median(steps)) * 2.5, parts = [[run[0]]];
    steps.forEach((d, i) => { if (d > far) parts.push([]); parts[parts.length - 1].push(run[i + 1]); });
    if (run.length / parts.length >= 3) out.push(...parts); else out.push(run);   // points all over: one fixture
  }
  return { runs: out, split };
}
const csvNamed = run => !!run[0].strip || (run.length > 1 && !run[0].sub && !!run[0].order && !!run[0].name && run[0].name === run[1].name);
// Whether pixels lie evenly along a straight line
function evenLine(P) {
  const n = P.length, a = P[0], b = P[n - 1], L = dist3(a, b);
  if (n < 2 || !(L > 0)) return false;
  const tol = L / (n - 1) * 0.05;
  return P.every((p, i) => dist3(p, a.map((v, q) => v + (b[q] - v) * i / (n - 1))) <= tol);
}

/* ---------- the window ---------- */
async function importCsvDialog(file) {
  let data;
  try { data = readPixelCsv(fileText(await file.arrayBuffer())); } catch (err) { toast(`${file.name}: not a pixel list nouPix can read (${err.message}).`, 'err'); return; }
  const { runs, split } = csvRuns(data), R = data.rows, px = R.reduce((a, r) => a + r.n, 0), at = R.filter(r => r.u != null && r.proto !== 'kinet');
  // a file in pixels counts Y from the top, as MADRIX does; one in metres, or a 3D stage of ELM's, from the ground
  const opt = { up: data.up, ip: '', orders: {} };
  const D = uiDocNow(), close = () => bg.remove(), pic = h('canvas', { class: 'm3pic', 'aria-label': 'The pixels' });
  const draw = () => drawCsvPic(pic, runs, opt.up, data.away);
  const kinds = [...new Set(R.filter(r => !r.order).map(r => r.per))].filter(p => p > 1).sort(), unis = new Set(at.map(r => `${r.ip}|${r.u}`)), noIp = at.some(r => !parseIP(r.ip));
  const plural = (n, w) => `${fmtN(n)} ${w}${n === 1 ? '' : 's'}`;
  const ipIn = h('input', { type: 'text', placeholder: '192.168.1.50', id: 'csvIp', 'aria-label': 'Controller IP' });
  ipIn.addEventListener('input', () => { opt.ip = ipIn.value.trim(); });
  const several = R.filter(r => r.n > 1).length;
  const bg = h('div', { class: 'modal-bg', onclick: e => { if (e.target === bg) close(); } },
    h('div', { class: 'modal m3imp', role: 'dialog', 'aria-label': 'Import pixels' },
      h('header', null, 'Import pixels'),
      h('div', { class: 'mb' },
        h('p', null, `${file.name}${data.by ? `, from ${data.by}` : ''}: ${plural(px, 'pixel')} in ${plural(runs.length, 'fixture')}` + (at.length ? `, on ${plural(unis.size, 'universe')}.` : ', with no addresses: patch them after.')),
        pic,
        row('Up', seg([['down', '−Y'], ['y', 'Y'], ['z', 'Z']], opt.up, v => { opt.up = v; draw(); })),
        kinds.map(p => row(kinds.length > 1 ? `Color order, ${p} ch` : 'Color order', selectEl(ORDERS.filter(o => o.length === p).map(o => [o, orderLabel(o)]), csvOrder(p), v => { opt.orders[p] = v; }, { aria: `Color order of ${p} channels` }))),
        noIp ? row('Controller IP', ipIn) : null,
        data.notes.map(t => h('p', { class: 'note' }, t)),
        several ? h('p', { class: 'note' }, `${plural(several, 'row')} hold several pixels: the file says only where their middle is, so check which way they lie.`) : null,
        data.skipped ? h('p', { class: 'note' }, `${plural(data.skipped, 'row')} without a position left out.`) : null),
      h('footer', null,
        h('button', { class: 'btn', type: 'button', onclick: close }, 'Cancel'),
        h('button', { class: 'btn primary', type: 'button', id: 'csvOk', onclick: () => { close(); importPixels(file.name, data, runs, split, opt); } }, 'Import'))));
  D.body.append(bg);
  bg.addEventListener('keydown', e => { if (e.key === 'Escape') close(); else if (e.key === 'Enter' && e.target === ipIn) $('#csvOk', bg).click(); });
  draw();
  bg.querySelector('.btn.primary').focus();
}
const csvOrder = per => ['W', 'WC', 'RGB', 'RGBW'][per - 1];
// Where a row is in space: X right, Y up, Z to the front; MADRIX counts Y down from the top and Z away from the front, ELM
// Y up and Z away from it (away)
const csvUp = (p, up, away) => (up === 'down' ? [p[0], -p[1], -p[2]] : up === 'z' ? [p[0], p[2], -p[1]] : away ? [p[0], p[1], -p[2]] : p);
// Each fixture's pixels as small squares, in a colour of its own; what has no depth from the front, else at an angle
function drawCsvPic(cv2, runs, up, away) {
  stageLook();
  const s = sharp(cv2);
  if (!s) return;
  s.c.fillStyle = SC.canvas; s.c.fillRect(0, 0, s.w, s.h);
  const L = runs.map(run => run.flatMap(r => csvUp(r.p, up, away))), z = L[0][2], flat = L.every(P => { for (let i = 2; i < P.length; i += 3) if (Math.abs(P[i] - z) > 1e-6) return false; return true; });
  const V = fitIn(L, flat ? [1, 0, 0, 0, 1, 0, 0, 0, 1] : PIC_M(), 14, 14, s.w - 28, s.h - 28), gaps = V.filter(v => v.length > 3).map(apart).filter(d => d > 0.01).sort((a, b) => a - b);
  const size = clamp((gaps[gaps.length >> 1] || 6) * 0.45, 1, 4);
  V.forEach((v, i) => squares(s.c, v, runs.length > 1 ? OUT_COLORS[i % OUT_COLORS.length] : SC.canvasSel, size));
}

/* ---------- the fixtures and their patch ---------- */
function importPixels(file, data, runs, split, opt) {
  const W = project.settings.compW, H = project.settings.compH, up = p => csvUp(p, opt.up, data.away);
  const { lo, hi } = boxOf3(runs.flatMap(run => run.map(r => up(r.p)))), mid = lo.map((v, q) => (v + hi[q]) / 2), deep = hi[2] - lo[2] > 1e-6 * Math.max(1, hi[0] - lo[0]);
  const w = hi[0] - lo[0], hh = hi[1] - lo[1], k = w > 0 || hh > 0 ? Math.min(W * 0.8 / Math.max(1e-9, w), H * 0.8 / Math.max(1e-9, hh)) : 1;
  const place = p => up(p).map((v, q) => r3((v - mid[q]) * k)), flat = p => [r3(W / 2 + p[0]), r3(H / 2 - p[1])];
  if (geomDirty) rebuildGeometry();
  const by = deep ? besideRig({ lo: lo.map((v, q) => (v - mid[q]) * k), hi: hi.map((v, q) => (v - mid[q]) * k) }) : [0, 0, 0], there = p => p.map((v, q) => r3(v + by[q]));   // (next to a rig there already)
  const names = new Set(project.fixtures.map(f => f.name)), groups = new Map(), ctrls = new Map(), made = [], homes = new Set(data.rows.filter(r => r.u != null && r.proto !== 'kinet').map(r => `${r.ip}|${r.proto}`));
  const last = new Map();   // each name's last number
  const nameFor = run => {
    const a = run[0], own = a.name && (a.strip || a.sub || (a.order && !data.by)), base = (own ? a.name : a.name.replace(/[\s_#-]*\d+$/, '')).slice(0, 60) || (a.product || a.group).slice(0, 60) || 'Pixels';
    let n = last.get(base) || (own ? 1 : 0), s = own ? base : `${base} ${++n}`;
    while (names.has(s)) s = `${base} ${++n}`;
    last.set(base, n); names.add(s); return s;
  };
  // rows of several pixels: how far apart those are. A pixel each in a file in pixels, else as their neighbours leave room
  const side = r => (r.grid ? r.grid[0] : r.n), wide = data.rows.filter(r => r.n > 1).slice(0, 400);
  const gap = !data.units || wide.length < 2 ? 1 : median(wide.map(a => Math.min(...wide.filter(b => b !== a).map(b => dist3(a.p, b.p) || Infinity)) / side(a))) || 1;
  runs.forEach(run => {
    const a = run[0], P = run.map(r => place(r.p)), order = a.order || opt.orders[a.per] || csvOrder(a.per), common = { name: nameFor(run), order, bits: a.bits };
    let f;
    if (a.n > 1) {
      const [cx, cy] = flat(P[0]), g = gap * k, turn = opt.up === 'down' ? a.rot : -a.rot;
      if (a.grid) f = newFixture('matrix', { ...common, cx, cy, w: r3(a.grid[0] * g), h: r3(a.grid[1] * g), cols: a.grid[0], rows: a.grid[1], rot: r3(wrap180(turn)), snake: false });
      else { const L = (a.n - 1) / 2 * g, dx = L * Math.cos(rad(turn)), dy = L * Math.sin(rad(turn)); f = newFixture('line', { ...common, x1: r3(cx - dx), y1: r3(cy - dy), x2: r3(cx + dx), y2: r3(cy + dy), pixels: a.n }); }
      if (deep) { make3(f); move3(f, there([0, 0, P[0][2]])); }
    } else if (run.length === 1) {
      const [cx, cy] = flat(P[0]);
      f = newFixture('dot', { ...common, cx, cy, size: 8 });
      if (deep) { const [x, y, z] = there(P[0]); f.t3 = { x, y, z, rx: 0, ry: 0, rz: 0 }; }
    } else if (evenLine(P)) {
      const A = P[0], B = P[P.length - 1], [x1, y1] = flat(A), [x2, y2] = flat(B);
      f = newFixture('line', { ...common, x1, y1, x2, y2, pixels: P.length, ...(deep ? { a3: there(A), b3: there(B) } : {}) });
    } else f = newFixture('path', { ...common, pts: P.flatMap(flat), pixels: P.length, each: true, ...(deep ? { p3: P.flatMap(there) } : {}) });
    const g = a.group || (runs.length > 1 ? csvBase(file) : '');
    if (g) { if (!groups.has(g)) groups.set(g, { id: uid(), name: g, tag: '', open: false }); f.group = groups.get(g).id; }
    made.push(f);
    if (a.u == null || a.proto === 'kinet') return;
    // its controller: one that places fixtures by address, so every pixel goes where the file says
    const home = `${a.ip}|${a.proto}`, ip = parseIP(a.ip) ? a.ip : opt.ip, more = homes.size > 1 ? ` · ${a.ip || (a.proto === 'sacn' ? 'sACN' : 'Art-Net')}` : '';
    let c = ctrls.get(home);
    if (!c) {
      c = ip && project.controllers.find(x => x.mode === 'manual' && x.ip.trim() === ip && (x.protocol || 'artnet') === a.proto);
      if (!c) {
        c = newController({ name: csvBase(file) + more, ip, protocol: a.proto, mode: 'manual', outputs: 1, startUniverse: 0, startCh: 1 });
        c.chains = [[]];
        if (data.from1 && a.proto === 'artnet') c.from1 = true;   // universes shown as the file counts them
        project.controllers.push(c);
      }
      if (split.has(home)) c.split = true;
      ctrls.set(home, c);
    }
    f.addr = { u: a.u, ch: a.ch + 1 };
    c.chains[0].push(f.id);
  });
  project.fixtures = project.fixtures.concat(made); project.groups.push(...groups.values());
  for (const c of ctrls.values()) ensureChains(c);
  normalizeGroups();
  ui.sel = new Set(made.map(f => f.id));
  if (ctrls.size) ui.selCtrl = [...ctrls.values()][0].id;
  markGeom(); markPatch(); rebuildGeometry(); commit(); onSelection();
  if (deep) { set3dView(true); fit3d(); } else { set3dView(false); fitView(); }
  const px = made.reduce((s, f) => s + pixelCount(f), 0), blind = [...ctrls.values()].some(c => !parseIP(c.ip));
  toast(`${file}: ${fmtN(px)} pixels in ${made.length} fixture${made.length === 1 ? '' : 's'}` + (ctrls.size ? ', patched as in the file.' : '. Patch them with right-click → Patch to.') + (blind ? ' Type the controller’s IP in the Patch tab.' : ''));
}

/* ---------- writing ---------- */
// Every pixel, a row each: its place counted in pixels from the top left at the front (the closest
// two pixels one apart), its universe from 1
function pixelCsv() {
  ensurePatch();
  const list = project.fixtures.map(f => ({ f, P: f._p3 || fx3(f, f._pts) }));
  const at = (P, i) => [P[3 * i], -P[3 * i + 1], -P[3 * i + 2]], lo = [Infinity, Infinity, Infinity];
  let unit = Infinity;
  for (const { f, P } of list) {
    const d = [];
    for (let i = 0; i < f._n; i++) { const p = at(P, i); for (let q = 0; q < 3; q++) lo[q] = Math.min(lo[q], p[q]); if (i && d.length < 500) d.push(dist3(p, at(P, i - 1))); }
    const m = median(d); if (m > 1e-6) unit = Math.min(unit, m);
  }
  if (!isFinite(unit)) unit = 1;
  const q = v => (/[",\n;]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : v);
  // the resolution and the protocol only when some fixture isn't 8-bit, or on Art-Net
  const deep = project.fixtures.some(f => fxBits(f) === 16), sacn = project.controllers.some(isSacn);
  const rows = [['Name', 'Group', 'Color Order', 'Universe', 'Channel', 'Position X', 'Position Y', 'Position Z', 'IP', deep && 'Bits', sacn && 'Protocol'].filter(Boolean)];
  for (const { f, P } of list) {
    const p = f._patch, g = f.group != null && project.groups.find(x => x.id === f.group);
    for (let i = 0; i < f._n; i++) {
      const lin = p && f._out ? f._out.lin[i] : -1, a = lin >= 0 && !isDdp(p.ctrl) ? addrOf(p, lin) : null;
      rows.push([f.name, g ? groupName(g).replace(/,/g, ' ') : '', f.order, a ? a.u + 1 : '', a ? a.ch : '', ...at(P, i).map((v, j) => +((v - lo[j]) / unit).toFixed(3)), p ? p.ctrl.ip : '',
        ...(deep ? [fxBits(f)] : []), ...(sacn ? [p ? protoName(p.ctrl) : ''] : [])]);
    }
  }
  return rows.map(r => r.map(q).join(',')).join('\r\n') + '\r\n';
}
function exportPixels() {
  if (!project.fixtures.length) { toast('No fixtures to export.', 'warn'); return; }
  download((project.name || 'noupix').replace(/\s+/g, '-') + '-pixels.csv', pixelCsv(), 'text/csv');
  toast('Pixels exported: a row each, with its place, color order, universe and channel.');
}

// The same for ELM, as its manual has it. A rig in space: the list a 3D stage is made from, each fixture a strip with its
// pixels in order, Y up and Z away from the front. A flat one: the LEDs of a 2D stage, where they are on the canvas (that
// list has no bits, so 16-bit fixtures go in the other). Universes as ELM shows them, Art-Net's from 0, sACN's from 1. ELM
// takes no file with a fault in it, so what it can't take stays out, counted by why (out): not patched, on DDP, over the
// end of a universe, on channels another pixel has (ELM sends a universe to one place, however many controllers have it)
const ELM_WHITES = { W: 'WhiteSingle', WC: 'WhiteDual', CW: 'WhiteDual' };   // (the other color orders have the same names there)
function elmCsv() {
  ensurePatch();
  const list = project.fixtures.map(f => ({ f, P: f._p3 || fx3(f, f._pts) })), lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
  for (const { P } of list) for (let i = 0; i < P.length; i++) { const q = i % 3; if (P[i] < lo[q]) lo[q] = P[i]; if (P[i] > hi[q]) hi[q] = P[i]; }
  const solid = hi[2] - lo[2] > 1e-3 * Math.max(hi[0] - lo[0], hi[1] - lo[1]) || project.fixtures.some(f => fxBits(f) === 16);
  // on the canvas from its top left, or from the first pixel to the left and above it
  const W = project.settings.compW / 2 + Math.max(0, -lo[0] - project.settings.compW / 2), H = project.settings.compH / 2 + Math.max(0, hi[1] - project.settings.compH / 2);
  const rows = [solid ? 'x,y,z,protocol,universe,address,type,bits,strip,order,name' : 'X,Y,Protocol,Type,Universe,Address,Group1,Group2'];
  const out = { none: 0, ddp: 0, over: 0, same: 0, on: { over: new Set(), same: new Set() } }, taken = new Set(), clean = s => s.replace(/[\s,;"]+/g, ' ').trim();
  let n = 0, strip = 0, cold = false;
  for (const { f, P } of list) {
    const p = f._patch, c = p && p.ctrl, w = BPP(f), g = f.group != null && project.groups.find(x => x.id === f.group), of = g ? clean(groupName(g)) : '', name = clean(f.name), sacn = isSacn(c) ? 1 : 0;
    let order = 0;
    for (let i = 0; i < f._n; i++) {
      const lin = p && f._out ? f._out.lin[i] : -1, a = lin >= 0 ? addrOf(p, lin) : null;
      if (!a) { out.none++; continue; }
      if (isDdp(c)) { out.ddp++; continue; }
      if (a.ch + w > 513) { out.over++; out.on.over.add(c.name); continue; }
      const at = Array.from({ length: w }, (_, k) => ((sacn * 65536 + a.u) * 512) + a.ch - 1 + k);
      if (at.some(k => taken.has(k))) { out.same++; out.on.same.add(c.name); continue; }
      for (const k of at) taken.add(k);
      if (!order++) strip++;
      n++; cold = cold || f.order === 'CW';
      const x = P[3 * i], y = P[3 * i + 1], type = ELM_WHITES[f.order] || f.order, patch = [sacn ? 'sACN' : 'ArtNet', a.u + sacn, a.ch];
      rows.push((solid ? [r3(x - lo[0]), r3(y - lo[1]), r3(hi[2] - P[3 * i + 2]), ...patch, type, fxBits(f), strip, order, of ? `${of} / ${name}` : name]
        : [r3(x + W), r3(H - y), patch[0], type, patch[1], patch[2], of || name, of ? name : '']).join(','));
    }
  }
  return { text: rows.join('\r\n') + '\r\n', solid, n, out, cold };
}
function exportElm() {
  if (!project.fixtures.length) { toast('No fixtures to export.', 'warn'); return; }
  const { text, solid, n, out, cold } = elmCsv(), file = (project.name || 'noupix').replace(/\s+/g, '-') + '-ELM.csv', px = k => `${fmtN(k)} pixel${k === 1 ? '' : 's'}`, on = s => [...s].join(', ');
  const where = 'In ELM: ' + (solid ? '3D stages → Import…' : 'Settings → Project → Import → CSV → LEDs.') + (cold ? ' Where the cold white comes first, type its temperature as White 1.' : '');
  const why = [
    out.none && `Not patched: ${px(out.none)}. ELM needs the universe and channel of each.`,
    out.ddp && `On DDP: ${px(out.ddp)}. ELM sends Art-Net and sACN.`,
    out.over && `Over the end of a universe: ${px(out.over)}, on ${on(out.on.over)}. Tick Skip ch 511–512 there.`,
    out.same && `On channels other pixels have: ${px(out.same)}, on ${on(out.on.same)}. ELM takes each channel of a universe once: give them universes of their own.`,
  ].filter(Boolean);
  if (!n) { noteBox('Nothing to export for ELM yet', ...why); return; }
  download(file, text, 'text/csv');
  if (!why.length) { toast(`${px(n)} exported for ELM. ${where}`, '', 9000); return; }
  noteBox('Exported for ELM, some left out', `${file} has ${fmtN(n)} of the ${px(n + out.none + out.ddp + out.over + out.same)}. ${where}`, ...why);
}
