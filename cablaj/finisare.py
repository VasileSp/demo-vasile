"""Finisarea traseelor: linii drepte la 0/45/90 grade, coturi putine, latime constanta pe portiuni lungi.

Rutarea da drumuri in pasi de grila. Aici:
1. lanturile se prind de centrul padurilor; la o ramificatie doua lanturi devin trunchi, al treilea se poate muta de-a lungul lui;
2. fiecare lant cauta scurtaturi in 1-2 segmente care scad costul (lungime / loc disponibil + coturi);
3. latimea se alege din trepte, prin programare dinamica: cat mai lat, cu cat mai putine schimbari.
"""
import math

import numpy as np
import shapely
from scipy.ndimage import distance_transform_edt

COT = {0: 0.0, 1: 1.0, 2: 4.0, 3: 12.0, 4: 30.0}          # costul unei schimbari de directie, in pasi de 45 grade


def _dir(a, b):
    """directia segmentului in grade; None daca are lungime zero"""
    if math.dist(a, b) < 1e-6:
        return None
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def _cot(u, v):
    if u is None or v is None:
        return 0.0
    d = abs((v - u + 180) % 360 - 180) / 45
    k = min(int(d), 3)
    return COT[k] + (COT[k + 1] - COT[k]) * (d - k)


def _stramb(u):
    """1 daca segmentul nu e la multiplu de 45 de grade"""
    return 0.0 if u is None or abs((u + 22.5) % 45 - 22.5) < .05 else 1.0


class Camp:
    """Pentru un strat: cat loc (raza) are un traseu al legaturii n in fiecare punct al placii."""

    def __init__(self, pr, P, vias):
        self.pr, self.P, self.vias = pr, P, vias
        b, r = pr.placa, pr.reguli
        self.g = max(.1, math.sqrt(b['w'] * b['h'] / 450000))
        self.x0, self.y0 = b['x0'], b['y0']
        self.nx, self.ny = int(b['w'] / self.g) + 2, int(b['h'] / self.g) + 2
        self.X, self.Y = np.meshgrid(self.x0 + np.arange(self.nx) * self.g, self.y0 + np.arange(self.ny) * self.g)
        self.c = r['izolatie']
        self.bord = np.minimum(np.minimum(self.X - b['x0'], b['x0'] + b['w'] - self.X), np.minimum(self.Y - b['y0'], b['y0'] + b['h'] - self.Y)) - r['margine']
        self.pete = {}
        for i, p in enumerate(P):
            self.pete[i] = self._pata(p['poly'])
        self.pv = [self._pata(shapely.Point(x, y).buffer(r['via_d'] / 2)) for _, x, y in vias]
        self.fix = {}

    def _pata(self, poly):
        a, b, c, d = poly.bounds
        i0, i1 = max(int((a - self.x0) / self.g), 0), min(int((c - self.x0) / self.g) + 2, self.nx)
        j0, j1 = max(int((b - self.y0) / self.g), 0), min(int((d - self.y0) / self.g) + 2, self.ny)
        return (slice(j0, j1), slice(i0, i1)), shapely.contains_xy(poly, self.X[j0:j1, i0:i1], self.Y[j0:j1, i0:i1])

    def _dist(self, m):
        return distance_transform_edt(~m) * self.g if m.any() else np.full(m.shape, 1e3)

    def camp(self, n, s, L):
        if (n, s) not in self.fix:
            m = np.zeros((self.ny, self.nx), bool)
            for i, p in enumerate(self.P):
                if p['net'] != n and s in p['straturi']:
                    m[self.pete[i][0]] |= self.pete[i][1]
            for (z, q), v in zip(self.pv, self.vias):
                if v[0] != n:
                    m[z] |= q
            self.fix[(n, s)] = np.minimum(self.bord, self._dist(m) - self.c)
        m = np.zeros((self.ny, self.nx), bool)
        for k, l in L.items():
            if k != n:
                for t in l:
                    if t['strat'] == s and len(t['p']) > 1:
                        q = _puncte(t['p'], self.g * .9)
                        m[np.clip(((q[:, 1] - self.y0) / self.g + .5).astype(int), 0, self.ny - 1), np.clip(((q[:, 0] - self.x0) / self.g + .5).astype(int), 0, self.nx - 1)] = True
        return np.minimum(self.fix[(n, s)], (self._dist(m) - self.c) / 2)

    def ia(self, h, x, y):
        return h[np.clip(((y - self.y0) / self.g + .5).astype(int), 0, self.ny - 1), np.clip(((x - self.x0) / self.g + .5).astype(int), 0, self.nx - 1)]


