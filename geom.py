"""Geometrie pe lanturi exacte (linii + arce) pentru Stanta Studio - independenta de DXF Manager.

Un element (seg) este un dict:  {"k": "L", "s": (x, y), "e": (x, y)}  sau
                                {"k": "A", "s": .., "e": .., "c": (cx, cy), "R": r, "ccw": bool}.
Un lant inchis = lista de elemente legate cap la cap.
"""
import os
import math

import numpy as np
import ezdxf
from ezdxf import recover

# straturile care nu fac parte din conturul piesei (cote, axe, texte, desene ajutatoare)
NON_PROFILE_LAYERS = {"COTE", "CONSTRUCTIE", "TABEL", "TABEL_GAURI", "DEFPOINTS", "AXE", "FILET", "PUNCTE_FIXE",
                      "SECTIUNE", "BRIDE", "TEXT", "HASURA", "ASCUNS"}
GEOM_TYPES = ("LINE", "ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE", "SPLINE", "ELLIPSE")
JOIN_TOL = 1e-3           # capete la cel mult atat sunt considerate legate [mm]


# ============================================================ elemente
def arc_theta(g):
    """Unghiul parcurs de arc (radiani, 0 < t <= 2 pi)."""
    a = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
    b = math.atan2(g["e"][1] - g["c"][1], g["e"][0] - g["c"][0])
    t = (b - a) % (2 * math.pi) if g["ccw"] else (a - b) % (2 * math.pi)
    return t if t > 1e-12 else 2 * math.pi


def seg_rev(g):
    h = {"k": g["k"], "s": g["e"], "e": g["s"]}
    if g["k"] == "A":
        h.update(c=g["c"], R=g["R"], ccw=not g["ccw"])
    return h


def circle_segs(c, R):
    """Cerc -> doua semicercuri CCW (lant inchis)."""
    c = (float(c[0]), float(c[1]))
    a, b = (c[0] + R, c[1]), (c[0] - R, c[1])
    return [{"k": "A", "s": a, "e": b, "c": c, "R": R, "ccw": True},
            {"k": "A", "s": b, "e": a, "c": c, "R": R, "ccw": True}]


def chain_area(segs):
    """Aria cu semn (CCW > 0) a lantului inchis; arcele contribuie cu segmentul lor de cerc."""
    A = 0.0
    for g in segs:
        (x1, y1), (x2, y2) = g["s"], g["e"]
        A += x1 * y2 - x2 * y1
    A /= 2
    if segs[-1]["e"] != segs[0]["s"]:
        (x1, y1), (x2, y2) = segs[-1]["e"], segs[0]["s"]
        A += (x1 * y2 - x2 * y1) / 2
    for g in segs:
        if g["k"] == "A":
            t = arc_theta(g)
            A += (1 if g["ccw"] else -1) * g["R"] ** 2 / 2 * (t - math.sin(t))
    return A


def _xsect(g1, g2):
    """Intersectia a doua curbe infinite: ('l', punct, directie) sau ('c', centru, raza)."""
    if g1[0] == "c" and g2[0] == "l":
        g1, g2 = g2, g1
    if g1[0] == "l" and g2[0] == "l":
        p, u, q, v = np.array(g1[1]), np.array(g1[2]), np.array(g2[1]), np.array(g2[2])
        den = u[0] * v[1] - u[1] * v[0]
        if abs(den) < 1e-14:
            return []
        w = q - p
        t = (w[0] * v[1] - w[1] * v[0]) / den
        return [p + u * t]
    if g1[0] == "l":
        p, u, c, R = np.array(g1[1], float), np.array(g1[2], float), np.array(g2[1], float), g2[2]
        u = u / (float(np.hypot(*u)) or 1.0)
        f = p - c
        b = float(np.dot(f, u))
        h = float(np.hypot(*(f - b * u)))
        tol = 1e-7 * max(1.0, R)
        if h > R + tol:
            return []
        if abs(h - R) <= tol:
            return [p - u * b]
        s = math.sqrt(max(R * R - h * h, 0.0))
        return [p + u * (-b - s), p + u * (-b + s)]
    (x0, y0), r0, (x1, y1), r1 = g1[1], g1[2], g2[1], g2[2]
    d = math.hypot(x1 - x0, y1 - y0)
    tl = 1e-7 * max(1.0, r0, r1)
    if d < 1e-12 or d > r0 + r1 + tl or d < abs(r0 - r1) - tl:
        return []
    a = (r0 * r0 - r1 * r1 + d * d) / (2 * d)
    h = math.sqrt(max(r0 * r0 - a * a, 0.0))
    xm, ym = x0 + a * (x1 - x0) / d, y0 + a * (y1 - y0) / d
    return [np.array((xm + h * (y1 - y0) / d, ym - h * (x1 - x0) / d)),
            np.array((xm - h * (y1 - y0) / d, ym + h * (x1 - x0) / d))]


