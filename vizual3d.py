"""Stanta Studio - modelul 3D al stantei (pyvista) si simularea cursei.

Coordonatele: X, Y = planul placilor cu originea in axa presei (centrul de presiune), Z = in sus, z = 0 = fata de sus
a placii de baza inferioare, stanta INCHISA (punctul mort inferior) ca in sectiunea de ansamblu.
Partea de SUS (placa de baza superioara, placa de presiune, portpoansonul, poansoanele; la combinata si matrita +
aruncatorul) se ridica cu `lift` in simulare.
"""
import math

import numpy as np
import pyvista as pv
import shapely
from shapely import affinity
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union

import stanta_calc as sc

COL = {"baza": "#5b6670", "activa": "#b8c2cc", "ghidare": "#8fa3b5", "rigla": "#7c8a96", "presiune": "#9aa7b3",
       "poanson": "#e0a63a", "coloana": "#dfe6ec", "bucsa": "#c9a227", "banda": "#c8ccd2", "piesa": "#3fa34d",
       "piesa2": "#2b8fc4", "aruncator": "#d07a52", "desprinz": "#8e9b6a", "surub": "#3b3f45",
       "stift": "#c7ccd1", "arc": "#c0392b", "tija": "#a0a8b0", "stiftej": "#e8d36a"}
UPPER_PROG = {"bs", "pr", "pp"}
UPPER_COMB = {"bs", "pr", "pp", "m", "ej"}


# ============================================================ solide din poligoane
def prism(G, z0, z1):
    """Poligon / multipoligon shapely (cu goluri) extrudat intre z0 si z1 -> pv.PolyData (triunghiuri)."""
    polys = [g for g in getattr(G, "geoms", [G]) if g.geom_type == "Polygon" and not g.is_empty]
    pts, faces = [], []
    for P in polys:
        tri = shapely.constrained_delaunay_triangles(P)
        for t in getattr(tri, "geoms", []):
            c = np.asarray(t.exterior.coords)[:3]
            n = len(pts)
            for z in (z0, z1):
                pts.extend([(x, y, z) for x, y in c])
            faces += [3, n, n + 2, n + 1, 3, n + 3, n + 4, n + 5]
        for ring in [P.exterior] + list(P.interiors):
            c = np.asarray(ring.coords)
            m = len(c) - 1
            if m < 2:
                continue
            n = len(pts)
            pts.extend([(x, y, z0) for x, y in c[:-1]])
            pts.extend([(x, y, z1) for x, y in c[:-1]])
            for i in range(m):
                k = (i + 1) % m
                faces += [4, n + i, n + k, n + m + k, n + m + i]
    if not pts:
        return None
    return pv.PolyData(np.asarray(pts, float), np.asarray(faces))


def cylinder(x, y, d, z0, z1, res=40):
    return pv.Cylinder(center=(x, y, (z0 + z1) / 2), direction=(0, 0, 1), radius=d / 2, height=z1 - z0,
                       resolution=res, capping=True)


def _seg_poly(segs):
    return sc.segs_poly(segs)


