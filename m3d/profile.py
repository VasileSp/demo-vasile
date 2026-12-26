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


def gaseste(elemente, tol=TOL):
    """-> (toate profilele inchise ale desenului, {indicele unei dubluri: indicele liniei pastrate})."""
    prof, muchii, vazut_c, copii = [], [], [], {}
    idx = [i for i, e in enumerate(elemente) if not e.get("aux")]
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
