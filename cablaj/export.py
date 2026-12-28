"""Export: Gerber + Excellon (zip), PDF 1:1, DXF, lista de piese."""
import csv
import datetime
import io
import math
import zipfile

import shapely
from shapely.geometry import LineString, Point, Polygon

from .cupru import cupru
from .model import forma, transforma


def desen_piesa(pr, c):
    """conturul piesei: [('L', x1,y1,x2,y2) | ('C', x,y,r)] in coordonate absolute"""
    sp, out = pr.pe_spate(c), []
    for e in pr.capsule[c['capsula']]['desen']:
        if e[0] == 'C':
            out.append(('C', *transforma(e[1], e[2], c, sp), e[3]))
        else:
            q = [(e[1], e[2]), (e[3], e[4])] if e[0] == 'L' else [(e[1], e[2]), (e[3], e[2]), (e[3], e[4]), (e[1], e[4]), (e[1], e[2])]
            q = [transforma(*a, c, sp) for a in q]
            out += [('L', *a, *b) for a, b in zip(q, q[1:])]
    return out


def poli_text(txt, x, y, h, oglinda=False):
    """textul ca poligoane (cere QApplication)"""
    from PySide6.QtGui import QFont, QPainterPath
    f = QFont('Arial')
    f.setPixelSize(100)
    p = QPainterPath()
    p.addText(0, 0, f, txt)
    b = p.boundingRect()
    k = h / 72
    out = []
    for g in p.simplified().toSubpathPolygons():
        q = [((a.x() - b.center().x()) * k * (-1 if oglinda else 1) + x, (a.y() - b.center().y()) * k + y) for a in g]
        if len(q) > 3:
            out.append(Polygon(q).buffer(0))
    r = Polygon()
    for g in sorted(out, key=lambda a: -a.area):
        r = r.symmetric_difference(g)
    return r


class _Gerber:
    def __init__(self, functie, y0, pozitiv=True):
        self.y0, self.ap, self.l = y0, {}, []
        self.cap = ['%TF.GenerationSoftware,SimulatorCircuite,Cablaj,1*%', f'%TF.FileFunction,{functie}*%',
                    f'%TF.FilePolarity,{"Positive" if pozitiv else "Negative"}*%', '%FSLAX46Y46*%', '%MOMM*%', 'G01*']

    def c(self, x, y):
        return f'X{round(x * 1e6)}Y{round((self.y0 - y) * 1e6)}'

    def ap_(self, d):
        if d not in self.ap:
            self.ap[d] = 10 + len(self.ap)
        self.l.append(f'D{self.ap[d]}*')

    def flash(self, x, y, w, h, f):
        self.ap_(f'C,{w:.4f}' if f == 'cerc' and abs(w - h) < 1e-6 else f'{"R" if f == "drept" else "O"},{w:.4f}X{h:.4f}')
        self.l.append(self.c(x, y) + 'D03*')

    def linie(self, p, g):
        self.ap_(f'C,{g:.4f}')
        self.l.append(self.c(*p[0]) + 'D02*')
        self.l += [self.c(*q) + 'D01*' for q in p[1:]]

    def zona(self, geo):
        """poligoane cu goluri: intai exterioarele mari, apoi golurile, apoi ce e in goluri"""
        L = []
        for g in shapely.get_parts(geo).tolist():
            if g.geom_type == 'Polygon' and not g.is_empty:
                L.append((g.area, 'D', g.exterior))
                L += [(Polygon(h).area, 'C', h) for h in g.interiors]
        pol = 'D'
        for _, t, r in sorted(L, key=lambda a: -a[0]):
            if t != pol:
                self.l.append(f'%LP{t}*%')
                pol = t
            q = list(r.coords)
            self.l += ['G36*', self.c(*q[0]) + 'D02*'] + [self.c(*a) + 'D01*' for a in q[1:]] + ['G37*']
        if pol != 'D':
            self.l.append('%LPD*%')

    def text(self):
        return '\n'.join(self.cap + [f'%ADD{n}{d}*%' for d, n in self.ap.items()] + self.l + ['M02*']) + '\n'


