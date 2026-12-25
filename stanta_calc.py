"""Stanta Studio - nucleul de calcul: stante progresive / combinate de DECUPARE PLANA (perforare, crestare,
decupare), inclusiv tole de motoare si transformatoare.

Desenul de PRODUS (DXF) este punctul de pornire. Programul recunoaste singur operatiile:
  - perforari rotunde si profilate (gaurile piesei);
  - CRESTATURI: un contur format dintr-un cerc de baza + crestaturi (alezajul statorului cu crestaturi, exteriorul
    rotorului cu crestaturi deschise) se imparte in poansoane de crestat + cercul de baza taiat dupa ele;
  - piese INTERIOARE (o piesa intr-o gaura, ex. rotorul in alezajul statorului): gaurile ei, apoi decuparea ei,
    apoi alezajul in care sta;
  - decuparea conturului exterior (la sfarsit).
Apoi alege numarul MINIM de pasi (perete minim intre deschiderile placii taietoare, ordinea tehnologica) si, dintre
solutiile cu acelasi numar de pasi, pe cea cu placa cea mai scurta in jurul axei presei (forte echilibrate).
Calculeaza jocul z = k% x s (dupa material si grosime), fortele, centrul de presiune, banda si constructia completa
(placi, coloane, suruburi, stifturi, degajare, poansoane) cu desene DXF si fisa PDF.
"""
import os
import sys
import math
import re
import datetime

import numpy as np

import geom
import rigiditate

MAX_STEPS = 12
# materiale: (denumire, tau_f rezistenta la forfecare [N/mm2], densitate [kg/dm3], jocul TOTAL in % din grosime)
# - valori orientative; jocul pe parte = jumatate (ex. tabla electrotehnica 0,5 mm: 10% -> z 0,05, 0,025 pe parte)
MATERIALE = [
    ("OL37 / S235 (otel moale)", 300.0, 7.85, 8.0),
    ("OL52 / S355", 400.0, 7.85, 10.0),
    ("DC01 - DC04 (tabla pentru ambutisare)", 260.0, 7.85, 7.0),
    ("C45 recopt", 450.0, 7.85, 12.0),
    ("Inox X5CrNi18-10 (304)", 480.0, 7.90, 10.0),
    ("Tabla electrotehnica (M400-50)", 360.0, 7.65, 10.0),
    ("Aluminiu moale (Al 99,5)", 70.0, 2.70, 5.0),
    ("AlMg3 semidur", 160.0, 2.66, 7.0),
    ("Alama CuZn37", 260.0, 8.44, 6.0),
    ("Cupru moale", 180.0, 8.93, 5.0),
]
ZP_ALT = 8.0                    # jocul total implicit [% din s] pentru "Alt material"
HD_PRACTIC = 30.0               # grosimea uzuala a placilor active (placa taietoare / matrita) in atelier [mm]
ALT_MATERIAL = "Alt material (tau_f scris de mana)"
# punti orientative dupa grosime: (s maxim, a = intre piese, b = lateral)
PUNTI = [(0.5, 0.8, 1.0), (1.0, 1.0, 1.2), (1.5, 1.2, 1.5), (2.0, 1.5, 1.8), (3.0, 2.0, 2.5),
         (4.0, 2.5, 3.0), (6.0, 3.0, 3.5)]
PLATE_STD = [12, 15, 18, 20, 22, 25, 28, 30, 32, 35, 40, 45, 50, 55, 60]
SIGMA_PUNCH = 1800.0            # efortul admisibil la compresiune al poansonului calit [N/mm2]
PRESS_K = 1.3                   # rezerva pentru forta presei
EJECT_GAP = 0.1                 # aruncatorul stantei combinate: mai mic cu atat (pe parte) decat deschiderea matritei


MANUAL_NAME = "Manual_Stanta_Studio.pdf"
# stanta cu 1 post: presa automata cu banda (piesa ramane in matrita, tijele de ejectie -> aruncator -> transportor)
# sau presa manuala (semifabricat individual pe 3 stifturi, piesa scoasa manual, aruncator elastic)
PRESE = ["Automata, cu banda (Mossini 300 / 500)", "Manuala, semifabricat individual"]


# ============================================================ numere
def fnum(v, d=2):
    """Numar afisat cu virgula, fara zerouri la coada: 12,5 / 3 / 0,35."""
    t = f"{v:.{d}f}"
    if "." in t:
        t = t.rstrip("0").rstrip(".")
    return "0" if t in ("-0", "") else t.replace(".", ",")


def pnum(t, name="valoare"):
    """Text -> numar (accepta virgula); ridica ValueError cu mesaj."""
    try:
        return float(str(t).strip().replace(",", "."))
    except ValueError:
        raise ValueError(f"{name}: '{t}' nu este un numar.")


def material(name):
    for m in MATERIALE:
        if m[0] == name:
            return m
    return None


def punti_auto(s):
    for smax, a, b in PUNTI:
        if s <= smax + 1e-9:
            return a, b
    return round(0.6 * s, 1), round(0.7 * s, 1)


def zp_material(name):
    """Jocul total implicit al materialului [% din grosime]."""
    m = material(name)
    return m[3] if m else ZP_ALT


def joc(s, zp):
    """Jocul TOTAL (bilateral) z = zp% x s [mm]; pe parte j = z / 2."""
    return zp / 100.0 * s


# ============================================================ geometrie pe lanturi (segs ca in dxf_manager)
def _ang(p, c):
    return math.atan2(p[1] - c[1], p[0] - c[0])


def seg_len(g):
    if g["k"] == "L":
        return math.dist(g["s"], g["e"])
    return g["R"] * geom.arc_theta(g)


def segs_len(segs):
    return sum(seg_len(g) for g in segs)


def is_circle(segs):
    """(centru, raza) daca lantul este un cerc intreg, altfel None."""
    if not segs or any(g["k"] != "A" for g in segs):
        return None
    c, R = segs[0]["c"], segs[0]["R"]
    if any(math.dist(g["c"], c) > 1e-6 or abs(g["R"] - R) > 1e-6 for g in segs):
        return None
    if abs(sum(geom.arc_theta(g) for g in segs) - 2 * math.pi) > 1e-6:
        return None
    return (float(c[0]), float(c[1])), float(R)


def segs_pts(segs, deg=3.0):
    """Puncte de-a lungul lantului (pentru shapely / desen); ultimul punct al fiecarui element nu se repeta."""
    pts = []
    for g in segs:
        if g["k"] == "L":
            pts.append(tuple(g["s"]))
        else:
            a = _ang(g["s"], g["c"])
            t = geom.arc_theta(g) * (1 if g["ccw"] else -1)
            n = max(2, int(abs(math.degrees(t)) / deg) + 1)
            for k in range(n):
                u = a + t * k / n
                pts.append((g["c"][0] + g["R"] * math.cos(u), g["c"][1] + g["R"] * math.sin(u)))
    return pts


def segs_poly(segs):
    from shapely.geometry import Polygon
    p = Polygon(segs_pts(segs))
    return p if p.is_valid else p.buffer(0)


def segs_bbox(segs):
    """Gabarit EXACT (x0, y0, x1, y1): capete + punctele de cadran ale arcelor."""
    xs, ys = [], []
    for g in segs:
        for q in (g["s"], g["e"]):
            xs.append(q[0])
            ys.append(q[1])
        if g["k"] == "A":
            a0 = _ang(g["s"], g["c"])
            t = geom.arc_theta(g)
            for q in range(4):
                u = q * math.pi / 2
                d = ((u - a0) if g["ccw"] else (a0 - u)) % (2 * math.pi)
                if d <= t + 1e-12:
                    xs.append(g["c"][0] + g["R"] * math.cos(u))
                    ys.append(g["c"][1] + g["R"] * math.sin(u))
    return min(xs), min(ys), max(xs), max(ys)


def segs_xform(segs, ang=0.0, dx=0.0, dy=0.0):
    """Rotire cu ang grade in jurul originii, apoi translatie."""
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    f = lambda q: (q[0] * ca - q[1] * sa + dx, q[0] * sa + q[1] * ca + dy)
    out = []
    for g in segs:
        h = {"k": g["k"], "s": f(g["s"]), "e": f(g["e"])}
        if g["k"] == "A":
            h.update(c=f(g["c"]), R=g["R"], ccw=g["ccw"])
        out.append(h)
    return out


def segs_offset(segs, d):
    """Offset al conturului inchis: d > 0 = spre exterior. Cerc -> cerc exact."""
    ci = is_circle(segs)
    if ci:
        if ci[1] + d <= 1e-6:
            raise ValueError("offset-ul anuleaza cercul")
        return geom.circle_segs(ci[0], ci[1] + d)
    if abs(d) < 1e-12:
        return [dict(g) for g in segs]
    r = geom.offset_chain(segs, True, d)
    if isinstance(r, str):
        raise ValueError(r)
    out = []
    for g in r:
        h = {"k": g["k"], "s": tuple(g["s"]), "e": tuple(g["e"])}
        if g["k"] == "A":
            h.update(c=tuple(g["c"]), R=g["R"], ccw=g["ccw"])
        out.append(h)
    return out


def segs_centroid(segs):
    """(Sx, Sy, L): momentele statice ale muchiilor (pentru centrul de presiune)."""
    r = geom.cut_center(segs)
    if r is None:
        return 0.0, 0.0, 0.0
    return r[0] * r[2], r[1] * r[2], r[2]


def rect_segs(x0, y0, x1, y1):
    P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return [{"k": "L", "s": P[i], "e": P[(i + 1) % 4]} for i in range(4)]


def contour_desc(segs):
    ci = is_circle(segs)
    if ci:
        return "Ø" + fnum(2 * ci[1], 3)
    x0, y0, x1, y1 = segs_bbox(segs)
    return f"contur {fnum(x1 - x0)} x {fnum(y1 - y0)}"


# ============================================================ piesa (desenul de produs)
def piece_from_contours(chains, free=0):
    """Contururile inchise ale desenului de produs -> piesa:
      outer = cel mai mare contur (decuparea), holes = gaurile lui (perforari / crestaturi),
      inner = piese INTERIOARE aflate in gauri (ex. rotorul in alezajul statorului): dict(outer, holes, host, area).
    -> dict(outer, holes, inner, area (toate produsele), area_main, area_outer, warn) sau ValueError."""
    if not chains:
        raise ValueError("Nu exista niciun contur inchis in desen (piesa trebuie sa aiba conturul exterior inchis).")
    items = []
    for segs in chains:
        P = segs_poly(segs)
        if P.is_empty or P.area < 1e-9:
            continue
        items.append(dict(A=abs(geom.chain_area(segs)), segs=segs, P=P, rp=P.representative_point()))
    if not items:
        raise ValueError("Contururile desenului au aria zero.")
    items.sort(key=lambda t: -t["A"])
    for i, it in enumerate(items):        # parintele = cel mai mic contur mai mare care il contine
        it["par"] = None
        for k in range(i - 1, -1, -1):
            if items[k]["A"] > it["A"] and items[k]["P"].contains(it["rp"]):
                it["par"] = k
                break
        it["depth"] = 0 if it["par"] is None else items[it["par"]]["depth"] + 1
    warn = []
    out_ = items[0]
    extra = [it for it in items[1:] if it["depth"] == 0]
    if extra:
        warn.append(f"{len(extra)} contur(e) in afara piesei principale au fost ignorate (o singura piesa pe desen).")
    idx = {id(it): k for k, it in enumerate(items)}
    holes, inner, ign = [], [], 0
    hole_of = {}
    for k, it in enumerate(items):
        if it["depth"] != 1 or not _under(items, k, 0):
            continue
        hole_of[k] = len(holes)
        holes.append(it)
    for k, it in enumerate(items):
        if it["depth"] == 2 and _under(items, k, 0):
            inner.append(dict(outer=it["segs"], holes=[], host=hole_of.get(it["par"]), A=it["A"], k=k, hA=0.0))
    ink = {d["k"]: d for d in inner}
    for k, it in enumerate(items):
        if it["depth"] == 3 and it["par"] in ink and _under(items, k, 0):
            ink[it["par"]]["holes"].append(it["segs"])
            ink[it["par"]]["hA"] += it["A"]
        elif it["depth"] >= 4 and _under(items, k, 0):
            ign += 1
    if ign:
        warn.append(f"{ign} contur(e) prea adanc incuibate (insula in gaura unei piese interioare) au fost ignorate.")
    if free:
        warn.append(f"Desenul are {free // 2} lant(uri) deschis(e) (capete nelegate): nu intra in piesa - "
                    "verificati daca toate contururile sunt inchise.")
    area_main = out_["A"] - sum(h["A"] for h in holes)
    inn = [dict(outer=d["outer"], holes=d["holes"], host=d["host"], area=d["A"] - d["hA"]) for d in inner]
    area = area_main + sum(d["area"] for d in inn)
    return dict(outer=out_["segs"], holes=[h["segs"] for h in holes], inner=inn, area=area, area_main=area_main,
                area_outer=out_["A"], warn=warn)


def _under(items, k, root):
    while k is not None:
        if k == root:
            return True
        k = items[k]["par"]
    return False


def piece_from_doc(doc):
    chains, free = geom.contours_from_doc(doc)
    return piece_from_contours(chains, free)


def piece_from_file(path):
    return piece_from_doc(geom.read_dxf(path))


def demo_items():
    """Piesa exemplu (placuta cu capat rotunjit, 2 gauri rotunde si o gaura dreptunghiulara)."""
    return [("LWPOLYLINE", [(0, 0, 0), (50, 0, 1.0), (50, 30, 0), (0, 30, 0)]),
            ("CIRCLE", (50, 15), 5.0),
            ("CIRCLE", (12, 15), 3.0),
            ("LWPOLYLINE", [(23, 12, 0), (33, 12, 0), (33, 18, 0), (23, 18, 0)])]


def demo_add(msp):
    """Deseneaza piesa exemplu in spatiul model."""
    for it in demo_items():
        if it[0] == "CIRCLE":
            msp.add_circle(it[1], it[2])
        else:
            msp.add_lwpolyline(it[1], format="xyb", close=True)


def demo_doc():
    doc = geom.new_doc()
    demo_add(doc.modelspace())
    return doc



# ============================================================ banda
def _ring_edges(P):
    c = np.asarray(P.exterior.coords)
    return c[:-1, 0], c[:-1, 1], c[1:, 0], c[1:, 1]


def strip_pitch(P, a, nlines=700):
    """Pasul minim (deplasare pe X) pentru ca piesele vecine sa fie la cel putin a una de alta.
    Liniile orizontale prin piesa ingrosata cu a/2 dau intervalele interzise; se verifica exact cu shapely
    (si pentru 2 si 3 pasi: piese care se intrepatrund)."""
    from shapely import affinity
    from shapely.geometry import Polygon
    Q = Polygon(P.exterior).buffer(a / 2, quad_segs=24)
    x1, y1, x2, y2 = _ring_edges(Q)
    y0, yN = Q.bounds[1], Q.bounds[3]
    forb = []
    for y in np.linspace(y0, yN, nlines + 2)[1:-1]:
        m = ((y1 <= y) & (y2 > y)) | ((y2 <= y) & (y1 > y))
        if not m.any():
            continue
        xs = np.sort(x1[m] + (y - y1[m]) * (x2[m] - x1[m]) / (y2[m] - y1[m]))
        iv = xs.reshape(-1, 2)
        lo = iv[:, 0][:, None] - iv[:, 1][None, :]
        hi = iv[:, 1][:, None] - iv[:, 0][None, :]
        k = hi > 0
        forb += list(zip(np.maximum(lo[k], 0.0), hi[k]))
    forb.sort()
    gaps, t = [], 0.0
    for lo, hi in forb:
        if lo > t + 1e-9:
            gaps.append(t)
        t = max(t, hi)
    gaps.append(t)
    Pf = Polygon(P.exterior)
    ok = lambda t_: all(Pf.distance(affinity.translate(Pf, k * t_, 0)) >= a - 2e-3 for k in (1, 2, 3))
    for t in gaps:
        if t <= 1e-6:
            continue
        for _ in range(200):
            if ok(t):
                break
            t += 0.005
        tr = math.ceil(t * 10 - 1e-6) / 10                    # pas rotunjit in sus la 0,1 mm
        return tr if ok(tr) else round(t + 0.005, 2)
    return Pf.bounds[2] - Pf.bounds[0] + a


def layout(piece, ang, a, b, kw):
    """Asezarea pe banda pentru unghiul ang: dict(ang, p, H, W, B, eta, segs piesa rotita)."""
    outer = segs_xform(piece["outer"], ang)
    x0, y0, x1, y1 = segs_bbox(outer)
    P = segs_poly(outer)
    p = strip_pitch(P, a)
    H, W = y1 - y0, x1 - x0
    B = H + 2 * b + kw
    return dict(ang=ang, p=p, H=H, W=W, B=B, eta=piece["area"] / (p * B))


def best_angle(piece, a, b, kw, step=5):
    """Unghiul cu cel mai mic consum (p * B); la egalitate 0 si 90 de grade au prioritate."""
    best = None
    for ang in range(0, 180, step):
        L = layout(piece, ang, a, b, kw)
        key = round(L["p"] * L["B"], 3) + (0 if ang in (0, 90) else 1e-3)
        if best is None or key < best[0]:
            best = (key, L)
    return best[1]


def strip_variants(piece, a, b, kw, step=5, nmax=6):
    """Asezarile de ales pe banda: [cea mai economica, apoi celelalte minime locale ale consumului p * B, plus 0 si
    90 de grade], fara cele care ies identice. Aceleasi valori ca layout / best_angle."""
    if is_circle(piece["outer"]) or _round_like(piece["outer"]):
        return [layout(piece, 0, a, b, kw)]
    all_ = [layout(piece, ang, a, b, kw) for ang in range(0, 180, step)]
    use = [L["p"] * L["B"] for L in all_]
    n = len(all_)
    pref = lambda i: round(use[i], 3) + (0 if all_[i]["ang"] in (0, 90) else 1e-3)
    order = sorted(range(n), key=pref)
    pick = [i for i in order if use[i] <= use[i - 1] and use[i] <= use[(i + 1) % n]]
    pick = [order[0]] + [i for i in pick if i != order[0]]
    out = []
    for i in pick[:nmax - 1] + [i for i in order if all_[i]["ang"] in (0, 90)]:
        L = all_[i]
        if not any(abs(L["p"] - q["p"]) < 0.05 and abs(L["B"] - q["B"]) < 0.05 for q in out):
            out.append(L)
    return out[:1] + sorted(out[1:], key=lambda L: L["p"] * L["B"])


# ============================================================ proiectul
def _round_like(segs):
    """Contur aproape circular (tola rotunda cu crestaturi): orientarea pe banda nu schimba consumul."""
    x0, y0, x1, y1 = segs_bbox(segs)
    bc = base_circle(segs)
    return bc is not None and abs((x1 - x0) - 2 * bc[1]) < 1e-3 and abs((y1 - y0) - 2 * bc[1]) < 1e-3


def params_default():
    return dict(mat=MATERIALE[0][0], tau=MATERIALE[0][1], rho=MATERIALE[0][2], s=1.5, zp=None, Hd=HD_PRACTIC, ke=0.07,
                a=None, b=None, ang=None, knife=True, kw=None, pilots=True, dmin=None, posturi=None,
                presa="automata", Fnom=None, coloane="diag", h=None, alfa=None, crest=True, hull=False, lseg=None, Hb=None, masa=None, kr=None)


# ============================================================ recunoasterea operatiilor din desenul de produs
POLY_DEG = 0.25            # pasul unghiular al poligoanelor fine pentru crestaturi [grade]
OP_KINDS = {"perf": "Perforare", "crest": "Crestatura", "deci": "Decupare piesa interioara", "dec": "Decupare",
            "cutit": "Cutit de pas"}


def fine_poly(segs):
    from shapely.geometry import Polygon
    p = Polygon(segs_pts(segs, POLY_DEG))
    return p if p.is_valid else p.buffer(0)


def base_circle(segs):
    """Cercul de baza al unui contur cu crestaturi (tole: alezajul cu crestaturi, exteriorul rotorului cu
    crestaturi deschise): arcele cu acelasi centru si raza care acopera cel mai mult. -> (centru, R) sau None."""
    groups = {}
    for g in segs:
        if g["k"] == "A":
            k = (round(g["c"][0], 3), round(g["c"][1], 3), round(g["R"], 3))
            groups[k] = groups.get(k, 0.0) + geom.arc_theta(g)
    if not groups:
        return None
    k, t = max(groups.items(), key=lambda kv: kv[1] * kv[0][2])
    if t < math.radians(60):
        return None
    return (k[0], k[1]), k[2]


def _polys(G, amin=0.02, wmin=0.02):
    """Poligoanele reale dintr-o geometrie (fara aschii de discretizare)."""
    out = []
    for g in getattr(G, "geoms", [G]):
        if g.geom_type == "Polygon" and g.area > amin and not g.buffer(-wmin).is_empty:
            out.append(g)
        elif g.geom_type in ("MultiPolygon", "GeometryCollection"):
            out += _polys(g, amin, wmin)
    return out


def split_notches(segs, outer, hull=False):
    """Conturul = forma de baza (cerc / infasuratoare convexa) cu CRESTATURI. Pentru o gaura (alezaj de stator):
    crestaturile ies in afara cercului; pentru un contur exterior (rotor, tola cu crestaturi pe exterior): intra in
    cerc. -> dict(kind 'cerc'/'conv', c, R, base (poligon), notches [poligoane], P) sau None."""
    from shapely.geometry import Point
    if is_circle(segs):
        return None
    bc = base_circle(segs)
    P = fine_poly(segs)
    if bc is not None:
        c, R = bc
        D = Point(c).buffer(R, quad_segs=720)
        kind = "cerc"
    elif hull and outer:
        D, c, R, kind = P.convex_hull, None, None, "conv"
    else:
        return None
    extra, rest = (P.difference(D), D.difference(P)) if outer else (D.difference(P), P.difference(D))
    if _polys(extra):
        return None
    N = _polys(rest)
    if (kind == "cerc" and len(N) < 3) or (kind == "conv" and len(N) > 40) or not N:
        return None                 # 1-2 "crestaturi" (canal de pana, para) = un singur poanson profilat
    N.sort(key=lambda q: (math.atan2(q.centroid.y - (c[1] if c else P.centroid.y),
                                     q.centroid.x - (c[0] if c else P.centroid.x))))
    return dict(kind=kind, c=c, R=R, base=D, notches=N, P=P)


def _edge_cut(boundary, ringb):
    """Muchiile taiate efectiv: partea din `boundary` care sta pe conturul piesei (`ringb` = conturul ingrosat cu
    0,01 mm). -> (L, (x, y))."""
    E = boundary.intersection(ringb)
    L = E.length
    if L <= 1e-9:
        return 0.0, None
    c = E.centroid
    return L, (c.x, c.y)


def _poly_to_segs(G, simp=0.0005):
    G = G.simplify(simp, preserve_topology=True)
    if G.geom_type != "Polygon":
        G = max(_polys(G, 1e-6, 1e-6) or [G.convex_hull], key=lambda q: q.area)
    return _poly_segs(G)


