"""Biblioteca de capsule standard (generate parametric) + import .kicad_mod.

Coordonate in mm, vedere de sus, y in jos. Originea: pad 1 la piesele cu
terminale, centrul la SMD. O capsula este un dict simplu (se salveaza in proiect):
  nume, grup, descr, prefix, margine(bool: sta la marginea placii),
  pads: [{n, x, y, f: 'cerc'|'oval'|'drept', w, h, d}]   d = gaura (0 = SMD)
  desen: [['L',x1,y1,x2,y2] | ['C',x,y,r] | ['R',x0,y0,x1,y1]]
  contur: [x0,y0,x1,y1]    (spatiul ocupat)
"""
import math
import re


def _pad(n, x, y, f, w, h, d=0.0):
    return dict(n=str(n), x=round(x, 4), y=round(y, 4), f=f, w=w, h=h, d=d)


def _fa(nume, grup, descr, prefix, pads, desen, margine=False, extra=0.25):
    xs, ys = [], []
    for p in pads:
        xs += [p['x'] - p['w'] / 2, p['x'] + p['w'] / 2]
        ys += [p['y'] - p['h'] / 2, p['y'] + p['h'] / 2]
    for e in desen:
        if e[0] == 'C':
            xs += [e[1] - e[3], e[1] + e[3]]
            ys += [e[2] - e[3], e[2] + e[3]]
        else:
            xs += [e[1], e[3]]
            ys += [e[2], e[4]]
    c = [min(xs) - extra, min(ys) - extra, max(xs) + extra, max(ys) + extra]
    return dict(nume=nume, grup=grup, descr=descr, prefix=prefix, margine=margine,
                pads=pads, desen=desen, contur=[round(v, 3) for v in c])


def axial(nume, grup, descr, prefix, pas, lung, gros, pad, gaura, banda=False):
    a, b = (pas - lung) / 2, (pas + lung) / 2
    des = [['R', a, -gros / 2, b, gros / 2]]
    if a - pad / 2 > 0.3:
        des += [['L', pad / 2 + 0.2, 0, a, 0], ['L', b, 0, pas - pad / 2 - 0.2, 0]]
    if banda:
        des.append(['L', a + lung * 0.15, -gros / 2, a + lung * 0.15, gros / 2])
    return _fa(nume, grup, descr, prefix,
               [_pad(1, 0, 0, 'drept' if banda else 'cerc', pad, pad, gaura),
                _pad(2, pas, 0, 'cerc', pad, pad, gaura)], des)


def radial(nume, grup, descr, prefix, pas, diam, pad, gaura, polar=True):
    des = [['C', pas / 2, 0, diam / 2]]
    if polar:
        x = pas / 2 - diam / 2 - 0.9
        des += [['L', x - 0.5, -1.6, x + 0.5, -1.6], ['L', x, -2.1, x, -1.1]]
    return _fa(nume, grup, descr, prefix,
               [_pad(1, 0, 0, 'drept' if polar else 'cerc', pad, pad, gaura),
                _pad(2, pas, 0, 'cerc', pad, pad, gaura)], des)


def cutie2(nume, grup, descr, prefix, pas, lung, gros, pad, gaura):
    return _fa(nume, grup, descr, prefix,
               [_pad(1, 0, 0, 'cerc', pad, pad, gaura), _pad(2, pas, 0, 'cerc', pad, pad, gaura)],
               [['R', (pas - lung) / 2, -gros / 2, (pas + lung) / 2, gros / 2]])


def rand(nume, grup, descr, prefix, n, pas, padw, padh, gaura, corp, margine=False, extra=0.25):
    """corp = (stanga, sus, dreapta, jos) fata de primul / ultimul pad."""
    f = 'cerc' if padw == padh else 'oval'
    pads = [_pad(i + 1, i * pas, 0, 'drept' if i == 0 else f, padw, padh, gaura) for i in range(n)]
    return _fa(nume, grup, descr, prefix, pads,
               [['R', -corp[0], -corp[1], (n - 1) * pas + corp[2], corp[3]]], margine, extra)


