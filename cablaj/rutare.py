"""Rutare automata pe 1-2 straturi cu trasee cat mai groase.

1. Grila; fiecare legatura cauta drumul cel mai ieftin (Dijkstra), unde locurile
   inguste costa mai mult -> traseele se departeaza unele de altele.
2. Conflictele se rezolva prin negociere (rupe si rutez din nou).
3. Drumurile se indreapta (finisare.py), apoi fiecare traseu se ingroasa pana la
   limita data de izolatie, cu latime constanta pe portiuni lungi (vecinii impart
   egal spatiul, apoi se umple restul).
"""
import math

import numpy as np
import shapely
from scipy.ndimage import distance_transform_edt
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, MultiLineString, MultiPoint, Point

from .finisare import finiseaza, nivele, trepte
from .model import Eroare, arbore, latime_pentru

R2 = math.sqrt(2)


class Grila:
    def __init__(self, pr, W):
        self.pr, self.W = pr, W
        r = pr.reguli
        self.c, self.rm = r['izolatie'], r['traseu_min'] / 2
        self.rv = r['via_d'] / 2
        self.P = pr.paduri()
        b = pr.placa
        self.g = self._pas()
        while b['w'] * b['h'] / self.g ** 2 > 260000:
            self.g *= 1.25
        g = self.g
        self.i0, self.j0 = math.ceil(b['x0'] / g), math.ceil(b['y0'] / g)
        self.nx = math.floor((b['x0'] + b['w']) / g) - self.i0 + 1
        self.ny = math.floor((b['y0'] + b['h']) / g) - self.j0 + 1
        if self.nx < 3 or self.ny < 3:
            raise Eroare('Placa este prea mica.')
        self.X = (np.arange(self.nx) + self.i0) * g
        self.Y = (np.arange(self.ny) + self.j0) * g
        self.str = 'B' if r['straturi'] == 1 else 'FB'
        self.nl = len(self.str)
        self.n2 = self.nx * self.ny
        self._distante()
        self._graf()

    def _pas(self):
        mic = 9.0
        for c in {c['capsula'] for c in self.pr.piese.values()}:
            q = self.pr.capsule[c]['pads']
            xy = np.array([(p['x'], p['y']) for p in q])
            if len(xy) > 1:
                d = np.hypot(xy[:, None, 0] - xy[None, :, 0], xy[:, None, 1] - xy[None, :, 1])
                d[d < 1e-6] = 9
                mic = min(mic, d.min())
        return 0.635 if mic > 2.4 else 0.3175 if mic > 1.2 else 0.2

    def _distante(self):
        ny, nx, g = self.ny, self.nx, self.g
        big = max(self.W, 2 * self.rv) + self.c + 1.0
        self.big = big
        self.d1 = np.full((self.nl, ny, nx), big)
        self.d2 = np.full((self.nl, ny, nx), big)
        self.n1 = np.full((self.nl, ny, nx), -1)
        self.netid = {n: i for i, n in enumerate(self.pr.nets)}
        liber = len(self.netid)
        self.pid, self.own = [], {}
        for p in self.P:
            if p['net'] is None:
                k, liber = liber, liber + 1
            else:
                k = self.netid[p['net']]
            self.pid.append(k)
            m = big + max(p['w'], p['h']) / 2
            ia, ib = np.searchsorted(self.X, [p['x'] - m, p['x'] + m])
            ja, jb = np.searchsorted(self.Y, [p['y'] - m, p['y'] + m])
            # nodul de plecare: cel mai apropiat de centrul padului
            i = min(max(int(round(p['x'] / g)) - self.i0, 0), nx - 1)
            j = min(max(int(round(p['y'] / g)) - self.j0, 0), ny - 1)
            p['nod'] = [l * self.n2 + j * nx + i for l, s in enumerate(self.str) if s in p['straturi']]
            if ia >= ib or ja >= jb:
                continue
            XX, YY = np.meshgrid(self.X[ia:ib], self.Y[ja:jb])
            d = shapely.distance(p['poly'], shapely.points(XX, YY))
            sl = (slice(ja, jb), slice(ia, ib))
            for l, s in enumerate(self.str):
                if s not in p['straturi']:
                    continue
                d1, d2, n1 = self.d1[l][sl], self.d2[l][sl], self.n1[l][sl]
                same = n1 == k
                d1[same] = np.minimum(d1[same], d[same])
                a = ~same & (d < d1)
                d2[a], d1[a], n1[a] = d1[a], d[a], k
                b = ~same & ~a & (d < d2)
                d2[b] = d[b]
                self.own.setdefault(k, np.zeros((self.nl, ny, nx), bool))[l][sl] |= d < 1e-9
            for q in p['nod']:
                self.own.setdefault(k, np.zeros((self.nl, ny, nx), bool)).reshape(-1)[q] = True
        b = self.pr.placa
        ex = np.minimum(self.X - b['x0'], b['x0'] + b['w'] - self.X)
        ey = np.minimum(self.Y - b['y0'], b['y0'] + b['h'] - self.Y)
        self.edge = np.minimum(ex[None, :], ey[:, None]) - self.pr.reguli['margine'] + self.c

    def liber(self, k):
        """Distanta pana la cuprul strain (paduri / margine) pentru legatura k."""
        return np.minimum(np.where(self.n1 == k, self.d2, self.d1), self.edge[None])

    def _graf(self):
        nx, ny, n2 = self.nx, self.ny, self.n2
        J, I = np.mgrid[0:ny, 0:nx]
        src, dst, st = [], [], []
        for l in range(self.nl):
            sus = self.str[l] == 'F'
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                ok = (I + di >= 0) & (I + di < nx) & (J + dj >= 0) & (J + dj < ny)
                a = (J[ok] * nx + I[ok]) + l * n2
                w = R2 if di and dj else 1.0
                if self.nl == 2:
                    if di and dj:
                        w *= 1.08
                    elif (dj != 0) == sus:       # sus: orizontal, jos: vertical
                        w *= 1.2
                    if sus:
                        w *= 1.05
                src.append(a)
                dst.append(a + dj * nx + di)
                st.append(np.full(a.size, w * self.g))
        self.nt = sum(a.size for a in src)
        if self.nl == 2:
            a = np.arange(n2)
            src += [a, a + n2]
            dst += [a + n2, a]
            st += [np.zeros(n2), np.zeros(n2)]
        src, dst, st = map(np.concatenate, (src, dst, st))
        o = np.argsort(src, kind='stable')
        self.src, self.dst, self.st = src[o], dst[o].astype(np.int32), st[o]
        self.isv = o >= self.nt
        self.vnod = self.src[self.isv] % n2
        self.ptr = np.concatenate([[0], np.cumsum(np.bincount(src, minlength=self.nl * n2))]).astype(np.int32)

    def cauta(self, cost, vcost, surse):
        c = cost.reshape(-1)
        with np.errstate(invalid='ignore'):          # 0 * inf la muchiile de trecere, inlocuite mai jos
            w = self.st * (c[self.src] + c[self.dst]) * 0.5
        w[self.isv] = vcost.reshape(-1)[self.vnod]
        M = csr_matrix((w, self.dst, self.ptr), shape=(c.size, c.size))
        d, pred, _ = dijkstra(M, directed=True, indices=np.asarray(sorted(surse)), return_predecessors=True, min_only=True)
        return d, pred