def fisiere_gerber(pr, texte=True):
    P, cu, r = pr.paduri(), cupru(pr), pr.reguli
    b = pr.placa
    y0 = b['y0'] + b['h']
    n = r['straturi']
    out = {}
    for s, nume, fn in (('F', 'cupru_sus.gtl', 'Copper,L1,Top'), ('B', 'cupru_jos.gbl', f'Copper,L{2 if n == 2 else 1},Bot')):
        if n == 1 and s == 'F':
            continue
        g = _Gerber(fn, y0)
        if cu[s]:
            g.zona(shapely.union_all(list(cu[s].values())))
        for p in P:
            if s in p['straturi'] and p['n']:
                g.flash(p['x'], p['y'], p['w'], p['h'], p['f'])
        for v in pr.vias:
            g.flash(v['x'], v['y'], r['via_d'], r['via_d'], 'cerc')
        out[nume] = g.text()
    for s, nume, fn in (('F', 'masca_sus.gts', 'Soldermask,Top'), ('B', 'masca_jos.gbs', 'Soldermask,Bot')):
        g = _Gerber(fn, y0, False)
        for p in P:
            if s in p['straturi']:
                g.flash(p['x'], p['y'], p['w'] + .1, p['h'] + .1, p['f'])
        out[nume] = g.text()
    for sp, nume, fn in ((False, 'desen_sus.gto', 'Legend,Top'), (True, 'desen_jos.gbo', 'Legend,Bot')):
        g = _Gerber(fn, y0)
        bun = shapely.union_all([p['poly'].buffer(.15) for p in P if ('B' if sp else 'F') in p['straturi']])
        for c in pr.piese.values():
            if pr.pe_spate(c) != sp:
                continue
            for e in desen_piesa(pr, c):
                q = LineString([e[1:3], e[3:5]]) if e[0] == 'L' else Point(e[1], e[2]).buffer(e[3], quad_segs=16).exterior
                for a in shapely.get_parts(q.difference(bun)).tolist():
                    if a.length > .1:
                        g.linie(list(a.coords), .15)
            if texte and not c['ref'].startswith('H'):
                k = pr.contur(c)
                g.zona(poli_text(c['ref'], (k[0] + k[2]) / 2, (k[1] + k[3]) / 2, 1.3, sp).difference(bun))
        out[nume] = g.text()
    g = _Gerber('Profile,NP', y0)
    g.linie(list(pr.poli_placa().exterior.coords), .1)
    out['contur.gko'] = g.text()

    def excellon(gauri, fn):
        d = {}
        for x, y, q in gauri:
            d.setdefault(round(q, 3), []).append((x, y))
        l = ['M48', f'; #@! TF.FileFunction,{fn}', 'METRIC,TZ', 'FMAT,2'] + [f'T{i}C{q:.3f}' for i, q in enumerate(sorted(d), 1)] + ['%', 'G90', 'G05']
        for i, q in enumerate(sorted(d), 1):
            l += [f'T{i}'] + [f'X{x:.3f}Y{y0 - y:.3f}' for x, y in d[q]]
        return '\n'.join(l + ['T0', 'M30']) + '\n'
    pl = [(p['x'], p['y'], p['d']) for p in P if p['d'] and p['n']] + [(v['x'], v['y'], r['via_gaura']) for v in pr.vias]
    np_ = [(p['x'], p['y'], p['d']) for p in P if p['d'] and not p['n']]
    out['gauri_metalizate.drl' if n == 2 else 'gauri.drl'] = excellon(pl, f'Plated,1,{n},PTH' if n == 2 else 'NonPlated,1,1,NPTH')
    if np_:
        out['gauri_prindere.drl'] = excellon(np_, f'NonPlated,1,{n},NPTH')
    return out


def gerber(pr, cale):
    F = fisiere_gerber(pr)
    with zipfile.ZipFile(cale, 'w', zipfile.ZIP_DEFLATED) as z:
        for n, t in F.items():
            z.writestr(n, t)
    return list(F)


def lista_piese(pr):
    g = {}
    for c in pr.piese.values():
        g.setdefault((c['val'], c['capsula']), []).append(c['ref'])
    return [(len(v), k[0], k[1], ' '.join(v)) for k, v in sorted(g.items(), key=lambda a: a[1][0])]


def csv_piese(pr, cale):
    with open(cale, 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f, delimiter=';')
        w.writerow(['Bucati', 'Valoare', 'Capsula', 'Piese'])
        w.writerows(lista_piese(pr))


