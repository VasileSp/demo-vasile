"""Autotest: python simulator_circuite.py --autotest [raport.txt]
Fiecare grup ruleaza in procesul lui, cate patru odata; toata verificarea dureaza cam un minut."""
import concurrent.futures as cf
import math
import multiprocessing as mp
import os
import re
import tempfile
import time

import numpy as np


class R(list):
    def aprox(self, nume, x, teorie, tol):
        x = float(x)
        self.append((abs(x - teorie) <= tol * abs(teorie), f'{nume}: {x:.5g} (asteptat {teorie:.5g} +-{tol:.0%})'))

    def ok(self, nume, c, detalii=''):
        self.append((bool(c), f'{nume} {detalii}'.strip()))


def _nod(s, nl, t):
    r, p = t.split('.')
    return nl['nod'][(r, next(k for k, (a, _) in enumerate(s.pini(s.piese[r])) if a['n'] == p))]


# ------------------------------------------------------------------ circuite, comparate cu formulele
def t_circuite(r):
    from schema import exemple as X
    from schema.motor import Motor
    m = Motor()

    def go(s, com):
        nl = s.netlist()
        d, e = m.ruleaza(nl['linii'], com, 40)
        if not d:
            raise RuntimeError(f'{s.titlu}: {e}')
        return nl, d
    s = X.clipitor()
    nl, d = go(s, 'tran 50u 4 0 50u uic')
    v = d[_nod(s, nl, 'U1.3')] > 4
    r.aprox('NE555 frecventa', 1 / np.diff(d['time'][1:][v[1:] & ~v[:-1]])[-1], 1.4427 / (104e3 * 10e-6), .02)
    s = X.sursa()
    nl, d = go(s, 'tran 50u 0.3 0 50u')
    r.aprox('7805 iesire', np.mean(d[_nod(s, nl, 'U1.3')][d['time'] > .2]), 5, .02)
    s = X.filtru()
    nl, d = go(s, 'ac dec 40 10 100k')
    a, f = abs(d[_nod(s, nl, 'U1.6')]), d['frequency'].real
    r.aprox('Sallen-Key panta [dB/dec]', 20 * math.log10(np.interp(5e4, f, a) / np.interp(5e3, f, a)), -40, .05)
    s = X.amplificator()
    nl, d = go(s, 'op')
    r.aprox('BC547 Vbe', d[_nod(s, nl, 'Q1.2')][0] - d[_nod(s, nl, 'Q1.3')][0], .65, .1)
    for on in (False, True):
        s = X.releu()
        s.piese['S1']['p']['inchis'] = on
        nl, d = go(s, 'tran 50u 0.1 0 50u')
        r.ok(f'releu {"cuplat" if on else "decuplat"}', (abs(d['vh1_i#branch'][-1]) > .3) == on)
    s = X.lumini()
    nl, d = go(s, 'tran 100u 1 0 100u uic')
    p = [k for t in np.arange(.02, 1, .01) for k in range(1, 6) if np.interp(t, d['time'], d[f'vd{k}_i#branch']) > 1e-3]
    p = [a for a, b in zip(p, [0] + p) if a != b]
    r.ok('4017 numara in ordine', len(p) > 5 and all(b == a % 5 + 1 for a, b in zip(p, p[1:])), str(p[:8]))
    m.inchide()


