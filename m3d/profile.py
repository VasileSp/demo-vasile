"""Profile inchise din elementele unui desen + punctele lor pentru afisare si selectie.

Elementele se leaga cap la cap (toleranta TOL). Unde se intalnesc mai mult de doua linii, desenul se imparte in
regiuni: fiecare regiune este un profil, la fel si conturul exterior al intregului grup. Liniile care nu inchid nimic
raman doar in desen. Fiecare profil este independent: ce se afla in interiorul lui NU se scade.
"""
import math

import numpy as np
import shapely
from ezdxf.math import BSpline
from shapely.geometry import Polygon

from . import dxf

TOL = 0.01            # capete mai apropiate de atat [mm] se considera legate
SAGEATA = 0.01        # abaterea maxima a corzii la afisarea arcelor [mm]
_GAUSS = np.polynomial.legendre.leggauss(40)


# ------------------------------------------------------------ elemente -> puncte
def _pas(r):
    s = 2 * math.acos(max(1 - SAGEATA / r, -1.0)) if r > SAGEATA else math.radians(30)
    return min(max(s, math.radians(1.0)), math.radians(7.5))


def bspline(el):
    return BSpline([(p[0], p[1], 0) for p in el["P"]], order=el["deg"] + 1, knots=el["U"], weights=el["W"] or None)


def puncte(el):
    """Elementul ca linie franta (N x 2), in sensul lui."""
    t = el["t"]
    if t == "L":
        return np.array([el["a"], el["b"]], float)
    if t == "S":
        P = np.array([(p.x, p.y) for p in bspline(el).flattening(SAGEATA, segments=6)], float)
        P[0], P[-1] = el["P"][0], el["P"][-1]
        return P
    c, r = el["c"], el["r"]
    if t == "C":
        a0, th = 0.0, 2 * math.pi
    else:
        a0 = math.atan2(el["a"][1] - c[1], el["a"][0] - c[0])
        th = dxf.arc_unghi(el) * (1 if el["ccw"] else -1)
    n = max(2, math.ceil(abs(th) / _pas(r)))
    u = a0 + np.linspace(0, th, n + 1)
    P = np.column_stack([c[0] + r * np.cos(u), c[1] + r * np.sin(u)])
    if t == "C":
        P[-1] = P[0]
    else:
        P[0], P[-1] = el["a"], el["b"]
    return P


def capete(el):
    if el["t"] == "C":
        return None
    return (el["P"][0], el["P"][-1]) if el["t"] == "S" else (el["a"], el["b"])


def invers(el):
    e = dict(el)
    if el["t"] == "S":
        k0, k1 = el["U"][0], el["U"][-1]
        e["P"] = el["P"][::-1]
        e["W"] = el["W"][::-1]
        e["U"] = [k0 + k1 - u for u in reversed(el["U"])]
    elif el["t"] == "C":
        pass
    else:
        e["a"], e["b"] = el["b"], el["a"]
        if el["t"] == "A":
            e["ccw"] = not el["ccw"]
    return e


def _muta(el, a, b):
    """Elementul cu capetele aduse exact in a si b (nodurile comune); raza arcelor scurte se pastreaza."""
    p, q = capete(el)
    if math.dist(p, a) < 1e-9 and math.dist(q, b) < 1e-9:
        return el
    e = dict(el)
    if el["t"] == "L":
        e["a"], e["b"] = a, b
    elif el["t"] == "S":
        e["P"] = [a] + el["P"][1:-1] + [b]
    else:
        th, r, m = dxf.arc_unghi(el), el["r"], el["m"]
        L = math.dist(a, b)
        if th <= math.pi / 2 and L < 2 * r:
            c = _centru_raza(a, b, r, el["ccw"])
        else:
            c = _centru_3p(a, m, b)
            if c is None:
                return {"t": "L", "a": a, "b": b, "strat": el.get("strat", "0")}
            r = math.dist(c, a)
        e.update(a=a, b=b, c=c, r=r)
        a0 = math.atan2(a[1] - c[1], a[0] - c[0])
        u = a0 + (1 if el["ccw"] else -1) * dxf.arc_unghi(e) / 2
        e["m"] = [c[0] + r * math.cos(u), c[1] + r * math.sin(u)]
    return e


