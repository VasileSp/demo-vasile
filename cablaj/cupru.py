"""Forma reala a cuprului + verificari (izolatie, continuitate, latime, curent)."""
import math

import numpy as np
import shapely
from shapely.geometry import LineString, Point

from .model import curent_admis

_A = np.linspace(0, 2 * math.pi, 32, endpoint=False)
_CC = np.stack([np.cos(_A), np.sin(_A)], 1)


def banda(p):
    """poligonul unui traseu cu raza variabila"""
    a = np.asarray(p, float)
    c = a[:, None, :2] + a[:, None, 2:3] * _CC[None]
    q = np.concatenate([c[:-1], c[1:]], 1)
    return shapely.union_all(shapely.convex_hull(shapely.multipoints(q)))


def _uneste(n):
    t = list(range(n))

    def f(i):
        while t[i] != i:
            t[i] = t[t[i]]
            i = t[i]
        return i
    return t, f


def grupuri(pr, P, trasee, vias, copper=None):
    """net -> grupuri de paduri legate intre ele prin cupru"""
    out = {}
    for n in pr.nets:
        ip = [i for i, p in enumerate(P) if p['net'] == n]
        el = [('P', i, P[i]['straturi'], P[i]['poly']) for i in ip]
        if copper is None:
            el += [('T', 0, t['strat'], LineString([q[:2] for q in t['p']])) for t in trasee if t['net'] == n]
        else:
            el += [('T', 0, s, g) for s in 'FB' for g in shapely.get_parts(copper[s].get(n, Point())).tolist() if not g.is_empty]
        el += [('V', 0, 'FB', Point(v['x'], v['y']).buffer(0.05)) for v in vias if v['net'] == n]
        t, f = _uneste(len(el))
        for i in range(len(el)):
            for j in range(i):
                if f(i) != f(j) and set(el[i][2]) & set(el[j][2]) and el[i][3].distance(el[j][3]) < 1e-3:
                    t[f(i)] = f(j)
        g = {}
        for i, e in enumerate(el):
            if e[0] == 'P':
                g.setdefault(f(i), []).append(e[1])
        out[n] = list(g.values())
    return out


def cupru(pr, P=None):
    """{'F': {net: poligon}, 'B': {...}} - traseele, taiate exact la izolatie; + planul de masa."""
    P = P or pr.paduri()
    r = pr.reguli
    c, rv = r['izolatie'], r['via_d'] / 2
    interior = pr.poli_placa().buffer(-r['margine'], join_style='mitre')
    out = {}
    for s in ('B',) if r['straturi'] == 1 else ('F', 'B'):
        g = {}
        for t in pr.trasee:
            if t['strat'] == s:
                g.setdefault(t['net'], []).append(banda(t['p']))
        g = {n: shapely.union_all(v) for n, v in g.items()}
        gata = []
        fixe = {}
        for p in P:
            if s in p['straturi']:
                fixe.setdefault(p['net'] or f'\0{p["ref"]}.{p["k"]}', []).append(p['poly'])
        for v in pr.vias:
            fixe.setdefault(v['net'], []).append(Point(v['x'], v['y']).buffer(rv, quad_segs=12))
        for n in g:
            strain = [q for m, v in fixe.items() if m != n for q in v] + gata
            if strain:
                g[n] = g[n].difference(shapely.union_all(strain).buffer(c + 0.003, quad_segs=12))
            g[n] = shapely.simplify(g[n].intersection(interior), 0.002)
            gata.append(g[n])
        pn = r['plan']
        if pn and pn in pr.nets:
            tot = [q for m, v in fixe.items() if m != pn for q in v] + [v for m, v in g.items() if m != pn]
            z = interior
            if tot:
                z = z.difference(shapely.union_all(tot).buffer(c + 0.003, quad_segs=12))
            z = z.buffer(-r['traseu_min'] / 2).buffer(r['traseu_min'] / 2)     # fara fasii subtiri
            for p in P:                                                      # punti termice
                if p['net'] == pn and s in p['straturi']:
                    inel = p['poly'].buffer(0.5).difference(p['poly'])
                    q = max(p['w'], p['h']) / 2 + 0.8
                    l = max(0.8, min(p['w'], p['h']) * 0.45)
                    cr = shapely.union_all([LineString([(p['x'] - q, p['y']), (p['x'] + q, p['y'])]).buffer(l / 2, cap_style='flat'),
                                            LineString([(p['x'], p['y'] - q), (p['x'], p['y'] + q)]).buffer(l / 2, cap_style='flat')])
                    z = z.difference(inel.difference(cr))
            leg = shapely.union_all(fixe.get(pn, []) + ([g[pn]] if pn in g else []))
            z = shapely.union_all([q for q in shapely.get_parts(z) if q.area > 0.5 and q.intersects(leg)])
            g[pn] = shapely.union_all([z, g.get(pn, Point())])
        out[s] = {n: v for n, v in g.items() if not v.is_empty}
    for s in 'FB':
        out.setdefault(s, {})
    return out