# ------------------------------------------------------------------ placi
W = 'void loop(){}\nvoid setup(){Serial.begin(9600);%s}'
LIMBAJ = [
    ('int x=32767; x++; Serial.println(x);', '-32768|'), ('unsigned int x=0; x--; Serial.println(x);', '65535|'), ('Serial.println(1000*60);', '-5536|'), ('Serial.println(1000L*60);', '60000|'),
    ('byte b=250; b+=10; Serial.println(b);', '4|'), ('Serial.println(7/2); Serial.println(-7/2); Serial.println(-7%3); Serial.println(7/2.0);', '3|-3|-1|3.50|'),
    ('int s=0; for(int i=0;i<10;i++){ if(i==3) continue; if(i==7) break; s+=i; } Serial.println(s);', '18|'),
    ('for(int i=0;i<4;i++){ switch(i){ case 0: Serial.print("a"); case 1: Serial.print("b"); break; case 2: continue; default: Serial.print("z"); } Serial.print("-"); } Serial.println();', 'ab-b-z-|'),
    ('int a[3]={1,2,3}; a[1]++; a[2]*=5; Serial.println(a[0]+a[1]+a[2]); Serial.println(sizeof(a)/sizeof(a[0]));', '19|3|'), ('int i=5; int j=i++ + ++i; Serial.println(j); Serial.println(i);', '12|7|'),
    ('Serial.println(0xF0 | B101, HEX); Serial.println(1<<4); Serial.println(~5);', 'F5|16|-6|'), ('String s="abc"; s+=12; s.toUpperCase(); Serial.println(s); Serial.println(s.length()); Serial.println(s.indexOf("C"));', 'ABC12|5|2|'),
    ('char b[12]; sprintf(b,"%03d:%s",7,"ok"); Serial.println(b);', '007:ok|'), ('Serial.println(3.14159,3); Serial.println(map(512,0,1023,0,255)); Serial.println(constrain(300,0,255));', '3.142|127|255|'),
    ('int n=0; do { n++; if(n==2) continue; } while(n<4); Serial.println(n); int k=3; while(k--) Serial.print(k);', '4|210'), ("char c='A'; c++; Serial.println(c); Serial.println('A'+1);", 'B|66|'),
    ('unsigned long a=5, b=10; Serial.println(a-b);', '4294967291|'), ('float f=2; f/=3; Serial.println(f); bool z=5; Serial.println(z);', '0.67|1|'),
    ('int m[2][3]={{1,2,3},{4,5,6}}; m[1][2]+=4; Serial.println(m[1][2]); Serial.println(m[0][1]);', '10|2|'), ('Serial.println(min(3,2.5)); Serial.println(abs(-4)); Serial.println(pow(2,10));', '2.50|4|1024.00|')]


def t_limbaj(r):
    from schema import arduino as A

    def ruleaza(src, fam='avr'):
        o = []
        q = A.Rulare(A.traduce(src, fam), dict(ref='A1', fam=fam, io={}, vcc='v', gnd='0', prag=3, led=(13, 1)), {}, o.append)
        for k in range(1, 300):
            q.pas(k * 1e-3, {'v': 5.0, '0': 0.0})
        q.opreste()
        return ''.join(x[2] if x[0] == 'serial' else f'<{x[3]}>' for x in o).replace('\r\n', '|')
    for s, a in LIMBAJ:
        x = ruleaza(W % s)
        r.ok('limbaj', x == a, f'{s[:60]} -> {x}' + ('' if x == a else f'  (asteptat {a})'))
    x = ruleaza(W % 'int x=32767; x++; Serial.println(x);', 'esp32')
    r.ok('int de 32 biti pe ESP32', x == '32768|', x)
    for s in ('int x = y;', 'digitalWrite(3);', 'Serial.println("a")', 'int*p;', 'WiFi.begin("a");', '__import__("os");', 'rt.ext;'):
        try:
            A.traduce(W % s, 'avr')
            r.ok('greseala prinsa', False, s)
        except A.EroareCod as e:
            r.ok('greseala prinsa', e.linie == 2, f'{s} -> {e}')
    x = ruleaza(W % 'int a[2]; a[5]=1;')
    r.ok('indice in afara tabloului', 'in afara tabloului' in x, x)