def _centru_raza(a, b, r, ccw):
    """Centrul arcului scurt (< 180 grade) de raza r prin a si b."""
    L = math.dist(a, b)
    h = math.sqrt(r * r - L * L / 4) * (1 if ccw else -1)
    return [(a[0] + b[0]) / 2 - h * (b[1] - a[1]) / L, (a[1] + b[1]) / 2 + h * (b[0] - a[0]) / L]


def _centru_3p(a, m, b):
    ax, ay, bx, by = m[0] - a[0], m[1] - a[1], b[0] - a[0], b[1] - a[1]
    d = 2 * (ax * by - ay * bx)
    if abs(d) < 1e-12:
        return None
    A, B = ax * ax + ay * ay, bx * bx + by * by
    return [a[0] + (by * A - ay * B) / d, a[1] + (ax * B - bx * A) / d]


# ------------------------------------------------------------ noduri comune
def _noduri(pts, tol):
    """Grupeaza punctele mai apropiate de tol -> (indicele nodului pentru fiecare punct, coordonatele nodurilor)."""
    par = list(range(len(pts)))

    def rad(i):
        while par[i] != i:
            par[i] = par[par[i]]
            i = par[i]
        return i
    grila = {}
    for i, (x, y) in enumerate(pts):
        gx, gy = math.floor(x / tol), math.floor(y / tol)
        for ix in (gx - 1, gx, gx + 1):
            for iy in (gy - 1, gy, gy + 1):
                for j in grila.get((ix, iy), ()):
                    if math.dist(pts[j], (x, y)) <= tol:
                        par[rad(i)] = rad(j)
        grila.setdefault((gx, gy), []).append(i)
    idx, noduri, nr = [], [], {}
    for i in range(len(pts)):
        r = rad(i)
        if r not in nr:
            nr[r] = len(noduri)
            noduri.append([float(pts[r][0]), float(pts[r][1])])
        idx.append(nr[r])
    return idx, noduri


# ------------------------------------------------------------ profilul
class Profil:
    """Contur inchis: `lant` = elemente legate cap la cap (sens trigonometric), `idx` = indicii lor in desen, in
    aceeasi ordine, `cheie` = indicii ordonati (numele profilului)."""

    def __init__(self, idx, lant):
        P = _lipeste([puncte(e) for e in lant])
        if _arie(P) < 0:
            lant = [invers(e) for e in reversed(lant)]
            P = P[::-1]
            idx = list(reversed(idx))
        self.cheie = tuple(sorted(idx))
        self.idx, self.lant = list(idx), lant
        self.pts = P
        self.poligon = Polygon(P)
        self.valid = self.poligon.is_valid
        self.arie = sum(_arie_element(e) for e in lant) if lant[0]["t"] != "C" else math.pi * lant[0]["r"] ** 2
        self.xmin, self.ymin = P.min(axis=0)
        self.xmax, self.ymax = P.max(axis=0)

    def contine(self, x, y):
        return (self.xmin <= x <= self.xmax and self.ymin <= y <= self.ymax
                and bool(shapely.intersects_xy(self.poligon, x, y)))

    def descriere(self):
        if self.lant[0]["t"] == "C":
            return "Cerc Ø" + nr(2 * self.lant[0]["r"])
        return f"Contur {nr(self.xmax - self.xmin)} x {nr(self.ymax - self.ymin)}"


def tangenta(el, la_capat=False):
    """Directia (unitara) in care pleaca elementul, sau in care ajunge la capat."""
    if el["t"] == "S":
        a, b = (el["P"][-2], el["P"][-1]) if la_capat else (el["P"][0], el["P"][1])
        d = np.subtract(b, a)
    elif el["t"] == "L":
        d = np.subtract(el["b"], el["a"])
    else:
        r = np.subtract(el["b"] if la_capat else el["a"], el["c"])
        d = np.array([-r[1], r[0]]) * (1 if el["ccw"] else -1)
    return d / (np.hypot(*d) or 1.0)


