// autotest.js - verificare automata (NovaStudio.exe --autotest raport.txt)
window.NOVA_AUTOTEST = async function () {
  const out = []; const N = window.NOVA;
  const chk = (nume, v, lo, hi, u = '') => out.push((v >= lo && v <= hi ? 'OK   ' : 'ERR  ') + nume + ': ' + (+v).toPrecision(4) + ' ' + u + '  [' + lo + '..' + hi + ']');
  const byName = (n) => { const p = N.proj.parts.find((q) => q.name === n); return N.insts.get(p.id); };
  try {
    const { Circuit, Resistor, VSource, BJT, Capacitor } = SIM;
    { const c = new Circuit(), v = c.node(), b = c.node(), col = c.node(); c.add(new VSource(v, 0, 5, 1e-3)); c.add(new Resistor(v, b, 1000)); c.add(new Resistor(v, col, 220)); const q = c.add(new BJT(col, b, 0)); c.dc(); chk('motor: NPN saturat Ic', q.Ic * 1000, 21, 23, 'mA'); }
    { const c = new Circuit(), a = c.node(), m = c.node(); c.add(new VSource(a, 0, 5, 1e-3)); c.add(new Resistor(a, m, 1000)); c.add(new Capacitor(m, 0, 100e-6)); for (let i = 0; i < 1000; i++) c.step(1e-4); chk('motor: RC dupa tau', c.V[m], 3.12, 3.2, 'V'); }

    N.loadProj(N.EXEMPLE.blink()); N.runFor(0.3); chk('blink: LED aprins', byName('LED1').el.Id * 1000, 11, 15, 'mA'); N.runFor(0.4); chk('blink: LED stins', byName('LED1').el.Id * 1000, 0, 0.01, 'mA');
    N.loadProj(N.EXEMPLE.greseala()); const why = N.runFor(1); chk('LED fara rezistenta: simularea se opreste', why ? 1 : 0, 1, 1); chk('LED fara rezistenta: curent', byName('LED1').el.Id * 1000, 80, 110, 'mA');
    N.loadProj(N.EXEMPLE['555']()); let tr = [], last = null;
    for (let i = 0; i < 300; i++) { N.runFor(0.01); const on = byName('LED1').el.Id > 0.002; if (last === false && on) tr.push(N.sim.t); last = on; }
    chk('NE555 astabil: perioada', tr.length > 1 ? (tr[tr.length - 1] - tr[0]) / (tr.length - 1) : 0, 0.68, 0.76, 's');
    N.loadProj(N.EXEMPLE.releu()); N.runFor(0.5); chk('releu: curent bobina', byName('K1').coil.iL * 1000, 60, 75, 'mA'); chk('releu: contact inchis', byName('K1').on ? 1 : 0, 1, 1);
    N.runFor(0.7); chk('releu: fara supratensiune (dioda)', [...N.alertLog.keys()].filter((k) => k.startsWith('vce')).length, 0, 0);
    N.loadProj(N.EXEMPLE.buton()); N.runFor(0.2); chk('buton liber: LED stins', byName('LED1').el.Id * 1000, 0, 0.01, 'mA'); PARTS.buton.press(byName('SW1'), true); N.runFor(0.2); chk('buton apasat: LED aprins', byName('LED1').el.Id * 1000, 10, 15, 'mA');
    N.loadProj(N.EXEMPLE.servo()); N.runFor(1.5); chk('servo: unghi pentru 60 cm', byName('SRV1').ang, 48, 56, '°');
    N.loadProj(N.EXEMPLE.r4matrice()); N.runFor(0.2); const mx = () => N.sim.mcuInst.mcu.matrix.reduce((x, y) => x + y, 0);
    chk('R4 WiFi: matricea arata inima', mx(), 32, 32, 'LED'); chk('R4 WiFi: LED 470 ohm', byName('LED1').el.Id * 1000, 0, 0.01, 'mA');
    PARTS.buton.press(byName('SW1'), true); N.runFor(0.2); chk('R4 WiFi: buton -> zambet', mx(), 12, 12, 'LED'); chk('R4 WiFi: LED aprins', byName('LED1').el.Id * 1000, 5, 7, 'mA');
    chk('R4: C++ cu Arduino_LED_Matrix', /Arduino_LED_Matrix\.h/.test(PROG.genCpp(N.proj.prog).code) ? 1 : 0, 1, 1);
    N.loadProj(N.EXEMPLE.r4dac()); N.runFor(0.05); const A0 = () => N.sim.ck.V[N.nodeOf(N.sim.mcuInst.id, 'A0')]; const v1 = A0(); N.runFor(0.004);
    chk('R4 Minima: DAC creste 2 trepte / 4 ms', A0() - v1, 0.25, 0.35, 'V');
    N.loadProj(N.EXEMPLE.blink()); N.proj.parts[0].type = 'unor4m'; N.rebuild(); N.runFor(0.3);
    chk('R4: LED 220 ohm -> avertizare 8 mA', [...N.alertLog.keys()].filter((k) => k.startsWith('pin:D13')).length, 1, 1);
    N.loadProj(N.EXEMPLE.bibservo()); N.runFor(1); chk('biblioteca Servo.h simulata', byName('SRV1').target, 88, 92, '°');
    chk('C++ cu biblioteca Servo', /Servo motor;[\s\S]*motor\.attach\(9\)[\s\S]*motor\.write\(unghi\)/.test(PROG.genCpp(N.proj.prog).code) ? 1 : 0, 1, 1);
    const lcdRows = () => { const c = N.sim.mcuInst && [...N.insts.values()].find((i) => i.lcd).ctl; return [0, 0x40].map((b) => String.fromCharCode(...c.dd.slice(b, b + 16))); };
    N.loadProj(N.EXEMPLE.lcd()); N.runFor(0.4); let rr = lcdRows();
    chk('LCD 16x2: randul 1 "NOVA Studio"', rr[0].trim() === 'NOVA Studio' ? 1 : 0, 1, 1); chk('LCD 16x2: tensiunea A0 afisata', rr[1].startsWith('A0 = 2.50 V') ? 1 : 0, 1, 1);
    chk('LCD: C++ cu LiquidCrystal', /LiquidCrystal lcd\(12, 11, 5, 4, 3, 2\)[\s\S]*lcd\.begin\(16, 2\)[\s\S]*lcd\.setCursor\(5, 1\);\s*lcd\.print\(\(analogRead\(A0\)/.test(PROG.genCpp(N.proj.prog).code) ? 1 : 0, 1, 1);
    { const p = N.EXEMPLE.lcd(), L = p.parts.find((q) => q.name === 'LCD1').id, w4 = p.wires.find((w) => w.a.part === L && w.a.pin === 'D4'), w5 = p.wires.find((w) => w.a.part === L && w.a.pin === 'D5'); [w4.b.pin, w5.b.pin] = [w5.b.pin, w4.b.pin];
      N.loadProj(p); N.runFor(0.4); chk('LCD: fire D4/D5 inversate -> text stricat + avertizare', lcdRows()[0].trim() !== 'NOVA Studio' && [...N.alertLog.keys()].some((k) => k.startsWith('lcdw')) ? 1 : 0, 1, 1); }
    { const p = N.EXEMPLE.lcd(); p.wires = p.wires.filter((w) => w.a.pin !== 'RW'); N.loadProj(p); N.runFor(0.4); chk('LCD: RW in aer -> nu primeste nimic', lcdRows()[0].trim() === '' && [...N.alertLog.keys()].some((k) => k.startsWith('lcdrw')) ? 1 : 0, 1, 1); }
    N.loadProj(N.EXEMPLE.lcdbib()); N.runFor(1.05); rr = lcdRows(); chk('LCD prin biblioteca LiquidCrystal: contor', rr[0].startsWith('Numar:') ? +rr[1].trim() : -1, 8, 11);
    N.loadProj(N.EXEMPLE.servo());
    const g = PROG.genCpp(N.proj.prog).code; chk('C++ generat contine Servo', /servo9\.write/.test(g) && /distantaCm\(7, 6\)/.test(g) ? 1 : 0, 1, 1);
  } catch (e) { out.push('ERR  exceptie: ' + e.stack); }
  const text = out.join('\n');
  await fetch('/api/raport', { method: 'POST', headers: { 'X-Cheie': window.NOVA_API.cheie, 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
};
