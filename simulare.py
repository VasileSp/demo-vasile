# -*- coding: utf-8 -*-
"""Stanta Studio - datele simularii 3D: banda dupa fiecare cursa, deseurile si piesele, retinerea in gura activa.

Coordonatele stantei (axa presei = 0,0; z = 0 fata de sus a placii de baza inferioare, stanta inchisa). Miscarea o face
fereastra care le arata (freecad_wb/Stante/stante_sim.py): deseul taiat ramane in latimea de taiere h, sub poanson,
urmatoarele il imping cu cate o grosime s si cade cand a iesit cu totul din portiunea dreapta."""
import math

import shapely
from shapely import affinity
from shapely.geometry import box
from shapely.ops import unary_union

import stanta_calc as sc


def plasa(G, tol=0.02):
    """Poligon shapely -> varfuri, triunghiuri si contururi (indici), pentru extrudare."""
    v, idx, tri, rings = [], {}, [], []

    def nod(q):
        q = (round(q[0], 3), round(q[1], 3))
        if q not in idx:
            idx[q] = len(v)
            v.append(q)
        return idx[q]
    G = G.simplify(tol)
    for P in getattr(G, "geoms", [G]):
        if P.geom_type != "Polygon" or P.is_empty or P.area < 1e-4:
            continue
        for t in shapely.constrained_delaunay_triangles(P).geoms:
            tri.append([nod(q) for q in shapely.normalize(t).exterior.coords[:3]])
        for r in [P.exterior] + list(P.interiors):
            rings.append([nod(q) for q in r.coords[:-1]])
    return dict(v=v, t=tri, r=rings)


def decupaje(res):
    """Ce iese la fiecare operatie (in coordonatele postului 1): conturul taiat fara ce s-a taiat inainte."""
    p, B, kw = res["p"], res["B"], res["kw"]
    reg = {o["id"]: box(-p / 2, B - kw, p / 2, B) if o["kind"] == "cutit" else sc.segs_poly(o["cut"]) for o in res["ops"]}
    out = {}
    for o in res["ops"]:
        P = reg[o["id"]]
        old = [reg[q["id"]] for q in res["ops"] if q is not o and q["step"] <= o["step"] and
               (q["step"] < o["step"] or reg[q["id"]].area < P.area) and reg[q["id"]].intersects(P)]
        out[o["id"]] = P.difference(unary_union(old)) if old else P
    return out


def date_sim(res):
    """Tot ce trebuie simularii (serializabil JSON)."""
    con, prm = res["con"], res["prm"]
    s, p, (cx, cy) = prm["s"], res["p"], res["cp"]
    comb, blank = bool(res["comb"]), bool(res["blank"])
    X = con["BX"]
    fata = con["Z"]["pm" if comb else "pt"][1]
    xl, xr = -X - 1.5 * p - 40, X + p
    win = box(xl, -1e5, xr, 1e5)
    nr = 1 if blank else math.ceil((xr + cx + res["W"] / 2 + res["a"]) / p) + 1       # de aici banda arata la fel

    def banda(n, cut):
        S = affinity.translate(sc.sim_strip(res, n, 1.0, cut), -cx, -cy)
        return plasa(S if blank else S.intersection(win))
    ret = res["ret"]
    D = decupaje(res)
    ops = []
    for o in res["ops"]:
        r = ret["ops"].get(o["id"])
        G = affinity.translate(D[o["id"]], (o["step"] - 1) * p - cx, -cy)
        ops.append(dict(id=o["id"], name=o["name"], step=o["step"], piesa=o["kind"] in ("dec", "deci"), sus=r is None,
                        F=o["F"], F1=r["F1"] if r else 0.0, m=plasa(G)))
    hi = con["Cmax"] or 40.0
    A = max(con["Cmin"] + 4.0, min(hi, 40.0))
    y0, y1 = -cy, res["B"] - cy
    return dict(s=s, e=ret["e"], h=ret["h"], n=ret["n"], fata=fata, A=A, p=p, comb=comb, blank=blank, X=X, Y=con["BY"],
                Hbi=con["Hbi"], ops=ops, nst=res["nst"], B=res["B"], W=res["W"],
                coada=None if blank else [xl, y0, xl + p + 1, y1], F=res["F"], Fe=res["Fe"], Fpresa=res["Fpresa"],
                banda=[banda(1, False)] + [banda(k, True) for k in range(1, nr + 1)])
