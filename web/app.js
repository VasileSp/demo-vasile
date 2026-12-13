// app.js - interfata NOVA Studio: montaj (drag & drop, fire), simulare in timp real, instrumente, programare, placa reala.
(function () {
'use strict';
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const NS = 'http://www.w3.org/2000/svg';
const { fmt } = SIM;
const API = window.NOVA_API || null;

// ================================================================ starea
let proj = newProject();
const insts = new Map();               // id componenta -> instanta (stare + elemente electrice)
const ui = { sel: null, view: 'build', zoom: 1, px: 0, py: 0, wiring: null, drag: null, wireCol: 'auto', probe: null, mmR: null, mmB: null, ch: [null, null] };
const sim = { running: false, t: 0, h: 1e-4, speed: 1, ck: null, rt: null, mcuInst: null, dirty: true, boot: 0, last: 0, rate: 1 };
const undoStack = [];
const alertLog = new Map();            // cheie -> {nivel, text, owner, t}
let fileName = null;

function newProject() { return { v: 1, parts: [], wires: [], prog: PROG.emptyProg(), nextId: 1 }; }
function snap(v) { return Math.round(v / 10) * 10; }
function toast(msg, bad, ms = 3500) { const t = document.createElement('div'); t.className = 'toast' + (bad ? ' bad' : ''); t.innerHTML = msg; document.body.appendChild(t); setTimeout(() => t.remove(), ms); }
function pushUndo() { undoStack.push(JSON.stringify({ parts: proj.parts, wires: proj.wires })); if (undoStack.length > 60) undoStack.shift(); }
function undo() { const s = undoStack.pop(); if (!s) return; const o = JSON.parse(s); proj.parts = o.parts; proj.wires = o.wires; ui.sel = null; topoChanged(); }
function partById(id) { return proj.parts.find((p) => p.id === id); }

const PREFIX = { rezistor: 'R', pot: 'RV', condensator: 'C', electrolitic: 'C', bobina: 'L', led: 'LED', ledrgb: 'RGB', dioda: 'D', bjt: 'Q', mosfet: 'Q', ldr: 'LDR', ntc: 'TH', lm35: 'U', hcsr04: 'US', buton: 'SW', comutator: 'S', buzzer: 'BZ', motor: 'M', releu: 'K', servo: 'SRV', seg7: 'DS', baterie9: 'BT', bateriiAA: 'BT', sursa: 'PS', gnd: 'GND' };
const isBoard = (type) => !!(PARTS[type] && PARTS[type].board);
function boardPart() { return proj.parts.find((p) => isBoard(p.type)); }
function newName(type) {
  const d = PARTS[type]; const pre = PREFIX[type] || (d.dip ? 'U' : 'X');
  let k = 1; while (proj.parts.some((p) => p.name === pre + k)) k++;
  return isBoard(type) ? PARTS[type].nume : pre + k;
}
function addPart(type, x, y, extra) {
  const d = PARTS[type];
  if (d.board && boardPart()) { toast('Montajul are deja o placă (' + boardPart().name + '). Șterge-o întâi sau schimb-o din proprietăți.'); return null; }
  pushUndo();
  const p = { id: 'p' + proj.nextId++, type, x: snap(x), y: snap(y), rot: 0, name: newName(type), p: {} };
  for (const pr of d.params) p.p[pr.k] = pr.def;
  Object.assign(p, extra || {});
  proj.parts.push(p); topoChanged(); select({ kind: 'part', id: p.id });
  return p;
}

// ================================================================ geometrie
function pinLocal(type, pin) { return PARTS[type].pins.find((q) => q.n === pin); }
function xf(part, x, y) {
  const d = PARTS[part.type], cx = d.w / 2, cy = d.h / 2, r = (part.rot || 0) * Math.PI / 180;
  const c = Math.round(Math.cos(r)), s = Math.round(Math.sin(r)), dx = x - cx, dy = y - cy;
  return [part.x + cx + dx * c - dy * s, part.y + cy + dx * s + dy * c];
}
function pinPos(ref) { const part = partById(ref.part); if (!part) return [0, 0]; const q = pinLocal(part.type, ref.pin); return q ? xf(part, q.x, q.y) : [part.x, part.y]; }
function pinDir(ref) {
  const part = partById(ref.part), d = PARTS[part.type], q = pinLocal(part.type, ref.pin);
  const dx = (q.x - d.w / 2) / d.w, dy = (q.y - d.h / 2) / d.h;
  let v = Math.abs(dx) > Math.abs(dy) ? [Math.sign(dx), 0] : [0, Math.sign(dy) || 1];
  const r = (part.rot || 0) * Math.PI / 180, c = Math.round(Math.cos(r)), s = Math.round(Math.sin(r));
  return [v[0] * c - v[1] * s, v[0] * s + v[1] * c];
}
function wirePath(w) {
  const A = pinPos(w.a), B = w.b ? pinPos(w.b) : w.tmpEnd;
  const pts = [A, ...(w.pts || []), B];
  if (pts.length === 2 && w.b) {
    const da = pinDir(w.a), db = pinDir(w.b), L = Math.max(20, Math.min(70, Math.hypot(B[0] - A[0], B[1] - A[1]) / 2.5));
    return `M${A[0]} ${A[1]} C${A[0] + da[0] * L} ${A[1] + da[1] * L} ${B[0] + db[0] * L} ${B[1] + db[1] * L} ${B[0]} ${B[1]}`;
  }
  // colturi rotunjite
  let d = `M${pts[0][0]} ${pts[0][1]}`;
  for (let i = 1; i < pts.length - 1; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i], [x2, y2] = pts[i + 1];
    const r = Math.min(10, Math.hypot(x1 - x0, y1 - y0) / 2, Math.hypot(x2 - x1, y2 - y1) / 2);
    const a = Math.atan2(y0 - y1, x0 - x1), b = Math.atan2(y2 - y1, x2 - x1);
    d += ` L${x1 + Math.cos(a) * r} ${y1 + Math.sin(a) * r} Q${x1} ${y1} ${x1 + Math.cos(b) * r} ${y1 + Math.sin(b) * r}`;
  }
  const L = pts[pts.length - 1]; d += ` L${L[0]} ${L[1]}`;
  return d;
}
const WIRE_COLS = { auto: 'linear-gradient(135deg,#ff3b5c,#00e5ff)', '#ff3b3b': 0, '#3a4652': 0, '#2f7bff': 0, '#38ff6a': 0, '#ffd21f': 0, '#ff8a14': 0, '#00e5ff': 0, '#c77dff': 0, '#f4f8ff': 0 };
function autoColor(a, b) {
  const n = (r) => r.pin.toUpperCase();
  const all = [n(a), n(b)];
  if (all.some((x) => /^GND|^-$|^COM2?$/.test(x) && x !== 'COM')) return '#3a4652';
  if (all.some((x) => /^5V$|^VCC$|^\+$|^\+VS$|^3V3$|^VIN$/.test(x))) return '#ff3b3b';
  const cyc = ['#00e5ff', '#ffd21f', '#38ff6a', '#ff8a14', '#c77dff', '#2f7bff', '#f4f8ff'];
  return cyc[proj.wires.length % cyc.length];
}

// ================================================================ randare montaj
const svg = $('#ws'), vp = $('#vp'), lParts = $('#lParts'), lWires = $('#lWires'), lOver = $('#lOver');
function applyView() { vp.setAttribute('transform', `translate(${ui.px} ${ui.py}) scale(${ui.zoom})`); }
function toWorld(cx, cy) { const r = svg.getBoundingClientRect(); return [(cx - r.left - ui.px) / ui.zoom, (cy - r.top - ui.py) / ui.zoom]; }
function svgEl(tag, attrs) { const e = document.createElementNS(NS, tag); for (const k in attrs) e.setAttribute(k, attrs[k]); return e; }

function syncBoard() {
  const b = boardPart(), cfg = b ? PARTS[b.type].cfg : null;
  try { editor.setBoard(cfg); } catch (e) { PROG.setBoard(cfg); return; }      // la pornire editorul inca nu exista
  if (cfg && hw.auto && !(hw.ports.find((x) => x.port === hw.port) || {}).fqbn && hw.fqbn !== cfg.fqbn) { hw.fqbn = cfg.fqbn; if (typeof renderHw === 'function') renderHw(); }
}
function renderParts() {
  syncBoard();
  lParts.innerHTML = '';
  const used = connectedPins();
  for (const part of proj.parts) {
    const d = PARTS[part.type], inst = insts.get(part.id);
    const g = svgEl('g', { class: 'part', 'data-id': part.id, transform: `translate(${part.x} ${part.y}) rotate(${part.rot || 0} ${d.w / 2} ${d.h / 2})` });
    g.innerHTML = d.svg(part.p, inst) + `<rect class="sel-box" x="-8" y="-8" width="${d.w + 16}" height="${d.h + 16}" rx="6"/><circle class="smoke" cx="${d.w / 2}" cy="${d.h / 3}" r="${Math.min(30, d.w / 2)}"/>`;
    if (!d.board && d.type !== 'gnd') { const t = svgEl('text', { class: 'lbl', x: d.w / 2, y: d.h + 26, 'text-anchor': 'middle' }); t.textContent = part.name; if (part.rot) t.setAttribute('transform', `rotate(${-part.rot} ${d.w / 2} ${d.h + 22})`); g.appendChild(t); }
    for (const c of g.querySelectorAll('.pin')) if (used.has(part.id + ':' + c.dataset.pin)) c.classList.add('conn');
    if (ui.sel && ui.sel.kind === 'part' && ui.sel.id === part.id) g.classList.add('sel');
    lParts.appendChild(g);
  }
}
function connectedPins() { const s = new Set(); for (const w of proj.wires) { s.add(w.a.part + ':' + w.a.pin); if (w.b) s.add(w.b.part + ':' + w.b.pin); } return s; }
function renderWires() {
  lWires.innerHTML = '';
  for (const w of proj.wires) {
    const g = svgEl('g', { class: 'wire-g', 'data-w': w.id });
    const d = wirePath(w);
    g.appendChild(svgEl('path', { class: 'wire-hit', d }));
    const p = svgEl('path', { class: 'wire', d, stroke: w.col, color: w.col }); g.appendChild(p);
    g.appendChild(svgEl('path', { class: 'wire-flow', d, style: 'display:none' }));
    if (ui.sel && ui.sel.kind === 'wire' && ui.sel.id === w.id) g.classList.add('sel');
    lWires.appendChild(g);
  }
  if (ui.wiring) {
    const w = ui.wiring;
    lWires.appendChild(svgEl('path', { class: 'rubber', d: wirePath({ a: w.a, pts: w.pts, tmpEnd: w.end || pinPos(w.a) }) }));
  }
}
function renderAll() { renderParts(); renderWires(); renderOverlay(); }
function topoChanged() { sim.dirty = true; renderAll(); refreshProps(); save(); if (sim.running || sim.ck) rebuild(); staticCheck(); }

// ================================================================ biblioteca
function renderLib(filter) {
  const lib = $('#lib'); lib.innerHTML = '';
  const f = (filter || '').toLowerCase();
  for (const cat of CATEGORII) {
    const items = Object.values(PARTS).filter((d) => d.cat === cat && (!f || (d.nume + ' ' + d.type + ' ' + (d.descriere || '')).toLowerCase().includes(f)));
    if (!items.length) continue;
    const h = document.createElement('div'); h.className = 'lib-cat'; h.textContent = cat; lib.appendChild(h);
    for (const d of items) {
      const it = document.createElement('div'); it.className = 'lib-it'; it.title = d.descriere || '';
      const p = {}; for (const pr of d.params) p[pr.k] = pr.def;
      const m = 12;
      it.innerHTML = `<svg viewBox="${-m} ${-m} ${d.w + 2 * m} ${d.h + 2 * m + 10}" preserveAspectRatio="xMidYMid meet">${d.svg(p)}</svg><div class="n">${d.nume}</div>`;
      it.addEventListener('pointerdown', (e) => { e.preventDefault(); ui.drag = { kind: 'lib', type: d.type, x0: e.clientX, y0: e.clientY, ghost: null }; });
      lib.appendChild(it);
    }
  }
}
$('#libSearch').addEventListener('input', (e) => renderLib(e.target.value));

// ================================================================ interactiuni pe montaj
let hintT = null;
function hint(s, ms = 2500) { const h = $('#hint'); h.textContent = s; h.classList.add('on'); clearTimeout(hintT); if (ms) hintT = setTimeout(() => h.classList.remove('on'), ms); }
function select(s) { ui.sel = s; renderParts(); renderWires(); refreshProps(); }

svg.addEventListener('pointerdown', (e) => {
  svg.focus();
  const [wx, wy] = toWorld(e.clientX, e.clientY);
  const pinEl = e.target.closest('.pin'), partEl = e.target.closest('.part'), wireEl = e.target.closest('.wire-g'), act = e.target.closest('[data-act]');
  if (e.button === 2) { if (ui.wiring) { ui.wiring = null; renderWires(); } return; }
  // sondele multimetrului / osciloscopului
  if (ui.probe && pinEl && partEl) { setProbe(ui.probe, { part: partEl.dataset.id, pin: pinEl.dataset.pin }); return; }
  if (pinEl && partEl) {
    const ref = { part: partEl.dataset.id, pin: pinEl.dataset.pin };
    if (!ui.wiring) { ui.wiring = { a: ref, pts: [], end: [wx, wy] }; hint('Click pe alt pin ca să termini firul · click în gol = punct de cotitură · Esc = renunță', 0); renderWires(); }
    else finishWire(ref);
    return;
  }
  if (ui.wiring) { ui.wiring.pts.push([snap(wx), snap(wy)]); renderWires(); return; }
  if (act && partEl) {
    const inst = insts.get(partEl.dataset.id), part = partById(partEl.dataset.id), d = PARTS[part.type];
    if (act.dataset.act === 'press') { d.press(inst || prep(part), true); ui.pressing = { inst: inst || insts.get(part.id), d }; renderLive(); return; }
    if (act.dataset.act === 'toggle') { d.toggle(inst || prep(part)); renderLive(); return; }
    if (act.dataset.act === 'reset') { resetMcu('butonul RESET'); return; }
  }
  if (partEl) {
    const part = partById(partEl.dataset.id); select({ kind: 'part', id: part.id });
    ui.drag = { kind: 'part', part, ox: wx - part.x, oy: wy - part.y, moved: false, snap0: JSON.stringify({ parts: proj.parts, wires: proj.wires }) };
    svg.setPointerCapture(e.pointerId);
    return;
  }
  if (wireEl) { select({ kind: 'wire', id: wireEl.dataset.w }); return; }
  select(null);
  ui.drag = { kind: 'pan', x0: e.clientX - ui.px, y0: e.clientY - ui.py };
  svg.setPointerCapture(e.pointerId);
});
function prep(part) { const i = { id: part.id }; insts.set(part.id, i); return i; }
function finishWire(ref) {
  const w = ui.wiring; ui.wiring = null; $('#hint').classList.remove('on');
  if (ref.part === w.a.part && ref.pin === w.a.pin) { renderWires(); return; }
  if (proj.wires.some((x) => (same(x.a, w.a) && same(x.b, ref)) || (same(x.a, ref) && same(x.b, w.a)))) { hint('Acești pini sunt deja legați.'); renderWires(); return; }
  pushUndo();
  const col = ui.wireCol === 'auto' ? autoColor(w.a, ref) : ui.wireCol;
  proj.wires.push({ id: 'w' + proj.nextId++, a: w.a, b: ref, pts: w.pts, col });
  topoChanged();
}
const same = (a, b) => a && b && a.part === b.part && a.pin === b.pin;

window.addEventListener('pointermove', (e) => {
  const dr = ui.drag;
  if (ui.wiring) { ui.wiring.end = toWorld(e.clientX, e.clientY); renderWires(); }
  if (dr) {
    if (dr.kind === 'pan') { ui.px = e.clientX - dr.x0; ui.py = e.clientY - dr.y0; applyView(); }
    else if (dr.kind === 'part') {
      const [wx, wy] = toWorld(e.clientX, e.clientY), nx = snap(wx - dr.ox), ny = snap(wy - dr.oy);
      if (nx !== dr.part.x || ny !== dr.part.y) {
        const dx = nx - dr.part.x, dy = ny - dr.part.y;
        dr.part.x = nx; dr.part.y = ny; dr.moved = true;
        for (const w of proj.wires) if (w.pts && w.pts.length && w.a.part === dr.part.id && w.b.part === dr.part.id) w.pts = w.pts.map(([x, y]) => [x + dx, y + dy]);
        renderAll();
      }
    } else if (dr.kind === 'lib') {
      if (!dr.ghost && Math.abs(e.clientX - dr.x0) + Math.abs(e.clientY - dr.y0) > 6) {
        dr.ghost = document.createElement('div'); dr.ghost.className = 'drag-ghost'; dr.ghost.style.setProperty('--c', '#00e5ff'); dr.ghost.textContent = '+ ' + PARTS[dr.type].nume; document.body.appendChild(dr.ghost);
      }
      if (dr.ghost) { dr.ghost.style.left = e.clientX + 12 + 'px'; dr.ghost.style.top = e.clientY + 'px'; }
    }
  }
  tooltip(e);
});
window.addEventListener('pointerup', (e) => {
  const dr = ui.drag; ui.drag = null;
  if (ui.pressing) { ui.pressing.d.press(ui.pressing.inst, false); ui.pressing = null; renderLive(); }
  if (!dr) return;
  if (dr.kind === 'part' && dr.moved) { undoStack.push(dr.snap0); save(); refreshProps(); }
  if (dr.kind === 'lib') {
    if (dr.ghost) dr.ghost.remove();
    const r = svg.getBoundingClientRect(), inWs = ui.view === 'build' && e.clientX > r.left && e.clientX < r.right && e.clientY > r.top && e.clientY < r.bottom;
    const d = PARTS[dr.type];
    if (dr.ghost && inWs) { const [wx, wy] = toWorld(e.clientX, e.clientY); addPart(dr.type, wx - d.w / 2, wy - d.h / 2); }
    else if (!dr.ghost) { if (ui.view !== 'build') setView('build'); const [wx, wy] = toWorld(r.left + r.width / 2, r.top + r.height / 2); addPart(dr.type, wx - d.w / 2 + (Math.random() * 60 - 30), wy - d.h / 2 + (Math.random() * 60 - 30)); }
  }
});
svg.addEventListener('wheel', (e) => {
  e.preventDefault();
  const partEl = e.target.closest('.part');
  if (partEl) {
    const part = partById(partEl.dataset.id), d = PARTS[part.type];
    if (d.wheel) {
      const pr = d.params.find((q) => q.k === d.wheel), dir = e.deltaY < 0 ? 1 : -1;
      let v = +part.p[pr.k];
      v = pr.log ? Math.max(pr.min || 0.1, v * (dir > 0 ? 1.15 : 1 / 1.15)) : v + dir * Math.max(1, (pr.max - pr.min) / 50);
      part.p[pr.k] = Math.round(Math.max(pr.min, Math.min(pr.max, v)) * 10) / 10;
      liveParam(part); return;
    }
  }
  const [wx, wy] = toWorld(e.clientX, e.clientY);
  const z = Math.max(0.25, Math.min(4, ui.zoom * (e.deltaY < 0 ? 1.12 : 1 / 1.12)));
  const r = svg.getBoundingClientRect();
  ui.px = e.clientX - r.left - wx * z; ui.py = e.clientY - r.top - wy * z; ui.zoom = z; applyView();
}, { passive: false });
svg.addEventListener('contextmenu', (e) => e.preventDefault());

function liveParam(part) {
  const inst = insts.get(part.id), d = PARTS[part.type];
  if (inst && d.update && inst.p) d.update(inst);
  if (d.update) { renderLive(); refreshPropsValues(); } else { renderParts(); topoChanged(); }
  save();
}
function tooltip(e) {
  const tip = $('#tip'), pinEl = e.target.closest && e.target.closest('#ws .pin'), partEl = e.target.closest && e.target.closest('#ws .part'), wireEl = e.target.closest && e.target.closest('#ws .wire-g');
  let s = null;
  if (pinEl && partEl) {
    const part = partById(partEl.dataset.id), q = pinLocal(part.type, pinEl.dataset.pin);
    s = part.name + ' · ' + (q.lab || q.n) + (q.num ? ' (pin ' + q.num + ')' : '');
    const n = nodeOf(part.id, q.n); if (sim.ck && n != null) s += '\n' + sim.ck.V[n].toFixed(3) + ' V';
    const pin = sim.mcuInst && sim.mcuInst.mcu.pins[q.n]; if (pin && isBoard(part.type)) s += '\nmod: ' + ({ out: 'IEȘIRE', in: 'INTRARE', pullup: 'INTRARE PULL-UP', dac: 'IEȘIRE ANALOGICĂ (DAC) ' + (pin.dacV || 0).toFixed(2) + ' V' }[pin.mode]) + (pin.mode === 'out' ? ', ' + fmt(Math.abs(pin.I), 'A') : '') + (pin.dead ? '\nDISTRUS' : '');
  } else if (wireEl && sim.ck) {
    const w = proj.wires.find((x) => x.id === wireEl.dataset.w); const n = w && nodeOf(w.a.part, w.a.pin);
    if (n != null) s = sim.ck.V[n].toFixed(3) + ' V';
  }
  if (s) { tip.style.display = 'block'; tip.textContent = s; const r = $('#center').getBoundingClientRect(); tip.style.left = e.clientX - r.left + 14 + 'px'; tip.style.top = e.clientY - r.top + 14 + 'px'; }
  else tip.style.display = 'none';
}

function deleteSel() {
  if (!ui.sel) return;
  pushUndo();
  if (ui.sel.kind === 'part') { const id = ui.sel.id; proj.parts = proj.parts.filter((p) => p.id !== id); proj.wires = proj.wires.filter((w) => w.a.part !== id && w.b.part !== id); insts.delete(id); }
  else proj.wires = proj.wires.filter((w) => w.id !== ui.sel.id);
  ui.sel = null; topoChanged();
}
function rotateSel() { if (!ui.sel || ui.sel.kind !== 'part') return; pushUndo(); const p = partById(ui.sel.id); p.rot = ((p.rot || 0) + 90) % 360; topoChanged(); }
function fitView() {
  if (!proj.parts.length) { ui.px = 100; ui.py = 100; ui.zoom = 1; applyView(); return; }
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const p of proj.parts) { const d = PARTS[p.type]; x0 = Math.min(x0, p.x); y0 = Math.min(y0, p.y); x1 = Math.max(x1, p.x + Math.max(d.w, d.h)); y1 = Math.max(y1, p.y + Math.max(d.w, d.h)); }
  const r = svg.getBoundingClientRect(), z = Math.min(2, Math.max(0.3, Math.min((r.width - 80) / (x1 - x0), (r.height - 80) / (y1 - y0))));
  ui.zoom = z; ui.px = r.width / 2 - (x0 + x1) / 2 * z; ui.py = r.height / 2 - (y0 + y1) / 2 * z; applyView();
}
$('#tRot').onclick = rotateSel; $('#tDel').onclick = deleteSel; $('#tUndo').onclick = undo; $('#tFit').onclick = fitView;
function renderWireCols() {
  const c = $('#wireCols'); c.innerHTML = '';
  for (const [k, v] of Object.entries(WIRE_COLS)) {
    const s = document.createElement('span'); s.className = 'wc' + (ui.wireCol === k ? ' on' : ''); s.style.background = v || k; s.title = k === 'auto' ? 'culoare automată (roșu = +, negru = GND)' : k;
    s.onclick = () => {
      ui.wireCol = k; renderWireCols();
      if (ui.sel && ui.sel.kind === 'wire' && k !== 'auto') { const w = proj.wires.find((x) => x.id === ui.sel.id); if (w) { w.col = k; renderWires(); save(); } }
    };
    c.appendChild(s);
  }
}

