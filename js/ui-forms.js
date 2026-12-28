// nouPix · js/ui-forms.js
// Form building blocks for the panels: rows, number and slider inputs, selects, segmented buttons, lists that
// reorder by dragging, and the animation of rows that move.

/* ---------- form helpers ---------- */
// A drag followed to its end, over an element that holds the pointer or its window: move(e) as it goes, up(e) once
function followPointer(el, move, up) {
  const on = [['pointermove', move], ['pointerup', end], ['pointercancel', end]];
  function end(e) { for (const [t, f] of on) el.removeEventListener(t, f); up(e); }
  for (const [t, f] of on) el.addEventListener(t, f);
}
// Enter on something that is no button plays it as a click does
const onEnter = (el, fn) => el.addEventListener('keydown', e => { if (e.key === 'Enter' && e.target === el) { e.preventDefault(); fn(e); } });
// What keeps the right panel's fields in step with the project (binders), and the bottom panel's (dockBinders): a list each, new
// each time the panel is drawn. ownBinders draws something with a list of its own: [what fn gives, that list]
let binders = [], dockBinders = [];
function syncInspector() { for (const b of binders) b(); for (const b of dockBinders) b(); }
function ownBinders(fn) { const keep = binders; binders = []; try { return [fn(), binders]; } finally { binders = keep; } }
const row = (label, ...ctl) => h('div', { class: 'row' }, typeof label === 'string' ? h('span', { class: 'lbl' }, label) : label, ctl.length > 1 ? h('div', { class: 'pair' }, ctl) : ctl[0]);
const sec = (title, ...kids) => h('div', { class: 'sec' }, title ? h('h3', null, title) : null, kids);
// A number to type (o.fmt: how it is written, where there is little room)
function numInput(obj, key, o = {}) {
  const say = o.fmt || fmtV, inp = h('input', { type: 'number', step: o.step ?? 1, value: say(obj[key]), id: o.id, 'aria-label': o.aria || o.prefix || key });
  const set = v => { if (!isFinite(v)) return; if (o.int) v = Math.round(v); obj[key] = clamp(v, o.min ?? -MAX_FAR, o.max ?? MAX_FAR); if (o.onInput) o.onInput(obj[key]); };
  inp.addEventListener('input', () => set(parseFloat(inp.value)));
  inp.addEventListener('change', () => { inp.value = say(obj[key]); if (o.onCommit) o.onCommit(); });
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') inp.blur(); });
  let before = null;
  shiftWheel(inp, n => { if (before === null) before = obj[key]; set(notchFrom(obj[key], n, o.step ?? 1)); inp.value = say(obj[key]); syncInspector(); },
    () => { const was = before; before = null; if (was !== null && obj[key] !== was && o.onCommit) o.onCommit(); });
  binders.push(() => { if (document.activeElement !== inp) inp.value = say(obj[key]); });
  return o.prefix ? h('div', { class: 'inp' }, h('b', null, o.prefix), inp) : inp;
}
// Shift + scroll over a slider or a number changes it a notch at a time; without Shift the panel scrolls as usual.
// A click of a mouse wheel is a notch (120 in wheelDelta). Anything finer (a trackpad, a Mac's mouse) adds up, a
// notch every WHEEL_PX, and the first move after a pause is always a notch. nudge(n) moves n notches (up is
// more); done() runs once the scrolling stops, to make it one step of undo.
const WHEEL_PX = 40;
function shiftWheel(el, nudge, done) {
  let acc = 0, last = 0, timer = 0;
  el.addEventListener('wheel', e => {
    if (!e.shiftKey || el.disabled) return;
    e.preventDefault();
    const now = performance.now(), fresh = now - last > 150;
    last = now;
    let n;
    const wd = e.wheelDeltaY || e.wheelDeltaX;   // with Shift, some systems scroll sideways
    if (wd && wd % 120 === 0) n = wd / 120;
    else {
      if (fresh) acc = 0;
      acc -= (e.deltaY || e.deltaX) * (e.deltaMode === 1 ? WHEEL_PX / 3 : e.deltaMode === 2 ? WHEEL_PX * 3 : 1);
      n = Math.trunc(acc / WHEEL_PX);
      if (!n && fresh && acc) { n = Math.sign(acc); acc = 0; } else acc -= n * WHEEL_PX;
    }
    if (!n) return;
    nudge(clamp(n, -10, 10));
    clearTimeout(timer);
    timer = setTimeout(done, 400);
  }, { passive: false });
}
// A round step for a range: about a hundredth of it, as 1, 2 or 5 times a power of ten
function niceStep(x) {
  if (!(x > 0)) return 1;
  const p = Math.pow(10, Math.floor(Math.log10(x))), m = x / p;
  return (m < 1.5 ? 1 : m < 3.5 ? 2 : m < 7.5 ? 5 : 10) * p;
}
// n notches on from v, landing on whole notches (0.37 up by 0.05 is 0.4, then 0.45)
function notchFrom(v, n, notch) {
  const q = v / notch;
  return Math.round((n > 0 ? Math.floor(q + 1e-6) + n : Math.ceil(q - 1e-6) + n) * notch * 1e6) / 1e6;
}
function scrub(text, obj, key, o = {}) {
  const lab = h('label', { class: 'scrub', title: 'Drag sideways to adjust (Shift = ×10)' }, text);
  lab.addEventListener('pointerdown', e => {
    e.preventDefault(); lab.setPointerCapture(e.pointerId);
    const x0 = e.clientX, v0 = obj[key]; let moved = false;
    const mv = ev => {
      moved = true;
      let v = v0 + (ev.clientX - x0) * (o.step ?? 1) * (ev.shiftKey ? 10 : 1);
      if (o.int) v = Math.round(v);
      obj[key] = clamp(v, o.min ?? -MAX_FAR, o.max ?? MAX_FAR);
      if (o.onInput) o.onInput(obj[key]);
      syncInspector();
    };
    followPointer(lab, mv, () => { if (moved && o.onCommit) o.onCommit(); });
  });
  return lab;
}
const numRow = (text, obj, key, o = {}) => row(scrub(text, obj, key, o), numInput(obj, key, Object.assign({ aria: text }, o)));
function textInput(obj, key, o = {}) {
  const inp = h('input', { type: 'text', value: obj[key] ?? '', id: o.id, placeholder: o.placeholder || '', spellcheck: 'false', 'aria-label': o.aria || key });
  inp.addEventListener('input', () => { obj[key] = inp.value; if (o.onInput) o.onInput(inp.value, inp); });
  inp.addEventListener('change', () => { if (o.onCommit) o.onCommit(inp.value, inp); });
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') inp.blur(); });
  return inp;
}
function selectEl(options, value, onChange, o = {}) {
  const s = h('select', { id: o.id, 'aria-label': o.aria || '' }, options.map(([v, l]) => h('option', { value: String(v) }, l)));
  s.value = String(value);
  s.addEventListener('change', () => onChange(s.value));
  return s;
}
// A window over the page the user works in: its title, what it holds and its buttons. Every one is made here, so they all
// close the same way: a button, Esc, or a click outside (one that began outside too: text picked past its edge doesn't).
// kids: what goes in its body, or the body itself (a .mb, drawn again later). buttons: [text, does, how]; does runs once
// the window has closed (none: it only closes); how: 'main' (the red one), 'danger', or an object with either, stay (it
// doesn't close) and the button's own attributes. o: cls, label (its name for screen readers, else the title), alert;
// enter: Enter presses the main button wherever the keys are; focus: a field to start in, its text picked (false: the keys
// stay where they were, for a window that opens by itself); onClose(out): it closed, out by Esc or a click outside; doc
function openBox(title, kids, buttons, o = {}) {
  const D = o.doc || uiDocNow(), body = isEl(kids) && kids.classList.contains('mb') ? kids : h('div', { class: 'mb' }, kids);
  let main = null, pressed = null;
  const close = out => { D.removeEventListener('keydown', key, true); if (!bg.isConnected) return; bg.remove(); if (o.onClose) o.onClose(out === true); };
  const key = e => {
    if (!bg.isConnected) { close(); return; }
    if ((e.key !== 'Escape' && !(e.key === 'Enter' && o.enter && main)) || $$('.modal-bg', D).pop() !== bg || listOpen(e.target)) return;   // (only the one on top)
    if (e.key === 'Enter' && e.target !== main && e.target.closest('button, textarea, a')) return;
    e.preventDefault(); e.stopPropagation();
    if (e.key === 'Escape') close(true); else main.click();
  };
  const btns = buttons.filter(Boolean).map(([text, does, how]) => {
    const { main: red, danger, stay, ...attrs } = typeof how === 'string' ? { [how]: true } : how || {};
    const b = h('button', Object.assign({ class: 'btn' + (red ? ' primary' + (danger ? ' danger' : '') : danger ? ' danger-t' : ''), type: 'button', onclick: () => { if (!stay) close(); if (does) does(b); } }, attrs), text);
    if (red) main = b;
    return b;
  });
  const bg = h('div', { class: 'modal-bg', onpointerdown: e => { pressed = e.target; }, onclick: e => { if (e.target === bg && (!pressed || pressed === bg)) close(true); pressed = null; } },
    h('div', { class: 'modal' + (o.cls ? ' ' + o.cls : ''), role: o.alert ? 'alertdialog' : 'dialog', 'aria-modal': 'true', 'aria-label': o.label || title }, h('header', null, title), body, h('footer', null, btns)));
  D.body.append(bg);
  D.addEventListener('keydown', key, true);
  const f = o.focus === false ? null : o.focus || main || btns.filter(b => !b.matches('.danger-t')).pop();   // (never what removes something)
  if (f) { f.focus(); if (f.select) f.select(); }
  return { el: bg, body, close, main };
}
// A drop-down list showing its choices: Esc closes that first
const listOpen = el => { try { return el.matches('select:open'); } catch (e) { return false; } };
// A window asking to confirm something that can't be taken back by itself (Ctrl Z still can)
const confirmBox = (title, text, okLabel, onOk) => openBox(title, h('p', null, text), [['Cancel'], [okLabel, onOk, { main: true, danger: true }]], { alert: true, enter: true });
// A window telling something worth knowing, its paragraphs in turn
const noteBox = (title, ...paras) => openBox(title, paras.map(t => h('p', null, t)), [['OK', null, 'main']], { cls: 'tell', enter: true });
// A short explanation of a row, shown on pointing at its label, instead of text in the panel
function tipRow(el, text) {
  const lab = el.classList.contains('checkrow') ? el : el.firstElementChild;
  lab.dataset.tip = `${lab.textContent.trim()}|${text}`;
  return el;
}
function checkRow(text, obj, key, onChange) {
  const id = 'c_' + uid();
  const c = h('input', { type: 'checkbox', id, checked: !!obj[key] });
  c.addEventListener('change', () => { obj[key] = c.checked; onChange && onChange(c.checked); });
  binders.push(() => { c.checked = !!obj[key]; });
  return h('label', { class: 'checkrow', for: id }, c, text);
}
// A slider and its value. Double-click the value (or Enter on it, or start typing a number on it) to type one; the
// arrow keys on it, and Shift + scroll over the slider, move it a notch at a time (o.notch, or about a hundredth of
// the range). A value shown as a percentage is typed as one. o.wrap: the value goes round (angles), so 370 is 10 and
// a notch past the top starts again at the bottom. o.int: whole numbers only.
// A small explanation under anything marked data-tip ("Title|What it does"), after a short pause over it
function initTips(doc = document) {
  let el = null, on = null, timer = 0, pressed = null;
  const hide = () => { clearTimeout(timer); on = null; if (el) el.hidden = true; };
  doc.addEventListener('pointerover', e => {
    const t = e.target.closest && !e.target.closest('option') ? e.target.closest('[data-tip]') : null;   // (not over a list's own choices)
    const still = pressed && Math.hypot(e.clientX - pressed[0], e.clientY - pressed[1]) < 3;
    if (!still) pressed = null;
    if (t === on) return;
    hide();
    if (!t) return;
    on = t;
    if (still) return;   // (just clicked, and drawn again under the mouse)
    timer = setTimeout(() => {
      if (!t.dataset.tip || !t.isConnected) return;   // (its explanation gone meanwhile: a macro back to neutral)
      if (!el) { el = h('div', { class: 'tip', role: 'tooltip' }); doc.body.append(el); }
      const [head, text] = t.dataset.tip.split('|');
      el.replaceChildren(h('b', {}, head), text ? h('span', {}, text) : '');
      el.hidden = false;
      const r = (t.ownerSVGElement || t).getBoundingClientRect(), w = el.offsetWidth, vw = doc.documentElement.clientWidth;   // (a part of a drawing: clear of all of it)
      el.style.left = clamp(r.left + r.width / 2 - w / 2, 6, vw - w - 6) + 'px';
      el.style.top = (r.bottom + 6 + el.offsetHeight > doc.documentElement.clientHeight ? r.top - 6 - el.offsetHeight : r.bottom + 6) + 'px';   // (over it when there is no room under it)
    }, 350);
  });
  doc.addEventListener('pointerout', e => { if (!e.relatedTarget) hide(); });
  doc.addEventListener('pointerdown', e => { hide(); pressed = [e.clientX, e.clientY]; }, true);
  doc.addEventListener('keydown', hide, true);
}
function sliderRow(text, obj, key, o = {}) {
  const fmt = o.fmt || (v => fmtV(v));
  const min = o.min ?? 0, max = o.max ?? 1, step = o.step ?? 0.01, k = o.fmt === pct ? 100 : 1;
  const notch = o.notch ?? Math.max(step, niceStep((max - min) / 100));
  const val = h('span', { class: 'mono sval', tabindex: 0, title: 'Double-click to type a value. Shift + scroll to change it.', 'aria-label': text + ': type a value' }, fmt(obj[key]));
  const r = h('input', { type: 'range', min, max, step, value: obj[key], 'aria-label': text });
  const show = () => { r.value = obj[key]; val.textContent = fmt(obj[key]); };
  // a typed or stepped value: kept in the range (or taken round it), whole on whole-number sliders, applied live
  const put = v => {
    if (!isFinite(v)) return;
    if (o.wrap && (v < min || v > max)) { const span = max - min; v = min + (((v - min) % span) + span) % span; }
    v = clamp(Math.round(v * 1e6) / 1e6, min, max);
    if (o.int) v = Math.round(v);
    obj[key] = v; show();
    if (o.onInput) o.onInput(v);
  };
  r.addEventListener('input', () => { obj[key] = parseFloat(r.value); val.textContent = fmt(obj[key]); if (o.onInput) o.onInput(obj[key]); });
  r.addEventListener('change', () => { if (o.onCommit) o.onCommit(); });
  // notches from the wheel or the arrow keys: one step of undo once they stop
  let before = null, timer = 0;
  const settle = () => { clearTimeout(timer); const was = before; before = null; if (was !== null && obj[key] !== was && o.onCommit) o.onCommit(); };
  const nudge = n => {
    if (r.disabled) return;
    if (before === null) before = obj[key];
    put(notchFrom(obj[key], n, notch));
    clearTimeout(timer); timer = setTimeout(settle, 400);
  };
  // typing a value; first: what the box starts with (a key typed on the value), else the value itself
  const edit = first => {
    if (r.disabled || !val.isConnected) return;
    settle();
    const was = obj[key], start = String(Math.round(was * k * 1e4) / 1e4);
    const inp = h('input', { type: 'text', class: 'mono sedit', inputmode: 'decimal', spellcheck: 'false', 'aria-label': text, value: first ?? start });
    let over = false;
    const finish = ok => {
      if (over) return;
      over = true;
      if (ok && inp.value.trim() !== start) put(parseFloat(inp.value.replace(',', '.')) / k);
      if (inp.isConnected) inp.replaceWith(val);
      show();
      if (obj[key] !== was && o.onCommit) o.onCommit();
    };
    inp.addEventListener('keydown', e => {
      if (e.key === 'Enter' || e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); finish(e.key === 'Enter'); val.focus(); }
    });
    inp.addEventListener('blur', () => finish(true));
    val.replaceWith(inp);
    inp.focus();
    if (first == null) inp.select();
  };
  val.addEventListener('dblclick', () => edit());
  // keys on the value are for it: they don't reach the stage (digits would play scenes, arrows move fixtures)
  val.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const dir = { ArrowUp: 1, ArrowRight: 1, ArrowDown: -1, ArrowLeft: -1 }[e.key];
    if (e.key === 'Enter' || e.key === 'F2') edit();
    else if (/^[0-9.,-]$/.test(e.key)) edit(e.key);
    else if (dir) nudge(dir * (e.shiftKey ? 10 : 1));
    else return;
    e.preventDefault(); e.stopPropagation();
  });
  // o.midi: what a MIDI control drives through this slider (it gets the fader's line and tag, see ui-midi.js);
  // o.label: an element in place of the text, before the slider
  const wrap = h('div', { class: 'slider' }, o.midi ? midiSlot(r, o.midi) : r, val);
  shiftWheel(wrap, nudge, settle);
  binders.push(() => { if (document.activeElement !== r) show(); });
  return row(o.label || text, wrap);
}
// A row that scrolls sideways (scenes, a playlist's steps): no scroll bar, its edges fade where there is more, and
// ‹ › buttons there scroll it a few tiles at a time. keep: a name, so the row stays where it was when it is drawn
// anew (keepScroll).
function hscroller(el, keep) {
  el.classList.add('hsx');
  if (keep) el.dataset.keep = keep;
  const go = d => el.scrollBy({ left: d * Math.max(120, el.clientWidth * 0.75), behavior: 'smooth' });
  const left = h('button', { class: 'harrow l', type: 'button', tabindex: -1, title: 'Scroll left', 'aria-label': 'Scroll left', html: ICONS.chev, onclick: e => { e.stopPropagation(); go(-1); } });
  const right = h('button', { class: 'harrow r', type: 'button', tabindex: -1, title: 'Scroll right', 'aria-label': 'Scroll right', html: ICONS.chev, onclick: e => { e.stopPropagation(); go(1); } });
  const box = h('div', { class: 'hscroll' }, el, left, right);
  // (what there is more of, measured, then shown: several rows brought up to date together are laid out once, keepScroll)
  const see = () => { const at = el.scrollLeft, max = el.scrollWidth - el.clientWidth; return () => { box.classList.toggle('canl', at > 2); box.classList.toggle('canr', at < max - 2); }; };
  const show = () => see()();
  el._hsee = see; el._hshow = show;
  el.addEventListener('scroll', show, { passive: true });
  if (window.ResizeObserver) new ResizeObserver(show).observe(el);
  requestAnimationFrame(show);
  return box;
}
// One of those windows to the front. focus() does in a browser, though not from minimised; the app also restores it
// when its address changes to #raise… (desktop/main.js), a move inside the page that leaves what is drawn there alone
function raiseWindow(w) {
  try { w.focus(); w.location.hash = 'raise' + Date.now(); } catch (e) { /* closing */ }
}
// A window this page draws into (the MIDI window, the Scenes window): the same fonts and styles, its title and class;
// messages, menus and dialogs asked for there show there (watchDoc)
function dressWindow(w, title, cls) {
  const d = w.document;
  d.head.replaceChildren(...$$('head link[rel=stylesheet], head link[rel=icon]').map(l => { const c = d.createElement('link'); c.rel = l.rel; c.href = l.href; return c; }));
  d.documentElement.dataset.theme = document.documentElement.dataset.theme || 'dark';   // its look follows this page's
  d.addEventListener('input', rangeInput, true);
  d.title = title;
  d.body.className = cls;
  d.body.replaceChildren();
  watchDoc(d);
  return d;
}
// Undo, redo and save in such a window, as in this page: a field typed in keeps its own undo, and a window over it its keys
function windowKeys(w) {
  w.addEventListener('keydown', e => {
    const k = e.key.toLowerCase();
    if (!(e.ctrlKey || e.metaKey) || (k !== 's' && (typingIn(e.target) || $('.modal-bg', w.document)))) return;
    if (k === 's') { e.preventDefault(); saveProjectFile(e.shiftKey); }
    else if (k === 'z') { e.preventDefault(); if (e.shiftKey) redo(); else undo(); }
    else if (k === 'y') { e.preventDefault(); redo(); }
  });
}
// An element's children made these: only what comes, goes or moves is touched, the rest keeps its place and its layout. One that
// comes where another goes takes its place in one step, so what is after it doesn't move meanwhile, nor the list's scroll with it
function setKids(el, kids) {
  const stay = new Set(kids);
  let at = el.firstChild;
  const next = () => { const one = at; at = at.nextSibling; return one; };
  for (const k of kids) {
    const here = k.parentNode === el;
    while (at && !stay.has(at)) if (here) next().remove(); else { next().replaceWith(k); break; }
    if (k === at) next(); else if (here || k.parentNode !== el) el.insertBefore(k, at);
  }
  while (at) next().remove();
}
// The scrolling parts of a panel stay where they were when it is drawn anew (a scene played, a playlist moving on)
function keepScroll(root, draw) {
  const at = new Map($$('[data-keep]', root).map(el => [el.dataset.keep, [el.scrollLeft, el.scrollTop]]));
  draw();
  const els = $$('[data-keep]', root);
  for (const el of els) { const s = at.get(el.dataset.keep); if (s && s[0]) el.scrollLeft = s[0]; if (s && s[1]) el.scrollTop = s[1]; }
  for (const put of els.filter(el => el._hsee).map(el => el._hsee())) put();
}
// A button without a box (the timeline's bar, the Scenes panel, the cue lists): an icon and/or a word, grey, white when
// pointed at, white with a short red line under it when on. o: { icon, text, label (for screen readers and tests),
// title, on, cls, onclick, disabled }
function gbtn(o) {
  const b = h('button', { type: 'button', class: 'gbtn' + (o.on ? ' on' : '') + (o.cls ? ' ' + o.cls : ''), title: o.title || null, 'aria-label': o.label || null,
    'aria-pressed': o.on === undefined ? null : String(!!o.on), disabled: !!o.disabled, onclick: o.onclick || null });
  if (o.icon) b.insertAdjacentHTML('beforeend', lineIcon(o.icon));
  if (o.text) b.append(o.text);
  return b;
}
function seg(options, value, onChange) {
  const el = h('div', { class: 'seg', role: 'group' });
  for (const [v, l] of options) {
    const b = h('button', { type: 'button', class: String(v) === String(value) ? 'on' : '' }, l);
    b.addEventListener('click', () => { $$('button', el).forEach(x => x.classList.remove('on')); b.classList.add('on'); onChange(v); });
    el.append(b);
  }
  return el;
}