def build_ops(outer, holes, inner, prm, j, a, comb):
    """Operatiile recunoscute pe piesa asezata pe banda. Fiecare: dict(id, kind, name, cut, die, punch, after
    (operatiile care trebuie facute inainte), grp, L / cent (muchiile taiate efectiv, daca difera de `cut`))."""
    from shapely.ops import unary_union
    s = prm["s"]
    ops, cnt = [], {}
    ov = min(1.5, max(0.5, s))                      # cat intra poansonul de crestat in zona care se scoate oricum
    ov_out = min(ov, 0.45 * a)

    def new(kind, pfx, name, cut, die, punch, after=(), grp="", L=None, cent=None):
        cnt[pfx] = cnt.get(pfx, 0) + 1
        o = dict(id=f"{pfx}{cnt[pfx]}", kind=kind, name=name, cut=cut, die=die, punch=punch, after=list(after),
                 grp=grp)
        if L is not None:
            o["cutlen"], o["cent"] = L, cent
        ops.append(o)
        return o

    def single(segs, base_kind, name, after, grp):
        if base_kind == "perf":
            try:
                die = segs_offset(segs, j)
            except ValueError as ex:
                raise ValueError(f"{name}: offset-ul cu jocul nu se poate face ({ex}).")
            return [new("perf", "P", name, segs, die, segs, after, grp)]
        try:
            pun = segs_offset(segs, -j)
        except ValueError as ex:
            raise ValueError(f"{name}: poansonul (piesa - j) nu se poate face ({ex}).")
        return [new(base_kind, "D" if base_kind == "dec" else "R", name, segs, segs, pun, after, grp)]

    def contour(segs, is_outer, base_kind, name, after, grp):
        sp = None if comb or not prm.get("crest", True) else split_notches(segs, is_outer, prm.get("hull"))
        if sp is None:
            return single(segs, base_kind, name, after, grp)
        from shapely.prepared import prep
        ringb = sp["P"].exterior.buffer(0.01, quad_segs=2)
        made = []
        n = len(sp["notches"])
        for i, N in enumerate(sp["notches"]):
            if is_outer:
                ext = unary_union([N, N.buffer(ov_out, quad_segs=8).difference(sp["base"])])
            else:
                ext = unary_union([N, N.buffer(ov, quad_segs=8).intersection(sp["base"])])
            ext = max(_polys(ext, 1e-6, 1e-6) or [N], key=lambda q: q.area)
            L, cen = _edge_cut(N.boundary, ringb)
            pun = _poly_to_segs(ext)
            die = _poly_to_segs(ext.buffer(j, join_style=2))
            made.append(new("crest", "N", f"Crestatura {i + 1}/{n} ({name.lower()})", pun, die, pun, after,
                            grp + "/crest", L, cen))
        ids = [o["id"] for o in made]
        if sp["kind"] == "cerc":
            bseg = geom.circle_segs(sp["c"], sp["R"])
            bname = f"{name} - cerc Ø{fnum(2 * sp['R'], 3)}"
        else:
            bseg = _poly_to_segs(sp["base"])
            bname = f"{name} - forma de baza"
        L, cen = _edge_cut(sp["base"].exterior, ringb)
        base = single(bseg, base_kind, bname, list(after) + ids, grp)
        base[0]["cutlen"], base[0]["cent"] = L, cen
        return made + base

    inner_by_host = {}
    for k, ip in enumerate(inner):
        inner_by_host.setdefault(ip["host"], []).append((k, ip))
    if comb and inner:
        raise ValueError("Stanta combinata (un post) nu poate taia si piesele interioare (ex. rotorul din stator): "
                         "alegeti stanta progresiva (posturi auto).")
    all_before_dec = []
    for hi, h in enumerate(holes):
        ins = []
        for k, ip in inner_by_host.get(hi, []):
            sub = []
            for q, hh in enumerate(ip["holes"]):
                sub += contour(hh, False, "perf", f"Gaura {q + 1} piesa interioara {k + 1}", [], f"I{k + 1}")
            sub += contour(ip["outer"], True, "deci", f"Decupare piesa interioara {k + 1}",
                           [o["id"] for o in sub], f"I{k + 1}")
            ins += sub
        ci = is_circle(h)
        nm = f"Gaura {hi + 1}" + (f" Ø{fnum(2 * ci[1], 3)}" if ci else "")
        mine = contour(h, False, "perf", nm, [o["id"] for o in ins if o["kind"] == "deci"], f"G{hi + 1}")
        all_before_dec += ins + mine
    outs = contour(outer, True, "dec", "Decupare", [], "D")
    dec = outs[-1]
    dec["after"] = [o["id"] for o in ops if o is not dec]
    for o in ops:                                   # nume scurt pentru perforarile simple
        if o["kind"] == "perf" and o["name"].startswith("Gaura") and "-" not in o["name"]:
            o["name"] = "Perforare " + o["name"][6:]
    return ops


# ============================================================ repartizarea pe pasi (optimizare)
class _Dist:
    """Distantele dintre deschiderile din placa taietoare pentru o diferenta de pasi d (cu cache)."""

    def __init__(self, ops, p):
        self.ops, self.p, self.c = ops, p, {}
        self.bb = [o["die_poly"].bounds for o in ops]

    def __call__(self, i, k, d):
        """Distanta intre deschiderea i (pasul ei) si deschiderea k aflata cu d pasi mai departe."""
        key = (i, k, d)
        if key in self.c:
            return self.c[key]
        from shapely import affinity
        a, b = self.bb[i], self.bb[k]
        dx = d * self.p
        gx = max(a[0] - (b[2] + dx), (b[0] + dx) - a[2], 0.0)
        gy = max(a[1] - b[3], b[1] - a[3], 0.0)
        if math.hypot(gx, gy) > 50.0:
            v = math.hypot(gx, gy)
        else:
            v = self.ops[i]["die_poly"].distance(affinity.translate(self.ops[k]["die_poly"], dx, 0))
        self.c[key] = self.c[(k, i, -d)] = v
        return v


def _plan_score(ops, steps, p, F):
    """Cat de buna e repartizarea: jumatatea lungimii placii in jurul axei presei (centrul de presiune)
    = placa cea mai mica si cea mai echilibrata; + neuniformitatea fortelor pe posturi."""
    Sx = L = 0.0
    x0, x1 = 1e18, -1e18
    perst = {}
    for i, o in enumerate(ops):
        dx = (steps[i] - 1) * p
        b = o["die_poly"].bounds
        x0, x1 = min(x0, b[0] + dx), max(x1, b[2] + dx)
        mx, _my, el = op_moment(o, dx)
        Sx += mx
        L += el
        perst[steps[i]] = perst.get(steps[i], 0.0) + F[i]
    cx = Sx / L if L else 0.0
    v = np.array(list(perst.values()))
    cv = float(v.std() / v.mean()) if len(v) > 1 and v.mean() > 0 else 0.0
    return max(cx - x0, x1 - cx) + 0.05 * p * cv


def optimize_steps(ops, p, dmin, nmax, N=None, tries=40, seed=1):
    """Numarul MINIM de pasi in care toate deschiderile din placa taietoare raman la >= dmin una de alta,
    cu ordinea tehnologica (crestaturile inaintea cercului de baza, piesa interioara inaintea alezajului in
    care sta, totul inaintea decuparii; cutitul de pas in pasul 1). Dintre solutiile cu numar minim de pasi se
    alege cea cu placa cea mai scurta in jurul axei presei (forte echilibrate).
    N = numarul de posturi cerut (sau None = cat mai putine). -> (dict id -> pas, N) sau (None, motiv)."""
    import random
    n = len(ops)
    ix = {o["id"]: i for i, o in enumerate(ops)}
    dist = _Dist(ops, p)
    F = [o["F"] for o in ops]
    after = [[ix[a] for a in o.get("after", []) if a in ix] for o in ops]
    knife = [i for i, o in enumerate(ops) if o["kind"] == "cutit"]
    dec = [i for i, o in enumerate(ops) if o["kind"] == "dec"][0]
    rest = [i for i in range(n) if i != dec and i not in knife]
    # adancimea (cate operatii trebuie inainte) si inaltimea (cate dupa, fara decupare)
    depth, height = {}, {}

    def dep(i):
        if i not in depth:
            depth[i] = 1 + max([dep(k) for k in after[i] if k != dec and k not in knife] or [0])
        return depth[i]
    succ = {i: [k for k in rest if i in after[k]] for i in rest}

    def hei(i):
        if i not in height:
            height[i] = max([1 + hei(k) for k in succ[i]] or [0])
        return height[i]
    for i in rest:
        dep(i)
        hei(i)
    n0 = max([depth[i] for i in rest] or [0]) + 1
    rnd = random.Random(seed)
    base_order = sorted(rest, key=lambda i: (depth[i], -ops[i]["die_poly"].area))
    if len(rest) > 30:
        tries = min(tries, 12)

    def attempt(Nn, order):
        st = {i: 1 for i in knife}
        Sx = Lt = 0.0
        x0, x1 = 1e18, -1e18
        for i in knife:
            mx, _my, el = op_moment(ops[i], 0.0)
            Sx, Lt = Sx + mx, Lt + el
            b = ops[i]["die_poly"].bounds
            x0, x1 = min(x0, b[0]), max(x1, b[2])
        for i in order:
            lo = max([st[k] + 1 for k in after[i] if k in st] or [1])
            hi_ = Nn - 1 - height[i]
            best = None
            for k in range(lo, hi_ + 1):
                if any(dist(j, i, k - st[j]) < dmin - 1e-6 for j in st):
                    continue
                dx = (k - 1) * p
                b = ops[i]["die_poly"].bounds
                mx, _my, el = op_moment(ops[i], dx)
                cx = (Sx + mx) / (Lt + el)
                sc = max(cx - min(x0, b[0] + dx), max(x1, b[2] + dx) - cx)
                if best is None or sc < best[0] - 1e-9:
                    best = (sc, k, mx, el, b[0] + dx, b[2] + dx)
            if best is None:
                return None
            _, k, mx, el, bx0, bx1 = best
            st[i] = k
            Sx, Lt, x0, x1 = Sx + mx, Lt + el, min(x0, bx0), max(x1, bx1)
        if any(dist(j, dec, Nn - st[j]) < dmin - 1e-6 for j in st):
            return None
        st[dec] = Nn
        return st
    if N is not None:
        rng_ = [N]
    else:
        rng_ = range(max(n0, 1), nmax + 1)
    for Nn in rng_:
        if Nn < n0:
            continue
        sols = []
        orders = [base_order]
        for _ in range(tries):
            o_ = list(base_order)
            rnd.shuffle(o_)
            o_.sort(key=lambda i: depth[i])                 # stabil: amestecat in interiorul aceluiasi nivel
            orders.append(o_)
        for od in orders:
            st = attempt(Nn, od)
            if st is not None:
                sols.append((_plan_score(ops, st, p, F), st))
        if sols:
            sols.sort(key=lambda t: t[0])
            return {ops[i]["id"]: k for i, k in sols[0][1].items()}, Nn
    if N is not None:
        return None, f"operatiile nu incap in {N} posturi cu peretele minim de {fnum(dmin)} mm"
    return None, f"operatiile nu incap in {nmax} pasi cu peretele minim de {fnum(dmin)} mm"


def op_moment(o, dx=0.0):
    """Momentele statice ale muchiilor taiate de operatie, cu operatia deplasata cu dx: (Sx, Sy, L)."""
    if o.get("cent") is not None:
        L = o["cutlen"]
        return (o["cent"][0] + dx) * L, o["cent"][1] * L, L
    ex, ey, el = segs_centroid(o["cut"])
    return ex + dx * el, ey, el


def _opening_poly(op, k):
    from shapely import affinity
    return affinity.translate(op["die_poly"], (k - 1) * op["_p"], 0)


def _min_dist(ops, p):
    """Perechile de deschideri din placa taietoare: [(op1, op2, distanta)] (doar cele apropiate)."""
    out = []
    bb = [_opening_poly(o, o["step"]).bounds for o in ops]
    for i in range(len(ops)):
        for j in range(i + 1, len(ops)):
            a, b = bb[i], bb[j]
            if max(a[0] - b[2], b[0] - a[2], a[1] - b[3], b[1] - a[3]) > 50:
                continue
            d = _opening_poly(ops[i], ops[i]["step"]).distance(_opening_poly(ops[j], ops[j]["step"]))
            out.append((ops[i], ops[j], d))
    return out


def proiect(piece, prm, steps=None, cons=True):
    """Calculul complet. prm: params_default(); steps: dict id -> pas (mutari manuale) sau None = optimizat.
    cons=False: fara constructia stantei (rapid, pentru planul benzii).
    prm["posturi"]: None = cat mai putine (optimizat), 1 = stanta COMBINATA (perforare + decupare la aceeasi cursa,
    un singur post: poanson-matrita jos, matrita + aruncator sus, fara cutit de pas si piloti), 2..MAX_STEPS =
    exact atatea posturi (operatiile repartizate echilibrat).
    -> dict cu toate rezultatele (vezi cheile de mai jos)."""
    from shapely import affinity
    s, tau = prm["s"], prm["tau"]
    zp = prm.get("zp") if prm.get("zp") is not None else zp_material(prm.get("mat", ""))
    N = prm.get("posturi")
    if N is not None and not 1 <= N <= MAX_STEPS:
        raise ValueError(f"Numarul de posturi trebuie sa fie intre 1 si {MAX_STEPS} (sau auto).")
    comb = N == 1
    blank = comb and prm.get("presa") == "manuala"
    prm = dict(prm, knife=prm["knife"] and not comb, pilots=prm["pilots"] and not comb)
    if s <= 0 or tau <= 0 or zp <= 0:
        raise ValueError("Grosimea, tau_f si jocul trebuie sa fie pozitive.")
    if zp > 25:
        raise ValueError(f"Jocul total {fnum(zp)}% din grosime este prea mare (uzual 5 - 15%).")
    warn = list(piece.get("warn", []))
    z = joc(s, zp)
    j = z / 2
    a_, b_ = punti_auto(s)
    a = prm["a"] if prm["a"] is not None else a_
    b = prm["b"] if prm["b"] is not None else b_
    kw = (prm["kw"] if prm["kw"] is not None else round(max(1.5, s), 1)) if prm["knife"] else 0.0
    dmin = prm["dmin"] if prm["dmin"] is not None else (max(1.5 * s, 2.0) if comb else max(2.0 * s, 3.0))
    if blank:
        def _bb(an):
            q = segs_bbox(segs_xform(piece["outer"], an))
            return math.ceil(q[2] - q[0] + 2 * b - 1e-9), math.ceil(q[3] - q[1] + 2 * b - 1e-9)
        ang = prm["ang"] if prm["ang"] is not None else min(range(0, 180), key=lambda an: (
            _bb(an)[0] * _bb(an)[1], an not in (0, 90), an))
        p, B = _bb(ang)
        H = segs_bbox(segs_xform(piece["outer"], ang))[3] - segs_bbox(segs_xform(piece["outer"], ang))[1]
    else:
        if prm["ang"] is None and (is_circle(piece["outer"]) or _round_like(piece["outer"])):
            prm_ang = 0.0
        else:
            prm_ang = prm["ang"]
        L = layout(piece, prm_ang, a, b, kw) if prm_ang is not None else best_angle(piece, a, b, kw)
        ang, p, B, H = L["ang"], L["p"], L["B"], L["H"]
    rot = segs_xform(piece["outer"], ang)
    x0, y0, x1, y1 = segs_bbox(rot)
    dx, dy = -(x0 + x1) / 2, ((B - H) / 2 if blank else b) - y0
    outer = segs_xform(rot, 0, dx, dy)
    holes = [segs_xform(h, ang, dx, dy) for h in piece["holes"]]
    inner = [dict(ip, outer=segs_xform(ip["outer"], ang, dx, dy),
                  holes=[segs_xform(h, ang, dx, dy) for h in ip["holes"]]) for ip in piece.get("inner", [])]
    W = x1 - x0
    # ---- operatiile recunoscute
    ops = build_ops(outer, holes, inner, prm, j, a, comb)
    if prm["pilots"] and not comb and not _pilot_cands(ops, s):
        ops[-1:-1] = _skeleton_pilots(outer, p, B, kw, dmin, s, j)      # inaintea decuparii
        dec_ = ops[-1]
        dec_["after"] = [o["id"] for o in ops if o is not dec_]
    if prm["knife"]:
        kr = rect_segs(-p / 2, B - kw, p / 2, B + 2.0)
        kcut = [{"k": "L", "s": (-p / 2, B), "e": (-p / 2, B - kw)}, {"k": "L", "s": (-p / 2, B - kw), "e": (p / 2, B - kw)}]
        ops.insert(0, dict(id="C", kind="cutit", name="Cutit de pas", cut=kcut, die=segs_offset(kr, j), punch=kr,
                           cutlen=p + kw, after=[], grp="C"))
    for op in ops:
        op["die_poly"] = segs_poly(op["die"])
        op["_p"] = p
        op["L"] = op.get("cutlen") or segs_len(op["cut"])
        op["F"] = op["L"] * s * tau
        op["desc"] = contour_desc(op["cut"]) if op["kind"] != "cutit" else f"{fnum(p)} x {fnum(kw)}"
    dec = [o for o in ops if o["kind"] == "dec"][0]
    # ---- pasii: optimizat (cat mai putini, echilibrat), apoi mutarile manuale
    errs = []
    ids = {o["id"] for o in ops}
    if comb:
        st = {o["id"]: 1 for o in ops}
        auto = dict(st)
    else:
        auto, why = optimize_steps(ops, p, dmin, MAX_STEPS, N)
        if auto is None:
            errs.append(f"Repartizarea automata nu are solutie: {why}. Micsorati peretele minim al placii, "
                        "alegeti mai multe posturi sau mutati operatiile manual.")
            auto = _fallback_steps(ops)
        st = dict(auto)
        if steps and set(steps) == ids:
            st.update(steps)
    for op in ops:
        op["step"] = st[op["id"]]
    nst = max(o["step"] for o in ops)
    if N and nst > N:
        errs.append(f"Au fost cerute {N} posturi, dar operatiile ocupa {nst}.")
    elif nst > MAX_STEPS:
        errs.append(f"Sunt necesari {nst} pasi (maxim {MAX_STEPS}).")
    byid = {o["id"]: o for o in ops}
    if not comb:
        order_e = []
        for o in ops:
            for a_id in o.get("after", []):
                q = byid.get(a_id)
                if q is not None and o["step"] <= q["step"]:
                    order_e.append(f"{o['name']} (pas {o['step']}) trebuie facuta dupa {q['name']} (pas {q['step']}).")
                    break
        errs += order_e[:3]
        if len(order_e) > 3:
            errs.append(f"... inca {len(order_e) - 3} operatii in ordine gresita.")
        for o in ops:
            if o["kind"] == "cutit" and o["step"] != 1:
                errs.append("Cutitul de pas trebuie sa fie in pasul 1.")
    if comb:
        perf_ = [o for o in ops if o["kind"] == "perf"]
        ext_ = segs_poly(dec["punch"]).exterior
        for o1, o2, d in _min_dist(perf_, p):
            if d < dmin - 1e-6:
                warn.append(f"Poanson-matrita: intre {o1['name']} si {o2['name']} raman {fnum(d)} mm "
                            f"(minim {fnum(dmin)} mm) - perete prea subtire.")
        for o in perf_:
            d = ext_.distance(o["die_poly"])
            if d < dmin - 1e-6:
                warn.append(f"Poanson-matrita: {o['name']} este la {fnum(d)} mm de conturul exterior "
                            f"(minim {fnum(dmin)} mm) - perete prea subtire.")
    else:
        thin = [t for t in _min_dist(ops, p) if t[2] < dmin - 1e-6]
        for o1, o2, d in thin[:3]:
            warn.append(f"Placa taietoare: {o1['name']} (pas {o1['step']}) si {o2['name']} (pas {o2['step']}) "
                        f"sunt la {fnum(d)} mm (minim {fnum(dmin)} mm) - perete prea subtire.")
        if len(thin) > 3:
            warn.append(f"... inca {len(thin) - 3} perechi de deschideri prea apropiate.")
    used = sorted({o["step"] for o in ops})
    empty = [k for k in range(1, nst + 1) if k not in used]
    # ---- piloti: gauri rotunde ale piesei principale, perforate inainte, cele mai departate doua
    pilots = []
    if prm["pilots"]:
        cand = [(ci, o) for ci, o in _pilot_cands(ops, s) if o["step"] < dec["step"]]
        if len(cand) >= 2:
            best = max(((u, v) for i, u in enumerate(cand) for v in cand[i + 1:]),
                       key=lambda t: math.dist(t[0][0][0], t[1][0][0]))
            cand = list(best)
        for ci, o in cand[:2]:
            dp = 2 * ci[1] - max(0.04, 0.03 * s)
            pilots.append(dict(c=ci[0], d=dp, hole=2 * ci[1], op=o["id"]))
        if not pilots:
            warn.append("Nu exista gauri rotunde potrivite pentru piloti (Ø " + fnum(max(3.0, 1.5 * s)) +
                        " - 40 mm in piesa principala, perforate inaintea decuparii)" +
                        (": pozitionarea se face doar cu cutitul de pas." if prm["knife"] else "."))
    if not prm["knife"] and not pilots and not comb:
        warn.append("Fara cutit de pas si fara piloti: banda trebuie oprita cu un opritor fix.")
    # ---- forte si centrul de presiune (in coordonatele benzii)
    F = sum(o["F"] for o in ops)
    Fe = prm["ke"] * F
    Fa = prm["ke"] * dec["F"] if comb else 0.0
    Fa_in = Fa if blank else 0.0
    Sx = Sy = Lt = 0.0
    for o in ops:
        ex, ey, el = op_moment(o, (o["step"] - 1) * p)
        Sx, Sy, Lt = Sx + ex, Sy + ey, Lt + el
    cp = (Sx / Lt, Sy / Lt)
    # ---- placa taietoare: grosimea aleasa (uzual 30 mm; auto = cbrt(0,1 F) din seria standard), marginea >= 1,5 H
    Hcalc = max(12.0, (0.1 * F) ** (1 / 3))
    if prm.get("Hd"):
        Hd = float(prm["Hd"])                               # verificata impreuna cu placa de baza (rigiditate.py)
    else:
        Hd = next((h for h in PLATE_STD if h >= Hcalc), PLATE_STD[-1])
    m = max(1.5 * Hd, 20.0)
    polys = [affinity.translate(o["die_poly"], (o["step"] - 1) * p, 0) for o in ops]
    bx0 = min(P.bounds[0] for P in polys)
    bx1 = max(P.bounds[2] for P in polys)
    by0, by1 = min(0.0, min(P.bounds[1] for P in polys)), max(B, max(P.bounds[3] for P in polys))
    hx = max(cp[0] - bx0, bx1 - cp[0]) + m
    hy = max(cp[1] - by0, by1 - cp[1]) + m
    # marginea de langa canalul benzii trebuie sa cuprinda randul de suruburi (distanta de la margine + garda)
    M_ = screw_size(max(2 * hx, 2 * hy))
    dcb_ = SCREWS[M_][1]
    my = math.ceil(max(dcb_ / 2 + 5, 1.6 * M_) * 2) / 2 + max(dcb_ / 2 + 3, 1.5 * M_) + 2
    if my > m:
        hy = max(cp[1] - by0, by1 - cp[1]) + my
    PLx, PLy = 5 * math.ceil(2 * hx / 5 - 1e-9), 5 * math.ceil(2 * hy / 5 - 1e-9)
    Hg = next((h for h in PLATE_STD if h >= 0.8 * Hd), PLATE_STD[-1])
    # ---- verificarea poansoanelor la compresiune
    over = []
    for o in ops:
        A = segs_poly(o["punch"]).area
        o["sigma"] = o["F"] / A if A > 0 else float("inf")
        if o["sigma"] > SIGMA_PUNCH:
            over.append(o)
    for o in over[:6]:
        warn.append(f"{o['name']}: efort in poanson {fnum(o['sigma'], 0)} N/mm2 > {fnum(SIGMA_PUNCH, 0)} "
                    "N/mm2 - poanson prea subtire pentru grosimea data.")
    if len(over) > 6:
        warn.append(f"... inca {len(over) - 6} poansoane peste efortul admisibil.")
    Po = segs_poly(outer).exterior
    for i, h in enumerate(holes):
        d = segs_poly(h).exterior.distance(Po)
        if d < s:
            warn.append(f"Gaura {i + 1} este la {fnum(d)} mm de marginea piesei (< s = {fnum(s)} mm): "
                        "piesa se poate deforma la decupare.")
    mass = p * B * s * prm.get("rho", 7.85) * 1e-6
    h_ = prm.get("h") or land_auto(s)
    ret = rigiditate.retentie(ops, s, h_, prm.get("mat", ""), PENETR, comb, prm.get("kr"))
    if ret["n"] > RET_MAX and ret["ops"]:
        warn.append(f"In gura activa raman intepenite {ret['n']} piese (h = {fnum(h_)} mm, s = {fnum(s)} mm): micsorati "
                    f"latimea de taiere h la {fnum(RET_MAX * s + PENETR, 1)} mm.")
    Fpresa = PRESS_K * (F + Fe + Fa_in + ret["F"])
    if prm.get("Fnom") and Fpresa > prm["Fnom"] * 1000:
        warn.append(f"Forta recomandata {fnum(Fpresa / 1000, 1)} kN depaseste forta nominala a presei "
                    f"({fnum(prm['Fnom'], 1)} kN).")
    pins = [(-p / 4, -3.0), (p / 4, -3.0), (-p / 2 - 3.0, B / 2)] if blank else []
    res = dict(prm=dict(prm), piece=piece, z=z, j=j, zp=zp, a=a, b=b, kw=kw, dmin=dmin, ang=ang, p=p, B=B, H=H, W=W,
               eta=piece["area"] / (p * B), ops=ops, auto=auto, nst=nst, empty=empty, errs=errs, warn=warn,
               pilots=pilots, F=F, Fe=Fe, Fpresa=Fpresa, Fa=Fa, Fa_in=Fa_in, comb=comb, blank=blank, pins=pins,
               posturi=N, ret=ret, rig=None, cp=cp, Hd=Hd, Hcalc=Hcalc, m=m, PLx=PLx, PLy=PLy, Hg=Hg, mass=mass, outer=outer, holes=holes,
               inner=inner, dec_step=dec["step"], manual=bool(steps and set(steps) == ids))
    if not cons:
        res["con"] = None
        return res
    try:
        res["con"] = constructie(res)
        try:
            res["rig"] = rig = rigiditate.verifica(res, res["con"], prm.get("Hb"))
            if rig["Hbi"] != res["con"]["Hbi"]:
                res["con"] = constructie(res, rig["Hbi"])
            res["con"]["warn"] += rig["warn"]
        except ImportError:
            warn.append("Rigiditatea placilor nu s-a putut verifica: lipseste biblioteca scipy (pip install scipy).")
        for r_ in _asp_warn(res):
            warn.append(r_)
        warn.extend(res["con"]["warn"])
    except Exception as ex:
        res["con"] = None
        warn.append(f"Constructia stantei (placi, prinderi) nu s-a putut calcula: {ex}")
    return res