// ================================================================ panoul de proprietati
function refreshProps() {
  const box = $('#props');
  if (!ui.sel) { box.innerHTML = '<div class="dim">Selectează o componentă sau un fir.<br><br>• Trage componente din bibliotecă.<br>• Click pe un pin, apoi pe alt pin = fir.<br>• Rotița pe potențiometru / senzor = schimbă valoarea.<br>• R = rotește, Delete = șterge.</div>'; return; }
  if (ui.sel.kind === 'wire') {
    const w = proj.wires.find((x) => x.id === ui.sel.id); if (!w) { box.innerHTML = ''; return; }
    const pa = partById(w.a.part), pb = partById(w.b.part);
    box.innerHTML = `<div class="p-title">Fir</div><div class="p-sub">${pa.name} · ${w.a.pin} ⟷ ${pb.name} · ${w.b.pin}</div><div class="dim small">Culoarea se schimbă din bara de jos (fir). Delete = șterge.</div><div class="live-box" id="liveInfo"></div>`;
    refreshPropsValues(); return;
  }
  const part = partById(ui.sel.id); if (!part) { box.innerHTML = ''; return; }
  const d = PARTS[part.type];
  let h = `<div class="p-title">${part.name} <span class="dim small">${d.nume}</span></div><div class="p-sub">${d.descriere || ''}</div>`;
  if (isBoard(part.type)) h += `<div class="p-row"><label>Placa</label><select id="pBoard">${Object.entries(PART_UTIL.BOARDS).map(([t, c]) => `<option value="${t}" ${t === part.type ? 'selected' : ''}>${c.nume}</option>`).join('')}</select></div>`;
  if (!isBoard(part.type)) h += `<div class="p-row"><label>Nume</label><input type="text" id="pName" value="${part.name}"></div>`;
  for (const pr of d.params) {
    const v = part.p[pr.k];
    if (pr.slider) {
      const toS = (x) => pr.log ? Math.round(Math.log10(Math.max(x, 0.1)) * 100) : x, mn = pr.log ? -100 : pr.min, mx = pr.log ? Math.round(Math.log10(pr.max) * 100) : pr.max;
      h += `<div class="p-row"><label>${pr.nume}</label><span></span><div class="p-sl"><input type="range" data-k="${pr.k}" min="${mn}" max="${mx}" step="${pr.step || 1}" value="${toS(v)}"><b id="sv-${pr.k}">${v} ${pr.unit || ''}</b></div></div>`;
    } else if (pr.tip === 'sel') {
      h += `<div class="p-row"><label>${pr.nume}</label><select data-k="${pr.k}">${pr.opts.map((o) => `<option value="${o}" ${String(o) === String(v) ? 'selected' : ''}>${typeof o === 'number' ? fmt(o, pr.unit || '') : o}</option>`).join('')}</select></div>`;
    } else h += `<div class="p-row"><label>${pr.nume}</label><input type="number" data-k="${pr.k}" value="${v}" min="${pr.min}" max="${pr.max}" step="any"></div>`;
  }
  h += '<div class="live-box" id="liveInfo"></div>';
  box.innerHTML = h;
  const pb = $('#pBoard'); if (pb) pb.onchange = () => { pushUndo(); stopSim(); part.type = pb.value; part.name = PARTS[pb.value].nume; sim.dirty = true; hw.auto = true; renderAll(); renderProps(); staticCheck(); regenCode(); save(); toast('Placa: ' + PARTS[pb.value].nume + (PARTS[pb.value].cfg.warn < 0.01 ? ' — atenție, pinii dau doar 8 mA: verifică rezistențele LED-urilor.' : '')); };
  const nm = $('#pName'); if (nm) nm.onchange = () => { part.name = nm.value.trim() || part.name; renderParts(); save(); };
  for (const inp of box.querySelectorAll('[data-k]')) {
    const pr = d.params.find((q) => q.k === inp.dataset.k);
    const handler = () => {
      let v = inp.value;
      if (inp.type === 'range') v = pr.log ? Math.round(Math.pow(10, +v / 100) * 10) / 10 : +v;
      else if (pr.tip !== 'sel' || typeof pr.def === 'number') v = +v;
      if (pr.tip === 'num') v = Math.max(pr.min, Math.min(pr.max, v));
      part.p[pr.k] = v; const sv = $('#sv-' + pr.k); if (sv) sv.textContent = v + ' ' + (pr.unit || '');
      if (pr.live) liveParam(part); else { pushUndo(); topoChanged(); }
    };
    inp.addEventListener(inp.type === 'range' ? 'input' : 'change', handler);
  }
  refreshPropsValues();
}
function refreshPropsValues() {
  const li = $('#liveInfo'); if (!li || !ui.sel) return;
  if (!sim.ck) { li.textContent = 'Pornește simularea (▶) pentru valori.'; return; }
  const V = sim.ck.V;
  if (ui.sel.kind === 'wire') { const w = proj.wires.find((x) => x.id === ui.sel.id); const n = w && nodeOf(w.a.part, w.a.pin); li.textContent = n != null ? 'Tensiune: ' + V[n].toFixed(3) + ' V' : ''; return; }
  const part = partById(ui.sel.id), d = PARTS[part.type], inst = insts.get(part.id);
  for (const pr of d.params) if (pr.slider) { const sv = $('#sv-' + pr.k); if (sv) sv.textContent = part.p[pr.k] + ' ' + (pr.unit || ''); }
  let s = '';
  if (d.info && inst) { try { s = d.info(inst, V); } catch (e) { s = ''; } }
  if (isBoard(part.type) && inst && inst.mcu) {
    const m = inst.mcu, c = m.cfg;
    s = `5V: ${(m.vcc_v || 0).toFixed(2)} V  · consum USB ${fmt(m.polyfuse.I || 0, 'A')}\nPini: ${fmt(m.totalI || 0, 'A')}${c.tot ? ' din ' + Math.round(c.tot * 1000) + ' mA' : ''} · max ${Math.round(c.warn * 1000)} mA/pin\nStare: ${m.burnt ? 'ARS' : m.off ? 'OPRIT / RESET' : 'rulează'}`;
  }
  li.textContent = s;
}

