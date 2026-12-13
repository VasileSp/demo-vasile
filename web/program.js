// program.js - programare cu blocuri: editorul (drag & drop), interpretorul pentru simulare si generatorul de cod C++.
(function () {
'use strict';

const PINI_D = ['D0', 'D1', 'D2', 'D3', 'D4', 'D5', 'D6', 'D7', 'D8', 'D9', 'D10', 'D11', 'D12', 'D13'];
const PINI_A = ['A0', 'A1', 'A2', 'A3', 'A4', 'A5'];
const PWM = new Set(['D3', 'D5', 'D6', 'D9', 'D10', 'D11']);
const cpin = (p) => (p[0] === 'D' ? p.slice(1) : p);
let BOARD = null;           // configuratia placii din montaj (PART_UTIL.BOARDS)
let LIBS = [];              // bibliotecile instalate, cu functiile lor (de la lansator)
let _sid = 0; const sid = () => 's' + Date.now().toString(36) + (++_sid);

// ---------------------------------------------------------------- definitia blocurilor
// campuri: {pin}, {pinA} (doar analogice), {pinP} (doar PWM), {sel, opts}, {ex}, {var}, {txt}, {chk}
const CAT = {
  pini: { nume: 'Pini', col: '#00e5ff' },
  timp: { nume: 'Timp', col: '#ffb020' },
  control: { nume: 'Control', col: '#ff2bd6' },
  var: { nume: 'Variabile', col: '#7dff6a' },
  serial: { nume: 'Serial', col: '#a78bff' },
  comp: { nume: 'Componente', col: '#ff7a3d' },
  matrice: { nume: 'Matricea LED (UNO R4 WiFi)', col: '#ff4d6d', need: 'matrix' },
  bibl: { nume: 'Biblioteci', col: '#ffd84d', bibl: true },
};
// desenele matricei 12x8 (randuri de sus in jos)
const DESENE = {
  inima: ['000000000000', '000110011000', '001111111100', '001111111100', '000111111000', '000011110000', '000001100000', '000000000000'],
  zambet: ['000000000000', '000100001000', '000100001000', '000000000000', '001000000100', '000100001000', '000011110000', '000000000000'],
  trist: ['000000000000', '000100001000', '000100001000', '000000000000', '000011110000', '000100001000', '001000000100', '000000000000'],
  sus: ['000001100000', '000011110000', '000111111000', '001101101100', '000001100000', '000001100000', '000001100000', '000001100000'],
  dreapta: ['000000000000', '000000010000', '000000011000', '011111111100', '011111111100', '000000011000', '000000010000', '000000000000'],
  bifa: ['000000000000', '000000000010', '000000000110', '000000001100', '010000011000', '011000110000', '001111100000', '000111000000'],
  x: ['001000000100', '000100001000', '000010010000', '000001100000', '000001100000', '000010010000', '000100001000', '001000000100'],
  plin: Array(8).fill('111111111111'),
  gol: Array(8).fill('000000000000'),
};
const DESENE_NUME = [['inima', 'inimă'], ['zambet', 'zâmbet'], ['trist', 'trist'], ['sus', 'săgeată sus'], ['dreapta', 'săgeată dreapta'], ['bifa', 'bifă ✓'], ['x', 'X'], ['plin', 'tot aprins'], ['gol', 'tot stins']];
const BLK = {
  mode: { cat: 'pini', f: ['setează pinul', { pin: 'pin' }, 'ca', { sel: 'm', opts: [['OUTPUT', 'IEȘIRE'], ['INPUT', 'INTRARE'], ['INPUT_PULLUP', 'INTRARE cu pull-up']] }], nou: () => ({ pin: 'D13', m: 'OUTPUT' }), ajutor: 'Spune plăcii dacă pinul comandă ceva (ieșire) sau citește ceva (intrare). Pull-up = rezistență internă spre 5 V, bună pentru butoane legate la GND.' },
  dwrite: { cat: 'pini', f: ['pune pinul', { pin: 'pin' }, 'pe', { ex: 'v' }], nou: () => ({ pin: 'D13', v: { e: 'hl', v: 1 } }), ajutor: 'SUS = 5 V (aprinde LED-ul), JOS = 0 V.' },
  awrite: { cat: 'pini', f: ['PWM pe pinul', { pinP: 'pin' }, 'valoarea', { ex: 'v' }, '(0-255)'], nou: () => ({ pin: 'D9', v: { e: 'num', v: 128 } }), ajutor: 'Tensiune „medie” prin impulsuri rapide (490 Hz): luminozitate LED, viteză motor. Doar pinii cu ~.' },
  delay: { cat: 'timp', f: ['așteaptă', { ex: 'ms' }, 'milisecunde'], nou: () => ({ ms: { e: 'num', v: 1000 } }), ajutor: '1000 ms = 1 secundă. În acest timp placa nu face nimic altceva.' },
  if: { cat: 'control', f: ['dacă', { ex: 'c' }, 'atunci'], corp: true, alt: true, nou: () => ({ c: { e: 'cmp', op: '==', a: { e: 'dread', pin: 'D2' }, b: { e: 'hl', v: 0 } }, body: [], els: null }), ajutor: 'Execută blocurile din interior doar dacă e adevărată condiția. Poți adăuga ramura „altfel”.' },
  repeat: { cat: 'control', f: ['repetă de', { ex: 'n' }, 'ori'], corp: true, nou: () => ({ n: { e: 'num', v: 3 }, body: [] }) },
  while: { cat: 'control', f: ['cât timp', { ex: 'c' }], corp: true, nou: () => ({ c: { e: 'cmp', op: '<', a: { e: 'aread', pin: 'A0' }, b: { e: 'num', v: 500 } }, body: [] }), ajutor: 'Repetă cât timp condiția e adevărată.' },
  set: { cat: 'var', f: ['setează', { var: 'n' }, '=', { ex: 'v' }], nou: (p) => ({ n: p.vars[0] || 'x', v: { e: 'num', v: 0 } }) },
  change: { cat: 'var', f: ['mărește', { var: 'n' }, 'cu', { ex: 'v' }], nou: (p) => ({ n: p.vars[0] || 'x', v: { e: 'num', v: 1 } }) },
  print: { cat: 'serial', f: ['scrie pe monitorul serial', { ex: 'v' }, { chk: 'nl', lab: 'rând nou' }], nou: () => ({ v: { e: 'text', v: 'Salut!' }, nl: true }), ajutor: 'Trimite text sau valori la calculator (monitorul serial, 9600 baud).' },
  tone: { cat: 'comp', f: ['sunet pe pinul', { pin: 'pin' }, 'frecvența', { ex: 'f' }, 'Hz'], nou: () => ({ pin: 'D8', f: { e: 'num', v: 440 } }) },
  notone: { cat: 'comp', f: ['oprește sunetul pe pinul', { pin: 'pin' }], nou: () => ({ pin: 'D8' }) },
  servo: { cat: 'comp', f: ['servomotorul de pe pinul', { pin: 'pin' }, 'la unghiul', { ex: 'a' }, '°'], nou: () => ({ pin: 'D9', a: { e: 'num', v: 90 } }) },
  shift: { cat: 'comp', f: ['trimite octetul', { ex: 'v' }, 'la 74HC595: date', { pin: 'd' }, 'ceas', { pin: 'c' }, 'latch', { pin: 'l' }], nou: () => ({ v: { e: 'num', v: 255 }, d: 'D11', c: 'D12', l: 'D8' }), ajutor: 'Aprinde cele 8 ieșiri ale registrului după biții octetului (255 = toate, 1 = doar QA).' },
  lcdinit: { cat: 'comp', f: ['ecran LCD 16×2 pe pinii  RS', { pin: 'rs' }, 'E', { pin: 'en' }, 'D4', { pin: 'd4' }, 'D5', { pin: 'd5' }, 'D6', { pin: 'd6' }, 'D7', { pin: 'd7' }], nou: () => ({ rs: 'D12', en: 'D11', d4: 'D5', d5: 'D4', d6: 'D3', d7: 'D2' }),
    ajutor: 'Pornește afișajul LCD (biblioteca LiquidCrystal). Pune-l în LA PORNIRE. Pinii trebuie să fie cei la care ai legat RS, E și D4-D7 ale afișajului.' },
  lcdprint: { cat: 'comp', f: ['scrie pe LCD', { ex: 'v' }, 'coloana', { ex: 'c' }, 'rândul', { ex: 'r' }], nou: () => ({ v: { e: 'text', v: 'Salut!' }, c: { e: 'num', v: 0 }, r: { e: 'num', v: 0 } }),
    ajutor: 'Scrie text sau o valoare pe ecran. Coloana 0-15 (de la stânga), rândul 0 (sus) sau 1 (jos). Ce era scris rămâne; scrie spații peste ce vrei să ștergi.' },
  lcdclear: { cat: 'comp', f: ['șterge ecranul LCD'], nou: () => ({}), ajutor: 'Șterge tot textul și duce cursorul în colțul din stânga sus (durează ~2 ms).' },
  comment: { cat: 'control', f: ['//', { txt: 't' }], nou: () => ({ t: 'notă' }) },
  mxdraw: { cat: 'matrice', f: ['afișează pe matrice', { sel: 'd', opts: DESENE_NUME }], nou: () => ({ d: 'inima' }), ajutor: 'Desenează pe matricea de 12×8 LED-uri roșii a plăcii UNO R4 WiFi.' },
  mxpix: { cat: 'matrice', f: ['pixelul matricei  coloana', { ex: 'x' }, 'rândul', { ex: 'y' }, { sel: 'v', opts: [['1', 'aprins'], ['0', 'stins']] }], nou: () => ({ x: { e: 'num', v: 0 }, y: { e: 'num', v: 0 }, v: '1' }), ajutor: 'Coloana 0-11 (de la stânga), rândul 0-7 (de sus).' },
  libuse: { cat: 'bibl', f: [{ libuse: true }], nou: () => { const h = LIBS.flatMap((b) => b.headere).find((x) => Object.keys(x.clase).length) || { h: 'Servo.h', clase: { Servo: {} } }; const cls = Object.keys(h.clase)[0] || ''; return { h: h.h, cls, obj: objName(cls), args: '' }; },
    ajutor: 'Include o bibliotecă (#include) și creează un obiect al ei. Pune blocul în LA PORNIRE; apoi folosește „apelează” pentru funcțiile obiectului.' },
  libcall: { cat: 'bibl', f: ['apelează', { libfn: 'fn' }, '(', { args: 'args' }, ')'], nou: () => ({ fn: '', args: '' }), ajutor: 'Apelează o funcție a bibliotecii, de ex. ecran.print, senzor.begin. Argumentele se scriu ca în C++ (numere, variabile, "text").' },
  cpp: { cat: 'bibl', f: ['cod C++', { txt: 't', lat: true }], nou: () => ({ t: 'Serial.println(F("salut"));' }), ajutor: 'O linie de C++ scrisă de tine, pusă exact așa în program. În simulare nu se execută.' },
};
function objName(cls) { const b = (cls || 'obiect').replace(/^(Adafruit_|DF|Arduino_?)/, '').replace(/Class$|_$/, ''); return (b[0] || 'o').toLowerCase() + b.slice(1).replace(/\W/g, '') + '1'; }
function headerOf(h) { for (const b of LIBS) for (const x of b.headere) if (x.h === h) return x; return null; }
// functiile disponibile programului: metodele obiectelor create + obiectele globale si functiile din headerele incluse
function libFns(prog) {
  const r = [], seen = new Set();
  const add = (v, sig, ret) => { if (!seen.has(v)) { seen.add(v); r.push({ v, sig, ret }); } };
  walk(prog, (s) => {
    if (s.k !== 'libuse') return;
    const H = headerOf(s.h); if (!H) return;
    if (s.cls && H.clase[s.cls]) for (const [m, d] of Object.entries(H.clase[s.cls].metode)) add(s.obj + '.' + m, d.p.join('  |  '), d.ret);
    for (const o of H.obiecte) { const c = H.clase[o.cls] || (headerOf(s.h) && null); if (c) for (const [m, d] of Object.entries(c.metode)) add(o.n + '.' + m, d.p.join('  |  '), d.ret); }
    for (const [f, d] of Object.entries(H.functii)) add(f, d.p.join('  |  '), d.ret);
  });
  return r;
}
const EXPR = [
  ['num', 'Număr'], ['hl', 'SUS / JOS'], ['var', 'Variabilă'], ['text', 'Text'],
  ['dread', 'Citește pinul digital'], ['aread', 'Citește pinul analogic (0-1023)'], ['millis', 'Timpul de la pornire (ms)'],
  ['dist', 'Distanța HC-SR04 (cm)'], ['arith', 'Calcul  a + b'], ['cmp', 'Comparație  a > b'], ['logic', 'Și / Sau'], ['not', 'NU (negație)'],
  ['map', 'Transformă intervalul (map)'], ['rand', 'Număr aleator'], ['volt', 'Tensiunea pe pin analogic (V)'],
  ['libv', 'Rezultatul unei funcții de bibliotecă'],
];
function newExpr(k, prog) {
  switch (k) {
    case 'num': return { e: 'num', v: 0 };
    case 'hl': return { e: 'hl', v: 1 };
    case 'var': return { e: 'var', n: prog.vars[0] || 'x' };
    case 'text': return { e: 'text', v: 'text' };
    case 'dread': return { e: 'dread', pin: 'D2' };
    case 'aread': return { e: 'aread', pin: 'A0' };
    case 'volt': return { e: 'volt', pin: 'A0' };
    case 'millis': return { e: 'millis' };
    case 'dist': return { e: 'dist', t: 'D7', ec: 'D6' };
    case 'arith': return { e: 'arith', op: '+', a: { e: 'num', v: 1 }, b: { e: 'num', v: 1 } };
    case 'cmp': return { e: 'cmp', op: '>', a: { e: 'aread', pin: 'A0' }, b: { e: 'num', v: 512 } };
    case 'logic': return { e: 'logic', op: '&&', a: { e: 'hl', v: 1 }, b: { e: 'hl', v: 1 } };
    case 'not': return { e: 'not', a: { e: 'dread', pin: 'D2' } };
    case 'map': return { e: 'map', x: { e: 'aread', pin: 'A0' }, a1: { e: 'num', v: 0 }, b1: { e: 'num', v: 1023 }, a2: { e: 'num', v: 0 }, b2: { e: 'num', v: 255 } };
    case 'rand': return { e: 'rand', a: { e: 'num', v: 0 }, b: { e: 'num', v: 100 } };
    case 'libv': { const f = libFns(prog).find((x) => x.ret && !/^void\b/.test(x.ret)); return { e: 'libv', fn: f ? f.v : '', args: '' }; }
  }
}

// ---------------------------------------------------------------- generator C++
function genCpp(prog) {
  const lines = [], lineOf = {};
  const used = { out: new Set(), serial: false, servo: new Set(), dist: false, rand: false, modes: new Set(), mx: false, inc: [], objs: new Map(), desene: new Set() };
  walk(prog, (s) => {
    if (s.k === 'mxdraw' || s.k === 'mxpix') used.mx = true;
    if (s.k === 'mxdraw') used.desene.add(s.d);
    if (s.k === 'libuse') { if (s.h && !used.inc.includes(s.h)) used.inc.push(s.h); if (s.cls && s.obj && !used.objs.has(s.obj)) used.objs.set(s.obj, s); }
    if (s.k === 'mode') used.modes.add(s.pin);
    if (s.k === 'dwrite' || s.k === 'awrite' || s.k === 'tone') used.out.add(s.pin);
    if (s.k === 'shift') { used.out.add(s.d); used.out.add(s.c); used.out.add(s.l); }
    if (s.k === 'print') used.serial = true;
    if (s.k === 'servo') used.servo.add(s.pin);
    if (s.k === 'lcdinit' && !used.lcd) used.lcd = s;
  }, (e) => { if (e.e === 'dist') { used.dist = true; used.out.add(e.t); } if (e.e === 'rand') used.rand = true; });
  const E = (e) => exprCpp(e);
  const L = (t, s) => { if (s) lineOf[s.id] = lines.length + 1; lines.push(t); };
  L('// Program generat de NOVA Studio din blocuri');
  if (used.servo.size && !used.inc.includes('Servo.h')) L('#include <Servo.h>');
  if (used.lcd && !used.inc.includes('LiquidCrystal.h')) L('#include <LiquidCrystal.h>');
  for (const h of used.inc) L(`#include <${h}>`);
  if (used.mx) L('#include "Arduino_LED_Matrix.h"');
  L('');
  for (const p of used.servo) L(`Servo servo${cpin(p)};`);
  if (used.lcd) { const q = used.lcd; L(`LiquidCrystal lcd(${[q.rs, q.en, q.d4, q.d5, q.d6, q.d7].map(cpin).join(', ')});   // RS, E, D4, D5, D6, D7`); }
  for (const [o, s] of used.objs) L(`${s.cls} ${o}${s.args.trim() ? '(' + s.args.trim() + ')' : ''};`);
  if (used.mx) {
    L('ArduinoLEDMatrix matrice;'); L('uint8_t cadru[8][12];      // imaginea afisata pe matrice');
    for (const d of used.desene) L(`const uint8_t DESEN_${d.toUpperCase()}[8][12] = {${DESENE[d].map((r) => '{' + r.split('').join(',') + '}').join(', ')}};`);
  }
  for (const v of prog.vars) L(`long ${v} = 0;`);
  if (used.dist) {
    L(''); L('// masoara distanta cu senzorul HC-SR04, in centimetri (0 = fara ecou)');
    L('long distantaCm(int trig, int echo) {'); L('  digitalWrite(trig, LOW); delayMicroseconds(2);'); L('  digitalWrite(trig, HIGH); delayMicroseconds(10);');
    L('  digitalWrite(trig, LOW);'); L('  long durata = pulseIn(echo, HIGH, 30000);'); L('  return durata / 58;'); L('}');
  }
  L(''); L('void setup() {');
  if (used.serial) L('  Serial.begin(9600);');
  for (const p of used.out) if (!used.modes.has(p) && !used.servo.has(p) && !(BOARD && BOARD.dac === p)) L(`  pinMode(${cpin(p)}, OUTPUT);   // automat`);
  for (const p of used.servo) L(`  servo${cpin(p)}.attach(${cpin(p)});`);
  if (used.rand) L('  randomSeed(analogRead(A5));');
  if (used.mx) L('  matrice.begin();');
  const body = (list, ind) => { for (const s of list) stmt(s, ind); };
  function stmt(s, ind) {
    const I = '  '.repeat(ind);
    switch (s.k) {
      case 'mode': L(`${I}pinMode(${cpin(s.pin)}, ${s.m});`, s); break;
      case 'dwrite': L(`${I}digitalWrite(${cpin(s.pin)}, ${E(s.v)});`, s); break;
      case 'awrite': L(`${I}analogWrite(${cpin(s.pin)}, ${E(s.v)});`, s); break;
      case 'delay': L(`${I}delay(${E(s.ms)});`, s); break;
      case 'if': L(`${I}if (${E(s.c)}) {`, s); body(s.body, ind + 1); if (s.els) { L(`${I}} else {`); body(s.els, ind + 1); } L(`${I}}`); break;
      case 'repeat': L(`${I}for (int i${ind} = 0; i${ind} < ${E(s.n)}; i${ind}++) {`, s); body(s.body, ind + 1); L(`${I}}`); break;
      case 'while': L(`${I}while (${E(s.c)}) {`, s); body(s.body, ind + 1); L(`${I}}`); break;
      case 'set': L(`${I}${s.n} = ${E(s.v)};`, s); break;
      case 'change': L(`${I}${s.n} = ${s.n} + ${E(s.v)};`, s); break;
      case 'print': L(`${I}Serial.${s.nl ? 'println' : 'print'}(${E(s.v)});`, s); break;
      case 'tone': L(`${I}tone(${cpin(s.pin)}, ${E(s.f)});`, s); break;
      case 'notone': L(`${I}noTone(${cpin(s.pin)});`, s); break;
      case 'servo': L(`${I}servo${cpin(s.pin)}.write(${E(s.a)});`, s); break;
      case 'lcdinit': L(`${I}lcd.begin(16, 2);          // pornește afișajul: 16 coloane, 2 rânduri`, s); break;
      case 'lcdprint': L(`${I}lcd.setCursor(${E(s.c)}, ${E(s.r)});`, s); L(`${I}lcd.print(${E(s.v)});`); break;
      case 'lcdclear': L(`${I}lcd.clear();`, s); break;
      case 'shift': L(`${I}digitalWrite(${cpin(s.l)}, LOW);`, s); L(`${I}shiftOut(${cpin(s.d)}, ${cpin(s.c)}, MSBFIRST, ${E(s.v)});`); L(`${I}digitalWrite(${cpin(s.l)}, HIGH);`); break;
      case 'comment': L(`${I}// ${s.t}`, s); break;
      case 'mxdraw': L(`${I}memcpy(cadru, DESEN_${s.d.toUpperCase()}, sizeof(cadru));`, s); L(`${I}matrice.renderBitmap(cadru, 8, 12);`); break;
      case 'mxpix': L(`${I}cadru[${E(s.y)}][${E(s.x)}] = ${s.v};`, s); L(`${I}matrice.renderBitmap(cadru, 8, 12);`); break;
      case 'libuse': L(`${I}// ${s.cls ? 'obiectul ' + s.obj + ' (' + s.cls + ')' : 'biblioteca'} din <${s.h}>`, s); break;
      case 'libcall': L(`${I}${s.fn || '/* alege funcția */'}(${s.args});`, s); break;
      case 'cpp': L(`${I}${s.t}`, s); break;
    }
  }
  body(prog.setup, 1);
  L('}'); L(''); L('void loop() {'); body(prog.loop, 1); L('}');
  return { code: lines.join('\n') + '\n', lineOf };
}
function exprCpp(e) {
  switch (e.e) {
    case 'num': return String(+e.v || 0);
    case 'hl': return e.v ? 'HIGH' : 'LOW';
    case 'var': return e.n;
    case 'text': return JSON.stringify(String(e.v));
    case 'dread': return `digitalRead(${cpin(e.pin)})`;
    case 'aread': return `analogRead(${e.pin})`;
    case 'volt': return `(analogRead(${e.pin}) * 5.0 / 1023.0)`;
    case 'millis': return 'millis()';
    case 'dist': return `distantaCm(${cpin(e.t)}, ${cpin(e.ec)})`;
    case 'arith': return `(${exprCpp(e.a)} ${e.op} ${exprCpp(e.b)})`;
    case 'cmp': return `${exprCpp(e.a)} ${e.op} ${exprCpp(e.b)}`;
    case 'logic': return `(${exprCpp(e.a)}) ${e.op} (${exprCpp(e.b)})`;
    case 'not': return `!(${exprCpp(e.a)})`;
    case 'map': return `map(${exprCpp(e.x)}, ${exprCpp(e.a1)}, ${exprCpp(e.b1)}, ${exprCpp(e.a2)}, ${exprCpp(e.b2)})`;
    case 'rand': return `random(${exprCpp(e.a)}, ${exprCpp(e.b)})`;
    case 'libv': return e.fn ? `${e.fn}(${e.args})` : '0';
  }
  return '0';
}
function walk(prog, fs, fe) {
  const we = (e) => { if (!e || typeof e !== 'object' || !e.e) return; fe && fe(e); for (const k in e) if (e[k] && typeof e[k] === 'object' && e[k].e) we(e[k]); };
  const ws = (list) => { for (const s of list) { fs && fs(s); for (const k in s) if (s[k] && typeof s[k] === 'object' && s[k].e) we(s[k]); if (s.body) ws(s.body); if (s.els) ws(s.els); } };
  ws(prog.setup); ws(prog.loop);
}

// ---------------------------------------------------------------- interpretor (ruleaza in simulare)
// fiecare instructiune consuma un timp realist: digitalWrite ~5 us, analogRead ~112 us, Serial ~1 ms/caracter la 9600 baud
class Runtime {
  constructor(prog, io) { this.prog = prog; this.io = io; this.reset(); }
  reset() {
    this.vars = {}; for (const v of this.prog.vars) this.vars[v] = 0; this.servos = {}; this.lcds = {};
    this.wake = 0; this.gen = this._main(); this.cur = null; this.done = false; this.err = null; this.started = false;
  }
  *_main() {
    const io = this.io;
    const used = new Set(), modes = new Set(), servos = new Set();
    walk(this.prog, (s) => { if (s.k === 'mode') modes.add(s.pin); if (['dwrite', 'awrite', 'tone'].includes(s.k)) used.add(s.pin); if (s.k === 'shift') { used.add(s.d); used.add(s.c); used.add(s.l); } if (s.k === 'servo') servos.add(s.pin); }, (e) => { if (e.e === 'dist') used.add(e.t); });
    for (const p of used) if (!modes.has(p) && !servos.has(p)) io.pinMode(p, 'OUTPUT');
    for (const p of servos) io.pinMode(p, 'OUTPUT');
    yield { dt: 0.0001 };
    yield* this._list(this.prog.setup);
    for (;;) { yield* this._list(this.prog.loop); yield { dt: 1e-6 }; }
  }
  *_list(list) { for (const s of list) yield* this._s(s); }
  *_s(s) {
    const io = this.io, E = (e) => this._e(e);
    this.cur = s;
    if (this.stepping || s.bp) yield { before: true, s };     // pauza doar la pas cu pas / punct de oprire
    switch (s.k) {
      case 'mode': io.pinMode(s.pin, s.m); yield { dt: 4e-6 }; break;
      case 'dwrite': io.digitalWrite(s.pin, E(s.v) ? 1 : 0); yield { dt: 5e-6 }; break;
      case 'awrite': io.analogWrite(s.pin, E(s.v)); yield { dt: 8e-6 }; break;
      case 'delay': { const ms = Math.max(0, E(s.ms)); yield { dt: ms / 1000 + 2e-6 }; break; }
      case 'if': { const c = E(s.c); yield { dt: 1e-6 }; if (c) yield* this._list(s.body); else if (s.els) yield* this._list(s.els); break; }
      case 'repeat': { const n = E(s.n); for (let i = 0; i < n; i++) { yield* this._list(s.body); yield { dt: 1e-6 }; } break; }
      case 'while': while (E(s.c)) { yield* this._list(s.body); yield { dt: 2e-6 }; } break;
      case 'set': this.vars[s.n] = this._wrap(E(s.v)); yield { dt: 1e-6 }; break;
      case 'change': this.vars[s.n] = this._wrap((this.vars[s.n] || 0) + E(s.v)); yield { dt: 1e-6 }; break;
      case 'print': { const v = s.v.e === 'text' ? String(s.v.v) : this._fmt(s.v, E(s.v)); const t = v + (s.nl ? '\r\n' : ''); io.print(t); yield { dt: t.length * 10 / 9600 }; break; }
      case 'tone': io.tone(s.pin, E(s.f)); yield { dt: 10e-6 }; break;
      case 'notone': io.noTone(s.pin); yield { dt: 5e-6 }; break;
      case 'servo': io.servo(s.pin, E(s.a)); yield { dt: 10e-6 }; break;
      case 'shift': io.shiftOut(s.d, s.c, s.l, E(s.v) & 255); yield { dt: 150e-6 }; break;
      case 'mxdraw': io.matrix(DESENE[s.d].join('')); yield { dt: 60e-6 }; break;
      case 'mxpix': io.matrixPixel(E(s.x), E(s.y), +s.v); yield { dt: 60e-6 }; break;
      case 'libuse': if (s.cls === 'Servo') this.servos[s.obj] = null; if (s.cls === 'LiquidCrystal') this.lcds[s.obj] = this._lcdNew(s.obj, s.args); yield { dt: 1e-6 }; break;
      case 'lcdinit': this.lcds.lcd = { obj: 'lcd', pins: { rs: s.rs, en: s.en, d: [s.d4, s.d5, s.d6, s.d7] } }; yield { dt: io.lcd(this.lcds.lcd, 'begin', [16, 2]) }; break;
      case 'lcdprint': { const o = this.lcds.lcd; if (!o) { this.err = 'Blocul „scrie pe LCD” are nevoie întâi de „ecran LCD 16×2 pe pinii…” în LA PORNIRE.'; this.done = true; return; }
        const v = s.v.e === 'text' ? String(s.v.v) : this._fmt(s.v, E(s.v));
        yield { dt: io.lcd(o, 'setCursor', [E(s.c), E(s.r)]) + io.lcd(o, 'print', [v]) }; break; }
      case 'lcdclear': if (this.lcds.lcd) yield { dt: io.lcd(this.lcds.lcd, 'clear', []) }; else yield { dt: 1e-6 }; break;
      case 'libcall': yield { dt: this._libcall(s.fn, s.args) }; break;
      case 'cpp': io.libNote('cod C++'); yield { dt: 5e-6 }; break;
    }
  }
  // argumentele scrise ca text: numere, variabile si calcule simple (pentru simulare)
  _args(t) {
    const out = []; let d = 0, cur = '';
    for (const ch of String(t || '')) { if (ch === ',' && d === 0) { out.push(cur); cur = ''; continue; } if (ch === '(') d++; if (ch === ')') d--; cur += ch; }
    if (cur.trim()) out.push(cur);
    return out.map((a) => {
      const x = a.trim().replace(/\b[A-Za-z_]\w*\b/g, (n) => (n in this.vars ? '(' + this.vars[n] + ')' : /^(HIGH|true)$/.test(n) ? '1' : /^(LOW|false)$/.test(n) ? '0' : /^A[0-5]$/.test(n) ? n : 'NaN'));
      if (/^A[0-5]$/.test(x)) return x;
      if (!/^[\d\s+\-*/%().NaN]+$/.test(x)) return NaN;
      try { return Function('return (' + x + ')')(); } catch (e) { return NaN; }
    });
  }
  // LiquidCrystal(rs, en, d4..d7) / (rs, rw, en, d4..d7) / (rs, en, d0..d7) / (rs, rw, en, d0..d7)
  _lcdNew(obj, args) {
    const pin = (x) => (typeof x === 'string' ? x : x >= 14 && x <= 19 ? 'A' + (x - 14) : 'D' + x);
    const a = this._args(args).map(pin), n = a.length;
    if (![6, 7, 10, 11].includes(n) || a.some((x) => /NaN/.test(x))) { this.io.libNote(obj + ' (LiquidCrystal cu pinii „' + args + '”)'); return null; }
    const rw = n === 7 || n === 11;
    return { obj, pins: { rs: a[0], rw: rw ? a[1] : null, en: a[rw ? 2 : 1], d: a.slice(rw ? 3 : 2) } };
  }
  // argumentele unui print: "text", 'c', F("text"), numere si variabile, cu baza optionala (HEX, BIN...)
  _vals(t) {
    const parts = []; let d = 0, q = null, cur = '';
    for (const ch of String(t || '')) {
      if (q) { cur += ch; if (ch === q && cur[cur.length - 2] !== '\\') q = null; continue; }
      if (ch === '"' || ch === "'") q = ch; else if (ch === '(') d++; else if (ch === ')') d--; else if (ch === ',' && d === 0) { parts.push(cur.trim()); cur = ''; continue; }
      cur += ch;
    }
    if (cur.trim()) parts.push(cur.trim());
    const base = { DEC: 10, HEX: 16, OCT: 8, BIN: 2 }[parts[1]];
    return parts.map((x, i) => {
      if (i === 1 && base) return base;
      const m = /^F?\(?\s*"((?:[^"\\]|\\.)*)"\s*\)?$/.exec(x) || /^'(.)'$/.exec(x);
      if (m) return m[1].replace(/\\n/g, '\n').replace(/\\(.)/g, '$1');
      const v = this._args(x)[0];
      if (typeof v === 'string') return v;
      if (!isFinite(v)) return null;
      if (i === 0 && base) return Math.trunc(v).toString(base).toUpperCase();
      return Number.isInteger(v) ? String(v) : v.toFixed(/\b\d+\.\d/.test(x) || !Number.isInteger(v) ? 2 : 0);
    });
  }
  // functiile de biblioteca: Servo se simuleaza real, restul ruleaza doar pe placa
  _libcall(fn, args) {
    const io = this.io, [o, m] = String(fn || '').split('.');
    if (m && o in this.servos) {
      const a = this._args(args);
      if (m === 'attach' && a.length) { const p = typeof a[0] === 'string' ? a[0] : 'D' + a[0]; this.servos[o] = p; io.pinMode(p, 'OUTPUT'); return 10e-6; }
      if (m === 'write' && this.servos[o] && isFinite(a[0])) { io.servo(this.servos[o], a[0]); return 10e-6; }
      if (m === 'writeMicroseconds' && this.servos[o] && isFinite(a[0])) { io.servo(this.servos[o], (a[0] - 544) / (2400 - 544) * 180); return 10e-6; }
      if (m === 'detach' && this.servos[o]) { io.pinMode(this.servos[o], 'INPUT'); this.servos[o] = null; return 10e-6; }
    }
    if (m && this.lcds && this.lcds[o]) {
      const v = this._vals(args);
      if (v.some((x) => x == null)) { io.libNote(fn + '(' + args + ')'); return 20e-6; }
      return io.lcd(this.lcds[o], m, m === 'print' || m === 'write' || m === 'println' ? v : v.map((x) => +x));
    }
    io.libNote(fn || 'funcție de bibliotecă');
    return 20e-6;
  }
  _wrap(x) { if (!isFinite(x)) return 0; x = Math.trunc(x); return ((x + 2147483648) % 4294967296 + 4294967296) % 4294967296 - 2147483648; }
  _fmt(e, v) { return e.e === 'volt' ? v.toFixed(2) : String(Math.trunc(v)); }
  _e(e) {
    const io = this.io;
    switch (e.e) {
      case 'num': return +e.v || 0;
      case 'hl': return e.v ? 1 : 0;
      case 'var': return this.vars[e.n] || 0;
      case 'text': return 0;
      case 'dread': return io.digitalRead(e.pin);
      case 'aread': this.wake += 112e-6; return io.analogRead(e.pin);
      case 'volt': this.wake += 112e-6; return io.analogRead(e.pin) * 5 / 1023;
      case 'millis': return Math.floor(io.millis());
      case 'dist': { const r = io.distance(e.t, e.ec); this.wake += r.dt; return r.cm; }
      case 'arith': { const a = this._e(e.a), b = this._e(e.b);
        switch (e.op) { case '+': return a + b; case '-': return a - b; case '*': return a * b; case '/': return b === 0 ? -1 : Math.trunc(a / b); case '%': return b === 0 ? 0 : a % b; } return 0; }
      case 'cmp': { const a = this._e(e.a), b = this._e(e.b);
        switch (e.op) { case '==': return a === b ? 1 : 0; case '!=': return a !== b ? 1 : 0; case '>': return a > b ? 1 : 0; case '<': return a < b ? 1 : 0; case '>=': return a >= b ? 1 : 0; case '<=': return a <= b ? 1 : 0; } return 0; }
      case 'logic': return e.op === '&&' ? (this._e(e.a) && this._e(e.b) ? 1 : 0) : (this._e(e.a) || this._e(e.b) ? 1 : 0);
      case 'not': return this._e(e.a) ? 0 : 1;
      case 'map': { const x = this._e(e.x), a1 = this._e(e.a1), b1 = this._e(e.b1), a2 = this._e(e.a2), b2 = this._e(e.b2); return b1 === a1 ? a2 : Math.trunc((x - a1) * (b2 - a2) / (b1 - a1) + a2); }
      case 'rand': { const a = this._e(e.a), b = this._e(e.b); return b <= a ? a : a + Math.floor(Math.random() * (b - a)); }
      case 'libv': { const [o, m] = String(e.fn).split('.'); if (m === 'read' && o in this.servos) return this.io.servoAngle ? this.io.servoAngle(this.servos[o]) : 0; io.libNote(e.fn); this.wake += 20e-6; return 0; }
    }
    return 0;
  }
  // ruleaza programul pana la momentul tEnd; intoarce 'pauza' daca s-a oprit la un punct de oprire / pas cu pas
  advance(tEnd) {
    let guard = 0;
    while (!this.done && this.wake <= tEnd) {
      if (++guard > 200000) break;
      let r;
      try { r = this.gen.next(); } catch (err) { this.err = String(err); this.done = true; break; }
      if (r.done) { this.done = true; break; }
      const v = r.value;
      if (v.before) { this.stepping = false; return 'pauza'; }
      this.wake += v.dt;
    }
    return null;
  }
}

