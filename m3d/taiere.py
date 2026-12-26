"""Trim: unde se taie liniile unui desen si ce ramane din ele. Parametrul unui element merge de la 0 la 1."""
import math

import numpy as np
from ezdxf.math import BSpline

from . import dxf, profile

TOL = profile.TOL


def _nod(e, u):
    return e["U"][0] + (e["U"][-1] - e["U"][0]) * u


def pct(e, U):
    """Punctele elementului la parametrii U -> (N x 2)."""
    U = np.atleast_1d(np.asarray(U, float))
    if e["t"] == "L":
        a, b = np.array(e["a"], float), np.array(e["b"], float)
        return a + (b - a) * U[:, None]
    if e["t"] == "S":
        b = profile.bspline(e)
        return np.array([(p.x, p.y) for p in b.points([min(max(_nod(e, u), e["U"][0]), e["U"][-1]) for u in U])], float)
    a0, th = _unghiuri(e)
    x = a0 + th * U
    return np.column_stack([e["c"][0] + e["r"] * np.cos(x), e["c"][1] + e["r"] * np.sin(x)])


def _unghiuri(e):
    if e["t"] == "C":
        return 0.0, 2 * math.pi
    return math.atan2(e["a"][1] - e["c"][1], e["a"][0] - e["c"][0]), dxf.arc_unghi(e) * (1 if e["ccw"] else -1)


def proiectie(e, q):
    """Punctul elementului cel mai apropiat de q -> (parametrul, distanta)."""
    q = np.asarray(q, float)
    if e["t"] == "L":
        a, d = np.array(e["a"], float), np.subtract(e["b"], e["a"])
        u = min(max(float((q - a) @ d) / float(d @ d), 0.0), 1.0)
    elif e["t"] == "S":
        U = np.linspace(0, 1, 40 * max(len(e["P"]) - e["deg"], 1) + 1)
        k = int(np.hypot(*(pct(e, U) - q).T).argmin())
        lo, hi = U[max(k - 1, 0)], U[min(k + 1, len(U) - 1)]
        for _ in range(12):                      # se strange in jurul minimului
            V = np.linspace(lo, hi, 9)
            k = int(np.hypot(*(pct(e, V) - q).T).argmin())
            lo, hi = V[max(k - 1, 0)], V[min(k + 1, 8)]
        u = (lo + hi) / 2
    else:
        a0, th = _unghiuri(e)
        x = (math.atan2(q[1] - e["c"][1], q[0] - e["c"][0]) - a0) * (1 if th > 0 else -1) % (2 * math.pi)
        u = x / abs(th)
        if u > 1:                                # in afara arcului: capatul mai apropiat
            u = 0.0 if 2 * math.pi - x < x - abs(th) else 1.0
    return u, float(math.dist(pct(e, u)[0], q))


def _curbe(g1, g2):
    """Punctele comune a doua drepte / cercuri intregi."""
    if g1[0] == "C" and g2[0] == "L":
        g1, g2 = g2, g1
    if g2[0] == "L":
        p = profile._taie(g1, g2, g1[1])
        return [] if p is None else [p]
    if g1[0] == "L":
        (_t, p, u), (_t, c, r) = g1, g2
        m = p + u * float((c - p) @ u)
        v, h = u, r * r - float((m - c) @ (m - c))
        tol = 2 * r * 1e-6
    else:
        (_t, c, r), (_t, k, q) = g1, g2
        d = math.dist(c, k)
        if d < 1e-9:
            return []
        a = (r * r - q * q + d * d) / (2 * d)
        w = (k - c) / d
        m, v, h, tol = c + w * a, np.array([-w[1], w[0]]), r * r - a * a, 2 * r * 1e-6
    if h < -tol:
        return []
    s = math.sqrt(max(h, 0.0))
    return [m + v * s, m - v * s] if s > 1e-6 else [m]


def _cu_spline(e, f):
    """Punctele comune ale curbei spline e cu elementul f."""
    U = np.linspace(0, 1, 40 * max(len(e["P"]) - e["deg"], 1) + 1)
    if f["t"] == "S":
        V = np.linspace(0, 1, 40 * max(len(f["P"]) - f["deg"], 1) + 1)
        A, B, out = pct(e, U), pct(f, V), []
        d1, d2 = A[1:] - A[:-1], B[1:] - B[:-1]
        w = B[None, :-1] - A[:-1, None]
        x = lambda a, b: a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]
        den = x(d1[:, None], d2[None])
        with np.errstate(divide="ignore", invalid="ignore"):
            s, t = x(w, d2[None]) / den, x(w, d1[:, None]) / den
        for i, j in zip(*np.nonzero((s >= 0) & (s <= 1) & (t >= 0) & (t <= 1))):
            z = np.array([U[i] + s[i, j] * (U[1] - U[0]), V[j] + t[i, j] * (V[1] - V[0])])
            for _ in range(8):                   # Newton pe cele doua curbe
                h = 1e-6
                y = np.clip(z, h, 1 - h)
                F = pct(e, z[0])[0] - pct(f, z[1])[0]
                J = np.column_stack([(pct(e, y[0] + h)[0] - pct(e, y[0] - h)[0]) / (2 * h),
                                     -(pct(f, y[1] + h)[0] - pct(f, y[1] - h)[0]) / (2 * h)])
                if abs(np.linalg.det(J)) < 1e-12:
                    break
                z = np.clip(z - np.linalg.solve(J, F), 0, 1)
            out.append(pct(e, z[0])[0])
        return out
    g = profile._curba(f)
    if g[0] == "L":
        dist = lambda P: (P[:, 0] - g[1][0]) * g[2][1] - (P[:, 1] - g[1][1]) * g[2][0]
    else:
        dist = lambda P: np.hypot(*(P - g[1]).T) - g[2]
    D, out = dist(pct(e, U)), []
    for i in np.flatnonzero(np.sign(D[:-1]) * np.sign(D[1:]) < 0):
        lo, hi, s = U[i], U[i + 1], D[i]
        for _ in range(45):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if dist(pct(e, m))[0] * s > 0 else (lo, m)
        out.append(pct(e, (lo + hi) / 2)[0])
    return out + [pct(e, U[i])[0] for i in np.flatnonzero(D == 0)]