def _pilot_cands(ops, s):
    """Gaurile rotunde bune pentru piloti: ale piesei principale (sau gaurile de pilot din deseu), Ø 3 - 40 mm."""
    out = []
    for o in ops:
        ci = is_circle(o["cut"]) if o["kind"] == "perf" and not o.get("grp", "").startswith("I") else None
        if ci and max(3.0, 1.5 * s) <= 2 * ci[1] <= 40.0:
            out.append((ci, o))
    pil = [q for q in out if q[1].get("grp") == "PIL"]
    return pil or out


def _skeleton_pilots(outer, p, B, kw, dmin, s, j):
    """Piesa fara gauri pentru piloti (ex. tole): doua gauri de pilot in DESEUL benzii, intre piese (sus si jos),
    perforate in primul pas. -> operatii de perforare (grp 'PIL')."""
    from shapely import affinity
    from shapely.geometry import box
    from shapely.ops import polylabel, unary_union
    P = segs_poly(outer)
    forb = unary_union([affinity.translate(P, k * p, 0) for k in (-1, 0, 1, 2)]).buffer(dmin)
    out, k = [], 0
    for ylo, yhi in ((0.0, B / 2), (B / 2, B - kw)):
        reg = box(0.0, ylo + dmin, p, yhi - dmin).difference(forb)
        polys = _polys(reg, 0.5, 0.1)
        if not polys:
            continue
        R = max(polys, key=lambda q: q.area)
        q = polylabel(R, tolerance=0.05)
        r = R.exterior.distance(q)
        d = min(10.0, math.floor(4 * r) / 2)
        if d < max(3.0, 1.5 * s):
            continue
        k += 1
        cut = geom.circle_segs((round(q.x, 1), round(q.y, 1)), d / 2)
        out.append(dict(id=f"T{k}", kind="perf", name=f"Gaura pentru pilot {k} (in deseu) Ø{fnum(d)}", cut=cut,
                        die=segs_offset(cut, j), punch=cut, after=[], grp="PIL"))
    return out


def _fallback_steps(ops):
    """Fara solutie: fiecare nivel tehnologic intr-un pas (ca operatorul sa poata muta manual)."""
    ix = {o["id"]: o for o in ops}
    lvl = {}

    def L(o):
        if o["id"] not in lvl:
            lvl[o["id"]] = 1 if o["kind"] == "cutit" else 1 + max(
                [L(ix[a]) for a in o.get("after", []) if a in ix and ix[a]["kind"] != "cutit"] or [0])
        return lvl[o["id"]]
    for o in ops:
        L(o)
    return lvl



# ============================================================ desen (matplotlib)
KIND_COLOR = {"perf": "#1f77b4", "dec": "#2ca02c", "cutit": "#d62728", "crest": "#9467bd", "deci": "#17becf"}


def strip_outline(res):
    """Conturul benzii in planul benzii: lista de puncte (cu treapta cutitului de pas)."""
    p, B, kw, W, b = res["p"], res["B"], res["kw"], res["W"], res["b"]
    if res.get("blank"):
        return [(-p / 2, 0), (p / 2, 0), (p / 2, B), (-p / 2, B)]
    xa = -p - W / 2 - b
    xb = res["nst"] * p + W / 2 + p / 2                      # + o pozitie dupa ultimul pas (scheletul)
    if kw > 0:
        return [(xa, 0), (xb, 0), (xb, B - kw), (-p / 2, B - kw), (-p / 2, B), (xa, B)]
    return [(xa, 0), (xb, 0), (xb, B), (xa, B)]


def draw_plan(ax, res, title=True):
    """Planul benzii: la fiecare pas, contururile taiate pana acolo (umplute), axele pasilor, pilotii, centrul
    de presiune."""
    from matplotlib.collections import PolyCollection
    from matplotlib.colors import to_rgba
    from matplotlib.patches import Polygon as MPoly
    ax.clear()
    ax.set_aspect("equal")
    ax.axis("off")
    p, B = res["p"], res["B"]
    base = {}                                       # contururile o singura data, apoi doar deplasate
    for op in res["ops"]:
        base[op["id"]] = np.asarray(segs_pts(op["cut"] if op["kind"] != "cutit" else op["punch"]), float)
    vs, fcs, ecs = [], [], []                       # o singura colectie, in ordinea de desenare (rapid la tole)
    o = strip_outline(res)
    ax.add_patch(MPoly(o, closed=True, fc="#f4ecd8", ec="#555", lw=1.2, zorder=1))
    for k in range(1, res["nst"] + 1):
        x = (k - 1) * p
        ax.plot([x, x], [-4, B + 4], color="#999", lw=0.6, ls=(0, (6, 3, 1, 3)), zorder=2)
        ax.text(x, -6, f"Pas {k}", ha="center", va="top", fontsize=8, color="#333")
        for op in res["ops"]:
            if op["step"] <= k:
                pts = base[op["id"]] + (x, 0.0)
                new = op["step"] == k
                if op["kind"] == "cutit":
                    if not new:
                        continue
                    pts[:, 1] = np.minimum(pts[:, 1], B)
                vs.append(pts)
                fcs.append(to_rgba(KIND_COLOR[op["kind"]], 0.55) if new else (1.0, 1.0, 1.0, 1.0))
                ecs.append(to_rgba(KIND_COLOR[op["kind"]], 0.55 if new else 1.0))
    ax.add_collection(PolyCollection(vs, facecolors=fcs, edgecolors=ecs, linewidths=1.0, zorder=3), autolim=False)
    xs_ = res["nst"] * p                                         # scheletul de deseu dupa ultimul pas
    rest = [base[op["id"]] + (xs_, 0.0) for op in res["ops"] if op["kind"] != "cutit"] if not res.get("blank") else []
    if rest:
        ax.add_collection(PolyCollection(rest, facecolors="white", edgecolors="#888", linewidths=0.8, zorder=3),
                          autolim=False)
    if not res.get("blank"):
        ax.text(xs_, -6, "deseu", ha="center", va="top", fontsize=8, color="#666")
    for q in res.get("pins", []):
        ax.add_patch(__import__("matplotlib.patches", fromlist=["Circle"]).Circle(q, 3.0, fc="#555", zorder=5))
    if res["kw"] and not res.get("blank"):                       # treapta de oprire din rigla de spate
        from matplotlib.patches import Rectangle as _R
        ax.add_patch(_R((p / 2, B - res["kw"]), 2.5 * p, res["kw"] + 3, fc="#555", ec="k", lw=0.8, zorder=4))
        ax.annotate("opritor (treapta in rigla)", (p / 2, B + 1), (p / 2 + 4, B + 5), fontsize=7, color="#333",
                    arrowprops=dict(arrowstyle="->", lw=0.7), zorder=6)
    xd = (res["dec_step"] - 1) * p
    for pl in res["pilots"]:
        ax.plot([pl["c"][0] + xd], [pl["c"][1]], "o", ms=5, mfc="#ff7f0e", mec="k", zorder=5)
    ax.plot([res["cp"][0]], [res["cp"][1]], "+", ms=14, mew=2, color="#c00", zorder=6)
    ax.text(res["cp"][0], res["cp"][1] + 2, " CP", color="#c00", fontsize=8, zorder=6)
    if title and res.get("blank"):
        ax.set_title(f"Semifabricat {fnum(p)} x {fnum(B)} mm (presa manuala, 3 stifturi), unghi "
                     f"{fnum(res['ang'])}°, folosire {fnum(100 * res['eta'], 1)}%", fontsize=9)
    elif title:
        ax.set_title(f"Banda B = {fnum(B)} mm, pas p = {fnum(p)} mm, unghi {fnum(res['ang'])}°, "
                     f"folosire {fnum(100 * res['eta'], 1)}%", fontsize=9, pad=16)
    xs, ys = zip(*o)
    ax.set_xlim(min(xs) - 5, max(xs) + 5)
    ax.set_ylim(-12, B + 8)


# ============================================================ export DXF
def _add_segs(msp, segs, layer):
    ci = is_circle(segs)
    if ci:
        msp.add_circle(ci[0], ci[1], dxfattribs={"layer": layer})
        return
    for g in segs:
        if g["k"] == "L":
            if math.dist(g["s"], g["e"]) > 1e-9:
                msp.add_line(g["s"], g["e"], dxfattribs={"layer": layer})
        else:
            a1, a2 = math.degrees(_ang(g["s"], g["c"])), math.degrees(_ang(g["e"], g["c"]))
            if not g["ccw"]:
                a1, a2 = a2, a1
            msp.add_arc(g["c"], g["R"], a1 % 360, a2 % 360, dxfattribs={"layer": layer})


def _new_doc():
    doc = geom.new_doc()
    for name, col in (("CONTUR", 7), ("PLACA", 7), ("DESCHIDERI", 4), ("POANSON", 3), ("PILOTI", 30),
                      ("AXE", 1), ("TEXT", 2), ("CANAL", 8), ("BANDA", 8)):
        if name not in doc.layers:
            doc.layers.add(name, color=col)
    return doc


def _text(msp, txt, x, y, h=2.5, layer="TEXT", align=None):
    t = msp.add_text(txt, height=h, dxfattribs={"layer": layer})
    from ezdxf.enums import TextEntityAlignment
    t.set_placement((x, y), align=align or TextEntityAlignment.LEFT)
    return t


def _dim(msp, p1, p2, base, angle=0):
    d = msp.add_linear_dim(base=base, p1=p1, p2=p2, angle=angle, dimstyle="EZDXF",
                           override=geom.dim_override(h=2.5, dec=2, strip_zeros=True))
    d.render()