def dip(n, latime=7.62, pas=2.54, nume=None, padw=2.3, padh=1.5, gaura=0.8, grup='Integrate DIP', descr=None):
    m = n // 2
    pads = [_pad(i + 1, 0, i * pas, 'drept' if i == 0 else 'oval', padw, padh, gaura) for i in range(m)]
    pads += [_pad(m + i + 1, latime, (m - 1 - i) * pas, 'oval', padw, padh, gaura) for i in range(m)]
    a, b, s, j = padw / 2 + 0.2, latime - padw / 2 - 0.2, -pas / 2, (m - 1) * pas + pas / 2
    return _fa(nume or f'DIP-{n}', grup, descr or f'DIP {n} pini, randuri la {latime:g} mm', 'U', pads,
               [['R', a, s, b, j], ['C', a + 0.9, s + 0.9, 0.35]])


def header2(n):
    pads = []
    for i in range(n):
        for k in range(2):
            q = 2 * i + k + 1
            pads.append(_pad(q, k * 2.54, i * 2.54, 'drept' if q == 1 else 'cerc', 1.6, 1.6, 1.0))
    return _fa(f'PINI-2x{n}', 'Conectori', f'Bareta pini 2x{n}, pas 2,54', 'J', pads,
               [['R', -1.27, -1.27, 3.81, (n - 1) * 2.54 + 1.27]], True)


def cip(nume, descr, prefix, x, w, h, L, l, polar=False, grup='SMD pasive / diode'):
    des = [['L', -x + w / 2 + 0.15, -l / 2, x - w / 2 - 0.15, -l / 2],
           ['L', -x + w / 2 + 0.15, l / 2, x - w / 2 - 0.15, l / 2]]
    if polar:
        des.append(['L', -x - w / 2 - 0.25, -h / 2, -x - w / 2 - 0.25, h / 2])
    return _fa(nume, grup, descr, prefix, [_pad(1, -x, 0, 'drept', w, h), _pad(2, x, 0, 'drept', w, h)], des)


def soic(n, x, w, corp, nume, pas=1.27, h=0.6):
    m = n // 2
    s = -(m - 1) * pas / 2
    pads = [_pad(i + 1, -x, s + i * pas, 'drept', w, h) for i in range(m)]
    pads += [_pad(m + i + 1, x, -s - i * pas, 'drept', w, h) for i in range(m)]
    b = x - w / 2 - 0.2
    b = min(b, corp / 2)
    return _fa(nume, 'SMD integrate', f'{nume}, pas {pas:g} mm', 'U', pads,
               [['R', -b, s - 0.6, b, -s + 0.6], ['C', -b + 0.6, s, 0.25]])


def tqfp(n, r, corp):
    m = n // 4
    s = -(m - 1) * 0.8 / 2
    pads = []
    for i in range(m):
        pads.append(_pad(i + 1, -r, s + i * 0.8, 'drept', 1.5, 0.5))
    for i in range(m):
        pads.append(_pad(m + i + 1, s + i * 0.8, r, 'drept', 0.5, 1.5))
    for i in range(m):
        pads.append(_pad(2 * m + i + 1, r, -s - i * 0.8, 'drept', 1.5, 0.5))
    for i in range(m):
        pads.append(_pad(3 * m + i + 1, -s - i * 0.8, -r, 'drept', 0.5, 1.5))
    b = corp / 2 - 0.5
    return _fa(f'TQFP-{n}', 'SMD integrate', f'TQFP {n} pini, pas 0,8 mm', 'U', pads,
               [['R', -b, -b, b, b], ['C', -b + 0.8, -b + 0.8, 0.3]])