// The colour of a group, a zone or a scene: none (the first swatch), or one of TAGS
// (a scene's, in its dialog: onPick only marks the choice, Save keeps it)
function tagSwatches(o, label, onPick = () => { commit(); renderRight(); redrawStage(); }) {
  const pick = c => e => { o.tag = c; $$('button', e.currentTarget.parentNode).forEach(b => b.classList.toggle('on', b === e.currentTarget)); onPick(); };
  return h('div', { class: 'swatches' },
    h('button', { type: 'button', class: 'none' + (o.tag ? '' : ' on'), title: 'No colour', 'aria-label': label + ': none', onclick: pick('') }),
    TAGS.map(c => h('button', { type: 'button', class: o.tag === c ? 'on' : '', style: { background: c }, 'aria-label': label + ' ' + c, onclick: pick(c) })));
}
// The row a list shows when it is empty
function emptyRow(text) { return h('li', { class: 'empty', style: { display: 'block', height: 'auto', cursor: 'default' } }, text); }
// How a source fits its zone
const FIT_OPTIONS = [['fit', 'Fit'], ['fill', 'Fill'], ['stretch', 'Stretch']];
// Highlight, Duplicate and Delete, under the inspector of one or more fixtures
function selectionActions() {
  return h('div', { class: 'actions' },
    h('button', { class: 'btn', type: 'button', onclick: toggleIdentify }, ui.outputMode !== 'content' ? 'Stop highlight' : 'Highlight'),
    h('button', { class: 'btn', type: 'button', onclick: duplicateSel }, 'Duplicate'),
    h('button', { class: 'btn danger-t', type: 'button', onclick: deleteSel }, 'Delete'));
}