def _plate_doc(res, which):
    """Placa taietoare ('die') sau placa de ghidare ('guide'); originea = axa presei (centrul de presiune)."""
    doc = _new_doc()
    msp = doc.modelspace()
    cx, cy = res["cp"]
    X, Y = res["PLx"] / 2, res["PLy"] / 2
    msp.add_lwpolyline([(-X, -Y), (X, -Y), (X, Y), (-X, Y)], close=True, dxfattribs={"layer": "PLACA"})
    p = res["p"]
    for o in res["ops"]:
        if res.get("comb") and o["kind"] != "dec":
            continue                          # combinata: in matrita doar deschiderea piesei (aruncatorul e in ea)
        segs = o["die"] if which == "die" else o["punch"]
        _add_segs(msp, segs_xform(segs, 0, (o["step"] - 1) * p - cx, -cy), "DESCHIDERI")
    if which == "guide":
        for pl in res["pilots"]:
            q = (pl["c"][0] + (res["dec_step"] - 1) * p - cx, pl["c"][1] - cy)
            msp.add_circle(q, pl["d"] / 2, dxfattribs={"layer": "PILOTI"})
        g = 0.25                                                  # jocul benzii intre riglele de ghidare
        xa, xb = -X, X
        msp.add_line((xa, -cy - g), (xb, -cy - g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
        if res["kw"] > 0:
            xs = p / 2 - cx
            msp.add_line((xa, res["B"] - cy + g), (xs, res["B"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
            msp.add_line((xs, res["B"] - cy + g), (xs, res["B"] - res["kw"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
            msp.add_line((xs, res["B"] - res["kw"] - cy + g), (xb, res["B"] - res["kw"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
        else:
            msp.add_line((xa, res["B"] - cy + g), (xb, res["B"] - cy + g), dxfattribs={"layer": "CANAL", "linetype": "DASHED"})
    msp.add_line((-6, 0), (6, 0), dxfattribs={"layer": "AXE"})
    msp.add_line((0, -6), (0, 6), dxfattribs={"layer": "AXE"})
    _text(msp, "axa presei (CP)", 2, 2, 2.0)
    _dim(msp, (-X, -Y), (X, -Y), (0, -Y - 10))
    _dim(msp, (X, -Y), (X, Y), (X + 10, 0), angle=90)
    if which == "die" and res.get("comb"):
        t = (f"MATRITA (sus) {fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])}   deschiderea = cota piesei   "
             f"margine min. {fnum(res['m'])}   in ea aruncatorul si poansoanele de perforare")
    elif which == "die":
        t = (f"PLACA TAIETOARE {fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])}   "
             f"joc z = {fnum(res['z'], 3)} (j = {fnum(res['j'], 3)} pe parte)   margine min. {fnum(res['m'])}")
    else:
        t = (f"PLACA DE GHIDARE {fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hg'])}   "
             "deschideri = cota poansoanelor (ajustaj H7/h6)   canal banda punctat")
    _text(msp, t, -X, Y + 6, 3.0)
    return doc


def _part_doc(res, kind):
    """Stanta combinata: 'pm' = poansonul-matrita (jos: exterior = piesa - j, gauri = gaura + j) sau
    'ej' = aruncatorul (sus: exterior = piesa - EJECT_GAP, gauri = cota poansoanelor). Originea = axa presei."""
    doc = _new_doc()
    msp = doc.modelspace()
    cx, cy = res["cp"]
    dec = [o for o in res["ops"] if o["kind"] == "dec"][0]
    perf = [o for o in res["ops"] if o["kind"] == "perf"]
    if kind == "pm":
        ext, holes = dec["punch"], [o["die"] for o in perf]
        t = (f"POANSON-MATRITA (jos): exterior = piesa - j ({fnum(res['j'], 3)} pe parte), gauri = gaura + j "
             f"(deseurile cad prin ele, cu degajare sub muchie)   perete minim {fnum(res['dmin'])}")
    else:
        ext, holes = segs_offset(dec["cut"], -EJECT_GAP), [o["punch"] for o in perf]
        t = (f"ARUNCATOR (sus, in matrita): exterior = piesa - {fnum(EJECT_GAP, 2)} pe parte, gauri = cota "
             "poansoanelor de perforare (ghidare); " +
             ("ELASTIC (arcuri / cauciuc) - presa manuala" if res.get("blank") else
              "RIGID, actionat de tijele de ejectie ale presei la revenire"))
    for segs in [ext] + holes:
        _add_segs(msp, segs_xform(segs, 0, -cx, -cy), "CONTUR")
    msp.add_line((-6, 0), (6, 0), dxfattribs={"layer": "AXE"})
    msp.add_line((0, -6), (0, 6), dxfattribs={"layer": "AXE"})
    x0, y0, x1, y1 = segs_bbox(segs_xform(ext, 0, -cx, -cy))
    _dim(msp, (x0, y0), (x1, y0), ((x0 + x1) / 2, y0 - 10))
    _dim(msp, (x1, y0), (x1, y1), (x1 + 10, (y0 + y1) / 2), angle=90)
    _text(msp, t, x0, y1 + 8, 2.5)
    return doc


def _strip_doc(res):
    doc = _new_doc()
    msp = doc.modelspace()
    p, B = res["p"], res["B"]
    msp.add_lwpolyline(strip_outline(res), close=True, dxfattribs={"layer": "BANDA"})
    for k in range(1, res["nst"] + 1):
        x = (k - 1) * p
        msp.add_line((x, -4), (x, B + 4), dxfattribs={"layer": "AXE"})
        _text(msp, f"Pas {k}", x - 4, -9, 2.5)
        for op in res["ops"]:
            if op["kind"] == "cutit":
                if op["step"] == k:
                    _add_segs(msp, segs_xform(op["cut"], 0, x, 0), "CONTUR")
                continue
            if op["step"] <= k:
                _add_segs(msp, segs_xform(op["cut"], 0, x, 0), "CONTUR")
    for op in res["ops"]:                                        # scheletul de deseu dupa ultimul pas
        if op["kind"] != "cutit" and not res.get("blank"):
            _add_segs(msp, segs_xform(op["cut"], 0, res["nst"] * p, 0), "CONTUR")
    for q in res.get("pins", []):
        msp.add_circle(q, 3.0, dxfattribs={"layer": "PILOTI"})
    xd = (res["dec_step"] - 1) * p
    for pl in res["pilots"]:
        msp.add_circle((pl["c"][0] + xd, pl["c"][1]), pl["d"] / 2, dxfattribs={"layer": "PILOTI"})
    cx, cy = res["cp"]
    msp.add_line((cx - 5, cy), (cx + 5, cy), dxfattribs={"layer": "AXE"})
    msp.add_line((cx, cy - 5), (cx, cy + 5), dxfattribs={"layer": "AXE"})
    _text(msp, "CP", cx + 1, cy + 1, 2.0)
    if res.get("blank"):
        _dim(msp, (-p / 2, B), (p / 2, B), (0, B + 8))
    else:
        _dim(msp, (0, B), (p, B), (p / 2, B + 8))
    o = strip_outline(res)
    _dim(msp, (o[0][0], 0), (o[0][0], B), (o[0][0] - 8, B / 2), angle=90)
    _text(msp, (f"SEMIFABRICAT {fnum(p)} x {fnum(B)} (presa manuala; 3 stifturi Ø6 de asezare)  " if res.get("blank")
                else f"BANDA B = {fnum(B)}  pas p = {fnum(p)}  ") + f"  punti a = {fnum(res['a'])}, b = {fnum(res['b'])}  "
               f"s = {fnum(res['prm']['s'])}  folosire {fnum(100 * res['eta'], 1)}%", o[0][0], B + 16, 3.0)
    return doc


def _punch_doc(res):
    """Poansoanele asezate in randuri, fiecare cu eticheta (pas, cota, pozitia fata de axa presei). Poansoanele
    identice (aceeasi forma, acelasi pas - ex. crestaturile unei tole) se deseneaza o singura data, cu numarul lor."""
    doc = _new_doc()
    msp = doc.modelspace()
    cx, cy = res["cp"]
    p, x, yrow, rowh = res["p"], 0.0, 0.0, 0.0
    con = res.get("con")
    groups = {}
    for o in res["ops"]:
        if res.get("comb") and o["kind"] == "dec":
            continue                                   # combinata: poansonul de decupare = poanson_matrita.dxf
        x0, y0, x1, y1 = segs_bbox(o["punch"])
        key = (o["kind"], o["step"], round(o["L"], 2), round(x1 - x0, 2), round(y1 - y0, 2))
        groups.setdefault(key, []).append(o)
    TH = 2.2
    for grp in groups.values():
        o = grp[0]
        n = len(grp)
        x0, y0, x1, y1 = segs_bbox(o["punch"])
        mx, my = (x0 + x1) / 2 + (o["step"] - 1) * p - cx, (y0 + y1) / 2 - cy
        pu = next((q for q in con["punches"] if q["op"] is o), None) if con else None
        ids = ", ".join(q["id"] for q in grp[:4]) + (f" ... ({n} buc.)" if n > 4 else f" ({n} buc.)" if n > 1 else "")
        lines = [f"{ids} {o['name'] if n == 1 else OP_KINDS.get(o['kind'], o['kind'])} - pas {o['step']}",
                 "poanson " + (contour_desc(o["punch"]) if o["kind"] not in ("dec", "deci") else
                               f"= piesa - j ({fnum(res['j'], 3)} pe parte)")]
        lines.append(f"centru X {fnum(mx)} Y {fnum(my)} fata de axa presei" if n == 1 else
                     f"{n} buc. identice - pozitiile: vezi portpoansonul")
        if con:
            lines.append(f"DREPT, L = {fnum(con['Lp'])}, {MATERIAL_PL['poanson']}")
            if pu and pu["M"]:
                lines.append(f"sus: filet M{pu['M']} adanc {fnum(2 * pu['M'])} (surub de retinere)")
            else:
                lines.append("presat H7/n6 in portpoanson (fara surub)")
            if pu and pu.get("ej"):
                e_ = pu["ej"][0]
                lines.append(f"aruncator cu arc: {len(pu['ej'])} x Ø{fnum(e_['d'])} H7 strapuns, locas arc "
                             f"Ø{fnum(e_['D'])} x {fnum(EJ_POCKET)} (sus)")
        tw = 0.62 * TH * max(len(s_) for s_ in lines)
        w = max(x1 - x0, tw)
        if x > 0 and x + w > 520:                      # rand nou: sub textele randului anterior
            x, yrow = 0.0, yrow - rowh - 30
            rowh = 0.0
        dx, dy = x - x0, yrow - y1                     # varful poansonului la yrow, textele dedesubt
        _add_segs(msp, segs_xform(o["punch"], 0, dx, dy), "POANSON")
        if o["kind"] == "dec":
            for pl in res["pilots"]:
                msp.add_circle((pl["c"][0] + dx, pl["c"][1] + dy), pl["d"] / 2, dxfattribs={"layer": "PILOTI"})
        if pu and pu["M"]:
            lx, ly = pu["at"][0] - (o["step"] - 1) * p + cx + dx, pu["at"][1] + cy + dy
            msp.add_circle((lx, ly), SCREWS[pu["M"]][3] / 2, dxfattribs={"layer": "PILOTI"})
            msp.add_arc((lx, ly), pu["M"] / 2, 0, 270, dxfattribs={"layer": "PILOTI"})
        for e_ in (pu or {}).get("ej", []):
            ex, ey = e_["x"] - (o["step"] - 1) * p + cx + dx, e_["y"] + cy + dy
            msp.add_circle((ex, ey), e_["d"] / 2, dxfattribs={"layer": "PILOTI"})
            msp.add_circle((ex, ey), e_["D"] / 2, dxfattribs={"layer": "PILOTI", "linetype": "DASHED"})
        for i, t_ in enumerate(lines):
            _text(msp, t_, x, yrow - (y1 - y0) - 6 - 4 * i, TH)
        rowh = max(rowh, y1 - y0 + 4 * len(lines))
        x += w + 12
    return doc


def plan_png(res, path, dpi=150):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(10, 3.6))
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0.01, 0.02, 0.98, 0.88])
    draw_plan(ax, res)
    fig.savefig(path, dpi=dpi)


def die_png(res, path, dpi=150):
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.patches import Polygon as MPoly, Rectangle
    fig = Figure(figsize=(7, 7 * res["PLy"] / res["PLx"] + 0.4))
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.9])
    ax.set_aspect("equal")
    ax.axis("off")
    X, Y = res["PLx"] / 2, res["PLy"] / 2
    ax.add_patch(Rectangle((-X, -Y), 2 * X, 2 * Y, fc="#e8e8e8", ec="k"))
    cx, cy = res["cp"]
    for o in res["ops"]:
        pts = segs_pts(segs_xform(o["die"], 0, (o["step"] - 1) * res["p"] - cx, -cy))
        ax.add_patch(MPoly(pts, closed=True, fc="white", ec=KIND_COLOR[o["kind"]], lw=1.2))
    ax.plot([0], [0], "+", ms=16, mew=2, color="#c00")
    ax.set_xlim(-X - 3, X + 3)
    ax.set_ylim(-Y - 3, Y + 3)
    ax.set_title(("Matrita (verde) si gaurile poansonului-matrita (albastru) " if res.get("comb") else "Placa taietoare ") +
                 f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])} mm "
                 "(+ = axa presei)", fontsize=9)
    fig.savefig(path, dpi=dpi)


# ============================================================ constructia stantei (placi, prinderi, coloane, degajare)
# surub ISO 4762 M: (gaura de trecere, lamaj Ø, adancime lamaj, burghiu pentru filet)
SCREWS = {4: (4.5, 8.0, 4.5, 3.3), 5: (5.5, 10.0, 5.5, 4.2), 6: (6.6, 11.0, 6.5, 5.0), 8: (9.0, 15.0, 8.5, 6.8),
          10: (11.0, 18.0, 10.5, 8.5), 12: (13.5, 20.0, 12.5, 10.2), 16: (17.5, 26.0, 16.5, 14.0)}
SCREW_L = [10, 12, 16, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 180, 200]
DOWEL_L = [12, 16, 20, 24, 30, 36, 40, 45, 50, 60, 70, 80, 90, 100, 120]
SCREW_PITCH = {6: 60.0, 8: 80.0, 10: 90.0, 12: 100.0, 16: 110.0}   # distanta maxima intre suruburi pe contur [mm]
LSEG = 300.0          # lungimea maxima a unei bucati de placa activa calita (altfel: segmente) [mm]
SEG_WALL = (15.0, 12.0, 10.0, 8.0)   # peretele minim intre imbinarea segmentelor si o deschidere [mm]
COLUMNS = [(125, 20, 32), (200, 25, 38), (315, 32, 48), (1e9, 40, 58)]   # latura max placa -> Ø coloana, Ø bucsa
BASE_H = [(220, 30), (320, 35), (450, 40), (1e9, 50)]                    # latura max placa de baza -> grosime
COLOANE = [("diag", "2 coloane pe diagonala"), ("spate", "2 coloane in spate"), ("4", "4 coloane")]
SPRINGS = [(500, 16), (800, 20), (1300, 25), (2100, 32), (3300, 40), (5000, 50)]   # arc ISO 10243 rosu: forta la ~25%
CLEAR_UP = 8.0        # portpoanson - placa de ghidare la punctul mort inferior [mm]
RET_MAX = 8           # cele mai multe piese retinute in gura activa fara avertisment
PENETR = 1.0          # patrunderea poansonului in placa taietoare / a poansonului-matrita in matrita [mm]
SPRING_SPACE = 30.0   # stanta combinata: spatiul arcurilor sub desprinzator [mm]
HEAD_DK = {4: 7.0, 5: 8.5, 6: 10.0, 8: 13.0, 10: 16.0, 12: 18.0, 16: 24.0}   # Ø capului ISO 4762
EJ_POCKET = 12.0      # aruncatorul cu arc din poanson: adancimea locasului arcului (de sus) [mm]
EJ_OUT = 1.0          # cat iese stiftul aruncator din fata poansonului, in repaus [mm]
MATERIAL_PL = {"baza": "S355 (OL52)", "taietoare": "1.2379, calit 58-60 HRC", "ghidare": "C45",
               "rigle": "C45", "portpoanson": "C45", "presiune": "1.2842, calit 54-58 HRC",
               "poanson": "1.2379, calit 58-62 HRC", "aruncator": "1.2842, calit 54-58 HRC", "desprinzator": "C45"}


def land_auto(s):
    """Inaltimea portiunii cilindrice (latime de taiere) h din placa taietoare, dupa grosimea tablei."""
    return next(h for lim, h in ((1.0, 3.0), (2.0, 4.0), (3.0, 5.0), (5.0, 6.0), (1e9, 8.0)) if s <= lim + 1e-9)


def alfa_auto(s):
    """Unghiul de degajare (conul de sub latime) [grade]."""
    return 0.5 if s <= 2 else (1.0 if s <= 4 else 1.5)


def screw_size(L):
    return next(M for lim, M in ((100, 6), (200, 8), (320, 10), (500, 12), (1e9, 16)) if L <= lim)


def _std_len(v, table):
    return next((x for x in table if x >= v - 1e-9), table[-1])


def _std_down(v, table):
    return max([x for x in table if x <= v + 1e-9] or [table[0]])


def punch_ejectors(P, at, M, kind):
    """Aruncatoarele cu arc din fata poansonului (impiedica lipirea piesei / deseului de poanson, mai ales la tabla
    subtire unsa): stift Ø d cu cap Ø d+2, arc in locasul Ø d+3 x EJ_POCKET de sus (sprijinit pe placa de presiune).
    -> lista dict(x, y, d, D) (D = locasul arcului), poate fi goala daca poansonul e prea ingust."""
    from shapely.geometry import Point
    for d in (6, 5, 4, 3):
        D = d + 3.0
        reg = P.buffer(-(D / 2 + 1.5))
        if at and M:
            reg = reg.difference(Point(at).buffer(M / 2 + D / 2 + 1.5))
        if reg.is_empty or reg.area < 0.5:
            continue
        if P.area < 60 * d * d and d > 3:
            continue
        n = 2 if (kind in ("dec", "deci") and P.area > 1500) else 1
        pts = place_region(reg, n, 3 * D)
        if pts:
            return [dict(x=q[0], y=q[1], d=float(d), D=D) for q in pts]
    return []


def _union(geoms):
    from shapely.ops import unary_union
    from shapely.geometry import GeometryCollection
    g = [x for x in geoms if x is not None and not x.is_empty]
    return unary_union(g) if g else GeometryCollection()


def _poly_segs(poly):
    """Poligon shapely -> lant de linii (exteriorul)."""
    c = list(poly.exterior.coords)
    return [{"k": "L", "s": tuple(c[i]), "e": tuple(c[i + 1])} for i in range(len(c) - 1)]


def _offset_any(segs, d):
    try:
        return segs_offset(segs, d)
    except ValueError:
        return _poly_segs(segs_poly(segs).buffer(d, join_style=2))


def _r05(v):
    return round(v * 2) / 2


def place_ring(X, Y, e, targets, forb, clear, mind, taken=(), maxd=None):
    """Gauri pe conturul dreptunghiului +-(X-e), +-(Y-e) (daca nu se poate, putin mai spre interior): pentru fiecare
    tinta, cel mai apropiat punct aflat la >= clear de forb si la >= mind de gaurile deja puse (si de taken).
    -> (puncte, cate nu s-au gasit)."""
    from shapely.geometry import Point, Polygon
    out, miss = [], 0
    for tx, ty in targets:
        found = None
        for ee in (e, e + 4, e + 8, e + 12):
            if X - ee < 2 or Y - ee < 2:
                break
            ring = Polygon([(-X + ee, -Y + ee), (X - ee, -Y + ee), (X - ee, Y - ee), (-X + ee, Y - ee)]).exterior
            L = ring.length
            t0 = ring.project(Point(tx, ty))
            for k in range(0, int(min(L / 2, maxd or L)) + 1):
                for sg in ((1, -1) if k else (1,)):
                    q = ring.interpolate((t0 + sg * k) % L)
                    q = (_r05(q.x), _r05(q.y))
                    if (forb.is_empty or Point(q).distance(forb) >= clear - 0.3) and \
                            all(math.dist(q, o) >= mind - 1e-9 for o in out + list(taken)):
                        found = q
                        break
                if found:
                    break
            if found:
                break
        if found:
            out.append(found)
        else:
            miss += 1
    return out, miss


def place_region(region, n, mind):
    """Cel mult n puncte in regiune (shapely), cat mai departate intre ele (si de centru, primul)."""
    import shapely
    if region.is_empty:
        return []
    x0, y0, x1, y1 = region.bounds
    step = max(0.5, max(x1 - x0, y1 - y0) / 150)
    gx, gy = np.meshgrid(np.arange(x0, x1 + 1e-9, step), np.arange(y0, y1 + 1e-9, step), indexing="ij")
    shapely.prepare(region)
    A = np.stack([gx.ravel(), gy.ravel()], 1)
    A = A[shapely.contains_xy(region, A[:, 0], A[:, 1])]
    if not len(A):
        return []
    c = A.mean(0)
    out = [A[int(np.argmax(((A - c) ** 2).sum(1)))]]
    d = ((A - out[0]) ** 2).sum(1)
    while len(out) < n:
        i = int(np.argmax(d))
        if d[i] < mind ** 2:
            break
        out.append(A[i])
        d = np.minimum(d, ((A - A[i]) ** 2).sum(1))
    return [(_r05(float(x)), _r05(float(y))) for x, y in out]


def ring_targets(X, Y, e, pitch):
    """Gauri de prindere pe tot conturul (colturi + intermediare la cel mult pitch mm)."""
    ax, ay = X - e, Y - e
    nx = max(1, math.ceil(2 * ax / pitch))
    ny = max(1, math.ceil(2 * ay / pitch))
    pts = []
    for i in range(nx + 1):
        x = -ax + 2 * ax * i / nx
        pts += [(x, -ay), (x, ay)]
    for j in range(1, ny):
        y = -ay + 2 * ay * j / ny
        pts += [(-ax, y), (ax, y)]
    return pts


def seg_cuts(X, Y, holes, lseg):
    """Imbinarile placii active in segmente (linii x = c, departe de deschideri), fiecare bucata <= lseg.
    -> (lista c, peretele folosit) sau ([], None) daca placa e destul de scurta; None daca nu se poate."""
    from shapely.geometry import LineString
    if 2 * X <= lseg + 1e-6:
        return [], None
    Lmin = 60.0
    for w in SEG_WALL:
        xs = [float(c) for c in np.arange(-X + Lmin, X - Lmin + 1e-9, 0.5)
              if holes.is_empty or LineString([(c, -Y - 1), (c, Y + 1)]).distance(holes) >= w]
        if not xs:
            continue
        cuts, a = [], -X
        while X - a > lseg + 1e-6:              # cele mai putine bucati: imbinarea cat mai departe
            cand = [c for c in xs if a + Lmin <= c <= a + lseg + 1e-6]
            if not cand:
                break
            cuts.append(max(cand))
            a = cuts[-1]
        if X - a > lseg + 1e-6:
            continue
        n = len(cuts) + 1                       # apoi bucati cat mai egale, cu acelasi numar
        bal, a, ok = [], -X, True
        for k in range(1, n):
            ideal = -X + 2 * X * k / n
            cand = [c for c in xs if a + Lmin <= c <= a + lseg + 1e-6]
            if not cand:
                ok = False
                break
            c = min(cand, key=lambda c_: abs(c_ - ideal))
            bal.append(c)
            a = c
        if ok and X - a <= lseg + 1e-6:
            cuts = bal
        return cuts, w
    return None


def _corner_targets(X, Y, e, n):
    t = [(-X + e, -Y + e), (X - e, -Y + e), (X - e, Y - e), (-X + e, Y - e)]
    if n >= 6:
        t += [(0, -Y + e), (0, Y - e)] if X >= Y else [(-X + e, 0), (X - e, 0)]
    return t[:n]


def _H(kind, x, y, d, label, D=None, hidden=False, letter=""):
    return dict(kind=kind, x=x, y=y, d=d, D=D, label=label, hidden=hidden, letter=letter)


def bkey(pl):
    """Cheia de baza a placii (segmentele placii taietoare 'pt1', 'pt2'... -> 'pt')."""
    return pl.get("base") or pl["key"]


def _asp_warn(res):
    """Deseuri care se pot ridica odata cu poansonul: aspiratia mai mare decat retinerea si poanson fara aruncator."""
    ej = {pu["op"]["id"] for pu in res["con"]["punches"] if pu["ej"]}
    bad = [o["name"] for o in res["ops"] if o["id"] in res["ret"]["ops"] and o["id"] not in ej
           and res["ret"]["ops"][o["id"]]["asp"] < 1.5]
    return [f"{', '.join(bad[:3])}: deseul se poate ridica odata cu poansonul (retinere slaba, poanson fara aruncator)."
            ] if bad else []


def constructie(res, Hbi=None):
    """Constructia completa a stantei: placile (dimensiuni, grosimi, cotele z), gaurile de prindere (suruburi
    ISO 4762, stifturi ISO 8734), coloanele si bucsele, gaurile de cadere din placa de baza, degajarea (latime h +
    con alfa) numai in placa taietoare (la combinata: in gaurile poansonului-matrita), poansoane drepte retinute
    cu surub de sus. Prindere pe presa cu bride (fara cep): originea = axa presei = centrul de presiune.
    -> dict (plates, punches, cols, screws, heights, warn, ...)."""
    from shapely.geometry import Polygon, Point, box
    prm, s = res["prm"], res["prm"]["s"]
    comb, p = res.get("comb"), res["p"]
    cx, cy = res["cp"]
    X, Y = res["PLx"] / 2, res["PLy"] / 2
    Lmax = max(res["PLx"], res["PLy"])
    Hd, Hg = res["Hd"], res["Hg"]
    warn = []
    h = prm.get("h") or land_auto(s)
    al = prm.get("alfa") if prm.get("alfa") is not None else alfa_auto(s)
    if h > Hd - 5:
        warn.append(f"Latimea de taiere h = {fnum(h)} mm este prea mare pentru placa de {fnum(Hd)} mm.")
    if not 0 <= al <= 5:
        warn.append(f"Unghiul de degajare {fnum(al)} grade este neobisnuit (uzual 0,5 - 1,5).")
    widen = max(0.0, Hd - h) * math.tan(math.radians(al))       # cat se largeste deschiderea la fata de jos
    M = screw_size(Lmax)
    dthru, dcb, kcb, dtap = SCREWS[M]
    dw = M                                                       # stifturi cilindrice Ø = M
    e = math.ceil(max(dcb / 2 + 5, 1.6 * M) * 2) / 2              # distanta gaurilor de la marginea placii
    clear = max(dcb / 2 + 3, 1.5 * M)
    mind = 2.5 * M
    pitch = SCREW_PITCH[M]
    Dc, Db = next((c_, b_) for lim, c_, b_ in COLUMNS if Lmax <= lim)
    ec = Db / 2 + 6
    BX = 5 * math.ceil((X + ec + Db / 2 + 12) / 5)
    BY = 5 * math.ceil((Y + ec + Db / 2 + 12) / 5)
    Hb = next(hb for lim, hb in BASE_H if max(2 * BX, 2 * BY) <= lim)
    Hbi = float(Hbi or prm.get("Hb") or Hb)                      # placa de baza inferioara: dupa verificarea la incovoiere
    arr = prm.get("coloane") or "diag"
    corners = {"diag": [(-1, -1), (1, 1)], "spate": [(-1, 1), (1, 1)],
               "4": [(-1, -1), (1, -1), (1, 1), (-1, 1)]}.get(arr, [(-1, -1), (1, 1)])
    cols = []
    for i, (sx, sy) in enumerate(corners):
        d_ = Dc + (2 if arr != "4" and i == 1 else 0)            # diametre diferite: montaj intr-un singur fel
        xx = sx * (X + ec) - (5 if arr == "4" and i == 2 else 0)  # la 4 coloane: una deplasata 5 mm
        cols.append(dict(x=xx, y=sy * (Y + ec), d=d_, D=Db + (d_ - Dc)))

    def xy(segs, o):
        return segs_xform(segs, 0, (o["step"] - 1) * p - cx, -cy)

    ops = res["ops"]
    perf = [o for o in ops if o["kind"] == "perf"]
    dec = [o for o in ops if o["kind"] == "dec"][0]
    plates, punches, notes = [], [], []

    # ---- poansoanele: drepte pe toata lungimea, retinute de sus cu un surub in capatul lor
    from shapely.ops import polylabel
    pil = [Point(pl["c"][0] + (res["dec_step"] - 1) * p - cx, pl["c"][1] - cy).buffer(pl["d"] / 2 + 2)
           for pl in res["pilots"]]
    for o in ops:
        if comb and o["kind"] == "dec":
            continue                                             # combinata: poansonul de decupare = poansonul-matrita
        seg = xy(o["punch"], o)
        P = segs_poly(seg)
        Pz = P.difference(_union(pil)) if o["kind"] == "dec" and pil else P
        try:
            q = polylabel(Pz if Pz.geom_type == "Polygon" else max(Pz.geoms, key=lambda g: g.area), tolerance=0.05)
            r = Pz.exterior.distance(q) if Pz.geom_type == "Polygon" else P.exterior.distance(q)
            for g in getattr(Pz, "interiors", []):
                r = min(r, Polygon(g).exterior.distance(q))
        except Exception:
            q, r = None, 0.0
        Mr = max([m_ for m_ in (4, 5, 6, 8, 10, 12) if m_ <= r], default=None)
        at_ = (_r05(q.x), _r05(q.y)) if (q is not None and Mr) else None
        punches.append(dict(op=o, segs=seg, poly=P, M=Mr, at=at_, ej=punch_ejectors(Pz, at_, Mr, o["kind"])))

    # ---- cotele pe verticala (z = 0 = fata de sus a placii de baza inferioare), la punctul mort inferior
    Hp = _std_len(max(15.0, 0.7 * Hd), PLATE_STD)
    Hpr = 8.0 if res["F"] < 150e3 else 10.0
    Z = {}
    if comb:
        Hds = _std_len(max(12.0, 0.5 * Hd), PLATE_STD)
        Hpm = SPRING_SPACE + Hds
        Z["pm"] = (0.0, Hpm)
        zm = Hpm - PENETR
        Z["ds"] = (zm - s - Hds, zm - s)                          # desprinzatorul apasat (repaus: 1 mm peste poanson-matrita)
        Z["m"] = (zm, zm + Hd)
        Z["pp"] = (zm + Hd, zm + Hd + Hp)
        Lp = Hd + Hp                                              # poansoane de perforare: varful in fata matritei
    else:
        Hr = float(math.ceil(s + 3.0))
        Z["pt"] = (0.0, Hd)
        Z["rg"] = (Hd, Hd + Hr)
        Z["pg"] = (Hd + Hr, Hd + Hr + Hg)
        z0 = Hd + Hr + Hg + CLEAR_UP
        Z["pp"] = (z0, z0 + Hp)
        Lp = Hp + CLEAR_UP + Hg + Hr + PENETR
    Z["pr"] = (Z["pp"][1], Z["pp"][1] + Hpr)
    Z["bs"] = (Z["pr"][1], Z["pr"][1] + Hb)
    Z["bi"] = (-Hbi, 0.0)
    Hinch = Z["bs"][1] + Hbi
    Lcol = Hinch - 3.0
    for c_ in cols:
        c_["L"] = Lcol

    def plate(key, file, title, mat, H, zk, outlines, items, feats, extra=None, sec=None, Xh=None, Yh=None):
        plates.append(dict(key=key, file=file, title=title, mat=mat, H=H, z=Z[zk], outlines=outlines, items=items,
                           feats=feats, notes=extra or [], sec=sec, X=Xh, Y=Yh))

    hw = []                                                       # elementele de asamblare (3D / lista de componenta)

    def hw_scr(q, M_, L_, zh, up=True, what="surub"):
        """surub ISO 4762: capul sprijinit la cota zh; up = capul sus, tija in jos."""
        hw.append(dict(t="screw", x=q[0], y=q[1], M=M_, L=L_, zh=zh, up=up, what=what))

    def hw_dow(q, d_, L_, z0, what="stift"):
        hw.append(dict(t="dowel", x=q[0], y=q[1], d=d_, L=L_, z0=z0, what=what))

    rectP = rect_segs(-X, -Y, X, Y)
    rectB = rect_segs(-BX, -BY, BX, BY)
    bride = [rect_segs(-X, Y + 4, X, BY - 3), rect_segs(-X, -BY + 3, X, -Y - 4)]
    col_feats_i = [_H("col", c_["x"], c_["y"], c_["d"], f"Ø{fnum(c_['d'])} H7 coloana (presata)") for c_ in cols]
    col_feats_s = [_H("bush", c_["x"], c_["y"], c_["D"], f"Ø{fnum(c_['D'])} H7 bucsa de ghidare (coloana Ø{fnum(c_['d'])})")
                   for c_ in cols]

    # ---- suruburile de retinere a poansoanelor (prin placa de baza sus si placa de presiune)
    ret_bs, ret_pr = [], []
    for pu in punches:
        if pu["M"]:
            t_, D_, k_, _ = SCREWS[pu["M"]]
            hw_scr(pu["at"], pu["M"], _std_down(Hb - k_ + Hpr + 2 * pu["M"] - 1, SCREW_L), Z["bs"][1] - k_,
                   what="surub retinere poanson")
            ret_bs.append(_H("cb", pu["at"][0], pu["at"][1], t_, f"Ø{fnum(t_)} / lamaj Ø{fnum(D_)} x {fnum(k_)} "
                             f"(sus) - surub M{pu['M']} retinere poanson", D=D_))
            ret_pr.append(_H("thru", pu["at"][0], pu["at"][1], t_, f"Ø{fnum(t_)} - surub M{pu['M']} retinere poanson"))
    thin = [pu["op"]["name"] for pu in punches if not pu["M"]]
    if thin:
        names = ", ".join(thin[:4]) + (f" si inca {len(thin) - 4}" if len(thin) > 4 else "")
        warn.append(names + (" sunt prea subtiri" if len(thin) > 1 else " este prea subtire") +
                    " pentru un surub de retinere (M4 cere minim Ø8 inscris): presate H7/n6 in portpoanson - "
                    "verificati sa nu fie smulse la extragere (sau lipite / stift transversal).")

    def scr_len(clamp, eng):
        return _std_len(clamp + eng, SCREW_L)

    slug_pi = []                                                  # gaurile de cadere din placa de baza inferioara
    if comb:
        # ================= STANTA COMBINATA
        widen = max(0.0, Hpm - h) * math.tan(math.radians(al))   # conul merge pe toata inaltimea poansonului-matrita
        mat_seg = xy(dec["die"], dec)                             # deschiderea matritei = piesa (dreapta, aruncatorul)
        ej_seg = _offset_any(xy(dec["cut"], dec), -EJECT_GAP)
        col_seg = _offset_any(ej_seg, 3.0)                        # gulerul aruncatorului
        pock_seg = _offset_any(col_seg, 0.5)                      # buzunarul gulerului in portpoanson
        pm_seg = xy(dec["punch"], dec)
        pm_holes = [xy(o["die"], o) for o in perf]
        pm_rel = [_offset_any(sg, widen) for sg in pm_holes]
        slug_pi = [_offset_any(sg, widen + 1.0) for sg in pm_holes]
        punch_holes = [pu["segs"] for pu in punches]
        # -- sus: matrita + portpoanson + placa de presiune + placa de baza, suruburi de sus filetate in matrita
        forbU = _union([segs_poly(pock_seg).buffer(1.0)] + [segs_poly(sg) for sg in punch_holes])
        su, m1 = place_ring(X, Y, e, ring_targets(X, Y, e, pitch), forbU, clear, mind, maxd=0.45 * pitch)
        m1 = max(0, 4 - len(su))
        du, m2 = place_ring(X, Y, e, [(-X + e + 3 * M, -Y + e), (X - e - 3 * M, Y - e)], forbU, clear, mind, su)
        # -- tijele de aruncare (prin placa de baza, placa de presiune, portpoanson) pe gulerul aruncatorului
        Fa = res["Fa"]
        dr = 8.0 if Fa < 8e3 else 10.0
        regE = segs_poly(ej_seg).buffer(-(dr / 2 + 2)).difference(
            _union([segs_poly(sg).buffer(dr / 2 + 2) for sg in punch_holes]))
        nr = 3 if segs_poly(ej_seg).area > 3000 else 2
        rods = place_region(regE, nr, 3 * dr)
        if len(rods) < 2:
            warn.append("Aruncatorul este prea mic pentru doua tije de aruncare: verificati manual.")
        # -- jos: poansonul-matrita prins de jos pe placa de baza (suruburi filetate in el)
        Mpm = next((m_ for m_ in (10, 8, 6, 5) if m_ <= M), 6)
        regPM = None
        for m_ in (Mpm, 8, 6, 5, 4):
            if m_ > Mpm:
                continue
            w_ = m_ / 2 + max(3.0, 0.6 * m_)
            regPM = segs_poly(pm_seg).buffer(-w_).difference(_union([segs_poly(sg).buffer(w_) for sg in pm_rel]))
            pts_ = place_region(regPM, 6, 2 * m_)
            if len(pts_) >= 4:
                Mpm = m_
                break
        else:
            pts_ = place_region(regPM, 4, 2 * Mpm) if regPM is not None else []
        # cele mai departate puncte -> suruburi; urmatoarele -> stifturi (2 suruburi + 2 stifturi la piese mici)
        nsc = 4 if len(pts_) >= 6 else 2
        spm, dpm = pts_[:nsc], pts_[nsc:nsc + 2]
        if len(dpm) < 2:
            warn.append("Poansonul-matrita nu are loc pentru doua stifturi de centrare: verificati manual.")
        if len(spm) < 2:
            warn.append("Poansonul-matrita nu are loc pentru doua suruburi de prindere: verificati manual.")
        t2, D2, k2, dt2 = SCREWS[Mpm]
        # -- desprinzatorul elastic: arcuri + suruburi cu umar (limitare cursa)
        ds_open = _offset_any(pm_seg, 0.1)
        forbD = segs_poly(ds_open)
        plateR = box(-X, -Y, X, Y)
        sp, dsp, ns, Fs = [], None, 0, 0.0
        for cap, d_ in reversed(SPRINGS):                      # arcul cel mai mare care incape (cele mai putine arcuri)
            n_ = max(4, math.ceil(1.25 * res["Fe"] / cap))
            if n_ > 16:
                continue
            reg = plateR.buffer(-(d_ / 2 + 3)).difference(forbD.buffer(d_ / 2 + 3))
            pts_ = place_region(reg, n_, d_ + 6)
            if len(pts_) >= n_:
                sp, dsp, ns, Fs = pts_, d_, n_, 1.25 * res["Fe"] / n_
                break
        if not sp:
            dsp, ns = 16, 4
            Fs = 1.25 * res["Fe"] / ns
            warn.append("Arcurile desprinzatorului nu incap in jurul poansonului-matrita: mariti placa sau folositi "
                        "un tampon elastic (poliuretan).")
        Mu = 8 if Lmax <= 220 else 10                              # surub cu umar ISO 7379, Ø umar = Mu + 2
        regL = plateR.buffer(-(Mu + 4)).difference(_union([forbD.buffer(Mu + 4)] +
                                                          [Point(q).buffer(dsp / 2 + Mu + 4) for q in sp]))
        lim_ = place_region(regL, 4, 3 * Mu)
        m3 = 0
        m4 = 4 - len(lim_)
        if m1 or m2 or m3 or m4:
            warn.append("Nu s-au putut pune toate gaurile de prindere (placa prea mica / deschideri prea aproape de "
                        "margine): verificati desenele.")
        L_up = scr_len(Hb - kcb + Hpr + Hp, 1.5 * M)
        Ld_up = _std_len(Hb + Hpr + Hp + 1.5 * dw, DOWEL_L)
        # placi
        f_scr_bs = [_H("cb", *q, dthru, f"Ø{fnum(dthru)} / lamaj Ø{fnum(dcb)} x {fnum(kcb)} (sus) - surub M{M} x {L_up}",
                       D=dcb) for q in su]
        f_dow = [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift ISO 8734 Ø{fnum(dw)} x {Ld_up}") for q in du]
        f_rod = [_H("thru", *q, dr + 0.5, f"Ø{fnum(dr + 0.5)} - tija de aruncare Ø{fnum(dr)}") for q in rods]
        plate("bs", "placa_baza_sup.dxf", "PLACA DE BAZA SUPERIOARA", MATERIAL_PL["baza"], Hb, "bs", [rectB],
              bride and [(sg, "BRIDE", "DASHED") for sg in bride], f_scr_bs + f_dow + f_rod + ret_bs + col_feats_s,
              ["prindere pe culisoul presei cu bride pe marginile hasurate punctat (fara cep)",
               "tijele de aruncare: " + ("lovite de traversa de aruncare a presei la revenire" if not res.get("blank")
                                         else "apasate de un tampon elastic (arcuri / cauciuc) prins deasupra")],
              Xh=BX, Yh=BY)
        plate("pr", "placa_presiune.dxf", "PLACA DE PRESIUNE", MATERIAL_PL["presiune"], Hpr, "pr", [rectP], [],
              [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in su] + f_dow + f_rod + ret_pr, Xh=X, Yh=Y)
        plate("pp", "portpoanson.dxf", "PORTPOANSON", MATERIAL_PL["portpoanson"], Hp, "pp", [rectP],
              [(sg, "DESCHIDERI", None) for sg in punch_holes] + [(pock_seg, "ASCUNS", "DASHED")],
              [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in su] + f_dow + f_rod,
              [f"poansoane presate H7/m6 (deschideri = cota poansoanelor)",
               f"buzunar pentru gulerul aruncatorului (de jos), adancime {fnum(6 + s + PENETR + 1)} mm (punctat)"],
              sec=dict(holes=_union([segs_poly(sg) for sg in punch_holes] + [segs_poly(pock_seg)])), Xh=X, Yh=Y)
        plate("m", "matrita.dxf", "MATRITA (sus)", MATERIAL_PL["taietoare"], Hd, "m", [rectP],
              [(mat_seg, "DESCHIDERI", None)],
              [_H("tap", *q, dtap, f"M{M} - filet strapuns (suruburile de sus)", D=M) for q in su] + f_dow,
              ["deschiderea = cota piesei, DREAPTA pe toata inaltimea (in ea culiseaza aruncatorul)"],
              sec=dict(holes=segs_poly(mat_seg)), Xh=X, Yh=Y)
        plate("ej", "aruncator.dxf", "ARUNCATOR (in matrita)", MATERIAL_PL["aruncator"], Hd + 0.5 + 6, "m",
              [ej_seg, col_seg], [(sg, "DESCHIDERI", None) for sg in punch_holes],
              [_H("mark", *q, dr, f"asezarea tijei de aruncare Ø{fnum(dr)}") for q in rods],
              [f"corp = piesa - {fnum(EJECT_GAP, 2)} pe parte, inaltime {fnum(Hd + 0.5)} (iese 0,5 mm din matrita in "
               "repaus); guler +3 mm pe parte, grosime 6 mm (opritor pe fata de sus a matritei)",
               "gaurile = cota poansoanelor de perforare (le ghideaza)",
               ("RIGID: lovit prin tije de traversa presei la revenire" if not res.get("blank") else
                "ELASTIC: tijele apasate de un tampon elastic - forta Fa se aduna la forta presei")])
        f_pm_t = [_H("tap", *q, dt2, f"M{Mpm} - filet adancime {fnum(2 * Mpm)} (de jos)", D=Mpm, hidden=True) for q in spm]
        Ld_pm = _std_len(Hbi + 1.5 * Mpm, DOWEL_L)
        f_pm_d = [_H("dowel", *q, Mpm, f"Ø{fnum(Mpm)} H7 - stift ISO 8734 Ø{fnum(Mpm)} x {Ld_pm}") for q in dpm]
        plate("pm", "poanson_matrita.dxf", "POANSON-MATRITA (jos)", MATERIAL_PL["poanson"], Hpm, "pm",
              [pm_seg], [(sg, "DESCHIDERI", None) for sg in pm_holes] + [(sg, "DEGAJARE", "DASHED") for sg in pm_rel],
              f_pm_t + f_pm_d,
              [f"exterior = piesa - j, DREPT pe toata inaltimea {fnum(Hpm)} mm",
               f"gaurile = gaura + j: latime h = {fnum(h)} mm, apoi con {fnum(al, 2)} grade (punctat = fata de jos, "
               f"+{fnum(widen, 2)} mm pe parte)"],
              sec=dict(holes=_union([segs_poly(sg) for sg in pm_holes]), outline=segs_poly(pm_seg)))
        f_sp = [_H("pocket", *q, dsp + 1, f"Ø{fnum(dsp + 1)} x 10 adanc (de jos) - arc ISO 10243 Ø{fnum(dsp)}",
                   hidden=True) for q in sp]
        t3, D3, k3, dt3 = SCREWS[Mu]
        f_lim = [_H("tap", *q, dt3, f"M{Mu} - filet adancime {fnum(1.5 * Mu)} (de jos) - surub cu umar ISO 7379",
                    D=Mu, hidden=True) for q in lim_]
        plate("ds", "desprinzator.dxf", "DESPRINZATOR (elastic, jos)", MATERIAL_PL["desprinzator"], Hds, "ds",
              [rectP], [(ds_open, "DESCHIDERI", None)], f_sp + f_lim,
              [f"deschiderea = poansonul-matrita + 0,1 pe parte; in repaus fata de sus e cu 1 mm peste poansonul-matrita",
               f"{len(sp)} arcuri Ø{fnum(dsp)}: forta pe arc la precomprimare >= {fnum(Fs, 0)} N "
               f"(Fe = {fnum(res['Fe'] / 1000, 2)} kN, rezerva 25%) - alegeti arcul din catalog"],
              sec=dict(holes=segs_poly(ds_open)), Xh=X, Yh=Y)
        f_bi = ([_H("cb", *q, t2, f"Ø{fnum(t2)} / lamaj Ø{fnum(D2)} x {fnum(k2)} (jos) - surub M{Mpm} x "
                    f"{scr_len(Hbi - k2, 2 * Mpm)}", D=D2, hidden=True) for q in spm] +
                [_H("dowel", *q, Mpm, f"Ø{fnum(Mpm)} H7 - stift poanson-matrita") for q in dpm] +
                [_H("cb", *q, Mu + 2.5, f"Ø{fnum(Mu + 2.5)} / lamaj Ø{fnum(D3 + 4)} x {fnum(k3 + 2)} (jos) - surub cu "
                    f"umar Ø{fnum(Mu + 2)} / M{Mu}", D=D3 + 4, hidden=True) for q in lim_] + col_feats_i)
        plate("bi", "placa_baza_inf.dxf", "PLACA DE BAZA INFERIOARA", MATERIAL_PL["baza"], Hbi, "bi", [rectB],
              [(sg, "DESCHIDERI", None) for sg in slug_pi] + [(sg, "BRIDE", "DASHED") for sg in bride] +
              [(pm_seg, "ASCUNS", "DASHED")], f_bi,
              ["gaurile de cadere a deseurilor = gaura din poansonul-matrita + " + fnum(widen + 1.0, 2) + " mm pe parte",
               "arcurile desprinzatorului se sprijina pe fata de sus; prindere pe masa presei cu bride (punctat)"],
              sec=dict(holes=_union([segs_poly(sg) for sg in slug_pi])), Xh=BX, Yh=BY)
        for q in su:
            hw_scr(q, M, L_up, Z["bs"][1] - kcb)
        for q in du:
            hw_dow(q, dw, Ld_up, Z["bs"][1] - Ld_up)
        for q in spm:
            hw_scr(q, Mpm, scr_len(Hbi - k2, 2 * Mpm), -Hbi + k2, up=False)
        for q in dpm:
            hw_dow(q, Mpm, Ld_pm, -Hbi)
        for q in sp:
            hw.append(dict(t="spring", x=q[0], y=q[1], d=dsp, z0=0.0, z1=Z["ds"][0] + 10.0, what="arc desprinzator"))
        for q in lim_:
            hw.append(dict(t="shoulder", x=q[0], y=q[1], M=Mu, zh=-Hbi + k3 + 2, z1=Z["ds"][0], what="surub cu umar"))
        for q in rods:
            hw.append(dict(t="rod", x=q[0], y=q[1], d=dr, z0=Z["m"][1] + 6.0, z1=Z["bs"][1] + 5.0,
                           what="tija de aruncare"))
        screws = [("Suruburi sus (placa de baza - presiune - portpoanson - matrita)",
                   f"{len(su)} x M{M} x {L_up} ISO 4762, filetate in matrita; stifturi {len(du)} x Ø{fnum(dw)} x {Ld_up}"),
                  ("Prinderea poansonului-matrita", f"{len(spm)} x M{Mpm} x {scr_len(Hbi - k2, 2 * Mpm)} ISO 4762 de "
                   f"jos; stifturi {len(dpm)} x Ø{fnum(Mpm)} x {Ld_pm}"),
                  ("Desprinzator", f"{len(sp)} arcuri Ø{fnum(dsp)} ISO 10243 (>= {fnum(Fs, 0)} N fiecare la "
                   f"precomprimare); {len(lim_)} suruburi cu umar Ø{fnum(Mu + 2)} / M{Mu} ISO 7379"),
                  ("Tije de aruncare", f"{len(rods)} x Ø{fnum(dr)}")]
    else:
        # ================= STANTA PROGRESIVA
        die_segs = [(o, xy(o["die"], o)) for o in ops]
        rel = [_offset_any(sg, widen) for _, sg in die_segs]
        slug_pi = [_offset_any(sg, widen + 1.0) for _, sg in die_segs]
        g = 0.25
        yb0, yb1 = -cy - g, res["B"] - cy + g
        xs = p / 2 - cx              # treapta de oprire = capatul de iesire al cutitului de pas
        kw = res["kw"]
        band = box(-X - 1, yb0, X + 1, yb1)
        # placa taietoare din segmente (o placa calita lunga nu se poate trata / rectifica dintr-o bucata)
        lseg = float(prm.get("lseg") or LSEG)
        rel_u = _union([segs_poly(sg) for sg in rel])
        sc_ = seg_cuts(X, Y, rel_u, lseg)
        if sc_ is None:
            cuts, wseg = [], None
            warn.append(f"Placa taietoare ({fnum(2 * X)} mm) nu se poate imparti in segmente de cel mult {fnum(lseg)} mm "
                        "fara sa treaca imbinarea prin deschideri: mariti lungimea admisa a segmentului.")
        else:
            cuts, wseg = sc_
        joints = _union([box(c - clear, -Y - 1, c + clear, Y + 1) for c in cuts])
        forbL = _union([segs_poly(sg) for sg in slug_pi] + [band, joints])
        sl, m1 = place_ring(X, Y, e, ring_targets(X, Y, e, pitch), forbL, clear, mind, maxd=0.45 * pitch)
        m1 = max(0, 4 - len(sl))
        dl, m2 = place_ring(X, Y, e, [(-X + e + 3 * M, -Y + e), (X - e - 3 * M, Y - e)], forbL, clear, mind, sl)
        forbU = _union([pu["poly"] for pu in punches])
        su, m3 = place_ring(X, Y, e, ring_targets(X, Y, e, pitch), forbU, clear, mind, maxd=0.45 * pitch)
        m3 = max(0, 4 - len(su))
        du, m4 = place_ring(X, Y, e, [(-X + e + 3 * M, -Y + e), (X - e - 3 * M, Y - e)], forbU, clear, mind, su)
        if m1 or m2 or m3 or m4:
            warn.append("Nu s-au putut pune toate gaurile de prindere (placa prea mica / deschideri prea aproape de "
                        "margine): verificati desenele.")
        if min(Y + yb0, Y - yb1) < dcb + 4:
            warn.append(f"Riglele de ghidare au sub {fnum(dcb + 4)} mm latime: suruburile M{M} abia incap - "
                        "mariti marginea placii.")
        L_lo = scr_len(Hg - kcb + Hr + Hd, 1.5 * M)
        Ld_lo = _std_len(Hg + Hr + Hd + 1.5 * dw, DOWEL_L)
        L_up = scr_len(Hb - kcb + Hpr, min(1.5 * M, Hp - 2))
        Ld_up = _std_len(Hb + Hpr + min(Hp, 1.5 * dw), DOWEL_L)
        # rigle: fata / spate (spatele are treapta dupa cutitul de pas)
        front = rect_segs(-X, -Y, X, yb0)
        if kw > 0 and -X < xs < X:
            yk = res["B"] - kw - cy + g
            back = [{"k": "L", "s": a_, "e": b_} for a_, b_ in zip(
                [(-X, yb1), (xs, yb1), (xs, yk), (X, yk), (X, Y), (-X, Y)],
                [(xs, yb1), (xs, yk), (X, yk), (X, Y), (-X, Y), (-X, yb1)])]
        else:
            back = rect_segs(-X, yb1, X, Y)
        f_scr_pg = [_H("cb", *q, dthru, f"Ø{fnum(dthru)} / lamaj Ø{fnum(dcb)} x {fnum(kcb)} (sus) - surub M{M} x {L_lo}",
                       D=dcb) for q in sl]
        f_thr_l = [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in sl]
        f_dow_l = [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift ISO 8734 Ø{fnum(dw)} x {Ld_lo}") for q in dl]
        f_scr_bs = [_H("cb", *q, dthru, f"Ø{fnum(dthru)} / lamaj Ø{fnum(dcb)} x {fnum(kcb)} (sus) - surub M{M} x {L_up}",
                       D=dcb) for q in su]
        f_dow_u = [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift ISO 8734 Ø{fnum(dw)} x {Ld_up}") for q in du]
        punch_segs = [pu["segs"] for pu in punches]
        plate("bs", "placa_baza_sup.dxf", "PLACA DE BAZA SUPERIOARA", MATERIAL_PL["baza"], Hb, "bs", [rectB],
              [(sg, "BRIDE", "DASHED") for sg in bride], f_scr_bs + f_dow_u + ret_bs + col_feats_s,
              ["prindere pe culisoul presei cu bride pe marginile punctate (fara cep); axa presei = 0,0"],
              Xh=BX, Yh=BY)
        plate("pr", "placa_presiune.dxf", "PLACA DE PRESIUNE", MATERIAL_PL["presiune"], Hpr, "pr", [rectP],
              [(sg, "ASCUNS", "DASHED") for sg in punch_segs],
              [_H("thru", *q, dthru, f"Ø{fnum(dthru)} - surub M{M}") for q in su] + f_dow_u + ret_pr,
              ["preia apasarea poansoanelor (punctat = capetele lor)"], Xh=X, Yh=Y)
        plate("pp", "portpoanson.dxf", "PORTPOANSON", MATERIAL_PL["portpoanson"], Hp, "pp", [rectP],
              [(sg, "DESCHIDERI", None) for sg in punch_segs],
              [_H("tap", *q, dtap, f"M{M} - filet strapuns (suruburile de sus)", D=M) for q in su] + f_dow_u,
              ["poansoane drepte presate H7/m6 (deschideri = cota poansoanelor)"],
              sec=dict(holes=_union([pu["poly"] for pu in punches])), Xh=X, Yh=Y)
        guide_items = [(sg, "DESCHIDERI", None) for sg in punch_segs] + [
            (rect_segs(-X, yb0, X, yb1), "CANAL", "DASHED")]
        plate("pg", "placa_ghidare.dxf", "PLACA DE GHIDARE (fixa)", MATERIAL_PL["ghidare"], Hg, "pg", [rectP],
              guide_items, f_scr_pg + f_dow_l,
              ["deschideri = cota poansoanelor (ajustaj H7/h6); punctat = canalul benzii (in rigle)"],
              sec=dict(holes=_union([pu["poly"] for pu in punches])), Xh=X, Yh=Y)
        plate("rg", "rigle.dxf", f"RIGLE DE GHIDARE A BENZII (2 buc.)", MATERIAL_PL["rigle"], Hr, "rg", [front, back],
              [], f_thr_l + f_dow_l,
              [f"canalul benzii: latime B + 2 x {fnum(g, 2)} = {fnum(res['B'] + 2 * g)} mm, inaltime {fnum(Hr)} mm" +
               (f"; OPRITOR: treapta de {fnum(kw)} mm in rigla de spate la X = {fnum(xs)} (capatul de iesire al "
                "cutitului de pas): umarul taiat de cutit se opreste in ea dupa fiecare avans, la pornire se opreste "
                "tot aici capatul benzii" if kw > 0 else "")],
              sec=dict(outline=_union([segs_poly(front), segs_poly(back)])))
        pt_note = (f"deschideri = cu jocul inclus; latime de taiere h = {fnum(h)} mm, apoi con de degajare "
                   f"{fnum(al, 2)} grade pana jos (punctat = fata de jos, +{fnum(widen, 2)} mm pe parte)")
        seg_feats_bi, seg_hw = [], []
        if not cuts:
            plate("pt", "placa_taietoare.dxf", "PLACA TAIETOARE", MATERIAL_PL["taietoare"], Hd, "pt", [rectP],
                  [(sg, "DESCHIDERI", None) for _, sg in die_segs] + [(sg, "DEGAJARE", "DASHED") for sg in rel],
                  f_thr_l + f_dow_l, [pt_note],
                  sec=dict(holes=_union([segs_poly(sg) for _, sg in die_segs])), Xh=X, Yh=Y)
        else:
            # fiecare segment: prins si centrat singur pe placa de baza (2 suruburi de jos + 2 stifturi), apoi
            # strans si de suruburile pachetului (ghidare - rigle - segmente - baza)
            edges = [-X] + cuts + [X]
            nseg = len(edges) - 1
            Ms = next((m_ for m_ in (12, 10, 8) if m_ <= M), 8)
            ts, Ds, ks, dts = SCREWS[Ms]
            Lss = scr_len(Hbi - ks, 1.5 * Ms)
            Lds = _std_len(3 * Ms, DOWEL_L)
            taken = list(sl) + list(dl)
            for i in range(nseg):
                xa, xb = edges[i], edges[i + 1]
                inside = lambda q: xa <= q[0] <= xb  # noqa: E731
                its = [(sg, "DESCHIDERI", None) for _, sg in die_segs if xa < segs_poly(sg).centroid.x < xb]
                its += [(sg, "DEGAJARE", "DASHED") for sg in rel if xa < segs_poly(sg).centroid.x < xb]
                hole_s = _union([segs_poly(sg) for _, sg in die_segs if xa < segs_poly(sg).centroid.x < xb])
                reg = box(xa + e, -Y + e, xb - e, Y - e).difference(
                    _union([joints] + [segs_poly(sg).buffer(clear) for sg in slug_pi] +
                           [Point(q).buffer(mind) for q in taken]))
                own = place_region(reg, 4, 2 * mind)
                ds_, ss_ = own[:2], own[2:4]
                if len(own) < 4:
                    warn.append(f"Segmentul {i + 1} al placii taietoare nu are loc pentru 2 suruburi + 2 stifturi proprii.")
                taken += own
                fs = [f for f in f_thr_l + f_dow_l if inside((f["x"], f["y"]))]
                fs += [_H("dowel", *q, Ms, f"Ø{fnum(Ms)} H7 x {fnum(1.5 * Ms)} adanc (de jos) - stift ISO 8734 "
                          f"Ø{fnum(Ms)} x {Lds} (centrare segment)", hidden=True) for q in ds_]
                fs += [_H("tap", *q, dts, f"M{Ms} - filet adancime {fnum(1.5 * Ms)} (de jos) - surub segment",
                          D=Ms, hidden=True) for q in ss_]
                rect_i = rect_segs(xa, -Y, xb, Y)
                plate(f"pt{i + 1}", f"placa_taietoare_s{i + 1}.dxf", f"PLACA TAIETOARE - SEGMENT {i + 1}/{nseg}",
                      MATERIAL_PL["taietoare"], Hd, "pt", [rect_i], its, fs,
                      [pt_note,
                       f"segment {i + 1} din {nseg}: X de la {fnum(xa)} la {fnum(xb)} fata de axa presei (lungime "
                       f"{fnum(xb - xa)} mm); fetele de imbinare rectificate, perpendiculare pe fata de sus",
                       "segmentele se monteaza cap la cap pe placa de baza, se rectifica impreuna pe fata de sus; "
                       f"prins singur cu {len(ss_)} suruburi M{Ms} de jos si centrat cu {len(ds_)} stifturi"],
                      sec=dict(holes=hole_s, outline=box(xa, -Y, xb, Y)), Xh=(xb - xa) / 2, Yh=Y)
                plates[-1]["base"] = "pt"
                plates[-1]["seg"] = (i + 1, nseg, xa, xb)
                seg_feats_bi += [_H("cb", *q, ts, f"Ø{fnum(ts)} / lamaj Ø{fnum(Ds)} x {fnum(ks)} (jos) - surub M{Ms} x "
                                    f"{Lss} segment placa taietoare", D=Ds, hidden=True) for q in ss_]
                seg_feats_bi += [_H("dowel", *q, Ms, f"Ø{fnum(Ms)} H7 - stift segment placa taietoare") for q in ds_]
                seg_hw += [dict(t="screw", x=q[0], y=q[1], M=Ms, L=Lss, zh=-Hbi + ks, up=False, what="surub segment")
                           for q in ss_]
                seg_hw += [dict(t="dowel", x=q[0], y=q[1], d=Ms, L=Lds, z0=1.5 * Ms - Lds, what="stift segment")
                           for q in ds_]
            notes.append(f"placa taietoare din {nseg} segmente (lungime maxima {fnum(lseg)} mm, perete minim "
                         f"{fnum(wseg)} mm la imbinare)")
        plate("bi", "placa_baza_inf.dxf", "PLACA DE BAZA INFERIOARA", MATERIAL_PL["baza"], Hbi, "bi", [rectB],
              [(sg, "DESCHIDERI", None) for sg in slug_pi] + [(sg, "BRIDE", "DASHED") for sg in bride],
              [_H("tap", *q, dtap, f"M{M} - filet strapuns (suruburile placii taietoare)", D=M) for q in sl] +
              [_H("dowel", *q, dw, f"Ø{fnum(dw)} H7 - stift placa taietoare") for q in dl] + seg_feats_bi + col_feats_i,
              ["gaurile de cadere = deschiderea placii taietoare + " + fnum(widen + 1.0, 2) + " mm pe parte",
               "prindere pe masa presei cu bride pe marginile punctate"],
              sec=dict(holes=_union([segs_poly(sg) for sg in slug_pi])), Xh=BX, Yh=BY)
        hw.extend(seg_hw)
        for q in sl:
            hw_scr(q, M, L_lo, Z["pg"][1] - kcb)
        for q in dl:
            hw_dow(q, dw, Ld_lo, Z["pg"][1] - Ld_lo)
        for q in su:
            hw_scr(q, M, L_up, Z["bs"][1] - kcb)
        for q in du:
            hw_dow(q, dw, Ld_up, Z["bs"][1] - Ld_up)
        screws = [("Suruburi jos (ghidare - rigle - placa taietoare - baza)",
                   f"{len(sl)} x M{M} x {L_lo} ISO 4762, filetate in placa de baza; stifturi {len(dl)} x Ø{fnum(dw)} x {Ld_lo}"),
                  ("Suruburi sus (baza - presiune - portpoanson)",
                   f"{len(su)} x M{M} x {L_up} ISO 4762, filetate in portpoanson; stifturi {len(du)} x Ø{fnum(dw)} x {Ld_up}")]
        if cuts:
            nss = sum(1 for q in seg_hw if q["t"] == "screw")
            nds = sum(1 for q in seg_hw if q["t"] == "dowel")
            screws.append((f"Segmentele placii taietoare ({len(cuts) + 1} buc.)",
                           f"{nss} x M{Ms} x {Lss} ISO 4762 de jos (filetate in segmente); stifturi {nds} x Ø{fnum(Ms)} x {Lds}"))
    # ordinea placilor de jos in sus (pentru sectiune / fisa)
    order = ["bi", "pm", "ds", "pt", "rg", "pg", "m", "pp", "pr", "bs"]
    plates.sort(key=lambda q: order.index(bkey(q)) if bkey(q) in order else 99)
    ret_txt = "; ".join(f"{pu['op']['id']}: M{pu['M']}" if pu["M"] else f"{pu['op']['id']}: presat"
                        for pu in punches)
    zpp1 = Z["pp"][1]
    nej, dej = 0, set()
    for pu in punches:
        for e_ in pu["ej"]:
            z_face = zpp1 - Lp
            hw.append(dict(t="ejpin", x=e_["x"], y=e_["y"], d=e_["d"], z0=z_face - EJ_OUT,
                           z1=zpp1 - EJ_POCKET + 3.0, what="aruncator cu arc"))
            hw.append(dict(t="spring", x=e_["x"], y=e_["y"], d=e_["D"] - 0.5, z0=zpp1 - EJ_POCKET + 3.0, z1=zpp1,
                           what="arc aruncator"))
            nej += 1
            dej.add(e_["d"])
    if nej:
        screws.append(("Aruncatoare cu arc in poansoane",
                       f"{nej} stifturi Ø{'/'.join(fnum(d_) for d_ in sorted(dej))} cu cap (ies {fnum(EJ_OUT)} mm din "
                       f"fata poansonului) + arc in locasul de sus Ø d+3 x {fnum(EJ_POCKET)}, sprijinit pe placa de "
                       "presiune: desprind piesa / deseul lipit de poanson"))
    noej = [pu["op"]["id"] for pu in punches if not pu["ej"]]
    if noej:
        notes.append("fara aruncator (poanson prea ingust): " + ", ".join(noej[:6]) +
                     (f" ... inca {len(noej) - 6}" if len(noej) > 6 else ""))
    for pl in plates:                                             # adancimile gaurilor (pentru 3D / FreeCAD)
        for f_ in pl["feats"]:
            f_["dp"] = None
            lab = f_["label"].replace(",", ".")
            m_ = (re.search(r"lamaj Ø[\d.]+ x ([\d.]+)", lab) if f_["kind"] == "cb" else
                  re.search(r"adancime ([\d.]+)", lab) if f_["kind"] == "tap" else
                  re.search(r"x ([\d.]+) adanc", lab) if f_["kind"] in ("pocket", "dowel") else None)
            if m_:
                f_["dp"] = float(m_.group(1))
    Cmin = PENETR + s + 1.0
    Cmax = (PENETR + Hr + Hg - 3.0) if not comb else None
    con = dict(plates=plates, punches=punches, cols=cols, Dc=Dc, Db=Db, BX=BX, BY=BY, Hb=Hb, Hbi=Hbi, Hp=Hp, Hpr=Hpr,
                Hr=(Z["rg"][1] - Z["rg"][0]) if "rg" in Z else 0.0, Z=Z, Hinch=Hinch, Lp=Lp, Lcol=Lcol, h=h,
                alfa=al, widen=widen, M=M, screws=screws, ret_txt=ret_txt, Cmin=Cmin, Cmax=Cmax, warn=warn,
                arr=arr, slug=slug_pi, Hrel=Z["pm"][1] if comb else Hd, hw=hw, notes=notes,
                pock=(Z["pp"][0], 6 + s + PENETR + 1) if comb else None)
    con["ysec"] = _sec_y(con)
    return con


# ---------------------------------------------------------------- desenele placilor
def _con_layers(doc):
    for name, col, lt in (("DEGAJARE", 6, "DASHED"), ("ASCUNS", 8, "DASHED"), ("BRIDE", 8, "DASHED"),
                          ("GAURI", 5, None), ("FILET", 3, None), ("LAMAJ", 5, None), ("HASURA", 8, None),
                          ("SECTIUNE", 7, None), ("SURUBURI", 3, None), ("STIFTURI", 1, None), ("COLOANE", 4, None)):
        if name not in doc.layers:
            doc.layers.add(name, color=col)


def _seg_lt(msp, segs, layer, lt=None):
    n0 = len(msp)
    _add_segs(msp, segs, layer)
    if lt:
        for e_ in list(msp)[n0:]:
            e_.dxf.linetype = lt


def _feat_draw(msp, f):
    x, y = f["x"], f["y"]
    lt = {"linetype": "DASHED"} if f["hidden"] else {}
    k = f["kind"]
    if k == "tap":
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "GAURI", **lt})
        msp.add_arc((x, y), f["D"] / 2, 0, 270, dxfattribs={"layer": "FILET", **lt})
    elif k == "cb":
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "GAURI"})
        msp.add_circle((x, y), f["D"] / 2, dxfattribs={"layer": "LAMAJ", **lt})
    elif k == "mark":
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "ASCUNS", "linetype": "DASHED"})
    else:
        msp.add_circle((x, y), f["d"] / 2, dxfattribs={"layer": "COLOANE" if k in ("col", "bush") else "GAURI", **lt})
        if k == "dowel":
            r = f["d"] / 2 + 1.5
            msp.add_line((x - r, y), (x + r, y), dxfattribs={"layer": "AXE"})
            msp.add_line((x, y - r), (x, y + r), dxfattribs={"layer": "AXE"})