def _placa(tip, cod, leg, T, mai):
    """simuleaza in regim interactiv o placa cu pinii `leg` = {pin: nod}"""
    from schema import model as M
    from schema.motor import Motor
    s = M.Schema()
    s.adauga('GND', 300, 300)
    a, pus = s.adauga(tip, 0, 0, cod=cod), set()
    for p, xy in s.pini(s.piese[a]):
        n = p['nume'].split('/')[0]
        if n in leg and n not in pus:
            pus.add(n)
            s.adauga('ETICHETA', *xy, val=leg[n])
    y = 0
    for tp, na, nb, par in mai:
        y += 60
        q = s.adauga(tp, 100, y, **par)
        P = s.pini(s.piese[q])
        s.adauga('ETICHETA', *P[0][1], val=na)
        s.adauga('ETICHETA', *P[1][1], val=nb)
    nl = s.netlist(True)
    m = Motor()
    m.porneste(True)
    m.con.send(('viu', nl['linii'], nl['ext'], s.pas_auto(), 1e6, nl['placi'], nl['salt']))
    D, ser, nume, t0 = [], '', None, time.time()
    while time.time() - t0 < 40 and m.con.poll(20):
        q = m.con.recv()
        if q[0] == 'd':
            nume = q[1]
            D.append(q[2])
            if q[2][-1][nume.index('time')] > T:
                break
        elif q[0] == 'serial':
            ser += q[2]
        elif q[0] == 'eroare':
            raise RuntimeError(str(q))
    m.inchide()
    D = np.concatenate(D)
    return {a: D[:, i] for i, a in enumerate(nume)}, ser


def _fronturi(d, n, prag):
    v, t = d[n], d['time']
    return t[1:][(v[1:] > prag) & (v[:-1] <= prag)]


def t_nano(r):
    d, s = _placa('NANO', 'void setup(){pinMode(4,OUTPUT);Serial.begin(9600);} void loop(){digitalWrite(4,HIGH);delay(5);digitalWrite(4,LOW);delay(15);Serial.println(analogRead(A0));}',
                  {'D4': 'OUT', 'GND': 'GND', 'A0': 'MIJ', '5V': 'V5X'}, .4, [('R', 'OUT', 'GND', dict(val='220')), ('R', 'V5X', 'MIJ', dict(val='10k')), ('R', 'MIJ', 'GND', dict(val='10k'))])
    r.aprox('Nano: perioada [ms]', np.diff(_fronturi(d, 'n_out', 2)).mean() * 1e3, 20.13, .01)
    v = d['n_out']
    r.aprox('Nano: iesire cu 220 ohm [V]', np.median(v[v > 2]), np.median(d['a1_v5']) * 220 / 245, .01)
    r.aprox('Nano: analogRead la jumatate', float(s.split()[2]), 511.5, .01)
    d, s = _placa('PROMINI', 'void setup(){analogWrite(9,64);} void loop(){}', {'D9': 'P', 'GND': 'GND'}, .1, [('R', 'P', 'F', dict(val='10k')), ('C', 'F', 'GND', dict(val='1u'))])
    t = d['time']
    q = (t > .02) & (t < .02 + 39 / 490.2)
    r.aprox('Pro Mini: PWM mediu [V]', np.trapezoid(d['n_p'][q], t[q]) / np.ptp(t[q]), np.median(d['a1_v5']) * 64 / 255, .02)


def t_nano2(r):
    d, s = _placa('NANO', 'void setup(){Serial.begin(115200);pinMode(4,INPUT_PULLUP);Serial.println(digitalRead(4));for(int i=0;i<3;i++)Serial.println(pulseIn(3,HIGH));Serial.println(pulseIn(5,HIGH,3000));} void loop(){}',
                  {'D3': 'X', 'D4': 'L', 'D5': 'M', 'GND': 'GND'}, .05,
                  [('GEN', 'X', 'GND', dict(forma='dreptunghi', val='2.5', offset='2.5', frecventa='400', umplere='30')), ('R', 'L', 'GND', dict(val='10Meg')), ('R', 'M', 'GND', dict(val='1k'))])
    r.ok('Nano: pull-up si pulseIn 750 us', s.split() == ['1', '750', '750', '750', '0'], str(s.split()))
    d, s = _placa('PROMINI', 'void setup(){} void loop(){}', {'RAW': 'BAT', 'VCC': 'V', 'GND': 'GND'}, .05, [('VDC', 'BAT', 'GND', dict(val='9'))])
    r.aprox('Pro Mini: VCC', d['n_v'][-1], 5, .03)