# ============================================================ ansamblul
def assembly(res):
    """Piesele 3D ale stantei calculate -> lista dict(name, key, mesh, color, upper, kind, opacity)."""
    con = res.get("con")
    if not con:
        return []
    comb = res.get("comb")
    upper = UPPER_COMB if comb else UPPER_PROG
    out = []
    colmap = {"bi": "baza", "bs": "baza", "pt": "activa", "m": "activa", "pm": "activa", "pg": "ghidare",
              "rg": "rigla", "pr": "presiune", "pp": "ghidare", "ds": "desprinz", "ej": "aruncator"}
    for pl in con["plates"]:
        z0, z1 = pl["z"]
        if pl["key"] == "ej":                       # aruncatorul: corp in matrita + guler deasupra
            body = _seg_poly(pl["outlines"][0])
            col_ = _seg_poly(pl["outlines"][1])
            holes = unary_union([_seg_poly(sg) for sg, _l, _t in pl["items"]])
            zm0, zm1 = con["Z"]["m"]
            for G, a, b in ((body.difference(holes), zm0 + 1.5, zm1), (col_.difference(holes), zm1, zm1 + 6.0)):
                m = prism(G, a, b)
                if m is not None:
                    out.append(dict(name=pl["title"], key="ej", mesh=m, color=COL["aruncator"], upper=True,
                                    kind="placa"))
            continue
        shape = unary_union([_seg_poly(sg) for sg in pl["outlines"]])
        cut = [_seg_poly(sg) for sg, lay, _lt in pl["items"] if lay == "DESCHIDERI"]
        for f in pl["feats"]:
            if f["kind"] in ("thru", "tap", "dowel", "col", "bush", "cb"):
                cut.append(Point(f["x"], f["y"]).buffer(f["d"] / 2, quad_segs=10))
        G = shape.difference(unary_union(cut)) if cut else shape
        m = prism(G, z0, z1)
        if m is None:
            continue
        # lamajele suruburilor (fata de sus): un inel mai mic, doar vizual
        out.append(dict(name=pl["title"], key=pl["key"], mesh=m, color=COL[colmap.get(sc.bkey(pl), "baza")],
                        upper=pl["key"] in upper, kind="placa"))
    zpp1 = con["Z"]["pp"][1]
    for pu in con["punches"]:
        m = prism(pu["poly"], zpp1 - con["Lp"], zpp1)
        if m is not None:
            out.append(dict(name="Poanson " + pu["op"]["id"], key="pu", mesh=m, color=COL["poanson"], upper=True,
                            kind="poanson", op=pu["op"]["id"]))
    # piloti (in placa de ghidare / portpoanson, pe pozitia decuparii)
    p, cx, cy = res["p"], res["cp"][0], res["cp"][1]
    for pl_ in res["pilots"]:
        x = pl_["c"][0] + (res["dec_step"] - 1) * p - cx
        y = pl_["c"][1] - cy
        out.append(dict(name="Pilot", key="pil", mesh=cylinder(x, y, pl_["d"], zpp1 - con["Lp"] - 1.5, zpp1),
                        color="#ff8c2a", upper=True, kind="poanson"))
    out += hardware(res)
    zb0, zb1 = con["Z"]["bs"]
    for c_ in con["cols"]:
        out.append(dict(name=f"Coloana Ø{sc.fnum(c_['d'])}", key="col",
                        mesh=cylinder(c_["x"], c_["y"], c_["d"], -con["Hbi"], -con["Hbi"] + c_["L"]),
                        color=COL["coloana"], upper=False, kind="coloana"))
        ring = Point(c_["x"], c_["y"]).buffer(c_["D"] / 2, quad_segs=16).difference(
            Point(c_["x"], c_["y"]).buffer(c_["d"] / 2, quad_segs=16))
        m = prism(ring, zb0 - 25, zb1)
        if m is not None:
            out.append(dict(name="Bucsa", key="bush", mesh=m, color=COL["bucsa"], upper=True, kind="coloana"))
    return out


def _tube(x, y, D, d, z0, z1):
    ring = Point(x, y).buffer(D / 2, quad_segs=12).difference(Point(x, y).buffer(d / 2, quad_segs=12))
    return prism(ring, z0, z1)