// ================================================================ construirea circuitului electric
function buildCircuit(opt = {}) {
  const ck = new SIM.Circuit();
  const parent = new Map();
  const f = (k) => { let r = k; while (parent.has(r) && parent.get(r) !== r) r = parent.get(r); return r; };
  const u = (a, b) => { const x = f(a), y = f(b); if (x !== y) parent.set(x, y); };
  for (const w of proj.wires) if (w.b) u(w.a.part + ':' + w.a.pin, w.b.part + ':' + w.b.pin);
  let gndKeys = [];
  for (const p of proj.parts) {
    if (isBoard(p.type)) gndKeys.push(p.id + ':GND1', p.id + ':GND2', p.id + ':GND3');
    if (p.type === 'gnd') gndKeys.push(p.id + ':GND');
  }
  if (!gndKeys.length) { const s = proj.parts.find((p) => PARTS[p.type].cat === 'Alimentare' && pinLocal(p.type, '-')); if (s) gndKeys = [s.id + ':-']; }
  for (const k of gndKeys) u(k, 'GND');
  const g0 = f('GND'), netNode = new Map([[g0, 0]]);
  const nodeMap = {}, store = opt.ohm ? new Map() : insts;    // circuitul de masura nu atinge starea simularii
  for (const part of proj.parts) {
    const d = PARTS[part.type];
    let inst = store.get(part.id); if (!inst) { inst = { id: part.id }; store.set(part.id, inst); }
    for (const k of Object.keys(inst)) if (!['id', 'pressed', 'pos', 'ang', 'target', 'on', 'matrix', 'ctl'].includes(k)) delete inst[k];
    inst.p = part.p; inst.nume = part.name; inst.inputsToCheck = []; inst.nodes = {};
    const N = (pin) => {
      const key = f(part.id + ':' + pin);
      if (!netNode.has(key)) netNode.set(key, ck.node(part.name + '.' + pin));
      return (inst.nodes[pin] = netNode.get(key));
    };
    for (const q of d.pins) nodeMap[part.id + ':' + q.n] = N(q.n);
    ck.curOwner = part.id;
    d.build(ck, N, part.p, inst);
  }
  ck.curOwner = null;
  if (opt.ohm) return { ck, nodeMap };
  sim.nodeMap = nodeMap;
  return ck;
}
function nodeOf(partId, pin) { return sim.nodeMap ? sim.nodeMap[partId + ':' + pin] : null; }

// starea pinilor programului e pastrata separat, ca sa supravietuiasca reconstruirii circuitului
let pinState = {};
function rebuild() {
  sim.ck = buildCircuit();
  const u = boardPart();
  sim.mcuInst = u ? insts.get(u.id) : null;
  if (sim.mcuInst) for (const [n, st] of Object.entries(pinState)) { const pin = sim.mcuInst.mcu.pins[n]; if (pin) Object.assign(pin, st); }
  sim.ck.dc();
  sim.ck.t = sim.t;
  sim.dirty = false;
  for (const [k, a] of sim.ck.alerts) logAlert(k, a);
}

// ================================================================ interfata program <-> placa simulata
function curPin(n) { return sim.mcuInst && sim.mcuInst.mcu.pins[n]; }
function setPin(n, o) { pinState[n] = Object.assign(pinState[n] || {}, o); const p = curPin(n); if (p) Object.assign(p, o); }
const io = {
  pinMode(n, m) { setPin(n, { mode: m === 'OUTPUT' ? 'out' : m === 'INPUT_PULLUP' ? 'pullup' : 'in' }); },
  digitalWrite(n, v) {
    const st = pinState[n] || { mode: 'in' };
    if (st.mode === 'out') setPin(n, { level: v ? 1 : 0, wave: null });
    else setPin(n, { mode: v ? 'pullup' : 'in' });          // ca pe Arduino: HIGH pe o intrare activeaza pull-up-ul
  },
  analogWrite(n, v) {
    v = Math.max(0, Math.min(255, Math.round(v)));
    const cfg = sim.mcuInst && sim.mcuInst.mcu.cfg;
    if (cfg && cfg.dac === n) { setPin(n, { mode: 'dac', dacV: v / 255 * 5, wave: null }); return; }     // R4: tensiune continua reala pe A0
    if (!PROG.PWM.has(n)) { setPin(n, { mode: 'out', level: v >= 128 ? 1 : 0, wave: null }); alertOnce('nopwm:' + n, 'atentie', `analogWrite pe ${n}: pinul nu are PWM (~). Placa doar aprinde (≥128) sau stinge.`); return; }
    if (v === 0 || v === 255) setPin(n, { mode: 'out', level: v ? 1 : 0, wave: null });
    else setPin(n, { mode: 'out', wave: { f: n === 'D5' || n === 'D6' ? 976 : 490, duty: v / 255, t0: 0 } });
  },
  tone(n, f) { setPin(n, { mode: 'out', wave: { f: Math.max(31, f), duty: 0.5, t0: sim.t } }); },
  noTone(n) { setPin(n, { wave: null, level: 0 }); },
  digitalRead(n) {
    const p = curPin(n); if (!p || sim.mcuInst.mcu.off) return 0;
    p.readAt = sim.t;
    const V = sim.ck.V[p.t[0]], vcc = sim.ck.V[p.t[1]] || 5;
    if (p.dead) return Math.random() < 0.5 ? 1 : 0;
    const c = p.cfg; if (V > c.vih * vcc) p.bit = 1; else if (V < c.vil * vcc) p.bit = 0;
    return p.bit;
  },
  analogRead(n) {
    const p = curPin(n); if (!p || sim.mcuInst.mcu.off) return 0;
    p.readAt = sim.t;
    const V = sim.ck.V[p.t[0]], vcc = sim.ck.V[p.t[1]] || 5;
    return Math.max(0, Math.min(1023, Math.floor(V / vcc * 1024 + (Math.random() - 0.5) * 1.6)));
  },
  millis() { return (sim.t - sim.boot) * 1000; },
  print(s) { serialWrite(s); if (sim.mcuInst) sim.mcuInst.mcu.txT = sim.t; },
  servo(n, a) {
    a = Math.max(0, Math.min(180, a));
    setPin(n, { mode: 'out', wave: { f: 50, duty: (0.5 + a / 180 * 2) / 20, t0: 0 } });
    const pn = nodeOf(sim.mcuInst.id, n);
    const sv = [...insts.values()].find((i) => i.sigN != null && i.sigN === pn && partById(i.id) && partById(i.id).type === 'servo');
    if (sv) sv.target = a; else alertOnce('srv:' + n, 'atentie', `Servo pe ${n}: nu e niciun servomotor cu firul de semnal legat la ${n}.`);
  },
  distance(t, e) {
    const nt = nodeOf(sim.mcuInst.id, t), ne = nodeOf(sim.mcuInst.id, e);
    const us = [...insts.values()].find((i) => i.trigN != null && i.trigN === nt && i.nodes.ECHO === ne);
    if (!us) { alertOnce('us:' + t, 'atentie', `Distanța: nu găsesc un HC-SR04 cu TRIG pe ${t} și ECHO pe ${e}. pulseIn() expiră → 0.`); return { cm: 0, dt: 0.03 }; }
    const micro = PARTS.hcsr04.ping(us, sim.t, sim.ck.V);
    if (!micro) { alertOnce('usp:' + t, 'atentie', 'HC-SR04 nu e alimentat (VCC 5 V și GND).'); return { cm: 0, dt: 0.03 }; }
    return { cm: Math.floor(micro / 58), dt: micro * 1e-6 + 20e-6 };
  },
  shiftOut(d, c, l, v) {
    const m = sim.mcuInst; const nd = nodeOf(m.id, d), nc = nodeOf(m.id, c), nl = nodeOf(m.id, l);
    const sr = [...insts.values()].find((i) => i.chip && i.nodes.SER === nd && i.nodes.SRCLK === nc && i.nodes.RCLK === nl);
    setPin(d, { mode: 'out', level: v & 1, wave: null }); setPin(c, { mode: 'out', level: 0, wave: null }); setPin(l, { mode: 'out', level: 1, wave: null });
    if (!sr) { alertOnce('sr:' + d, 'atentie', `shiftOut: nu găsesc un 74HC595 cu SER pe ${d}, SRCLK pe ${c} și RCLK pe ${l}.`); return; }
    for (let b = 7; b >= 0; b--) sr.chip.shift((v >> b) & 1);
    sr.chip.latch();
  },
};
Object.assign(io, {
  matrix(bits) {
    const m = sim.mcuInst && sim.mcuInst.mcu.matrix;
    if (!m) { alertOnce('nomx', 'atentie', 'Matricea LED există doar pe placa UNO R4 WiFi. Schimbă placa din proprietățile ei.'); return; }
    for (let i = 0; i < 96; i++) m[i] = bits.charCodeAt(i) === 49 ? 1 : 0;
  },
  matrixPixel(x, y, v) {
    const m = sim.mcuInst && sim.mcuInst.mcu.matrix;
    if (!m) { alertOnce('nomx', 'atentie', 'Matricea LED există doar pe placa UNO R4 WiFi. Schimbă placa din proprietățile ei.'); return; }
    if (x < 0 || x > 11 || y < 0 || y > 7) { alertOnce('mxr', 'atentie', `Matricea: pixelul (${x}, ${y}) e în afara matricei (coloane 0-11, rânduri 0-7). Pe placa reală scrie în altă memorie — programul se poate bloca.`); return; }
    m[y * 12 + x] = v ? 1 : 0;
  },
  libNote(fn) { alertOnce('lib', 'info', `Funcțiile bibliotecilor (ex. ${fn}) nu se simulează electric — pe placa reală rulează normal. Simularea le sare. (Servo se simulează.)`); },
  servoAngle(n) { const sv = [...insts.values()].find((i) => i.sigN != null && i.sigN === nodeOf(sim.mcuInst.id, n)); return sv ? Math.round(sv.target || 0) : 0; },
});
// ---------------------------------------------------------------- biblioteca LiquidCrystal, simulata pe fire
// programul trimite nibble-uri pe pinii sai exact ca biblioteca reala; fiecare LCD vede ce ajunge efectiv la pinii lui
Object.assign(io, {
  lcd(o, m, a) {
    const m0 = sim.mcuInst; if (!m0) return 1e-4;
    const lcds = [...insts.values()].filter((i) => i.lcd);
    const P = o.pins, lib = o.lv || (o.lv = {});
    const all = [P.rs, P.rw, P.en].concat(P.d).filter(Boolean);
    const nodeLib = new Map(); for (const n of all) nodeLib.set(nodeOf(m0.id, n), n);
    let dt = 0;
    const put = (n, v) => { if (!n) return; lib[n] = v; setPin(n, { mode: 'out', level: v, wave: null }); };
    if (!o.checked) {
      o.checked = true;
      for (const n of all) put(n, 0);
      if (!lcds.length) alertOnce('lcd0', 'atentie', 'LiquidCrystal: în montaj nu e niciun afișaj LCD. Adaugă „Afișaj LCD 16×2” din Ieșiri.');
      const target = lcds.find((i) => i.nodes.E === nodeOf(m0.id, P.en));
      if (lcds.length && !target) alertOnce('lcdE', 'atentie', `LiquidCrystal: pinul E al afișajului trebuie legat la ${P.en} (al doilea număr din ${o.obj}(...)). Fără impulsuri pe E, LCD-ul nu primește nimic.`);
      if (target) {
        const want = { RS: P.rs, E: P.en }; const dn = P.d.length === 8 ? ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7'] : ['D4', 'D5', 'D6', 'D7'];
        dn.forEach((x, i) => { want[x] = P.d[i]; });
        if (P.rw) want.RW = P.rw;
        const gresite = Object.entries(want).filter(([x, n]) => target.nodes[x] !== nodeOf(m0.id, n)).map(([x, n]) => `${x} → ${n}`);
        if (gresite.length) alertOnce('lcdw:' + target.id, 'atentie', `${target.nume}: legăturile nu corespund cu programul ${o.obj}(...). Trebuie: ${gresite.join(', ')}. Așa cum e cablat, afișajul primește biți amestecați.`);
        if (!P.rw && sim.ck.V[target.nodes.RW] - sim.ck.V[target.vss] > 1) alertOnce('lcdrw:' + target.id, 'atentie', `${target.nume}: pinul RW nu e la GND, deci afișajul e în modul citire și ignoră tot ce primește. Leagă RW la GND.`);
      }
    }
    const strobe = (rsV, hiV, loV) => {
      // nivelurile puse de program pe pini, apoi un impuls pe E
      put(P.rs, rsV); if (P.rw) put(P.rw, 0);
      if (P.d.length === 8) P.d.forEach((n, i) => put(n, (((hiV << 4) | loV) >> i) & 1)); else P.d.forEach((n, i) => put(n, (hiV >> i) & 1));
      const V = sim.ck.V;
      for (const L of lcds) {
        if (V[L.vdd] - V[L.vss] < 2.7 || L.nodes.E !== nodeOf(m0.id, P.en)) continue;
        L.pw = true;
        const lv = (pin) => { const src = nodeLib.get(L.nodes[pin]); return src != null ? lib[src] : PARTS.lcd1602.level(L, V, pin); };
        if (lv('RW')) continue;                                   // modul citire: scrierea nu are efect
        const b = (pins) => pins.reduce((s, p, i) => s | (lv(p) << i), 0);
        PARTS.lcd1602.hd.strobe(L.ctl, lv('RS'), b(['D4', 'D5', 'D6', 'D7']), b(['D0', 'D1', 'D2', 'D3']));
      }
      put(P.en, 0); dt += 100e-6;                                 // pulseEnable: ~100 us dupa fiecare impuls
    };
    const send = (rs, v) => { if (P.d.length === 8) strobe(rs, v >> 4, v & 15); else { strobe(rs, v >> 4, 0); strobe(rs, v & 15, 0); } };
    const cmd = (v, extra = 0) => { send(0, v); dt += extra; };
    const text = (s) => { for (const b of new TextEncoder().encode(s)) send(1, b); if (/[^\x00-\x7e]/.test(s)) alertOnce('lcdutf', 'info', 'LCD: caracterele românești (ă, î, ș, ț) și alte semne speciale nu există în memoria afișajului; apar semne ciudate, exact ca pe placa reală.'); };
    const num = (x) => (Number.isInteger(x) ? x : +x);
    switch (m) {
      case 'begin': {
        o.cols = num(a[0]) || 16; o.rows = num(a[1]) || 1;
        o.fn = (P.d.length === 8 ? 0x10 : 0) | (o.rows > 1 ? 0x08 : 0);
        dt += 0.05;                                                // asteapta 50 ms dupa alimentare
        if (P.d.length === 8) { cmd(0x30 | o.fn, 4.5e-3); cmd(0x30 | o.fn, 150e-6); cmd(0x30 | o.fn); }
        else { strobe(0, 3, 0); dt += 4.5e-3; strobe(0, 3, 0); dt += 4.5e-3; strobe(0, 3, 0); dt += 150e-6; strobe(0, 2, 0); }
        cmd(0x20 | o.fn); o.ctrl = 0x04; cmd(0x08 | o.ctrl); cmd(0x01, 2e-3); o.mode = 0x02; cmd(0x04 | o.mode);
        break;
      }
      case 'clear': cmd(0x01, 2e-3); break;
      case 'home': cmd(0x02, 2e-3); break;
      case 'setCursor': { const c = num(a[0]) || 0, r = Math.max(0, Math.min((o.rows || 2) - 1, num(a[1]) || 0)); cmd(0x80 | (c + [0, 0x40, o.cols || 16, 0x40 + (o.cols || 16)][r])); break; }
      case 'print': case 'write': text(a[0] == null ? '' : String(a[0])); break;
      case 'println': text((a[0] == null ? '' : String(a[0])) + '\r\n'); break;
      case 'display': o.ctrl |= 4; cmd(0x08 | o.ctrl); break;
      case 'noDisplay': o.ctrl &= ~4; cmd(0x08 | o.ctrl); break;
      case 'cursor': o.ctrl |= 2; cmd(0x08 | o.ctrl); break;
      case 'noCursor': o.ctrl &= ~2; cmd(0x08 | o.ctrl); break;
      case 'blink': o.ctrl |= 1; cmd(0x08 | o.ctrl); break;
      case 'noBlink': o.ctrl &= ~1; cmd(0x08 | o.ctrl); break;
      case 'scrollDisplayLeft': cmd(0x18); break;
      case 'scrollDisplayRight': cmd(0x1c); break;
      case 'leftToRight': o.mode |= 2; cmd(0x04 | o.mode); break;
      case 'rightToLeft': o.mode &= ~2; cmd(0x04 | o.mode); break;
      case 'autoscroll': o.mode |= 1; cmd(0x04 | o.mode); break;
      case 'noAutoscroll': o.mode &= ~1; cmd(0x04 | o.mode); break;
      default: alertOnce('lcdfn:' + m, 'info', `LiquidCrystal.${m}: nu se simulează (pe placa reală rulează).`); dt += 20e-6;
    }
    return dt || 20e-6;
  },
});
function alertOnce(k, nivel, text) { if (sim.ck) sim.ck.alert(k, nivel, text, null); }