def mijloc(el):
    """Mijlocul elementului, dupa lungimea lui."""
    if el["t"] == "L":
        return [(el["a"][0] + el["b"][0]) / 2, (el["a"][1] + el["b"][1]) / 2]
    if el["t"] == "A":
        return list(el["m"])
    P = puncte(el)
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(P, axis=0).T))])
    return [float(np.interp(s[-1] / 2, s, P[:, k])) for k in (0, 1)]


def mutat(el, M):
    """Elementul mutat cu matricea M (4 x 4, in planul XY); M poate fi si o oglindire."""
    f = lambda q: (M[:2, :2] @ np.asarray(q, float) + M[:2, 3]).tolist()
    e = dict(el)
    for key in ("a", "b", "m", "c"):
        if key in e:
            e[key] = f(e[key])
    if "P" in e:
        e["P"] = [f(q) for q in e["P"]]
    if "ccw" in e and np.linalg.det(M[:2, :2]) < 0:
        e["ccw"] = not e["ccw"]
    return e


def cutie(els):
    """Dreptunghiul de incadrare al elementelor, exact la linii, cercuri si arce -> (coltul mic, coltul mare)."""
    P = []
    for e in els:
        P.append(puncte(e))
        if e["t"] in "CA":
            c, r = np.array(e["c"], float), e["r"]
            for v in ((1, 0), (0, 1), (-1, 0), (0, -1)):         # punctele extreme ale cercului, daca arcul trece pe acolo
                q = c + r * np.array(v, float)
                if e["t"] == "C" or dxf.arc_unghi(dict(e, b=q.tolist())) <= dxf.arc_unghi(e):
                    P.append(q[None, :])
    P = np.vstack(P)
    return P.min(axis=0), P.max(axis=0)


def nr(v, z=3):
    """Numar cu virgula, fara zerouri inutile."""
    s = f"{round(float(v), z):.{z}f}".rstrip("0").rstrip(".")
    return ("0" if s in ("-0", "") else s).replace(".", ",")


def _lipeste(parti):
    out = [parti[0]]
    for p in parti[1:]:
        out.append(p[1:])
    P = np.vstack(out)
    P[-1] = P[0]
    return P


def _arie(P):
    x, y = P[:, 0], P[:, 1]
    return float(np.sum(x[:-1] * y[1:] - x[1:] * y[:-1]) / 2)


def _arie_element(el):
    """Contributia elementului la aria conturului (Green), exacta la linii si arce."""
    if el["t"] == "S":
        P = np.array([(p.x, p.y) for p in bspline(el).flattening(1e-4, segments=8)], float)
        return float(np.sum(P[:-1, 0] * P[1:, 1] - P[1:, 0] * P[:-1, 1]) / 2)
    a, b = el["a"], el["b"]
    A = (a[0] * b[1] - b[0] * a[1]) / 2
    if el["t"] == "A":
        t = dxf.arc_unghi(el)
        A += (1 if el["ccw"] else -1) * el["r"] ** 2 / 2 * (t - math.sin(t))
    return A


def moment(p):
    """Momentele statice ale profilului fata de axele desenului: (integrala lui x, integrala lui y), exacte ca aria."""
    c = p.lant[0]
    if c["t"] == "C":
        return c["c"][0] * p.arie, c["c"][1] * p.arie
    mx = my = 0.0
    for e in p.lant:
        if e["t"] == "A":
            t = dxf.arc_unghi(e) * (1 if e["ccw"] else -1)
            u = math.atan2(e["a"][1] - e["c"][1], e["a"][0] - e["c"][0]) + t * (_GAUSS[0] + 1) / 2
            w, r = _GAUSS[1] * t / 2, e["r"]
            mx += float((w * (e["c"][0] + r * np.cos(u)) ** 2 * r * np.cos(u)).sum()) / 2
            my += float((w * (e["c"][1] + r * np.sin(u)) ** 2 * r * np.sin(u)).sum()) / 2
            continue
        P = np.array([e["a"], e["b"]], float) if e["t"] == "L" else \
            np.array([(q.x, q.y) for q in bspline(e).flattening(1e-4, segments=8)], float)
        a, b = P[:-1], P[1:]
        q, d = a * a + a * b + b * b, b - a
        mx += float((q[:, 0] * d[:, 1]).sum()) / 6
        my -= float((q[:, 1] * d[:, 0]).sum()) / 6
    return mx, my


