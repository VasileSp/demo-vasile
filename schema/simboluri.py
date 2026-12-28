"""Simboluri pentru schema: din KiCad (toate unitatile intr-un singur simbol) si desenate aici.

Un simbol: dict(gr=[...], pini=[dict(n, nume, x, y, dx, dy, tip, u)], cutie=[x0,y0,x1,y1]); mm, y in jos.
gr: ('L', [(x,y)..], gros, plin) | ('C', x, y, r, gros, plin) | ('A', x0,y0, xm,ym, x1,y1, gros) | ('T', x, y, text, marime)
(x, y) = capatul de legatura al pinului; (dx, dy) = capatul dinspre corp.
"""
import functools
import math
import re
import zipfile

from cablaj.capsule import _sexpr

from . import biblioteci as B


@functools.lru_cache(1)
def _zip():
    return zipfile.ZipFile(B.Z_SIMB)


def _brut(lib, nume):
    t = _zip().read(f'kicad-symbols-10.0.9/{lib}.kicad_symdir/{nume}.kicad_sym').decode('utf-8', 'replace')
    s = next(e for e in _sexpr(t) if isinstance(e, list) and e[0] == 'symbol')
    ext = next((e[1] for e in s if isinstance(e, list) and e[0] == 'extends'), None)
    return _brut(lib, ext) if ext else s


def _g(e, k):
    return next((x for x in e if isinstance(x, list) and x and x[0] == k), None)


def _xy(e, k):
    v = _g(e, k)
    return float(v[1]), -float(v[2])