def generic(nume, pini, pas, randuri=1, dist=7.62, pad=1.8, gaura=0.9, corp_x=0.0, corp_y=0.0, prefix='X'):
    """Capsula proprie: unul sau doua randuri de pini."""
    if randuri == 1:
        L = (pini - 1) * pas
        bx, by = max(corp_x, L + pad), max(corp_y, pad)
        return rand(nume, 'Proprii', f'Proprie: {pini} pini, pas {pas:g}', prefix, pini, pas, pad, pad, gaura,
                    ((bx - L) / 2, by / 2, (bx - L) / 2, by / 2))
    f = dip(pini, dist, pas, nume, pad, pad, gaura, 'Proprii', f'Proprie: 2 randuri, {pini} pini, pas {pas:g}')
    H = (pini // 2 - 1) * pas
    bx, by = max(corp_x, 1.0), max(corp_y, H + pad)
    f = _fa(nume, 'Proprii', f['descr'], prefix, f['pads'],
            [['R', (dist - bx) / 2, (H - by) / 2, (dist + bx) / 2, (H + by) / 2]])
    return f


def _catalog():
    c = []
    R, C, D = 'Rezistoare', 'Condensatoare', 'Diode / LED'
    c += [axial('R-1/4W-P7.62', R, 'Rezistor 1/4 W, pas 7,62', 'R', 7.62, 6.3, 2.5, 1.7, 0.8),
          axial('R-1/4W-P10.16', R, 'Rezistor 1/4 W, pas 10,16', 'R', 10.16, 6.3, 2.5, 1.7, 0.8),
          axial('R-1/2W-P12.70', R, 'Rezistor 1/2 W, pas 12,7', 'R', 12.7, 9.0, 3.2, 1.9, 0.9),
          axial('R-1W-P15.24', R, 'Rezistor 1 W, pas 15,24', 'R', 15.24, 11.0, 4.5, 2.2, 1.0),
          axial('R-2W-P20.32', R, 'Rezistor 2 W, pas 20,32', 'R', 20.32, 15.0, 5.0, 2.4, 1.1),
          axial('R-5W-P25.40', R, 'Rezistor ceramic 5 W, pas 25,4', 'R', 25.4, 20.0, 6.4, 2.6, 1.2),
          rand('TRIMER-3296W', R, 'Trimer multitura 3296W', 'RV', 3, 2.54, 1.6, 1.6, 0.8, (2.23, 2.4, 2.23, 2.4)),
          rand('POT-16mm', R, 'Potentiometru 16 mm, 3 pini pas 5', 'RV', 3, 5.0, 2.4, 2.4, 1.3, (3.5, 2.0, 3.5, 12.0), True),
          cutie2('VDR-D10', R, 'Varistor / NTC D10, pas 7,5', 'RV', 7.5, 11.0, 4.5, 2.0, 1.0)]
    for d, p, g in ((5, 2.0, .7), (6.3, 2.5, .7), (8, 3.5, .8), (10, 5.0, .8), (12.5, 5.0, .8), (16, 7.5, 1.0), (18, 7.5, 1.0), (22, 10.0, 1.8), (30, 10.0, 1.8)):
        pad = min(p - 0.45, 1.6 if d < 8 else 2.0 if d < 16 else 2.4 if d < 20 else 3.6)
        c.append(radial(f'ELCO-D{d:g}', C, f'Electrolitic D{d:g}, pas {p:g} (1 = plus)', 'C', p, d, round(pad, 2), g))
    c += [cutie2('C-CERAMIC-P2.5', C, 'Ceramic disc, pas 2,5', 'C', 2.5, 5.0, 2.5, 1.5, 0.7),
          cutie2('C-CERAMIC-P5', C, 'Ceramic, pas 5', 'C', 5.0, 6.0, 2.5, 1.7, 0.8),
          cutie2('C-FILM-P5', C, 'Film, pas 5', 'C', 5.0, 7.2, 3.5, 1.7, 0.8),
          cutie2('C-FILM-P7.5', C, 'Film, pas 7,5', 'C', 7.5, 10.0, 4.0, 1.8, 0.9),
          cutie2('C-FILM-P10', C, 'Film, pas 10', 'C', 10.0, 13.0, 5.0, 2.0, 0.9),
          cutie2('C-FILM-P15', C, 'Film, pas 15', 'C', 15.0, 18.0, 7.0, 2.2, 1.0),
          cutie2('C-FILM-P22.5', C, 'Film, pas 22,5', 'C', 22.5, 26.5, 8.5, 2.4, 1.0)]
    c += [axial('DO-35', D, 'Dioda DO-35 (1N4148), pas 7,62; 1 = catod', 'D', 7.62, 4.0, 2.0, 1.7, 0.8, True),
          axial('DO-41', D, 'Dioda DO-41 (1N400x), pas 10,16; 1 = catod', 'D', 10.16, 5.2, 2.7, 2.1, 1.0, True),
          axial('DO-201', D, 'Dioda DO-201 (1N540x), pas 15,24; 1 = catod', 'D', 15.24, 9.5, 5.3, 2.8, 1.5, True),
          _fa('LED-3mm', D, 'LED 3 mm; 1 = catod', 'D', [_pad(1, 0, 0, 'drept', 1.7, 1.7, .9), _pad(2, 2.54, 0, 'cerc', 1.7, 1.7, .9)],
              [['C', 1.27, 0, 1.9]]),
          _fa('LED-5mm', D, 'LED 5 mm; 1 = catod', 'D', [_pad(1, 0, 0, 'drept', 1.7, 1.7, .9), _pad(2, 2.54, 0, 'cerc', 1.7, 1.7, .9)],
              [['C', 1.27, 0, 2.9], ['L', -1.4, -1.1, -1.4, 1.1]]),
          _fa('PUNTE-WOM', D, 'Punte rotunda D9 (W04-W10): 1 = +, 2 = ~, 3 = -, 4 = ~', 'D',
              [_pad(1, 0, 0, 'drept', 2, 2, 1), _pad(2, 5.08, 0, 'cerc', 2, 2, 1), _pad(3, 5.08, 5.08, 'cerc', 2, 2, 1), _pad(4, 0, 5.08, 'cerc', 2, 2, 1)],
              [['C', 2.54, 2.54, 4.8]]),
          rand('PUNTE-GBU', D, 'Punte GBU: 1 = +, 2 = ~, 3 = ~, 4 = -', 'D', 4, 5.08, 2.8, 2.8, 1.6, (3.3, 2.0, 3.3, 2.0))]
    T = 'Tranzistoare / stabilizatoare'
    c += [_fa('TO-92', T, 'TO-92, pini in linie pas 2,54', 'Q',
              [_pad(1, 0, 0, 'drept', 1.5, 1.8, .8), _pad(2, 2.54, 0, 'oval', 1.5, 1.8, .8), _pad(3, 5.08, 0, 'oval', 1.5, 1.8, .8)],
              [['L', .7, 1.75, 4.38, 1.75], ['C', 2.54, 0, 2.5]]),
          rand('TO-126', T, 'TO-126 (BD139), pas 2,28', 'Q', 3, 2.28, 1.6, 2.0, 1.0, (1.75, 1.6, 1.75, 1.2)),
          rand('TO-220-3', T, 'TO-220 vertical, 3 pini', 'Q', 3, 2.54, 1.8, 2.4, 1.1, (2.46, 3.15, 2.46, 1.25)),
          rand('TO-220-2', T, 'TO-220 vertical, 2 pini (diode)', 'D', 2, 5.08, 2.2, 2.4, 1.2, (2.46, 3.15, 2.46, 1.25)),
          rand('TO-247-3', T, 'TO-247 vertical, 3 pini', 'Q', 3, 5.45, 3.0, 4.0, 1.7, (2.5, 3.0, 2.5, 2.0)),
          rand('TO-3P-3', T, 'TO-3P vertical, 3 pini', 'Q', 3, 5.45, 3.0, 4.0, 1.7, (2.4, 3.0, 2.4, 2.0))]
    for n in (4, 6, 8, 14, 16, 18, 20):
        c.append(dip(n))
    c.append(dip(24, nume='DIP-24-ingust'))
    c.append(dip(28, nume='DIP-28-ingust', descr='DIP 28 ingust 7,62 mm (ATmega328P)'))
    for n in (24, 28, 40):
        c.append(dip(n, 15.24, nume=f'DIP-{n}-lat'))
    J = 'Conectori'
    for n in range(2, 9):
        c.append(rand(f'CLEMA-{n}-P5.08', J, f'Clema cu surub {n} poli, pas 5,08', 'J', n, 5.08, 2.6, 2.6, 1.3, (2.54, 5.0, 2.54, 5.2), True))
    for n in (2, 3, 4):
        c.append(rand(f'CLEMA-{n}-P7.62', J, f'Clema cu surub {n} poli, pas 7,62 (retea)', 'J', n, 7.62, 3.0, 3.0, 1.4, (3.81, 5.5, 3.81, 5.5), True))
        c.append(rand(f'CLEMA-{n}-P3.50', J, f'Clema cu surub {n} poli, pas 3,5', 'J', n, 3.5, 2.0, 2.0, 1.1, (1.9, 3.5, 1.9, 3.5), True))
    for n in (1, 2, 3, 4, 5, 6, 7, 8, 10, 12, 14, 16, 20):
        c.append(rand(f'PINI-1x{n}', J, f'Bareta pini 1x{n}, pas 2,54', 'J', n, 2.54, 1.7, 1.7, 1.0, (1.27, 1.27, 1.27, 1.27), n > 1))
    for n in (2, 3, 4, 5, 6, 8, 10, 13, 17, 20):
        c.append(header2(n))
    for n in (2, 3, 4, 5, 6):
        c.append(rand(f'JST-XH-{n}', J, f'JST XH {n} pini, pas 2,5', 'J', n, 2.5, 1.6, 1.9, 0.95, (2.45, 2.35, 2.45, 3.4), True))
    E = 'Electromecanice / diverse'
    c += [_fa('RELEU-SRD', E, 'Releu tip SRD / T73: 1 = comun, 2 si 5 = bobina, 3 si 4 = contacte (verifica foaia de catalog)', 'K',
              [_pad(1, 0, 0, 'drept', 3, 3, 1.3), _pad(2, 1.95, 5.95, 'cerc', 2.6, 2.6, 1.1), _pad(3, 14.15, 6.05, 'cerc', 3, 3, 1.3),
               _pad(4, 14.2, -6.0, 'cerc', 3, 3, 1.3), _pad(5, 1.95, -6.05, 'cerc', 2.6, 2.6, 1.1)], [['R', -1.4, -7.75, 17.6, 7.75]]),
          _fa('BUTON-6x6', E, 'Buton 6x6; pinii cu acelasi numar sunt uniti in buton', 'S',
              [_pad(1, 0, 0, 'cerc', 2, 2, 1.1), _pad(1, 6.5, 0, 'cerc', 2, 2, 1.1), _pad(2, 0, 4.5, 'cerc', 2, 2, 1.1), _pad(2, 6.5, 4.5, 'cerc', 2, 2, 1.1)],
              [['R', .25, -.75, 6.25, 5.25], ['C', 3.25, 2.25, 1.75]]),
          cutie2('CUART-HC49', E, 'Cuart HC-49, pas 4,88', 'Y', 4.88, 11.0, 4.6, 1.6, 0.8),
          cutie2('SIGURANTA-5x20', E, 'Suport siguranta 5x20, pas 22,5', 'F', 22.5, 26.0, 9.0, 3.0, 1.3),
          radial('BOBINA-D10', E, 'Bobina radiala D10, pas 5', 'L', 5.0, 10.0, 2.0, 1.0, False),
          cutie2('BOBINA-TOROID-P10', E, 'Bobina toroidala verticala, pas 10', 'L', 10.0, 18.0, 9.0, 2.6, 1.3),
          radial('BUZZER-D12', E, 'Buzzer D12, pas 7,6 (1 = plus)', 'BZ', 7.6, 12.0, 2.0, 1.0)]
    for m, g in (('M2.5', 2.7), ('M3', 3.2), ('M4', 4.3)):
        r = g / 2 * 1.9
        c.append(_fa(f'GAURA-{m}', E, f'Gaura de prindere {m} (fara cupru)', 'H', [_pad('', 0, 0, 'cerc', g, g, g)], [['C', 0, 0, r]]))
    for n, x, w, h, L, l in (('0603', .8, .85, .95, 1.6, .8), ('0805', .95, 1.0, 1.45, 2, 1.25), ('1206', 1.4625, 1.125, 1.75, 3.2, 1.6),
                             ('1210', 1.4625, 1.125, 2.65, 3.2, 2.5), ('2010', 2.3125, 1.225, 2.65, 5, 2.5), ('2512', 2.9625, 1.225, 3.35, 6.3, 3.2)):
        c.append(cip(f'SMD-{n}', f'Rezistor / condensator {n}', 'R', x, w, h, L, l))
    c += [cip('SMA', 'Dioda SMA; 1 = catod', 'D', 2.0, 2.5, 1.8, 4.3, 2.6, True), cip('SMB', 'Dioda SMB; 1 = catod', 'D', 2.15, 2.5, 2.3, 4.6, 3.6, True),
          cip('SMC', 'Dioda SMC; 1 = catod', 'D', 3.4, 2.5, 3.3, 6.9, 5.9, True), cip('SOD-123', 'Dioda SOD-123; 1 = catod', 'D', 1.65, .9, 1.2, 2.7, 1.6, True),
          cip('MINIMELF', 'Dioda MiniMELF; 1 = catod', 'D', 1.75, 1.3, 1.7, 3.5, 1.6, True)]
    S = 'SMD tranzistoare'
    c += [_fa('SOT-23', S, 'SOT-23', 'Q', [_pad(1, -.95, -.95, 'drept', 1.4, .6), _pad(2, -.95, .95, 'drept', 1.4, .6), _pad(3, .95, 0, 'drept', 1.4, .6)],
              [['L', -.2, -1.5, .65, -1.5], ['L', -.2, 1.5, .65, 1.5]]),
          _fa('SOT-223', S, 'SOT-223; tab = 2', 'U', [_pad(1, -3.15, -2.3, 'drept', 2, 1.5), _pad(2, -3.15, 0, 'drept', 2, 1.5), _pad(3, -3.15, 2.3, 'drept', 2, 1.5),
              _pad(2, 3.15, 0, 'drept', 2, 3.8)], [['R', -1.85, -3.35, 1.85, 3.35]]),
          _fa('DPAK', S, 'DPAK / TO-252; tab = 2', 'Q', [_pad(1, -5.04, -2.28, 'drept', 2.2, 1.2), _pad(3, -5.04, 2.28, 'drept', 2.2, 1.2),
              _pad(2, 1.26, 0, 'drept', 6.4, 5.8)], [['L', -3.8, -3.4, 4.6, -3.4], ['L', -3.8, 3.4, 4.6, 3.4]]),
          _fa('D2PAK', S, 'D2PAK / TO-263; tab = 2', 'Q', [_pad(1, -5.775, -2.54, 'drept', 4.6, 1.1), _pad(3, -5.775, 2.54, 'drept', 4.6, 1.1),
              _pad(2, 3.375, 0, 'drept', 9.4, 10.8)], [['L', -8, -5.7, 8, -5.7], ['L', -8, 5.7, 8, 5.7]])]
    for n in (8, 14, 16):
        c.append(soic(n, 2.475, 1.95, 3.9, f'SOIC-{n}'))
    for n in (16, 18, 20, 24, 28):
        c.append(soic(n, 4.65, 2.05, 7.5, f'SOIC-{n}-lat'))
    c += [tqfp(32, 4.1625, 7), tqfp(44, 5.6625, 10)]
    return {f['nume']: f for f in c}


CATALOG = _catalog()


# ---------------------------------------------------------------- KiCad
_TOK = re.compile(r'"((?:[^"\\]|\\.)*)"|([()])|([^\s()"]+)')


def _sexpr(txt):
    st = [[]]
    for m in _TOK.finditer(txt):
        if m.group(2) == '(':
            st.append([])
        elif m.group(2) == ')':
            if len(st) < 2:
                raise ValueError('paranteze gresite')
            v = st.pop()
            st[-1].append(v)
        else:
            st[-1].append(m.group(1) if m.group(1) is not None else m.group(3))
    if len(st) != 1 or not st[0]:
        raise ValueError('fisier incomplet')
    return st[0][0]


def din_kicad(txt):
    """Citeste un .kicad_mod -> capsula."""
    r = _sexpr(txt)
    if r[0] not in ('footprint', 'module'):
        raise ValueError('nu este o capsula KiCad (.kicad_mod)')
    nume = r[1].split(':')[-1]

    def get(e, k):
        return next((x for x in e if isinstance(x, list) and x and x[0] == k), None)

    def nr(e, k):
        v = get(e, k)
        return [float(a) for a in v[1:3]]
    pads, des, crt, descr = [], [], [], ''
    for e in r[2:]:
        if not isinstance(e, list) or not e:
            continue
        if e[0] == 'descr':
            descr = e[1]
        elif e[0] == 'pad':
            at = [float(a) for a in get(e, 'at')[1:] if a != 'unlocked']
            w, h = nr(e, 'size')
            rot = (at[2] if len(at) > 2 else 0) % 180
            if abs(rot - 90) < 1:
                w, h = h, w
            elif rot > 1 and abs(rot - 180) > 1:   # unghi oarecare: cuprins intr-un cerc
                w = h = max(w, h)
            dr = get(e, 'drill')
            d = 0.0
            if dr:
                v = [float(a) for a in dr[1:] if isinstance(a, str) and re.fullmatch(r'[\d.]+', a)]
                d = min(v) if v else 0.0
            straturi = get(e, 'layers') or []
            if not d and not any('Cu' in s for s in straturi[1:]):
                continue
            n = '' if e[2] == 'np_thru_hole' else e[1]
            f = {'circle': 'cerc', 'oval': 'oval'}.get(e[3], 'drept')
            pads.append(_pad(n, at[0], at[1], f, w, h, d))
        elif e[0] in ('fp_line', 'fp_rect', 'fp_circle'):
            strat = get(e, 'layer')[1]
            a = nr(e, 'center' if e[0] == 'fp_circle' else 'start')
            b = nr(e, 'end')
            if 'CrtYd' in strat:
                if e[0] == 'fp_circle':
                    q = math.dist(a, b)
                    crt += [(a[0] - q, a[1] - q), (a[0] + q, a[1] + q)]
                else:
                    crt += [a, b]
            elif 'SilkS' in strat:
                if e[0] == 'fp_circle':
                    des.append(['C', *a, round(math.dist(a, b), 4)])
                else:
                    des.append(['L' if e[0] == 'fp_line' else 'R', *a, *b])
    if not pads:
        raise ValueError('capsula nu are paduri')
    pr = {'R_': 'R', 'C_': 'C', 'CP_': 'C', 'D_': 'D', 'LED_': 'D', 'TO-': 'Q', 'SOT-': 'Q', 'L_': 'L'}
    prefix = next((v for k, v in pr.items() if nume.startswith(k)), 'U')
    f = _fa(nume, 'Importate KiCad', descr or nume, prefix, pads, des)
    if crt:
        xs, ys = [p[0] for p in crt], [p[1] for p in crt]
        c = f['contur']
        f['contur'] = [min(xs + [c[0] + .25]), min(ys + [c[1] + .25]), max(xs + [c[2] - .25]), max(ys + [c[3] - .25])]
    return f