def latimi(pr, P=None):
    """net -> (latime minima, latime medie, lungime, amperi admisi). In afara padurilor proprii."""
    P = P or pr.paduri()
    r, out = pr.reguli, {}
    for n in pr.nets:
        mn, sl, sw = None, 0.0, 0.0
        for t in pr.trasee:
            if t['net'] != n:
                continue
            a = np.array(t['p'])
            q, ra = [], []
            for u, v in zip(a, a[1:]):
                k = max(1, int(math.dist(u[:2], v[:2]) / 0.2))
                f = np.linspace(0, 1, k + 1)[:, None]
                q.append(u + (v - u) * f)
            q = np.concatenate(q)
            own = shapely.union_all([p['poly'] for p in P if p['net'] == n and t['strat'] in p['straturi']])
            af = shapely.distance(shapely.points(q[:, :2]), own) > 1e-6
            if af.any():
                m = 2 * q[af, 2].min()
                mn = m if mn is None else min(mn, m)
            l = np.hypot(*np.diff(a[:, :2], axis=0).T)
            sl += l.sum()
            sw += (l * (a[1:, 2] + a[:-1, 2])).sum()
        if sl:
            mn = mn if mn is not None else sw / sl
            out[n] = (float(mn), float(sw / sl), float(sl), curent_admis(mn, r['cupru_um'], r['delta_t']))
    return out


def verifica(pr):
    """Lista de probleme: dict(tip 'eroare'|'atentie', text, x, y)"""
    from .plasare import suprapuneri
    out = []

    def pune(tip, text, x=None, y=None):
        out.append(dict(tip=tip, text=text, x=x, y=y))
    P = pr.paduri()
    r = pr.reguli
    c = r['izolatie']
    pl = pr.poli_placa()
    for p in P:
        if not pl.contains(p['poly']):
            pune('eroare', f'{p["ref"]}.{p["n"] or "gaura"} iese din placa', p['x'], p['y'])
        elif p['n'] and p['poly'].distance(pl.exterior) < r['margine'] - 0.01:
            pune('atentie', f'{p["ref"]}.{p["n"]} este prea aproape de margine', p['x'], p['y'])
        if p['n'] and p['d'] and min(p['w'], p['h']) - p['d'] < 0.4:
            pune('atentie', f'{p["ref"]}.{p["n"]}: inel de cupru subtire in jurul gaurii', p['x'], p['y'])
    for a, b in suprapuneri(pr):
        pune('eroare', f'{a} si {b} se suprapun', pr.piese[a]['x'], pr.piese[a]['y'])
    cu = cupru(pr, P)
    rv = r['via_d'] / 2
    for s in 'FB' if r['straturi'] == 2 else 'B':
        el = [(p['net'] or f'{p["ref"]}.{p["n"] or "gaura"}', p['poly'], f'{p["ref"]}.{p["n"]}' if p['n'] else f'gaura {p["ref"]}') for p in P if s in p['straturi']]
        el += [(n, g, f'traseul {n}') for n, m in cu[s].items() for g in shapely.get_parts(m).tolist()]
        el += [(v['net'], Point(v['x'], v['y']).buffer(rv, quad_segs=12), f'trecerea {v["net"]}') for v in pr.vias]
        geo = [e[1] for e in el]
        if len(geo) > 1:
            tr = shapely.STRtree(geo)
            I, J = tr.query(geo, predicate='dwithin', distance=c - 0.01)
            for i, j in zip(I, J):
                if i < j and el[i][0] != el[j][0]:
                    if el[i][2].split('.')[0] == el[j][2].split('.')[0] and not el[i][2].startswith('tra'):
                        continue                    # paduri din aceeasi capsula: date de capsula
                    d = geo[i].distance(geo[j])
                    q = shapely.shortest_line(geo[i], geo[j]).coords[0] if d > 0 else geo[i].intersection(geo[j]).centroid.coords[0]
                    strat = 'sus' if s == 'F' else 'jos'
                    pune('eroare', (f'Scurtcircuit {strat}: ' if d <= 0 else f'Izolatie {d:.2f} mm {strat}: ') + f'{el[i][2]} - {el[j][2]}', *q)
    if pr.trasee or pr.nerutate:
        gr = grupuri(pr, P, pr.trasee, pr.vias, cu)
        er = {s: {n: g.buffer(-(r['traseu_min'] / 2 - 0.02)) for n, g in cu[s].items()} for s in 'FB'}
        ge = grupuri(pr, P, pr.trasee, pr.vias, {s: {n: g.buffer(r['traseu_min'] / 2 - 0.02) for n, g in er[s].items()} for s in 'FB'})
        for n in pr.nets:
            q = P[gr[n][0][0]]
            if len(gr[n]) > 1:
                pune('eroare', f'Legatura {n} nu este completa ({len(gr[n])} bucati)', q['x'], q['y'])
            elif len(ge[n]) > 1:
                pune('atentie', f'Legatura {n} are o portiune sub {r["traseu_min"]:g} mm', q['x'], q['y'])
        for n, (mn, _, _, amp) in latimi(pr, P).items():
            cer = pr.curent.get(n) or 0
            if cer and amp < cer:
                q = P[gr[n][0][0]]
                pune('eroare', f'{n}: cere {cer:g} A, dar locul cel mai ingust ({mn:.2f} mm) duce {amp:.1f} A', q['x'], q['y'])
    elif pr.nets:
        pune('atentie', 'Placa nu este rutata inca')
    g = [(p['x'], p['y'], p['d'], f'{p["ref"]}.{p["n"]}') for p in P if p['d']] + [(v['x'], v['y'], r['via_gaura'], 'trecere') for v in pr.vias]
    for i in range(len(g)):
        for j in range(i):
            if math.dist(g[i][:2], g[j][:2]) - (g[i][2] + g[j][2]) / 2 < 0.4:
                pune('atentie', f'Gauri foarte apropiate: {g[i][3]} si {g[j][3]}', g[i][0], g[i][1])
    return out