def t_esp(r):
    d, s = _placa('ESP32', 'volatile int n=0; void IRAM_ATTR f(){n++;} void setup(){Serial.begin(115200);pinMode(4,INPUT_PULLUP);attachInterrupt(digitalPinToInterrupt(4),f,FALLING);pinMode(5,OUTPUT);digitalWrite(5,HIGH);}'
                  ' void loop(){delay(20);Serial.println(n);Serial.println(analogRead(34));}', {'IO4': 'X', 'IO5': 'Y', 'GND': 'GND', 'IO34': 'Y'}, .1,
                  [('GEN', 'X', 'GND', dict(forma='dreptunghi', val='1.65', offset='1.65', frecventa='200'))])
    r.aprox('ESP32: iesire [V]', d['n_y'][-1], 3.3, .03)
    r.ok('ESP32: intreruperi la 200 Hz', [int(x) for x in s.split()[::2]][:4] == [4, 8, 12, 16], str(s.split()[::2]))
    d, s = _placa('D1MINI', 'void setup(){} void loop(){tone(D2,440);delay(1000);}', {'D2': 'S', 'GND': 'GND'}, .05, [('R', 'S', 'GND', dict(val='1k'))])
    r.aprox('D1 mini: tone [Hz]', 1 / np.diff(_fronturi(d, 'n_s', 1.6)).mean(), 440, .005)


# ------------------------------------------------------------------ cablaj
def _citeste_dxf(f):
    """contururile ARS dintr-un DXF, umplute par-impar cum le hasureaza EzCad"""
    import ezdxf
    import shapely
    from shapely.geometry import Polygon
    m, g = ezdxf.readfile(f).modelspace(), Polygon()
    L = [e for e in m if e.dxf.layer == 'ARS']
    for q in sorted((Polygon([(v.dxf.location.x, v.dxf.location.y) for v in e.vertices]) for e in L), key=lambda a: -a.area):
        g = g.symmetric_difference(q.buffer(0))
    return g, all(e.is_closed for e in L), [tuple(round(x, 3) for x in (e.dxf.center.x, e.dxf.center.y)) for e in m if e.dxf.layer == 'REPERE']


def _laser(r, p, cu, P):
    """citeste DXF-urile inapoi si reface cuprul ramas: trebuie sa fie circuitul, cu izolatia ceruta"""
    import tempfile

    import shapely
    from shapely.affinity import translate

    from cablaj import laser
    o, b = laser.optiuni(p), p.placa
    cx, cy = b['x0'] + b['w'] / 2, b['y0'] + b['h'] / 2
    pb = [x for t in (False, True) for a in laser.pregateste(p, {**o, 'tot': t}, cu) for x in a['probleme']]
    r.ok('laser: cuprul ramas = circuitul', not pb, str(pb[:3]))
    r.ok('laser: fascicul prea gros semnalat', any(a['probleme'] for a in laser.pregateste(p, {**o, 'fascicul': .5}, cu)))
    with tempfile.TemporaryDirectory() as D:
        F = laser.scrie(p, o, os.path.join(D, 'x'))
        r.ok('laser: fisiere', len(F) == 2 * p.reguli['straturi'] + 1 and all(os.path.getsize(f) > 500 for f in F), str([os.path.basename(f) for f in F]))
        rep = {}
        for f in F[:-1]:
            s, m = ('B' if '_JOS_' in f else 'F'), ('vopsea' if 'vopsea' in f else 'ablatie')
            g, inchis, rep[s] = _citeste_dxf(f)
            k = -1 if s == 'B' else 1                                 # inapoi in coordonatele placii, scris separat de program
            ars = translate(shapely.transform(g, lambda q: q * [k, -1]), cx, cy).buffer(o['fascicul'] / 2 + (o['subtaiere'] if m == 'vopsea' else 0))
            el = {}
            for n, q in laser.elemente(p, s, cu, P):
                el.setdefault(n, []).append(q)
            gol = shapely.union_all([shapely.Point(a['x'], a['y']).buffer(.41) for a in P if a['d']] + [shapely.Point(v['x'], v['y']).buffer(.41) for v in p.vias])
            ramas = p.poli_placa().difference(ars)
            tot = shapely.union_all([q for v in el.values() for q in v])
            lipsa = tot.buffer(-.03).difference(gol).difference(ramas).area
            canal = tot.buffer(p.reguli['izolatie'] - .03).difference(tot.buffer(.03)).intersection(p.poli_placa())
            r.ok(f'laser {s} {m}: DXF recitit', inchis and lipsa < .01 and canal.intersection(ramas.buffer(-.01)).area < .01,
                 f'trasee arse {lipsa:.3f} mm2, cupru ramas in canal {canal.intersection(ramas.buffer(-.01)).area:.3f} mm2, inchise {inchis}')
        if len(rep) == 2:
            r.ok('laser: reperele se suprapun la intoarcere', sorted((-x, y) for x, y in rep['F']) == sorted(rep['B']), str(rep))
        o['metode'] = ['ablatie']
        a = laser.proba(o, 'ablatie')
        r.ok('laser: placa de proba', not laser.verifica_ars(a['el'], a['placa'], a['desen'], a['comp']) and os.path.getsize(laser.scrie_proba(o, D)[0]) > 500)


