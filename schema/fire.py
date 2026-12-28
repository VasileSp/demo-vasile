"""Trasarea automata a firelor in schema (grila 1,27 mm)."""
import heapq
import math

from .simboluri import simbol

G = 1.27


def _q(xy):
    return round(xy[0] / G), round(xy[1] / G)


def traseu(s, a, b, fara=None):
    """fir ortogonal de la a la b, ocolind piesele si fara sa se suprapuna peste alte fire"""
    A, Z = _q(a), _q(b)
    if A == Z:
        return None
    ocupat, pin, h, v = set(), set(), set(), set()
    iesire = {}
    for c in s.piese.values():
        sim = simbol(c['lib'], c['nume'])
        xs, ys = [], []
        for g in sim['gr']:
            if g[0] == 'T':
                continue
            q = g[1] if g[0] == 'L' else [(g[1] - g[3], g[2] - g[3]), (g[1] + g[3], g[2] + g[3])] if g[0] == 'C' else [g[1:3], g[3:5], g[5:7]]
            for p in q:
                x, y = s.punct(c, *p)
                xs.append(x)
                ys.append(y)
        if xs and c['tip'] != 'ETICHETA':
            for i in range(math.ceil((min(xs) - .3) / G), math.floor((max(xs) + .3) / G) + 1):
                for j in range(math.ceil((min(ys) - .3) / G), math.floor((max(ys) + .3) / G) + 1):
                    ocupat.add((i, j))
        for p, xy in s.pini(c):
            pin.add(_q(xy))
            d = s.punct(c, p['dx'], p['dy'])
            iesire[_q(xy)] = (round((xy[0] - d[0]) / 1e-3), round((xy[1] - d[1]) / 1e-3))
            n = max(abs(xy[0] - d[0]), abs(xy[1] - d[1])) / G
            for k in range(1, int(n + .5) + 1):         # terminalul insusi
                ocupat.add(_q((xy[0] + (d[0] - xy[0]) * k / max(n, 1), xy[1] + (d[1] - xy[1]) * k / max(n, 1))))
    for f in s.fire:
        if f is fara:
            continue
        for p, q in zip(f, f[1:]):
            p, q = _q(p), _q(q)
            if p[1] == q[1]:
                h |= {(i, p[1]) for i in range(min(p[0], q[0]), max(p[0], q[0]) + 1)}
            else:
                v |= {(p[0], j) for j in range(min(p[1], q[1]), max(p[1], q[1]) + 1)}
        pin |= {_q(f[0]), _q(f[-1])}
    x0, x1 = min(A[0], Z[0]) - 30, max(A[0], Z[0]) + 30
    y0, y1 = min(A[1], Z[1]) - 30, max(A[1], Z[1]) + 30
    D = ((1, 0), (0, 1), (-1, 0), (0, -1))

    def semn(t):
        return (t > 0) - (t < 0)
    best, H, din = {}, [], {}
    for k in range(4):
        cost = 0
        if A in iesire:
            e = iesire[A]
            cost = 0 if (semn(e[0]), semn(e[1])) == D[k] else 3
        best[(A, k)] = cost
        heapq.heappush(H, (cost, A, k))
    fin = None
    while H:
        c, p, k = heapq.heappop(H)
        if c > best[(p, k)] + 1e-9:
            continue
        if p == Z:
            fin = (p, k)
            break
        for m in range(4):
            if (m - k) % 4 == 2:
                continue
            n = (p[0] + D[m][0], p[1] + D[m][1])
            if not (x0 <= n[0] <= x1 and y0 <= n[1] <= y1):
                continue
            w = c + 1 + (0 if m == k else 4)
            if n != Z:
                if n in pin:
                    continue
                if n in ocupat:
                    w += 60
                if n in (h if m % 2 == 0 else v):
                    w += 40                             # peste un fir paralel
                elif n in h or n in v:
                    w += 2
            elif Z in iesire:
                e = iesire[Z]
                if (semn(-e[0]), semn(-e[1])) != D[m]:
                    w += 3
            if w < best.get((n, m), 1e9):
                best[(n, m)] = w
                din[(n, m)] = (p, k)
                heapq.heappush(H, (w + 0, n, m))
    if fin is None:
        return [a, (b[0], a[1]), b] if a[0] != b[0] and a[1] != b[1] else [a, b]
    P = [fin[0]]
    while fin in din:
        fin = din[fin]
        P.append(fin[0])
    P = [(round(i * G, 3), round(j * G, 3)) for i, j in P[::-1]]
    P[0], P[-1] = tuple(a), tuple(b)
    return curat(P)


def curat(P):
    o = [P[0]]
    for q in P[1:]:
        if q == o[-1]:
            continue
        if len(o) > 1 and ((o[-2][0] == o[-1][0] == q[0]) or (o[-2][1] == o[-1][1] == q[1])):
            o[-1] = q
        else:
            o.append(q)
    return o