// ---------------------------------------------------------------- editorul de blocuri
function el(tag, cls, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }

class Editor {
  constructor(palette, ws, prog, onChange) {
    this.pal = palette; this.ws = ws; this.prog = prog; this.onChange = onChange; this.drag = null;
    this.renderPalette(); this.render();
    document.addEventListener('pointermove', (e) => this._move(e));
    document.addEventListener('pointerup', (e) => this._up(e));
    document.addEventListener('pointerdown', (e) => { if (this.menu && !this.menu.contains(e.target)) this._closeMenu(); }, true);
  }
  setProg(p) { this.prog = p; this.render(); }
  setBoard(cfg) { if (BOARD === cfg) return; BOARD = cfg; this.renderPalette(); this.render(); }
  setLibs(l) { LIBS = l || []; this.render(); }
  changed(struct) { if (struct) this.render(); this.onChange && this.onChange(); }

  renderPalette() {
    this.pal.innerHTML = '';
    for (const [ck, c] of Object.entries(CAT)) {
      if (c.need && !(BOARD && BOARD[c.need])) continue;
      const h = el('div', 'pal-cat', c.nume); h.style.setProperty('--c', c.col); this.pal.appendChild(h);
      if (c.bibl) { const b = el('button', 'btn-sm lib-open', '📚 Bibliotecile: caută, instalează, exemple'); b.onclick = () => this.onLibs && this.onLibs(); this.pal.appendChild(b); }
      for (const [k, b] of Object.entries(BLK)) {
        if (b.cat !== ck) continue;
        const it = el('div', 'pal-blk' + (b.corp ? ' c' : ''));
        it.style.setProperty('--c', c.col);
        it.innerHTML = b.f.map((f) => typeof f === 'string' ? `<span>${f}</span>` : `<i class="ph"></i>`).join(' ');
        if (b.ajutor) it.title = b.ajutor;
        it.addEventListener('pointerdown', (e) => { e.preventDefault(); this._start(e, { k, id: sid(), ...b.nou(this.prog) }, null, it); });
        this.pal.appendChild(it);
      }
    }
    const v = el('div', 'pal-cat', 'Variabilele programului'); v.style.setProperty('--c', CAT.var.col); this.pal.appendChild(v);
    const vl = el('div', 'pal-vars'); this.pal.appendChild(vl); this.varList = vl; this._renderVars();
  }
  _renderVars() {
    const vl = this.varList; vl.innerHTML = '';
    for (const n of this.prog.vars) {
      const r = el('div', 'var-row', `<span>${n}</span>`); const x = el('button', 'mini', '×'); x.title = 'Șterge variabila';
      x.onclick = () => { this.prog.vars = this.prog.vars.filter((q) => q !== n); this._renderVars(); this.changed(true); };
      r.appendChild(x); vl.appendChild(r);
    }
    const add = el('button', 'btn-sm', '+ variabilă nouă');
    add.onclick = () => {
      const n = (prompt('Numele variabilei (litere, cifre, _):', 'valoare') || '').trim().replace(/[^A-Za-z0-9_]/g, '_');
      if (!n || /^\d/.test(n) || this.prog.vars.includes(n)) return;
      this.prog.vars.push(n); this._renderVars(); this.changed(true);
    };
    vl.appendChild(add);
  }