def _cablaj(r, nume, plan=''):
    import shapely
    from shapely.affinity import translate

    import simulator_circuite
    from cablaj import cupru, exemple, export, model, rutare
    simulator_circuite.aplicatie()                # textele de pe placa sunt desenate de Qt
    p = exemple.EXEMPLE[nume]()
    p.reguli['plan'] = plan
    rutare.fa_tot(p, incercari=1)
    er = [v['text'] for v in cupru.verifica(p) if v['tip'] == 'eroare']
    r.ok(f'cablaj {nume}', not p.nerutate and not er, f'nerutate {len(p.nerutate)}, erori {er[:3]}')
    F, P = export.fisiere_gerber(p), p.paduri()
    cu, y0 = cupru.cupru(p, P), p.placa['y0'] + p.placa['h']
    for s, n in (('F', 'cupru_sus.gtl'), ('B', 'cupru_jos.gbl')):
        if n in F:
            g = translate(export.citeste_gerber(F[n]), 0, y0)
            q = shapely.union_all(list(cu[s].values()) + [a['poly'] for a in P if s in a['straturi'] and a['n']] + [model.forma(v['x'], v['y'], p.reguli['via_d'], p.reguli['via_d'], 'cerc') for v in p.vias])
            r.ok(f'Gerber {n} = placa', g.symmetric_difference(q).area < .01, f'diferenta {g.symmetric_difference(q).area:.4f} mm2')
    _laser(r, p, cu, P)
    r.ok('proiectul se reciteste la fel', model.Proiect.din_json(p.json()).json() == p.json())


def t_cablaj1(r):
    from cablaj import exemple
    _cablaj(r, list(exemple.EXEMPLE)[0])


def t_cablaj2(r):
    from cablaj import exemple
    _cablaj(r, list(exemple.EXEMPLE)[-1], 'GND')


def t_laser2(r):
    """placa pe doua fete, cu piese SMD sus: a doua fata trebuie sa se potriveasca dupa intoarcere"""
    import simulator_circuite
    from cablaj import cupru, exemple, rutare
    simulator_circuite.aplicatie()
    p = exemple.EXEMPLE[list(exemple.EXEMPLE)[-1]]()
    p.reguli['straturi'] = 2
    rutare.fa_tot(p, incercari=1)
    P = p.paduri()
    r.ok('laser: placa pe doua fete', not p.nerutate and {t['strat'] for t in p.trasee} == {'F', 'B'})
    _laser(r, p, cupru.cupru(p, P), P)


