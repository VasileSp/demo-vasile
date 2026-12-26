# -*- coding: utf-8 -*-
"""Exemplu de model pentru simularea unei stante proiectate separat (formatul e descris in
freecad_wb/Stante/stante_extern.py): o stanta combinata mica pentru o saiba 100 / 40 x 2.

    python exemplu_extern.py model.json
In FreeCAD, cu workbench-ul Stante activ (consola Python):
    import stante_extern, FreeCAD
    stante_extern.construieste("model.json", FreeCAD.newDocument("Saiba"))
"""
import json
import math
import sys

from shapely.geometry import Point, box

import simulare

S, H, PAS = 2.0, 60.0, 110.0            # tabla, cursa presei, pasul


def cerc(d):
    return Point(0, 0).buffer(d / 2, quad_segs=24)


def model():
    plasa = simulare.plasa
    pl = [[-90, -80], [90, -80], [90, 80], [-90, 80]]
    placa = dict(pts=pl)

    def pc(nume, grup, col, z0, z1, d=None, gol=0.0, activ=False):
        ops = [dict(op="add", loop=placa, z=[z0, z1])] if d is None else [dict(op="cyl", cut=False, x=0, y=0, d=d, z=[z0, z1])]
        A = 180 * 160 if d is None else math.pi * d * d / 4
        if gol and d is None:
            ops.append(dict(op="cyl", cut=True, x=0, y=0, d=gol, z=[z0, z1]))
        elif gol:                                              # bucsa: prisma cu 180 de laturi, gaurita
            n = 180
            P = [[d / 2 * math.cos(2 * math.pi * i / n), d / 2 * math.sin(2 * math.pi * i / n)] for i in range(n)]
            ops = [dict(op="add", loop=dict(pts=P), z=[z0, z1]), dict(op="cyl", cut=True, x=0, y=0, d=gol, z=[z0, z1])]
            A = n / 2 * (d / 2) ** 2 * math.sin(2 * math.pi / n)
        return dict(nume=nume, grup=grup, col=col, ops=ops, activ=activ, vol=(A - math.pi * gol * gol / 4) * (z1 - z0))
    gri, ros, gal, ver = (.70, .74, .78), (.86, .42, .36), (.95, .80, .30), (.55, .75, .62)
    piese = [pc("Placa de baza", "Partea_inferioara", gri, -65, -35, gol=46), pc("Poanson-matrita", "Partea_inferioara", (.93, .70, .35), -35, 0, 99.8, 40.2, True),
             pc("Desprinzator", "Desprinzator", ver, -18, -3, gol=101), pc("Inel", "Partea_superioara", ros, -1, 30, gol=100, activ=True),
             pc("Poanson", "Partea_superioara", gal, -3, 30, 40, activ=True), pc("Placa superioara", "Partea_superioara", gri, 30, 55),
             pc("Aruncator", "Aruncator", (.45, .62, .80), S, 20, 99.6, 40.4)]
    A = [i * 2.0 for i in range(181)]

    def h(a):
        return H / 2 * (1 + math.cos(math.radians(a)))

    def banda(a):
        return min(0.2, h(a) - 3.0)

    def saiba(a):                                              # taiata: ramane in inel, apoi o impinge aruncatorul
        return max(0.0, banda(a)) if a <= 180 else min(h(a), h(330))

    def cade(a):
        return max(0.2 + S if a < 120 else banda(a) + S, h(330) - 9810 * (a / 360 * 2.0) ** 2 / 2)

    def avans(a):
        t = min(1.0, max(0.0, (a - 40) / 80))
        return PAS * t * t * (3 - 2 * t)

    def forta(a):
        return (45.0 if 3.2 < h(a) < 5 else 110.0 if 1 < h(a) < 3 else 0.0) if a < 180 else 0.0
    zj = -65.0
    piste = dict(sus=h, desprinzator=lambda a: min(h(a), 3.2), aruncator=lambda a: max(saiba(a), h(a) - 5) if a <= 180 else saiba(a),
                 banda=banda, avans=avans, saiba=saiba, cade=cade, deseu=lambda a: min(0.2, h(a) - 3 - S) if a <= 180 else -3 - S,
                 deseu1=lambda a: max(zj, -3 - S - 9810 * (a / 360 * 2.0) ** 2 / 2), forta=forta)
    B = 116.0
    fasie, inel = box(-300, -B / 2, 300, B / 2), cerc(100)
    from shapely import affinity
    from shapely.ops import unary_union

    def st(k, x):
        g = [affinity.translate(inel, i * PAS, 0) for i in range(1, min(k, 3))] + x
        return plasa(affinity.translate(fasie.difference(unary_union(g)) if g else fasie, -PAS, 0))
    a1, a2 = (math.degrees(math.acos(2 * q / H - 1)) for q in (5.2, 3.2))
    sim = dict(v=1, nume="Saiba 100 / 40", s=S, cursa=H, ritm=30, forta_presa=250.0, piese_cursa=1, zero=0.0, zero_text="dupa PMS",
               piste={k: [[a, round(f(a), 4)] for a in A] for k, f in piste.items()},
               grupe=dict(Partea_superioara="sus", Desprinzator="desprinzator", Aruncator="aruncator"),
               banda=dict(z="banda", x="avans", coada=[-500, -B / 2, -299, B / 2],
                          stari=[dict(de=0.0, m=[st(k, []) for k in (1, 2, 3)]), dict(de=a1, m=[st(k, [cerc(40)]) for k in (1, 2, 3)]),
                                 dict(de=a2, m=[st(k, [inel]) for k in (1, 2, 3)])]),
               bucati=[dict(nume="saiba", piesa=True, de=a2, m=plasa(inel.difference(cerc(40))), cicluri=[dict(z="saiba"), dict(z="cade", x="avans")]),
                       dict(nume="deseu", piesa=False, de=a1, m=plasa(cerc(40)), cicluri=[dict(z="deseu"), dict(z="deseu1")])],
               podea=[zj, 120, 100], forta="forta",
               faze=[[0, "Saiba cade pe banda, apoi banda avanseaza."], [120, "Berbecul coboara."], [a1, "Taie gaura."], [a2, "Taie conturul."],
                     [180, "Berbecul urca, saiba ramane in inel."], [330, "Aruncatorul scoate saiba."]],
               sectiuni=[dict(nume="Prin axa, pe lungime", ax="y", la=0.0), dict(nume="Prin axa, pe latime", ax="x", la=0.0)])
    return dict(nume="Saiba_100_40", piese=piese, simulare=sim)


if __name__ == "__main__":
    with open(sys.argv[1] if len(sys.argv) > 1 else "model.json", "w", encoding="utf-8") as fh:
        json.dump(model(), fh)