def plate_doc(pl, res, con):
    """DXF-ul unei placi: conturul, deschiderile, gaurile (cu litere) + tabelul cu pozitiile (fata de axa presei)."""
    doc = _new_doc()
    _con_layers(doc)
    msp = doc.modelspace()
    for sg in pl["outlines"]:
        _seg_lt(msp, sg, "PLACA")
    for sg, layer, lt in pl["items"]:
        _seg_lt(msp, sg, layer, lt)
    groups = {}
    for f in pl["feats"]:
        groups.setdefault(f["label"], []).append(f)
    x0, y0, x1, y1 = (min(segs_bbox(sg)[i] for sg in pl["outlines"]) if i < 2 else
                      max(segs_bbox(sg)[i] for sg in pl["outlines"]) for i in range(4))
    th = max(2.0, min(3.5, (x1 - x0) / 70))
    for gi, (lab, fs) in enumerate(groups.items()):
        L_ = chr(65 + gi)
        for i, f in enumerate(fs):
            _feat_draw(msp, f)
            _text(msp, f"{L_}{i + 1}", f["x"] + f["d"] / 2 + 0.6, f["y"] + 0.6, th * 0.6)
    msp.add_line((-6, 0), (6, 0), dxfattribs={"layer": "AXE"})
    msp.add_line((0, -6), (0, 6), dxfattribs={"layer": "AXE"})
    _text(msp, "axa presei", 1.5, 1.5, th * 0.6)
    _dim(msp, (x0, y0), (x1, y0), ((x0 + x1) / 2, y0 - 12))
    _dim(msp, (x1, y0), (x1, y1), (x1 + 12, (y0 + y1) / 2), angle=90)
    _text(msp, f"{pl['title']}   {fnum(x1 - x0)} x {fnum(y1 - y0)} x {fnum(pl['H'])} mm   material {pl['mat']}",
          x0, y1 + 8 + 2 * th, th * 1.2)
    yy = y0 - 22
    for n_ in pl["notes"]:
        _text(msp, n_, x0, yy, th * 0.8)
        yy -= th * 1.6
    yy -= th * 0.6
    for gi, (lab, fs) in enumerate(groups.items()):
        L_ = chr(65 + gi)
        _text(msp, f"{L_}: {len(fs)} x {lab}", x0, yy, th * 0.8)
        yy -= th * 1.4
        pos = [f"{L_}{i + 1} ({fnum(f['x'])}; {fnum(f['y'])})" for i, f in enumerate(fs)]
        for k in range(0, len(pos), 4):
            _text(msp, "     " + "   ".join(pos[k:k + 4]), x0, yy, th * 0.7)
            yy -= th * 1.3
    if bkey(pl) in ("pt", "pm"):
        Hr_ = con.get("Hrel") or res["Hd"]
        S_ = max(2.0, min(4.0, math.floor(2 * (y1 - y0) / Hr_) / 2))
        _relief_detail(msp, x1 + 40, y1 - 15 - S_ * Hr_, con, res, S=S_)
    if bkey(pl) == "pt" and con.get("ysec") is not None:
        ys = con["ysec"]
        msp.add_line((x0 - 8, ys), (x1 + 3, ys), dxfattribs={"layer": "AXE", "linetype": "DASHDOT"})
        _text(msp, "A", x0 - 12, ys + 1, th * 1.2)
        _text(msp, "A", x1 + 3.5, ys + 1, th * 1.2)
    return doc


