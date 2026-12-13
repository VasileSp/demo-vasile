// circuit.js - motorul de simulare electrica.
// Analiza nodala (fiecare sursa e modelata Norton), Newton-Raphson pentru componentele neliniare
// (diode, LED, tranzistori, amplificatoare), Euler implicit pentru condensatori si bobine,
// model termic pentru fiecare componenta (se incalzeste, se arde).
(function () {
'use strict';

const VT = 0.025852;          // tensiunea termica la 27 C
const TAMB = 25;              // temperatura mediului, C

function pnjlim(vnew, vold, vt, vcrit) {
  if (vnew > vcrit && Math.abs(vnew - vold) > 2 * vt) {
    if (vold > 0) {
      const arg = 1 + (vnew - vold) / vt;
      vnew = arg > 0 ? vold + vt * Math.log(arg) : vcrit;
    } else {
      vnew = vt * Math.log(vnew / vt);
    }
  }
  return vnew;
}
function lim(v, vold, d) { return v > vold + d ? vold + d : v < vold - d ? vold - d : v; }
function sexp(x) { return x > 80 ? Math.exp(80) * (1 + x - 80) : Math.exp(x); }   // exponentiala care nu da infinit

class Circuit {
  constructor() {
    this.n = 1;               // nodul 0 = masa (GND)
    this.els = [];
    this.t = 0;
    this.V = new Float64Array(1);
    this.alerts = new Map();  // cheie -> {nivel, text, el}
    this.nodeNames = ['GND'];
    this.failed = 0;
  }
  node(nume) { this.nodeNames.push(nume || ''); return this.n++; }
  add(e) { this.els.push(e); e.ckt = this; if (e.owner == null) e.owner = this.curOwner; if (e.init) e.init(this); return e; }
  v(k) { return k > 0 ? this.V[k] : 0; }

  alert(key, nivel, text, el) {
    const a = this.alerts.get(key);
    if (!a || rang(nivel) > rang(a.nivel) || (rang(nivel) === rang(a.nivel) && a.text !== text)) this.alerts.set(key, { nivel, text, el, t: a && rang(nivel) === rang(a.nivel) ? a.t : this.t, owner: el ? el.owner : this.curOwner });
  }

  // construieste si rezolva sistemul liniarizat; h = pasul de timp (0 = punct static de functionare)
  _alloc() {
    const N = this.n - 1;
    if (!this.A || this.A.length !== N * N) {
      this.A = new Float64Array(N * N);
      this.b = new Float64Array(N);
      this.x = new Float64Array(N);
      this.perm = new Int32Array(N);
    }
    if (this.V.length !== this.n) { const v = new Float64Array(this.n); v.set(this.V.subarray(0, Math.min(this.n, this.V.length))); this.V = v; }
  }

  _iterate(h, gmin) {
    const N = this.n - 1, A = this.A, b = this.b, V = this.V;
    A.fill(0); b.fill(0); this.noncon = false;
    const M = this._M || (this._M = {
      g: (p, q, g) => {
        if (p > 0) this.A[(p - 1) * (this.n - 1) + p - 1] += g;
        if (q > 0) this.A[(q - 1) * (this.n - 1) + q - 1] += g;
        if (p > 0 && q > 0) { this.A[(p - 1) * (this.n - 1) + q - 1] -= g; this.A[(q - 1) * (this.n - 1) + p - 1] -= g; }
      },
      // curent constant i care iese din p si intra in q (prin componenta)
      i: (p, q, i) => { if (p > 0) this.b[p - 1] -= i; if (q > 0) this.b[q - 1] += i; },
      // element neliniar general: f[k] = curentul care iese din nodul nodes[k]; J[k][j] = df[k]/dV[j]; V0 = punctul de liniarizare
      nl: (nodes, V0, f, J) => {
        const NN = this.n - 1;
        for (let k = 0; k < nodes.length; k++) {
          const r = nodes[k]; if (r <= 0) continue;
          let c = f[k];
          for (let j = 0; j < nodes.length; j++) {
            c -= J[k][j] * V0[j];
            const q = nodes[j]; if (q > 0) this.A[(r - 1) * NN + q - 1] += J[k][j];
          }
          this.b[r - 1] -= c;
        }
      },
    });
    for (const e of this.els) if (!e.dead || e.stampDead) e.stamp(M, V, h);
    for (let k = 0; k < N; k++) A[k * N + k] += gmin;
    return this._solve(N);
  }

  _solve(N) {
    // eliminare Gauss cu pivotare partiala; matricea e rara, deci se actualizeaza doar coloanele nenule ale liniei pivot
    const A = this.A, b = this.b, x = this.x;
    if (!this.nz || this.nz.length < N) this.nz = new Int32Array(N);
    const nz = this.nz;
    for (let c = 0; c < N; c++) {
      let p = c, mx = Math.abs(A[c * N + c]);
      for (let r = c + 1; r < N; r++) { const a = Math.abs(A[r * N + c]); if (a > mx) { mx = a; p = r; } }
      if (mx < 1e-300) return false;
      if (p !== c) {
        for (let k = c; k < N; k++) { const t = A[c * N + k]; A[c * N + k] = A[p * N + k]; A[p * N + k] = t; }
        const t = b[c]; b[c] = b[p]; b[p] = t;
      }
      const d = A[c * N + c], rc = c * N;
      let m = 0;
      for (let k = c + 1; k < N; k++) if (A[rc + k] !== 0) nz[m++] = k;
      for (let r = c + 1; r < N; r++) {
        const rr = r * N; let f = A[rr + c]; if (f === 0) continue;
        f /= d; A[rr + c] = 0;
        for (let j = 0; j < m; j++) { const k = nz[j]; A[rr + k] -= f * A[rc + k]; }
        b[r] -= f * b[c];
      }
    }
    for (let r = N - 1; r >= 0; r--) {
      let s = b[r]; const rr = r * N;
      for (let k = r + 1; k < N; k++) { const a = A[rr + k]; if (a !== 0) s -= a * x[k]; }
      x[r] = s / A[rr + r];
    }
    return true;
  }

  // un pas de simulare; intoarce true daca a convers
  step(h) {
    this._alloc();
    for (const e of this.els) if (e.preStep && !e.dead) e.preStep(this.V, this.t, h);
    const ok = this._newton(h);
    if (!ok && h > 0) {                     // nu a convers: imparte pasul
      let sub = 4, okk = false;
      for (let tr = 0; tr < 3 && !okk; tr++, sub *= 4) {
        okk = true;
        for (let s = 0; s < sub && okk; s++) { okk = this._newton(h / sub); if (okk) this._accept(h / sub); }
      }
      if (!okk) this.failed++;
      this.t += h;
      return okk;
    }
    if (!ok) this.failed++;
    this._accept(h);
    this.t += h;
    return ok;
  }

  _newton(h) {
    const N = this.n - 1, V = this.V;
    if (N === 0) return true;
    const save = V.slice();
    for (const gm of [1e-12, 1e-9, 1e-6, 1e-3]) {
      if (gm > 1e-12) { V.set(save); }
      let conv = false;
      for (let it = 0; it < 120; it++) {
        if (!this._iterate(h, gm)) break;
        let mx = 0;
        for (let k = 1; k <= N; k++) {
          let nv = this.x[k - 1];
          if (!isFinite(nv)) { mx = Infinity; break; }
          const d = Math.abs(nv - V[k]);
          if (d > 1e-6 + 1e-5 * Math.abs(nv)) mx = Math.max(mx, d);
          V[k] = nv;
        }
        if (mx === Infinity) break;
        if (mx === 0 && !this.noncon) { conv = true; break; }        // solutia nu s-a mai schimbat: a convers
      }
      if (conv) {
        if (gm > 1e-12) {                    // pornind de aici, reia cu gmin normal
          let c2 = false;
          for (let it = 0; it < 120; it++) {
            if (!this._iterate(h, 1e-12)) break;
            let mx = 0;
            for (let k = 1; k <= N; k++) { const nv = this.x[k - 1]; const d = Math.abs(nv - V[k]); if (d > 1e-6 + 1e-5 * Math.abs(nv)) mx = d; V[k] = nv; }
            if (mx === 0 && !this.noncon) { c2 = true; break; }
          }
          if (!c2) continue;
        }
        return true;
      }
    }
    V.set(save);
    return false;
  }

  _accept(h) {
    for (const e of this.els) {
      if (e.accept && (!e.dead || e.acceptDead)) e.accept(this.V, h);
      if (e.therm && !e.dead && h > 0) {
        const T = e.therm;
        const P = Math.max(0, e.power ? e.power(this.V) : 0);
        T.P = P;
        const tinta = TAMB + P * T.Rth;
        T.T += (tinta - T.T) * (1 - Math.exp(-h / T.tau));
        if (T.T > T.Tmax) { e.dead = true; if (e.onBurn) e.onBurn(); this.alert('ars:' + e.id, 'ars', (e.label || e.id) + ': ' + (T.mesaj || 'distrus prin supraincalzire') + ' (' + Math.round(T.T) + ' C)', e); }
        else if (T.Twarn && T.T > T.Twarn) this.alert('cald:' + e.id, 'atentie', (e.label || e.id) + ': se incalzeste periculos (' + Math.round(T.T) + ' C, ' + fmt(P, 'W') + ')', e);
      }
    }
  }

  // punct static de functionare (condensatori in gol, bobine scurtcircuit)
  dc() { this._alloc(); for (const e of this.els) if (e.preStep && !e.dead) e.preStep(this.V, this.t, 0); const ok = this._newton(0); if (ok) for (const e of this.els) if (e.accept && !e.dead) e.accept(this.V, 0); return ok; }

  // conexiuni de curent continuu, pentru detectarea intrarilor flotante
  floatingNodes() {
    const p = new Int32Array(this.n); for (let i = 0; i < this.n; i++) p[i] = i;
    const f = (a) => { while (p[a] !== a) { p[a] = p[p[a]]; a = p[a]; } return a; };
    for (const e of this.els) if (e.links && !e.dead) for (const [a, b] of e.links()) { const x = f(a), y = f(b); if (x !== y) p[x] = y; }
    const r0 = f(0), fl = new Set();
    for (let i = 1; i < this.n; i++) if (f(i) !== r0) fl.add(i);
    return fl;
  }
}
function rang(n) { return { info: 0, atentie: 1, pericol: 2, ars: 3 }[n] || 0; }

function fmt(x, u) {
  const a = Math.abs(x);
  if (!isFinite(x)) return '∞ ' + u;
  if (a === 0) return '0 ' + u;
  const pref = [[1e6, 'M'], [1e3, 'k'], [1, ''], [1e-3, 'm'], [1e-6, 'µ'], [1e-9, 'n'], [1e-12, 'p']];
  for (const [f, s] of pref) if (a >= f * 0.9995) { const v = x / f; return (Math.abs(v) >= 100 ? v.toFixed(0) : Math.abs(v) >= 10 ? v.toFixed(1) : v.toFixed(2)) + ' ' + s + u; }
  return x.toExponential(2) + ' ' + u;
}

let _id = 0;
function nid(p) { return (p || 'e') + (++_id); }

// ---------------------------------------------------------------- elemente de baza

class Resistor {
  constructor(a, b, R, o = {}) { this.t = [a, b]; this.R = R; this.id = o.id || nid('R'); this.label = o.label; if (o.P) this.therm = { Rth: 85 / o.P, tau: o.tau || 3, Tmax: 260, Twarn: 160, T: TAMB, mesaj: 'rezistorul s-a ars (putere prea mare)' }; }
  stamp(M) { M.g(this.t[0], this.t[1], 1 / this.R); }
  current(V) { return (V[this.t[0]] - V[this.t[1]]) / this.R; }
  power(V) { const d = V[this.t[0]] - V[this.t[1]]; return d * d / this.R; }
  links() { return this.R < 1e8 ? [[this.t[0], this.t[1]]] : []; }
  onBurn() { this.R = 1e12; this.dead = false; this.burnt = true; this.therm = null; }
}

// sursa de tensiune cu rezistenta interna (modelata Norton)
class VSource {
  constructor(p, n, E, Ri, o = {}) { this.t = [p, n]; this.E = E; this.Ri = Ri; this.id = o.id || nid('V'); this.label = o.label; this.Imax = o.Imax; }
  stamp(M) { const g = 1 / this.Ri; M.g(this.t[0], this.t[1], g); M.i(this.t[1], this.t[0], this.E * g); }
  current(V) { return (this.E - (V[this.t[0]] - V[this.t[1]])) / this.Ri; }   // curentul debitat
  links() { return this.Ri < 1e8 ? [[this.t[0], this.t[1]]] : []; }
}

class ISource {
  constructor(p, n, I, o = {}) { this.t = [p, n]; this.I = I; this.id = o.id || nid('I'); }
  stamp(M) { M.i(this.t[1], this.t[0], this.I); }
}

class Switch {
  constructor(a, b, o = {}) { this.t = [a, b]; this.on = !!o.on; this.Ron = o.Ron || 0.05; this.Roff = 1e10; this.id = o.id || nid('S'); this.label = o.label; }
  stamp(M) { M.g(this.t[0], this.t[1], 1 / (this.on ? this.Ron : this.Roff)); }
  current(V) { return (V[this.t[0]] - V[this.t[1]]) / (this.on ? this.Ron : this.Roff); }
  links() { return this.on ? [[this.t[0], this.t[1]]] : []; }
}

class Capacitor {
  constructor(a, b, C, o = {}) {
    this.t = [a, b]; this.C = C; this.v = 0; this.i = 0; this.id = o.id || nid('C'); this.label = o.label;
    this.polar = !!o.polar; this.Vmax = o.Vmax || 50; this.ESR = o.ESR || 0;
  }
  stamp(M, V, h) {
    if (h <= 0) { M.g(this.t[0], this.t[1], 1e-12); return; }
    const g = this.C / h;                    // Euler implicit: i = C/h (v - v_ant)
    M.g(this.t[0], this.t[1], g); M.i(this.t[1], this.t[0], g * this.v);
  }
  accept(V, h) {
    const v = V[this.t[0]] - V[this.t[1]];
    this.i = h > 0 ? this.C * (v - this.v) / h : 0; this.v = v;
    if (this.polar && v < -1.5) { this.dead = true; this.blown = true; this.ckt.alert('ars:' + this.id, 'ars', (this.label || this.id) + ': condensator electrolitic montat invers - a explodat', this); }
    else if (this.polar && v < -0.5) this.ckt.alert('inv:' + this.id, 'pericol', (this.label || this.id) + ': polaritate inversata (' + v.toFixed(2) + ' V)', this);
    if (Math.abs(v) > this.Vmax * 1.2) { this.dead = true; this.blown = true; this.ckt.alert('ars:' + this.id, 'ars', (this.label || this.id) + ': tensiune peste ' + this.Vmax + ' V - strapuns', this); }
  }
  current() { return this.i; }
  onBurn() {}
}

class Inductor {
  constructor(a, b, L, o = {}) { this.t = [a, b]; this.L = L; this.iL = 0; this.id = o.id || nid('L'); this.label = o.label; this.R = o.R || 1e-3; }
  stamp(M, V, h) {
    if (h <= 0) { M.g(this.t[0], this.t[1], 1 / Math.max(this.R, 1e-3)); return; }
    // bobina + rezistenta serie: v = R i + L di/dt  ->  i = (v + L/h i_ant)/(R + L/h)
    const z = this.R + this.L / h, g = 1 / z;
    M.g(this.t[0], this.t[1], g); M.i(this.t[0], this.t[1], (this.L / h) * this.iL * g);
  }
  accept(V, h) {
    const v = V[this.t[0]] - V[this.t[1]];
    if (h <= 0) { this.iL = v / Math.max(this.R, 1e-3); return; }
    const z = this.R + this.L / h; this.iL = (v + (this.L / h) * this.iL) / z;
  }
  current() { return this.iL; }
  links() { return [[this.t[0], this.t[1]]]; }
}

// dioda Shockley cu rezistenta serie si strapungere inversa
class Diode {
  constructor(a, k, o = {}) {
    this.a = a; this.k = k; this.Is = o.Is || 2.5e-9; this.N = o.N || 1.75; this.Rs = o.Rs ?? 0.5;
    this.BV = o.BV || 100; this.IBV = o.IBV || 1e-6; this.NBV = o.NBV || 1;
    this.id = o.id || nid('D'); this.label = o.label; this.vd = 0; this.vr = 0; this.Id = 0;
    if (o.therm) this.therm = Object.assign({ T: TAMB, Twarn: 120 }, o.therm);
  }
  init(ck) { this.m = this.Rs > 0 ? ck.node() : this.a; this.t = [this.a, this.k]; }
  _f(vd) {
    const nvt = this.N * VT;
    const ef = sexp(vd / nvt), eb = sexp((-vd - this.BV) / (this.NBV * VT));
    return [this.Is * (ef - 1) - this.IBV * eb, this.Is * ef / nvt + this.IBV * eb / (this.NBV * VT)];
  }
  stamp(M, V) {
    if (this.Rs > 0) M.g(this.a, this.m, 1 / this.Rs);
    let vd = V[this.m] - V[this.k]; const raw = vd;
    const nvt = this.N * VT, vcrit = nvt * Math.log(nvt / (Math.SQRT2 * this.Is));
    if (vd >= -this.BV / 2) vd = pnjlim(vd, this.vd, nvt, vcrit);
    else { const u = pnjlim(-vd - this.BV, -this.vr - this.BV, this.NBV * VT, this.NBV * VT * Math.log(this.NBV * VT / (Math.SQRT2 * this.IBV))); vd = -u - this.BV; }
    if (Math.abs(vd - raw) > 1e-9 || Math.abs(vd - this.vd) > 1e-6) this.ckt.noncon = true;
    this.vd = vd; this.vr = vd;
    const [I, g] = this._f(vd);
    M.g(this.m, this.k, g); M.i(this.m, this.k, I - g * vd);
  }
  accept(V) { const vd = V[this.m] - V[this.k]; this.vd = vd; this.vr = vd; this.Id = this._f(vd)[0]; }
  current() { return this.Id; }
  power(V) { return Math.abs(this.Id * (V[this.a] - V[this.k])); }
  links() { return Math.abs(this.Id) > 1e-7 ? [[this.a, this.k]] : []; }
  onBurn() { this.burnt = true; }
}

// LED: dioda cu parametri pe culori, luminozitate proportionala cu curentul
const LED_CULORI = {
  rosu: { Vf: 1.95, N: 2.0, Rs: 8, col: '#ff2a3a' },
  galben: { Vf: 2.05, N: 2.0, Rs: 9, col: '#ffd21f' },
  verde: { Vf: 2.15, N: 2.0, Rs: 10, col: '#38ff6a' },
  albastru: { Vf: 3.05, N: 2.6, Rs: 12, col: '#2f7bff' },
  alb: { Vf: 3.05, N: 2.6, Rs: 12, col: '#f4f8ff' },
  infrarosu: { Vf: 1.25, N: 1.6, Rs: 3, col: '#8a2040' },
};
function makeLED(a, k, culoare, o = {}) {
  const c = LED_CULORI[culoare] || LED_CULORI.rosu;
  const Is = 0.020 / Math.exp((c.Vf - 0.020 * c.Rs) / (c.N * VT));
  const d = new Diode(a, k, Object.assign({ Is, N: c.N, Rs: c.Rs, BV: 5.2, IBV: 1e-6, therm: { Rth: 900, tau: 0.4, Tmax: 160, Twarn: 95, mesaj: 'LED-ul s-a ars (curent prea mare)' } }, o));
  d.isLED = true; d.color = c.col; d.culoare = culoare;
  const ac = d.accept.bind(d);
  d.accept = (V, h) => {
    ac(V, h);
    if (h > 0) { const k = Math.min(1, h / 0.02); d.avgB = (d.avgB || 0) * (1 - k) + k * d.brightness(); }   // inertia ochiului
    if (d.Id > 0.030) d.ckt.alert('led:' + d.id, 'pericol', (d.label || d.id) + ': curent ' + fmt(d.Id, 'A') + ' peste maximul de 30 mA - lipseste rezistenta?', d);
    else if (d.Id > 0.021) d.ckt.alert('led:' + d.id, 'atentie', (d.label || d.id) + ': curent ' + fmt(d.Id, 'A') + ' (recomandat 5-20 mA)', d);
    if (V[d.a] - V[d.k] < -5) d.ckt.alert('ledinv:' + d.id, 'pericol', (d.label || d.id) + ': tensiune inversa ' + (V[d.k] - V[d.a]).toFixed(1) + ' V (maxim 5 V)', d);
  };
  d.brightness = () => d.dead ? 0 : Math.max(0, Math.min(1.4, d.Id / 0.015));
  return d;
}

// tranzistor bipolar - modelul Ebers-Moll de transport, cu strapungere C-E
class BJT {
  constructor(c, b, e, o = {}) {
    this.c = c; this.b = b; this.e = e; this.pnp = !!o.pnp;
    this.Is = o.Is || 1e-14; this.BF = o.BF || 200; this.BR = o.BR || 3; this.VCEO = o.VCEO || 45; this.Icmax = o.Icmax || 0.1;
    this.id = o.id || nid('Q'); this.label = o.label; this.vbe = 0; this.vbc = 0; this.Ic = 0; this.Ib = 0;
    this.therm = { Rth: o.Rth || 250, tau: o.tau || 2, Tmax: 175, Twarn: 125, T: TAMB, mesaj: 'tranzistorul s-a ars' };
    this.t = [c, b, e];
  }
  _eval(vbe, vbc) {
    const s = this.Is, ef = sexp(vbe / VT), er = sexp(vbc / VT);
    const IT = s * (ef - er);
    const Ibf = s / this.BF * (ef - 1), Ibr = s / this.BR * (er - 1);
    const gef = s * ef / VT, ger = s * er / VT;
    return {
      Ic: IT - Ibr, Ib: Ibf + Ibr,
      dIc_dvbe: gef, dIc_dvbc: -ger - ger / this.BR,
      dIb_dvbe: gef / this.BF, dIb_dvbc: ger / this.BR,
    };
  }
  stamp(M, V) {
    const sg = this.pnp ? -1 : 1;
    const vcrit = VT * Math.log(VT / (Math.SQRT2 * this.Is));
    const rbe = sg * (V[this.b] - V[this.e]), rbc = sg * (V[this.b] - V[this.c]);
    const vbe = pnjlim(rbe, this.vbe, VT, vcrit), vbc = pnjlim(rbc, this.vbc, VT, vcrit);
    if (Math.abs(vbe - rbe) + Math.abs(vbc - rbc) > 1e-9 || Math.abs(vbe - this.vbe) + Math.abs(vbc - this.vbc) > 1e-6) this.ckt.noncon = true;
    this.vbe = vbe; this.vbc = vbc;
    const r = this._eval(vbe, vbc);
    // curentii care ies din noduri spre tranzistor (NPN): c: Ic, b: Ib, e: -(Ic+Ib) ; vbe = Vb-Ve, vbc = Vb-Vc
    // pentru PNP: toti curentii si tensiunile isi schimba semnul
    const fc = r.Ic, fb = r.Ib, fe = -r.Ic - r.Ib;
    // derivate in raport cu Vc, Vb, Ve (pentru NPN). La PNP: f -> -f(-v) => J ramane la fel
    const dc_c = -r.dIc_dvbc, dc_b = r.dIc_dvbe + r.dIc_dvbc, dc_e = -r.dIc_dvbe;
    const db_c = -r.dIb_dvbc, db_b = r.dIb_dvbe + r.dIb_dvbc, db_e = -r.dIb_dvbe;
    const J = [[dc_c, dc_b, dc_e], [db_c, db_b, db_e], [-dc_c - db_c, -dc_b - db_b, -dc_e - db_e]];
    const Ve = V[this.e], Vb0 = Ve + sg * vbe, Vc0 = Vb0 - sg * vbc;
    M.nl([this.c, this.b, this.e], [Vc0, Vb0, Ve], [sg * fc, sg * fb, sg * fe], J);
    // strapungere colector-emitor (avalanșă), de ex. la bobina de releu fara dioda
    const vce = sg * (V[this.c] - V[this.e]);
    if (vce > this.VCEO * 0.9) {
      const k = 0.5, x = Math.max(0, vce - this.VCEO);
      const I = (x <= 5 ? k * x * x : k * 25 + 10 * k * (x - 5)) + 1e-9 * vce, g = (x <= 5 ? 2 * k * x : 10 * k) + 1e-9;
      M.g(this.c, this.e, g); M.i(this.c, this.e, sg * (I - g * vce));
    }
  }
  accept(V) {
    const sg = this.pnp ? -1 : 1;
    this.vbe = sg * (V[this.b] - V[this.e]); this.vbc = sg * (V[this.b] - V[this.c]);
    const r = this._eval(this.vbe, this.vbc); this.Ic = r.Ic; this.Ib = r.Ib;
    const vce = this.vbe - this.vbc;
    if (vce > this.VCEO) this.ckt.alert('vce:' + this.id, 'pericol', (this.label || this.id) + ': tensiune C-E ' + vce.toFixed(0) + ' V peste maximul de ' + this.VCEO + ' V (lipseste dioda de protectie la sarcina inductiva?)', this);
    if (Math.abs(this.Ic) > this.Icmax) this.ckt.alert('ic:' + this.id, 'pericol', (this.label || this.id) + ': curent de colector ' + fmt(Math.abs(this.Ic), 'A') + ' peste maximul de ' + fmt(this.Icmax, 'A'), this);
  }
  power(V) { return Math.abs(this.Ic * (V[this.c] - V[this.e])) + Math.abs(this.Ib * (V[this.b] - V[this.e])); }
  links() { const l = []; if (Math.abs(this.Ic) > 1e-7) l.push([this.c, this.e]); if (Math.abs(this.Ib) > 1e-7) l.push([this.b, this.e]); return l; }
  onBurn() { this.burnt = true; }                     // ars = intrerupt
}

// MOSFET cu canal indus - model nivel 1 (patratic), cu dioda interna
class MOSFET {
  constructor(d, g, s, o = {}) {
    this.d = d; this.g = g; this.s = s; this.p = !!o.pch;
    this.Vth = o.Vth || 2.1; this.K = o.K || 0.2; this.lambda = o.lambda || 0.01; this.Rds = o.Rds || 0;
    this.VDS = o.VDS || 60; this.Idmax = o.Idmax || 0.2;
    this.id = o.id || nid('M'); this.label = o.label; this.vgs = 0; this.vds = 0; this.Id = 0;
    this.therm = { Rth: o.Rth || 300, tau: o.tau || 2, Tmax: 175, Twarn: 125, T: TAMB, mesaj: 'tranzistorul MOS s-a ars' };
    this.t = [d, g, s];
  }
  init(ck) { this.body = new Diode(this.p ? this.d : this.s, this.p ? this.s : this.d, { Is: 1e-12, N: 1.2, Rs: 0.05, BV: this.VDS * 1.2, IBV: 1e-3 }); ck.add(this.body); }
  _eval(vgs, vds) {   // vds >= 0
    const vov = vgs - this.Vth, K = this.K, lm = this.lambda;
    if (vov <= 0) { const I = 1e-9 * vds; return [I, 0, 1e-9]; }
    if (vds < vov) { const I = K * (2 * vov * vds - vds * vds) * (1 + lm * vds); return [I, 2 * K * vds * (1 + lm * vds), K * (2 * vov - 2 * vds) * (1 + lm * vds) + K * (2 * vov * vds - vds * vds) * lm]; }
    const I = K * vov * vov * (1 + lm * vds); return [I, 2 * K * vov * (1 + lm * vds), K * vov * vov * lm];
  }
  stamp(M, V) {
    const sg = this.p ? -1 : 1;
    const rgs = sg * (V[this.g] - V[this.s]), rds = sg * (V[this.d] - V[this.s]);
    const vgs = lim(rgs, this.vgs, 0.6), vds = lim(rds, this.vds, 3);
    if (Math.abs(vgs - rgs) + Math.abs(vds - rds) > 1e-9 || Math.abs(vgs - this.vgs) + Math.abs(vds - this.vds) > 1e-6) this.ckt.noncon = true;
    this.vgs = vgs; this.vds = vds;
    let rev = vds < 0, I, gm, gds;
    if (!rev) [I, gm, gds] = this._eval(vgs, vds);
    else { [I, gm, gds] = this._eval(vgs - vds, -vds); I = -I; }   // sursa si drena schimba rolurile
    // curentul I intra in tranzistor prin D si iese prin S: f_d = I, f_s = -I
    let J;
    if (!rev) J = [[gds, gm, -gm - gds], [0, 0, 0], [-gds, -gm, gm + gds]];
    else { // I = -f(vgd, -vds): dI/dVd = gm + gds? derivam numeric simplu
      const e = 1e-6, f0 = I;
      const fI = (vg, vd, vs) => { const a = vg - vs, b = vd - vs; if (b >= 0) return this._eval(a, b)[0]; return -this._eval(a - b, -b)[0]; };
      const Vd = vds, Vg = vgs, Vs = 0;
      const dd = (fI(Vg, Vd + e, Vs) - f0) / e, dg = (fI(Vg + e, Vd, Vs) - f0) / e, ds = (fI(Vg, Vd, Vs + e) - f0) / e;
      J = [[dd, dg, ds], [0, 0, 0], [-dd, -dg, -ds]];
    }
    const Vs = V[this.s];
    M.nl([this.d, this.g, this.s], [Vs + sg * vds, Vs + sg * vgs, Vs], [sg * I, 0, -sg * I], J);
  }
  accept(V) {
    const sg = this.p ? -1 : 1;
    this.vgs = sg * (V[this.g] - V[this.s]); this.vds = sg * (V[this.d] - V[this.s]);
    this.Id = this.vds >= 0 ? this._eval(this.vgs, this.vds)[0] : -this._eval(this.vgs - this.vds, -this.vds)[0];
    if (Math.abs(this.Id) > this.Idmax) this.ckt.alert('id:' + this.id, 'pericol', (this.label || this.id) + ': curent de drena ' + fmt(Math.abs(this.Id), 'A') + ' peste maximul de ' + fmt(this.Idmax, 'A'), this);
    if (Math.abs(this.vgs) > 20) this.ckt.alert('vgs:' + this.id, 'pericol', (this.label || this.id) + ': tensiune grila-sursa peste 20 V', this);
  }
  power(V) { return Math.abs(this.Id * (V[this.d] - V[this.s])); }
  links() { return this.vgs > this.Vth ? [[this.d, this.s]] : []; }
  onBurn() { this.burnt = true; }
}

// amplificator operational comportamental: castig mare, iesire limitata de alimentare, rezistenta de iesire
class OpAmp {
  constructor(inp, inn, out, vcc, vee, o = {}) {
    this.t = [inp, inn, out, vcc, vee]; this.A = o.A || 1e5; this.Rout = o.Rout || 50; this.hiDrop = o.hiDrop ?? 1.5; this.loDrop = o.loDrop ?? 0.02;
    this.Iq = o.Iq || 0.0005; this.id = o.id || nid('U'); this.label = o.label; this.slew = o.slew || 0.3e6; this.vo = 0;
  }
  stamp(M, V) {
    const [p, n, o, cc, ee] = this.t;
    const vcc = V[cc], vee = V[ee];
    if (vcc - vee < 2.5) { M.g(o, ee, 1e-9); return; }                 // nealimentat
    const hi = vcc - this.hiDrop, lo = vee + this.loDrop, mid = (hi + lo) / 2, sw = (hi - lo) / 2;
    // limitarea pasului pe tensiunea diferentiala (altfel Newton oscileaza intre saturatii)
    const raw = V[p] - V[n], old = this.vdl || 0, D = Math.max(5 * sw / this.A, 0.5 * Math.abs(old));
    const vd = raw > old + D ? old + D : raw < old - D ? old - D : raw;
    if (vd !== raw) this.ckt.noncon = true;
    this.vdl = vd;
    const x = this.A * vd / sw, th = Math.tanh(Math.max(-20, Math.min(20, x)));
    const vo = mid + sw * th, dvo = this.A * (1 - th * th);
    // curent care iese din nodul o: (V[o] - vo)/Rout ; depinde de Vp, Vn
    const g = 1 / this.Rout;
    M.nl([o, p, n], [V[o], V[n] + vd, V[n]], [(V[o] - vo) * g, 0, 0], [[g, -dvo * g, dvo * g], [0, 0, 0], [0, 0, 0]]);
    M.g(cc, ee, this.Iq / Math.max(1, vcc - vee));                     // consum propriu
  }
  links() { return [[this.t[2], this.t[4]], [this.t[3], this.t[4]]]; }
}

// iesire logica (CMOS): sursa catre VCC sau GND cu rezistenta de iesire; nealimentata = gol
class LogicOut {
  constructor(o, vcc, gnd, opt = {}) { this.t = [o, vcc, gnd]; this.R = opt.R || 50; this.state = 0; this.hiz = false; this.id = opt.id || nid('O'); this.label = opt.label; this.Imax = opt.Imax || 0.025; this.I = 0; this.drop = opt.drop || 0; this.dropLo = opt.dropLo || 0; }
  stamp(M) {
    const [o, cc, gg] = this.t;
    if (this.hiz) return;
    const g = 1 / this.R;
    if (this.state) { M.g(o, cc, g); if (this.drop) M.i(o, cc, this.drop * g); }      // iesire sus = VCC - drop
    else { M.g(o, gg, g); if (this.dropLo) M.i(gg, o, this.dropLo * g); }
  }
  accept(V) {
    const [o, cc, gg] = this.t;
    this.I = this.hiz ? 0 : this.state ? (V[cc] - (this.drop || 0) - V[o]) / this.R : (V[gg] + (this.dropLo || 0) - V[o]) / this.R;
    if (Math.abs(this.I) > this.Imax) this.ckt.alert('lo:' + this.id, 'pericol', (this.label || this.id) + ': iesirea debiteaza ' + fmt(Math.abs(this.I), 'A') + ' (maxim ' + fmt(this.Imax, 'A') + ')', this);
  }
  links() { return this.hiz ? [] : [[this.t[0], this.state ? this.t[1] : this.t[2]]]; }
  power() { return this.I * this.I * this.R; }
}

// intrare CMOS: diode de protectie catre VCC si GND, curent de scurgere neglijabil
function inputClamp(ck, pin, vcc, gnd, label) {
  const d1 = ck.add(new Diode(pin, vcc, { Is: 1e-14, N: 1, Rs: 0, label: label + ' (dioda protectie)' }));
  const d2 = ck.add(new Diode(gnd, pin, { Is: 1e-14, N: 1, Rs: 0, label: label + ' (dioda protectie)' }));
  return [d1, d2];
}

// motor de curent continuu: R + L + t.e.m. proportionala cu turatia, inertie mecanica
class DCMotor {
  constructor(a, b, o = {}) {
    this.t = [a, b]; this.R = o.R || 6; this.L = o.L || 0.5e-3; this.k = o.k || 0.004; this.J = o.J || 2e-7; this.B = o.B || 2e-7; this.Tl = o.Tl || 1e-5;
    this.w = 0; this.i = 0; this.id = o.id || nid('MOT'); this.label = o.label; this.ang = 0;
  }
  stamp(M, V, h) {
    const e = this.k * this.w;
    const [a, b] = this.t;
    if (h <= 0) { const g = 1 / this.R; M.g(a, b, g); M.i(b, a, e * g); return; }
    const z = this.R + this.L / h, g = 1 / z;
    // v = R i + L di/dt + e -> i = (v - e + L/h i_ant)/z
    M.g(a, b, g); M.i(a, b, (this.L / h * this.i - e) * g);
  }
  accept(V, h) {
    const v = V[this.t[0]] - V[this.t[1]], e = this.k * this.w;
    if (h <= 0) { this.i = (v - e) / this.R; return; }
    const z = this.R + this.L / h; this.i = (v - e + this.L / h * this.i) / z;
    const Tm = this.k * this.i, fr = Math.sign(this.w) * this.Tl;
    let w = this.w + h * (Tm - this.B * this.w - fr) / this.J;
    if (Math.abs(this.w) < 1 && Math.abs(Tm) < this.Tl) w = 0;           // frecare statica
    this.w = w; this.ang += w * h;
  }
  rpm() { return this.w * 60 / (2 * Math.PI); }
  current() { return this.i; }
  links() { return [[this.t[0], this.t[1]]]; }
}

// element "comportamental": o functie preStep(V,t,h) decide starea (porti logice, 555, senzori digitali, microcontroler)
class Behavior {
  constructor(fn, o = {}) { this.preStep = fn; this.t = []; this.id = o.id || nid('B'); }
  stamp() {}
}

const SIM = { Circuit, Resistor, VSource, ISource, Switch, Capacitor, Inductor, Diode, makeLED, LED_CULORI, BJT, MOSFET, OpAmp, LogicOut, inputClamp, DCMotor, Behavior, fmt, VT, TAMB, nid };
if (typeof module !== 'undefined') module.exports = SIM; else window.SIM = SIM;
})();