def intersectii(e, f):
    """Parametrii la care elementul e este taiat sau atins de f (inclusiv de un capat al lui f care se sprijina pe el)."""
    if e["t"] == "S":
        P = _cu_spline(e, f)
    elif f["t"] == "S":
        P = _cu_spline(f, e)
    else:
        P = _curbe(profile._curba(e), profile._curba(f))
    P = [p for p in P if proiectie(f, p)[1] < TOL] + list(profile.capete(f) or ())
    return [u for u, d in (proiectie(e, p) for p in P) if d < TOL]


def parte(e, u, v):
    """Bucata elementului dintre parametrii u < v (la cerc v poate trece de 1)."""
    if e["t"] == "L":
        a, b = pct(e, [u, v]).tolist()
        return {"t": "L", "a": a if u > 0 else e["a"], "b": b if v < 1 else e["b"]}
    if e["t"] == "S":
        b = profile.bspline(e)
        k0, k1 = _nod(e, u), _nod(e, v)
        if v < 1:
            b = _rupe(b, k1)[0]
        if u > 0:
            b = _rupe(b, k0)[1]
        return {"t": "S", "deg": b.degree, "P": [[float(p[0]), float(p[1])] for p in b.control_points],
                "U": [float(x) for x in b.knots()], "W": [float(x) for x in b.weights()] if b.is_rational else []}
    a0, th = _unghiuri(e)
    r = dxf.arc(e["c"], e["r"], a0 + th * u, a0 + th * v, th > 0)
    if e["t"] == "A":
        r.update({k: e[k] for k, da in (("a", u <= 0), ("b", v >= 1)) if da})
    return r


def _rupe(b, t):
    """Curba impartita la nodul t: nodul se repeta de `grad` ori, apoi punctele de control se despart."""
    p, U = b.degree, list(b.knots())
    W = list(b.weights()) or [1.0] * b.count
    P = [np.array([q[0] * w, q[1] * w, w]) for q, w in zip(b.control_points, W)]
    ori = sum(abs(x - t) < 1e-10 for x in U)
    for _ in range(p - ori):                     # Boehm, in coordonate omogene
        k = max(i for i in range(len(U) - 1) if U[i] <= t + 1e-10 and U[i] < U[i + 1] and t < U[i + 1] - 1e-10)
        Q = []
        for i in range(len(P) + 1):
            if i <= k - p:
                Q.append(P[i])
            elif i > k:
                Q.append(P[i - 1])
            else:
                a = (t - U[i]) / (U[i + p] - U[i])
                Q.append(P[i - 1] * (1 - a) + P[i] * a)
        P = Q
        U.insert(k + 1, t)
    i0 = next(i for i, x in enumerate(U) if abs(x - t) < 1e-10)
    st = (P[:i0], [*U[:i0 + p], t])
    dr = (P[i0 - 1:], [t, *U[i0:]])
    return [BSpline([(q[0] / q[2], q[1] / q[2], 0) for q in X], order=p + 1, knots=K,
                    weights=[q[2] for q in X] if b.is_rational else None) for X, K in (st, dr)]


def bucata(e, taieturi, u0):
    """Ce se scoate din e la parametrul u0 -> (bucata scoasa, [bucatile care raman])."""
    cerc = e["t"] == "C"
    U, P = [], []
    cap = [] if cerc else list(pct(e, [0, 1]))
    for u in sorted(x % 1.0 if cerc else x for x in taieturi):
        q = pct(e, u)[0]
        if all(math.dist(q, x) > TOL for x in cap + P):
            U.append(u)
            P.append(q)
    if cerc:
        if len(U) < 2:
            return e, []
        jos = max((u for u in U if u <= u0), default=U[-1] - 1)
        sus = min((u for u in U if u > u0), default=U[0] + 1)
        return parte(e, jos, sus), [parte(e, sus, jos + 1)]
    jos, sus = max((u for u in U if u <= u0), default=0.0), min((u for u in U if u > u0), default=1.0)
    if jos == 0 and sus == 1:
        return e, []
    return parte(e, jos, sus), [parte(e, a, b) for a, b in ((0.0, jos), (sus, 1.0)) if b > a]