def _relief_detail(msp, x0, y0, con, res, S=4.0):
    """Detaliul degajarii (scara S:1, unghiul desenat exagerat): latimea h dreapta, apoi conul alfa."""
    Hd = con.get("Hrel") or res["Hd"]
    h, al = con["h"], con["alfa"]
    ad = max(al, 6.0)
    H = Hd * S
    w = 18.0
    xe = x0 + 22                                 # muchia taietoare (deschiderea la stanga ei)
    top, bot = y0 + H, y0
    xl = xe + (Hd - h) * S * math.tan(math.radians(ad))
    pts = [(xe, top), (x0 + 22 + w + 25, top), (x0 + 22 + w + 25, bot), (xl, bot), (xe, top - h * S)]
    for a_, b_ in zip(pts, pts[1:] + pts[:1]):
        msp.add_line(a_, b_, dxfattribs={"layer": "SECTIUNE"})
    hp = msp.add_hatch(color=8, dxfattribs={"layer": "HASURA"})
    hp.set_pattern_fill("ANSI31", scale=1.2)
    hp.paths.add_polyline_path(pts, is_closed=True)
    msp.add_line((xe, top - h * S), (xe, bot), dxfattribs={"layer": "AXE", "linetype": "DASHED"})
    _text(msp, f"DETALIU DEGAJARE (scara {fnum(S, 0)}:1, unghi desenat exagerat)", x0, top + 8, 3.0)
    xr = x0 + 22 + w + 25 + 4
    msp.add_line((xe, top - h * S), (xr - 1, top - h * S), dxfattribs={"layer": "TEXT"})
    _text(msp, f"h = {fnum(h)} mm (latime de taiere, dreapta)", xr, top - h * S / 2 - 1, 2.5)
    _text(msp, f"alfa = {fnum(al, 2)} grade (con pana la fata de jos)", xr, bot + (H - h * S) / 2, 2.5)
    _text(msp, f"la fata de jos: +{fnum(con['widen'], 2)} mm pe parte", x0, bot - 6, 2.5)
    _text(msp, "muchia taietoare", xe - 20, top + 2.5, 2.2)


# ---------------------------------------------------------------- sectiunea de ansamblu
def _cut_x(geom, y):
    """Intervalele (xa, xb) in care dreapta y = const taie geometria."""
    from shapely.geometry import LineString
    if geom is None or geom.is_empty:
        return []
    I = geom.intersection(LineString([(-1e5, y), (1e5, y)]))
    out = []
    for g in getattr(I, "geoms", [I]):
        if not g.is_empty and g.geom_type == "LineString":
            xs = [c_[0] for c_ in g.coords]
            out.append((min(xs), max(xs)))
    return sorted(out)


def _sec_y(con):
    """Linia sectiunii A-A: cea care taie cele mai multe poansoane (la egalitate, cea mai apropiata de axa)."""
    polys = [pu["poly"] for pu in con["punches"]]
    pm = [pl for pl in con["plates"] if pl["key"] == "pm"]
    if pm:
        polys.append(pm[0]["sec"]["outline"])
    y0 = min(P.bounds[1] for P in polys)
    y1 = max(P.bounds[3] for P in polys)
    bb = np.array([P.bounds for P in polys])
    best, key = 0.0, None
    for y in np.arange(y0 + 0.5, y1, 0.5):
        k = (int(((bb[:, 1] < y) & (bb[:, 3] > y)).sum()), -abs(y))
        if key is None or k > key:
            best, key = float(y), k
    return _r05(best)


def _hatch_rect(msp, x0, x1, z0, z1, ang=0.0, scale=1.5, color=8):
    if x1 - x0 < 1e-6 or z1 - z0 < 1e-6:
        return
    pts = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    for a_, b_ in zip(pts, pts[1:] + pts[:1]):
        msp.add_line(a_, b_, dxfattribs={"layer": "SECTIUNE"})
    hp = msp.add_hatch(color=color, dxfattribs={"layer": "HASURA"})
    hp.set_pattern_fill("ANSI31", scale=scale, angle=ang)
    hp.paths.add_polyline_path(pts, is_closed=True)


def section_doc(res, con):
    """Sectiunea de ansamblu A-A (plan vertical prin y = ysec), stanta inchisa (punctul mort inferior).
    Coloanele si cate un surub de fiecare fel sunt rabatute in planul sectiunii."""
    from shapely.geometry import box
    doc = _new_doc()
    _con_layers(doc)
    msp = doc.modelspace()
    y = con["ysec"]
    ang = 0.0
    BX = con["BX"]
    lab = []
    for pl in con["plates"]:
        if pl["key"] == "ej":
            continue
        z0, z1 = pl["z"]
        if pl.get("sec") and pl["sec"].get("outline") is not None:
            shape = pl["sec"]["outline"]
        else:
            Xh = pl["X"] if pl["X"] is not None else res["PLx"] / 2
            Yh = pl["Y"] if pl["Y"] is not None else res["PLy"] / 2
            shape = box(-Xh, -Yh, Xh, Yh)
        holes = (pl.get("sec") or {}).get("holes")
        if holes is not None and not holes.is_empty:
            shape = shape.difference(holes)
        for xa, xb in _cut_x(shape, y):
            _hatch_rect(msp, xa, xb, z0, z1, ang)
        ang = 90.0 - ang
        t_ = pl["title"].split(" (")[0].split(" - SEGMENT")[0]
        if not any(t_ == q[0] for q in lab):
            lab.append((t_, (z0 + z1) / 2))
    # aruncatorul (combinata): corp in matrita + guler
    if res.get("comb"):
        ej = [pl for pl in con["plates"] if pl["key"] == "ej"][0]
        zm0, zm1 = con["Z"]["m"]
        body = segs_poly(ej["outlines"][0])
        colr = segs_poly(ej["outlines"][1])
        holes = _union([segs_poly(sg) for sg, _, _ in ej["items"]])
        for xa, xb in _cut_x(body.difference(holes), y):
            _hatch_rect(msp, xa, xb, zm0 + 1.5, zm1, 45.0, 0.8, 9)
        for xa, xb in _cut_x(colr.difference(holes), y):
            _hatch_rect(msp, xa, xb, zm1, zm1 + 6.0, 45.0, 0.8, 9)
        lab.append(("ARUNCATOR", zm1 - 3))
    # poansoanele (drepte), varful la punctul mort inferior
    zpp1 = con["Z"]["pp"][1]
    for pu in con["punches"]:
        for xa, xb in _cut_x(pu["poly"], y):
            _hatch_rect(msp, xa, xb, zpp1 - con["Lp"], zpp1, 0.0, 0.6, 3)
    if res.get("comb"):
        pmz = con["Z"]["pm"]
        s = res["prm"]["s"]
        pm = [q for q in con["plates"] if q["key"] == "pm"][0]
        for xa, xb in _cut_x(pm["sec"]["outline"].difference(pm["sec"]["holes"]), y):
            msp.add_lwpolyline([(xa, pmz[1]), (xb, pmz[1]), (xb, pmz[1] + s), (xa, pmz[1] + s)], close=True,
                               dxfattribs={"layer": "BANDA"})
        zf = con["Z"]["m"][0]
        msp.add_line((-BX - 25, zf - s), (BX + 25, zf - s), dxfattribs={"layer": "BANDA"})
        _text(msp, "banda / semifabricat (piesa decupata ramane in matrita)", -BX - 25, zf - s - 4, 2.2)
    else:
        zs = con["Z"]["pt"][1]
        s = res["prm"]["s"]
        msp.add_line((-BX - 25, zs + s), (BX + 25, zs + s), dxfattribs={"layer": "BANDA"})
        _text(msp, "banda", -BX - 25, zs + s + 1, 2.2)
    # coloanele si bucsele (rabatute)
    zb0 = con["Z"]["bs"][0]
    zb1 = con["Z"]["bs"][1]
    for c_ in con["cols"]:
        x = c_["x"]
        msp.add_lwpolyline([(x - c_["d"] / 2, -con["Hbi"]), (x + c_["d"] / 2, -con["Hbi"]),
                            (x + c_["d"] / 2, -con["Hbi"] + c_["L"]), (x - c_["d"] / 2, -con["Hbi"] + c_["L"])],
                           close=True, dxfattribs={"layer": "COLOANE"})
        _hatch_rect(msp, x - c_["D"] / 2, x - c_["d"] / 2, zb0, zb1, 45.0, 0.6, 4)
        _hatch_rect(msp, x + c_["d"] / 2, x + c_["D"] / 2, zb0, zb1, 45.0, 0.6, 4)
    # cate un surub de prindere (rabatut): capul in lamaj
    M = con["M"]
    _, dcb, kcb, _ = SCREWS[M]
    Z = con["Z"]
    if res.get("comb"):
        runs = [("bs", Z["bs"][1], Z["m"][1] - 1.5 * M)]
    else:
        runs = [("bs", Z["bs"][1], Z["pp"][1] - min(1.5 * M, con["Hp"] - 2)), ("pg", Z["pg"][1], -1.5 * M)]
    for key_top, zt, zb in runs:
        pl = [q for q in con["plates"] if q["key"] == key_top][0]
        cb = [f for f in pl["feats"] if f["kind"] == "cb" and f"surub M{M} x" in f["label"]]
        if not cb:
            continue
        x = cb[0]["x"]
        msp.add_lwpolyline([(x - dcb / 2 + 1, zt - kcb + 0.5), (x + dcb / 2 - 1, zt - kcb + 0.5),
                            (x + dcb / 2 - 1, zt - 0.5), (x - dcb / 2 + 1, zt - 0.5)], close=True,
                           dxfattribs={"layer": "SURUBURI"})
        msp.add_lwpolyline([(x - M / 2, zb), (x + M / 2, zb), (x + M / 2, zt - kcb + 0.5), (x - M / 2, zt - kcb + 0.5)],
                           close=True, dxfattribs={"layer": "SURUBURI"})
        _text(msp, cb[0]["label"].split(" - ")[-1], x + dcb / 2 + 1, zt - kcb - 3, 2.2)
        # stiftul de centrare al aceluiasi grup de placi (rabatut langa surub)
        dw = [f for f in pl["feats"] if f["kind"] == "dowel"]
        mL = re.search(r"x (\d+(?:[.,]\d+)?)\s*$", dw[0]["label"]) if dw else None
        if dw and mL:
            Ld = float(mL.group(1).replace(",", "."))
            d_ = dw[0]["d"]
            xd = x + 2.2 * dcb if x < 0 else x - 2.2 * dcb
            z_top = zt - 2.0 if key_top == "pg" else zt - kcb
            msp.add_lwpolyline([(xd - d_ / 2, z_top - Ld), (xd + d_ / 2, z_top - Ld), (xd + d_ / 2, z_top),
                                (xd - d_ / 2, z_top)], close=True, dxfattribs={"layer": "STIFTURI"})
            _text(msp, f"stift Ø{fnum(d_)} x {fnum(Ld)}", xd + d_ / 2 + 1, z_top - Ld / 2, 2.2)
    # etichete, cota inaltimii inchise
    xl = BX + 12
    for t_, z in lab:
        msp.add_line((BX - 4, z), (xl - 1, z), dxfattribs={"layer": "TEXT"})
        _text(msp, t_, xl, z - 1.2, 2.6)
    zt = con["Z"]["bs"][1]
    _dim(msp, (-BX, -con["Hbi"]), (-BX, zt), (-BX - 14, zt / 2), angle=90)
    _text(msp, f"SECTIUNEA A-A (y = {fnum(y)} fata de axa presei) - stanta inchisa, punctul mort inferior; coloanele "
               "si suruburile rabatute in planul sectiunii", -BX, zt + 12, 3.2)
    lines = [f"inaltimea inchisa {fnum(con['Hinch'])} mm; poansoane drepte L = {fnum(con['Lp'])} mm; coloane "
             f"Ø{fnum(con['Dc'])} x {fnum(con['Lcol'])}",
             f"degajare in placa {'(gaurile poansonului-matrita)' if res.get('comb') else 'taietoare'}: h = "
             f"{fnum(con['h'])} mm, alfa = {fnum(con['alfa'], 2)} grade (vezi detaliul)"]
    if con["Cmax"]:
        lines.append(f"cursa presei: minim {fnum(con['Cmin'])} mm (banda libera), maxim {fnum(con['Cmax'])} mm "
                     "(poansoanele raman ghidate in placa de ghidare)")
    for i, t_ in enumerate(lines):
        _text(msp, t_, -BX, -con["Hbi"] - 12 - 5 * i, 2.8)
    _relief_detail(msp, BX + 70, -con["Hbi"], con, res, S=3.0)
    return doc