/* ---------- drag to reorder ---------- */
// Items of a list are dragged to put them in another order: the dragged item goes above or below the one it
// is dropped on, by which half of that item the pointer is over. Sliders and buttons inside an item keep
// working. The drag can start on one element (a zone's header) and be dropped on a bigger one (its row).
const dragType = kind => 'application/x-noupix-' + kind;
function reorderable(handle, target, kind, ids, onDrop) {
  const locked = () => kind === 'zone' && mappingLocked();   // the order of zones is part of the mapping
  handle.draggable = !locked();
  handle.addEventListener('pointerdown', e => { handle.draggable = !locked() && !e.target.closest('input, button, select'); });
  handle.addEventListener('dragstart', e => {
    if (e.target !== handle) return;
    e.dataTransfer.setData(dragType(kind), ids().join(','));
    e.dataTransfer.effectAllowed = 'move';
    handle.classList.add('dragging');
  });
  handle.addEventListener('dragend', () => handle.classList.remove('dragging'));
  const after = e => { const r = target.getBoundingClientRect(); return e.clientY > r.top + r.height / 2; };
  const clear = () => target.classList.remove('drop-before', 'drop-after');
  target.addEventListener('dragover', e => {
    if (!e.dataTransfer.types.includes(dragType(kind))) return;
    e.preventDefault(); e.dataTransfer.dropEffect = 'move';
    const a = after(e);
    target.classList.toggle('drop-before', !a); target.classList.toggle('drop-after', a);
  });
  target.addEventListener('dragleave', e => { if (!target.contains(e.relatedTarget)) clear(); });
  target.addEventListener('drop', e => {
    const d = e.dataTransfer.getData(dragType(kind));
    clear();
    if (!d) return;
    e.preventDefault();
    onDrop(d.split(','), after(e));
  });
}