def dxf(pr, cale):
    import ezdxf
    d = ezdxf.new('R2010', units=4)
    m = d.modelspace()
    P, cu, b = pr.paduri(), cupru(pr), pr.placa
    y0 = b['y0'] + b['h']

    def t(q):
        return [(x - b['x0'], y0 - y) for x, y in q]
    for n, c in (('CONTUR', 7), ('CUPRU_SUS', 3), ('CUPRU_JOS', 1), ('GAURI', 5), ('DESEN', 8), ('TEXT', 8)):
        d.layers.add(n, color=c)
    m.add_lwpolyline(t(pr.poli_placa().exterior.coords[:-1]), close=True, dxfattribs={'layer': 'CONTUR'})
    for s, l in (('F', 'CUPRU_SUS'), ('B', 'CUPRU_JOS')):
        if s == 'F' and pr.reguli['straturi'] == 1:
            continue
        tot = shapely.union_all(list(cu[s].values()) + [p['poly'] for p in P if s in p['straturi'] and p['n']] +
                                [Point(v['x'], v['y']).buffer(pr.reguli['via_d'] / 2, quad_segs=12) for v in pr.vias])
        for g in shapely.get_parts(tot).tolist():
            for r in [g.exterior, *g.interiors] if not g.is_empty else []:
                m.add_lwpolyline(t(r.coords[:-1]), close=True, dxfattribs={'layer': l})
    for p in P:
        if p['d']:
            m.add_circle(t([(p['x'], p['y'])])[0], p['d'] / 2, dxfattribs={'layer': 'GAURI'})
    for v in pr.vias:
        m.add_circle(t([(v['x'], v['y'])])[0], pr.reguli['via_gaura'] / 2, dxfattribs={'layer': 'GAURI'})
    for c in pr.piese.values():
        for e in desen_piesa(pr, c):
            if e[0] == 'L':
                m.add_line(*t([e[1:3], e[3:5]]), dxfattribs={'layer': 'DESEN'})
            else:
                m.add_circle(t([e[1:3]])[0], e[3], dxfattribs={'layer': 'DESEN'})
        k = pr.contur(c)
        m.add_text(c['ref'], height=1.3, dxfattribs={'layer': 'TEXT'}).set_placement(t([((k[0] + k[2]) / 2, (k[1] + k[3]) / 2)])[0], align=ezdxf.enums.TextEntityAlignment.MIDDLE_CENTER)
    d.saveas(cale)