def hardware(res):
    """Elementele de asamblare (suruburi, stifturi, arcuri, suruburi cu umar, tije, aruncatoarele cu arc)."""
    con = res["con"]
    comb = res.get("comb")
    zsplit = con["Z"]["m"][0] if comb else con["Z"]["pg"][1] + 1.0      # deasupra = partea mobila
    out = []

    def add(name, m, col, z):
        if m is not None:
            out.append(dict(name=name, key="hw", mesh=m, color=COL[col], upper=z > zsplit, kind="asamblare"))

    for h in con.get("hw", []):
        x, y, t = h["x"], h["y"], h["t"]
        if t == "screw":
            M, L, zh = h["M"], h["L"], h["zh"]
            dk = sc.HEAD_DK.get(M, 1.6 * M)
            sg = 1 if h["up"] else -1                    # sg = +1: capul deasupra, tija in jos
            head = cylinder(x, y, dk, *sorted((zh, zh + sg * M)), res=24)
            shank = cylinder(x, y, M, *sorted((zh, zh - sg * L)), res=20)
            add(f"Surub M{M} x {L}", head.merge(shank), "surub", zh)
        elif t == "dowel":
            add(f"Stift Ø{sc.fnum(h['d'])} x {h['L']}", cylinder(x, y, h["d"], h["z0"], h["z0"] + h["L"], res=20),
                "stift", h["z0"] + h["L"] / 2)
        elif t == "spring":
            d = h["d"]
            add("Arc", _tube(x, y, d, d * 0.62, h["z0"], h["z1"]), "arc", (h["z0"] + h["z1"]) / 2)
        elif t == "shoulder":
            M, zh = h["M"], h["zh"]
            m = cylinder(x, y, sc.HEAD_DK.get(M, 1.6 * M), zh - M, zh, res=24).merge(
                cylinder(x, y, M + 2, zh, h["z1"], res=20)).merge(cylinder(x, y, M, h["z1"], h["z1"] + 1.5 * M, res=20))
            add(f"Surub cu umar M{M}", m, "surub", zh)
        elif t == "rod":
            add(f"Tija de aruncare Ø{sc.fnum(h['d'])}", cylinder(x, y, h["d"], h["z0"], h["z1"], res=20), "tija",
                h["z1"])
        elif t == "ejpin":
            m = cylinder(x, y, h["d"], h["z0"], h["z1"] - 3, res=16).merge(
                cylinder(x, y, h["d"] + 2, h["z1"] - 3, h["z1"], res=16))
            add(f"Aruncator cu arc Ø{sc.fnum(h['d'])}", m, "stiftej", h["z1"])
    return out


def strip_z(res):
    """Cota fetei de jos a benzii (stanta inchisa)."""
    con = res["con"]
    if res.get("comb"):
        return con["Z"]["m"][0] - res["prm"]["s"]
    return con["Z"]["pt"][1]


def strip_mesh(res, n, cut=True):
    """Banda (sau semifabricatul) dupa cursa n, in coordonatele stantei (feed = 1)."""
    S = sc.sim_strip(res, n, 1.0, cut)
    S = affinity.translate(S, -res["cp"][0], -res["cp"][1])
    lim = box(-3 * res["PLx"], -1e4, 3 * res["PLx"], 1e4)
    S = S.intersection(lim)
    z = strip_z(res)
    return prism(S, z, z + res["prm"]["s"])


def product_meshes(res):
    """Piesa principala (si piesele interioare) gata decupate, pe pozitia de decupare, pe banda."""
    p = res["p"]
    cx, cy = res["cp"]
    z = strip_z(res)
    s = res["prm"]["s"]
    P = sc.segs_poly(res["outer"])
    for h in res["holes"]:
        P = P.difference(sc.segs_poly(h))
    P = affinity.translate(P, (res["dec_step"] - 1) * p - cx, -cy)
    out = [("piesa", prism(P, z, z + s), COL["piesa"])]
    for ip in res.get("inner", []):
        Q = sc.segs_poly(ip["outer"])
        for h in ip["holes"]:
            Q = Q.difference(sc.segs_poly(h))
        st = max([o["step"] for o in res["ops"] if o["kind"] == "deci"] or [1])
        Q = affinity.translate(Q, (st - 1) * p - cx, -cy)
        out.append(("piesa interioara", prism(Q, z, z + s), COL["piesa2"]))
    return out


def open_lift(res):
    """Cat se ridica partea de sus in simulare (cursa de lucru vizuala)."""
    con = res["con"]
    s = res["prm"]["s"]
    lo = con["Cmin"] + 4
    hi = con["Cmax"] if con.get("Cmax") else 40.0
    return max(min(max(lo, 12.0 + s), hi), 6.0)


def cycle(u):
    """Faza ciclului u in [0, 1): -> (feed 0..1, lift_fraction 0..1 (1 = sus), drop 0..1, cut bool)."""
    if u < 0.30:                                      # avansul benzii, sus
        return u / 0.30, 1.0, 0.0, False
    if u < 0.55:                                      # coborare
        f = (u - 0.30) / 0.25
        return 1.0, 0.5 * (1 + math.cos(math.pi * f)), 0.0, False
    if u < 0.62:                                      # punctul mort inferior: taiere
        return 1.0, 0.0, 0.0, True
    f = (u - 0.62) / 0.38                             # ridicare + caderea piesei
    return 1.0, 0.5 * (1 - math.cos(math.pi * f)), f, True