@functools.lru_cache(600)
def kicad(lib, nume):
    s = _brut(lib, nume)
    fara_nr = 'hide' in str(_g(s, 'pin_numbers') or '')
    pn = _g(s, 'pin_names')
    fara_nume = 'hide' in str(pn or '')
    unit = {}
    for e in s:
        if not (isinstance(e, list) and e[0] == 'symbol'):
            continue
        m = re.search(r'_(\d+)_(\d+)$', e[1])
        u, stil = int(m.group(1)), int(m.group(2))
        if stil > 1:
            continue
        q = unit.setdefault(u, dict(gr=[], pini=[]))
        for x in e[2:]:
            if not isinstance(x, list):
                continue
            st, fl = _g(x, 'stroke'), _g(x, 'fill')
            w = float(_g(st, 'width')[1]) if st and _g(st, 'width') else 0.0
            w = w or 0.2
            plin = {'outline': 2, 'background': 1}.get(_g(fl, 'type')[1] if fl and _g(fl, 'type') else '', 0)
            if x[0] == 'polyline':
                q['gr'].append(('L', [(float(a[1]), -float(a[2])) for a in _g(x, 'pts')[1:]], w, plin))
            elif x[0] == 'rectangle':
                a, b = _xy(x, 'start'), _xy(x, 'end')
                q['gr'].append(('L', [a, (b[0], a[1]), b, (a[0], b[1]), a], w, plin))
            elif x[0] == 'circle':
                q['gr'].append(('C', *_xy(x, 'center'), float(_g(x, 'radius')[1]), w, plin))
            elif x[0] == 'arc':
                q['gr'].append(('A', *_xy(x, 'start'), *_xy(x, 'mid'), *_xy(x, 'end'), w))
            elif x[0] == 'text':
                at = _g(x, 'at')
                q['gr'].append(('T', float(at[1]), -float(at[2]), x[1], 1.27))
            elif x[0] == 'pin':
                at = _g(x, 'at')
                a, l = math.radians(float(at[3]) if len(at) > 3 else 0), float((_g(x, 'length') or [0, 2.54])[1])
                px, py = float(at[1]), -float(at[2])
                hid = _g(x, 'hide')
                q['pini'].append(dict(n=_g(x, 'number')[1], nume=_g(x, 'name')[1], x=px, y=py, dx=round(px + l * math.cos(a), 3),
                                      dy=round(py - l * math.sin(a), 3), tip=x[1], ascuns=bool(hid and hid[1:2] != ['no']) or 'hide' in x))
    com = unit.pop(0, dict(gr=[], pini=[]))
    out = dict(gr=[], pini=[], fara_nr=fara_nr, fara_nume=fara_nume)
    un = sorted(unit) or [1]
    # unitatea de alimentare fara desen sta peste prima unitate
    supra = [u for u in un if u in unit and not unit[u]['gr'] and len(un) > 1]
    des = [u for u in un if u not in supra]
    col = 1 if len(des) <= 2 else 2 if len(des) <= 6 else 3
    poz, W, H = {}, 0, 0
    cut = {u: _cutie(com['gr'] + unit.get(u, com)['gr'], com['pini'] + unit.get(u, com)['pini']) for u in des}
    for u in des:
        W, H = max(W, cut[u][2] - cut[u][0]), max(H, cut[u][3] - cut[u][1])
    W, H = math.ceil((W + 1) / 2.54) * 2.54, math.ceil((H + 1.5) / 2.54) * 2.54
    for k, u in enumerate(des):
        poz[u] = (round((k % col) * W, 3), round((k // col) * H, 3))
    for u in supra:
        poz[u] = poz[des[0]]
    for u in un:
        ox, oy = poz[u]
        x = unit.get(u, dict(gr=[], pini=[]))
        for g in (com['gr'] if u not in supra else []) + x['gr']:
            out['gr'].append(_muta(g, ox, oy))
        for p in (com['pini'] if u == un[0] else []) + x['pini']:
            out['pini'].append({**p, 'x': round(p['x'] + ox, 3), 'y': round(p['y'] + oy, 3), 'dx': p['dx'] + ox, 'dy': p['dy'] + oy, 'u': u})
        if len(des) > 1 and u in des:
            c = cut[u]
            out['gr'].append(('T', (c[0] + c[2]) / 2 + ox, (c[1] + c[3]) / 2 + oy, chr(64 + u), 1.5))
    out['cutie'] = _cutie(out['gr'], out['pini'])
    return out


def _muta(g, x, y):
    if g[0] == 'L':
        return ('L', [(a + x, b + y) for a, b in g[1]], *g[2:])
    if g[0] == 'A':
        return ('A', g[1] + x, g[2] + y, g[3] + x, g[4] + y, g[5] + x, g[6] + y, g[7])
    return (g[0], g[1] + x, g[2] + y, *g[3:])


def _cutie(gr, pini):
    xs, ys = [], []
    for g in gr:
        if g[0] == 'L':
            xs += [a for a, _ in g[1]]
            ys += [b for _, b in g[1]]
        elif g[0] == 'C':
            xs += [g[1] - g[3], g[1] + g[3]]
            ys += [g[2] - g[3], g[2] + g[3]]
        elif g[0] == 'A':
            xs += [g[1], g[3], g[5]]
            ys += [g[2], g[4], g[6]]
        else:
            xs.append(g[1])
            ys.append(g[2])
    for p in pini:
        xs += [p['x'], p['dx']]
        ys += [p['y'], p['dy']]
    return [min(xs), min(ys), max(xs), max(ys)] if xs else [-2, -2, 2, 2]


# ------------------------------------------------------------- desenate aici
def _p(n, nume, x, y, dx, dy, tip='passive'):
    return dict(n=str(n), nume=nume, x=x, y=y, dx=dx, dy=dy, tip=tip, u=1, ascuns=False)


def _sin(x, y, a, w):
    return ('L', [(x - w / 2 + w * k / 16, y - a * math.sin(2 * math.pi * k / 16)) for k in range(17)], .2, 0)


def _sursa(semn):
    return dict(gr=[('C', 0, 0, 2.54, .25, 1)] + semn, pini=[_p(1, '+', 0, -5.08, 0, -2.54), _p(2, '-', 0, 5.08, 0, 2.54)])


def _aparat(lit):
    return dict(gr=[('C', 0, 0, 2.54, .3, 1), ('T', 0, 0, lit, 2.4), ('T', 1.1, -3.3, '+', 1.4)],
                pini=[_p(1, '+', 0, -5.08, 0, -2.54), _p(2, '-', 0, 5.08, 0, 2.54)])


_PLUS = [('L', [(0, -1.7), (0, -.7)], .2, 0), ('L', [(-.5, -1.2), (.5, -1.2)], .2, 0)]
PROPRII = {
    'GND': dict(gr=[('L', [(-1.5, 2.54), (1.5, 2.54)], .3, 0), ('L', [(-1, 3.1), (1, 3.1)], .3, 0), ('L', [(-.45, 3.66), (.45, 3.66)], .3, 0)],
                pini=[_p(1, '', 0, 0, 0, 2.54)]),
    'ALIM': dict(gr=[('L', [(-1, -1.6), (0, -2.7), (1, -1.6)], .25, 0)], pini=[_p(1, '', 0, 0, 0, -2.6)]),
    'ETICHETA': dict(gr=[('C', 0, 0, .35, .2, 2)], pini=[_p(1, '', 0, 0, 0, 0)]),
    'VDC': _sursa(_PLUS + [('L', [(-.6, 1.3), (.6, 1.3)], .2, 0)]),
    'VAC': _sursa([_sin(0, 0, .9, 3)]),
    'GEN': _sursa([('L', [(-1.6, .8), (-1.6, -.8), (-.5, -.8), (-.5, .8), (.6, .8), (.6, -.8), (1.6, -.8), (1.6, .8)], .2, 0)]),
    'IDC': _sursa([('L', [(0, 1.6), (0, -1.6)], .2, 0), ('L', [(-.6, -.6), (0, -1.6), (.6, -.6)], .2, 0)]),
    'COMUTATOR': dict(gr=[('C', -2, 0, .4, .2, 0), ('C', 2, 0, .4, .2, 0)], pini=[_p(1, '', -5.08, 0, -2.4, 0), _p(2, '', 5.08, 0, 2.4, 0)]),
    'BUTON': dict(gr=[('C', -2, 0, .4, .2, 0), ('C', 2, 0, .4, .2, 0)], pini=[_p(1, '', -5.08, 0, -2.4, 0), _p(2, '', 5.08, 0, 2.4, 0)]),
    'BEC': dict(gr=[('C', 0, 0, 2.54, .25, 0), ('L', [(-1.8, -1.8), (1.8, 1.8)], .2, 0), ('L', [(-1.8, 1.8), (1.8, -1.8)], .2, 0)],
                pini=[_p(1, '', 0, -5.08, 0, -2.54), _p(2, '', 0, 5.08, 0, 2.54)]),
    'SIGURANTA': dict(gr=[('L', [(-2.54, -1), (2.54, -1), (2.54, 1), (-2.54, 1), (-2.54, -1)], .25, 0), ('L', [(-2.54, 0), (2.54, 0)], .2, 0)],
                      pini=[_p(1, '', -5.08, 0, -2.54, 0), _p(2, '', 5.08, 0, 2.54, 0)]),
    'RELEU': dict(gr=[('L', [(-7.12, -2.54), (-3.04, -2.54), (-3.04, 2.54), (-7.12, 2.54), (-7.12, -2.54)], .25, 1), ('L', [(-7.12, 1.4), (-3.04, -1.4)], .2, 0),
                      ('C', 5.08, 2.0, .35, .2, 0), ('C', 2.54, -2.0, .35, .2, 0), ('C', 7.62, -2.0, .35, .2, 0),
                      ('T', 1.3, -3.4, 'NC', 1), ('T', 8.9, -3.4, 'NO', 1)],
                  pini=[_p(2, 'B1', -5.08, -5.08, -5.08, -2.54), _p(5, 'B2', -5.08, 5.08, -5.08, 2.54), _p(1, 'COM', 5.08, 5.08, 5.08, 2.35),
                        _p(4, 'NC', 2.54, -5.08, 2.54, -2.35), _p(3, 'NO', 7.62, -5.08, 7.62, -2.35)]),
    'VOLTMETRU': _aparat('V'),
    'AMPERMETRU': _aparat('A'),
    'WATTMETRU': dict(gr=[('L', [(-5.08, -3.81), (5.08, -3.81), (5.08, 3.81), (-5.08, 3.81), (-5.08, -3.81)], .3, 1), ('T', 0, 0, 'W', 2.4),
                          ('T', -3.3, -2.54, 'I+', 1), ('T', 3.3, -2.54, 'I-', 1), ('T', -3.3, 2.54, 'U+', 1), ('T', 3.3, 2.54, 'U-', 1)],
                      pini=[_p(1, 'I+', -7.62, -2.54, -5.08, -2.54), _p(2, 'I-', 7.62, -2.54, 5.08, -2.54), _p(3, 'U+', -7.62, 2.54, -5.08, 2.54), _p(4, 'U-', 7.62, 2.54, 5.08, 2.54)]),
    'OSCILOSCOP': dict(gr=[('L', [(-7.62, -5.08), (7.62, -5.08), (7.62, 3.81), (-7.62, 3.81), (-7.62, -5.08)], .35, 1),
                           ('L', [(-6.4, -4), (3, -4), (3, 1.4), (-6.4, 1.4), (-6.4, -4)], .15, 0), _sin(-1.7, -1.3, 1.8, 8), ('C', 5.3, -2.8, .8, .2, 0), ('C', 5.3, -.2, .8, .2, 0),
                           ('T', -5.08, 2.7, 'A', 1.1), ('T', -1.27 * 1, 2.7, 'B', 1.1), ('T', 2.54, 2.7, 'C', 1.1), ('T', 6.35, 2.7, 'D', 1.1)],
                       pini=[_p(1, 'A', -5.08, 6.35, -5.08, 3.81), _p(2, 'B', -1.27, 6.35, -1.27, 3.81), _p(3, 'C', 2.54, 6.35, 2.54, 3.81), _p(4, 'D', 6.35, 6.35, 6.35, 3.81)]),
}
for _s in PROPRII.values():
    _s['cutie'] = _cutie(_s['gr'], _s['pini'])
    _s.setdefault('fara_nr', True)
    _s.setdefault('fara_nume', True)


@functools.lru_cache(20)
def _placa(nume):
    from .placi import simbol_placa
    return simbol_placa(nume)


def simbol(lib, nume):
    return PROPRII[nume] if lib == '*' else _placa(nume) if lib == 'PLACA' else kicad(lib, nume)