def offset_chain(segs, closed, d):
    """Offset exact al lantului: d > 0 = spre exterior, d < 0 = spre interior.
    -> lista de elemente noi sau mesaj de eroare (text)."""
    A = chain_area(segs)
    scale = max(max(abs(v) for g in segs for q in (g["s"], g["e"]) for v in q), 1.0)
    if abs(A) > 1e-9 * scale * scale:
        delta = -d if A > 0 else d
    else:
        (x1, y1), (x2, y2) = segs[0]["s"], segs[0]["e"]
        L = math.hypot(x2 - x1, y2 - y1) or 1.0
        nl = (-(y2 - y1) / L, (x2 - x1) / L)
        up = nl[1] > 1e-12 or (abs(nl[1]) <= 1e-12 and nl[0] > 0)
        delta = d if up else -d
    new, collapsed = [], 0
    for g in segs:
        if g["k"] == "L":
            (x1, y1), (x2, y2) = g["s"], g["e"]
            L = math.hypot(x2 - x1, y2 - y1)
            if L < 1e-12:
                continue
            n = (-(y2 - y1) / L * delta, (x2 - x1) / L * delta)
            new.append({"k": "L", "s": (x1 + n[0], y1 + n[1]), "e": (x2 + n[0], y2 + n[1]),
                        "o": g, "V0": g["s"], "V1": g["e"]})
        else:
            R2 = g["R"] - delta if g["ccw"] else g["R"] + delta
            if R2 <= 1e-9:
                collapsed += 1
                continue
            c = g["c"]
            f = lambda q, c=c, g=g, R2=R2: (c[0] + (q[0] - c[0]) * R2 / g["R"], c[1] + (q[1] - c[1]) * R2 / g["R"])
            new.append({"k": "A", "s": f(g["s"]), "e": f(g["e"]), "c": c, "R": R2, "ccw": g["ccw"],
                        "o": g, "V0": g["s"], "V1": g["e"], "t0": arc_theta(g)})
    if not new:
        return ("distanta prea mare: toate arcele conturului ar disparea" if collapsed
                else "conturul nu are elemente")
    geo = lambda g: ("l", g["s"], np.subtract(g["e"], g["s"]) / max(math.dist(g["s"], g["e"]), 1e-300)) \
        if g["k"] == "L" else ("c", g["c"], g["R"])
    joins = range(len(new)) if closed else range(len(new) - 1)
    extra = {}
    for i in joins:
        a, b = new[i], new[(i + 1) % len(new)]
        if math.dist(a["e"], b["s"]) < 1e-9:
            continue
        V = a["V1"]
        xs = _xsect(geo(a), geo(b))
        if xs:
            X = min(xs, key=lambda q: math.dist(q, V))
            if math.dist(X, V) <= abs(d) * 50 + 1e-9:
                a["e"] = b["s"] = (float(X[0]), float(X[1]))
                continue
        ccw = (a["e"][0] - V[0]) * (b["s"][1] - V[1]) - (a["e"][1] - V[1]) * (b["s"][0] - V[0]) > 0
        extra[i] = {"k": "A", "s": a["e"], "e": b["s"], "c": tuple(V), "R": abs(delta), "ccw": ccw}
    out = []
    for i, g in enumerate(new):
        if g["k"] == "L":
            o = g["o"]
            if np.dot(np.subtract(g["e"], g["s"]), np.subtract(o["e"], o["s"])) <= 1e-12:
                return "distanta prea mare: o latura a conturului ar disparea sau s-ar intoarce"
        else:
            if arc_theta(g) - g["t0"] > math.pi + 1e-9 or arc_theta(g) < 1e-9:
                return "distanta prea mare: un arc al conturului ar disparea"
        out.append(g)
        if i in extra:
            out.append(extra[i])
    return out