  render() {
    const ws = this.ws; const sc = ws.scrollTop; ws.innerHTML = '';
    for (const [key, titlu, sub] of [['setup', 'LA PORNIRE', 'o singură dată, când primește curent — setup()'], ['loop', 'MEREU', 'se repetă la nesfârșit — loop()']]) {
      const box = el('div', 'root-box'); box.innerHTML = `<div class="root-h"><b>${titlu}</b><span>${sub}</span></div>`;
      box.appendChild(this._list(this.prog[key])); ws.appendChild(box);
    }
    ws.scrollTop = sc;
    this._renderVars && this.varList && this._renderVars();
  }
  _list(list) {
    const c = el('div', 'blist'); c._list = list;
    const slot = (i) => { const s = el('div', 'slot'); s._list = list; s._idx = i; return s; };
    c.appendChild(slot(0));
    list.forEach((s, i) => { c.appendChild(this._stmt(s, list)); c.appendChild(slot(i + 1)); });
    if (!list.length) c.appendChild(el('div', 'empty', 'trage blocuri aici'));
    return c;
  }
  _stmt(s, list) {
    const b = BLK[s.k]; const col = CAT[b.cat].col;
    const d = el('div', 'blk' + (b.corp ? ' c' : '')); d.style.setProperty('--c', col); d._s = s; d.dataset.sid = s.id;
    const h = el('div', 'blk-h');
    const bp = el('span', 'bp' + (s.bp ? ' on' : '')); bp.title = 'Punct de oprire: simularea se oprește înainte de acest bloc';
    bp.onclick = (e) => { e.stopPropagation(); s.bp = !s.bp; bp.classList.toggle('on', !!s.bp); };
    h.appendChild(bp);
    for (const f of b.f) h.appendChild(typeof f === 'string' ? el('span', 'w', f) : this._field(s, f));
    if (b.alt) {
      const a = el('button', 'mini', s.els ? '− altfel' : '+ altfel'); a.title = 'Adaugă / scoate ramura „altfel”';
      a.onclick = () => { s.els = s.els ? null : []; this.changed(true); }; h.appendChild(a);
    }
    const x = el('button', 'mini del', '×'); x.title = 'Șterge blocul';
    x.onclick = () => { const i = list.indexOf(s); if (i >= 0) list.splice(i, 1); this.changed(true); };
    h.appendChild(x);
    if (b.ajutor) h.title = b.ajutor;
    h.addEventListener('pointerdown', (e) => {
      if (e.target.closest('input,select,button,.ex,.bp')) return;
      e.preventDefault(); this._start(e, s, list, d);
    });
    d.appendChild(h);
    if (b.corp) {
      const bd = el('div', 'blk-b'); bd.appendChild(this._list(s.body)); d.appendChild(bd);
      if (s.els) { d.appendChild(el('div', 'blk-m', '<span class="w">altfel</span>')); const eb = el('div', 'blk-b'); eb.appendChild(this._list(s.els)); d.appendChild(eb); }
      d.appendChild(el('div', 'blk-f'));
    }
    return d;
  }
  _pinSel(val, opts, set) {
    const sel = el('select', 'pin-sel'); for (const o of opts) { const op = el('option', null, o.replace(/^D/, 'D') + (PWM.has(o) ? ' ~' : '')); op.value = o; sel.appendChild(op); }
    sel.value = val; sel.onchange = () => { set(sel.value); this.changed(false); }; return sel;
  }
  _field(s, f) {
    if (f.pin) return this._pinSel(s[f.pin], PINI_D.concat(PINI_A), (v) => (s[f.pin] = v));
    if (f.pinP) return this._pinSel(s[f.pinP], [...PWM].concat(BOARD && BOARD.dac ? [BOARD.dac] : []), (v) => (s[f.pinP] = v));
    if (f.libuse) return this._libUse(s);
    if (f.libfn) return this._libFn(s, f.libfn, false);
    if (f.args) { const i = el('input', 'txt args'); i.value = s[f.args]; i.placeholder = this._sig(s.fn); i.title = i.placeholder; i.style.width = Math.max(6, i.value.length + 2, Math.min(30, i.placeholder.length)) + 'ch'; i.oninput = () => { s[f.args] = i.value; this.changed(false); }; return i; }
    if (f.sel) { const sel = el('select'); for (const [v, t] of f.opts) { const o = el('option', null, t); o.value = v; sel.appendChild(o); } sel.value = s[f.sel]; sel.onchange = () => { s[f.sel] = sel.value; this.changed(false); }; return sel; }
    if (f.var) return this._varSel(s, f.var);
    if (f.txt) { const i = el('input', 'txt' + (f.lat ? ' wide' : '')); i.value = s[f.txt]; i.oninput = () => { s[f.txt] = i.value; this.changed(false); }; return i; }
    if (f.chk) { const l = el('label', 'chk'); const i = el('input'); i.type = 'checkbox'; i.checked = !!s[f.chk]; i.onchange = () => { s[f.chk] = i.checked; this.changed(false); }; l.appendChild(i); l.appendChild(document.createTextNode(f.lab)); return l; }
    if (f.ex) return this._expr(s[f.ex], (ne) => { s[f.ex] = ne; });
  }
  _sig(fn) { const f = libFns(this.prog).find((x) => x.v === fn); return f ? f.sig || '(fără argumente)' : ''; }
  _libUse(s) {
    const w = el('span', 'libuse');
    const hs = el('select', 'lib-sel');
    const all = LIBS.flatMap((b) => b.headere.map((h) => [h.h, b.nume]));
    if (!all.some(([h]) => h === s.h)) all.unshift([s.h, '']);
    for (const [h, n] of all) { const o = el('option', null, h + (n && n + '.h' !== h ? '  — ' + n : '')); o.value = h; hs.appendChild(o); }
    hs.value = s.h;
    hs.onchange = () => { s.h = hs.value; const H = headerOf(s.h); s.cls = H ? Object.keys(H.clase).find((c) => Object.keys(H.clase[c].metode).length) || '' : ''; s.obj = objName(s.cls); s.args = ''; this.changed(true); };
    const H = headerOf(s.h);
    const cs = el('select', 'cls-sel');
    const opts = [['', '(doar #include)']].concat((H ? Object.keys(H.clase) : s.cls ? [s.cls] : []).map((c) => [c, c]));
    if (s.cls && !opts.some(([c]) => c === s.cls)) opts.push([s.cls, s.cls]);
    for (const [v, t] of opts) { const o = el('option', null, t); o.value = v; cs.appendChild(o); }
    cs.value = s.cls; cs.onchange = () => { s.cls = cs.value; s.obj = objName(s.cls); this.changed(true); };
    w.append(el('span', 'w', 'folosește biblioteca'), hs, el('span', 'w', s.cls ? 'creează' : ''), cs);
    if (s.cls) {
      const on = el('input', 'txt'); on.value = s.obj; on.title = 'Numele obiectului'; on.style.width = Math.max(6, s.obj.length + 2) + 'ch';
      on.onchange = () => { s.obj = on.value.replace(/\W/g, '_').replace(/^(\d)/, '_$1') || 'obiect1'; this.changed(true); };
      const ar = el('input', 'txt args'); ar.value = s.args; const ct = H && H.clase[s.cls] ? H.clase[s.cls].ctor : [];
      ar.placeholder = ct.filter(Boolean).join('  |  ') || '(fără argumente)'; ar.title = 'Argumentele constructorului: ' + ar.placeholder; ar.style.width = Math.max(6, s.args.length + 2, Math.min(28, ar.placeholder.length)) + 'ch';
      ar.oninput = () => { s.args = ar.value; this.changed(false); };
      w.append(el('span', 'w', 'numit'), on, el('span', 'w', '('), ar, el('span', 'w', ')'));
    }
    return w;
  }
  _libFn(o, k, valoare) {
    const sel = el('select', 'fn-sel');
    let fs = libFns(this.prog); if (valoare) fs = fs.filter((x) => x.ret && !/^void\b/.test(x.ret));
    if (!fs.length) { const op = el('option', null, '(pune întâi „folosește biblioteca”)'); op.value = ''; sel.appendChild(op); }
    if (o[k] && !fs.some((x) => x.v === o[k])) { const op = el('option', null, o[k]); op.value = o[k]; sel.appendChild(op); }
    for (const f of fs) { const op = el('option', null, f.v); op.value = f.v; op.title = (f.ret || '') + ' ' + f.v + '(' + f.sig + ')'; sel.appendChild(op); }
    if (!o[k] && fs.length) o[k] = fs[0].v;
    sel.value = o[k]; sel.onchange = () => { o[k] = sel.value; this.changed(true); }; return sel;
  }
  _varSel(o, k) {
    const sel = el('select', 'var-sel');
    if (!this.prog.vars.length) { const op = el('option', null, '(creează o variabilă)'); op.value = ''; sel.appendChild(op); }
    for (const v of this.prog.vars) { const op = el('option', null, v); op.value = v; sel.appendChild(op); }
    sel.value = o[k]; sel.onchange = () => { o[k] = sel.value; this.changed(false); }; return sel;
  }
  _num(o, k) { const i = el('input', 'num'); i.type = 'number'; i.value = o[k]; i.style.width = Math.max(4, String(o[k]).length + 2.5) + 'ch'; i.oninput = () => { o[k] = i.value === '' ? 0 : +i.value; i.style.width = Math.max(4, i.value.length + 2.5) + 'ch'; this.changed(false); }; return i; }
  _expr(e, set) {
    const d = el('span', 'ex ex-' + e.e);
    const kind = el('span', 'ex-k', '▾'); kind.title = 'Schimbă ce se pune aici';
    kind.onclick = (ev) => { ev.stopPropagation(); this._menu(kind, (k) => { set(newExpr(k, this.prog)); this.changed(true); }); };
    const sub = (k) => this._expr(e[k], (ne) => { e[k] = ne; });
    const add = (...xs) => { for (const x of xs) d.appendChild(typeof x === 'string' ? el('span', 'w', x) : x); };
    const opSel = (ops) => { const s = el('select', 'op'); for (const [v, t] of ops) { const o = el('option', null, t); o.value = v; s.appendChild(o); } s.value = e.op; s.onchange = () => { e.op = s.value; this.changed(false); }; return s; };
    switch (e.e) {
      case 'num': add(this._num(e, 'v')); break;
      case 'hl': { const s = el('select'); s.innerHTML = '<option value="1">SUS</option><option value="0">JOS</option>'; s.value = e.v ? '1' : '0'; s.onchange = () => { e.v = +s.value; this.changed(false); }; add(s); break; }
      case 'var': add(this._varSel(e, 'n')); break;
      case 'text': { const i = el('input', 'txt'); i.value = e.v; i.oninput = () => { e.v = i.value; this.changed(false); }; add('„', i, '”'); break; }
      case 'dread': add('citește', this._pinSel(e.pin, PINI_D.concat(PINI_A), (v) => (e.pin = v))); break;
      case 'aread': add('analog', this._pinSel(e.pin, PINI_A, (v) => (e.pin = v))); break;
      case 'volt': add('volți pe', this._pinSel(e.pin, PINI_A, (v) => (e.pin = v))); break;
      case 'millis': add('timp ms'); break;
      case 'dist': add('distanța cm  trig', this._pinSel(e.t, PINI_D, (v) => (e.t = v)), 'echo', this._pinSel(e.ec, PINI_D, (v) => (e.ec = v))); break;
      case 'arith': add(sub('a'), opSel([['+', '+'], ['-', '−'], ['*', '×'], ['/', '÷'], ['%', 'rest']]), sub('b')); break;
      case 'cmp': add(sub('a'), opSel([['==', '='], ['!=', '≠'], ['>', '>'], ['<', '<'], ['>=', '≥'], ['<=', '≤']]), sub('b')); break;
      case 'logic': add(sub('a'), opSel([['&&', 'și'], ['||', 'sau']]), sub('b')); break;
      case 'not': add('NU', sub('a')); break;
      case 'map': add('transformă', sub('x'), 'din', sub('a1'), '…', sub('b1'), 'în', sub('a2'), '…', sub('b2')); break;
      case 'rand': add('aleator între', sub('a'), 'și', sub('b')); break;
      case 'libv': { const i = el('input', 'txt args'); i.value = e.args; i.placeholder = this._sig(e.fn); i.style.width = Math.max(4, e.args.length + 2) + 'ch'; i.oninput = () => { e.args = i.value; this.changed(false); }; add(this._libFn(e, 'fn', true), '(', i, ')'); break; }
    }
    d.appendChild(kind);
    return d;
  }
  _menu(anchor, pick) {
    this._closeMenu();
    const m = el('div', 'ex-menu'); this.menu = m;
    for (const [k, t] of EXPR) { const it = el('div', 'ex-mi', t); it.onclick = () => { this._closeMenu(); pick(k); }; m.appendChild(it); }
    document.body.appendChild(m);
    const r = anchor.getBoundingClientRect();
    m.style.left = Math.min(window.innerWidth - 270, r.left) + 'px'; m.style.top = Math.min(window.innerHeight - m.offsetHeight - 8, r.bottom + 4) + 'px';
  }
  _closeMenu() { if (this.menu) { this.menu.remove(); this.menu = null; } }