class Rutor:
    def __init__(self, pr, W, progres, anulat, alfa=4.0):
        self.G = G = Grila(pr, W)
        self.pr, self.alfa, self.progres, self.anulat = pr, alfa, progres, anulat
        r = pr.reguli
        self.nets = [n for n, v in pr.nets.items() if len(v) > 1]
        self.pad = {n: [p for p in G.P if p['net'] == n] for n in self.nets}
        # latimea dorita: cel putin cat cere curentul
        self.W = {n: min(max(W, latime_pentru(pr.curent.get(n, 0) or 0, r['cupru_um'], r['delta_t'])), max(r['traseu_max'], W)) for n in self.nets}
        self.noduri = {n: set() for n in self.nets}
        self.muchii = {n: [] for n in self.nets}
        self.lipsa = {n: [] for n in self.nets}
        shp = (G.nl, G.ny, G.nx)
        self.ist = np.zeros(shp)
        self.fd = {n: G.liber(G.netid[n]) for n in self.nets}
        q = max(1, int(math.ceil((G.rv - G.rm) / G.g)))
        self.disc = [(a, b) for a in range(-q, q + 1) for b in range(-q, q + 1) if math.hypot(a, b) * G.g <= max(G.rv - G.rm, 0) + 1e-6]

    def altii(self, n):
        """Distanta pana la axele celorlalte trasee."""
        G = self.G
        m = np.ones((G.nl, G.ny, G.nx), bool)
        f = m.reshape(-1)
        for k, s in self.noduri.items():
            if k != n and s:
                f[np.fromiter(s, int, len(s))] = False
                for v in self.via(k):
                    j, i = divmod(v, G.nx)
                    for a, b in self.disc:
                        if 0 <= j + a < G.ny and 0 <= i + b < G.nx:
                            m[:, j + a, i + b] = False
        return np.stack([distance_transform_edt(x) * G.g if not x.all() else np.full(x.shape, 1e3) for x in m])

    def via(self, n):
        n2 = self.G.n2
        return {a % n2 for a, b in self.muchii[n] if a // n2 != b // n2}

    def ruteaza(self, n, pres, tare=False):
        G, c, rm = self.G, self.G.c, self.G.rm
        self.noduri[n], self.muchii[n], self.lipsa[n] = set(), [], []
        fd, dt = self.fd[n], self.altii(n)
        own = G.own[G.netid[n]]
        half = np.minimum(np.minimum(fd - c, (dt - c) / 2), self.W[n] / 2)
        sq = 1 - np.clip(half, 0, None) / (self.W[n] / 2)
        cost = 1 + self.alfa * sq * sq
        conf = (dt < 2 * rm + c - 1e-6) & ~own
        cost[own] = 0.6
        cost[conf] = np.inf if tare else (cost + pres * (1 + self.ist))[conf]
        cost[(fd < rm + c - 1e-6) & ~own] = np.inf
        if G.nl == 2:
            v = np.full((G.ny, G.nx), 6.0 + self.W[n])
            f2, t2 = fd.min(0), dt.min(0)
            cv = t2 < G.rv + rm + c
            v[cv] = np.inf if tare else 20.0 + 8 * pres
            v[f2 < G.rv + c] = np.inf
            v[own.any(0)] = np.inf
            for p in self.pad[n]:              # pad cu gaura = trecere gratuita
                if len(p['nod']) == 2:
                    v.reshape(-1)[p['nod'][0]] = 1e-3
        else:
            v = np.zeros((G.ny, G.nx))
        # grupuri de paduri
        rest = [set(p['nod']) for p in self.pad[n]]
        start = min(range(len(rest)), key=lambda i: self.pad[n][i]['x'] + self.pad[n][i]['y'])
        S = rest.pop(start)
        while rest:
            d, pred = G.cauta(cost, v, S)
            tinte = [(d[q], q, i) for i, s in enumerate(rest) for q in s]
            dm, q, i = min(tinte)
            if not np.isfinite(dm):
                # insula: incearca legarea celorlalte paduri intre ele mai tarziu
                self.lipsa[n] += [min(s) for s in rest]
                break
            u = q
            while u not in S:
                p = int(pred[u])
                self.muchii[n].append((p, u))
                self.noduri[n].add(u)
                self.noduri[n].add(p)
                if p in S:
                    break
                u = p
            S = S | self.noduri[n] | rest[i]
            rest.pop(i)

    def conflicte(self):
        """noduri aflate prea aproape de alt traseu, pe legaturi"""
        G, out = self.G, {}
        for n in self.nets:
            if not self.noduri[n]:
                continue
            dt = self.altii(n).reshape(-1)
            own = G.own[G.netid[n]].reshape(-1)
            a = np.fromiter(self.noduri[n], int)
            r = a[(dt[a] < 2 * G.rm + G.c - 1e-6) & ~own[a]]
            vv = np.fromiter(self.via(n), int)
            if vv.size:
                t2 = dt.reshape(G.nl, G.n2).min(0)
                r = np.concatenate([r, vv[t2[vv] < G.rv + G.rm + G.c - 1e-6]])
            if r.size:
                out[n] = r
        return out

    def ordine(self):
        def cheie(n):
            P = self.pad[n]
            l = max(p['x'] for p in P) - min(p['x'] for p in P) + max(p['y'] for p in P) - min(p['y'] for p in P)
            return (-(self.pr.curent.get(n) or 0), l)
        return sorted(self.nets, key=cheie)

    def lucreaza(self, maxit=28):
        ordi = self.ordine()
        pres, best = 1.5, None
        lista = ordi
        for it in range(maxit):
            for k, n in enumerate(lista):
                if self.anulat():
                    raise Eroare('Oprit.')
                self.ruteaza(n, pres)
                self.progres((it + k / len(lista)) / maxit)
            cf = self.conflicte()
            if not cf:
                break
            tot = sum(len(v) for v in cf.values())
            if best is None or tot < best[0]:
                best = (tot, {n: set(s) for n, s in self.noduri.items()}, {n: list(m) for n, m in self.muchii.items()}, it)
            elif it - best[3] > 12:
                break
            f = self.ist.reshape(-1)
            for r in cf.values():
                f[r] += 1.0
            pres *= 1.5
            lista = [n for n in ordi if n in cf]
            if it % 4 == 3:
                lista = lista[::-1]
        if cf:                                   # scoate pe rand legatura cea mai vinovata
            if best and best[0] < sum(len(v) for v in cf.values()):
                self.noduri, self.muchii = best[1], best[2]
                cf = self.conflicte()
            scoase = []
            while cf:
                n = max(cf, key=lambda k: len(cf[k]))
                self.noduri[n], self.muchii[n] = set(), []
                scoase.append(n)
                cf = self.conflicte()
            for n in scoase:
                self.ruteaza(n, 0, tare=True)
        # rafinare: fiecare legatura cauta un drum mai larg, fara conflicte
        for _ in range(2):
            for n in ordi:
                if self.anulat():
                    raise Eroare('Oprit.')
                v = (self.noduri[n], self.muchii[n], self.lipsa[n])
                self.ruteaza(n, 0, tare=True)
                if len(self.lipsa[n]) > len(v[2]):
                    self.noduri[n], self.muchii[n], self.lipsa[n] = v
        return self

    # ------------------------------------------------ lanturi + indreptare
    def lanturi(self):
        """net -> [(strat, [(x,y),...])], treceri"""
        G = self.G
        out, vias = {}, []

        def xy(u):
            j, i = divmod(u % G.n2, G.nx)
            return float(G.X[i]), float(G.Y[j])
        for n in self.nets:
            vec, tv = {}, set()
            padn = {q: p for p in self.pad[n] for q in p['nod']}
            for a, b in {tuple(sorted(m)) for m in self.muchii[n]}:
                if a // G.n2 != b // G.n2:
                    if not (a in padn and padn[a]['d'] > 0):
                        tv.add(a % G.n2)
                    continue
                vec.setdefault(a, set()).add(b)
                vec.setdefault(b, set()).add(a)
            vias += [(n, *xy(v)) for v in tv]
            cap = {u for u in vec if len(vec[u]) != 2 or u in padn or (u % G.n2) in tv}
            if vec and not cap:
                cap = {next(iter(vec))}
            L, vaz = [], set()
            for u in cap:
                for w in vec[u]:
                    if (u, w) in vaz:
                        continue
                    lant = [u, w]
                    vaz |= {(u, w), (w, u)}
                    while lant[-1] not in cap:
                        a = next(q for q in vec[lant[-1]] if q != lant[-2])
                        vaz |= {(lant[-1], a), (a, lant[-1])}
                        lant.append(a)
                    L.append((G.str[u // G.n2], [xy(q) for q in lant]))
            # cioturi de la nod la centrul real al padului
            for p in self.pad[n]:
                for q in p['nod']:
                    if q in vec:
                        a = xy(q)
                        if math.dist(a, (p['x'], p['y'])) > 1e-3:
                            L.append((G.str[q // G.n2], [a, (p['x'], p['y'])]))
            out[n] = [(s, _coliniar(l)) for s, l in L]
        return out, vias


def _coliniar(l):
    o = [l[0]]
    for a, b in zip(l[1:], l[2:]):
        p = o[-1]
        if abs((a[0] - p[0]) * (b[1] - a[1]) - (a[1] - p[1]) * (b[0] - a[0])) > 1e-7:
            o.append(a)
    o.append(l[-1])
    return o


def _octil(a, b):
    """drumuri cu 1-2 segmente la 0/45/90 grade intre a si b"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    m = min(abs(dx), abs(dy))
    if m < 1e-6 or abs(abs(dx) - abs(dy)) < 1e-6:
        return [[a, b]]
    sx, sy = math.copysign(m, dx), math.copysign(m, dy)
    return [[a, (a[0] + sx, a[1] + sy), b], [a, (b[0] - sx, b[1] - sy), b]]


def indreapta(pr, L, vias, P, W):
    """Scurteaza cotiturile inutile fara sa ingusteze locul disponibil."""
    c, me = pr.reguli['izolatie'], pr.reguli['margine']
    rv = pr.reguli['via_d'] / 2
    bord = pr.poli_placa().exterior
    for n in L:
        for k, (s, l) in enumerate(L[n]):
            if len(l) < 3:
                continue
            pads = shapely.union_all([p['poly'] for p in P if p['net'] != n and s in p['straturi']] +
                                     [Point(x, y).buffer(rv) for m, x, y in vias if m != n])
            alt = [q for m in L if m != n for t, q in L[m] if t == s]
            alt = MultiLineString(alt) if alt else None

            def larg(q):
                q = LineString(q)
                h = min(W / 2, q.distance(bord) - me)
                if not pads.is_empty:
                    h = min(h, q.distance(pads) - c)
                return min(h, (q.distance(alt) - c) / 2) if alt is not None else h
            schimb, tur = True, 0
            while schimb and tur < 4:
                schimb, tur = False, tur + 1
                i = 0
                while i < len(l) - 2:
                    for j in range(len(l) - 1, i + 1, -1):
                        vechi = l[i:j + 1]
                        lv = sum(math.dist(a, b) for a, b in zip(vechi, vechi[1:]))
                        w0 = None
                        for nou in _octil(l[i], l[j]):
                            ln = sum(math.dist(a, b) for a, b in zip(nou, nou[1:]))
                            if ln > lv + 1e-6 or (len(nou) >= len(vechi) and ln > lv - 1e-3):
                                continue
                            w0 = larg(vechi) if w0 is None else w0
                            if larg(nou) >= w0 - 1e-6:
                                l = _coliniar(l[:i] + nou + l[j + 1:])
                                schimb = True
                                break
                        else:
                            continue
                        break
                    i += 1
            L[n][k] = (s, l)
    return L


def ingroasa(pr, L, vias, P, pas=0.25):
    """Fiecare traseu primeste cea mai mare latime permisa, constanta pe portiuni lungi."""
    r = pr.reguli
    c, me, rv, rM = r['izolatie'] + .008, r['margine'] + .002, r['via_d'] / 2, r['traseu_max'] / 2
    bord = pr.poli_placa().exterior
    T = []
    for n in L:
        for s, l in L[n]:
            q = [l[0]]
            for a, b in zip(l, l[1:]):
                d = math.dist(a, b)
                if d < 1e-9:
                    continue
                k = max(1, math.ceil(d / pas))
                q += [(a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k) for i in range(1, k + 1)]
            if len(q) > 1:
                T.append(dict(net=n, strat=s, q=np.array(q)))
    for t in T:
        pt = shapely.points(t['q'])
        h = np.minimum(rM, shapely.distance(pt, bord) - me)
        for p in P:
            if p['net'] != t['net'] and t['strat'] in p['straturi']:
                h = np.minimum(h, shapely.distance(pt, p['poly']) - c)
        for m, x, y in vias:
            if m != t['net']:
                h = np.minimum(h, np.hypot(t['q'][:, 0] - x, t['q'][:, 1] - y) - rv - c)
        t['lim'] = np.maximum(h, 0.02)
        own = shapely.union_all([p['poly'] for p in P if p['net'] == t['net'] and t['strat'] in p['straturi']])
        t['liber'] = shapely.distance(pt, own) < 1e-6
    grup = {}
    for t in T:
        grup.setdefault((t['strat'], t['net']), []).append(t)

    def dist(A, B, rb=None):
        out = np.full(len(A), 1e3)
        for i in range(0, len(A), 1500):
            D = np.hypot(A[i:i + 1500, None, 0] - B[None, :, 0], A[i:i + 1500, None, 1] - B[None, :, 1])
            out[i:i + 1500] = (D if rb is None else D - rb).min(1)
        return out
    vec = {k: [t for (s, n), v in grup.items() if s == k[0] and n != k[1] for t in v] for k in grup}
    for k, v in grup.items():
        B = np.concatenate([t['q'] for t in vec[k]]) if vec[k] else None
        for t in v:
            t['r'] = t['lim'].copy() if B is None else np.maximum(np.minimum(t['lim'], (dist(t['q'], B) - c) / 2), 0.02)
    niv = nivele(r['traseu_min'] / 2, rM)
    for v in grup.values():
        for t in v:
            t['r'] = trepte(t['q'], t['r'], niv, t['liber'])
    ord_ = sorted(grup, key=lambda k: -(pr.curent.get(k[1]) or 0))
    for tur in range(3):
        for k in ord_:
            if vec[k]:
                B = np.concatenate([t['q'] for t in vec[k]])
                rb = np.concatenate([t['r'] for t in vec[k]])
                for t in grup[k]:
                    t['r'] = np.maximum(np.minimum(t['lim'], dist(t['q'], B, rb) - c), 0.02)
            for t in grup[k]:
                t['r'] = trepte(t['q'], t['r'], niv, t['liber'])
    return [dict(net=t['net'], strat=t['strat'], p=_rar(t['q'], t['r'])) for t in T]


def _rar(q, r):
    """scoate punctele care se obtin prin interpolare"""
    o, i = [0], 0
    n = len(q)
    while i < n - 1:
        j = i + 1
        while j + 1 < n:
            a, b = q[i], q[j + 1]
            L = math.hypot(*(b - a))
            if L < 1e-9:
                break
            m = np.arange(i + 1, j + 1)
            t = ((q[m] - a) @ (b - a)) / L ** 2
            e = q[m] - (a + t[:, None] * (b - a))
            if np.hypot(*e.T).max() > 1e-4 or np.abs(r[m] - (r[i] + t * (r[j + 1] - r[i]))).max() > 0.008:
                break
            j += 1
        o.append(j)
        i = j
    return [[round(float(q[k][0]), 4), round(float(q[k][1]), 4), round(float(r[k]), 4)] for k in o]


def _subtire(pr, tr, P):
    """cate trasee au, in afara padurilor proprii, portiuni sub latimea minima"""
    k = 0
    for t in tr:
        own = shapely.union_all([p['poly'] for p in P if p['net'] == t['net'] and t['strat'] in p['straturi']])
        a = np.array(t['p'])
        k += bool(((shapely.distance(shapely.points(a[:, :2]), own) > 1e-6) & (2 * a[:, 2] < pr.reguli['traseu_min'] - .02)).any())
    return k


def _nota(pr, tr, vias, lipsa, P):
    """cat de bun e rezultatul: legaturi facute, gatuiri, grosime medie"""
    pad = {}
    for p in P:
        if p['net']:
            pad.setdefault((p['net']), []).append(p)
    mn, sl, sw = {}, 0.0, 0.0
    for t in tr:
        own = shapely.union_all([p['poly'] for p in pad[t['net']] if t['strat'] in p['straturi']])
        a = np.array(t['p'])
        afara = shapely.distance(shapely.points(a[:, :2]), own) > 1e-6
        if afara.any():
            mn[t['net']] = min(mn.get(t['net'], 9), a[afara, 2].min())
        l = np.hypot(*np.diff(a[:, :2], axis=0).T)
        sl += l.sum()
        sw += (l * (a[1:, 2] + a[:-1, 2])).sum()
    med = sw / sl if sl else 0
    gat = np.mean([2 * v for v in mn.values()]) if mn else 0
    return -100 * lipsa + 4 * gat + 3 * med - 0.12 * len(vias) - 0.002 * sl


def ruteaza(pr, progres=lambda f, t='': None, anulat=lambda: False, incercari=3):
    if not pr.nets:
        raise Eroare('Nu exista legaturi de rutat.')
    r = pr.reguli
    if r['traseu_min'] > r['traseu_max']:
        raise Eroare('Traseul minim este mai lat decat cel maxim.')
    if r['via_gaura'] >= r['via_d']:
        raise Eroare('Gaura trecerii trebuie sa fie mai mica decat diametrul ei.')
    if r['straturi'] == 1:
        rau = [c['ref'] for c in pr.piese.values()
               if not pr.pe_spate(c) and any(p['d'] == 0 for p in pr.capsule[c['capsula']]['pads'])]
        if rau:
            raise Eroare('La un strat, piesele mixte (SMD + gauri) nu pot fi rutate: ' + ', '.join(rau))
    P = pr.paduri()
    pl = pr.poli_placa()
    afara = sorted({p['ref'] for p in P if not pl.contains(p['poly'])})
    if afara:
        raise Eroare('Piese in afara placii: ' + ', '.join(afara))
    best = None
    var = [(r['traseu_max'], 4.0), (max(r['traseu_max'] / 2, r['traseu_min']), 4.0), (r['traseu_max'], 1.5), (r['traseu_max'], 10.0)][:incercari]
    for k, (W, alfa) in enumerate(var):
        R = Rutor(pr, W, lambda f, k=k: progres((k + f) / len(var), f'Rutare, varianta {k + 1} din {len(var)}'), anulat, alfa)
        R.lucreaza()
        L, vias = R.lanturi()
        brut = L
        L = indreapta(pr, {n: [(a, list(b)) for a, b in v] for n, v in L.items()}, vias, P, r['traseu_max'])
        tr = ingroasa(pr, L, vias, P, .5)
        lip = _lipsa(pr, P, tr, vias)
        nota = _nota(pr, tr, vias, len(lip), P)
        if best is None or nota > best[0]:
            best = (nota, tr, vias, lip, brut)
    progres(.97, 'Finisare')
    vechi = (_subtire(pr, best[1], P), len(best[3]))
    for marja in (.3, 1.0):                              # a doua incercare tine traseele mai departe unul de altul
        tr = ingroasa(pr, finiseaza(pr, best[4], best[2], P, anulat=anulat, marja=marja), best[2], P)
        lip = _lipsa(pr, P, tr, best[2])
        if (_subtire(pr, tr, P), len(lip)) <= vechi:
            best = (0, tr, best[2], lip)
            break
    pr.trasee = best[1]
    pr.vias = [dict(net=n, x=round(x, 4), y=round(y, 4)) for n, x, y in best[2]]
    pr.nerutate = best[3]
    progres(1.0, 'Gata')
    return pr


def _lipsa(pr, P, tr, vias):
    """legaturile ramase: grupuri neunite ale fiecarui net (dupa axele traseelor)"""
    from .cupru import grupuri
    out = []
    for n, g in grupuri(pr, P, tr, [dict(net=a, x=x, y=y) for a, x, y in vias]).items():
        if len(g) < 2:
            continue
        cen = [[(P[i]['x'], P[i]['y']) for i in q] for q in g]
        D = [[min((math.dist(a, b), a, b) for a in u for b in v) if u is not v else (0, u[0], u[0]) for v in cen] for u in cen]
        gata, rest = [0], list(range(1, len(cen)))
        while rest:
            d, i, j = min((D[i][j][0], i, j) for i in gata for j in rest)
            out.append((n, D[i][j][1], D[i][j][2]))
            gata.append(j)
            rest.remove(j)
    return out


def fa_tot(pr, progres=lambda f, t='': None, anulat=lambda: False, incercari=3):
    """Asezare + rutare; daca nu incape si placa e automata, mareste spatiul dintre piese."""
    from .plasare import aseaza
    sp, best = pr.reguli['spatiu'], None
    N = 4
    for k in range(N):
        q = pr.copie()
        aseaza(q, sp, lambda f, t='', k=k: progres((k + 0.35 * f) / N, f'Incercarea {k + 1}: asezare'), anulat, samanta=k + 1)
        ruteaza(q, lambda f, t='', k=k: progres((k + 0.35 + 0.65 * f) / N, f'Incercarea {k + 1}: ' + t.lower()), anulat, incercari)
        if best is None or len(q.nerutate) < len(best.nerutate):
            best = q
        if not best.nerutate:
            break
        if pr.placa['auto']:
            sp += 1.0
    pr.piese, pr.placa, pr.trasee, pr.vias, pr.nerutate = best.piese, best.placa, best.trasee, best.vias, best.nerutate
    progres(1.0, 'Gata')
    return pr