def _unghi_plecare(P, d):
    """Directia in care pleaca linia franta P, masurata la distanta d de capat (deosebeste curbele tangente)."""
    for i in range(1, len(P)):
        L = math.dist(P[0], P[i])
        if L >= d:
            p, q = P[i - 1], P[i]
            l0 = math.dist(P[0], p)
            f = (d - l0) / (L - l0) if L > l0 else 1.0
            x, y = p + (q - p) * f
            return math.atan2(y - P[0][1], x - P[0][0])
    return math.atan2(P[-1][1] - P[0][1], P[-1][0] - P[0][0])


def _curba(el):
    """Dreapta sau cercul pe care se afla elementul."""
    return ("L", np.array(el["a"], float), tangenta(el)) if el["t"] == "L" else \
        ("C", np.array(el["c"], float), el["r"])


def _taie(g1, g2, langa):
    """Intersectia a doua drepte / cercuri, cea mai apropiata de punctul `langa`, sau None."""
    if g1[0] == "C" and g2[0] == "L":
        g1, g2 = g2, g1
    if g2[0] == "L":
        (_t, p, u), (_t, q, v) = g1, g2
        d = u[0] * v[1] - u[1] * v[0]
        if abs(d) < 1e-12:
            return None
        w = q - p
        return p + u * ((w[0] * v[1] - w[1] * v[0]) / d)
    if g1[0] == "L":
        (_t, p, u), (_t, c, r) = g1, g2
        m = p + u * float((c - p) @ u)
        h = r * r - float((m - c) @ (m - c))
        if h < -1e-9 * r * r:
            return None
        s = [m + u * math.sqrt(max(h, 0.0)), m - u * math.sqrt(max(h, 0.0))]
    else:
        (_t, c, r), (_t, k, q) = g1, g2
        d = math.dist(c, k)
        if d < 1e-12:
            return None
        a = (r * r - q * q + d * d) / (2 * d)
        h = r * r - a * a
        if h < -1e-9 * r * r:
            return None
        u = (k - c) / d
        v = np.array([-u[1], u[0]]) * math.sqrt(max(h, 0.0))
        s = [c + u * a + v, c + u * a - v]
    return min(s, key=lambda x: math.dist(x, langa))


def _arc_tangent(p, t, q):
    """Arcul (sau linia) care pleaca din p dupa directia t si ajunge in q."""
    w = q - p
    s, L2 = float(t[0] * w[1] - t[1] * w[0]), float(w @ w)
    if abs(s) * 2e5 < L2:
        return {"t": "L", "a": p.tolist(), "b": q.tolist()}
    r = L2 / (2 * s)                                 # cu semn: > 0 = la stanga
    c = p + np.array([-t[1], t[0]]) * r
    e = {"t": "A", "a": p.tolist(), "b": q.tolist(), "c": c.tolist(), "r": abs(r), "ccw": r > 0}
    u = math.atan2(p[1] - c[1], p[0] - c[0]) + (1 if r > 0 else -1) * dxf.arc_unghi(e) / 2
    e["m"] = [float(c[0] + abs(r) * math.cos(u)), float(c[1] + abs(r) * math.sin(u))]
    return e