def draw_doc(ax, doc, color_policy="layer"):
    """Desen DXF -> axe matplotlib, RAPID: liniile grupate pe stil (culoare, tip de linie) in LineCollection-uri,
    textele cu inaltimea reala. Inlocuieste Frontend-ul ezdxf (o colectie pe entitate = zeci de secunde la stantele
    mari). -> (x0, y0, x1, y1) gabaritul desenat."""
    from matplotlib.collections import LineCollection, PolyCollection
    from ezdxf import path as ezpath
    from ezdxf.colors import aci2rgb
    groups, fills, texts, hatches = {}, [], [], []
    lay = {l.dxf.name.upper(): l for l in doc.layers}

    def style(e):
        ln = e.dxf.get("layer", "0").upper()
        L = lay.get(ln)
        aci = e.dxf.get("color", 256)
        if aci in (0, 256):
            aci = L.color if L is not None else 7
        aci = abs(aci) or 7
        if aci == 7 or color_policy == "black":
            col = "#111111"
        else:
            r, g, b = aci2rgb(aci)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            k = min(1.0, 120.0 / lum) if lum > 120 else 1.0  # galben / cyan / verde deschis -> lizibile pe alb
            col = "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))
        lt = (e.dxf.get("linetype", "BYLAYER") or "BYLAYER").upper()
        if lt == "BYLAYER" and L is not None:
            lt = (L.dxf.get("linetype", "CONTINUOUS") or "CONTINUOUS").upper()
        ls = "--" if ("DASH" in lt or "HIDDEN" in lt) else ("-." if ("CENTER" in lt or "AXE" in lt) else "-")
        return col, ls

    def add_path(e, pts, closed=False):
        if len(pts) < 2:
            return
        key = style(e)
        if closed:
            pts = list(pts) + [pts[0]]
        groups.setdefault(key, []).append(pts)

    def walk(ents):
        for e in ents:
            t = e.dxftype()
            try:
                if t == "LINE":
                    add_path(e, [(e.dxf.start.x, e.dxf.start.y), (e.dxf.end.x, e.dxf.end.y)])
                elif t in ("ARC", "CIRCLE", "LWPOLYLINE", "POLYLINE", "ELLIPSE", "SPLINE"):
                    p = ezpath.make_path(e)
                    add_path(e, [(q.x, q.y) for q in p.flattening(0.05, segments=8)])
                elif t in ("SOLID", "TRACE"):
                    v = [e.dxf.vtx0, e.dxf.vtx1, e.dxf.vtx3, e.dxf.vtx2]
                    fills.append(([(q.x, q.y) for q in v], style(e)[0]))
                elif t == "TEXT":
                    al, p1, p2 = e.get_placement()
                    pt = p1 if (al.name == "LEFT" or p2 is None) else p2
                    if al.name in ("ALIGNED", "FIT") and p2 is not None:
                        pt = (p1 + p2) / 2
                    texts.append((e.dxf.text, pt.x, pt.y, e.dxf.height, e.dxf.get("rotation", 0.0), al.name,
                                  style(e)[0]))
                elif t == "MTEXT":
                    pt = e.dxf.insert
                    ap = e.dxf.get("attachment_point", 1)
                    nm = {1: "TOP_LEFT", 2: "TOP_CENTER", 3: "TOP_RIGHT", 4: "MIDDLE_LEFT", 5: "MIDDLE_CENTER",
                          6: "MIDDLE_RIGHT", 7: "BOTTOM_LEFT", 8: "BOTTOM_CENTER", 9: "BOTTOM_RIGHT"}.get(ap, "LEFT")
                    texts.append((e.plain_text(), pt.x, pt.y, e.dxf.get("char_height", 2.5),
                                  math.degrees(math.atan2(e.dxf.text_direction.y, e.dxf.text_direction.x))
                                  if e.dxf.hasattr("text_direction") else e.dxf.get("rotation", 0.0), nm,
                                  style(e)[0]))
                elif t in ("DIMENSION", "INSERT"):
                    walk(list(e.virtual_entities()))
                elif t == "HATCH":
                    for hp in ezpath.from_hatch(e):
                        pts = [(q.x, q.y) for q in hp.flattening(0.05, segments=8)]
                        if len(pts) > 2:
                            hatches.append((pts, style(e)[0]))
            except Exception:
                continue
    walk(list(doc.modelspace()))
    xs, ys = [], []
    for (col, ls), segs in groups.items():
        ax.add_collection(LineCollection(segs, colors=col, linestyles=ls, linewidths=0.7))
        for s_ in segs:
            for x, y in s_:
                xs.append(x)
                ys.append(y)
    if fills:
        ax.add_collection(PolyCollection([f[0] for f in fills], facecolors=[f[1] for f in fills], edgecolors="none"))
    if hatches:                                   # sectiuni: hasura la 45 grade
        ax.add_collection(PolyCollection([h_[0] for h_ in hatches], facecolors="none", edgecolors="#555555",
                                         linewidths=0.0, hatch="////"))
        for h_ in hatches:
            for x, y in h_[0]:
                xs.append(x)
                ys.append(y)
    if not xs:
        return None
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    for t in texts:                               # gabaritul aproximativ al textului (aliniat la stanga)
        w_ = 0.62 * t[3] * max((len(s_) for s_ in str(t[0]).split("\n")), default=1)
        rot = math.radians(t[4] or 0.0)
        x_ = t[1] - (w_ if "RIGHT" in t[5] else w_ / 2 if "CENTER" in t[5] or t[5] == "MIDDLE" else 0)
        xs += [x_, x_ + w_ * math.cos(rot)]
        ys += [t[2] - 0.3 * t[3], t[2] + t[3] * 1.2 + w_ * math.sin(rot)]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    m = 0.02 * max(x1 - x0, y1 - y0)
    ax.set_xlim(x0 - m, x1 + m)
    ax.set_ylim(y0 - m, y1 + m)
    ax.set_aspect("equal")
    ax._dxf_texts = texts
    return x0 - m, y0 - m, x1 + m, y1 + m


def draw_doc_texts(ax):
    """Textele desenului, cu marimea dupa scara actuala a axelor (se reapeleaza dupa zoom)."""
    for a in getattr(ax, "_dxf_text_arts", []):
        try:
            a.remove()
        except Exception:
            pass
    fig = ax.figure
    bb = ax.get_window_extent()
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    ppu = min(bb.width / max(x1 - x0, 1e-9), bb.height / max(y1 - y0, 1e-9)) * 72.0 / fig.dpi
    arts = []
    for txt, x, y, h, rot, al, col in getattr(ax, "_dxf_texts", []):
        fs = h * ppu / 0.72
        if fs < 0.6:
            continue
        fs = max(fs, 3.5)
        ha = "right" if "RIGHT" in al else ("center" if ("CENTER" in al or "MIDDLE" == al) else "left")
        va = "top" if "TOP" in al else ("center" if "MIDDLE" in al else "baseline")
        arts.append(ax.text(x, y, txt.replace("%%c", "Ø").replace("%%C", "Ø").replace("%%d", "°"), fontsize=fs,
                            rotation=rot, ha=ha, va=va, color=col, rotation_mode="anchor", clip_on=True))
    ax._dxf_text_arts = arts


