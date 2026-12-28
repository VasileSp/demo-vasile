"""Export pentru laser cu fibra / MOPA: DXF R12 cu contururi inchise in jurul zonelor care se ard (pentru EzCad + Hatch).

Doua metode:
  vopsea   - placa vopsita; laserul arde vopseaua dintre trasee, apoi cuprul descoperit se corodeaza
  ablatie  - laserul arde direct cuprul dintre trasee
Desenul este vazut asa cum sta placa sub laser, cu cuprul in sus: fata de jos este deja oglindita.
Mijlocul placii este in (0,0), deci cele doua fete se potrivesc daca placa se intoarce ca o foaie de carte (stanga - dreapta).
"""
import os

import shapely
from shapely.affinity import affine_transform
from shapely.geometry import Point, box

from .cupru import cupru

METODE = {'vopsea': 'Vopsea + corodare', 'ablatie': 'Ablatie directa'}
FETE = {'F': 'SUS', 'B': 'JOS'}
REPER_D, REPER_AFARA = 1.0, 4.0          # trei gauri de reper, in afara placii


def optiuni(pr):
    c = pr.reguli['izolatie']
    return dict(metode=['vopsea', 'ablatie'], canal=dict(vopsea=max(.6, c), ablatie=max(.4, c)), fascicul=.05,
                subtaiere=pr.reguli['cupru_um'] / 1000, tot=False, centre=True, repere=True)


def _comp(o, metoda):
    """cu cat iese zona arsa (sau corodata) in afara conturului desenat"""
    return o['fascicul'] / 2 + (o['subtaiere'] if metoda == 'vopsea' else 0)


def zona(cu, placa, canal, comp, puncte=None, minim=.4):
    """Zona de ars. canal=None: tot cuprul liber; altfel numai un canal in jurul traseelor, iar restul cuprului ramane"""
    ars = placa.difference(cu)
    if canal is not None:
        rest = placa.difference(cu.buffer(canal, quad_segs=12))
        ars = ars.difference(rest.buffer(-minim / 2).buffer(minim / 2, quad_segs=8).intersection(rest))   # insulele prea subtiri se ard
    if puncte is not None:
        ars = ars.union(puncte)
    return shapely.simplify(ars.buffer(-comp, quad_segs=8), .004)


def elemente(pr, s, cu, P):
    """[(legatura, poligon)] - bucatile de cupru care trebuie sa ramana pe fata s"""
    g = {n: [v] for n, v in cu[s].items()}
    for p in P:
        if s in p['straturi'] and p['n']:
            g.setdefault(p['net'] or f'{p["ref"]}.{p["n"]}', []).append(p['poly'])
    for v in pr.vias:
        g.setdefault(v['net'], []).append(Point(v['x'], v['y']).buffer(pr.reguli['via_d'] / 2, quad_segs=12))
    return [(n, q) for n, v in g.items() for q in shapely.get_parts(shapely.union_all(v)).tolist() if q.area > 1e-6]


def verifica_ars(el, placa, desen, comp, puncte=None):
    """Refa cuprul ramas dupa ardere (si corodare) si il compara cu circuitul -> lista de probleme"""
    ars = desen.buffer(comp, quad_segs=8)
    rest = [q for q in shapely.get_parts(placa.difference(ars)).tolist() if q.area > 1e-4]
    out, tr = [], shapely.STRtree(rest)
    cine = {}
    for n, q in el:
        k = q if puncte is None else q.difference(puncte)
        buc = [i for i in tr.query(q) if rest[i].intersection(q).area > 1e-3]
        for i in buc:
            cine.setdefault(int(i), set()).add(n)
        if shapely.area(k.buffer(-.04).difference(shapely.union_all([rest[i] for i in buc]) if buc else Point())) > .01:
            out.append(f'{n}: laserul ar arde din traseu')
        if len([i for i in buc if rest[i].intersection(q).area > .05]) > 1:
            out.append(f'{n}: traseul ramane intrerupt')
    for v in cine.values():
        if len(v) > 1:
            out.append(f'{", ".join(sorted(v))}: raman legate (distanta dintre ele este prea mica pentru fascicul)')
    return sorted(set(out))


def repere(w, h):
    """trei colturi: arata si daca placa este intoarsa gresit, iar mijlocul lor este mijlocul placii"""
    x, y = w / 2 + REPER_AFARA, h / 2 + REPER_AFARA
    return [(-x, -y), (x, -y), (-x, y)]


def _pe_placa(pr, s):
    """coordonatele programului -> cum se vede fata s, cu mijlocul placii in (0,0) si Y in sus"""
    b = pr.placa
    cx, cy, k = b['x0'] + b['w'] / 2, b['y0'] + b['h'] / 2, -1 if s == 'B' else 1
    return lambda g: affine_transform(g, [k, 0, 0, -1, -k * cx, cy])


def _repere(s, w, h):
    # intoarsa ca o foaie de carte: stanga devine dreapta, deci si reperele se oglindesc
    return [(-x if s == 'B' else x, y) for x, y in repere(w, h)]