def in_arce(el, tol=0.002):
    """Curba spline sau elipsa ca lant de arce tangente intre ele, cu abaterea sub `tol` [mm]."""
    bs = bspline(el)
    noduri = sorted({round(float(u), 12) for u in el["U"][el["deg"]:len(el["U"]) - el["deg"]]})
    eps = (noduri[-1] - noduri[0]) * 1e-9

    def punct(u):
        q = bs.point(u)
        return np.array([q.x, q.y])

    def directia(u):
        d = bs.derivative(u, 1)[1]
        v = np.array([d.x, d.y])
        return v / np.linalg.norm(v)

    def bucata(u0, u1, adanc):
        p, q, t0, t1 = punct(u0), punct(u1), directia(u0 + eps), directia(u1 - eps)
        v, t, a = q - p, t0 + t1, 2 * (1 - float(t0 @ t1))
        vt, vv = float(v @ t), float(v @ v)
        d = vv / (2 * vt) if a < 1e-9 and vt > 0 else (math.sqrt(vt * vt + a * vv) - vt) / a if a >= 1e-9 else 0.0
        if d > 0 and float(t0 @ t1) > 0.5:
            m = (p + q + (t0 - t1) * d) / 2
            e = [_arc_tangent(p, t0, m), _arc_tangent(m, t1 if a < 1e-12 else _tang_la(p, t0, m), q)]
            ln = shapely.LineString(np.vstack([puncte_fine(x) for x in e]))
            if all(ln.distance(shapely.Point(punct(u0 + (u1 - u0) * k / 10))) < tol for k in range(1, 10)):
                return e
        if adanc > 12:
            raise ValueError("Curba are colturi sau bucle: golul conic nu se poate face din ea.")
        um = (u0 + u1) / 2
        return bucata(u0, um, adanc + 1) + bucata(um, u1, adanc + 1)
    out = [e for u0, u1 in zip(noduri, noduri[1:]) for e in bucata(u0, u1, 0)]
    for x, y in zip(out, out[1:]):
        y["a"] = x["b"]
    out[0]["a"], out[-1]["b"] = list(el["P"][0]), list(el["P"][-1])
    return out


def _tang_la(p, t, q):
    """Directia in q a arcului care pleaca din p dupa t."""
    w = (q - p) / np.linalg.norm(q - p)
    return 2 * float(t @ w) * w - t


def puncte_fine(el):
    """Ca `puncte`, dar des, pentru masurarea abaterii."""
    if el["t"] == "L":
        return puncte(el)
    a0, th = math.atan2(el["a"][1] - el["c"][1], el["a"][0] - el["c"][0]), dxf.arc_unghi(el)
    u = a0 + np.linspace(0, th if el["ccw"] else -th, max(3, math.ceil(th / 0.01)))
    return np.column_stack([el["c"][0] + el["r"] * np.cos(u), el["c"][1] + el["r"] * np.sin(u)])


def numai_arce(p):
    """Profilul cu elipsele si curbele spline trecute in arce; bucatile curbei i se numesc i + k/1000."""
    if not any(e["t"] == "S" for e in p.lant):
        return p
    idx, lant = [], []
    for i, e in zip(p.idx, p.lant):
        b = in_arce(e) if e["t"] == "S" else [e]
        idx += [round(i + k / 1000, 3) for k in range(len(b))] if len(b) > 1 else [i]
        lant += b
    return Profil(idx, lant)