/* ---------- rows that move ---------- */
// Rows that change place glide from where they were to where they are now, so a move is easy to follow, and the
// moved ones flash. change() rebuilds the rows; rows are matched by data-id. A panel rebuilt again while they
// glide (the patch panel is, a frame later) picks the motion up where it was: see replayFlip.
let lastFlip = null;
const FLIP_MS = 280, FLASH_MS = 900;
function flipRows(sel, change, moved = []) {
  const before = new Map($$(sel).map(el => [el.dataset.id, el.getBoundingClientRect().top]));
  change();
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const set = new Set(moved), items = new Map();
  for (const el of $$(sel)) {
    const t0 = before.get(el.dataset.id);
    if (t0 == null || el.hidden) continue;
    const dy = t0 - el.getBoundingClientRect().top, mine = set.has(el.dataset.id);
    if (Math.abs(dy) > 0.5 || mine) items.set(el.dataset.id, { dy, mine });
  }
  lastFlip = { sel, items, t0: performance.now() };
  replayFlip();
}
function replayFlip() {
  if (!lastFlip) return;
  const t = performance.now() - lastFlip.t0;
  if (t > FLASH_MS) { lastFlip = null; return; }
  for (const el of $$(lastFlip.sel)) {
    const it = lastFlip.items.get(el.dataset.id);
    if (!it || el.getAnimations().length) continue;
    if (Math.abs(it.dy) > 0.5 && t < FLIP_MS) {
      if (it.mine) { el.style.position = 'relative'; el.style.zIndex = 2; }
      el.animate([{ transform: `translateY(${it.dy}px)` }, { transform: 'none' }], { duration: FLIP_MS, delay: -t, easing: 'cubic-bezier(.2,.75,.25,1)' })
        .finished.then(() => { el.style.zIndex = ''; el.style.position = ''; }, () => {});
    }
    if (it.mine) { const a = getComputedStyle(el).getPropertyValue('--accent').trim(); el.animate([{ boxShadow: `0 0 0 1px ${a}` }, { boxShadow: '0 0 0 1px transparent' }], { duration: FLASH_MS, delay: -t, easing: 'ease-out' }); }
  }
}

/* ---------- sliders: the track filled up to the value ---------- */
// css/app.css fills a slider's track up to --p. Code that moves a slider (MIDI, a fade, a device, undo) sets its
// value, so the value setter keeps --p; the user moves it with input events, caught here and in every window this
// page draws into (dressWindow). A slider built by h() gets min and max after its value: a microtask settles it.
function rangeFill(el) {
  const min = el.min === '' ? 0 : +el.min, max = el.max === '' ? 100 : +el.max;
  el.style.setProperty('--p', (max > min ? clamp((+el.value - min) / (max - min), 0, 1) * 100 : 0) + '%');
}
const rangeInput = e => { if (isEl(e.target) && e.target.type === 'range') rangeFill(e.target); };
(() => {
  const d = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value');
  Object.defineProperty(HTMLInputElement.prototype, 'value', { configurable: true, enumerable: d.enumerable, get() { return d.get.call(this); },
    set(v) { d.set.call(this, v); if (this.type === 'range') { rangeFill(this); queueMicrotask(() => rangeFill(this)); } } });
  document.addEventListener('input', rangeInput, true);
})();
