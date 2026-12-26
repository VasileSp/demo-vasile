"""Citirea desenelor DXF -> elemente 2D exacte (linii, arce, cercuri, spline), in mm.

Un element este un dict care se poate scrie direct in JSON:
  {"t": "L", "a": [x, y], "b": [x, y]}
  {"t": "A", "a": .., "b": .., "m": [mijlocul arcului], "c": [centru], "r": raza, "ccw": bool}
  {"t": "C", "c": [x, y], "r": raza}
  {"t": "S", "deg": grad, "P": [[x, y]..], "U": [noduri], "W": [ponderi] sau []}
plus "strat" si "aux" (True = se vede, dar nu intra in profile: axe, linii ascunse, constructie).
"""
import math
import os
from collections import Counter

import ezdxf
from ezdxf import recover
from ezdxf.math import BSpline, ConstructionEllipse, Vec3

UNIT_MM = {1: 25.4, 2: 304.8, 4: 1.0, 5: 10.0, 6: 1000.0}
UNIT_NUME = {1: "inch", 2: "picioare", 4: "mm", 5: "cm", 6: "m"}
STRATURI_AUX = {"AXE", "COTE", "CONSTRUCTIE", "TABEL", "TABEL_GAURI", "DEFPOINTS", "TEXT", "HASURA", "ASCUNS",
                "PUNCTE_FIXE", "SECTIUNE"}
LINII_AUX = ("CENTER", "HIDDEN", "PHANTOM", "DASHDOT", "AXE")
MIN_LUNG = 1e-6


def _xy(v):
    return [float(v[0]), float(v[1])]


def arc(c, r, a0, a1, ccw=True):
    """Arc din centru, raza si unghiuri [radiani], parcurs de la a0 la a1 in sensul dat."""
    t = (a1 - a0) % (2 * math.pi) if ccw else -((a0 - a1) % (2 * math.pi))
    p = lambda u: [c[0] + r * math.cos(u), c[1] + r * math.sin(u)]
    return {"t": "A", "a": p(a0), "b": p(a0 + t), "m": p(a0 + t / 2), "c": [c[0], c[1]], "r": r, "ccw": ccw}


def arc_unghi(el):
    """Unghiul cuprins de arc [radiani], pozitiv."""
    a = math.atan2(el["a"][1] - el["c"][1], el["a"][0] - el["c"][0])
    b = math.atan2(el["b"][1] - el["c"][1], el["b"][0] - el["c"][0])
    t = (b - a) if el["ccw"] else (a - b)
    t %= 2 * math.pi
    return t if t > 1e-9 else 2 * math.pi


def _spline(bs):
    if not bs.is_clamped:                       # spline "deschis" la capete: aproximare fina prin puncte
        pts = list(bs.flattening(0.002, segments=8))
        return [{"t": "L", "a": _xy(p), "b": _xy(q)} for p, q in zip(pts, pts[1:])]
    w = [float(x) for x in bs.weights()] if bs.is_rational else []
    return [{"t": "S", "deg": bs.degree, "P": [_xy(p) for p in bs.control_points],
             "U": [float(u) for u in bs.knots()], "W": w}]