  // -------- drag & drop
  _start(e, s, fromList, srcEl) {
    const g = el('div', 'drag-ghost'); g.innerHTML = srcEl.querySelector('.blk-h') ? srcEl.querySelector('.blk-h').innerText.replace(/[×●]/g, '') : srcEl.innerText;
    g.style.setProperty('--c', getComputedStyle(srcEl).getPropertyValue('--c'));
    document.body.appendChild(g);
    this.drag = { s, fromList, g, srcEl, x0: e.clientX, y0: e.clientY, moved: false };
    if (fromList) srcEl.classList.add('dragging');
    this._move(e);
  }
  _move(e) {
    const d = this.drag; if (!d) return;
    d.moved = d.moved || Math.abs(e.clientX - d.x0) + Math.abs(e.clientY - d.y0) > 4;
    d.g.style.left = e.clientX + 12 + 'px'; d.g.style.top = e.clientY - 10 + 'px';
    let best = null, bd = 1e9;
    for (const sl of this.ws.querySelectorAll('.slot')) {
      if (d.fromList && d.srcEl.contains(sl)) continue;
      const r = sl.getBoundingClientRect();
      if (e.clientX < r.left - 40 || e.clientX > r.right + 40) continue;
      const dy = Math.abs(e.clientY - (r.top + r.height / 2)), dx = e.clientX < r.left ? r.left - e.clientX : 0;
      const dist = dy + dx * 0.5;
      if (dist < bd) { bd = dist; best = sl; }
    }
    if (bd > 60) best = null;
    if (this.hot !== best) { if (this.hot) this.hot.classList.remove('hot'); this.hot = best; if (best) best.classList.add('hot'); }
    d.overPal = this.pal.contains(document.elementFromPoint(e.clientX, e.clientY));
    d.g.classList.toggle('del', !!(d.overPal && d.fromList));
  }
  _up() {
    const d = this.drag; if (!d) return; this.drag = null;
    d.g.remove(); if (d.srcEl) d.srcEl.classList.remove('dragging');
    const hot = this.hot; if (hot) hot.classList.remove('hot'); this.hot = null;
    if (!d.moved) return;
    if (d.fromList && d.overPal) { const i = d.fromList.indexOf(d.s); if (i >= 0) d.fromList.splice(i, 1); this.changed(true); return; }
    if (!hot) return;
    let idx = hot._idx;
    if (d.fromList) { const i = d.fromList.indexOf(d.s); if (i >= 0) { d.fromList.splice(i, 1); if (d.fromList === hot._list && i < idx) idx--; } }
    hot._list.splice(idx, 0, d.s);
    this.changed(true);
  }
  highlight(s) {
    for (const x of this.ws.querySelectorAll('.blk.run')) x.classList.remove('run');
    if (!s) return;
    const b = this.ws.querySelector(`.blk[data-sid="${s.id}"]`); if (b) { b.classList.add('run'); const r = b.getBoundingClientRect(), wr = this.ws.getBoundingClientRect(); if (r.top < wr.top || r.bottom > wr.bottom) b.scrollIntoView({ block: 'center' }); }
  }
}

function ensureIds(prog) { walk(prog, (s) => { if (!s.id) s.id = sid(); }); return prog; }
function emptyProg() { return { vars: [], setup: [], loop: [] }; }

window.PROG = { Editor, Runtime, genCpp, ensureIds, emptyProg, BLK, CAT, PWM, sid, DESENE, libFns, setBoard: (c) => { BOARD = c; } };
})();