def _puncte(l, pas):
    o = [np.array(l[:1], float)]
    for a, b in zip(l, l[1:]):
        k = max(1, math.ceil(math.dist(a, b) / pas))
        o.append(np.array(a) + (np.array(b) - np.array(a)) * (np.arange(1, k + 1) / k)[:, None])
    return np.concatenate(o)


def _curat(l):
    """scoate punctele dublate si cele aflate pe linie dreapta"""
    o = []
    for a in l:
        a = (float(a[0]), float(a[1]))
        if o and math.dist(o[-1], a) < 1e-4:
            continue
        while len(o) > 1:
            u, v = _dir(o[-2], o[-1]), _dir(o[-1], a)
            if abs((v - u + 180) % 360 - 180) < .02:
                o.pop()
            else:
                break
        o.append(a)
    return o


def _fragmente(l, pas):
    """puncte in plus pe segmentele lungi, de unde poate incepe o scurtatura"""
    o = [l[0]]
    for a, b in zip(l, l[1:]):
        k = max(1, min(8, round(math.dist(a, b) / pas)))
        o += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
    return o


class Cost:
    def __init__(self, camp, h, rm, rM, marja):
        self.camp, self.rm, self.rM = camp, rm, rM
        self.f = .8 / (np.clip(h, 0, rM) + .15) ** 1.3 + np.where(h < rm + marja * camp.g, 200.0, 0.0)

    def segmente(self, A, B):
        """costul fiecarui segment A[i]-B[i]"""
        d = np.hypot(*(B - A).T)
        k = np.maximum(np.ceil(d / (1.5 * self.camp.g)).astype(int), 1)
        i = np.repeat(np.arange(len(A)), k)
        t = (np.arange(k.sum()) - np.repeat(np.cumsum(k) - k, k) + .5) / k[i]
        q = A[i] + (B[i] - A[i]) * t[:, None]
        return np.bincount(i, self.camp.ia(self.f, q[:, 0], q[:, 1]), len(A)) * d / k

    def drum(self, l):
        if len(l) < 2:
            return 1e9
        a = np.array(l)
        u = [_dir(p, q) for p, q in zip(l, l[1:])]
        return float(self.segmente(a[:-1], a[1:]).sum()) + sum(_cot(p, q) for p, q in zip(u, u[1:])) + 2.5 * sum(map(_stramb, u))