def cut_center(segs):
    """Centrul de greutate al muchiilor (ponderat cu lungimea) -> (x, y, L) sau None."""
    sx = sy = sl = 0.0
    for g in segs:
        if g["k"] == "L":
            l = math.dist(g["s"], g["e"])
            mx, my = (g["s"][0] + g["e"][0]) / 2, (g["s"][1] + g["e"][1]) / 2
        else:
            th = arc_theta(g)
            l = g["R"] * th
            a0 = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
            m = a0 + (th / 2 if g["ccw"] else -th / 2)
            k = g["R"] * math.sin(th / 2) / (th / 2)
            if th >= 2 * math.pi - 1e-9:
                k = 0.0
            mx, my = g["c"][0] + k * math.cos(m), g["c"][1] + k * math.sin(m)
        sx += l * mx
        sy += l * my
        sl += l
    return (sx / sl, sy / sl, sl) if sl > 1e-12 else None


# ============================================================ DXF
def read_dxf(path):
    try:
        doc = ezdxf.readfile(path)
    except ezdxf.DXFStructureError:
        doc, _aud = recover.readfile(path)
    return doc


def new_doc():
    doc = ezdxf.new("R2010", setup=True)
    doc.units = 4
    if "EZDXF" not in doc.dimstyles:
        ezdxf.setup_dimstyles(doc)
    doc.dimstyles.get("EZDXF").dxf.discard("dimrnd")
    if "COTE" not in doc.layers:
        doc.layers.add("COTE", color=1)
    return doc


def dim_override(h=3.5, dec=7, strip_zeros=False):
    """Parametri de cota: valoare reala (dimlfac=1), sageti pline, text deasupra liniei, virgula zecimala."""
    return {"dimlfac": 1.0, "dimscale": 1.0, "dimtxt": h, "dimasz": h, "dimexe": h * 0.5,
            "dimexo": h * 0.5, "dimgap": h * 0.25, "dimdec": dec, "dimtad": 1,
            "dimzin": 8 if strip_zeros else 0,
            "dimadec": min(dec, 4), "dimazin": 2 if strip_zeros else 0, "dimaunit": 0,
            "dimtsz": 0.0, "dimblk": "", "dimblk1": "", "dimblk2": "", "dimsah": 0,
            "dimdsep": ord(","), "dimclrd": 0, "dimclre": 0, "dimclrt": 0}


def is_profile_entity(e):
    return e.dxftype() in GEOM_TYPES and e.dxf.get("layer", "0").upper() not in NON_PROFILE_LAYERS


def _arc_seg(c, R, a1, a2):
    """Arc CCW de la a1 la a2 (grade)."""
    s = (c[0] + R * math.cos(math.radians(a1)), c[1] + R * math.sin(math.radians(a1)))
    e = (c[0] + R * math.cos(math.radians(a2)), c[1] + R * math.sin(math.radians(a2)))
    return {"k": "A", "s": s, "e": e, "c": (float(c[0]), float(c[1])), "R": float(R), "ccw": True}