def doc_png(doc, path, w_in=10.0, dpi=130):
    """Desen DXF -> PNG (fond alb), pentru fisa PDF / manual."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(w_in, 6.0), facecolor="white")
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.axis("off")
    bx = draw_doc(ax, doc)
    if bx:
        r = (bx[3] - bx[1]) / max(bx[2] - bx[0], 1e-9)
        fig.set_size_inches(w_in, min(max(2.0, w_in * r), 3 * w_in))
    draw_doc_texts(ax)
    fig.savefig(path, dpi=dpi, facecolor="white")
    return path


# ============================================================ fisa PDF
def stop_text(res):
    """Cine opreste avansul benzii."""
    if res.get("blank"):
        return "semifabricatul se aseaza pe 3 stifturi (nu avanseaza)"
    if res["kw"]:
        return (f"treapta din rigla de spate, la capatul de iesire al cutitului de pas (X = +p/2 = {fnum(res['p'] / 2)} "
                "fata de axa pasului 1): dupa fiecare cursa umarul taiat de cutit avanseaza un pas si se opreste in ea; "
                "la pornire capatul benzii se opreste tot acolo. Pilotii fac centrarea fina." if res["pilots"] else
                f"treapta din rigla de spate, la capatul de iesire al cutitului de pas (X = +p/2 = {fnum(res['p'] / 2)}); "
                "la pornire capatul benzii se opreste tot acolo")
    return ("NU exista opritor in stanta: pasul il da alimentatorul presei (avans p la fiecare cursa)" +
            ("; pilotii fac centrarea fina" if res["pilots"] else ""))


def report_rows(res):
    """Tabelele fisei (folosite si in fereastra): lista (titlu, [randuri])."""
    prm, s = res["prm"], res["prm"]["s"]
    pc = res["piece"]
    x0, y0, x1, y1 = segs_bbox(pc["outer"])
    T = []
    comb = res.get("comb")
    T.append(("Date de intrare", [
        ("Tipul stantei", ("COMBINATA - un singur post (perforare + decupare la aceeasi cursa); " +
                           ("presa manuala: semifabricat individual, piesa scoasa manual" if res.get("blank") else
                            "presa automata cu banda (ex. Mossini 300 / 500)")) if comb else
         f"progresiva - {res['nst']} posturi" + (" (cerute)" if res.get("posturi") else " (calculate)")),
        ("Material", prm["mat"]),
        ("Rezistenta la forfecare tau_f", fnum(prm["tau"], 1) + " N/mm2"),
        ("Grosime s", fnum(s, 3) + " mm"),
        ("Piesa: gabarit", f"{fnum(x1 - x0)} x {fnum(y1 - y0)} mm, {len(pc['holes'])} gauri"),
        ("Piesa: arie neta", fnum(pc["area"]) + " mm2")]))
    T.append(("Jocul la taiere", [
        ("Formula", "z = k x s   (joc TOTAL, bilateral; k dupa material, tabla subtire = joc mic)"),
        ("k (joc total, % din grosime)", fnum(res["zp"], 2) + " %" + ("" if prm.get("zp") is not None
                                                                   else " (valoarea materialului)")),
        ("Joc bilateral z", fnum(res["z"], 3) + f" mm  ({fnum(100 * res['z'] / s, 1)}% din s)"),
        ("Joc pe parte j", fnum(res["j"], 3) + " mm"),
        ("Decupare", "matrita (sus) = cota piesei; poansonul-matrita (jos) = piesa - j pe parte" if comb else
         "placa taietoare = cota piesei; poansonul = piesa - j pe parte"),
        ("Perforare", "poansonul (sus) = cota gaurii; gaura din poansonul-matrita = gaura + j pe parte" if comb else
         "poansonul = cota gaurii; placa taietoare = gaura + j pe parte")]))
    rows = []
    for o in res["ops"]:
        if o["kind"] == "perf" and is_circle(o["cut"]):
            d = 2 * is_circle(o["cut"])[1]
            dims = (f"poanson Ø{fnum(d, 3)} / " + ("in poanson-matrita" if comb else "placa") +
                    f" Ø{fnum(d + res['z'], 3)}")
        elif o["kind"] in ("dec", "deci"):
            dims = (f"matrita = piesa / poanson-matrita = piesa - {fnum(res['j'], 3)}" if comb else
                    f"placa = piesa / poanson = piesa - {fnum(res['j'], 3)}")
        elif o["kind"] == "cutit":
            dims = f"poanson {fnum(res['p'])} x {fnum(res['kw'] + 2)} / placa + {fnum(res['j'], 3)}"
        else:
            dims = f"poanson = gaura / placa = gaura + {fnum(res['j'], 3)}"
        rows.append((f"{o['id']} {o['name']}", f"pas {o['step']}; {o['desc']}; L = {fnum(o['L'])} mm; "
                                               f"F = {fnum(o['F'] / 1000, 2)} kN; {dims}"))
    T.append(("Operatii (pas, contur, lungime taiata, forta, cote)", rows))
    T.append(("Forte", [
        ("Forta de taiere F = L x s x tau_f", fnum(res["F"] / 1000, 2) + " kN"),
        ("Forta de extragere Fe = ke x F", f"{fnum(res['Fe'] / 1000, 2)} kN  (ke = {fnum(prm['ke'], 3)})"),
    ] + ([("Forta aruncatorului Fa = ke x F decupare", f"{fnum(res['Fa'] / 1000, 2)} kN - " + (
        "aruncator ELASTIC (arcuri / cauciuc): se comprima la taiere, se aduna la forta presei" if res["Fa_in"] else
        "aruncator RIGID: tijele de ejectie ale presei il lovesc la revenire, nu se aduna la forta de taiere"))]
          if comb else []) + [
        ("Forta de impingere prin gura activa Fi = n x k x F",
         f"{fnum(res['ret']['F'] / 1000, 2)} kN  (n = {res['ret']['n']} piese retinute, k = {fnum(res['ret']['k'], 3)})"),
        ("Forta totala F + Fe + Fi" + (" + Fa" if res["Fa_in"] else ""),
         fnum((res["F"] + res["Fe"] + res["Fa_in"] + res["ret"]["F"]) / 1000, 2) + " kN"),
        (f"Presa recomandata {fnum(PRESS_K, 1)} x (F + Fe + Fi" + (" + Fa)" if res["Fa_in"] else ")"),
         f"{fnum(res['Fpresa'] / 1000, 1)} kN  (~{fnum(res['Fpresa'] / 9806.65, 1)} tf)")]))
    if res.get("blank"):
        T.append(("Semifabricat (presa manuala)", [
            ("Orientarea piesei", fnum(res["ang"]) + " grade" + (" (cel mai mic semifabricat)" if prm["ang"] is None else "")),
            ("Semifabricat", f"{fnum(res['p'])} x {fnum(res['B'])} mm (gabaritul piesei + b = {fnum(res['b'])} mm "
                             "de jur imprejur, rotunjit la 1 mm)"),
            ("Folosirea materialului", fnum(100 * res["eta"], 1) + " %"),
            ("Material pe piesa", f"{fnum(res['mass'] * 1000, 1)} kg / 1000 piese"),
            ("Asezare", "3 stifturi Ø6: doua pe latura lunga, unul pe latura scurta (pe planul semifabricatului)"),
            ("Ciclu", "se pune semifabricatul pe stifturi, o cursa, piesa se scoate manual din matrita (aruncatorul "
                      "elastic o impinge afara la revenire), rama de deseu se scoate")]))
    else:
        T.append(("Banda", [
        ("Orientarea piesei", fnum(res["ang"]) + " grade" + (" (aleasa automat)" if prm["ang"] is None else "")),
        ("Punte intre piese a / laterala b", f"{fnum(res['a'])} / {fnum(res['b'])} mm"),
        ("Pasul p", fnum(res["p"]) + " mm"),
        ("Latimea benzii B", fnum(res["B"]) + " mm" + (f" (cu cutit de pas {fnum(res['kw'])} mm)" if res["kw"] else "")),
        ("Folosirea materialului", fnum(100 * res["eta"], 1) + " %"),
        ("Banda pe piesa", f"{fnum(res['p'] * res['B'], 1)} mm2;  {fnum(res['mass'] * 1000, 1)} kg / 1000 piese"),
        ("Numar de pasi", str(res["nst"]) + (f" (pas gol: {', '.join(map(str, res['empty']))})" if res["empty"] else "")),
        ("Piloti", "; ".join(f"Ø{fnum(pl['d'], 3)} in gaura Ø{fnum(pl['hole'], 3)} ({pl['op']})"
                             for pl in res["pilots"]) or "-"),
        ("Cutit de pas", f"latime {fnum(res['kw'])} mm, pasul 1" if res["kw"] else "-"),
        ("Oprirea benzii", stop_text(res))] + ([("Evacuarea piesei", "piesa taiata ramane sus in matrita; la revenire tijele de "
                                   "ejectie ale presei lovesc aruncatorul si piesa cade pe banda transportoare")]
                                 if comb else [])))
    if comb:
        T.append(("Centrul de presiune si piesele active", [
            ("Centrul de presiune (axa presei)", f"X = {fnum(res['cp'][0])}, Y = {fnum(res['cp'][1])} mm "
                                                  "(fata de axa postului si marginea benzii)"),
            ("Matrita (sus)", f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])} mm, deschiderea = piesa "
                              "(H = cbrt(0,1 F), centrata pe axa presei)"),
            ("Margine minima deschidere - margine placa", fnum(res["m"]) + " mm (1,5 H, minim 20)"),
            ("Poanson-matrita (jos)", "exterior = piesa - j; gaurile = gaura + j (deseurile cad prin ele)"),
            ("Perete minim in poansonul-matrita", fnum(res["dmin"]) + " mm (intre gauri si pana la exterior)"),
            ("Aruncator (sus, in matrita)", f"exterior = piesa - {fnum(EJECT_GAP, 2)} mm; gaurile = cota "
                                            "poansoanelor de perforare (le ghideaza)"),
            ("Desprinzator (jos)", "elastic, in jurul poansonului-matrita: scoate banda de pe el"),
            ("Efort maxim in poansoane", fnum(max(o["sigma"] for o in res["ops"]), 0) +
             f" N/mm2 (admisibil {fnum(SIGMA_PUNCH, 0)})")]))
        return T + _con_rows(res)
    T.append(("Centrul de presiune si placile", [
        ("Centrul de presiune (axa presei)", f"X = {fnum(res['cp'][0])}, Y = {fnum(res['cp'][1])} mm "
                                              "(fata de axa pasului 1 si marginea benzii)"),
        ("Placa taietoare", f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hd'])} mm "
                            "(H = cbrt(0,1 F), centrata pe axa presei)"),
        ("Margine minima deschidere - margine placa", fnum(res["m"]) + " mm (1,5 H, minim 20)"),
        ("Perete minim intre deschideri", fnum(res["dmin"]) + " mm"),
        ("Placa de ghidare", f"{fnum(res['PLx'])} x {fnum(res['PLy'])} x {fnum(res['Hg'])} mm"),
        ("Efort maxim in poansoane", fnum(max(o["sigma"] for o in res["ops"]), 0) +
         f" N/mm2 (admisibil {fnum(SIGMA_PUNCH, 0)})")]))
    return T + _con_rows(res)


def _con_rows(res):
    """Tabelele constructiei (placi, prinderi, coloane, degajare, inaltimi)."""
    con = res.get("con")
    if not con:
        return []
    rows = [("Prinderea pe presa", "cu bride pe placile de baza (fara cep); axa presei = centrul de presiune = 0,0 "
                                   "pe toate placile"),
            ("Bloc de ghidare", f"{len(con['cols'])} coloane ({dict(COLOANE)[con['arr']]}): " +
             ", ".join(f"Ø{fnum(c_['d'])}" for c_ in con["cols"]) + f" x {fnum(con['Lcol'])} mm, bucse Ø{fnum(con['Db'])}"
             + (" (diametre diferite: se monteaza intr-un singur fel)" if con["arr"] != "4" else
                " (o coloana deplasata 5 mm: se monteaza intr-un singur fel)"))]
    for pl in reversed(con["plates"]):
        if pl["X"] is not None:
            dims = f"{fnum(2 * pl['X'])} x {fnum(2 * pl['Y'])} x {fnum(pl['H'])} mm"
        elif pl["key"] == "rg":
            dims = " si ".join(f"{fnum(q[2] - q[0])} x {fnum(q[3] - q[1])}" for q in map(segs_bbox, pl["outlines"])) +                    f" x {fnum(pl['H'])} mm"
        else:
            b_ = [segs_bbox(sg) for sg in pl["outlines"]]
            dims = (f"{fnum(max(q[2] for q in b_) - min(q[0] for q in b_))} x "
                    f"{fnum(max(q[3] for q in b_) - min(q[1] for q in b_))} x {fnum(pl['H'])} mm")
        rows.append((pl["title"].capitalize(), f"{dims}; {pl['mat']}; {len(pl['feats'])} gauri ({pl['file']})"))
    rows += con["screws"]
    rows += [("Degajare (numai in " + ("gaurile poansonului-matrita)" if res.get("comb") else "placa taietoare)"),
              f"latime de taiere h = {fnum(con['h'])} mm dreapta, apoi con {fnum(con['alfa'], 2)} grade: la fata de jos "
              f"deschiderea e mai mare cu {fnum(con['widen'], 2)} mm pe parte; gaurile de cadere din placa de baza "
              f"= deschiderea + {fnum(con['widen'] + 1, 2)} mm pe parte"),
             ("Poansoane", f"drepte pe toata lungimea, L = {fnum(con['Lp'])} mm, {MATERIAL_PL['poanson']}; retinere "
                           f"cu surub de sus (prin placa de baza si placa de presiune): {con['ret_txt']}"),
             ("Inaltimea stantei inchise", fnum(con["Hinch"]) + " mm (punctul mort inferior)")]
    if con["Cmax"]:
        rows.append(("Cursa presei", f"minim {fnum(con['Cmin'])} mm (banda se elibereaza), maxim {fnum(con['Cmax'])} mm "
                                     "(poansoanele raman in placa de ghidare)"))
    return [("Constructia stantei", rows)] + _rig_rows(res)


def _rig_rows(res):
    """Tabelul retinerii in gura activa si al rigiditatii."""
    ret, rig = res["ret"], res.get("rig")
    out = []
    if ret["ops"]:
        k, a = min(ret["ops"].items(), key=lambda t: t[1]["asp"])
        out.append(("Retinerea in gura activa", [
            ("Piese intepenite in latimea de taiere", f"n = (h - patrunderea) / s = {ret['n']} (h = {fnum(ret['h'])} mm, "
             f"patrunderea poansonului {fnum(ret['e'])} mm); primele cad dupa {ret['n'] + 1} curse"),
            ("Forta de retinere a unei piese", f"k x F, k = {fnum(ret['k'], 3)} (valoare orientativa, se poate schimba); de la "
             f"{fnum(min(r['F1'] for r in ret['ops'].values()) / 1000, 2)} la "
             f"{fnum(max(r['F1'] for r in ret['ops'].values()) / 1000, 2)} kN"),
            ("Retinere / aspiratia poansonului", f"minim {fnum(a['asp'], 1)} la {k} (peste 1,5 deseul ramane jos)")]))
    if rig and rig["r"]:
        r, m = rig["r"], rig["masa"]
        t = r["ops"][r["crit"]]
        kf = min(rig["pu"], key=lambda q: rig["pu"][q]["c"])
        out.append(("Rigiditatea: sageata placilor si flambajul", [
            ("Deschiderea mesei presei", ("masa plina" if m[2] <= m[0] else
                                         f"{fnum(m[2] - m[0], 0)} x {fnum(m[3] - m[1], 0)} mm") + (
                " (minimul pentru cadere; scrieti valoarea presei dvs.)" if rig["masa_auto"] else "")),
            ("Placa de baza inferioara", f"{fnum(rig['Hbi'])} mm" + (" (ceruta)" if res["prm"].get("Hb") else
                                                                    " (aleasa dupa sageata)")),
            ("Sageata pachetului de jos la forta F", fnum(r["sag"], 3) + " mm"),
            ("Deplasarea muchiei taietoare", f"maxim {fnum(t[0], 3)} mm la {r['crit']}: incovoierea placilor {fnum(t[1], 3)}, "
             f"deschiderea gurii {fnum(t[2], 3)}, incovoierea poansonului {fnum(t[3], 3)}"),
            ("Admis", f"{fnum(rig['adm'], 3)} mm = {fnum(100 * rigiditate.ADM, 0)}% din jocul pe parte - " +
             ("CORESPUNDE" if rig["ok"] else "NU CORESPUNDE")),
            ("Flambajul poansoanelor", "siguranta minima " + ("peste 100" if rig["pu"][kf]["c"] > 100 else
                                        fnum(rig["pu"][kf]["c"], 1)) + f" la {kf} (cel putin "
             f"{fnum(rigiditate.C_FLAMB, 1)}; Euler, capat ghidat, lungime libera {fnum(rig['pu'][kf]['L'], 0)} mm)")]))
    return out


def write_pdf(res, path, name, files=(), sheets=None):
    """Fisa de calcul (A4 vertical) + DOCUMENTATIA DE EXECUTIE: fiecare desen pe o pagina A4 orizontala, cu
    chenar si cartus (denumire, material, dimensiuni, bucati, fisier DXF)."""
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.units import mm
    from reportlab.lib import colors
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, NextPageTemplate, PageBreak,
                                    Paragraph, Table, TableStyle, Spacer, Image)
    fn, fb = geom.register_fonts()
    st = ParagraphStyle("n", fontName=fn, fontSize=9, leading=11.5)
    sh = ParagraphStyle("h", fontName=fb, fontSize=11, leading=14, spaceBefore=6, spaceAfter=3,
                        textColor=colors.HexColor("#123c69"))
    stt = ParagraphStyle("t", fontName=fb, fontSize=15, leading=19)
    kind_ = "combinata (un post)" if res.get("comb") else "progresiva"
    out = [Paragraph(f"Fisa de calcul - stanta {kind_} de decupare: {name}", stt),
           Paragraph(datetime.date.today().strftime("%d.%m.%Y") + " - Stanta Studio", st), Spacer(1, 4 * mm)]
    for title, rows in report_rows(res):
        out.append(Paragraph(title, sh))
        data = [[Paragraph(a, st), Paragraph(b, st)] for a, b in rows]
        t = Table(data, colWidths=[62 * mm, 116 * mm])
        t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
                               ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#eef2f7")),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        out.append(t)
    if res["errs"] or res["warn"]:
        out.append(Paragraph("Atentie", sh))
        for w in res["errs"] + res["warn"]:
            out.append(Paragraph("- " + w, st))
    folder = os.path.dirname(path)
    p1, p2 = os.path.join(folder, "_plan_banda.png"), os.path.join(folder, "_placa.png")
    plan_png(res, p1)
    die_png(res, p2)
    from reportlab.platypus import KeepTogether
    out.append(KeepTogether([Paragraph("Planul benzii", sh), Image(p1, width=180 * mm, height=180 * mm * 3.6 / 10)]))
    from PIL import Image as PI
    con = res.get("con")
    imgs = [p1, p2]
    if con:
        pass                                      # placile si sectiunea: in documentatia de executie (mai jos)
    else:
        out.append(Paragraph("Matrita si poansonul-matrita" if res.get("comb") else
                             "Placa taietoare (deschideri cu jocul inclus)", sh))
        w, h = PI.open(p2).size
        hh = min(120 * mm, 180 * mm * h / w)
        out.append(Image(p2, width=hh * w / h, height=hh))
    if files:
        out.append(Paragraph("Fisiere", sh))
        for f in files:
            out.append(Paragraph(os.path.basename(f), st))
    # ---- documentatia de executie: o plansa pe pagina A4 orizontala
    LW, LH = landscape(A4)
    if sheets:
        out.append(NextPageTemplate("plansa"))
        out.append(PageBreak())
        out.append(Paragraph("Documentatia de executie", stt))
        out.append(Spacer(1, 3 * mm))
        idx = [["Nr.", "Denumire", "Material", "Dimensiuni [mm]", "Buc.", "Fisier"]]
        for i, (tit, mat, dim, q, fname, _d) in enumerate(sheets, 1):
            idx.append([str(i), tit, mat, dim, q, fname])
        ti = Table([[Paragraph(c, st) for c in r] for r in idx],
                   colWidths=[10 * mm, 70 * mm, 60 * mm, 55 * mm, 14 * mm, 48 * mm])
        ti.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
                                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef2f7")),
                                ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        out.append(ti)
        sc_ = ParagraphStyle("c", fontName=fn, fontSize=8, leading=10)
        scb = ParagraphStyle("cb", fontName=fb, fontSize=9.5, leading=11.5)
        IW, IH = LW - 24 * mm, LH - 46 * mm               # zona desenului (deasupra cartusului)
        for i, (tit, mat, dim, q, fname, d) in enumerate(sheets, 1):
            f_ = os.path.join(folder, f"_plansa_{i}.png")
            doc_png(d, f_, w_in=14.0, dpi=170)
            imgs.append(f_)
            w, h = PI.open(f_).size
            k = min(IW / w, IH / h)
            out.append(PageBreak())
            out.append(Image(f_, width=w * k, height=h * k))
            out.append(Spacer(1, max(0.0, IH - h * k)))
            cart = Table([[Paragraph(tit, scb), Paragraph("Material: " + mat, sc_),
                           Paragraph("Dimensiuni: " + dim, sc_), Paragraph("Buc.: " + q, sc_),
                           Paragraph(f"Stanta: {name}", sc_)],
                          [Paragraph(f"Plansa {i} / {len(sheets)}", sc_), Paragraph("Fisier: " + fname, sc_),
                           Paragraph(f"s = {fnum(res['prm']['s'])} mm, joc z = {fnum(res['z'], 3)} "
                                     f"(j = {fnum(res['j'], 3)} pe parte)", sc_),
                           Paragraph(datetime.date.today().strftime("%d.%m.%Y"), sc_),
                           Paragraph("Stanta Studio", sc_)]],
                         colWidths=[75 * mm, 62 * mm, 66 * mm, 30 * mm, 40 * mm])
            cart.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.6, colors.black),
                                      ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#eef2f7")),
                                      ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            out.append(cart)

    def border(c, d):
        c.saveState()
        c.setLineWidth(0.8)
        c.rect(8 * mm, 8 * mm, LW - 16 * mm, LH - 16 * mm)
        c.restoreState()

    dt = BaseDocTemplate(path, pagesize=A4, title="Fisa stanta " + name)
    dt.addPageTemplates([
        PageTemplate("fisa", [Frame(15 * mm, 14 * mm, A4[0] - 30 * mm, A4[1] - 28 * mm, id="f")], pagesize=A4),
        PageTemplate("plansa", [Frame(12 * mm, 10 * mm, LW - 24 * mm, LH - 20 * mm, id="p",
                                      leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)],
                     pagesize=(LW, LH), onPage=border)])
    dt.build(out)
    for f in imgs:
        try:
            os.remove(f)
        except OSError:
            pass


def export_all(res, folder, name="piesa"):
    """Scrie in folder planul benzii / semifabricatul, fiecare placa (cu gaurile de prindere), poansoanele,
    sectiunea de ansamblu si fisa_calcul.pdf. -> lista fisierelor."""
    os.makedirs(folder, exist_ok=True)
    files = []
    con = res.get("con")
    parts = [("semifabricat.dxf" if res.get("blank") else "banda.dxf", _strip_doc(res))]
    if con:
        parts += [(pl["file"], plate_doc(pl, res, con)) for pl in reversed(con["plates"])]
        parts += [("poansoane.dxf", _punch_doc(res)), ("sectiune.dxf", section_doc(res, con))]
    elif res.get("comb"):
        parts += [("matrita.dxf", _plate_doc(res, "die")), ("poanson_matrita.dxf", _part_doc(res, "pm")),
                  ("aruncator.dxf", _part_doc(res, "ej")), ("poansoane.dxf", _punch_doc(res))]
    else:
        parts += [("placa_taietoare.dxf", _plate_doc(res, "die")), ("placa_ghidare.dxf", _plate_doc(res, "guide")),
                  ("poansoane.dxf", _punch_doc(res))]
    for fname, doc in parts:
        f = os.path.join(folder, fname)
        doc.saveas(f)
        files.append(f)
    pdf = os.path.join(folder, "fisa_calcul.pdf")
    write_pdf(res, pdf, name, files, sheets=exec_sheets(res, parts))
    return files + [pdf]


def exec_sheets(res, parts):
    """Plansele documentatiei de executie: [(denumire, material, dimensiuni, bucati, fisier, doc)]."""
    con = res.get("con") or {}
    byfile = {pl["file"]: pl for pl in con.get("plates", [])}
    s = res["prm"]["s"]
    out = []
    for fname, doc in parts:
        pl = byfile.get(fname)
        if pl is not None:
            X = 2 * (pl["X"] if pl["X"] is not None else res["PLx"] / 2)
            Y = 2 * (pl["Y"] if pl["Y"] is not None else res["PLy"] / 2)
            qty = "2" if "(2 buc" in pl["title"] else "1"
            out.append((pl["title"].split(" (2 buc")[0], pl["mat"], f"{fnum(X)} x {fnum(Y)} x {fnum(pl['H'])}",
                        qty, fname, doc))
        elif fname in ("banda.dxf", "semifabricat.dxf"):
            out.append(("SEMIFABRICAT" if res.get("blank") else "PLANUL BENZII", res["prm"]["mat"],
                        f"B {fnum(res['B'])}, p {fnum(res['p'])}, s {fnum(s)}", "-", fname, doc))
        elif fname == "poansoane.dxf":
            out.append(("POANSOANE", MATERIAL_PL["poanson"],
                        f"L = {fnum(con['Lp'])}" if con.get("Lp") else "-", str(len(con.get("punches", []))) or "set",
                        fname, doc))
        elif fname == "sectiune.dxf":
            out.append(("SECTIUNEA DE ANSAMBLU A-A", "-", f"inaltime inchisa {fnum(con.get('Hinch', 0))}", "-",
                        fname, doc))
        else:
            out.append((os.path.splitext(fname)[0].replace("_", " ").upper(), "-", "-", "1", fname, doc))
    return out




# ============================================================ simulare
def sim_stroke(res, n):
    """Cursa n (1, 2, ...): operatiile care taie (banda a ajuns la postul lor), forta, centrul de presiune al
    cursei si excentricitatea lui fata de axa presei, piesele gata. -> dict."""
    p = res["p"]
    act = [o for o in res["ops"] if o["step"] <= n]
    F = sum(o["F"] for o in act)
    Sx = Sy = Lt = 0.0
    for o in act:
        ex, ey, el = op_moment(o, (o["step"] - 1) * p)
        Sx, Sy, Lt = Sx + ex, Sy + ey, Lt + el
    cp = (Sx / Lt, Sy / Lt) if Lt else res["cp"]
    return dict(n=n, ops=act, F=F, cp=cp, ecc=math.dist(cp, res["cp"]),
                pieces=max(0, n - res["dec_step"] + 1), full=len(act) == len(res["ops"]))


def sim_impingere(res, n):
    """Forta cu care se imping bucatile intepenite in gura activa la cursa n [N] (creste pana se umple gura)."""
    ret = res["ret"]
    return sum(ret["ops"][o["id"]]["F1"] * min(ret["n"], n - o["step"] + 1) for o in res["ops"]
               if o["id"] in ret["ops"] and o["step"] <= n)


def _unit_x(res, n, i, feed):
    """Pozitia X a piesei i (0 = prima din banda) la cursa n; feed 0..1 = avansul benzii inaintea cursei."""
    return -i * res["p"] + (n - 2 + feed) * res["p"]


def sim_strip(res, n, feed=1.0, cut=True):
    """Banda (shapely) la cursa n: dupa avans (feed = 1) si, daca cut, dupa coborarea poansoanelor."""
    from shapely.geometry import box
    from shapely.ops import unary_union
    from shapely import affinity
    p, B, W, a, kw = res["p"], res["B"], res["W"], res["a"], res["kw"]
    if res.get("blank"):            # presa manuala: un semifabricat pe cursa, impins pe stifturi (feed)
        dxb = (feed - 1.0) * (p + 30)
        S = box(-p / 2 + dxb, 0, p / 2 + dxb, B)
        if cut:
            S = S.difference(unary_union([affinity.translate(segs_poly(o["cut"]), dxb, 0) for o in res["ops"]]))
        return S
    xl = _unit_x(res, n, 0, feed) + W / 2 + a
    x_tail = -2 * p - W - 5 * a - p * 2
    S = box(x_tail, 0, xl, B)
    holes = []
    for i in range(n):
        k = n - i - (0 if cut else 1)                       # posturile trecute (cu taiere) ale piesei i
        if k < 1:
            continue
        x = _unit_x(res, n, i, feed)
        for o in res["ops"]:
            if o["step"] > k:
                continue
            if o["kind"] == "cutit":
                holes.append(box(x - p / 2, B - kw, x + p / 2, B + 1))
            else:
                from shapely import affinity
                holes.append(affinity.translate(segs_poly(o["cut"]), x, 0))
    return S.difference(unary_union(holes)) if holes else S


def _geom_patch(G, **kw):
    """Poligon shapely (si cu goluri / multipoligon) -> PathPatch matplotlib."""
    from matplotlib.path import Path
    from matplotlib.patches import PathPatch
    verts, codes = [], []
    polys = getattr(G, "geoms", [G])
    for P in polys:
        if P.is_empty:
            continue
        for ring in [P.exterior] + list(P.interiors):
            c = list(ring.coords)
            verts += c
            codes += [Path.MOVETO] + [Path.LINETO] * (len(c) - 2) + [Path.CLOSEPOLY]
    return PathPatch(Path(verts, codes), **kw)


def draw_sim(ax, axf, res, n, feed=1.0, cut=True, drop=0.0):
    """Un cadru al simularii: matrita cu posturile, banda la cursa n, poansoanele care taie (rosu) si piesa care
    cade; jos forta pe fiecare cursa."""
    from matplotlib.patches import Polygon as MPoly, Rectangle
    p, B, W, b = res["p"], res["B"], res["W"], res["b"]
    nst = res["nst"]
    ax.clear()
    ax.set_aspect("equal")
    ax.axis("off")
    blank, comb = res.get("blank"), res.get("comb")
    x0, x1 = (-p - 20, p + 20) if blank else (-p - W / 2 - b, (nst - 1) * p + W / 2 + p)
    if comb and not blank:
        x1 += W + 30                                           # loc pentru banda transportoare
    ax.add_patch(Rectangle((-p / 2 - W / 2, -6), (nst - 1) * p + W + p, B + 12, fc="#dfe3e8", ec="#9aa4ae", zorder=0))
    st = sim_stroke(res, n)
    for k in range(1, nst + 1):
        ax.text((k - 1) * p, -9, f"Post {k}", ha="center", va="top", fontsize=8, color="#333")
    if not (blank and cut and drop >= 0.7):                    # presa manuala: rama de deseu se scoate la sfarsit
        ax.add_patch(_geom_patch(sim_strip(res, n, feed, cut), fc="#e9d9a6", ec="#6b5a2b", lw=1.0, zorder=2))
    for q in res.get("pins", []):
        ax.add_patch(__import__("matplotlib.patches", fromlist=["Circle"]).Circle(q, 3.0, fc="#444", zorder=3))
    if comb and not blank:                                      # banda transportoare spre evacuare
        ax.add_patch(Rectangle((W / 2 + 4, -B - 22), x1 - W / 2 - 4, 6, fc="#7d8790", ec="#444", zorder=1))
        ax.text(x1 - 2, -B - 24, "banda transportoare -> evacuare", ha="right", va="top", fontsize=7, color="#333")
    hot = cut and feed >= 1.0
    for o in res["ops"]:
        segs = o["punch"]
        pts = segs_pts(segs_xform(segs, 0, (o["step"] - 1) * p, 0))
        if o["kind"] == "cutit":
            pts = [(q[0], min(q[1], B + 1)) for q in pts]
        on = hot and o in st["ops"]
        ax.add_patch(MPoly(pts, closed=True, fc="#e8452c" if on else "none", alpha=0.55 if on else 1.0,
                           ec="#b22" if on else "#555", lw=1.2 if on else 0.7, ls="-" if on else (0, (4, 3)), zorder=4))
    if cut and n >= res["dec_step"] and drop > 0:
        from shapely import affinity
        P = segs_poly(res["outer"])
        for h in res["holes"]:
            P = P.difference(segs_poly(h))
        xd = (res["dec_step"] - 1) * p
        if blank:                                   # presa manuala: piesa scoasa cu mana
            P, lab = affinity.translate(P, xd - drop * (p * 0.9 + 10), -drop * (B + 18)), "piesa scoasa manual"
        elif comb:                                  # Mossini: ramane sus, apoi tijele -> aruncator -> transportor
            if drop <= 0.5:
                P, lab = affinity.translate(P, xd, 0), "piesa ramasa sus in matrita"
            else:
                u = (drop - 0.5) * 2
                P, lab = affinity.translate(P, xd + u * (x1 - W / 2 - xd - 4) * 0.6, -u * (B + 16)),                     "tijele de ejectie -> aruncatorul o arunca pe banda"
        else:                                       # progresiva: cade prin placa taietoare
            P, lab = affinity.translate(P, xd, -drop * (B + 20)), "piesa cade prin placa"
        ax.add_patch(_geom_patch(P, fc="#3fa34d", ec="#1e5e27", alpha=0.85, zorder=5))
        bx = P.bounds
        ax.text((bx[0] + bx[2]) / 2, bx[1] - 1, lab, ha="center", va="top", fontsize=7, color="#1e5e27", zorder=6)
    ax.plot([res["cp"][0]], [res["cp"][1]], "+", ms=14, mew=2, color="#c00", zorder=6)
    if hot:
        ax.plot([st["cp"][0]], [st["cp"][1]], "x", ms=9, mew=2, color="#06c", zorder=6)
    ax.set_xlim(x0, x1)
    ax.set_ylim(-B - 26, B + 10)
    ax.set_title(f"Cursa {n}: {len(st['ops'])} din {len(res['ops'])} operatii taie, F = {fnum(st['F'] / 1000, 1)} kN, "
                 f"excentricitate {fnum(st['ecc'], 1)} mm (+ axa presei, x cursa), piese gata {st['pieces']}", fontsize=9)
    if axf is not None:
        axf.clear()
        N = max(n, nst + 1)
        xs = list(range(1, N + 1))
        Fs = [sim_stroke(res, k)["F"] / 1000 for k in xs]
        axf.bar(xs, Fs, color=["#e8452c" if k == n else "#8fa9c6" for k in xs])
        axf.axhline(res["Fpresa"] / 1000, color="#c00", lw=1, ls="--")
        axf.text(0.6, res["Fpresa"] / 1000, " presa recomandata", va="bottom", fontsize=7, color="#c00")
        axf.set_xticks(xs)
        axf.set_xlabel("cursa", fontsize=8)
        axf.set_ylabel("F [kN]", fontsize=8)
        axf.tick_params(labelsize=7)
        axf.set_ylim(0, res["Fpresa"] / 1000 * 1.15)


def sim_png(res, path, n, feed=1.0, cut=True, drop=0.0, dpi=120):
    """Un cadru al simularii salvat ca imagine (manual / prezentare)."""
    from matplotlib.figure import Figure
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = Figure(figsize=(10, 6.4), facecolor="white")
    FigureCanvasAgg(fig)
    ax = fig.add_axes([0.02, 0.30, 0.96, 0.66])
    axf = fig.add_axes([0.07, 0.06, 0.9, 0.18])
    draw_sim(ax, axf, res, n, feed, cut, drop)
    fig.savefig(path, dpi=dpi)