def pregateste(pr, o, cu=None):
    """[dict(nume, metoda, fata, desen, cupru, repere, probleme, arie)] - cate unul pentru fiecare fata si metoda"""
    P, placa, out = pr.paduri(), pr.poli_placa(), []
    cu = cu or cupru(pr, P)
    rv = pr.reguli['via_gaura']
    for s in ('B',) if pr.reguli['straturi'] == 1 else ('F', 'B'):
        el = elemente(pr, s, cu, P)
        tot = shapely.union_all([q for _, q in el])
        pct = None
        if o['centre']:
            pct = shapely.union_all([Point(p['x'], p['y']).buffer(min(p['d'], .8) / 2) for p in P if p['d']] +
                                    [Point(v['x'], v['y']).buffer(min(rv, .8) / 2) for v in pr.vias])
        t = _pe_placa(pr, s)
        for m in o['metode']:
            c = _comp(o, m)
            d = zona(tot, placa, None if o['tot'] else o['canal'][m], c, pct)
            out.append(dict(nume=f'{FETE[s]}_{m}', metoda=m, fata=s, desen=t(d), cupru=t(placa.difference(d.buffer(c, quad_segs=8))),
                            repere=_repere(s, pr.placa['w'], pr.placa['h']) if o['repere'] else [],
                            probleme=verifica_ars(el, placa, d, c, pct), arie=d.area))
    return out


def camp(w, h, cu_repere=True):
    a = 2 * REPER_AFARA + REPER_D if cu_repere else 0
    return w + a, h + a


def _dxf(cale, geo, rep, extra=None):
    import ezdxf
    d = ezdxf.new('R12', units=0)
    m = d.modelspace()
    for n, c in (('ARS', 1), ('REPERE', 5), ('CONTUR', 7), ('GAURI', 3)):
        d.layers.add(n, color=c)

    def poli(g, l):
        for a in shapely.get_parts(g).tolist():
            if a.geom_type == 'Polygon' and not a.is_empty:
                for r in (a.exterior, *a.interiors):
                    m.add_polyline2d([(round(x, 4), round(y, 4)) for x, y in r.coords[:-1]], close=True, dxfattribs={'layer': l})
    poli(geo, 'ARS')
    for x, y in rep:
        m.add_circle((x, y), REPER_D / 2, dxfattribs={'layer': 'REPERE'})
    if extra:
        poli(extra[0], 'CONTUR')
        for x, y, q in extra[1]:
            m.add_circle((x, y), q / 2, dxfattribs={'layer': 'GAURI'})
    d.saveas(cale)


def scrie(pr, o, baza, L=None):
    """baza = calea fara extensie -> fisierele scrise"""
    out = []
    for a in L or pregateste(pr, o):
        f = f'{baza}_{a["nume"]}.dxf'
        _dxf(f, a['desen'], a['repere'])
        out.append(f)
    t = _pe_placa(pr, 'B')
    g = [(*t(Point(p['x'], p['y'])).coords[0], p['d']) for p in pr.paduri() if p['d']]
    g += [(*t(Point(v['x'], v['y'])).coords[0], pr.reguli['via_gaura']) for v in pr.vias]
    f = f'{baza}_JOS_gauri_contur.dxf'
    _dxf(f, Point(), _repere('B', pr.placa['w'], pr.placa['h']) if o['repere'] else [], (t(pr.poli_placa()), g))
    return out + [f]


# ------------------------------------------------------------------ placa de proba
IZOLATII = (.1, .15, .2, .25, .3, .4, .5)
LATIMI = (.15, .2, .3, .4, .5, .8, 1.0)
PROBA = (64.0, 42.0)


def proba(o, metoda):
    """Placa de proba 64 x 42: perechi de trasee la izolatii diferite, trasee de latimi diferite, etalon de 50 mm"""
    from .export import poli_text
    w, h = PROBA
    placa = box(-w / 2, -h / 2, w / 2, h / 2)
    el, txt = [], []

    def scris(t, x, y, k=1.7):                    # poli_text are Y in jos
        txt.append(affine_transform(poli_text(t, 0, 0, k), [1, 0, 0, -1, x, y]))
    for i, v in enumerate(IZOLATII):
        y = 13.5 - i * 4.4
        el += [(f'iz {v:g} a', box(-22, y + v / 2, -3, y + v / 2 + 1)), (f'iz {v:g} b', box(-22, y - v / 2 - 1, -3, y - v / 2))]
        scris(f'{v:.2f}', -27, y)
    for i, v in enumerate(LATIMI):
        y = 13.5 - i * 4.4
        el.append((f'lat {v:g}', shapely.union_all([box(5, y - v / 2, 23, y + v / 2), box(4, y - 1, 6, y + 1), box(22, y - 1, 24, y + 1)])))
        scris(f'{v:.2f}', 28, y)
    scris('IZOLATIE', -12.5, 18.3)
    scris('LATIME', 14, 18.3)
    scris('50 mm', 0, -17.6)
    et = shapely.union_all([box(-25.1, -19.6, 25.1, -19.4), box(-25.1, -20.4, -24.9, -18.2), box(24.9, -20.4, 25.1, -18.2)])
    c = _comp(o, metoda)
    d = zona(shapely.union_all([q for _, q in el]), placa, o['canal'][metoda], c)
    return dict(nume=f'proba_{metoda}', metoda=metoda, desen=shapely.union_all([d, et, *txt]), el=el, placa=placa,
                repere=repere(w, h) if o['repere'] else [], comp=c)


def scrie_proba(o, dosar):
    out = []
    for m in o['metode']:
        a = proba(o, m)
        out.append(os.path.join(dosar, a['nume'] + '.dxf'))
        _dxf(out[-1], a['desen'], a['repere'])
    return out