def _octil(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = min(abs(dx), abs(dy))
    if m < 1e-5 or abs(abs(dx) - abs(dy)) < 1e-5:
        return [a]
    sx, sy = math.copysign(m, dx), math.copysign(m, dy)
    return [(a[0] + sx, a[1] + sy), (b[0] - sx, b[1] - sy)]


def _cauta(cost, l, start=None):
    """cel mai ieftin lant obtinut din l prin scurtaturi; start = puncte de unde poate pleca (pe trunchi)"""
    l = _curat(l)
    best = cost.drum(l) if start is None else 1e9
    for _ in range(30):
        v = _fragmente(l, 1.3)
        u = [_dir(a, b) for a, b in zip(v, v[1:])]
        a = np.array(v)
        sg = cost.segmente(a[:-1], a[1:]) + 2.5 * np.array([_stramb(x) for x in u]) / np.array([1.0] * len(u))
        ct = [_cot(x, y) for x, y in zip(u, u[1:])]
        N = len(v)
        pre = np.concatenate([[0], np.cumsum(sg)]) + np.concatenate([[0, 0], np.cumsum(ct)])[:N]        # pana la i, cu coturile dinainte
        post = pre[-1] - pre
        cand = []
        for i in range(N if start is None else 0):
            for j in range(i + 1, N):
                if j > i + 1 or _stramb(u[i]):
                    cand += [(i, j, v[i], m, v[j]) for m in _octil(v[i], v[j])]
        if start is not None:
            for p in start:
                for j in range(N):
                    if math.dist(p, v[j]) > .05:
                        cand += [(-1, j, p, m, v[j]) for m in _octil(p, v[j])]
        if not cand:
            break
        A, M, B = (np.array([c[k] for c in cand], float) for k in (2, 3, 4))
        z = cost.segmente(A, M) * (np.hypot(*(M - A).T) > 1e-6) + cost.segmente(M, B)
        tot = z + np.array([pre[c[0]] if c[0] >= 0 else 0 for c in cand]) + np.array([post[c[1]] - (ct[c[1] - 1] if 0 < c[1] < N - 1 else 0) for c in cand])
        ord_ = np.argsort(tot)
        gata = True
        lim = best - .02
        for k in ord_[:60]:                          # costul exact, cu coturi, pentru cele mai bune
            if tot[k] >= lim:
                break
            i, j, p, m, q = cand[k]
            nou = _curat(([] if i < 0 else v[:i + 1]) + [p, m, q] + v[j + 1:])
            x = cost.drum(nou)
            if x < lim:
                lim, l2, gata = x, nou, False
        if gata:
            break
        best, l, start = lim, l2, None if start is None else [l2[0]] if len(l2) > 1 else start
        if start is not None:
            start = None
    return l, best


def _leaga(L, P, vias):
    """prinde capetele de centrul padurilor, uneste lanturile in trunchiuri la ramificatii"""
    out = {}
    for n, l in L.items():
        pads = [p for p in P if p['net'] == n]
        fixe = [(p['x'], p['y']) for p in pads] + [(x, y) for m, x, y in vias if m == n]
        T = []
        for s, q in l:
            q = [tuple(a) for a in q]
            cen = []
            for a in (q[0], q[-1]):
                k = next((p for p in pads if s in p['straturi'] and p['poly'].distance(shapely.Point(a)) < 1e-6), None)
                cen.append((k['x'], k['y']) if k else None)
            if cen[0] and cen[0] == cen[1]:
                continue                                       # ramane in acelasi pad
            q = ([cen[0]] if cen[0] else []) + q + ([cen[1]] if cen[1] else [])
            T.append(dict(strat=s, p=_curat(q), pe=[None, None]))
        T = [t for t in T if len(t['p']) > 1]

        def cheie(a, s):
            return (s, round(a[0], 3), round(a[1], 3))
        fx = {(round(a[0], 3), round(a[1], 3)) for a in fixe}
        while True:
            nod = {}
            for i, t in enumerate(T):
                for e in (0, -1):
                    if t['pe'][e] is None:
                        nod.setdefault(cheie(t['p'][e], t['strat']), []).append((i, e))
            nod = {k: v for k, v in nod.items() if len(v) > 1 and k[1:] not in fx and len({i for i, _ in v}) == len(v)}
            if not nod:
                break
            k, v = next(iter(nod.items()))

            def iese(i, e):
                p = T[i]['p']
                return _dir(p[0], p[1]) if e == 0 else _dir(p[-1], p[-2])
            _, a, b = min((abs(abs((iese(*a) - iese(*b) + 180) % 360 - 180) - 180), a, b) for x, a in enumerate(v) for b in v[:x])
            u, w = T[a[0]], T[b[0]]
            p = (u['p'] if a[1] == -1 else u['p'][::-1]) + (w['p'] if b[1] == 0 else w['p'][::-1])
            t = dict(strat=u['strat'], p=_curat(p), pe=[u['pe'][0 if a[1] == -1 else -1], w['pe'][-1 if b[1] == 0 else 0]])
            for i, e in v:
                if i not in (a[0], b[0]):
                    T[i]['pe'][e] = t
            for q in T:                                        # cine statea pe lanturile unite sta acum pe trunchi
                q['pe'] = [t if z is u or z is w else z for z in q['pe']]
            T = [q for q in T if q is not u and q is not w] + [t]
        # ramurile dupa trunchiul lor
        o, pus = [], set()
        while len(o) < len(T):
            m = [t for t in T if id(t) not in pus and all(z is None or id(z) in pus for z in t['pe'])] or [t for t in T if id(t) not in pus]
            o += m
            pus |= {id(t) for t in m}
        out[n] = o
    return out


def finiseaza(pr, L, vias, P, progres=lambda f: None, anulat=lambda: False, marja=.3):
    """L = lanturile rutarii -> {net: [(strat, puncte)]}"""
    r = pr.reguli
    rm, rM = r['traseu_min'] / 2, r['traseu_max'] / 2
    T = _leaga(L, P, vias)
    C = Camp(pr, P, vias)
    ordi = sorted(T, key=lambda n: (-(pr.curent.get(n) or 0), sum(len(t['p']) for t in T[n])))
    for tur in range(3):
        for k, n in enumerate(ordi):
            if anulat():
                from .model import Eroare
                raise Eroare('Oprit.')
            cost = {s: Cost(C, C.camp(n, s, T), rm, rM, marja) for s in {t['strat'] for t in T[n]}}
            vechi = [list(t['p']) for t in T[n]]
            v0 = sum(cost[t['strat']].drum(t['p']) for t in T[n])
            for t in T[n]:
                c = cost[t['strat']]
                for e in (0, -1):
                    if t['pe'][e] is not None:
                        a = t['p'] if e == 0 else t['p'][::-1]
                        st = [tuple(x) for x in _puncte(t['pe'][e]['p'], .5)]
                        a, _ = _cauta(c, a, st)
                        t['p'] = a if e == 0 else a[::-1]
                t['p'], _ = _cauta(c, t['p'])
            if sum(cost[t['strat']].drum(t['p']) for t in T[n]) > v0 + 1e-6 and tur:
                for t, p in zip(T[n], vechi):
                    t['p'] = p
            progres((tur + (k + 1) / len(ordi)) / 3)
    return {n: [(t['strat'], t['p']) for t in T[n]] for n in T}


# ------------------------------------------------------------------ latimi
def nivele(rm, rM):
    """razele permise: latimi din 0,1 in 0,1 mm pana la 1 mm, apoi din 0,2 in 0,2"""
    w = [x / 10 for x in range(1, 10)] + [1 + .2 * k for k in range(60)]
    return np.array(sorted({round(rm, 4), round(rM, 4)} | {round(x / 2, 4) for x in w if 2 * rm < x < 2 * rM}))


def trepte(q, h, niv, liber, pret=2.5):
    """raza constanta pe portiuni: maximizeaza suprafata minus `pret` la fiecare schimbare
    (plus cat de mare e saltul), ca un traseu ingust sa nu aiba umflaturi scurte. liber = puncte din padul propriu"""
    ds = np.hypot(*np.diff(q, axis=0).T)
    g = np.concatenate([[ds[0]], (ds[:-1] + ds[1:]) / 2, [ds[-1]]]) if len(ds) > 1 else np.array([ds[0], ds[0]]) / 2
    niv = np.concatenate([[0.0], niv])
    N, K = len(q), len(niv)
    val = np.where(niv[None] <= h[:, None] + 1e-9, niv[None], -1e6) * g[:, None]
    val[:, 0] = -3 * g                                       # sub latimea minima doar daca nu se poate altfel
    S, din = val[0].copy(), np.zeros((N, K), int)
    for i in range(1, N):
        p = pret * (.05 if liber[i] and liber[i - 1] else 1)
        z = S[:, None] - np.where(np.eye(K, dtype=bool), 0, p + (p / pret) * 1.5 * np.abs(niv[:, None] - niv[None]))
        din[i] = z.argmax(0)
        S = z.max(0) + val[i]
    k = int(S.argmax())
    r = np.empty(N)
    for i in range(N - 1, -1, -1):
        r[i] = niv[k] if k else min(h[i], niv[1])
        k = din[i][k]
    for i in range(1, N):                                    # trecere lina intre doua latimi
        r[i] = min(r[i], r[i - 1] + .7 * ds[i - 1])
    for i in range(N - 2, -1, -1):
        r[i] = min(r[i], r[i + 1] + .7 * ds[i])
    return np.maximum(r, .02)