// ================================================================ monitor serial
const serOut = $('#serialOut'); let serBuf = '';
function serialWrite(s) { serBuf += s; }
function flushSerial() {
  if (!serBuf) return;
  serOut.textContent += serBuf; serBuf = '';
  if (serOut.textContent.length > 60000) serOut.textContent = serOut.textContent.slice(-40000);
  if ($('#serAuto').checked) serOut.scrollTop = serOut.scrollHeight;
}
$('#serClr').onclick = () => { serOut.textContent = ''; };

// ================================================================ simularea
function startSim() {
  if (sim.running) return;
  if (!sim.ck || sim.dirty) { rebuild(); }
  if (!sim.rt) resetRuntime();
  sim.running = true; sim.last = performance.now();
  $('#bRun').classList.add('active'); hint('Simulare pornită');
}
function pauseSim(why) { sim.running = false; $('#bRun').classList.remove('active'); if (why) hint(why, 4000); updateClock(); renderLive(); }
function stopSim() {
  pauseSim();
  sim.t = 0; sim.ck = null; sim.rt = null; pinState = {}; sim.boot = 0; alertLog.clear(); seenAl.clear();
  for (const i of insts.values()) { delete i.ang; delete i.target; delete i.on; delete i.ctl; delete i._k; if (i.matrix) i.matrix.fill(0); }
  scopeBuf.n = 0; logicBuf.n = 0;
  editor.highlight(null); highlightCode(null);
  renderAll(); renderAlerts(); updateClock(); refreshPropsValues();
}
function resetRuntime() {
  PROG.ensureIds(proj.prog);
  sim.rt = new PROG.Runtime(proj.prog, io); sim.rt.wake = sim.t; sim.boot = sim.t;
  pinState = {};
  if (sim.mcuInst) { for (const p of Object.values(sim.mcuInst.mcu.pins)) Object.assign(p, { mode: 'in', level: 0, wave: null }); if (sim.mcuInst.mcu.matrix) sim.mcuInst.mcu.matrix.fill(0); }
}
function resetMcu(why) {
  if (!sim.ck) return;
  resetRuntime();
  serialWrite('\n--- reset (' + why + ') ---\n');
}
function stepOnce() {
  const h = sim.h, m = sim.mcuInst && sim.mcuInst.mcu;
  let pauza = null;
  if (m && sim.rt) {
    if (m.resetReq) { m.resetReq = false; }
    if (m.off) { if (!m.wasOff) { m.wasOff = true; for (const p of Object.values(m.pins)) Object.assign(p, { mode: 'in', level: 0, wave: null }); pinState = {}; } sim.rt.wake = sim.t + h; }
    else {
      if (m.wasOff) { m.wasOff = false; resetMcu(m.burnt ? 'ars' : 'tensiune revenită'); }
      if (sim.rt.advance(sim.t + h) === 'pauza') pauza = 'Oprit la blocul evidențiat — ⤼ pentru pasul următor, ▶ pentru a continua';
      if (sim.rt.err) { pauza = 'Eroare în program: ' + sim.rt.err; }
    }
  }
  sim.ck.step(h); sim.t = sim.ck.t;
  record();
  return pauza;
}
const seenAl = new Map();
function rangN(n) { return { info: 0, atentie: 1, pericol: 2, ars: 3 }[n] || 0; }
function logAlert(k, a) {
  const old = alertLog.get(k);
  if (old && rangN(old.nivel) > rangN(a.nivel)) return false;
  const isNew = !old || old.nivel !== a.nivel;
  alertLog.set(k, { nivel: a.nivel, text: a.text, owner: a.owner, t: old && !isNew ? old.t : a.t });
  return isNew;
}
function checkAlerts() {
  let stop = null, beep = 0;
  for (const [k, a] of sim.ck.alerts) {
    if (logAlert(k, a)) {
      const r = rangN(a.nivel);
      if (r >= 2 && !seenAl.has(k)) { seenAl.set(k, 1); beep = Math.max(beep, r); if ($('#stopOnDanger').checked) stop = a.text; }
      else if (r === 1 && !seenAl.has(k)) { seenAl.set(k, 1); beep = Math.max(beep, 1); }
    }
  }
  if (beep) sound(beep);
  return stop;
}
let audio = null;
function sound(r) {
  if (!$('#soundOn').checked) return;
  try {
    audio = audio || new AudioContext();
    const o = audio.createOscillator(), g = audio.createGain(); o.connect(g); g.connect(audio.destination);
    o.type = r >= 2 ? 'square' : 'sine'; o.frequency.value = r >= 3 ? 220 : r >= 2 ? 880 : 660;
    g.gain.setValueAtTime(0.07, audio.currentTime); g.gain.exponentialRampToValueAtTime(0.0001, audio.currentTime + (r >= 2 ? 0.45 : 0.15));
    if (r >= 2) o.frequency.setValueAtTime(620, audio.currentTime + 0.15);
    o.start(); o.stop(audio.currentTime + 0.5);
  } catch (e) { /* fara sunet */ }
}
let buzzOsc = null;
function buzzerSound(on) {
  if (!$('#soundOn').checked) on = false;
  try {
    if (on && !buzzOsc) { audio = audio || new AudioContext(); buzzOsc = audio.createOscillator(); const g = audio.createGain(); g.gain.value = 0.03; buzzOsc.frequency.value = 2300; buzzOsc.connect(g); g.connect(audio.destination); buzzOsc.start(); }
    if (!on && buzzOsc) { buzzOsc.stop(); buzzOsc = null; }
  } catch (e) { /* */ }
}

let flTimer = 0;
function loop(now) {
  requestAnimationFrame(loop);
  if (sim.running) {
    const real = Math.min(0.05, (now - sim.last) / 1000); sim.last = now;
    const target = sim.t + real * sim.speed, t0 = performance.now();
    let why = null, n = 0;
    while (sim.t < target - 1e-9) {
      why = stepOnce(); n++;
      if (n % 20 === 0 || why) { const s = checkAlerts(); if (s && !why) why = '⚠ ' + s; }
      if (why) break;
      if (performance.now() - t0 > 15) break;
    }
    const s = checkAlerts(); if (s && !why) why = '⚠ ' + s;
    sim.rate = real > 0 ? Math.min(1, (sim.t - (target - real * sim.speed)) / (real * sim.speed)) : 1;
    if (why) { pauseSim(why); if (sim.rt && sim.rt.cur) { editor.highlight(sim.rt.cur); highlightCode(sim.rt.cur); } }
    if (now - flTimer > 250) { flTimer = now; floatingCheck(); }
    renderLive(); updateClock(); flushSerial(); drawScope(); drawLogic(); renderAlerts(); refreshPropsValues(); if ($('#mmMode').value === 'V') measure();
  }
}
function updateClock() {
  $('#simT').textContent = sim.t.toFixed(3) + ' s';
  $('#simRate').textContent = !sim.running ? (sim.ck ? 'pauză' : 'oprită') : sim.rate < 0.95 ? 'mai lent decât realul ×' + (sim.rate * sim.speed).toFixed(2) : 'timp real ×' + sim.speed;
}
function floatingCheck() {
  if (!sim.ck) return;
  const fl = sim.ck.floatingNodes();
  if (sim.mcuInst) for (const p of Object.values(sim.mcuInst.mcu.pins)) {
    if (p.mode === 'in' && p.readAt != null && sim.t - p.readAt < 1 && fl.has(p.t[0]))
      sim.ck.alert('fl:' + p.name, 'atentie', `Pinul ${p.name} e citit, dar e „în aer” (flotant): citirea e aleatoare. Folosește INTRARE cu pull-up sau o rezistență de 10 kΩ spre GND/5V.`, p);
  }
  for (const inst of insts.values()) for (const c of inst.inputsToCheck || []) if (fl.has(c.n)) sim.ck.alert('fl:' + inst.id + c.lab, 'atentie', `${inst.nume}: ${c.lab} e neconectată (în aer). La CMOS asta dă stări aleatoare și consum mărit.`, { owner: inst.id });
}

// valori animate pe componente
function renderLive() {
  if (!sim.ck) return;
  let buzz = false;
  for (const part of proj.parts) {
    const d = PARTS[part.type], inst = insts.get(part.id), g = lParts.querySelector(`[data-id="${part.id}"]`);
    if (!g || !inst) continue;
    if (d.live) try { d.live(inst, g, sim.ck, sim); } catch (e) { console.error(e); }
    if (part.type === 'buzzer' && inst.on && sim.running) buzz = true;
  }
  buzzerSound(buzz);
  // fire: animatie de curent pe firele care duc curent semnificativ (estimat din tensiunea retelei fata de GND)
  renderOverlay();
}
function renderOverlay() {
  lOver.innerHTML = '';
  // insigne de avertizare pe componente
  const worst = new Map();
  for (const a of alertLog.values()) { if (!a.owner) continue; const w = worst.get(a.owner); if (!w || rangN(a.nivel) > rangN(w)) worst.set(a.owner, a.nivel); }
  for (const [id, nivel] of worst) {
    const part = partById(id); if (!part) continue;
    const d = PARTS[part.type];
    const g = svgEl('g', { class: 'badge ' + nivel, transform: `translate(${part.x + d.w + 4} ${part.y - 6})` });
    g.innerHTML = `<circle r="9"/><text text-anchor="middle" y="4">${nivel === 'ars' ? '✕' : '!'}</text>`;
    lOver.appendChild(g);
  }
  // sondele multimetrului si ale osciloscopului
  const mark = (ref, col, t) => { if (!ref || !partById(ref.part)) return; const [x, y] = pinPos(ref); const g = svgEl('g', { class: 'probe-m', transform: `translate(${x} ${y})` }); g.innerHTML = `<circle r="7" fill="none" stroke="${col}" stroke-width="2.5"/><text x="9" y="-8" fill="${col}" font-size="10" font-weight="700">${t}</text>`; lOver.appendChild(g); };
  mark(ui.mmR, '#ff4a5a', 'V+'); mark(ui.mmB, '#c8d0d8', 'V−'); mark(ui.ch[0], '#ffe14d', 'CH1'); mark(ui.ch[1], '#3dfcff', 'CH2');
  if (ui.wiring) for (const c of lParts.querySelectorAll('.pin')) c.classList.add('hl'); else for (const c of lParts.querySelectorAll('.pin.hl')) c.classList.remove('hl');
}

// ================================================================ alerte (panoul VERIFICARE ELECTRICA)
let staticAl = [];
function staticCheck() {
  staticAl = [];
  const ck = (() => { try { return buildCircuit({ ohm: true }); } catch (e) { return null; } })();
  if (!ck) return;
  const nm = ck.nodeMap;
  const partsOnNode = (n) => proj.parts.filter((p) => PARTS[p.type].pins.some((q) => nm[p.id + ':' + q.n] === n));
  for (const p of proj.parts) {
    if (p.type === 'led') {
      const a = nm[p.id + ':A'], k = nm[p.id + ':K'];
      const on = (n) => partsOnNode(n).filter((q) => q.id !== p.id);
      const src = on(a).some((q) => isBoard(q.type) || PARTS[q.type].cat === 'Alimentare');
      const resistorish = on(a).concat(on(k)).some((q) => ['rezistor', 'pot', 'bjt', 'mosfet', 'ldr', 'ntc'].includes(q.type) || PARTS[q.type].dip);
      if (src && k === 0 && !resistorish) staticAl.push({ nivel: 'atentie', owner: p.id, text: `${p.name}: legat direct la sursă/pin și GND, fără rezistență în serie — se va arde. Pune 220-330 Ω.` });
    }
    if (PARTS[p.type].dip) {
      const vcc = p.type === 'NE555' ? 'VCC' : p.type === 'LM358' ? 'VCC' : 'VCC';
      const pinsCon = connectedPins();
      if (!pinsCon.has(p.id + ':' + vcc) || !pinsCon.has(p.id + ':GND')) staticAl.push({ nivel: 'info', owner: p.id, text: `${p.name}: leagă pinii de alimentare VCC și GND, altfel circuitul nu funcționează.` });
    }
  }
  const hasUno = !!boardPart();
  if (!hasUno && proj.parts.length) staticAl.push({ nivel: 'info', text: 'Montajul nu are placă Arduino — se simulează doar partea electrică.' });
  renderAlerts();
}
let lastAlHtml = '';
function renderAlerts() {
  const box = $('#alerts');
  const list = [...alertLog.entries()].map(([k, a]) => a).concat(staticAl.map((a) => Object.assign({ t: null }, a)));
  list.sort((a, b) => rangN(b.nivel) - rangN(a.nivel));
  const ic = { info: 'ℹ', atentie: '⚠', pericol: '⛔', ars: '🔥' };
  const nb = list.filter((a) => rangN(a.nivel) >= 1).length;
  const b = $('#nAl'); b.textContent = list.length; b.classList.toggle('bad', list.some((a) => rangN(a.nivel) >= 2));
  const html = list.length ? list.map((a) => `<div class="al ${a.nivel}" data-owner="${a.owner || ''}"><span class="ic">${ic[a.nivel]}</span><span class="t">${a.t != null ? a.t.toFixed(3) + ' s' : 'montaj'}</span><span>${PART_UTIL.esc(a.text)}</span></div>`).join('')
    : `<div class="al-ok">✓ Nicio problemă electrică detectată${sim.ck ? '' : ' (verificarea completă rulează în timpul simulării)'}.</div>`;
  if (html !== lastAlHtml) { box.innerHTML = html; lastAlHtml = html; }
  void nb;
}
$('#alerts').addEventListener('click', (e) => { const a = e.target.closest('.al'); if (a && a.dataset.owner && partById(a.dataset.owner)) { setView('build'); select({ kind: 'part', id: a.dataset.owner }); } });