def _convert(e):
    """Entitate DXF -> lista de elemente (coordonate WCS, proiectate pe XY) sau None daca nu e geometrie."""
    t = e.dxftype()
    if t == "LINE":
        return [{"t": "L", "a": _xy(e.dxf.start), "b": _xy(e.dxf.end)}]
    if t in ("CIRCLE", "ARC"):
        ex = Vec3(e.dxf.extrusion).normalize()
        if abs(abs(ex.z) - 1) > 1e-6:
            return _ellipse(ConstructionEllipse.from_arc(
                e.dxf.center, e.dxf.radius, e.dxf.extrusion,
                *((0, 360) if t == "CIRCLE" else (e.dxf.start_angle, e.dxf.end_angle))))
        c = e.ocs().to_wcs(Vec3(e.dxf.center))
        r = abs(float(e.dxf.radius))
        if r < MIN_LUNG:
            return []
        if t == "CIRCLE":
            return [{"t": "C", "c": _xy(c), "r": r}]
        a0, a1 = math.radians(e.dxf.start_angle), math.radians(e.dxf.end_angle)
        if (a1 - a0) % (2 * math.pi) < 1e-9:
            return [{"t": "C", "c": _xy(c), "r": r}]
        if ex.z < 0:                            # desen "in oglinda" (OCS cu Z in jos): x -> -x
            return [arc(_xy(c), r, math.pi - a0, math.pi - a1, ccw=False)]
        return [arc(_xy(c), r, a0, a1)]
    if t == "ELLIPSE":
        return _ellipse(e.construction_tool())
    if t == "SPLINE":
        return _spline(e.construction_tool())
    if t == "LWPOLYLINE" or (t == "POLYLINE" and (e.is_2d_polyline or e.is_3d_polyline)):
        out = []
        for v in e.virtual_entities():
            out += _convert(v) or []
        return out
    return None


def _ellipse(ce):
    return _spline(BSpline.from_ellipse(ce))


def _expand(ents, depth=0):
    """Desface blocurile (INSERT), inclusiv cele imbricate."""
    for e in ents:
        if e.dxftype() == "INSERT" and depth < 12:
            for ins in (e.multi_insert() if e.mcount > 1 else [e]):
                yield from _expand(ins.virtual_entities(), depth + 1)
        else:
            yield e


def _degenerat(el):
    return el["t"] == "L" and math.dist(el["a"], el["b"]) < MIN_LUNG


def _scale(el, k):
    f = lambda p: [p[0] * k, p[1] * k]
    for key in ("a", "b", "m", "c"):
        if key in el:
            el[key] = f(el[key])
    if "r" in el:
        el["r"] *= k
    if "P" in el:
        el["P"] = [f(p) for p in el["P"]]
    return el


def citeste(path, fara=()):
    """fara = straturile care nu se citesc. -> (elemente, info). info: {"unitati": text, "ignorate": {tip: numar}}."""
    try:
        doc = ezdxf.readfile(path)
    except ezdxf.DXFStructureError:
        doc, _aud = recover.readfile(path)
    # fara $INSUNITS in fisier ezdxf presupune metri; la desenele tehnice inseamna mm (ca in DXF Manager)
    with open(path, "rb") as fh:
        are = b"$INSUNITS" in fh.read(4_000_000)
    u = int(doc.header.get("$INSUNITS", 0)) if are else 0
    k = UNIT_MM.get(u, 1.0)
    els, ign = [], Counter()
    off = {ly.dxf.name.upper() for ly in doc.layers if ly.is_off() or ly.is_frozen()}
    ltype = {ly.dxf.name.upper(): str(ly.dxf.get("linetype", "")).upper() for ly in doc.layers}
    for e in _expand(doc.modelspace()):
        strat = str(e.dxf.get("layer", "0"))
        if strat.upper() in fara:
            continue
        if strat.upper() in off:
            ign["pe straturi oprite"] += 1
            continue
        try:
            res = _convert(e)
        except Exception:                       # o entitate stricata nu opreste importul; se raporteaza
            ign[e.dxftype() + " (eroare)"] += 1
            continue
        if res is None:
            ign[e.dxftype()] += 1
            continue
        lt = str(e.dxf.get("linetype", "BYLAYER")).upper()
        if lt in ("BYLAYER", ""):
            lt = ltype.get(strat.upper(), "")
        aux = strat.upper() in STRATURI_AUX or any(s in lt for s in LINII_AUX)
        for el in res:
            if _degenerat(el):
                continue
            if k != 1.0:
                _scale(el, k)
            el["strat"] = strat
            if aux:
                el["aux"] = True
            els.append(el)
    nume = UNIT_NUME.get(u, "mm (nespecificat in fisier)")
    return els, {"unitati": nume, "ignorate": dict(ign), "cale": os.path.abspath(path)}