def entity_segs(e):
    """Entitate DXF -> (elemente deschise, lanturi inchise gata facute)."""
    t = e.dxftype()
    if t == "LINE":
        s, n = e.dxf.start, e.dxf.end
        if math.dist((s.x, s.y), (n.x, n.y)) < 1e-9:
            return [], []
        return [{"k": "L", "s": (s.x, s.y), "e": (n.x, n.y)}], []
    if t == "CIRCLE":
        c = e.dxf.center
        return [], [circle_segs((c.x, c.y), e.dxf.radius)]
    if t == "ARC":
        c = e.dxf.center
        a1, a2 = e.dxf.start_angle % 360, e.dxf.end_angle % 360
        if abs((a2 - a1) % 360) < 1e-9:
            return [], [circle_segs((c.x, c.y), e.dxf.radius)]
        return [_arc_seg((c.x, c.y), e.dxf.radius, a1, a2)], []
    if t in ("LWPOLYLINE", "POLYLINE"):
        out = []
        for v in e.virtual_entities():
            o, cl = entity_segs(v)
            out += o
            if cl:
                out += cl[0]
        return out, []
    if t in ("SPLINE", "ELLIPSE"):
        from ezdxf import path as ezpath
        pts = [(q.x, q.y) for q in ezpath.make_path(e).flattening(0.002)]
        return [{"k": "L", "s": pts[i], "e": pts[i + 1]} for i in range(len(pts) - 1)
                if math.dist(pts[i], pts[i + 1]) > 1e-9], []
    return [], []


def chains_from_segs(segs, tol=JOIN_TOL):
    """Leaga elementele cap la cap -> (lanturi inchise, numarul de capete libere ramase)."""
    def key(q):
        return (round(q[0] / tol), round(q[1] / tol))
    nodes = {}
    for i, g in enumerate(segs):
        for end, q in (("s", g["s"]), ("e", g["e"])):
            k = key(q)
            nodes.setdefault(k, []).append((i, end))

    def near(q):
        kx, ky = key(q)
        out = []
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                out += nodes.get((kx + dx, ky + dy), [])
        return out
    used = [False] * len(segs)
    closed, free = [], 0
    for i0 in range(len(segs)):
        if used[i0]:
            continue
        used[i0] = True
        ch = [dict(segs[i0])]
        start = ch[0]["s"]
        while True:
            cur = ch[-1]["e"]
            if math.dist(cur, start) <= tol and len(ch) > 1:
                break
            nxt = None
            for j, end in near(cur):
                if not used[j] and math.dist(segs[j][end], cur) <= tol:
                    nxt = (j, end)
                    break
            if nxt is None:
                break
            j, end = nxt
            used[j] = True
            g = dict(segs[j]) if end == "s" else seg_rev(segs[j])
            g["s"] = cur
            ch.append(g)
        if math.dist(ch[-1]["e"], start) <= tol and (len(ch) > 1 or ch[0]["k"] == "A"):
            ch[-1]["e"] = start
            closed.append(ch)
        else:
            free += 2
    return closed, free


def contours_from_doc(doc):
    """Toate contururile inchise ale desenului (spatiul model; blocurile sunt descompuse)."""
    from ezdxf import disassemble
    opened, closed = [], []
    for e in disassemble.recursive_decompose(doc.modelspace()):
        try:
            if not is_profile_entity(e):
                continue
            o, c = entity_segs(e)
        except Exception:
            continue
        opened += o
        closed += c
    ch, free = chains_from_segs(opened)
    return closed + ch, free


# ============================================================ fonturi PDF (fara diacritice, dar cu Ø)
def register_fonts():
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "RO" in pdfmetrics.getRegisteredFontNames():
        return "RO", "RO-B"
    fdir = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
    for reg, bold in (("arial.ttf", "arialbd.ttf"), ("calibri.ttf", "calibrib.ttf"),
                      ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")):
        if os.path.exists(os.path.join(fdir, reg)):
            pdfmetrics.registerFont(TTFont("RO", os.path.join(fdir, reg)))
            bp = os.path.join(fdir, bold)
            pdfmetrics.registerFont(TTFont("RO-B", bp if os.path.exists(bp) else os.path.join(fdir, reg)))
            return "RO", "RO-B"
    return "Helvetica", "Helvetica-Bold"