// ================================================================ multimetru
function setProbe(which, ref) {
  if (which === 'R') ui.mmR = ref; else if (which === 'B') ui.mmB = ref; else if (which === 'c1') ui.ch[0] = ref; else if (which === 'c2') ui.ch[1] = ref;
  ui.probe = null; for (const b of $$('.probe,.ch')) b.classList.remove('arm');
  $('#ch1').textContent = 'CH1: ' + refName(ui.ch[0]); $('#ch2').textContent = 'CH2: ' + refName(ui.ch[1]);
  $('#hint').classList.remove('on'); renderOverlay(); measure(); scopeBuf.n = 0; save();
}
function refName(r) { if (!r) return '—'; const p = partById(r.part); return p ? p.name + '.' + (pinLocal(p.type, r.pin) || {}).n : '—'; }
function armProbe(which, btn) { ui.probe = which; for (const b of $$('.probe,.ch')) b.classList.remove('arm'); btn.classList.add('arm'); setView('build'); hint('Click pe pinul unde pui sonda', 0); }
$('#mmRed').onclick = (e) => armProbe('R', e.currentTarget); $('#mmBlk').onclick = (e) => armProbe('B', e.currentTarget);
$('#ch1').onclick = (e) => armProbe('c1', e.currentTarget); $('#ch2').onclick = (e) => armProbe('c2', e.currentTarget);
$('#mmMode').onchange = measure;
function measure() {
  const mode = $('#mmMode').value, out = $('#mmVal'), unit = $('#mmUnit'), info = $('#mmInfo');
  if (!ui.mmR) { out.textContent = '—.——'; unit.textContent = mode === 'V' ? 'V' : 'Ω'; info.textContent = 'Pune sonda + pe un pin (sonda − implicit pe GND).'; return; }
  info.textContent = refName(ui.mmR) + '  →  ' + (ui.mmB ? refName(ui.mmB) : 'GND');
  if (mode === 'V') {
    unit.textContent = 'V';
    if (!sim.ck) { out.textContent = '—.——'; return; }
    const a = nodeOf(ui.mmR.part, ui.mmR.pin), b = ui.mmB ? nodeOf(ui.mmB.part, ui.mmB.pin) : 0;
    out.textContent = a == null ? '—' : (sim.ck.V[a] - sim.ck.V[b]).toFixed(3);
  } else {
    unit.textContent = 'Ω';
    const { ck, nodeMap } = buildCircuit({ ohm: true });
    const a = nodeMap[ui.mmR.part + ':' + ui.mmR.pin], b = ui.mmB ? nodeMap[ui.mmB.part + ':' + ui.mmB.pin] : 0;
    for (const e of ck.els) { if (e instanceof SIM.VSource) e.E = 0; if (e.hiz !== undefined) e.hiz = true; if (e.mcu) e.mcu.off = true; }
    const src = ck.add(new SIM.VSource(a, b, 0.2, 1));
    if (!ck.dc()) { out.textContent = 'ERR'; return; }
    const I = src.current(ck.V), Vr = ck.V[a] - ck.V[b];
    out.textContent = I < 1e-10 ? 'OL' : fmt(Vr / I, '').trim();
    info.textContent += sim.running ? '  (măsurat cu sursele oprite)' : '';
  }
}

// ================================================================ osciloscop si analizor logic
const SCN = 200000;
const scopeBuf = { t: new Float64Array(SCN), a: new Float32Array(SCN), b: new Float32Array(SCN), n: 0, i: 0 };
const logicBuf = { t: new Float64Array(SCN), v: new Uint32Array(SCN), n: 0, i: 0 };
const LPINS = ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D8', 'D9', 'D10', 'D11', 'D12', 'D13', 'A0', 'A1', 'A2', 'A3', 'A4', 'A5'];
function record() {
  const V = sim.ck.V;
  const na = ui.ch[0] ? nodeOf(ui.ch[0].part, ui.ch[0].pin) : null, nb = ui.ch[1] ? nodeOf(ui.ch[1].part, ui.ch[1].pin) : null;
  const i = scopeBuf.i; scopeBuf.t[i] = sim.t; scopeBuf.a[i] = na != null ? V[na] : NaN; scopeBuf.b[i] = nb != null ? V[nb] : NaN;
  scopeBuf.i = (i + 1) % SCN; scopeBuf.n = Math.min(SCN, scopeBuf.n + 1);
  if (sim.mcuInst) {
    const pins = sim.mcuInst.mcu.pins, vcc = V[sim.mcuInst.mcu.vcc] || 5; let w = 0;
    LPINS.forEach((n, k) => { const p = pins[n]; if (p && V[p.t[0]] > vcc * 0.5) w |= 1 << k; });
    const j = logicBuf.i; logicBuf.t[j] = sim.t; logicBuf.v[j] = w; logicBuf.i = (j + 1) % SCN; logicBuf.n = Math.min(SCN, logicBuf.n + 1);
  }
}
function canvasFit(c) { const r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1; if (c.width !== Math.round(r.width * dpr) || c.height !== Math.round(r.height * dpr)) { c.width = Math.round(r.width * dpr); c.height = Math.round(r.height * dpr); } const x = c.getContext('2d'); x.setTransform(dpr, 0, 0, dpr, 0, 0); return [x, r.width, r.height]; }
function drawScope() {
  if ($('#d-scope').classList.contains('hidden')) return;
  const c = $('#scope'); const [x, W, H] = canvasFit(c);
  x.fillStyle = '#020a06'; x.fillRect(0, 0, W, H);
  x.strokeStyle = '#0d3320'; x.lineWidth = 1;
  for (let i = 0; i <= 10; i++) { x.beginPath(); x.moveTo(i * W / 10, 0); x.lineTo(i * W / 10, H); x.stroke(); }
  for (let i = 0; i <= 8; i++) { x.beginPath(); x.moveTo(0, i * H / 8); x.lineTo(W, i * H / 8); x.stroke(); }
  x.strokeStyle = '#1d6b44'; x.beginPath(); x.moveTo(0, H - H / 8); x.lineTo(W, H - H / 8); x.stroke();
  const td = +$('#tdiv').value, vd = +$('#vdiv').value, win = td * 10;
  if (!scopeBuf.n) return;
  const last = (scopeBuf.i - 1 + SCN) % SCN, tEnd = scopeBuf.t[last];
  // declansare pe frontul crescator al CH1 (pentru semnale periodice)
  let t1 = tEnd;
  const idx = (k) => (scopeBuf.i - 1 - k + 2 * SCN) % SCN;
  let mn = Infinity, mx = -Infinity;
  for (let k = 0; k < scopeBuf.n; k++) { const j = idx(k); if (scopeBuf.t[j] < tEnd - 2 * win) break; const v = scopeBuf.a[j]; if (v < mn) mn = v; if (v > mx) mx = v; }
  if (isFinite(mn) && mx - mn > 0.2) {
    const lvl = (mn + mx) / 2;
    for (let k = 1; k < scopeBuf.n; k++) { const j = idx(k), jn = idx(k - 1); if (scopeBuf.t[j] < tEnd - 2 * win) break; if (scopeBuf.t[j] > tEnd - win / 2) continue; if (scopeBuf.a[j] < lvl && scopeBuf.a[jn] >= lvl) { t1 = scopeBuf.t[jn] + win / 2; break; } }
  }
  const t0 = t1 - win;
  const plot = (arr, col) => {
    x.strokeStyle = col; x.lineWidth = 1.8; x.shadowColor = col; x.shadowBlur = 6; x.beginPath(); let st = false;
    for (let k = 0; k < scopeBuf.n; k++) {
      const j = idx(k), t = scopeBuf.t[j]; if (t < t0) break; if (t > t1) continue;
      const v = arr[j]; if (isNaN(v)) { st = false; continue; }
      const px = (t - t0) / win * W, py = H - H / 8 - v / vd * H / 8;
      if (!st) { x.moveTo(px, py); st = true; } else x.lineTo(px, py);
    }
    x.stroke(); x.shadowBlur = 0;
  };
  if (ui.ch[0]) plot(scopeBuf.a, '#ffe14d'); if (ui.ch[1]) plot(scopeBuf.b, '#3dfcff');
  // masuratori pe CH1
  if (ui.ch[0] && isFinite(mn)) {
    let sum = 0, cnt = 0, ups = [], hi = 0; const lvl = (mn + mx) / 2;
    for (let k = scopeBuf.n - 1; k >= 0; k--) { const j = idx(k), t = scopeBuf.t[j]; if (t < t0 || t > t1) continue; const v = scopeBuf.a[j]; sum += v; cnt++; if (v > lvl) hi++; }
    for (let k = 1; k < scopeBuf.n; k++) { const j = idx(k), jn = idx(k - 1); if (scopeBuf.t[j] < tEnd - 2 * win) break; if (scopeBuf.a[j] < lvl && scopeBuf.a[jn] >= lvl) ups.push(scopeBuf.t[jn]); }
    const f = ups.length > 2 ? (ups.length - 1) / (ups[0] - ups[ups.length - 1]) : 0;
    $('#scopeMeas').textContent = `CH1: min ${mn.toFixed(2)} V, max ${mx.toFixed(2)} V, medie ${(sum / (cnt || 1)).toFixed(2)} V` + (f && mx - mn > 0.2 ? `, ${f.toFixed(f < 10 ? 2 : 0)} Hz, factor de umplere ${Math.round(hi / cnt * 100)}%` : '');
  }
  x.fillStyle = '#3d8b62'; x.font = '11px Consolas'; x.fillText(`${td * 1000} ms/div   ${vd} V/div`, 8, 14);
}
function drawLogic() {
  if ($('#d-logic').classList.contains('hidden')) return;
  const c = $('#logic'); const [x, W, H] = canvasFit(c);
  x.fillStyle = '#03070d'; x.fillRect(0, 0, W, H);
  if (!sim.mcuInst || !logicBuf.n) { x.fillStyle = '#4a6a88'; x.font = '12px Bahnschrift'; x.fillText('Pornește simularea: aici apar pinii folosiți de program (ieșiri și intrări citite).', 16, 24); return; }
  const pins = sim.mcuInst.mcu.pins;
  const lanes = LPINS.map((n, k) => [n, k]).filter(([n]) => pins[n] && (pins[n].mode === 'out' || pins[n].readAt != null));
  const win = +$('#tdiv').value * 10, last = (logicBuf.i - 1 + SCN) % SCN, t1 = logicBuf.t[last], t0 = t1 - win;
  const lh = Math.min(28, (H - 10) / Math.max(1, lanes.length)), L = 50;
  lanes.forEach(([n, k], li) => {
    const y = 6 + li * lh, top = y + 4, bot = y + lh - 6;
    x.fillStyle = '#7fb6e0'; x.font = '11px Consolas'; x.fillText(n, 8, y + lh / 2 + 3);
    x.strokeStyle = ['#00e5ff', '#7dff6a', '#ffd21f', '#ff2bd6', '#ff8a14'][li % 5]; x.lineWidth = 1.5; x.beginPath();
    let first = true;
    for (let q = logicBuf.n - 1; q >= 0; q--) {
      const j = (logicBuf.i - 1 - q + 2 * SCN) % SCN, t = logicBuf.t[j]; if (t < t0) continue;
      const px = L + (t - t0) / win * (W - L - 10), py = (logicBuf.v[j] >> k) & 1 ? top : bot;
      if (first) { x.moveTo(px, py); first = false; } else { x.lineTo(px, x._py ?? py); x.lineTo(px, py); }
      x._py = py;
    }
    x.stroke(); x._py = undefined;
  });
  x.fillStyle = '#3d5a76'; x.fillText(`fereastră ${(win * 1000).toFixed(0)} ms`, W - 120, H - 6);
}