def pdf(pr, cale):
    """A4: cablaj 1:1 pentru transfer, plan de montaj, gauri, lista de piese"""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    P, cu, b, r = pr.paduri(), cupru(pr), pr.placa, pr.reguli
    pag = A4 if b['w'] <= 190 and b['h'] <= 250 else landscape(A4)
    W, H = pag[0] / mm, pag[1] / mm
    if b['w'] > W - 14 or b['h'] > H - 34:
        raise ValueError('Placa nu incape pe A4 la scara 1:1. Foloseste Gerber sau DXF.')
    c = canvas.Canvas(cale, pagesize=pag)
    ox, oy = (W - b['w']) / 2, (H - 14 - b['h']) / 2

    def cale_(g, og):
        p = c.beginPath()
        for a in shapely.get_parts(g).tolist():
            if a.geom_type != 'Polygon' or a.is_empty:
                continue
            for k in [a.exterior, *a.interiors]:
                q = [((b['x0'] + b['w'] - x if og else x - b['x0']) + ox, b['y0'] + b['h'] - y + oy) for x, y in k.coords]
                p.moveTo(q[0][0] * mm, q[0][1] * mm)
                for x, y in q[1:]:
                    p.lineTo(x * mm, y * mm)
                p.close()
        return p

    def titlu(t, sub):
        c.setFillGray(0)
        c.setFont('Helvetica-Bold', 12)
        c.drawString(10 * mm, (H - 10) * mm, f'{pr.titlu} - {t}'.encode('ascii', 'replace').decode())
        c.setFont('Helvetica', 8)
        c.drawString(10 * mm, (H - 15) * mm, sub)
        c.setLineWidth(.3)                               # etalon de scara
        c.line(10 * mm, 8 * mm, 60 * mm, 8 * mm)
        for x in range(0, 51, 10):
            c.line((10 + x) * mm, 7 * mm, (10 + x) * mm, 9 * mm)
        c.drawString(62 * mm, 7 * mm, '50 mm - masoara dupa tiparire (tipareste la 100 %)')
    for s, og, t in (('B', False, 'cablaj JOS, scara 1:1'), ('F', True, 'cablaj SUS, scara 1:1')):
        if s == 'F' and r['straturi'] == 1:
            continue
        titlu(t, 'Pentru transfer termic sau film: se aseaza cu partea tiparita pe cupru.')
        g = shapely.union_all(list(cu[s].values()) + [p['poly'] for p in P if s in p['straturi'] and p['n']] + [Point(v['x'], v['y']).buffer(r['via_d'] / 2) for v in pr.vias])
        # punct de centrare in fiecare gaura
        g = g.difference(shapely.union_all([Point(p['x'], p['y']).buffer(min(p['d'], .8) / 2) for p in P if p['d']] + [Point(v['x'], v['y']).buffer(.3) for v in pr.vias]))
        c.drawPath(cale_(g, og), stroke=0, fill=1, fillMode=0)
        c.drawPath(cale_(pr.poli_placa(), og), stroke=1, fill=0)
        c.showPage()
    titlu('plan de montaj, vedere de sus, 1:1', 'Gri = cupru jos (vazut prin placa).')
    c.setFillGray(.85)
    if cu['B']:
        c.drawPath(cale_(shapely.union_all(list(cu['B'].values())), False), stroke=0, fill=1, fillMode=0)
    c.setFillGray(1)
    for p in P:
        c.drawPath(cale_(p['poly'], False), stroke=1, fill=1)
    c.drawPath(cale_(pr.poli_placa(), False), stroke=1, fill=0)
    c.setFillGray(0)
    for k in pr.piese.values():
        for e in desen_piesa(pr, k):
            if e[0] == 'L':
                c.line((e[1] - b['x0'] + ox) * mm, (b['y0'] + b['h'] - e[2] + oy) * mm, (e[3] - b['x0'] + ox) * mm, (b['y0'] + b['h'] - e[4] + oy) * mm)
            else:
                c.circle((e[1] - b['x0'] + ox) * mm, (b['y0'] + b['h'] - e[2] + oy) * mm, e[3] * mm)
        q = pr.contur(k)
        c.setFont('Helvetica-Bold', 6)
        c.drawCentredString(((q[0] + q[2]) / 2 - b['x0'] + ox) * mm, (b['y0'] + b['h'] - (q[1] + q[3]) / 2 + oy) * mm - 2, k['ref'])
    c.showPage()
    titlu('lista de piese si gauri', f'Placa {b["w"]:g} x {b["h"]:g} mm, {r["straturi"]} strat(uri), {datetime.date.today():%d.%m.%Y}')
    y = H - 24
    d = {}
    for p in P:
        if p['d']:
            d[p['d']] = d.get(p['d'], 0) + 1
    if pr.vias:
        d[r['via_gaura']] = d.get(r['via_gaura'], 0) + len(pr.vias)
    rand = [('Buc.', 'Valoare', 'Capsula', 'Piese')] + [tuple(map(str, a)) for a in lista_piese(pr)] + [('', '', '', '')] + \
           [('Buc.', 'Burghiu', '', '')] + [(str(v), f'{k:g} mm', '', '') for k, v in sorted(d.items())]
    c.setFont('Helvetica', 8)
    for a in rand:
        for x, t in zip((10, 22, 62, 118), a):
            c.drawString(x * mm, y * mm, t.encode('latin1', 'replace').decode('latin1')[:60])
        y -= 4.5
        if y < 14:
            c.showPage()
            c.setFont('Helvetica', 8)
            y = H - 15
    c.save()


def citeste_gerber(t):
    """Cititor mic, pentru verificarea exportului: -> geometrie (y in jos fata de marginea de jos)"""
    import re
    ap, geo, cur, pol, reg, xy = {}, Polygon(), None, 'D', None, (0, 0)
    lot = []

    def varsa():
        nonlocal geo, lot
        u = shapely.union_all(lot) if lot else None
        if u is not None:
            geo = geo.union(u) if pol == 'D' else geo.difference(u)
        lot = []
    for l in t.split('\n'):
        if m := re.match(r'%ADD(\d+)([CRO]),([\d.]+)(?:X([\d.]+))?\*%', l):
            ap[int(m[1])] = (m[2], float(m[3]), float(m[4] or m[3]))
        elif m := re.match(r'%LP([DC])\*%', l):
            varsa()
            pol = m[1]
        elif l == 'G36*':
            reg = []
        elif l == 'G37*':
            lot.append(Polygon(reg).buffer(0))
            reg = None
        elif m := re.fullmatch(r'D(\d+)\*', l):
            cur = ap[int(m[1])]
        elif m := re.fullmatch(r'X(-?\d+)Y(-?\d+)D0(\d)\*', l):
            q = int(m[1]) / 1e6, -int(m[2]) / 1e6
            if reg is not None:
                reg.append(q)
            elif m[3] == '3':
                lot.append(forma(*q, cur[1], cur[2], {'C': 'cerc', 'R': 'drept', 'O': 'oval'}[cur[0]]))
            elif m[3] == '1':
                lot.append(LineString([xy, q]).buffer(cur[1] / 2))
            xy = q
    varsa()
    return geo