def largit(p, d):
    """Profilul cu toate laturile mutate cu d spre exterior (d < 0: spre interior); aceleasi elemente, in aceeasi
    ordine. Ridica ValueError daca o latura ar disparea."""
    if abs(d) < 1e-12:
        return p
    if any(e["t"] == "S" for e in p.lant):
        raise ValueError("Forma are curbe spline sau elipse: golul conic se poate face numai din linii si arce.")
    prea = ValueError("Unghiul sau adancimea sunt prea mari: o latura a formei ar disparea.")
    nou = []
    for e in p.lant:
        e = dict(e)
        if e["t"] == "L":
            t = tangenta(e)
            v = np.array([t[1], -t[0]]) * d          # exteriorul este in dreapta sensului de parcurgere
            e["a"], e["b"] = (np.array(e["a"]) + v).tolist(), (np.array(e["b"]) + v).tolist()
        else:
            r = e["r"] + (d if e["t"] == "C" or e["ccw"] else -d)
            if r < 1e-5:
                raise prea
            if e["t"] == "A":
                f = lambda q, c=e["c"], k=r / e["r"]: [c[0] + (q[0] - c[0]) * k, c[1] + (q[1] - c[1]) * k]
                e["a"], e["b"], e["m"] = f(e["a"]), f(e["b"]), f(e["m"])
            e["r"] = r
        nou.append(e)
    if nou[0]["t"] != "C":
        capat = []
        for i, e in enumerate(nou):                  # punctul de inceput al fiecarui element
            q = nou[i - 1]
            if math.dist(q["b"], e["a"]) < 1e-7 * max(1.0, abs(d)):
                capat.append(e["a"])
                continue
            x = _taie(_curba(q), _curba(e), p.lant[i]["a"])
            if x is None:
                raise prea
            capat.append([float(x[0]), float(x[1])])
        for i, e in enumerate(nou):
            u0 = dxf.arc_unghi(e) if e["t"] == "A" else 0.0
            t0 = tangenta(e)
            e["a"], e["b"] = capat[i], capat[(i + 1) % len(nou)]
            if e["t"] == "L":
                if float(np.subtract(e["b"], e["a"]) @ t0) < 1e-6:
                    raise prea
            else:
                u = dxf.arc_unghi(e)
                if abs(u - u0) > math.pi / 2 or u > 2 * math.pi - 1e-6:
                    raise prea
                a0 = math.atan2(e["a"][1] - e["c"][1], e["a"][0] - e["c"][0]) + (u if e["ccw"] else -u) / 2
                e["m"] = [e["c"][0] + e["r"] * math.cos(a0), e["c"][1] + e["r"] * math.sin(a0)]
    out = Profil(p.idx, nou)
    if not out.valid:
        raise prea
    return out


def trepte(p, d):
    """Largirea cu d, pe trepte: cand o latura sau o raza mica ajunge la zero, vecinele ei se intalnesc direct.
    -> [(d0, d1, profilul la d0, profilul la d1)]."""
    out, d0, sg = [], 0.0, 1 if d > 0 else -1
    while len(out) < 40:
        rest = abs(d) - abs(d0)
        try:
            return out + [(d0, d, p, largit(p, d - d0))]
        except ValueError as e:
            eroare = e
        bun, rau = 0.0, rest
        for _ in range(45):
            m = (bun + rau) / 2
            try:
                largit(p, sg * m)
                bun = m
            except ValueError:
                rau = m
        q = largit(p, sg * bun)
        if bun > 1e-6:
            out.append((d0, d0 + sg * bun, p, q))
            d0 += sg * bun
        lung = [math.dist(e["a"], e["b"]) if e["t"] == "L" else e["r"] * (
            2 * math.pi if e["t"] == "C" else dxf.arc_unghi(e)) for e in q.lant]
        k = [i for i, x in enumerate(lung) if x > 1e-4]
        if len(k) == len(lung) or len(k) < 2:        # nu s-a stins o latura: forma s-ar rupe in bucati
            raise eroare
        lant = [dict(q.lant[i]) for i in k]
        for i, e in enumerate(lant):
            u = lant[i - 1]
            if math.dist(u["b"], e["a"]) > 1e-9:
                x = _taie(_curba(u), _curba(e), e["a"])
                if x is None or math.dist(x, e["a"]) > 1e-2:
                    raise eroare
                u["b"] = e["a"] = [float(x[0]), float(x[1])]
        p = Profil([q.idx[i] for i in k], lant)
        if not p.valid:
            raise eroare
    raise eroare