// ================================================================ programare (blocuri + cod)
const editor = new PROG.Editor($('#palette'), $('#blocks'), proj.prog, () => { regenCode(); save(); });
function regenCode() {
  PROG.ensureIds(proj.prog);
  const g = PROG.genCpp(proj.prog); sim.lineOf = g.lineOf;
  $('#cppLive').innerHTML = hlCode(g.code);
  if (!$('#codeManual').checked) { $('#codeEd').value = g.code; syncCode(); }
}
const KW = /\b(void|if|else|for|while|return|long|int|float|bool|byte|unsigned|const|char|true|false|HIGH|LOW|OUTPUT|INPUT|INPUT_PULLUP|MSBFIRST)\b/g;
function hlLine(l) {
  const e = PART_UTIL.esc(l);
  if (/^\s*\/\//.test(l)) return `<span class="c">${e}</span>`;
  if (/^\s*#/.test(l)) return `<span class="pp">${e}</span>`;
  let out = e.replace(/(&quot;.*?&quot;)/g, '<span class="s">$1</span>');
  out = out.replace(/(\/\/.*)$/, '<span class="c">$1</span>');
  out = out.replace(/\b(\d+(\.\d+)?)\b/g, '<span class="n">$1</span>');
  out = out.replace(KW, '<span class="k">$1</span>');
  out = out.replace(/\b(pinMode|digitalWrite|digitalRead|analogWrite|analogRead|delay|delayMicroseconds|millis|tone|noTone|map|random|randomSeed|pulseIn|shiftOut|Serial|begin|println|print|attach|write|Servo|setup|loop)\b/g, '<span class="fn">$1</span>');
  return out;
}
function hlCode(code, errLines, cur) { return code.split('\n').map((l, i) => `<span class="ln${errLines && errLines.has(i + 1) ? ' err' : ''}${cur === i + 1 ? ' cur' : ''}">${hlLine(l) || ' '}</span>`).join(''); }
let codeErrLines = null, codeCur = null;
function syncCode() { const ed = $('#codeEd'); $('#codeHl').innerHTML = hlCode(ed.value, codeErrLines, codeCur); ed.style.height = $('#codeHl').scrollHeight + 'px'; }
$('#codeEd').addEventListener('input', () => { if (!$('#codeManual').checked) { $('#codeManual').checked = true; toast('Codul e acum editat manual: se folosește la încărcare pe placă. Simularea rulează în continuare blocurile.'); } codeErrLines = null; syncCode(); save(); });
$('#codeEd').addEventListener('keydown', (e) => { if (e.key === 'Tab') { e.preventDefault(); const t = e.target, s = t.selectionStart; t.value = t.value.slice(0, s) + '  ' + t.value.slice(t.selectionEnd); t.selectionStart = t.selectionEnd = s + 2; syncCode(); } });
$('#codeManual').onchange = () => { if (!$('#codeManual').checked) { codeErrLines = null; regenCode(); } save(); };
$('#bCopy').onclick = () => { navigator.clipboard.writeText(PROG.genCpp(proj.prog).code); toast('Cod copiat.'); };
function highlightCode(s) {
  codeCur = s && sim.lineOf ? sim.lineOf[s.id] : null;
  if (!$('#codeManual').checked) syncCode();
  const g = PROG.genCpp(proj.prog); $('#cppLive').innerHTML = hlCode(g.code, null, codeCur);
}
function currentCode() { return $('#codeManual').checked ? $('#codeEd').value : PROG.genCpp(proj.prog).code; }

// ================================================================ vederi, dock
function setView(v) {
  ui.view = v;
  for (const t of $$('.tab')) t.classList.toggle('on', t.dataset.view === v);
  $('#buildView').classList.toggle('hidden', v !== 'build'); $('#progView').classList.toggle('hidden', v !== 'prog'); $('#codeView').classList.toggle('hidden', v !== 'code');
  $('#lib').classList.toggle('hidden', v === 'prog'); $('#libSearch').classList.toggle('hidden', v === 'prog'); $('#palette').classList.toggle('hidden', v !== 'prog');
  $('#left .pane-h').textContent = v === 'prog' ? 'BLOCURI — trage în program' : 'BIBLIOTECĂ COMPONENTE';
  if (v === 'code') syncCode();
}
for (const t of $$('.tab')) t.onclick = () => setView(t.dataset.view);
for (const t of $$('.dt')) t.onclick = () => { for (const x of $$('.dt')) x.classList.toggle('on', x === t); for (const p of $$('.dpane')) p.classList.toggle('hidden', p.id !== 'd-' + t.dataset.dock); drawScope(); drawLogic(); };
$('#tdiv').onchange = () => { drawScope(); drawLogic(); }; $('#vdiv').onchange = drawScope;

// ================================================================ bara de simulare
$('#bRun').onclick = () => startSim();
$('#bPause').onclick = () => pauseSim('Pauză');
$('#bStop').onclick = () => stopSim();
$('#bStep').onclick = () => {
  if (!sim.ck || sim.dirty) rebuild();
  if (!sim.rt) resetRuntime();
  sim.rt.stepping = true; setView(ui.view === 'build' ? 'prog' : ui.view);
  // ruleaza pana la urmatorul bloc (max 30 s de timp simulat)
  const tlim = sim.t + 30; let why = null;
  while (!why && sim.t < tlim) { why = stepOnce(); }
  checkAlerts(); renderLive(); updateClock(); flushSerial(); renderAlerts(); refreshPropsValues(); drawScope(); drawLogic();
  if (sim.rt.cur) { editor.highlight(sim.rt.cur); highlightCode(sim.rt.cur); }
  pauseSim(why ? 'Pas cu pas: blocul evidențiat urmează să se execute' : null);
};
$('#speed').onchange = (e) => { sim.speed = +e.target.value; };

// ================================================================ tastatura
window.addEventListener('keydown', (e) => {
  if (e.target.closest('input,textarea,select')) return;
  if (e.key === 'Escape') { ui.wiring = null; ui.probe = null; for (const b of $$('.probe,.ch')) b.classList.remove('arm'); $('#hint').classList.remove('on'); renderWires(); renderOverlay(); }
  else if (e.key === 'Delete' || e.key === 'Backspace') deleteSel();
  else if (e.key === 'r' || e.key === 'R') rotateSel();
  else if (e.key === 'z' && e.ctrlKey) undo();
  else if (e.key === 's' && e.ctrlKey) { e.preventDefault(); saveFile(false); }
  else if (e.key === 'F5') { e.preventDefault(); if (e.shiftKey) stopSim(); else startSim(); }
  else if (e.key === 'F6') { e.preventDefault(); pauseSim('Pauză'); }
  else if (e.key === 'F10') { e.preventDefault(); $('#bStep').click(); }
  else if (ui.sel && ui.sel.kind === 'part' && e.key.startsWith('Arrow')) { const p = partById(ui.sel.id); const d = { ArrowLeft: [-10, 0], ArrowRight: [10, 0], ArrowUp: [0, -10], ArrowDown: [0, 10] }[e.key]; p.x += d[0]; p.y += d[1]; renderAll(); save(); e.preventDefault(); }
});

// ================================================================ salvare / incarcare / exemple
let saveT = null;
function save() {
  clearTimeout(saveT);
  saveT = setTimeout(() => {
    const o = projJSON();
    try { localStorage.setItem('nova-auto', o); } catch (e) { /* */ }
    if (API) api('/api/auto', o).catch(() => {});
  }, 400);
}
function projJSON() { return JSON.stringify({ ...proj, view: { zoom: ui.zoom, px: ui.px, py: ui.py }, probes: { mmR: ui.mmR, mmB: ui.mmB, ch: ui.ch }, manualCode: $('#codeManual').checked ? $('#codeEd').value : null }); }
function loadProj(o, keepView) {
  stopSim();
  proj = Object.assign(newProject(), o); proj.prog = PROG.ensureIds(proj.prog || PROG.emptyProg());
  if (!proj.nextId) proj.nextId = 1 + Math.max(0, ...proj.parts.map((p) => +p.id.slice(1) || 0), ...proj.wires.map((w) => +w.id.slice(1) || 0));
  insts.clear(); undoStack.length = 0; ui.sel = null;
  ui.mmR = o.probes ? o.probes.mmR : null; ui.mmB = o.probes ? o.probes.mmB : null; ui.ch = o.probes ? o.probes.ch : [null, null];
  $('#ch1').textContent = 'CH1: ' + refName(ui.ch[0]); $('#ch2').textContent = 'CH2: ' + refName(ui.ch[1]);
  $('#codeManual').checked = !!o.manualCode; if (o.manualCode) $('#codeEd').value = o.manualCode;
  editor.setProg(proj.prog); regenCode();
  renderAll(); refreshProps(); staticCheck();
  if (o.view && keepView) { ui.zoom = o.view.zoom; ui.px = o.view.px; ui.py = o.view.py; applyView(); } else setTimeout(fitView, 30);
}
async function saveFile(asNew) {
  const data = projJSON();
  if (API) {
    const r = await api('/api/salveaza', JSON.stringify({ nume: asNew ? null : fileName, date: data }));
    if (r.fisier) { fileName = r.fisier; toast('Salvat: ' + r.fisier); } else if (r.eroare) toast(r.eroare, true);
    return;
  }
  const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([data], { type: 'application/json' })); a.download = 'proiect.nova'; a.click();
}
async function openFile() {
  if (API) { const r = await api('/api/deschide', '{}'); if (r.date) { fileName = r.fisier; loadProj(JSON.parse(r.date)); toast('Deschis: ' + r.fisier); } else if (r.eroare) toast(r.eroare, true); return; }
  $('#fileIn').click();
}
$('#fileIn').onchange = async (e) => { const f = e.target.files[0]; if (!f) return; try { loadProj(JSON.parse(await f.text())); } catch (er) { toast('Fișier invalid.', true); } e.target.value = ''; };
$('#bMenu').onclick = (e) => { e.stopPropagation(); $('#menu').classList.toggle('hidden'); };
document.addEventListener('click', (e) => { if (!e.target.closest('#menu')) $('#menu').classList.add('hidden'); });
$('#menu').onclick = (e) => {
  const c = e.target.dataset.cmd; if (!c) return; $('#menu').classList.add('hidden');
  if (c === 'nou') { if (confirm('Începi un proiect nou? Montajul curent se pierde dacă nu e salvat.')) { fileName = null; loadProj(newProject()); } }
  else if (c === 'deschide') openFile();
  else if (c === 'salveaza') saveFile(false);
  else if (c === 'salveazaCa') saveFile(true);
  else if (c.startsWith('ex:')) { fileName = null; loadProj(EXEMPLE[c.slice(3)]()); setView('build'); toast('Exemplu încărcat — apasă ▶ pentru simulare.'); }
  else if (c === 'exportIno') { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([currentCode()], { type: 'text/plain' })); a.download = 'program.ino'; a.click(); }
  else if (c === 'exportPng') exportPng();
};
function exportPng() {
  let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
  for (const p of proj.parts) { const d = PARTS[p.type]; x0 = Math.min(x0, p.x - 20); y0 = Math.min(y0, p.y - 30); x1 = Math.max(x1, p.x + Math.max(d.w, d.h) + 20); y1 = Math.max(y1, p.y + Math.max(d.w, d.h) + 40); }
  if (!isFinite(x0)) return;
  const css = [...document.styleSheets].map((s) => { try { return [...s.cssRules].map((r) => r.cssText).join('\n'); } catch (e) { return ''; } }).join('\n');
  const clone = svg.cloneNode(true); clone.querySelector('#vp').setAttribute('transform', `translate(${-x0} ${-y0})`); clone.querySelector('#lOver').innerHTML = '';
  clone.setAttribute('width', x1 - x0); clone.setAttribute('height', y1 - y0); clone.setAttribute('xmlns', NS);
  const st = document.createElementNS(NS, 'style'); st.textContent = css; clone.insertBefore(st, clone.firstChild);
  const img = new Image(); const url = URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(clone)], { type: 'image/svg+xml' }));
  img.onload = () => { const c = document.createElement('canvas'); c.width = (x1 - x0) * 2; c.height = (y1 - y0) * 2; const g = c.getContext('2d'); g.fillStyle = '#03060c'; g.fillRect(0, 0, c.width, c.height); g.scale(2, 2); g.drawImage(img, 0, 0); const a = document.createElement('a'); a.href = c.toDataURL('image/png'); a.download = 'montaj.png'; a.click(); };
  img.src = url;
}