def t_capsule(r):
    from cablaj.capsule import CATALOG
    from schema import placi
    from schema.model import capsula_kicad
    for n, k, mm in (('ARDUINO-NANO', 'Module:Arduino_Nano', 30), ('D1-MINI', 'RF_Module:WEMOS_D1_mini_light', 16)):
        a, b = ({q['n']: (round(q['x'], 2), round(q['y'], 2)) for q in f['pads'] if q['n']} for f in (CATALOG[n], capsula_kicad(k)))
        r.ok(f'{n} = capsula KiCad', all(a[str(i)] == b[str(i)] for i in range(1, mm + 1)))
    for t, p in placi.PLACI.items():
        cap = CATALOG.get(p[4]) or capsula_kicad(p[4])
        pads = {q['n'] for q in cap['pads']}
        r.ok(f'{t}: fiecare pin are pad', all(str(n) in pads for n, _, _ in placi.pini(t) if str(n)[0] != 'P'), p[4])
    x = {q.get('e'): q['n'] for q in CATALOG['ARDUINO-PRO-MINI']['pads']}
    r.ok('Pro Mini: nume pini', (x['D1/TX'], x['D9'], x['D10'], x['VCC'], x['RAW']) == ('1', '12', '13', '21', '24'), str(x))


# ------------------------------------------------------------------ interfata
def t_interfata(r):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox

    import simulator_circuite as S
    from schema import exemple as X
    app = S.aplicatie()
    w = S._fereastra()()
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(1360, 820)
    arata, mes = QDialog.show, []

    def show(self):
        self.setAttribute(Qt.WA_DontShowOnScreen)
        arata(self)
    QDialog.show = show
    for c in _clase(QDialog):
        if 'show' not in c.__dict__:
            c.show = show
    QMessageBox.warning = staticmethod(lambda *a: mes.append(a[2]))
    QMessageBox.information = staticmethod(lambda *a: mes.append(a[2]))
    QMessageBox.question = staticmethod(lambda *a: QMessageBox.Discard)
    w.show()
    e, cb, D = w.sch, w.cab, tempfile.mkdtemp()

    def px(x, y):
        return e.pl.mapFromScene(x, y)

    def clic(x, y, b=Qt.LeftButton):
        QTest.mouseMove(e.pl.viewport(), px(x, y))
        QTest.mouseClick(e.pl.viewport(), b, Qt.NoModifier, px(x, y))
    # desenare cu mouse-ul: sursa 12 V + siguranta 1 A + rezistor 1 ohm
    e.pl.incadreaza(__import__('PySide6.QtCore', fromlist=['QRectF']).QRectF(-50, -40, 100, 80))
    for tip, x, y in (('VDC', -20.32, 0), ('SIGURANTA', 0, -20.32), ('R', 20.32, 0), ('GND', 0, 20.32)):
        e._piesa_noua(dict(tip=tip))
        clic(x, y)
        clic(x, y + 25, Qt.RightButton)
    s = e.s
    r.ok('mouse: 4 piese puse', len(s.piese) == 4, str(list(s.piese)))
    v, f, q, g = s.piese.values()
    v['p']['val'], q['p']['val'], q['p']['putere'] = '12', '1', '500'
    pin = lambda c, k: s.pini(c)[k][1]
    for a, b in ((pin(v, 0), pin(f, 0)), (pin(f, 1), pin(q, 0)), (pin(q, 1), pin(g, 0)), (pin(v, 1), pin(g, 0))):
        clic(*a)
        clic(*b)
    e.pl.renunta()
    n, _, _ = s.noduri()
    r.ok('mouse: firele leaga pinii', len(set(n.values())) == 3 and len(n) == 7, f'{len(s.fire)} fire, {len(set(n.values()))} noduri')
    e.ist.muta(-1)
    a = len(e.s.fire)
    e.ist.muta(1)
    r.ok('anuleaza / refa', (a, len(e.s.fire)) == (3, 4))
    s = e.s
    e.porneste()
    t0 = time.time()
    while time.time() - t0 < 10 and not e.arse:
        QTest.qWait(100)
    QTest.qWait(400)
    y = e.i(f['ref'])
    r.ok('siguranta se arde si intrerupe', e.arse and y is not None and abs(y[-1]) < 1e-3, f'{mes}')
    e.opreste()
    w.fis = os.path.join(D, 'a.circuit')
    r.ok('salvare', w.salveaza())
    j = e.s.json()
    w.nou()
    w.deschide(os.path.join(D, 'a.circuit'))
    r.ok('deschidere', e.s.json() == j and not mes, str(mes))
    # analizele
    G = []
    e._grafic = lambda *a: G.append(a)
    w.exemplu(X.filtru, 0)
    e._cere = lambda *a: [10, 1e5]
    e.an_ac()
    e._cere = lambda *a: [.003, 1e-5]
    e.an_tran()
    e._cere = lambda *a: ['P1', 5, 12]
    e.an_dc()
    e.an_op()
    x, sm = G[2][1:3] if len(G) > 2 else ([0], [])
    r.ok('baleiaj 5-12 V', abs(x[0] - 5) < .01 and abs(x[-1] - 12) < .01, f'{x[0]:.2f} ... {x[-1]:.2f}, {len(sm)} semnale')
    r.ok('Bode, in timp, baleiaj, punct static', len(G) == 3 and all(len(a[1]) > 10 and a[2] for a in G) and len(e.ferestre) == 1 and not mes, str(mes))
    # placa cu program, in interfata
    w.exemplu(X.nano, 0)
    c = e.arata_cod('A1')
    r.ok('program: verificare', c.verifica())
    e.porneste()
    QTest.qWait(2500)
    e.comuta(e.s.piese['S1'], True)
    QTest.qWait(2500)
    st = e.stare
    r.ok('Nano: butonul aprinde ledul', st.get('D1', {}).get('lum', 0) > .3 and 'potentiometru 30' in c.mon.toPlainText(), f'{st.get("D1")} timp simulat {e.t[-1]:.2f} s; {c.mon.toPlainText().split()[-2:]}')
    c.cod.setPlainText('void setup(){Serial.begin(9600);}\nvoid loop(){ if(Serial.available()) Serial.print((char)(Serial.read()+1)); }')
    c.incarca()
    c.trim.setText('HAL')
    c.trimite()
    QTest.qWait(1500)
    r.ok('monitor serial, dus-intors', c.mon.toPlainText().startswith('IBM'), repr(c.mon.toPlainText()))
    e.opreste()
    # cablaj
    mes.clear()
    w.exemplu(X.esp32, 0)
    e.spre_cablaj.emit()
    k = len(cb.pr.piese)
    cb.fa_tot()
    t0 = time.time()
    while cb.lucru and time.time() - t0 < 60:
        QTest.qWait(50)
    r.ok('schema -> cablaj automat', k == 8 and cb.pr.trasee and not cb.pr.nerutate, cb.info.text())
    for ext, fn in (('pdf', cb.ex_pdf), ('zip', cb.ex_gerber), ('dxf', cb.ex_dxf), ('csv', cb.ex_csv)):
        z = os.path.join(D, 'x.' + ext)
        QFileDialog.getSaveFileName = staticmethod(lambda *a, z=z: (z, ''))
        fn()
        r.ok('export ' + ext, os.path.exists(z) and os.path.getsize(z) > 200)
    from ui.laser_ui import ExportLaser
    z = os.path.join(D, 'las.dxf')
    QFileDialog.getSaveFileName = staticmethod(lambda *a: (z, ''))
    QFileDialog.getExistingDirectory = staticmethod(lambda *a: D)
    ExportLaser.exec = lambda s: None
    cb.ex_laser()
    f = cb.laser
    f.show()
    f.met['ablatie'].setChecked(False)
    f.canal['vopsea'].setValue(1.0)
    f.exporta()
    n1 = len(f.scrise)
    f.met['ablatie'].setChecked(True)
    f.tot.setChecked(True)
    f.exporta()
    n2, k = len(f.scrise), cb.pr.reguli['straturi']
    f.proba()
    r.ok('fereastra laser', (n1, n2, len(f.scrise)) == (k + 1, 2 * k + 1, 2) and all(os.path.exists(q) for q in f.scrise), f'{n1} {n2} {f.scrise}')
    f.close()
    w.exemplu(X.nano, 0)                          # placa generica: capsule + legaturi scrise
    w.nou()
    from cablaj.capsule import CATALOG, generic
    from cablaj.exemple import EXEMPLE as XC
    for n in ('ARDUINO-PRO-MINI', next(a for a in CATALOG if a.startswith('R-')), next(a for a in CATALOG if a.startswith('LED'))):
        cb.adauga(CATALOG[n])
    cb.adauga(generic('PROPRIE', 3, 5.08, 1, 10, 2.4, 1.2, 20, 10, 'J'))
    a = list(cb.pr.piese)
    cb.txt.setPlainText(f'LED: {a[0]}.D9 {a[1]}.1\nX: {a[1]}.2 {a[2]}.2\nGND: {a[0]}.GND {a[2]}.1 {a[3]}.1\nVCC: {a[0]}.VCC {a[3]}.2')
    cb.aplica_text()
    r.ok('legaturi scrise cu numele pinilor', sorted(cb.pr.nets) == ['GND', 'LED', 'VCC', 'X'] and (a[0], '12') in map(tuple, cb.pr.nets['LED']), f'{cb.pr.nets} {mes}')
    cb.fa_tot()
    t0 = time.time()
    while cb.lucru and time.time() - t0 < 60:
        QTest.qWait(50)
    r.ok('cablaj generic automat', cb.pr.trasee and not cb.pr.nerutate, cb.info.text())
    import zipfile

    from schema import biblioteci as B
    z = zipfile.ZipFile(B.Z_CAPS)
    n = next(x for x in z.namelist() if x.endswith('DIP-8_W7.62mm.kicad_mod'))
    f = os.path.join(D, 'c.kicad_mod')
    open(f, 'wb').write(z.read(n))
    QFileDialog.getOpenFileName = staticmethod(lambda *a: (f, ''))
    mes.clear()
    k = len(cb.pr.piese)
    cb.importa()
    r.ok('import capsula KiCad', len(cb.pr.piese) == k + 1 and not mes, str(mes))
    if os.environ.get('POZE'):
        w.tab.setCurrentIndex(1)
        QTest.qWait(100)
        w.grab().save(os.path.join(os.environ['POZE'], 'generic.png'))
    w.murdar = False
    w.close()
    app.processEvents()


