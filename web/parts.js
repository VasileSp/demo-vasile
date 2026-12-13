// parts.js - biblioteca de componente: desen, pini, parametri si modelul electric al fiecareia.
(function () {
'use strict';
const S = window.SIM;
const { Resistor, VSource, Switch, Capacitor, Inductor, Diode, makeLED, BJT, MOSFET, OpAmp, LogicOut, inputClamp, DCMotor, fmt } = S;

const PARTS = {};
const CATEGORII = ['Plăci', 'Alimentare', 'Pasive', 'Semiconductoare', 'Senzori', 'Intrări', 'Ieșiri', 'Circuite logice', 'Circuite analogice'];
function def(d) { PARTS[d.type] = d; }

// ---------------------------------------------------------------- ajutoare de desen
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function pinSvg(p) { return `<circle class="pin" data-pin="${esc(p.n)}" cx="${p.x}" cy="${p.y}" r="4"/>`; }
function txt(x, y, s, cls = 'lbl', anchor = 'middle', extra = '') { return `<text class="${cls}" x="${x}" y="${y}" text-anchor="${anchor}" ${extra}>${esc(s)}</text>`; }
const CUL_BENZI = ['#111', '#7a4a1e', '#e02020', '#ff8a14', '#f5e10a', '#1fa83a', '#1f5fe0', '#8a3fd0', '#8a8a8a', '#f4f4f4'];
function benzi(R) {
  const e = Math.floor(Math.log10(R) + 1e-9), m = Math.round(R / Math.pow(10, e - 1));
  let d1 = Math.floor(m / 10), d2 = m % 10, mult = e - 1;
  if (d1 >= 10) { d1 = 1; d2 = 0; mult++; }
  const mc = mult >= 0 && mult <= 9 ? CUL_BENZI[mult] : mult === -1 ? '#c9a227' : '#c0c0c0';
  return [CUL_BENZI[d1], CUL_BENZI[d2], mc, '#c9a227'];
}
function val(x, u) { return fmt(x, u).replace(' ', ''); }

// valori standard
const E12 = [1, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2];
const REZ = []; for (let d = 1; d <= 1e6; d *= 10) for (const e of E12) REZ.push(Math.round(e * d * 100) / 100);
const CONDS = [10e-12, 22e-12, 100e-12, 1e-9, 4.7e-9, 10e-9, 47e-9, 100e-9, 220e-9, 470e-9, 1e-6];
const ELECTR = [1e-6, 4.7e-6, 10e-6, 22e-6, 47e-6, 100e-6, 220e-6, 470e-6, 1000e-6, 2200e-6];

// ================================================================ PLACILE ARDUINO (UNO R3, UNO R4 Minima, UNO R4 WiFi)
// caracteristicile electrice care diferentiaza placile in simulare
const BOARDS = {
  uno: {
    nume: 'Arduino Uno R3', sub: 'R3', chip: 'ATmega328P', mhz: '16MHz', fqbn: 'arduino:avr:uno',
    Rpin: 25, warn: 0.020, max: 0.040, pull: 35000, vih: 0.6, vil: 0.3, tot: 0.200, i33: 0.150, Rth: 2400, dac: null, matrix: false,
    descriere: 'Placă cu ATmega328P (8 biți), 16 MHz, 5 V. Flash 32 KB, RAM 2 KB. PWM pe ~3,5,6,9,10,11, intrări analogice A0-A5 (10 biți). Maxim 40 mA pe pin (recomandat 20 mA), 200 mA în total.',
  },
  unor4m: {
    nume: 'Arduino UNO R4 Minima', sub: 'R4 MINIMA', chip: 'RA4M1', mhz: '48MHz', fqbn: 'arduino:renesas_uno:minima',
    Rpin: 60, warn: 0.008, max: 0.016, pull: 30000, vih: 0.8, vil: 0.2, tot: null, i33: 0.100, Rth: 5200, dac: 'A0', matrix: false,
    descriere: 'Placă cu Renesas RA4M1 (ARM Cortex-M4, 32 biți), 48 MHz, 5 V. Flash 256 KB, RAM 32 KB, USB-C, VIN 6-24 V. ATENȚIE: doar 8 mA pe pin (de 2-5 ori mai puțin decât la R3) - la LED folosește 470 Ω-1 kΩ. A0 are ieșire analogică reală (DAC).',
  },
  unor4w: {
    nume: 'Arduino UNO R4 WiFi', sub: 'R4 WIFI', chip: 'RA4M1', mhz: '48MHz', fqbn: 'arduino:renesas_uno:unor4wifi',
    Rpin: 60, warn: 0.008, max: 0.016, pull: 30000, vih: 0.8, vil: 0.2, tot: null, i33: 0.100, Rth: 5200, dac: 'A0', matrix: true,
    descriere: 'Ca R4 Minima (RA4M1, 48 MHz, 32 KB RAM, doar 8 mA pe pin, DAC pe A0) plus modul WiFi/Bluetooth ESP32-S3 și matrice de 12×8 LED-uri roșii comandată din program.',
  },
};

// pinul de microcontroler: iesire push-pull (rezistenta tipica a placii), intrare cu pull-up optional, diode de protectie
class McuPin {
  constructor(name, pin, vcc, opt) {
    const c = opt.cfg;
    this.name = name; this.t = [pin, vcc, 0]; this.mode = 'in'; this.level = 0; this.R = c.Rpin; this.cfg = c; this.id = S.nid('P'); this.label = 'Pin ' + name;
    this.pwm = opt.pwm; this.adc = opt.adc; this.I = 0; this.bit = 0; this.wave = null; this.dacV = 0;
    this.therm = { Rth: c.Rth, tau: 0.6, Tmax: 150, Twarn: 1e9, T: S.TAMB, mesaj: 'pinul a fost distrus (curent prea mare)' };
  }
  out() { return this.mode === 'out'; }
  drive(t) {      // nivelul efectiv al iesirii la momentul t (PWM / tone se comuta real)
    if (this.wave) { const ph = ((t - this.wave.t0) * this.wave.f) % 1; return ph < this.wave.duty ? 1 : 0; }
    return this.level;
  }
  stamp(M, V) {
    if (this.dead || this.mcu.off) return;
    const [p, cc] = this.t;
    if (this.mode === 'out') M.g(p, this._lvl ? cc : 0, 1 / this.R);
    else if (this.mode === 'dac') { const g = 1 / DAC_R; M.g(p, 0, g); M.i(0, p, this.dacV * g); }       // convertor digital-analogic
    else if (this.mode === 'pullup') M.g(p, cc, 1 / this.cfg.pull);
    else { M.g(p, 0, 1e-11); M.i(0, p, 1e-11 * this.mcu.noise); }   // intrare in aer: tensiunea "pluteste"
  }
  preStep(V, t) { this._lvl = this.drive(t); }
  accept(V) {
    const [p, cc] = this.t, c = this.cfg;
    if (this.dead || this.mcu.off) this.I = 0;
    else if (this.mode === 'out') this.I = ((this._lvl ? V[cc] : 0) - V[p]) / this.R;
    else if (this.mode === 'dac') this.I = (this.dacV - V[p]) / DAC_R;
    else this.I = 0;
    const a = Math.abs(this.I), ma = (x) => Math.round(x * 1000) + ' mA';
    if (a > c.max) this.ckt.alert('pin:' + this.name, 'pericol', 'Pin ' + this.name + ': curent ' + fmt(a, 'A') + ' - mult peste limita plăcii ' + c.nume + ' (' + ma(c.warn) + ' recomandat). Pinul se va distruge.', this);
    else if (a > c.warn * 1.02) this.ckt.alert('pin:' + this.name, 'atentie', 'Pin ' + this.name + ': curent ' + fmt(a, 'A') + ' (la ' + c.nume + ' recomandat sub ' + ma(c.warn) + ')', this);
    const cl = (this.clamp[0].Id || 0) + (this.clamp[1].Id || 0);
    if (cl > 0.001) this.ckt.alert('cl:' + this.name, 'pericol', 'Pin ' + this.name + ': tensiune ' + V[p].toFixed(2) + ' V în afara 0..VCC - curent prin diodele de protecție ' + fmt(cl, 'A'), this);
    if (cl > 0.02) { this.dead = true; this.ckt.alert('ars:' + this.id, 'ars', 'Pin ' + this.name + ': distrus de tensiune externă', this); }
  }
  power() { return this.I * this.I * (this.mode === 'dac' ? 0 : this.R); }
  links() { if (this.dead || this.mcu.off) return []; return this.mode === 'out' ? [[this.t[0], this._lvl ? this.t[1] : 0]] : this.mode === 'pullup' ? [[this.t[0], this.t[1]]] : this.mode === 'dac' ? [[this.t[0], 0]] : []; }
  onBurn() { this.burnt = true; }
}
const DAC_R = 1000;        // DAC-ul RA4M1 fara amplificator: iesire slaba, buna pentru semnale, nu pentru sarcini

const UNO_SUS = ['AREF', 'GND', 'D13', 'D12', 'D11', 'D10', 'D9', 'D8', '', 'D7', 'D6', 'D5', 'D4', 'D3', 'D2', 'D1', 'D0'];
const UNO_JOS = ['IOREF', 'RESET', '3V3', '5V', 'GND', 'GND', 'VIN', '', 'A0', 'A1', 'A2', 'A3', 'A4', 'A5'];
const PWM_UNO = new Set(['D3', 'D5', 'D6', 'D9', 'D10', 'D11']);
function unoPins() {
  const p = [];
  UNO_SUS.forEach((n, i) => { if (n) p.push({ n: i === 1 ? 'GND1' : n, lab: n, x: 150 + i * 20, y: 20 }); });
  UNO_JOS.forEach((n, i) => { if (n) p.push({ n: n === 'GND' ? (i === 4 ? 'GND2' : 'GND3') : n, lab: n, x: 170 + i * 20, y: 300 }); });
  return p;
}
const MX = { x: 140, y: 96, c: 9 };      // pozitia matricii LED pe R4 WiFi
function boardDef(type) {
  const c = BOARDS[type], r4 = type !== 'uno';
  def({
    type, nume: c.nume, cat: 'Plăci', w: 500, h: 320, unic: true, board: true, cfg: c,
    descriere: c.descriere,
    pins: unoPins(),
    params: [],
    svg() {
      let s = `<rect class="pcb${r4 ? ' r4' : ''}" x="0" y="0" width="500" height="320" rx="14"/>
        <path class="pcb-trace" d="M60 70 H140 V120 H300 M60 250 H120 V200 H330 V260 M380 120 V200 H460"/>
        ${r4 ? `<rect class="usb" x="-8" y="48" width="44" height="34" rx="12"/><text class="lbl-dim" x="14" y="98" text-anchor="middle">USB-C</text>`
             : `<rect class="usb" x="-14" y="40" width="70" height="56" rx="4"/><text class="lbl-dim" x="21" y="110" text-anchor="middle">USB</text>`}
        <rect class="jack" x="-10" y="210" width="62" height="60" rx="6"/><text class="lbl-dim" x="21" y="284" text-anchor="middle">${r4 ? '6-24V' : '7-12V'}</text>
        <rect class="chip" x="${r4 ? 300 : 250}" y="200" width="${r4 ? 64 : 200}" height="${r4 ? 64 : 44}" rx="3"/><text class="chip-t" x="${r4 ? 332 : 350}" y="${r4 ? 236 : 227}" text-anchor="middle">${c.chip}</text>
        ${r4 ? '' : `<rect class="chip" x="130" y="120" width="40" height="40" rx="2"/><text class="lbl-dim" x="150" y="175" text-anchor="middle">16U2</text>`}
        <rect class="xtal" x="${r4 ? 380 : 190}" y="${r4 ? 222 : 140}" width="34" height="14" rx="7"/><text class="lbl-dim" x="${r4 ? 397 : 207}" y="${r4 ? 252 : 170}" text-anchor="middle">${c.mhz}</text>
        ${c.matrix ? `<rect class="esp" x="370" y="62" width="92" height="44" rx="3"/><text class="lbl-dim" x="416" y="88" text-anchor="middle">ESP32-S3 WiFi</text>` : ''}
        <rect class="hdr" x="138" y="8" width="184" height="24" rx="3"/><rect class="hdr" x="318" y="8" width="164" height="24" rx="3"/>
        <rect class="hdr" x="158" y="288" width="144" height="24" rx="3"/><rect class="hdr" x="318" y="288" width="124" height="24" rx="3"/>
        <text class="brand" x="${c.matrix ? 330 : 330}" y="${c.matrix ? 150 : 120}" text-anchor="middle">UNO</text>
        <text class="lbl-dim${r4 ? ' sub-r4' : ''}" x="330" y="${c.matrix ? 168 : 140}" text-anchor="middle">${c.sub} · simulat</text>
        <circle class="led-off" data-led="L" cx="215" cy="58" r="5"/><text class="lbl-dim" x="215" y="76" text-anchor="middle">L</text>
        <circle class="led-off" data-led="TX" cx="245" cy="58" r="4"/><text class="lbl-dim" x="245" y="76" text-anchor="middle">TX</text>
        <circle class="led-off" data-led="RX" cx="268" cy="58" r="4"/><text class="lbl-dim" x="268" y="76" text-anchor="middle">RX</text>
        <circle class="led-off" data-led="ON" cx="440" cy="170" r="5"/><text class="lbl-dim" x="440" y="188" text-anchor="middle">ON</text>
        <circle class="btn-reset" data-act="reset" cx="90" cy="30" r="12"/><text class="lbl-dim" x="90" y="56" text-anchor="middle">RESET</text>`;
      if (c.matrix) {
        s += `<rect class="mx-bg" x="${MX.x - 5}" y="${MX.y - 5}" width="${12 * MX.c + 10}" height="${8 * MX.c + 10}" rx="3"/>`;
        for (let i = 0; i < 96; i++) s += `<rect class="mx" data-mx="${i}" x="${MX.x + (i % 12) * MX.c + 1.5}" y="${MX.y + Math.floor(i / 12) * MX.c + 2.5}" width="${MX.c - 3}" height="${MX.c - 5}" rx="1"/>`;
      }
      for (const p of this.pins) {
        const lab = p.lab.replace('D', '') + (PWM_UNO.has(p.lab) ? '~' : '');
        const up = p.y < 100;
        s += `<text class="pinlbl" x="${p.x}" y="${up ? 46 : 280}" text-anchor="middle" ${p.lab.length > 3 ? 'font-size="7"' : ''}>${esc(p.lab.startsWith('D') ? lab : p.lab === 'A0' && c.dac ? 'A0~' : p.lab)}</text>`;
        s += pinSvg(p);
      }
      s += txt(230, 46 + 14, 'DIGITAL (PWM ~)', 'lbl-dim', 'start', 'font-size="8"');
      s += txt(380, 266, c.dac ? 'ANALOG IN · A0 = DAC' : 'ANALOG IN', 'lbl-dim', 'middle', 'font-size="8"');
      s += txt(230, 266, 'POWER', 'lbl-dim', 'middle', 'font-size="8"');
      return s;
    },
    build(ck, N, p, inst) {
      const v5 = N('5V'), v33 = N('3V3'), vin = N('VIN'), rst = N('RESET'), aref = N('AREF'), ioref = N('IOREF');
      const usb = ck.add(new VSource(v5, 0, 5.0, 0.15, { label: 'USB 5V' }));
      const reg3 = ck.add(new VSource(v33, 0, 3.3, 0.6, { label: 'Regulator 3,3 V' }));
      ck.add(new Resistor(ioref, v5, 0.01)); ck.add(new Resistor(aref, v5, 2000));   // AREF legat intern prin condensator; aici rezistiv
      ck.add(new Resistor(rst, v5, 10000, { label: 'Rezistența de pull-up RESET' }));
      ck.add(new Resistor(vin, 0, 1e6));
      const mcu = { off: false, noise: 2.5, pins: {}, vcc: v5, rst, usb, reg3, inst, cfg: c, polyfuse: { T: 0, tripped: false }, servo: {}, tones: {}, serialTx: 0, matrix: c.matrix ? (inst.matrix || (inst.matrix = new Uint8Array(96))) : null };
      inst.mcu = mcu;
      for (const pp of this.pins) {
        const n = pp.n;
        if (!/^(D\d+|A\d)$/.test(n)) continue;
        const pin = new McuPin(n, N(n), v5, { pwm: PWM_UNO.has(n), adc: n[0] === 'A', cfg: c });
        pin.mcu = mcu; pin.clamp = S.inputClamp(ck, N(n), v5, 0, 'Pin ' + n);
        ck.add(pin); mcu.pins[n] = pin;
      }
      // monitorizarea alimentarii: siguranta USB (500 mA), regulatorul de 3,3 V, supratensiune pe 5 V, brown-out
      ck.add({
        t: [], id: 'uno-pwr', stamp() {},
        preStep() { mcu.noise = Math.max(0, Math.min(5, mcu.noise + (Math.random() - 0.5) * 0.6)); },
        accept(V, h) {
          const I = usb.current(V), pf = mcu.polyfuse;
          pf.I = I;
          if (h > 0) {
            pf.T += ((I > 0.5 ? (I / 0.5) ** 2 : 0) - pf.T * 0.5) * h;
            if (!pf.tripped && pf.T > 0.3) { pf.tripped = true; usb.Ri = 30; ck.alert('polyfuse', 'ars', 'Siguranța USB (500 mA) a declanșat - consum ' + fmt(I, 'A') + '. Scurtcircuit pe 5V sau consumator prea mare!', this); }
            if (pf.tripped && I < 0.05 && pf.T < 0.02) { pf.tripped = false; usb.Ri = 0.15; }
          }
          if (I > 0.45) ck.alert('usb', 'pericol', 'Consum pe 5V: ' + fmt(I, 'A') + ' (portul USB dă maxim 500 mA)', this);
          if (I > 3) ck.alert('scurt5v', 'pericol', 'SCURTCIRCUIT între 5V și GND!', this);
          const I3 = reg3.current(V);
          if (I3 > c.i33) ck.alert('reg3', 'pericol', 'Ieșirea de 3,3 V e suprasolicitată: ' + fmt(I3, 'A') + ' (maxim ' + Math.round(c.i33 * 1000) + ' mA)', this);
          if (I3 < -0.01) ck.alert('reg3i', 'pericol', 'Se injectează curent în pinul 3V3 - acolo nu se leagă o sursă!', this);
          if (V[v5] > 5.8) { ck.alert('vcc-hi', 'ars', 'Tensiune ' + V[v5].toFixed(1) + ' V pe 5V - microcontrolerul s-a ars (maxim 6 V)', this); mcu.burnt = true; }
          let tot = 0; for (const k in mcu.pins) tot += Math.abs(mcu.pins[k].I);
          mcu.totalI = tot;
          if (c.tot && tot > c.tot) ck.alert('tot', 'pericol', 'Curentul total prin pinii microcontrolerului: ' + fmt(tot, 'A') + ' (maxim ' + Math.round(c.tot * 1000) + ' mA)', this);
          mcu.vcc_v = V[v5];
          const off = mcu.burnt || V[v5] < 2.7 || V[rst] < 1.5;
          if (off && !mcu.off) mcu.resetReq = true;
          mcu.off = off;
        },
      });
    },
    live(inst, g, ck, sim) {
      const m = inst.mcu; if (!m) return;
      const L = m.pins.D13, on = !m.off && L && L.mode === 'out' && L._lvl;
      setLed(g, 'L', on ? '#ffb020' : null);
      setLed(g, 'ON', m.vcc_v > 4 ? '#30ff7a' : null);
      setLed(g, 'TX', sim.t - (m.txT || -1) < 0.05 ? '#ffd21f' : null);
      setLed(g, 'RX', sim.t - (m.rxT || -1) < 0.05 ? '#ffd21f' : null);
      if (m.matrix) {
        const k = m.off ? '' : Array.prototype.join.call(m.matrix, '');
        if (g._mxk !== k) { g._mxk = k;      // cheia sta pe desen: un desen nou se actualizeaza
          for (const r of g.querySelectorAll('[data-mx]')) r.classList.toggle('lit', !m.off && !!m.matrix[+r.dataset.mx]); }
      }
    },
  });
}
boardDef('uno'); boardDef('unor4m'); boardDef('unor4w');
function setLed(g, k, col) {
  const e = g.querySelector(`[data-led="${k}"]`); if (!e) return;
  if (col) { e.setAttribute('class', 'led-on'); e.style.fill = col; e.style.filter = `drop-shadow(0 0 6px ${col})`; }
  else { e.setAttribute('class', 'led-off'); e.style.fill = ''; e.style.filter = ''; }
}

// ================================================================ ALIMENTARE
def({
  type: 'baterie9', nume: 'Baterie 9 V', cat: 'Alimentare', w: 60, h: 90,
  descriere: 'Baterie alcalină 9 V, rezistență internă ~1,5 Ω.',
  pins: [{ n: '+', x: 20, y: 0 }, { n: '-', x: 40, y: 0 }],
  params: [{ k: 'E', nume: 'Tensiune', tip: 'num', unit: 'V', def: 9, min: 0, max: 9.6 }],
  svg(p) { return `<rect class="bat" x="5" y="12" width="50" height="76" rx="5"/><rect class="bat-top" x="5" y="12" width="50" height="16" rx="4"/>
     <circle class="term" cx="20" cy="8" r="5"/><rect class="term" x="35" y="3" width="10" height="10" rx="1"/>
     ${txt(30, 58, p.E + 'V', 'big')}${txt(14, 26, '+', 'lbl-w')}${txt(46, 26, '−', 'lbl-w')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.src = ck.add(new VSource(N('+'), N('-'), p.E, 1.5, { label: 'Baterie 9 V' })); },
  info(inst, V) { return 'Curent debitat: ' + fmt(inst.src.current(V), 'A'); },
});
def({
  type: 'bateriiAA', nume: 'Baterii 2×AA (3 V)', cat: 'Alimentare', w: 120, h: 50,
  descriere: 'Suport cu două baterii AA în serie, 3 V, rezistență internă ~0,3 Ω.',
  pins: [{ n: '+', x: 120, y: 20 }, { n: '-', x: 0, y: 20 }],
  params: [],
  svg() { return `<rect class="bat" x="8" y="5" width="104" height="30" rx="4"/><rect class="bat-top" x="60" y="5" width="52" height="30" rx="4"/>
     ${txt(36, 25, '1.5V', 'lbl-w')}${txt(86, 25, '1.5V', 'lbl-w')}<line class="leg-red" x1="112" y1="20" x2="120" y2="20"/><line class="leg" x1="0" y1="20" x2="8" y2="20"/>${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.src = ck.add(new VSource(N('+'), N('-'), 3.0, 0.3, { label: 'Baterii 2×AA' })); },
  info(inst, V) { return 'Curent debitat: ' + fmt(inst.src.current(V), 'A'); },
});
def({
  type: 'sursa', nume: 'Sursă de laborator', cat: 'Alimentare', w: 100, h: 80,
  descriere: 'Sursă reglabilă 0-30 V cu limitare de curent (trece în regim de curent constant).',
  pins: [{ n: '+', x: 30, y: 80 }, { n: '-', x: 70, y: 80 }],
  params: [{ k: 'E', nume: 'Tensiune', tip: 'num', unit: 'V', def: 12, min: 0, max: 30, slider: true, step: 0.1 }, { k: 'Ilim', nume: 'Limită curent', tip: 'num', unit: 'A', def: 1, min: 0.01, max: 5 }],
  svg(p) { return `<rect class="psu" x="0" y="0" width="100" height="70" rx="6"/><rect class="lcd" x="10" y="8" width="80" height="26" rx="3"/>
     <text class="lcd-t" data-v="disp" x="50" y="27" text-anchor="middle">${(+p.E).toFixed(1)}V</text>
     <circle class="term-red" cx="30" cy="54" r="7"/><circle class="term-blk" cx="70" cy="54" r="7"/>${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    const src = ck.add(new VSource(N('+'), N('-'), +p.E, 0.01, { label: 'Sursa' })); inst.src = src; inst.cc = false;
    ck.add({ t: [], id: S.nid('cc'), stamp() {}, preStep(V) {
      // regim CC: daca s-ar depasi limita, sursa isi scade tensiunea
      const I = src.current(V);
      if (I > +p.Ilim * 1.001 || (inst.cc && src.E < +p.E)) { src.E = Math.max(0, Math.min(+p.E, src.E - (I - +p.Ilim) * 2)); inst.cc = src.E < +p.E - 1e-3; } else inst.cc = false;
    } });
  },
  live(inst, g, ck) { const e = g.querySelector('[data-v="disp"]'); if (e) e.textContent = inst.cc ? 'CC ' + fmt(inst.src.current(ck.V), 'A') : inst.src.E.toFixed(1) + 'V'; },
  info(inst, V) { return 'Curent: ' + fmt(inst.src.current(V), 'A') + (inst.cc ? ' — LIMITARE DE CURENT' : ''); },
});
def({
  type: 'gnd', nume: 'Masă (GND)', cat: 'Alimentare', w: 30, h: 30,
  descriere: 'Punctul de 0 V comun. Orice pin legat aici e conectat la masa plăcii.',
  pins: [{ n: 'GND', x: 10, y: 0 }],
  params: [],
  svg() { return `<path class="sym" d="M10 0 V12 M0 12 H20 M3 17 H17 M7 22 H13"/>${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { ck.add(new Resistor(N('GND'), 0, 1e-3)); },
});

// ================================================================ PASIVE
def({
  type: 'rezistor', nume: 'Rezistor', cat: 'Pasive', w: 80, h: 20,
  descriere: 'Rezistor cu peliculă, toleranță 5%. Codul culorilor se actualizează automat. Se arde dacă puterea depășește mult valoarea nominală.',
  pins: [{ n: '1', x: 0, y: 10 }, { n: '2', x: 80, y: 10 }],
  params: [{ k: 'R', nume: 'Rezistență', tip: 'sel', unit: 'Ω', def: 220, opts: REZ }, { k: 'P', nume: 'Putere', tip: 'sel', unit: 'W', def: 0.25, opts: [0.125, 0.25, 0.5, 1, 2, 5] }],
  svg(p, inst) {
    const b = benzi(+p.R);
    return `<line class="leg" x1="0" y1="10" x2="80" y2="10"/><rect class="${inst && inst.burnt ? 'res-burnt' : 'res'}" x="18" y="2" width="44" height="16" rx="7"/>
      ${b.map((c, i) => `<rect x="${25 + i * 8 + (i === 3 ? 4 : 0)}" y="2" width="4" height="16" fill="${c}"/>`).join('')}
      ${txt(40, -4, val(+p.R, 'Ω'), 'lbl')}${this.pins.map(pinSvg).join('')}`;
  },
  build(ck, N, p, inst) { inst.el = ck.add(new Resistor(N('1'), N('2'), +p.R, { P: +p.P, label: inst.nume })); },
  info(inst, V) { const r = inst.el; return `I = ${fmt(Math.abs(r.current(V)), 'A')}, P = ${fmt(r.power(V), 'W')} din ${fmt(+inst.p.P, 'W')}, T = ${Math.round(r.therm ? r.therm.T : 25)} °C`; },
  live(inst, g) { heatGlow(g, inst.el); },
});
function heatGlow(g, el) {
  const T = el && el.therm ? el.therm.T : 25, burnt = el && (el.burnt || el.dead);
  g.classList.toggle('burnt', !!burnt);
  g.classList.toggle('hot', !burnt && T > 90);
}
def({
  type: 'pot', nume: 'Potențiometru', cat: 'Intrări', w: 60, h: 60,
  descriere: 'Rezistor variabil cu 3 terminale. Cursorul (W) împarte rezistența între capete. Mută cursorul cu glisorul din panoul din dreapta sau cu rotița mouse-ului pe componentă.',
  pins: [{ n: 'A', x: 10, y: 60 }, { n: 'W', x: 30, y: 60 }, { n: 'B', x: 50, y: 60 }],
  params: [{ k: 'R', nume: 'Rezistență', tip: 'sel', unit: 'Ω', def: 10000, opts: [1000, 4700, 10000, 47000, 100000] }, { k: 'pos', nume: 'Poziție', tip: 'num', unit: '%', def: 50, min: 0, max: 100, slider: true, live: true }],
  svg(p) { return `<rect class="pot" x="2" y="6" width="56" height="42" rx="6"/><circle class="knob" cx="30" cy="27" r="15"/>
     <line class="knob-mark" data-v="knob" x1="30" y1="27" x2="30" y2="14" transform="rotate(${-135 + 2.7 * p.pos} 30 27)"/>
     <line class="leg" x1="10" y1="48" x2="10" y2="60"/><line class="leg" x1="30" y1="48" x2="30" y2="60"/><line class="leg" x1="50" y1="48" x2="50" y2="60"/>
     ${txt(30, -3, val(+p.R, 'Ω'))}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.r1 = ck.add(new Resistor(N('A'), N('W'), 1, { label: inst.nume })); inst.r2 = ck.add(new Resistor(N('W'), N('B'), 1, { label: inst.nume })); this.update(inst); },
  update(inst) { const x = Math.max(0.001, Math.min(0.999, inst.p.pos / 100)); inst.r1.R = inst.p.R * x + 0.5; inst.r2.R = inst.p.R * (1 - x) + 0.5; },
  live(inst, g) { const k = g.querySelector('[data-v="knob"]'); if (k) k.setAttribute('transform', `rotate(${-135 + 2.7 * inst.p.pos} 30 27)`); },
  wheel: 'pos',
  info(inst, V) { return 'Tensiune pe cursor: ' + V[inst.r1.t[1]].toFixed(3) + ' V'; },
});
def({
  type: 'condensator', nume: 'Condensator ceramic', cat: 'Pasive', w: 40, h: 50,
  descriere: 'Condensator nepolarizat (ceramic), 50 V.',
  pins: [{ n: '1', x: 10, y: 50 }, { n: '2', x: 30, y: 50 }],
  params: [{ k: 'C', nume: 'Capacitate', tip: 'sel', unit: 'F', def: 100e-9, opts: CONDS }],
  svg(p) { return `<line class="leg" x1="10" y1="22" x2="10" y2="50"/><line class="leg" x1="30" y1="22" x2="30" y2="50"/><ellipse class="cer" cx="20" cy="16" rx="17" ry="14"/>
     ${txt(20, 20, val(+p.C, 'F'), 'lbl-s')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Capacitor(N('1'), N('2'), +p.C, { Vmax: 50, label: inst.nume })); },
  info(inst, V) { return 'Tensiune: ' + inst.el.v.toFixed(3) + ' V, curent: ' + fmt(inst.el.i, 'A'); },
  live(inst, g) { g.classList.toggle('burnt', !!inst.el.blown); },
});
def({
  type: 'electrolitic', nume: 'Condensator electrolitic', cat: 'Pasive', w: 40, h: 70,
  descriere: 'Condensator polarizat. ATENȚIE la polaritate: montat invers sau peste tensiunea nominală, explodează.',
  pins: [{ n: '+', x: 10, y: 70 }, { n: '-', x: 30, y: 70 }],
  params: [{ k: 'C', nume: 'Capacitate', tip: 'sel', unit: 'F', def: 100e-6, opts: ELECTR }, { k: 'Vmax', nume: 'Tensiune nominală', tip: 'sel', unit: 'V', def: 16, opts: [6.3, 10, 16, 25, 35, 50] }],
  svg(p) { return `<line class="leg" x1="10" y1="48" x2="10" y2="70"/><line class="leg" x1="30" y1="48" x2="30" y2="70"/><rect class="elco" x="2" y="2" width="36" height="48" rx="6"/>
     <rect class="elco-stripe" x="28" y="2" width="8" height="48"/>${txt(32, 30, '−', 'lbl-w')}${txt(16, 24, val(+p.C, 'F'), 'lbl-s')}${txt(16, 38, p.Vmax + 'V', 'lbl-s')}${txt(4, 66, '+', 'lbl', 'start')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Capacitor(N('+'), N('-'), +p.C, { polar: true, Vmax: +p.Vmax, label: inst.nume })); },
  info(inst, V) { return 'Tensiune: ' + inst.el.v.toFixed(3) + ' V, curent: ' + fmt(inst.el.i, 'A'); },
  live(inst, g) { g.classList.toggle('burnt', !!inst.el.blown); },
});
def({
  type: 'bobina', nume: 'Bobină', cat: 'Pasive', w: 80, h: 30,
  descriere: 'Inductanță cu rezistența firului în serie.',
  pins: [{ n: '1', x: 0, y: 20 }, { n: '2', x: 80, y: 20 }],
  params: [{ k: 'L', nume: 'Inductanță', tip: 'sel', unit: 'H', def: 1e-3, opts: [10e-6, 100e-6, 1e-3, 10e-3, 100e-3, 1] }, { k: 'R', nume: 'Rezistența firului', tip: 'num', unit: 'Ω', def: 1, min: 0.01, max: 1000 }],
  svg(p) { return `<line class="leg" x1="0" y1="20" x2="14" y2="20"/><line class="leg" x1="66" y1="20" x2="80" y2="20"/><path class="coil" d="M14 20 q6 -18 13 0 q6 -18 13 0 q6 -18 13 0 q6 -18 13 0"/>${txt(40, -2, val(+p.L, 'H'))}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Inductor(N('1'), N('2'), +p.L, { R: +p.R, label: inst.nume })); },
  info(inst) { return 'Curent: ' + fmt(inst.el.iL, 'A'); },
});

// ================================================================ SEMICONDUCTOARE
def({
  type: 'led', nume: 'LED', cat: 'Ieșiri', w: 40, h: 70,
  descriere: 'Diodă luminescentă. Picior lung = anod (+), scurt = catod (−). Curent recomandat 5-20 mA, maxim 30 mA. Fără rezistență serie se arde.',
  pins: [{ n: 'A', x: 10, y: 70 }, { n: 'K', x: 30, y: 70 }],
  params: [{ k: 'culoare', nume: 'Culoare', tip: 'sel', def: 'rosu', opts: ['rosu', 'galben', 'verde', 'albastru', 'alb'] }],
  svg(p) { const c = S.LED_CULORI[p.culoare].col;
    return `<line class="leg" x1="10" y1="40" x2="10" y2="70"/><path class="leg" d="M30 40 V58 L30 70"/>
      <path class="led-body" data-v="dome" d="M4 42 V18 a16 16 0 0 1 32 0 V42 Z" style="--c:${c}"/><rect class="led-rim" x="1" y="38" width="38" height="6" rx="2" style="--c:${c}"/>
      ${txt(6, 66, '+', 'lbl', 'middle')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(makeLED(N('A'), N('K'), p.culoare, { label: inst.nume })); inst.b = 0; },
  live(inst, g, ck, sim) { ledLive(g, inst, inst.el, '[data-v="dome"]', sim); },
  info(inst, V) { const d = inst.el; return `I = ${fmt(d.Id, 'A')}, Vf = ${(V[d.a] - V[d.k]).toFixed(2)} V, T = ${Math.round(d.therm.T)} °C` + (d.dead ? ' — ARS' : ''); },
});
// luminozitatea urmareste curentul cu inertia ochiului (~20 ms), deci PWM-ul se vede ca intensitate
function ledLive(g, inst, d, sel, sim) {
  const e = g.querySelector(sel); if (!e) return;
  const b = inst['b' + sel] = (inst['b' + sel] || 0) * 0.6 + 0.4 * (d.avgB != null ? d.avgB : d.brightness());
  const dead = d.dead;
  e.style.setProperty('--b', dead ? 0 : Math.min(1, b).toFixed(3));
  e.classList.toggle('lit', !dead && b > 0.02);
  e.classList.toggle('dead', !!dead);
}
def({
  type: 'ledrgb', nume: 'LED RGB (catod comun)', cat: 'Ieșiri', w: 60, h: 80,
  descriere: 'Trei LED-uri (roșu, verde, albastru) cu catodul comun. Fiecare culoare are nevoie de rezistența ei.',
  pins: [{ n: 'R', x: 0, y: 80 }, { n: 'K', x: 20, y: 80 }, { n: 'G', x: 40, y: 80 }, { n: 'B', x: 60, y: 80 }],
  params: [],
  svg() { return `${[0, 20, 40, 60].map((x) => `<line class="leg" x1="${x}" y1="46" x2="${x}" y2="80"/>`).join('')}
     <path class="led-body rgb" data-v="dome" d="M8 48 V20 a22 22 0 0 1 44 0 V48 Z" style="--c:#fff"/>${txt(0, 92, 'R', 'lbl-s')}${txt(20, 92, '−', 'lbl-s')}${txt(40, 92, 'G', 'lbl-s')}${txt(60, 92, 'B', 'lbl-s')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.r = ck.add(makeLED(N('R'), N('K'), 'rosu', { label: inst.nume + ' (roșu)' })); inst.g = ck.add(makeLED(N('G'), N('K'), 'verde', { label: inst.nume + ' (verde)' })); inst.bl = ck.add(makeLED(N('B'), N('K'), 'albastru', { label: inst.nume + ' (albastru)' })); },
  live(inst, g) {
    const e = g.querySelector('[data-v="dome"]'); if (!e) return;
    const f = (d) => (d.dead ? 0 : Math.min(1, d.avgB != null ? d.avgB : d.brightness()));
    inst.cr = (inst.cr || 0) * 0.6 + 0.4 * f(inst.r); inst.cg = (inst.cg || 0) * 0.6 + 0.4 * f(inst.g); inst.cb = (inst.cb || 0) * 0.6 + 0.4 * f(inst.bl);
    const m = Math.max(inst.cr, inst.cg, inst.cb);
    const c = `rgb(${Math.round(inst.cr * 255)},${Math.round(inst.cg * 255)},${Math.round(inst.cb * 255)})`;
    e.style.setProperty('--c', m > 0.02 ? c : '#ccc'); e.style.setProperty('--b', m.toFixed(3)); e.classList.toggle('lit', m > 0.02);
  },
  info(inst) { return `R ${fmt(inst.r.Id, 'A')}, G ${fmt(inst.g.Id, 'A')}, B ${fmt(inst.bl.Id, 'A')}`; },
});
const DIODE_TIP = {
  '1N4148': { Is: 2.52e-9, N: 1.752, Rs: 0.568, BV: 100, IBV: 1e-6, therm: { Rth: 350, tau: 1, Tmax: 200, mesaj: 'dioda s-a ars' } },
  '1N4007': { Is: 7e-9, N: 1.8, Rs: 0.042, BV: 1000, IBV: 5e-6, therm: { Rth: 100, tau: 3, Tmax: 175, mesaj: 'dioda s-a ars' } },
  'Zener 5V1': { Is: 1e-12, N: 1.1, Rs: 1, BV: 5.1, IBV: 5e-3, NBV: 1.5, therm: { Rth: 300, tau: 1, Tmax: 175, mesaj: 'dioda Zener s-a ars' } },
  'Zener 3V3': { Is: 1e-12, N: 1.1, Rs: 1, BV: 3.3, IBV: 5e-3, NBV: 2.5, therm: { Rth: 300, tau: 1, Tmax: 175, mesaj: 'dioda Zener s-a ars' } },
  'Schottky 1N5819': { Is: 3e-6, N: 1.1, Rs: 0.05, BV: 40, IBV: 1e-4, therm: { Rth: 100, tau: 3, Tmax: 150, mesaj: 'dioda s-a ars' } },
};
def({
  type: 'dioda', nume: 'Diodă', cat: 'Semiconductoare', w: 80, h: 20,
  descriere: '1N4148 (semnal), 1N4007 (redresor, 1 A), Schottky, Zener. Banda albă = catodul. Pune o 1N4007 invers pe bobina releului/motorului!',
  pins: [{ n: 'A', x: 0, y: 10 }, { n: 'K', x: 80, y: 10 }],
  params: [{ k: 'tip', nume: 'Tip', tip: 'sel', def: '1N4007', opts: Object.keys(DIODE_TIP) }],
  svg(p) { const z = p.tip.startsWith('Zener'), sm = p.tip === '1N4148';
    return `<line class="leg" x1="0" y1="10" x2="80" y2="10"/><rect class="${sm ? 'dio-glass' : 'dio'}" x="22" y="3" width="36" height="14" rx="3"/><rect class="dio-band" x="50" y="3" width="5" height="14"/>
     ${txt(40, -3, p.tip, 'lbl-s')}${z ? txt(40, 32, 'Z', 'lbl-s') : ''}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Diode(N('A'), N('K'), Object.assign({ label: inst.nume + ' ' + p.tip }, DIODE_TIP[p.tip]))); },
  info(inst, V) { const d = inst.el; return `I = ${fmt(d.Id, 'A')}, V = ${(V[d.a] - V[d.k]).toFixed(3)} V`; },
  live(inst, g) { heatGlow(g, inst.el); },
});
const BJT_TIP = {
  'BC547 (NPN)': { BF: 300, Is: 2e-14, VCEO: 45, Icmax: 0.1, Rth: 250 },
  '2N2222 (NPN)': { BF: 150, Is: 1.4e-14, VCEO: 40, Icmax: 0.6, Rth: 200 },
  'BD139 (NPN putere)': { BF: 100, Is: 5e-13, VCEO: 80, Icmax: 1.5, Rth: 100 },
  'BC557 (PNP)': { BF: 250, Is: 2e-14, VCEO: 45, Icmax: 0.1, Rth: 250, pnp: true },
  '2N2907 (PNP)': { BF: 150, Is: 1.4e-14, VCEO: 60, Icmax: 0.6, Rth: 200, pnp: true },
};
def({
  type: 'bjt', nume: 'Tranzistor bipolar', cat: 'Semiconductoare', w: 50, h: 70,
  descriere: 'Tranzistor NPN/PNP. Pinii, cu fața plată spre tine: C-B-E (stânga → dreapta). Comandat din Arduino prin rezistență în bază (~1 kΩ).',
  pins: [{ n: 'C', x: 5, y: 70 }, { n: 'B', x: 25, y: 70 }, { n: 'E', x: 45, y: 70 }],
  params: [{ k: 'tip', nume: 'Tip', tip: 'sel', def: 'BC547 (NPN)', opts: Object.keys(BJT_TIP) }],
  svg(p) { return `${[5, 25, 45].map((x) => `<line class="leg" x1="${x}" y1="36" x2="${x}" y2="70"/>`).join('')}<path class="to92" d="M2 38 V14 a23 23 0 0 1 46 0 V38 Z"/>
     ${txt(25, 24, p.tip.split(' ')[0], 'lbl-w', 'middle', 'font-size="8"')}${txt(5, 82, 'C', 'lbl-s')}${txt(25, 82, 'B', 'lbl-s')}${txt(45, 82, 'E', 'lbl-s')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new BJT(N('C'), N('B'), N('E'), Object.assign({ label: inst.nume + ' ' + p.tip.split(' ')[0] }, BJT_TIP[p.tip]))); },
  info(inst, V) { const q = inst.el; return `Ic = ${fmt(q.Ic, 'A')}, Ib = ${fmt(q.Ib, 'A')}, Vce = ${(Math.abs(V[q.c] - V[q.e])).toFixed(2)} V, T = ${Math.round(q.therm.T)} °C`; },
  live(inst, g) { heatGlow(g, inst.el); },
});
const MOS_TIP = {
  '2N7000 (N)': { Vth: 2.1, K: 0.1, VDS: 60, Idmax: 0.2, Rth: 312 },
  'IRLZ44N (N, logic)': { Vth: 1.6, K: 8, VDS: 55, Idmax: 47, Rth: 62 },
  'IRF540 (N, NU e logic)': { Vth: 3.6, K: 2.5, VDS: 100, Idmax: 28, Rth: 62 },
  'IRF9540 (P)': { Vth: 3.5, K: 1.5, VDS: 100, Idmax: 19, Rth: 62, pch: true },
};
def({
  type: 'mosfet', nume: 'Tranzistor MOSFET', cat: 'Semiconductoare', w: 50, h: 80,
  descriere: 'MOSFET cu canal indus. Pini G-D-S. IRF540 NU se deschide complet la 5 V (nu e „logic level”) - simularea arată asta.',
  pins: [{ n: 'G', x: 5, y: 80 }, { n: 'D', x: 25, y: 80 }, { n: 'S', x: 45, y: 80 }],
  params: [{ k: 'tip', nume: 'Tip', tip: 'sel', def: 'IRLZ44N (N, logic)', opts: Object.keys(MOS_TIP) }],
  svg(p) { return `${[5, 25, 45].map((x) => `<line class="leg" x1="${x}" y1="48" x2="${x}" y2="80"/>`).join('')}<rect class="tab" x="5" y="0" width="40" height="16" rx="2"/><circle class="hole" cx="25" cy="8" r="4"/>
     <rect class="to220" x="0" y="14" width="50" height="36" rx="2"/>${txt(25, 36, p.tip.split(' ')[0], 'lbl-w', 'middle', 'font-size="8"')}${txt(5, 92, 'G', 'lbl-s')}${txt(25, 92, 'D', 'lbl-s')}${txt(45, 92, 'S', 'lbl-s')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new MOSFET(N('D'), N('G'), N('S'), Object.assign({ label: inst.nume + ' ' + p.tip.split(' ')[0] }, MOS_TIP[p.tip]))); },
  info(inst, V) { const m = inst.el; return `Id = ${fmt(m.Id, 'A')}, Vgs = ${(V[m.g] - V[m.s]).toFixed(2)} V, Vds = ${(V[m.d] - V[m.s]).toFixed(2)} V, P = ${fmt(m.power(V), 'W')}`; },
  live(inst, g) { heatGlow(g, inst.el); },
});

// ================================================================ SENZORI
def({
  type: 'ldr', nume: 'Fotorezistor (LDR)', cat: 'Senzori', w: 40, h: 60,
  descriere: 'GL5528: ~10 kΩ la 10 lux, ~1 MΩ la întuneric. Se folosește în divizor cu un rezistor de 10 kΩ, citit pe un pin analogic.',
  pins: [{ n: '1', x: 10, y: 60 }, { n: '2', x: 30, y: 60 }],
  params: [{ k: 'lux', nume: 'Lumină', tip: 'num', unit: 'lux', def: 300, min: 0, max: 10000, slider: true, log: true, live: true }],
  svg() { return `<line class="leg" x1="10" y1="32" x2="10" y2="60"/><line class="leg" x1="30" y1="32" x2="30" y2="60"/><circle class="ldr" cx="20" cy="18" r="16"/>
     <path class="ldr-z" d="M9 12 H28 V16 H12 V20 H28 V24 H12"/>${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Resistor(N('1'), N('2'), 1e4, { label: inst.nume })); this.update(inst); },
  update(inst) { const l = Math.max(0.01, +inst.p.lux); inst.el.R = Math.min(2e6, 10000 * Math.pow(l / 10, -0.7)); },
  info(inst) { return 'Rezistență: ' + fmt(inst.el.R, 'Ω') + ' la ' + inst.p.lux + ' lux'; },
  wheel: 'lux',
});
def({
  type: 'ntc', nume: 'Termistor NTC 10k', cat: 'Senzori', w: 40, h: 60,
  descriere: 'Rezistența scade cu temperatura: 10 kΩ la 25 °C, B = 3950. Se citește în divizor cu 10 kΩ.',
  pins: [{ n: '1', x: 10, y: 60 }, { n: '2', x: 30, y: 60 }],
  params: [{ k: 'T', nume: 'Temperatură', tip: 'num', unit: '°C', def: 25, min: -40, max: 125, slider: true, live: true }],
  svg() { return `<line class="leg" x1="10" y1="26" x2="10" y2="60"/><line class="leg" x1="30" y1="26" x2="30" y2="60"/><ellipse class="ntc" cx="20" cy="16" rx="14" ry="14"/>${txt(20, 20, 'NTC', 'lbl-s')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Resistor(N('1'), N('2'), 1e4, { label: inst.nume })); this.update(inst); },
  update(inst) { const T = +inst.p.T + 273.15; inst.el.R = 10000 * Math.exp(3950 * (1 / T - 1 / 298.15)); },
  info(inst) { return 'Rezistență: ' + fmt(inst.el.R, 'Ω'); },
  wheel: 'T',
});
def({
  type: 'lm35', nume: 'Senzor temperatură LM35', cat: 'Senzori', w: 50, h: 70,
  descriere: 'Ieșire 10 mV/°C (25 °C → 0,25 V). Alimentare 4-30 V. Pini, cu fața plată spre tine: +Vs, OUT, GND.',
  pins: [{ n: '+Vs', x: 5, y: 70 }, { n: 'OUT', x: 25, y: 70 }, { n: 'GND', x: 45, y: 70 }],
  params: [{ k: 'T', nume: 'Temperatură', tip: 'num', unit: '°C', def: 25, min: 0, max: 150, slider: true, live: true }],
  svg() { return `${[5, 25, 45].map((x) => `<line class="leg" x1="${x}" y1="36" x2="${x}" y2="70"/>`).join('')}<path class="to92" d="M2 38 V14 a23 23 0 0 1 46 0 V38 Z"/>${txt(25, 26, 'LM35', 'lbl-w', 'middle', 'font-size="9"')}
     ${txt(5, 82, '+', 'lbl-s')}${txt(25, 82, 'OUT', 'lbl-s')}${txt(45, 82, '−', 'lbl-s')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    const vs = N('+Vs'), o = N('OUT'), g = N('GND');
    ck.add(new Resistor(vs, g, 80000));
    const src = inst.src = ck.add(new VSource(o, g, 0, 20, { label: 'LM35' }));
    ck.add({ t: [], id: S.nid('lm'), stamp() {}, preStep(V) { const s = V[vs] - V[g]; src.E = s >= 3.9 ? Math.min(+inst.p.T * 0.01, s - 1.5) : 0; src.Ri = s >= 3.9 ? 20 : 1e9; } });
  },
  info(inst, V) { return 'Ieșire: ' + (V[inst.src.t[0]] - V[inst.src.t[1]]).toFixed(3) + ' V'; },
  wheel: 'T',
});
def({
  type: 'hcsr04', nume: 'Senzor distanță HC-SR04', cat: 'Senzori', w: 140, h: 80,
  descriere: 'Ultrasonic 2-400 cm, alimentare 5 V (consum ~15 mA). Pinul TRIG primește un impuls de 10 µs, pe ECHO vine un impuls cu durata proporțională cu distanța (58 µs/cm).',
  pins: [{ n: 'VCC', x: 40, y: 80 }, { n: 'TRIG', x: 60, y: 80 }, { n: 'ECHO', x: 80, y: 80 }, { n: 'GND', x: 100, y: 80 }],
  params: [{ k: 'd', nume: 'Distanță obstacol', tip: 'num', unit: 'cm', def: 50, min: 2, max: 400, slider: true, live: true }],
  svg() { return `<rect class="mod" x="0" y="8" width="140" height="56" rx="4"/><circle class="us" cx="32" cy="36" r="24"/><circle class="us-in" cx="32" cy="36" r="15"/><circle class="us" cx="108" cy="36" r="24"/><circle class="us-in" cx="108" cy="36" r="15"/>
     ${[40, 60, 80, 100].map((x) => `<line class="leg" x1="${x}" y1="64" x2="${x}" y2="80"/>`).join('')}${['VCC', 'TRIG', 'ECHO', 'GND'].map((t, i) => txt(40 + i * 20, 92, t, 'lbl-s', 'middle', 'font-size="7"')).join('')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    const vcc = N('VCC'), g = N('GND');
    ck.add(new Resistor(vcc, g, 330, { label: 'HC-SR04 consum' }));
    inst.echo = ck.add(new LogicOut(N('ECHO'), vcc, g, { R: 100, label: 'HC-SR04 ECHO' }));
    inst.trigN = N('TRIG'); inst.vcc = vcc; inst.gnd = g;
    S.inputClamp(ck, N('TRIG'), vcc, g, 'HC-SR04 TRIG');
    inst.echoUntil = -1;
    ck.add({ t: [], id: S.nid('us'), stamp() {}, preStep(V, t) {
      const ok = V[vcc] - V[g] > 4.5;
      inst.echo.hiz = !ok; inst.powered = ok;
      inst.echo.state = ok && t < inst.echoUntil ? 1 : 0;
    } });
  },
  // apelat de program cand masoara distanta: impuls pe ECHO, intoarce timpul in us sau 0
  ping(inst, t, V) { inst.powered = V[inst.vcc] - V[inst.gnd] > 4.5; if (!inst.powered) return 0; const us = Math.max(2, Math.min(400, +inst.p.d)) * 58.3; inst.echoUntil = t + 0.0005 + us * 1e-6; return us; },
  wheel: 'd',
});
def({
  type: 'buton', nume: 'Buton (push)', cat: 'Intrări', w: 50, h: 50,
  descriere: 'Buton cu revenire. Ține apăsat cu mouse-ul. Folosește INPUT_PULLUP sau o rezistență de 10 kΩ, altfel intrarea rămâne „în aer”.',
  pins: [{ n: '1', x: 0, y: 10 }, { n: '2', x: 50, y: 10 }, { n: '3', x: 0, y: 40 }, { n: '4', x: 50, y: 40 }],
  params: [],
  svg() { return `<rect class="btn-body" x="5" y="2" width="40" height="46" rx="4"/><circle class="btn-cap" data-act="press" cx="25" cy="25" r="13"/>
     <line class="leg" x1="0" y1="10" x2="5" y2="10"/><line class="leg" x1="45" y1="10" x2="50" y2="10"/><line class="leg" x1="0" y1="40" x2="5" y2="40"/><line class="leg" x1="45" y1="40" x2="50" y2="40"/>${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    ck.add(new Resistor(N('1'), N('2'), 0.02)); ck.add(new Resistor(N('3'), N('4'), 0.02));
    inst.sw = ck.add(new Switch(N('1'), N('3'), { on: !!inst.pressed, label: inst.nume }));
  },
  press(inst, on) { inst.pressed = on; if (inst.sw) inst.sw.on = on; },
  live(inst, g) { g.classList.toggle('pressed', !!inst.pressed); },
});
def({
  type: 'comutator', nume: 'Întrerupător', cat: 'Intrări', w: 60, h: 40,
  descriere: 'Comutator basculant cu 3 pini: COM (mijloc) se leagă la 1 sau la 2. Click pentru a-l comuta.',
  pins: [{ n: '1', x: 10, y: 40 }, { n: 'COM', x: 30, y: 40 }, { n: '2', x: 50, y: 40 }],
  params: [],
  svg() { return `<rect class="sw-body" x="2" y="8" width="56" height="22" rx="3"/><rect class="sw-lever" data-act="toggle" data-v="lev" x="12" y="2" width="16" height="16" rx="3"/>
     ${[10, 30, 50].map((x) => `<line class="leg" x1="${x}" y1="30" x2="${x}" y2="40"/>`).join('')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.a = ck.add(new Switch(N('COM'), N('1'), { on: !inst.pos })); inst.b = ck.add(new Switch(N('COM'), N('2'), { on: !!inst.pos })); },
  toggle(inst) { inst.pos = !inst.pos; if (inst.a) { inst.a.on = !inst.pos; inst.b.on = !!inst.pos; } },
  live(inst, g) { const l = g.querySelector('[data-v="lev"]'); if (l) l.setAttribute('x', inst.pos ? 32 : 12); },
});

// ================================================================ IESIRI
def({
  type: 'buzzer', nume: 'Buzzer activ 5 V', cat: 'Ieșiri', w: 50, h: 60,
  descriere: 'Sună singur când primește 3-5 V (consum ~25 mA). Polaritate: + la pinul lung.',
  pins: [{ n: '+', x: 15, y: 60 }, { n: '-', x: 35, y: 60 }],
  params: [],
  svg() { return `<line class="leg" x1="15" y1="40" x2="15" y2="60"/><line class="leg" x1="35" y1="40" x2="35" y2="60"/><circle class="buzz" data-v="bz" cx="25" cy="22" r="22"/><circle class="buzz-h" cx="25" cy="22" r="5"/>${txt(8, 56, '+', 'lbl')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new Resistor(N('+'), N('-'), 190, { label: inst.nume })); inst.d = ck.add(new Diode(N('-'), N('+'), { Is: 1e-12, N: 1, Rs: 5 })); },
  live(inst, g, ck) { const I = inst.el.current(ck.V); inst.on = I > 0.008; g.classList.toggle('sound', inst.on); },
  info(inst, V) { return 'Curent: ' + fmt(inst.el.current(V), 'A') + (inst.on ? ' — SUNĂ' : ''); },
});
def({
  type: 'motor', nume: 'Motor de curent continuu', cat: 'Ieșiri', w: 80, h: 60,
  descriere: 'Motor mic 3-6 V, ~70 mA în gol, peste 0,8 A la pornire. NU se leagă direct la pin: folosește tranzistor/MOSFET și diodă de protecție.',
  pins: [{ n: '+', x: 0, y: 30 }, { n: '-', x: 80, y: 30 }],
  params: [{ k: 'sarcina', nume: 'Sarcină mecanică', tip: 'num', unit: '%', def: 10, min: 0, max: 100, slider: true, live: true }],
  svg() { return `<line class="leg-red" x1="0" y1="30" x2="12" y2="30"/><line class="leg" x1="68" y1="30" x2="80" y2="30"/><rect class="motor" x="12" y="8" width="56" height="44" rx="10"/>
     <g data-v="rot"><line class="shaft" x1="40" y1="16" x2="40" y2="44"/><line class="shaft" x1="26" y1="30" x2="54" y2="30"/></g><circle class="hub" cx="40" cy="30" r="4"/>${txt(40, 66, 'M', 'lbl')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) { inst.el = ck.add(new DCMotor(N('+'), N('-'), { R: 5, L: 1e-3, k: 0.0045, J: 3e-7, label: inst.nume })); this.update(inst); },
  update(inst) { inst.el.Tl = 2e-5 + 4e-4 * inst.p.sarcina / 100; },
  live(inst, g) { const r = g.querySelector('[data-v="rot"]'); if (r) r.setAttribute('transform', `rotate(${(inst.el.ang * 180 / Math.PI) % 360} 40 30)`); },
  info(inst) { return `Turație: ${Math.round(inst.el.rpm())} rot/min, curent: ${fmt(inst.el.i, 'A')}`; },
  wheel: 'sarcina',
});
def({
  type: 'releu', nume: 'Releu 5 V', cat: 'Ieșiri', w: 90, h: 80,
  descriere: 'SRD-05VDC: bobină 70 Ω (~70 mA). Contactele COM-NO se închid când bobina e alimentată. Comandă prin tranzistor + diodă inversă pe bobină (altfel apare supratensiune la decuplare).',
  pins: [{ n: 'B1', x: 10, y: 80 }, { n: 'B2', x: 30, y: 80 }, { n: 'COM', x: 50, y: 80 }, { n: 'NO', x: 70, y: 80 }, { n: 'NC', x: 90, y: 80 }],
  params: [],
  svg() { return `<rect class="relay" x="0" y="0" width="90" height="62" rx="3"/>${txt(45, 22, 'SRD-05VDC', 'lbl-w', 'middle', 'font-size="9"')}<circle class="led-off" data-led="REL" cx="78" cy="12" r="4"/>
     <path class="sym-w" data-v="arm" d="M50 50 L68 40"/>${txt(45, 38, '5V', 'lbl-w', 'middle', 'font-size="8"')}
     ${[10, 30, 50, 70, 90].map((x) => `<line class="leg" x1="${x}" y1="62" x2="${x}" y2="80"/>`).join('')}${['B', 'B', 'COM', 'NO', 'NC'].map((t, i) => txt(10 + i * 20, 92, t, 'lbl-s', 'middle', 'font-size="7"')).join('')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    inst.coil = ck.add(new Inductor(N('B1'), N('B2'), 0.08, { R: 70, label: inst.nume + ' bobină' }));
    inst.no = ck.add(new Switch(N('COM'), N('NO'), { on: !!inst.on })); inst.nc = ck.add(new Switch(N('COM'), N('NC'), { on: !inst.on }));
    ck.add({ t: [], id: S.nid('rl'), stamp() {}, preStep() {
      const I = Math.abs(inst.coil.iL);
      if (!inst.on && I > 0.052) inst.on = true; else if (inst.on && I < 0.01) inst.on = false;
      inst.no.on = inst.on; inst.nc.on = !inst.on;
    } });
  },
  live(inst, g) { setLed(g, 'REL', inst.on ? '#ff3040' : null); const a = g.querySelector('[data-v="arm"]'); if (a) a.setAttribute('d', inst.on ? 'M50 50 L68 40' : 'M50 50 L84 42'); g.classList.toggle('click', !!inst.on); },
  info(inst) { return `Bobină: ${fmt(inst.coil.iL, 'A')} — contact ${inst.on ? 'COM-NO închis' : 'COM-NC închis'}`; },
});
def({
  type: 'servo', nume: 'Servomotor SG90', cat: 'Ieșiri', w: 100, h: 70,
  descriere: 'Servo 0-180°, alimentare 5 V (până la 500 mA în mișcare). Fir maro = GND, roșu = 5V, portocaliu = semnal PWM 50 Hz.',
  pins: [{ n: 'GND', x: 30, y: 70 }, { n: 'VCC', x: 50, y: 70 }, { n: 'SIG', x: 70, y: 70 }],
  params: [],
  svg() { return `<rect class="servo" x="0" y="4" width="100" height="44" rx="4"/><circle class="hub" cx="28" cy="26" r="10"/>
     <g data-v="horn"><path class="horn" d="M28 26 L28 -12" /></g>
     <line class="leg" x1="30" y1="48" x2="30" y2="70" style="stroke:#7a4a1e"/><line class="leg" x1="50" y1="48" x2="50" y2="70" style="stroke:#e02020"/><line class="leg" x1="70" y1="48" x2="70" y2="70" style="stroke:#ff8a14"/>
     ${txt(70, 30, 'SG90', 'lbl-w')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    const vcc = N('VCC'), g = N('GND'), sig = N('SIG');
    inst.load = ck.add(new Resistor(vcc, g, 500, { label: 'Servo consum' }));
    ck.add(new Resistor(sig, g, 100000));
    inst.sigN = sig; inst.ang = inst.ang ?? 90; inst.target = inst.target ?? 90;
    ck.add({ t: [], id: S.nid('sv'), stamp() {}, preStep(V, t, h) {
      const pw = V[vcc] - V[g] > 4;
      const d = inst.target - inst.ang, moving = pw && Math.abs(d) > 0.5;
      if (moving) inst.ang += Math.sign(d) * Math.min(Math.abs(d), 600 * h);      // ~0,1 s / 60 grade
      inst.load.R = moving ? 12 : 500;
    } });
  },
  live(inst, g) { const h = g.querySelector('[data-v="horn"]'); if (h) h.setAttribute('transform', `rotate(${inst.ang - 90} 28 26)`); },
  info(inst, V) { return `Unghi: ${Math.round(inst.ang)}°, consum: ${fmt(V[inst.load.t[0]] / inst.load.R, 'A')}`; },
});
const SEG = { a: [12, 6, 26, 6], b: [28, 8, 28, 26], c: [28, 32, 28, 50], d: [12, 52, 26, 52], e: [10, 32, 10, 50], f: [10, 8, 10, 26], g: [12, 29, 26, 29] };
def({
  type: 'seg7', nume: 'Afișaj 7 segmente (catod comun)', cat: 'Ieșiri', w: 60, h: 100,
  descriere: 'Opt LED-uri roșii (a-g, dp) cu catodul comun. Fiecare segment are nevoie de rezistență (220-330 Ω).',
  pins: [{ n: 'g', x: 10, y: 0 }, { n: 'f', x: 20, y: 0 }, { n: 'COM', x: 30, y: 0 }, { n: 'a', x: 40, y: 0 }, { n: 'b', x: 50, y: 0 },
         { n: 'e', x: 10, y: 100 }, { n: 'd', x: 20, y: 100 }, { n: 'COM2', x: 30, y: 100 }, { n: 'c', x: 40, y: 100 }, { n: 'dp', x: 50, y: 100 }],
  params: [],
  svg() { return `<rect class="seg-body" x="2" y="8" width="56" height="84" rx="3"/><g transform="translate(11 20)">${Object.entries(SEG).map(([k, c]) => `<line class="seg" data-v="s${k}" x1="${c[0]}" y1="${c[1]}" x2="${c[2]}" y2="${c[3]}"/>`).join('')}<circle class="seg dp" data-v="sdp" cx="34" cy="54" r="2.5"/></g>
     ${this.pins.map((p) => txt(p.x, p.y < 50 ? 20 : 86, p.n.replace('COM2', '−').replace('COM', '−'), 'lbl-s', 'middle', 'font-size="7"')).join('')}${this.pins.map(pinSvg).join('')}`; },
  build(ck, N, p, inst) {
    ck.add(new Resistor(N('COM'), N('COM2'), 0.01));
    inst.segs = {};
    for (const k of ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'dp']) inst.segs[k] = ck.add(makeLED(N(k), N('COM'), 'rosu', { label: inst.nume + ' segment ' + k }));
  },
  live(inst, g, ck, sim) { for (const k in inst.segs) ledLive(g, inst, inst.segs[k], `[data-v="s${k}"]`, sim); },
});

// ================================================================ AFISAJ LCD 16x2 (controler HD44780)
// Controlerul primeste instructiuni si caractere prin pinii RS, RW, E, D0-D7 ca unul real:
// porneste in modul 8 biti, intra in 4 biti la comanda, deci un fir gresit da caractere gresite sau nimic.
const HD_E0 = 'αäβεμσρg√¹jˣ¢£ñöpqθ∞ΩüΣπx̄y千万円÷ █';
function hdChar(b) {       // ROM-ul de caractere A00 (cel de pe modulele obisnuite)
  if (b < 8) return '▒';                                  // caractere proprii (CGRAM)
  if (b < 0x20 || (b >= 0x80 && b < 0xa1)) return ' ';
  if (b === 0x5c) return '¥'; if (b === 0x7e) return '→'; if (b === 0x7f) return '←';
  if (b < 0x80) return String.fromCharCode(b);
  if (b < 0xe0) return String.fromCharCode(0xff61 + b - 0xa1);   // katakana (JIS X 0201)
  return HD_E0[b - 0xe0] || ' ';
}
function hdNew() { return { init: false, mode8: true, half: null, dd: new Uint8Array(128).fill(0x20), ac: 0, inc: 1, sh: 0, autoSh: false, disp: false, cur: false, blink: false, lines: 1, cg: false }; }
function hdExec(c, rs, b) {
  const wrap = (a) => (c.lines === 2 ? ((a & 0x40) | ((a & 0x3f) % 40)) : a % 80);
  if (rs) {
    if (c.cg) return;                                       // scriere in CGRAM (caractere proprii) - neafisata
    c.dd[c.ac & 0x7f] = b;
    c.ac = c.lines === 2 ? ((c.ac & 0x40) | (((c.ac & 0x3f) + c.inc + 40) % 40)) : (c.ac + c.inc + 80) % 80;
    if (c.autoSh) c.sh += c.inc;
    return;
  }
  if (b & 0x80) { c.ac = wrap(b & 0x7f); c.cg = false; }
  else if (b & 0x40) c.cg = true;
  else if (b & 0x20) { c.mode8 = !!(b & 0x10); c.lines = b & 0x08 ? 2 : 1; c.init = true; }
  else if (b & 0x10) { const r = b & 0x04 ? 1 : -1; if (b & 0x08) c.sh -= r; else c.ac = c.lines === 2 ? ((c.ac & 0x40) | (((c.ac & 0x3f) + r + 40) % 40)) : (c.ac + r + 80) % 80; }
  else if (b & 0x08) { c.disp = !!(b & 4); c.cur = !!(b & 2); c.blink = !!(b & 1); }
  else if (b & 0x04) { c.inc = b & 2 ? 1 : -1; c.autoSh = !!(b & 1); }
  else if (b & 0x02) { c.ac = 0; c.sh = 0; c.cg = false; }
  else if (b & 0x01) { c.dd.fill(0x20); c.ac = 0; c.sh = 0; c.inc = 1; c.cg = false; }
}
// un front de E: pinii D4-D7 (si D0-D3 in modul 8 biti) sunt cititi in acel moment
function hdStrobe(c, rs, hi, lo) {
  if (c.mode8) { hdExec(c, rs, (hi << 4) | lo); c.half = null; return; }
  if (c.half == null) { c.half = hi; c.hrs = rs; return; }
  const b = (c.half << 4) | hi; c.half = null; hdExec(c, c.hrs, b);
}
const LCD_PINI = ['VSS', 'VDD', 'V0', 'RS', 'RW', 'E', 'D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'A', 'K'];
const LCD_TIP = {
  albastru: { led: 'alb', bg0: '#0c1a3a', bg1: '#1f5fff', ink: '#e8f2ff', ghost: '#3d7bff' },
  verde: { led: 'verde', bg0: '#3a4a1a', bg1: '#b6e03a', ink: '#14200a', ghost: '#8fb52a' },
};
def({
  type: 'lcd1602', nume: 'Afișaj LCD 16×2 (HD44780)', cat: 'Ieșiri', w: 220, h: 110,
  descriere: 'Ecran de 2 rânduri × 16 caractere cu controler HD44780 (biblioteca LiquidCrystal). VSS = GND, VDD = 5 V, V0 = contrast (potențiometru 10 kΩ: capete la 5 V și GND, cursorul la V0, sau rezistență ~1-2 kΩ spre GND). RW la GND. Mod 4 biți: RS, E, D4-D7 la placă. A/K = lumina de fundal (A prin ~220 Ω la 5 V, K la GND).',
  pins: LCD_PINI.map((n, i) => ({ n, x: 30 + i * 10, y: 110 })),
  params: [{ k: 'fundal', nume: 'Culoare', tip: 'sel', def: 'albastru', opts: ['albastru', 'verde'] }],
  svg(p) {
    const T = LCD_TIP[p.fundal] || LCD_TIP.albastru;
    let s = `<rect class="lcd-pcb" x="0" y="0" width="220" height="100" rx="4"/>
      ${[[8, 8], [212, 8], [8, 92], [212, 92]].map(([x, y]) => `<circle class="lcd-hole" cx="${x}" cy="${y}" r="3"/>`).join('')}
      <rect class="lcd-frame" x="14" y="8" width="192" height="68" rx="3"/>
      ${this.pins.map((q) => `<line class="leg" x1="${q.x}" y1="100" x2="${q.x}" y2="110"/>`).join('')}
      <rect class="lcd-glass" data-v="glass" x="20" y="14" width="180" height="56" rx="2" style="--bg0:${T.bg0};--bg1:${T.bg1};--ink:${T.ink};--ghost:${T.ghost}"/>`;
    for (let r = 0; r < 2; r++) for (let c = 0; c < 16; c++) {
      const x = 25 + c * 10.75, y = 20 + r * 24;
      s += `<rect class="lcd-cell" data-c="${r * 16 + c}" x="${x}" y="${y}" width="9.5" height="18" style="--ghost:${T.ghost}"/>`;
      s += `<text class="lcd-ch" data-t="${r * 16 + c}" x="${x + 4.75}" y="${y + 14}" text-anchor="middle" style="--ink:${T.ink}"></text>`;
    }
    s += LCD_PINI.map((n, i) => `<text class="pin-ic" x="${30 + i * 10}" y="${i % 2 ? 96 : 88}" text-anchor="middle" ${n.length > 2 ? 'font-size="5"' : ''}>${n}</text>`).join('');
    return s + this.pins.map(pinSvg).join('');
  },
  build(ck, N, p, inst) {
    const T = LCD_TIP[p.fundal] || LCD_TIP.albastru;
    const vdd = N('VDD'), vss = N('VSS'), v0 = N('V0');
    inst.vdd = vdd; inst.vss = vss; inst.v0 = v0; inst.lcd = true;
    inst.sup = ck.add(new Resistor(vdd, vss, 4000, { label: inst.nume + ' consum' }));     // ~1,2 mA la 5 V
    ck.add(new Resistor(vdd, v0, 12000));                                                    // divizorul intern de polarizare
    for (const n of ['RS', 'RW', 'D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7']) { S.inputClamp(ck, N(n), vdd, vss, inst.nume + ' ' + n); ck.add(new Resistor(N(n), vdd, 75000)); }   // pull-up interne (HD44780)
    S.inputClamp(ck, N('E'), vdd, vss, inst.nume + ' E'); ck.add(new Resistor(N('E'), vss, 1e8));
    inst.bl = ck.add(makeLED(N('A'), N('K'), T.led, { label: inst.nume + ' lumina de fundal' }));
    if (!inst.ctl) inst.ctl = hdNew();
    ck.add({ t: [], id: S.nid('lcd'), stamp() {}, preStep(V) {
      const u = V[vdd] - V[vss];
      if (u < 2.7) { if (inst.ctl.init || inst.ctl.dd[0] !== 0x20) inst.ctl = hdNew(); inst.pw = false; return; }
      inst.pw = true;
      if (u > 7) ck.alert('lcdv:' + inst.id, 'pericol', `${inst.nume}: alimentare ${u.toFixed(1)} V — maxim 7 V, controlerul se distruge.`, null);
      if (u > 4 && u - (V[v0] - V[vss]) < 3.3) ck.alert('lcdc:' + inst.id, 'atentie', `${inst.nume}: contrast prea mic (VDD−V0 = ${(u - V[v0] + V[vss]).toFixed(1)} V) — textul nu se vede. Leagă V0 la cursorul unui potențiometru de 10 kΩ (capetele la 5 V și GND) sau printr-o rezistență de ~1-2 kΩ la GND.`, null);
      if (V[v0] - V[vss] < -0.3) ck.alert('lcdv0:' + inst.id, 'atentie', `${inst.nume}: V0 e sub GND — contrast prea mare, apar dreptunghiuri pline.`, null);
    } });
  },
  // nivelul logic pe care il vede LCD-ul pe un pin (fata de propria alimentare)
  level(inst, V, pin) { const n = inst.nodes[pin], u = V[inst.vdd] - V[inst.vss]; return (V[n] - V[inst.vss]) > 0.6 * u ? 1 : 0; },
  live(inst, g, ck) {
    const V = ck.V, c = inst.ctl, glass = g.querySelector('[data-v="glass"]');
    const u = inst.pw ? V[inst.vdd] - V[inst.vss] : 0, vl = u - (V[inst.v0] - V[inst.vss]);
    const ink = inst.pw ? Math.max(0, Math.min(1, (vl - 3.1) / 1.1)) : 0;          // contrastul: tensiunea VDD-V0
    const ghost = inst.pw ? Math.max(0, Math.min(1, (vl - 4.6) / 0.8)) * 0.7 : 0;
    const bl = inst.bl.dead ? 0 : Math.min(1, inst.bl.avgB != null ? inst.bl.avgB : inst.bl.brightness());
    if (glass) glass.style.setProperty('--b', bl.toFixed(3));
    const blinkOn = Math.floor(Date.now() / 500) % 2 === 0;
    let key = [ink.toFixed(2), ghost.toFixed(2), c.disp, c.init, c.sh, c.cur, c.blink && blinkOn, c.ac, c.lines].join('|');
    const txtC = [];
    for (let r = 0; r < 2; r++) for (let col = 0; col < 16; col++) {
      let ch = ' ', a = -1;
      if (c.init && c.disp && (r === 0 || c.lines === 2)) { a = c.lines === 2 ? r * 0x40 + (((col + c.sh) % 40) + 40) % 40 : (((col + c.sh) % 80) + 80) % 80; ch = hdChar(c.dd[a]); }
      txtC.push([ch, a]);
    }
    key += txtC.map((x) => x[0]).join('');
    if (inst._k === key) return; inst._k = key;
    g.querySelectorAll('[data-c]').forEach((e) => {
      const i = +e.dataset.c, [ch, a] = txtC[i];
      // controler neinitializat: primul rand apare ca dreptunghiuri pline (semnul clasic „nu primeste comenzi”)
      const full = !c.init && i < 16 && inst.pw;
      const isCur = c.init && c.disp && a === c.ac;
      e.style.opacity = (full ? Math.max(ink, ghost) : (isCur && c.blink && blinkOn ? ink : ghost)).toFixed(3);
      e.classList.toggle('blk', full || (isCur && c.blink && blinkOn));
      const t = g.querySelector(`[data-t="${i}"]`);
      if (t) { t.textContent = full ? '' : ch + (isCur && c.cur ? '' : ''); t.style.opacity = ink.toFixed(3); t.classList.toggle('cur', isCur && c.cur); }
    });
  },
  info(inst, V) {
    if (!inst.pw) return 'Nealimentat (VDD la 5 V, VSS la GND).';
    const vl = V[inst.vdd] - V[inst.v0], c = inst.ctl;
    return `Contrast VDD−V0 = ${vl.toFixed(2)} V (bun: 4,2-5 V) · fundal ${fmt(inst.bl.Id, 'A')} · ` + (c.init ? (c.mode8 ? 'mod 8 biți' : 'mod 4 biți') + `, ${c.lines} rânduri` + (c.disp ? '' : ', ecran oprit') : 'neinițializat (nicio comandă primită)');
  },
});
PARTS.lcd1602.hd = { strobe: hdStrobe, nou: hdNew };

// ================================================================ CIRCUITE LOGICE 74HC
// pini DIP: 1..n/2 jos (stanga->dreapta), n/2+1..n sus (dreapta->stanga)
function dipPins(n, names) {
  const h = n / 2, p = [];
  for (let i = 1; i <= n; i++) {
    const bottom = i <= h, k = bottom ? i - 1 : n - i;
    p.push({ n: names[i - 1], num: i, x: 10 + k * 20, y: bottom ? 70 : 0 });
  }
  return p;
}
function dipSvg(d, cod) {
  const n = d.pins.length, w = n / 2 * 20;
  return `<rect class="dip" x="0" y="14" width="${w}" height="42" rx="2"/><circle class="notch" cx="0" cy="35" r="6"/>
    ${txt(w / 2, 40, cod, 'chip-t')}${d.pins.map((p) => `<line class="leg" x1="${p.x}" y1="${p.y ? 56 : 14}" x2="${p.x}" y2="${p.y ? 70 : 0}"/>`).join('')}
    ${d.pins.map((p) => txt(p.x, p.y ? 52 : 25, p.n.replace(/\d$/, ''), 'pin-ic', 'middle')).join('')}${d.pins.map(pinSvg).join('')}`;
}
// citire de nivel logic CMOS (VIH 0,7 VCC, VIL 0,3 VCC; intre ele pastreaza starea anterioara)
function lvl(V, n, vcc, gnd, prev) { const s = V[vcc] - V[gnd], x = (V[n] - V[gnd]) / (s || 1); return x > 0.7 ? 1 : x < 0.3 ? 0 : prev; }
function chipBase(ck, N, inst, vccName, gndName, inputs, outputs, nume) {
  const vcc = N(vccName), g = N(gndName);
  ck.add(new Resistor(vcc, g, 500000));      // curentul de repaus
  ck.add(new Capacitor(vcc, g, 1e-12));
  const ins = {}, outs = {};
  for (const i of inputs) { ins[i] = N(i); S.inputClamp(ck, ins[i], vcc, g, nume + ' ' + i); inst.inputsToCheck.push({ n: ins[i], lab: nume + ' intrarea ' + i }); }
  for (const o of outputs) outs[o] = ck.add(new LogicOut(N(o), vcc, g, { R: 45, Imax: 0.025, label: nume + ' ieșirea ' + o }));
  return { vcc, g, ins, outs, powered: (V) => V[vcc] - V[g] > 1.8 };
}
const GATES = {
  '74HC00': { nume: 'NAND ×4', f: (a, b) => !(a && b), pin: ['1A', '1B', '1Y', '2A', '2B', '2Y', 'GND', '3Y', '3A', '3B', '4Y', '4A', '4B', 'VCC'] },
  '74HC02': { nume: 'NOR ×4', f: (a, b) => !(a || b), pin: ['1Y', '1A', '1B', '2Y', '2A', '2B', 'GND', '3A', '3B', '3Y', '4A', '4B', '4Y', 'VCC'] },
  '74HC08': { nume: 'AND ×4', f: (a, b) => a && b, pin: ['1A', '1B', '1Y', '2A', '2B', '2Y', 'GND', '3Y', '3A', '3B', '4Y', '4A', '4B', 'VCC'] },
  '74HC32': { nume: 'OR ×4', f: (a, b) => a || b, pin: ['1A', '1B', '1Y', '2A', '2B', '2Y', 'GND', '3Y', '3A', '3B', '4Y', '4A', '4B', 'VCC'] },
  '74HC86': { nume: 'XOR ×4', f: (a, b) => a !== b, pin: ['1A', '1B', '1Y', '2A', '2B', '2Y', 'GND', '3Y', '3A', '3B', '4Y', '4A', '4B', 'VCC'] },
  '74HC04': { nume: 'NOT ×6', f: (a) => !a, n1: true, pin: ['1A', '1Y', '2A', '2Y', '3A', '3Y', 'GND', '4Y', '4A', '5Y', '5A', '6Y', '6A', 'VCC'] },
};
for (const [cod, G] of Object.entries(GATES)) {
  def({
    type: cod, nume: cod + ' – ' + G.nume, cat: 'Circuite logice', w: 140, h: 70, dip: true,
    descriere: `Circuit CMOS cu porți ${G.nume}. VCC = pin 14 (2-6 V), GND = pin 7. Intrările nefolosite se leagă la GND, nu se lasă în aer. Ieșire max. 25 mA.`,
    pins: dipPins(14, G.pin), params: [],
    svg() { return dipSvg(this, cod); },
    build(ck, N, p, inst) {
      const nG = G.n1 ? 6 : 4, ins = [], outs = [];
      for (let k = 1; k <= nG; k++) { ins.push(k + 'A'); if (!G.n1) ins.push(k + 'B'); outs.push(k + 'Y'); }
      const c = chipBase(ck, N, inst, 'VCC', 'GND', ins, outs, cod);
      const st = {};
      ck.add({ t: [], id: S.nid('g'), stamp() {}, preStep(V) {
        const pw = c.powered(V);
        for (let k = 1; k <= nG; k++) {
          const o = c.outs[k + 'Y']; o.hiz = !pw; if (!pw) continue;
          const a = st[k + 'A'] = lvl(V, c.ins[k + 'A'], c.vcc, c.g, st[k + 'A'] || 0);
          const b = G.n1 ? 0 : (st[k + 'B'] = lvl(V, c.ins[k + 'B'], c.vcc, c.g, st[k + 'B'] || 0));
          o.state = G.f(!!a, !!b) ? 1 : 0;
        }
      } });
    },
  });
}
def({
  type: '74HC74', nume: '74HC74 – 2× bistabil D', cat: 'Circuite logice', w: 140, h: 70, dip: true,
  descriere: 'Două bistabile D comandate pe frontul crescător al CLK. CLR și PRE sunt active pe 0 (se leagă la VCC dacă nu se folosesc).',
  pins: dipPins(14, ['1CLR', '1D', '1CLK', '1PRE', '1Q', '1Qn', 'GND', '2Qn', '2Q', '2PRE', '2CLK', '2D', '2CLR', 'VCC']), params: [],
  svg() { return dipSvg(this, '74HC74'); },
  build(ck, N, p, inst) {
    const c = chipBase(ck, N, inst, 'VCC', 'GND', ['1CLR', '1D', '1CLK', '1PRE', '2CLR', '2D', '2CLK', '2PRE'], ['1Q', '1Qn', '2Q', '2Qn'], '74HC74');
    const q = [0, 0], clk = [0, 0], st = {};
    ck.add({ t: [], id: S.nid('ff'), stamp() {}, preStep(V) {
      const pw = c.powered(V);
      for (const k of [1, 2]) {
        const L = (n) => (st[k + n] = lvl(V, c.ins[k + n], c.vcc, c.g, st[k + n] || 0));
        const clr = L('CLR'), pre = L('PRE'), d = L('D'), ck_ = L('CLK');
        if (!clr) q[k - 1] = 0; else if (!pre) q[k - 1] = 1; else if (ck_ && !clk[k - 1]) q[k - 1] = d;
        clk[k - 1] = ck_;
        const both = !clr && !pre;
        c.outs[k + 'Q'].hiz = c.outs[k + 'Qn'].hiz = !pw;
        c.outs[k + 'Q'].state = both ? 1 : q[k - 1]; c.outs[k + 'Qn'].state = both ? 1 : 1 - q[k - 1];
      }
    } });
  },
});
def({
  type: '74HC595', nume: '74HC595 – registru de deplasare', cat: 'Circuite logice', w: 160, h: 70, dip: true,
  descriere: 'Serial → 8 ieșiri paralele. SER = date, SRCLK = ceas de deplasare, RCLK = transfer la ieșiri, OE activ pe 0 (la GND), SRCLR activ pe 0 (la VCC). În program: shiftOut + latch.',
  pins: dipPins(16, ['QB', 'QC', 'QD', 'QE', 'QF', 'QG', 'QH', 'GND', "QH'", 'SRCLR', 'SRCLK', 'RCLK', 'OE', 'SER', 'QA', 'VCC']), params: [],
  svg() { return dipSvg(this, '74HC595'); },
  build(ck, N, p, inst) {
    const Q = ['QA', 'QB', 'QC', 'QD', 'QE', 'QF', 'QG', 'QH'];
    const c = chipBase(ck, N, inst, 'VCC', 'GND', ['SRCLR', 'SRCLK', 'RCLK', 'OE', 'SER'], Q.concat(["QH'"]), '74HC595');
    let sr = 0, lat = 0, pS = 0, pR = 0; const st = {};
    inst.chip = { shift: (bit) => { sr = ((sr << 1) | bit) & 0xff; }, latch: () => { lat = sr; } };
    ck.add({ t: [], id: S.nid('sr'), stamp() {}, preStep(V) {
      const pw = c.powered(V), L = (n) => (st[n] = lvl(V, c.ins[n], c.vcc, c.g, st[n] || 0));
      const clr = L('SRCLR'), sck = L('SRCLK'), rck = L('RCLK'), oe = L('OE'), ser = L('SER');
      if (!clr) sr = 0; else if (sck && !pS) sr = ((sr << 1) | ser) & 0xff;
      if (rck && !pR) lat = sr;
      pS = sck; pR = rck;
      Q.forEach((q, i) => { c.outs[q].hiz = !pw || !!oe; c.outs[q].state = (lat >> i) & 1; });
      c.outs["QH'"].hiz = !pw; c.outs["QH'"].state = (sr >> 7) & 1;
    } });
  },
});

// ================================================================ CIRCUITE ANALOGICE
def({
  type: 'ne555', nume: 'NE555 – temporizator', cat: 'Circuite analogice', w: 80, h: 70, dip: true,
  descriere: 'Temporizator bipolar (4,5-16 V). Astabil: f ≈ 1,44 / ((R1 + 2·R2)·C). Ieșire până la 200 mA, nivel sus ≈ VCC − 1,7 V.',
  pins: dipPins(8, ['GND', 'TRIG', 'OUT', 'RESET', 'CTRL', 'THR', 'DIS', 'VCC']), params: [],
  svg() { return dipSvg(this, 'NE555'); },
  build(ck, N, p, inst) {
    const vcc = N('VCC'), g = N('GND'), ctrl = N('CTRL'), mid = ck.node();
    ck.add(new Resistor(vcc, ctrl, 5000)); ck.add(new Resistor(ctrl, mid, 5000)); ck.add(new Resistor(mid, g, 5000));   // divizorul intern 3 × 5k
    ck.add(new Resistor(vcc, g, 3000, { label: 'NE555 consum' }));
    const out = ck.add(new LogicOut(N('OUT'), vcc, g, { R: 8, drop: 1.7, dropLo: 0.1, Imax: 0.2, label: 'NE555 OUT' }));
    const dis = ck.add(new Switch(N('DIS'), g, { Ron: 10 }));
    const trig = N('TRIG'), thr = N('THR'), rst = N('RESET');
    ck.add(new Resistor(rst, g, 1e8)); ck.add(new Resistor(trig, g, 1e8)); ck.add(new Resistor(thr, g, 1e8));
    let q = 0;
    inst.inputsToCheck.push({ n: rst, lab: 'NE555 RESET (pin 4, se leagă la VCC)' });
    ck.add({ t: [], id: S.nid('555'), stamp() {}, preStep(V) {
      const pw = V[vcc] - V[g] > 4;
      if (!pw) { out.hiz = true; dis.on = false; q = 0; return; }
      out.hiz = false;
      if (V[rst] - V[g] < 0.7) q = 0;
      else if (V[trig] < V[mid]) q = 1;
      else if (V[thr] > V[ctrl]) q = 0;
      out.state = q; dis.on = !q;
    } });
  },
});
def({
  type: 'lm358', nume: 'LM358 – amplificator operațional dublu', cat: 'Circuite analogice', w: 80, h: 70, dip: true,
  descriere: 'Două AO cu alimentare simplă (3-32 V). Ieșirea coboară aproape de GND, dar urcă doar până la VCC − 1,5 V.',
  pins: dipPins(8, ['1OUT', '1IN-', '1IN+', 'GND', '2IN+', '2IN-', '2OUT', 'VCC']), params: [],
  svg() { return dipSvg(this, 'LM358'); },
  build(ck, N, p, inst) {
    for (const k of ['1', '2']) ck.add(new OpAmp(N(k + 'IN+'), N(k + 'IN-'), N(k + 'OUT'), N('VCC'), N('GND'), { A: 1e5, Rout: 40, hiDrop: 1.5, loDrop: 0.02, label: 'LM358 AO' + k }));
    for (const n of ['1IN+', '1IN-', '2IN+', '2IN-']) ck.add(new Resistor(N(n), N('GND'), 1e9));
  },
});

// ---------------------------------------------------------------- export
window.PARTS = PARTS; window.CATEGORII = CATEGORII; window.PART_UTIL = { esc, txt, setLed, fmt, PWM_UNO, BOARDS };
})();