// exemple: pozitii in coordonate de montaj; Uno la (0, 200) => pinii de sus la y=220, cei de jos la y=500
const UX = (n) => ({ AREF: 150, GND1: 170, D13: 190, D12: 210, D11: 230, D10: 250, D9: 270, D8: 290, D7: 330, D6: 350, D5: 370, D4: 390, D3: 410, D2: 430, D1: 450, D0: 470 }[n]);
function ex(parts, wires, prog) {
  const o = newProject(); let k = 1;
  const ids = {};
  for (const [nm, type, x, y, p, rot] of parts) { const d = PARTS[type]; const q = { id: 'p' + k++, type, x, y, rot: rot || 0, name: nm, p: {} }; for (const pr of d.params) q.p[pr.k] = pr.def; Object.assign(q.p, p || {}); ids[nm] = q.id; o.parts.push(q); }
  for (const [a, b, col, pts] of wires) { const [pa, qa] = a.split('.'), [pb, qb] = b.split('.'); o.wires.push({ id: 'w' + k++, a: { part: ids[pa], pin: qa }, b: { part: ids[pb], pin: qb }, pts: pts || [], col: col || '#00e5ff' }); }
  o.prog = PROG.ensureIds(prog); o.nextId = k; return o;
}
const S_ = (k, o) => Object.assign({ k }, o);
const HL = (v) => ({ e: 'hl', v }), NUM = (v) => ({ e: 'num', v });
const EXEMPLE = {
  blink: () => ex([['UNO', 'uno', 0, 200], ['R1', 'rezistor', 150, 60, { R: 220 }], ['LED1', 'led', 280, 20, { culoare: 'rosu' }]],
    [['UNO.D13', 'R1.1', '#00e5ff'], ['R1.2', 'LED1.A', '#ffd21f'], ['LED1.K', 'UNO.GND1', '#3a4652', [[310, 140], [170, 140]]]],
    { vars: [], setup: [], loop: [S_('dwrite', { pin: 'D13', v: HL(1) }), S_('delay', { ms: NUM(500) }), S_('dwrite', { pin: 'D13', v: HL(0) }), S_('delay', { ms: NUM(500) })] }),
  buton: () => ex([['UNO', 'uno', 0, 200], ['R1', 'rezistor', 150, 60, { R: 220 }], ['LED1', 'led', 280, 20, { culoare: 'verde' }], ['SW1', 'buton', 420, 70]],
    [['UNO.D13', 'R1.1'], ['R1.2', 'LED1.A', '#ffd21f'], ['LED1.K', 'UNO.GND1', '#3a4652', [[310, 140], [170, 140]]], ['UNO.D2', 'SW1.1', '#38ff6a'], ['SW1.4', 'UNO.GND1', '#3a4652', [[490, 110], [490, 160], [180, 160]]]],
    { vars: [], setup: [S_('mode', { pin: 'D2', m: 'INPUT_PULLUP' })], loop: [S_('if', { c: { e: 'cmp', op: '==', a: { e: 'dread', pin: 'D2' }, b: HL(0) }, body: [S_('dwrite', { pin: 'D13', v: HL(1) })], els: [S_('dwrite', { pin: 'D13', v: HL(0) })] })] }),
  pwm: () => ex([['UNO', 'uno', 0, 200], ['R1', 'rezistor', 230, 60, { R: 330 }], ['LED1', 'led', 360, 20, { culoare: 'albastru' }], ['RV1', 'pot', 310, 580]],
    [['UNO.D9', 'R1.1'], ['R1.2', 'LED1.A', '#ffd21f'], ['LED1.K', 'UNO.GND1', '#3a4652', [[390, 140], [170, 140]]], ['RV1.A', 'UNO.5V', '#ff3b3b'], ['RV1.W', 'UNO.A0', '#38ff6a'], ['RV1.B', 'UNO.GND2', '#3a4652']],
    { vars: ['lum'], setup: [], loop: [S_('set', { n: 'lum', v: { e: 'map', x: { e: 'aread', pin: 'A0' }, a1: NUM(0), b1: NUM(1023), a2: NUM(0), b2: NUM(255) } }), S_('awrite', { pin: 'D9', v: { e: 'var', n: 'lum' } }), S_('print', { v: { e: 'var', n: 'lum' }, nl: true }), S_('delay', { ms: NUM(50) })] }),
  lumina: () => ex([['UNO', 'uno', 0, 200], ['R1', 'rezistor', 150, 60, { R: 220 }], ['LED1', 'led', 280, 20, { culoare: 'alb' }], ['LDR1', 'ldr', 300, 580, { lux: 300 }], ['R2', 'rezistor', 360, 640, { R: 10000 }]],
    [['UNO.D13', 'R1.1'], ['R1.2', 'LED1.A', '#ffd21f'], ['LED1.K', 'UNO.GND1', '#3a4652', [[310, 140], [170, 140]]], ['LDR1.1', 'UNO.5V', '#ff3b3b'], ['LDR1.2', 'UNO.A0', '#38ff6a'], ['R2.1', 'LDR1.2', '#38ff6a'], ['R2.2', 'UNO.GND2', '#3a4652', [[440, 690], [250, 690]]]],
    { vars: ['lumina'], setup: [], loop: [S_('set', { n: 'lumina', v: { e: 'aread', pin: 'A0' } }), S_('print', { v: { e: 'var', n: 'lumina' }, nl: true }), S_('if', { c: { e: 'cmp', op: '<', a: { e: 'var', n: 'lumina' }, b: NUM(500) }, body: [S_('dwrite', { pin: 'D13', v: HL(1) })], els: [S_('dwrite', { pin: 'D13', v: HL(0) })] }), S_('delay', { ms: NUM(200) })] }),
  releu: () => ex([['UNO', 'uno', 0, 200], ['R1', 'rezistor', 300, 80, { R: 1000 }], ['Q1', 'bjt', 420, 60], ['K1', 'releu', 560, 40], ['D1', 'dioda', 560, -40, { tip: '1N4007' }], ['R2', 'rezistor', 720, 160, { R: 330 }], ['LED1', 'led', 840, 140, { culoare: 'rosu' }]],
    [['UNO.D7', 'R1.1'], ['R1.2', 'Q1.B', '#ffd21f'], ['Q1.E', 'UNO.GND1', '#3a4652'], ['Q1.C', 'K1.B2', '#ff8a14'], ['K1.B1', 'UNO.5V', '#ff3b3b', [[570, 560], [230, 560]]], ['D1.A', 'K1.B2', '#ff8a14'], ['D1.K', 'K1.B1', '#ff3b3b'],
     ['K1.COM', 'K1.B1', '#ff3b3b'], ['K1.NO', 'R2.1', '#00e5ff'], ['R2.2', 'LED1.A', '#ffd21f'], ['LED1.K', 'UNO.GND3', '#3a4652', [[870, 580], [270, 580]]]],
    { vars: [], setup: [], loop: [S_('dwrite', { pin: 'D7', v: HL(1) }), S_('delay', { ms: NUM(1000) }), S_('dwrite', { pin: 'D7', v: HL(0) }), S_('delay', { ms: NUM(1000) })] }),
  servo: () => ex([['UNO', 'uno', 0, 200], ['SRV1', 'servo', 240, 40], ['US1', 'hcsr04', 420, 30, { d: 60 }]],
    [['SRV1.SIG', 'UNO.D9', '#ff8a14'], ['SRV1.VCC', 'UNO.5V', '#ff3b3b', [[290, 150], [520, 150], [520, 560], [230, 560]]], ['SRV1.GND', 'UNO.GND1', '#3a4652'], ['US1.VCC', 'UNO.5V', '#ff3b3b', [[460, 150], [520, 150], [520, 560], [230, 560]]], ['US1.TRIG', 'UNO.D7', '#ffd21f'], ['US1.ECHO', 'UNO.D6', '#38ff6a'], ['US1.GND', 'UNO.GND1', '#3a4652', [[520, 130], [170, 130]]]],
    { vars: ['d'], setup: [], loop: [S_('set', { n: 'd', v: { e: 'dist', t: 'D7', ec: 'D6' } }), S_('print', { v: { e: 'var', n: 'd' }, nl: true }), S_('servo', { pin: 'D9', a: { e: 'map', x: { e: 'var', n: 'd' }, a1: NUM(2), b1: NUM(200), a2: NUM(0), b2: NUM(180) } }), S_('delay', { ms: NUM(100) })] }),
  '555': () => ex([['BT1', 'baterie9', 0, 200], ['U1', 'ne555', 240, 260], ['R1', 'rezistor', 360, 140, { R: 10000 }, 90], ['R2', 'rezistor', 440, 200, { R: 47000 }, 90], ['C1', 'electrolitic', 420, 380, { C: 10e-6, Vmax: 16 }], ['C2', 'condensator', 300, 400, { C: 10e-9 }], ['R3', 'rezistor', 120, 400, { R: 1000 }], ['LED1', 'led', 20, 400, { culoare: 'verde' }]],
    [['BT1.+', 'U1.VCC', '#ff3b3b'], ['BT1.-', 'U1.GND', '#3a4652'], ['U1.RESET', 'U1.VCC', '#ff3b3b'], ['R1.1', 'U1.VCC', '#ff3b3b'], ['R1.2', 'U1.DIS', '#00e5ff'], ['R2.1', 'U1.DIS', '#00e5ff'], ['R2.2', 'U1.THR', '#ffd21f'], ['U1.THR', 'U1.TRIG', '#ffd21f'], ['C1.+', 'U1.THR', '#ffd21f'], ['C1.-', 'BT1.-', '#3a4652'], ['C2.1', 'U1.CTRL', '#c77dff'], ['C2.2', 'BT1.-', '#3a4652'], ['U1.OUT', 'R3.2', '#38ff6a'], ['R3.1', 'LED1.A', '#38ff6a'], ['LED1.K', 'BT1.-', '#3a4652']],
    PROG.emptyProg()),
  r4matrice: () => ex([['UNO', 'unor4w', 0, 200], ['R1', 'rezistor', 150, 60, { R: 470 }], ['LED1', 'led', 280, 20, { culoare: 'rosu' }], ['SW1', 'buton', 420, 70]],
    [['UNO.D13', 'R1.1'], ['R1.2', 'LED1.A', '#ffd21f'], ['LED1.K', 'UNO.GND1', '#3a4652', [[310, 140], [170, 140]]], ['UNO.D2', 'SW1.1', '#38ff6a'], ['SW1.4', 'UNO.GND1', '#3a4652', [[490, 110], [490, 160], [180, 160]]]],
    { vars: [], setup: [S_('mode', { pin: 'D2', m: 'INPUT_PULLUP' })], loop: [S_('if', { c: { e: 'cmp', op: '==', a: { e: 'dread', pin: 'D2' }, b: HL(0) }, body: [S_('mxdraw', { d: 'zambet' }), S_('dwrite', { pin: 'D13', v: HL(1) })], els: [S_('mxdraw', { d: 'inima' }), S_('dwrite', { pin: 'D13', v: HL(0) })] }), S_('delay', { ms: NUM(50) })] }),
  r4dac: () => ex([['UNO', 'unor4m', 0, 200], ['R1', 'rezistor', 300, 600, { R: 10000 }, 90]],
    [['UNO.A0', 'R1.1', '#38ff6a'], ['R1.2', 'UNO.GND2', '#3a4652', [[340, 700], [250, 700]]]],
    { vars: ['v'], setup: [], loop: [S_('awrite', { pin: 'A0', v: { e: 'var', n: 'v' } }), S_('change', { n: 'v', v: NUM(8) }), S_('if', { c: { e: 'cmp', op: '>', a: { e: 'var', n: 'v' }, b: NUM(255) }, body: [S_('set', { n: 'v', v: NUM(0) })], els: null }), S_('delay', { ms: NUM(2) })] }),
  bibservo: () => ex([['UNO', 'uno', 0, 200], ['SRV1', 'servo', 240, 40], ['RV1', 'pot', 310, 580]],
    [['SRV1.SIG', 'UNO.D9', '#ff8a14'], ['SRV1.VCC', 'UNO.5V', '#ff3b3b', [[290, 150], [520, 150], [520, 560], [230, 560]]], ['SRV1.GND', 'UNO.GND1', '#3a4652'], ['RV1.A', 'UNO.5V', '#ff3b3b'], ['RV1.W', 'UNO.A0', '#38ff6a'], ['RV1.B', 'UNO.GND2', '#3a4652']],
    { vars: ['unghi'], setup: [S_('libuse', { h: 'Servo.h', cls: 'Servo', obj: 'motor', args: '' }), S_('libcall', { fn: 'motor.attach', args: '9' })],
      loop: [S_('set', { n: 'unghi', v: { e: 'map', x: { e: 'aread', pin: 'A0' }, a1: NUM(0), b1: NUM(1023), a2: NUM(0), b2: NUM(180) } }), S_('libcall', { fn: 'motor.write', args: 'unghi' }), S_('delay', { ms: NUM(20) })] }),
  lcd: () => ex([['UNO', 'uno', 0, 200], ['LCD1', 'lcd1602', 140, 10, { fundal: 'albastru' }], ['R1', 'rezistor', 440, 150, { R: 100 }], ['G1', 'gnd', 590, 150], ['RV1', 'pot', 310, 580]],
    [['LCD1.VSS', 'UNO.GND1', '#3a4652'], ['LCD1.VDD', 'UNO.5V', '#ff3b3b', [[180, 130], [-30, 130], [-30, 560], [230, 560]]], ['LCD1.V0', 'UNO.GND1', '#3a4652', [[190, 140], [170, 140]]],
     ['LCD1.RS', 'UNO.D12', '#ffd21f', [[200, 190], [210, 190]]], ['LCD1.RW', 'UNO.GND1', '#3a4652', [[210, 150], [170, 150]]], ['LCD1.E', 'UNO.D11', '#c77dff', [[220, 200], [230, 200]]],
     ['LCD1.D4', 'UNO.D5', '#00e5ff', [[270, 180], [370, 180]]], ['LCD1.D5', 'UNO.D4', '#00e5ff', [[280, 170], [390, 170]]], ['LCD1.D6', 'UNO.D3', '#00e5ff', [[290, 160], [410, 160]]], ['LCD1.D7', 'UNO.D2', '#00e5ff', [[300, 150], [430, 150]]],
     ['LCD1.A', 'R1.1', '#ff3b3b', [[310, 140], [440, 140]]], ['R1.2', 'UNO.5V', '#ff3b3b', [[540, 160], [540, 570], [230, 570]]], ['LCD1.K', 'G1.GND', '#3a4652', [[320, 130], [600, 130]]],
     ['RV1.A', 'UNO.5V', '#ff3b3b'], ['RV1.W', 'UNO.A0', '#38ff6a'], ['RV1.B', 'UNO.GND2', '#3a4652']],
    { vars: [], setup: [S_('lcdinit', { rs: 'D12', en: 'D11', d4: 'D5', d5: 'D4', d6: 'D3', d7: 'D2' }), S_('lcdprint', { v: { e: 'text', v: 'NOVA Studio' }, c: NUM(2), r: NUM(0) })],
      loop: [S_('lcdprint', { v: { e: 'text', v: 'A0 =' }, c: NUM(0), r: NUM(1) }), S_('lcdprint', { v: { e: 'volt', pin: 'A0' }, c: NUM(5), r: NUM(1) }), S_('lcdprint', { v: { e: 'text', v: ' V' }, c: NUM(9), r: NUM(1) }), S_('delay', { ms: NUM(200) })] }),
  lcdbib: () => { const o = EXEMPLE.lcd(); o.prog = PROG.ensureIds({ vars: ['n'], setup: [S_('libuse', { h: 'LiquidCrystal.h', cls: 'LiquidCrystal', obj: 'ecran', args: '12, 11, 5, 4, 3, 2' }), S_('libcall', { fn: 'ecran.begin', args: '16, 2' }), S_('libcall', { fn: 'ecran.print', args: '"Numar:"' })],
      loop: [S_('libcall', { fn: 'ecran.setCursor', args: '0, 1' }), S_('libcall', { fn: 'ecran.print', args: 'n' }), S_('change', { n: 'n', v: NUM(1) }), S_('delay', { ms: NUM(100) })] }); return o; },
  greseala: () => ex([['UNO', 'uno', 0, 200], ['LED1', 'led', 180, 40, { culoare: 'rosu' }]],
    [['UNO.D13', 'LED1.A', '#00e5ff'], ['LED1.K', 'UNO.GND1', '#3a4652']],
    { vars: [], setup: [], loop: [S_('dwrite', { pin: 'D13', v: HL(1) }), S_('delay', { ms: NUM(1000) }), S_('dwrite', { pin: 'D13', v: HL(0) }), S_('delay', { ms: NUM(1000) })] }),
};