def gaseste(elemente, tol=TOL, fara=()):
    """Profilele elementelor care nu sunt in `fara`. -> (toate profilele inchise ale desenului, {indicele unei dubluri: indicele liniei pastrate})."""
    prof, muchii, vazut_c, copii = [], [], [], {}
    idx = [i for i, e in enumerate(elemente) if not e.get("aux") and i not in fara]
    cap, cine = [], []
    for i in idx:
        el = elemente[i]
        if el["t"] == "C":
            j = next((j for c, r, j in vazut_c if math.dist(el["c"], c) < tol and abs(el["r"] - r) < tol), None)
            if j is None:
                vazut_c.append((el["c"], el["r"], i))
                prof.append(Profil([i], [el]))
            else:
                copii[i] = j
            continue
        a, b = capete(el)
        cap += [a, b]
        cine.append(i)
    nod, xy = _noduri(cap, tol)
    dubluri = {}
    for k, i in enumerate(cine):
        el, u, v = elemente[i], nod[2 * k], nod[2 * k + 1]
        if u == v:                               # element inchis singur (spline, arc complet) sau unul minuscul
            P = puncte(el)
            if np.ptp(P, axis=0).max() > 2 * tol:
                if el["t"] == "A":
                    el = {"t": "C", "c": el["c"], "r": el["r"]}
                elif el["t"] == "S":
                    el = _muta(el, xy[u], xy[u])
                prof.append(Profil([i], [el]))
            continue
        el = _muta(el, xy[u], xy[v])
        P = puncte(el)
        mij = P[len(P) // 2] if len(P) > 2 else (P[0] + P[1]) / 2
        if el["t"] == "A":
            mij = el["m"]
        lista = dubluri.setdefault((min(u, v), max(u, v)), [])
        j = next((j for m, j in lista if math.dist(mij, m) < 2 * tol), None)
        if j is not None:                        # aceeasi linie desenata de doua ori
            copii[i] = j
            continue
        lista.append((mij, i))
        muchii.append((i, el, u, v, P))
    prof += _regiuni(muchii)
    prof.sort(key=lambda p: p.arie)
    return prof, copii


def _regiuni(muchii):
    """Parcurge fetele grafului plan format de muchii -> profile."""
    vii = set(range(len(muchii)))
    lung = [float(np.sum(np.hypot(*np.diff(m[4], axis=0).T))) for m in muchii]
    while vii:
        pleaca = {}
        for k in vii:
            _i, _e, u, v, P = muchii[k]
            pleaca.setdefault(u, []).append((k, True, P))
            pleaca.setdefault(v, []).append((k, False, P[::-1]))
        ordine, poz = {}, {}
        for n, ls in pleaca.items():
            if len(ls) > 2:
                d = 0.1 * min(lung[k] for k, _f, _p in ls)
                ls = sorted(ls, key=lambda t: _unghi_plecare(t[2], d))
            ordine[n] = [(k, f) for k, f, _p in ls]
            for j, h in enumerate(ordine[n]):
                poz[h] = (n, j)
        fata, trasee = {}, []
        for h0 in poz:
            if h0 in fata:
                continue
            h, tr = h0, []
            while h not in fata:
                fata[h] = len(trasee)
                tr.append(h)
                n, j = poz[(h[0], not h[1])]     # la capatul muchiei: urmatoarea in sens orar fata de intoarcere
                h = ordine[n][(j - 1) % len(ordine[n])]
            trasee.append(tr)
        punti = {k for k in vii if fata[(k, True)] == fata[(k, False)]}
        if not punti:
            break
        vii -= punti                             # linii care nu inchid nimic (capete libere, legaturi)
    else:
        return []
    out, vazut = [], set()
    for tr in trasee:
        for ciclu in _cicluri(tr, muchii):
            cheie = frozenset(muchii[k][0] for k, _f in ciclu)
            if cheie in vazut:
                continue
            vazut.add(cheie)
            p = Profil([muchii[k][0] for k, _f in ciclu], [muchii[k][1] if f else invers(muchii[k][1]) for k, f in ciclu])
            if p.arie > 1e-6:
                out.append(p)
    return out


def _cicluri(tr, muchii):
    """Imparte un traseu care trece de mai multe ori prin acelasi nod in cicluri simple."""
    stiva, la = [], {}
    for h in tr:
        u = muchii[h[0]][2 if h[1] else 3]
        if u in la:
            k = la[u]
            yield stiva[k:]
            for g in stiva[k:]:
                la.pop(muchii[g[0]][2 if g[1] else 3], None)
            del stiva[k:]
        la[u] = len(stiva)
        stiva.append(h)
    if stiva:
        yield stiva