def _clase(c):
    out = []
    for q in c.__subclasses__():
        if q.__module__.startswith('ui.'):
            out.append(q)
        out += _clase(q)
    return out


TESTE = [t_interfata, t_cablaj2, t_cablaj1, t_laser2, t_circuite, t_nano, t_nano2, t_esp, t_limbaj, t_capsule]


def _unul(k, con):
    r, t = R(), time.time()
    try:
        TESTE[k](r)
    except Exception as e:
        import traceback
        r.append((False, f'oprit: {type(e).__name__}: {e} | ' + ' | '.join(a.strip() for a in traceback.format_exc().strip().split('\n')[-6:-1])))
    con.send((list(r), time.time() - t))


def _proces(k):
    """un grup in procesul lui: o cadere se raporteaza, nu opreste restul"""
    c = mp.get_context('spawn')
    a, b = c.Pipe(False)
    p = c.Process(target=_unul, args=(k, b))
    p.start()
    b.close()
    try:
        r = a.recv() if a.poll(150) else ([(False, 'a depasit 150 s')], 150)
    except EOFError:
        p.join(5)
        r = ([(False, f'procesul a cazut (cod {p.exitcode})')], 0)
    p.join(5)
    if p.is_alive():
        p.kill()
    return k, *r


def autotest(raport=None, numai=None):
    t0, tot, rau = time.time(), 0, 0
    L = []
    with cf.ThreadPoolExecutor(4) as ex:
        for k, r, t in ex.map(_proces, [k for k, f in enumerate(TESTE) if not numai or re.search(numai, f.__name__)]):
            L.append(f'\n== {TESTE[k].__name__[2:]} ({t:.0f} s)')
            for ok, txt in r:
                tot, rau = tot + 1, rau + (not ok)
                L.append(('  bine  ' if ok else '  RAU   ') + txt)
    L.append(f'\n{tot - rau} din {tot} verificari trecute, in {time.time() - t0:.0f} s')
    t = '\n'.join(L)
    if raport:
        with open(raport, 'w', encoding='utf-8') as g:
            g.write(t)
    print(t.encode('ascii', 'replace').decode())
    return 1 if rau else 0