// ================================================================ placa reala (prin lansator)
async function api(path, body) {
  const r = await fetch(path, { method: body == null ? 'GET' : 'POST', headers: { 'X-Cheie': API ? API.cheie : '', 'Content-Type': 'application/json' }, body });
  return r.json();
}
const FQBN = [['arduino:avr:uno', 'Arduino Uno R3'], ['arduino:renesas_uno:minima', 'Arduino UNO R4 Minima'], ['arduino:renesas_uno:unor4wifi', 'Arduino UNO R4 WiFi'], ['arduino:avr:nano', 'Arduino Nano'], ['arduino:avr:nano:cpu=atmega328old', 'Arduino Nano (bootloader vechi / clonă)'], ['arduino:avr:mega', 'Arduino Mega 2560'], ['arduino:avr:leonardo', 'Arduino Leonardo'], ['esp32:esp32:esp32', 'ESP32 Dev Module']];
const hw = { ports: [], port: null, fqbn: 'arduino:avr:uno', auto: true, busy: false };
function renderHw() {
  const pill = $('#hwBoard');
  const p = hw.ports.find((x) => x.port === hw.port);
  pill.textContent = p ? (p.nume || 'placă necunoscută') + ' · ' + p.port : API ? 'nicio placă pe USB' : 'placă: doar cu lansatorul';
  pill.classList.toggle('ok', !!p);
  $('#hwInfo').innerHTML = !API ? '<div class="dim">Compilarea și încărcarea pe placa reală merg doar când aplicația e pornită cu lansatorul (NovaStudio.exe).</div>' :
    `<div class="p-row"><label>Port USB</label><select id="hwPort">${hw.ports.map((x) => `<option value="${x.port}" ${x.port === hw.port ? 'selected' : ''}>${x.port} — ${x.nume || 'necunoscută'}</option>`).join('') || '<option value="">(niciun port)</option>'}</select></div>
     <div class="p-row"><label>Tipul plăcii</label><select id="hwFqbn">${FQBN.map(([f, n]) => `<option value="${f}" ${f === hw.fqbn ? 'selected' : ''}>${n}</option>`).join('')}</select></div>
     <div class="dim small">Placa se detectează automat la conectare. Clonele cu CH340 nu își spun modelul: alege-l din listă (la Nano chinezesc: „bootloader vechi”).</div>
     ${hw.lipsa ? `<div class="err-friendly">Pachetul plăcilor <b>${hw.lipsa}</b> nu e instalat pe acest calculator.<br><button id="bCore" class="btn-sm">⬇ Instalează pachetul (o singură dată, cu internet)</button></div>` : ''}
     <div id="memInfo"></div>`;
  const bc = $('#bCore'); if (bc) bc.onclick = installCore;
  const sp = $('#hwPort'); if (sp) sp.onchange = () => { hw.port = sp.value; renderHw(); };
  const sf = $('#hwFqbn'); if (sf) sf.onchange = () => { hw.fqbn = sf.value; hw.auto = false; renderHw(); };
  if (hw.mem) showMem(hw.mem);
}
async function pollBoards() {
  if (!API || hw.busy || document.hidden) return;
  try {
    const r = await api('/api/placi');
    hw.ports = r.porturi || [];
    if (!hw.ports.some((x) => x.port === hw.port)) hw.port = hw.ports.length ? hw.ports[0].port : null;
    const p = hw.ports.find((x) => x.port === hw.port);
    if (p && p.fqbn && hw.auto) hw.fqbn = p.fqbn;
    renderHw();
  } catch (e) { /* lansatorul nu raspunde */ }
}
function hwLog(s, cls) { const l = $('#hwLog'); l.textContent += s + '\n'; l.scrollTop = l.scrollHeight; }
function openHw() { for (const x of $$('.dt')) x.classList.toggle('on', x.dataset.dock === 'hw'); for (const p of $$('.dpane')) p.classList.toggle('hidden', p.id !== 'd-hw'); }
function showMem(m) {
  const box = $('#memInfo'); if (!box) return;
  const bar = (nume, u, mx, warnAt) => { const pc = mx ? u / mx * 100 : 0; return `<div class="memb ${pc > warnAt ? 'warn' : ''}">${nume}: <b>${u}</b> din ${mx} octeți (${pc.toFixed(0)}%)<div class="bar"><i style="width:${Math.min(100, pc)}%"></i></div></div>`; };
  box.innerHTML = bar('Memorie program (Flash)', m.flash, m.flashMax, 95) + bar('Memorie RAM (variabile)', m.ram, m.ramMax, 75) + (m.ramMax && m.ram / m.ramMax > 0.75 ? '<div class="err-friendly">RAM aproape plin: placa poate deveni instabilă (se blochează, se resetează singură).</div>' : '');
}
async function compile(code) {
  if (!API) { toast('Compilarea pe placa reală merge doar din lansatorul NovaStudio.', true); return null; }
  openHw(); hwLog('▶ Compilez pentru ' + hw.fqbn + ' …');
  hw.busy = true;
  try {
    const r = await api('/api/compileaza', JSON.stringify({ cod: code, fqbn: hw.fqbn }));
    hw.lipsa = r.lipsaPachet || null;
    if (r.lipsaPachet) { renderHw(); hwLog('✕ ' + r.prietenos); toast(r.prietenos, true, 7000); return r; }
    if (r.ok) { hw.mem = r.mem; renderHw(); hwLog('✓ Compilare reușită.' + (r.mem ? ` Flash ${r.mem.flash}/${r.mem.flashMax}, RAM ${r.mem.ram}/${r.mem.ramMax} octeți.` : '')); codeErrLines = null; syncCode(); $('#codeErr').innerHTML = ''; }
    else showCompileErrors(r);
    return r;
  } finally { hw.busy = false; }
}
function showCompileErrors(r) {
  hwLog('✕ Programul are erori:');
  const errs = r.erori || [];
  for (const e of errs) hwLog(`  linia ${e.linie}: ${e.prietenos}`);
  if (!errs.length) hwLog(r.mesaj || 'eroare necunoscută');
  codeErrLines = new Set(errs.map((e) => e.linie));
  $('#codeErr').innerHTML = errs.map((e) => `<div class="err-friendly"><b>Linia ${e.linie}:</b> ${PART_UTIL.esc(e.prietenos)}<br><span class="dim small">${PART_UTIL.esc(e.original)}</span></div>`).join('');
  syncCode();
  if (errs.length) { setView('code'); toast('Programul are ' + errs.length + ' erori — le-am marcat în cod.', true); }
}
$('#bCompile').onclick = () => compile(currentCode());
async function upload(code, blank) {
  if (!API) { toast('Încărcarea pe placa reală merge doar din lansatorul NovaStudio.', true); return; }
  if (!hw.port) { toast('Nicio placă conectată pe USB.', true); openHw(); return; }
  const c = await compile(code); if (!c || !c.ok) return;
  if (c.mem && c.mem.flashMax && c.mem.flash > c.mem.flashMax) { toast('Programul nu încape în memoria plăcii.', true); return; }
  if (c.mem && c.mem.ramMax && c.mem.ram / c.mem.ramMax > 0.9 && !confirm('Variabilele ocupă peste 90% din RAM — placa se poate bloca. Încarci totuși?')) return;
  if (!blank && proj.parts.length && [...alertLog.values()].some((a) => rangN(a.nivel) >= 2) && !confirm('Simularea a găsit probleme electrice grave (vezi VERIFICARE ELECTRICĂ). Dacă montajul real e la fel, poți arde componente. Încarci totuși?')) return;
  hw.busy = true; hwLog('⬆ Încarc pe ' + hw.port + ' …');
  try {
    const r = await api('/api/incarca', JSON.stringify({ cod: code, fqbn: hw.fqbn, port: hw.port }));
    if (r.ok) { hwLog('✓ ' + (blank ? 'Safe-Boot: programul gol a fost încărcat, toți pinii sunt intrări.' : 'Program încărcat și verificat. Placa rulează.')); toast(blank ? '⛨ Placa e în stare sigură.' : '✓ Program încărcat pe placă.'); }
    else { hwLog('✕ ' + (r.prietenos || 'Încărcarea a eșuat.')); if (r.detalii) hwLog(r.detalii); toast(r.prietenos || 'Încărcarea a eșuat.', true, 6000); }
  } finally { hw.busy = false; }
}
$('#bUpload').onclick = () => upload(currentCode(), false);
async function installCore() {
  if (hw.busy) return;
  if (!confirm('Descarc și instalez pachetul plăcilor ' + hw.lipsa + ' (aprox. 200-400 MB, câteva minute, necesită internet). Continui?')) return;
  hw.busy = true; openHw(); hwLog('⬇ Instalez pachetul ' + hw.lipsa + ' … (poate dura câteva minute)');
  try {
    const r = await api('/api/pachet', JSON.stringify({ fqbn: hw.fqbn }));
    if (r.ok) { hwLog('✓ Pachet instalat. Acum poți compila și încărca.'); hw.lipsa = null; toast('✓ Pachetul plăcii e instalat.'); libs.loaded = false; }
    else { hwLog('✕ ' + (r.prietenos || 'eroare') + '\n' + (r.mesaj || '')); toast(r.prietenos || 'Instalarea a eșuat.', true, 6000); }
  } finally { hw.busy = false; renderHw(); }
}

// ================================================================ biblioteci
const libs = { list: [], loaded: false, open: null };
async function loadLibs(force) {
  if (!API) return;
  if (libs.loaded && !force) return;
  try { const r = await api('/api/bibl/instalate', JSON.stringify({ fqbn: hw.fqbn })); libs.list = r.lista || []; libs.loaded = true; editor.setLibs(libs.list); renderLibList(); } catch (e) { /* */ }
}
function openLibs() {
  $('#libModal').classList.remove('hidden');
  if (!API) { $('#libInst').innerHTML = '<div class="dim">Bibliotecile se gestionează doar când aplicația e pornită cu lansatorul (NovaStudio.exe).</div>'; return; }
  $('#libQ').focus(); loadLibs(); renderLibList();
}
function renderLibList() {
  const box = $('#libInst'); if (!box) return;
  const esc = PART_UTIL.esc;
  if (!libs.loaded) { box.innerHTML = '<div class="dim">Citesc bibliotecile instalate…</div>'; return; }
  box.innerHTML = libs.list.map((b, i) => {
    const nf = b.headere.reduce((a, h) => a + Object.values(h.clase).reduce((x, c) => x + Object.keys(c.metode).length, 0) + Object.keys(h.functii).length, 0);
    const det = libs.open === i ? `<div class="lib-det">
      ${b.descriere ? `<div class="dim">${esc(b.descriere)}</div>` : ''}
      ${b.headere.map((h) => `<div class="lib-h"><b>#include &lt;${esc(h.h)}&gt;</b> <button class="btn-sm" data-use="${esc(h.h)}">+ folosește în blocuri</button>
        ${Object.entries(h.clase).filter(([, c]) => Object.keys(c.metode).length).map(([cn, c]) => `<div class="lib-c"><span class="cls">${esc(cn)}</span>${c.ctor.filter(Boolean).length ? ` <span class="dim small">(${esc(c.ctor.filter(Boolean).join(' | '))})</span>` : ''}<div class="lib-m">${Object.entries(c.metode).map(([m, d]) => `<span title="${esc(d.ret + ' ' + m + '(' + d.p.join(' | ') + ')')}">${esc(m)}()</span>`).join('')}</div></div>`).join('')}
        ${h.obiecte.length ? `<div class="lib-c">obiecte gata create: ${h.obiecte.map((o) => `<span class="cls">${esc(o.n)}</span>`).join(', ')}</div>` : ''}
        ${Object.keys(h.functii).length ? `<div class="lib-c">funcții: <div class="lib-m">${Object.entries(h.functii).map(([m, d]) => `<span title="${esc(d.ret + ' ' + m + '(' + d.p.join(' | ') + ')')}">${esc(m)}()</span>`).join('')}</div></div>` : ''}</div>`).join('')}
      ${b.exemple.length ? `<div class="lib-h"><b>Exemple</b> <span class="dim small">(se deschid în COD C++, pentru placa reală)</span><div class="lib-m">${b.exemple.map((e, k) => `<button class="btn-sm" data-ex="${i}:${k}">${esc(e.nume)}</button>`).join('')}</div></div>` : ''}
    </div>` : '';
    return `<div class="lib-row${libs.open === i ? ' open' : ''}"><div class="lib-t" data-i="${i}"><b>${esc(b.nume)}</b> <span class="dim small">${esc(b.versiune || '')} · ${b.loc === 'platform' ? 'inclusă în placă' : b.loc === 'ide' || b.loc === 'ide_builtin' ? 'inclusă în Arduino' : 'instalată de tine'} · ${nf} funcții · ${b.exemple.length} exemple</span></div>${det}</div>`;
  }).join('') || '<div class="dim">Nicio bibliotecă instalată.</div>';
  for (const t of box.querySelectorAll('.lib-t')) t.onclick = () => { libs.open = libs.open === +t.dataset.i ? null : +t.dataset.i; renderLibList(); };
  for (const u of box.querySelectorAll('[data-use]')) u.onclick = () => useLib(u.dataset.use);
  for (const e of box.querySelectorAll('[data-ex]')) e.onclick = () => openExample(...e.dataset.ex.split(':').map(Number));
}
function useLib(h) {
  const b = libs.list.find((x) => x.headere.some((y) => y.h === h)), H = b.headere.find((y) => y.h === h);
  const cls = Object.keys(H.clase).find((c) => Object.keys(H.clase[c].metode).length) || '';
  const st = { k: 'libuse', id: PROG.sid(), h, cls, obj: '', args: '' };
  const base = (cls || 'obiect').replace(/^(Adafruit_|DF|Arduino_?)/, '').replace(/Class$|_$/, '');
  st.obj = cls ? (base[0].toLowerCase() + base.slice(1).replace(/\W/g, '')) + '1' : '';
  if (H.obiecte.length && !Object.values(H.clase).some((c) => c.ctor.length)) st.cls = '';     // ex. Wire, SPI, EEPROM: obiectul exista deja
  proj.prog.setup.unshift(st);
  editor.setProg(proj.prog); regenCode(); save();
  $('#libModal').classList.add('hidden'); setView('prog');
  toast(`Am pus „folosește biblioteca ${h}” în LA PORNIRE. Funcțiile ei apar acum în blocul „apelează”.`, false, 5000);
}
async function openExample(i, k) {
  const e = libs.list[i].exemple[k];
  const r = await api('/api/bibl/exemplu', JSON.stringify({ cale: e.cale }));
  if (!r.cod) { toast(r.eroare || 'Nu pot deschide exemplul.', true); return; }
  if ($('#codeManual').checked && !confirm('Înlocuiesc codul editat manual cu exemplul?')) return;
  $('#codeManual').checked = true; $('#codeEd').value = r.cod; codeErrLines = null; syncCode(); save();
  $('#libModal').classList.add('hidden'); setView('code');
  toast('Exemplul „' + e.nume + '” e în COD C++. Îl poți verifica și încărca pe placă. (Simularea rulează în continuare blocurile.)', false, 6000);
}
async function searchLibs() {
  const q = $('#libQ').value.trim(); if (!q) return;
  const box = $('#libRes'); box.innerHTML = '<div class="dim">Caut…</div>';
  const r = await api('/api/bibl/cauta', JSON.stringify({ q }));
  const esc = PART_UTIL.esc, inst = new Set(libs.list.map((b) => b.nume));
  box.innerHTML = (r.lista || []).map((b) => `<div class="lib-row"><div><b>${esc(b.nume)}</b> <span class="dim small">${esc(b.versiune)} · ${esc(b.autor)}</span></div><div class="dim small">${esc(b.descriere)}</div>
    ${inst.has(b.nume) ? '<span class="ok-t">✓ instalată</span>' : `<button class="btn-sm" data-inst="${esc(b.nume)}">⬇ Instalează</button>`}</div>`).join('')
    || `<div class="dim">${r.eroare ? 'Eroare: ' + esc(r.eroare) : 'Nimic găsit pentru „' + esc(q) + '”.'}</div>`;
  if (r.total > 60) box.innerHTML += `<div class="dim small">… încă ${r.total - 60} rezultate, scrie mai precis.</div>`;
  for (const b of box.querySelectorAll('[data-inst]')) b.onclick = () => installLib(b.dataset.inst, b);
}
async function installLib(nume, btn) {
  btn.disabled = true; btn.textContent = 'se instalează…';
  const r = await api('/api/bibl/instaleaza', JSON.stringify({ nume }));
  if (r.ok) { btn.outerHTML = '<span class="ok-t">✓ instalată</span>'; toast('✓ Biblioteca ' + nume + ' e instalată.'); await loadLibs(true); }
  else { btn.disabled = false; btn.textContent = '⬇ Instalează'; toast((r.prietenos || 'Instalarea a eșuat.') + (r.mesaj ? '<br><span class="small">' + PART_UTIL.esc(r.mesaj.slice(-200)) + '</span>' : ''), true, 7000); }
}
$('#libQ').addEventListener('keydown', (e) => { if (e.key === 'Enter') searchLibs(); });
$('#bLibSearch').onclick = searchLibs;
$('#bLibZip').onclick = async () => { const r = await api('/api/bibl/zip', '{}'); if (r.ok) { toast('✓ Biblioteca din .zip e instalată.'); loadLibs(true); } else if (r.prietenos || r.mesaj) toast((r.prietenos || '') + ' ' + PART_UTIL.esc(r.mesaj || ''), true, 7000); };
$('#bLibClose').onclick = () => $('#libModal').classList.add('hidden');
$('#bLibs').onclick = openLibs;
editor.onLibs = openLibs;
$('#bSafe').onclick = () => { if (confirm('Safe-Boot: încarc pe placă un program gol (oprește programul blocat, toți pinii devin intrări). Continui?')) upload('// Safe-Boot NOVA Studio: program gol\nvoid setup() {}\nvoid loop() {}\n', true); };

// ================================================================ pornire
function init() {
  renderLib(); renderWireCols(); applyView();
  let o = null;
  const start = async () => {
    if (API) { try { const r = await api('/api/start'); if (r.fisier) { o = JSON.parse(r.fisier); fileName = r.nume; } else if (r.auto) o = JSON.parse(r.auto); } catch (e) { /* */ } }
    if (!o) { try { o = JSON.parse(localStorage.getItem('nova-auto')); } catch (e) { /* */ } }
    if (!o || !o.parts) o = EXEMPLE.blink();
    loadProj(o, true);
    renderHw(); pollBoards(); setInterval(pollBoards, 3000); loadLibs();
    requestAnimationFrame(loop);
    if (location.search.includes('autotest')) window.NOVA_AUTOTEST && window.NOVA_AUTOTEST();
  };
  start();
}
// ruleaza sincron un interval de timp simulat (pentru testele automate)
function runFor(sec) {
  if (!sim.ck || sim.dirty) rebuild();
  if (!sim.rt) resetRuntime();
  const tEnd = sim.t + sec; let why = null;
  while (sim.t < tEnd - 1e-9) { why = stepOnce(); const s = checkAlerts(); if (s && !why) why = s; if (why) break; }
  renderLive(); renderAlerts(); flushSerial(); updateClock(); refreshPropsValues(); drawScope(); drawLogic();
  return why;
}
window.NOVA = { runFor, get proj() { return proj; }, sim, ui, insts, loadProj, EXEMPLE, startSim, pauseSim, stopSim, stepOnce, rebuild, checkAlerts, alertLog, buildCircuit, nodeOf, io, renderAll, measure, setProbe };
init();
})();
