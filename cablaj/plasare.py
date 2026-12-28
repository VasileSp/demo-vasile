"""Asezare automata: recoacere simulata (lungime legaturi, suprapuneri, margini)."""
import math
import random

from .model import Eroare, arbore, roteste


def pas_asezare(pr):
    return 0.635 if any(p['d'] == 0 for c in pr.piese.values() for p in pr.capsule[c['capsula']]['pads']) else 1.27


def _incrucisari(pr):
    g = {}
    for p in pr.paduri():
        if p['net']:
            g.setdefault(p['net'], []).append((p['x'], p['y']))
    seg = [(n, v[i], v[j]) for n, v in g.items() for i, j in arbore(v)]
    lung = sum(math.dist(a, b) for _, a, b in seg)
    k = 0

    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    for i, (n, a, b) in enumerate(seg):
        for m, c, d in seg[i + 1:]:
            if n != m and o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0:
                k += 1
    return lung, k


def _o_asezare(pr, spatiu, samanta, progres, anulat, efort):
    rnd = random.Random(samanta)
    pas = pas_asezare(pr)
    piese = list(pr.piese.values())
    N = len(piese)
    idx = {a: n for n, v in pr.nets.items() for a in v}
    nume = {n: i for i, n in enumerate(pr.nets)}
    pini, cont = [], []
    for c in piese:
        cap, sp = pr.capsule[c['capsula']], pr.pe_spate(c)
        pr4, cr4 = [], []
        for r in (0, 90, 180, 270):
            pr4.append([(nume[idx[(c['ref'], p['n'])]], *roteste(p['x'], p['y'], r, sp))
                        for p in cap['pads'] if p['n'] and (c['ref'], p['n']) in idx])
            x0, y0, x1, y1 = cap['contur']
            a, b = roteste(x0, y0, r, sp), roteste(x1, y1, r, sp)
            cr4.append((min(a[0], b[0]) - spatiu / 2, min(a[1], b[1]) - spatiu / 2,
                        max(a[0], b[0]) + spatiu / 2, max(a[1], b[1]) + spatiu / 2))
        pini.append(pr4)
        cont.append(cr4)
    margine = [pr.capsule[c['capsula']]['margine'] for c in piese]
    netp = [[] for _ in nume]            # net -> piese
    for i in range(N):
        for n in {t[0] for t in pini[i][0]}:
            netp[n].append(i)
    ale = [sorted({t[0] for t in pini[i][0]}) for i in range(N)]
    auto = pr.placa['auto']
    e = pr.reguli['margine'] + 0.5
    if auto:
        A = sum((c[0][2] - c[0][0]) * (c[0][3] - c[0][1]) for c in cont) * 1.3
        lmax = max(max(c[0][2] - c[0][0], c[0][3] - c[0][1]) for c in cont)
        W = max(math.sqrt(A * 1.3), lmax + 2)
        H = max(A / W, min(max(min(c[0][2] - c[0][0], c[0][3] - c[0][1]) for c in cont) + 2, W))
        X0 = Y0 = 0.0
    else:
        X0, Y0, W, H = (pr.placa[k] for k in ('x0', 'y0', 'w', 'h'))
        # marginea piesei fata de placa nu include spatiul dintre piese
    lx0, ly0, lx1, ly1 = X0, Y0, X0 + W, Y0 + H
    if not auto:
        d = e - spatiu / 2
        lx0, ly0, lx1, ly1 = lx0 + d, ly0 + d, lx1 - d, ly1 - d
    fix = [c['fix'] for c in piese]
    mob = [i for i in range(N) if not fix[i]]
    if not mob:
        return
    st = []
    for i, c in enumerate(piese):
        if fix[i]:
            st.append((c['x'], c['y'], c['rot'] // 90))
        else:
            st.append((round(rnd.uniform(lx0, lx1) / pas) * pas, round(rnd.uniform(ly0, ly1) / pas) * pas, rnd.randrange(4)))

    def cadru(i, s):
        c = cont[i][s[2]]
        return s[0] + c[0], s[1] + c[1], s[0] + c[2], s[1] + c[3]
    cad = [cadru(i, st[i]) for i in range(N)]

    def lung(n):
        a = b = 1e9
        c = d = -1e9
        for i in netp[n]:
            x, y, r = st[i]
            for m, dx, dy in pini[i][r]:
                if m == n:
                    u, v = x + dx, y + dy
                    if u < a: a = u
                    if u > c: c = u
                    if v < b: b = v
                    if v > d: d = v
        return c - a + d - b
    L = [lung(n) for n in range(len(nume))]

    def local(i, k):
        """suprapuneri + iesiri din placa + conectori departe de margine"""
        a0, b0, a1, b1 = cad[i]
        s = 0.0
        for j in range(N):
            if j != i:
                c0, d0, c1, d1 = cad[j]
                u = (a1 if a1 < c1 else c1) - (a0 if a0 > c0 else c0)
                if u > 1e-6:
                    v = (b1 if b1 < d1 else d1) - (b0 if b0 > d0 else d0)
                    if v > 1e-6:
                        s += 3 + min(u, v) * 3 + u * v * 0.3
        o = max(0, lx0 - a0) + max(0, a1 - lx1) + max(0, ly0 - b0) + max(0, b1 - ly1)
        if o > 1e-6:
            s += 3 + 4 * o
        s *= k
        if margine[i]:
            # partea din fata a conectorului (y pozitiv in capsula) spre marginea placii
            r = st[i][2]
            s += 6 * max(0, (ly1 - b1, lx1 - a1, b0 - ly0, a0 - lx0)[r])
        return s
    total = int((6000 + 1600 * len(mob)) * efort)
    T0, T1 = max(W, H) * 0.6, 0.15
    for q in range(total):
        f = q / total
        T = T0 * (T1 / T0) ** f
        k = 0.6 + 8 * f
        if q % 400 == 0:
            progres(f)
            if anulat():
                raise Eroare('Oprit.')
        i = rnd.choice(mob)
        j = None
        z = rnd.random()
        x, y, r = st[i]
        if z < 0.6:
            R = max(pas * 1.5, max(W, H) * (1 - f) ** 1.5 * 0.6)
            nou = (round((x + rnd.uniform(-R, R)) / pas) * pas, round((y + rnd.uniform(-R, R)) / pas) * pas, r)
        elif z < 0.8:
            r2 = rnd.randrange(4)                 # rotire in jurul centrului
            c, d = cont[i][r], cont[i][r2]
            nou = (round((x + (c[0] + c[2] - d[0] - d[2]) / 2) / pas) * pas,
                   round((y + (c[1] + c[3] - d[1] - d[3]) / 2) / pas) * pas, r2)
        else:
            j = rnd.choice(mob)
            if j == i:
                continue
            nou = None
        if j is None:
            if nou == st[i]:
                continue
            v0, c0 = st[i], cad[i]
            e0 = local(i, k)
            nn = ale[i]
            st[i], cad[i] = nou, cadru(i, nou)
            Ln = [lung(n) for n in nn]
            dE = local(i, k) - e0 + sum(Ln) - sum(L[n] for n in nn)
            if dE <= 0 or rnd.random() < math.exp(-dE / T):
                for n, v in zip(nn, Ln):
                    L[n] = v
            else:
                st[i], cad[i] = v0, c0
        else:
            si, sj, ci, cj = st[i], st[j], cad[i], cad[j]
            e0 = local(i, k) + local(j, k)
            for a, s, c in ((i, si, cj), (j, sj, ci)):   # schimba centrele
                q0 = cont[a][s[2]]
                st[a] = (round(((c[0] + c[2]) / 2 - (q0[0] + q0[2]) / 2) / pas) * pas,
                         round(((c[1] + c[3]) / 2 - (q0[1] + q0[3]) / 2) / pas) * pas, s[2])
                cad[a] = cadru(a, st[a])
            nn = sorted(set(ale[i]) | set(ale[j]))
            Ln = [lung(n) for n in nn]
            dE = local(i, k) + local(j, k) - e0 + sum(Ln) - sum(L[n] for n in nn)
            if dE <= 0 or rnd.random() < math.exp(-dE / T):
                for n, v in zip(nn, Ln):
                    L[n] = v
            else:
                st[i], st[j], cad[i], cad[j] = si, sj, ci, cj
    # indreptare: impinge piesele ramase suprapuse in cel mai apropiat loc liber
    for _ in range(3):
        rau = [i for i in mob if _rau(i, cad, lx0, ly0, lx1, ly1)]
        if not rau:
            break
        for i in rau:
            if not _rau(i, cad, lx0, ly0, lx1, ly1):
                continue
            x, y, r = st[i]
            best = None
            nm = int(max(W, H) / pas) + 1
            for r2 in range(4):
                for a in range(-nm, nm + 1, 2):
                    for b in range(-nm, nm + 1, 2):
                        d = abs(a) + abs(b) + (0 if r2 == r else 6)
                        if best and d >= best[0]:
                            continue
                        s = (x + a * pas, y + b * pas, r2)
                        cad[i] = cadru(i, s)
                        if not _rau(i, cad, lx0, ly0, lx1, ly1):
                            best = (d, s)
            if best:
                st[i] = best[1]
            cad[i] = cadru(i, st[i])
    for c, s in zip(piese, st):
        c['x'], c['y'], c['rot'] = round(s[0], 4), round(s[1], 4), s[2] * 90


def _rau(i, cad, x0, y0, x1, y1):
    a0, b0, a1, b1 = cad[i]
    if a0 < x0 - 1e-6 or b0 < y0 - 1e-6 or a1 > x1 + 1e-6 or b1 > y1 + 1e-6:
        return True
    return any(j != i and min(a1, c[2]) - max(a0, c[0]) > 1e-6 and min(b1, c[3]) - max(b0, c[1]) > 1e-6
               for j, c in enumerate(cad))


def suprapuneri(pr):
    P = list(pr.piese.values())
    C = [pr.contur(c) for c in P]
    return [(P[i]['ref'], P[j]['ref']) for i in range(len(P)) for j in range(i + 1, len(P))
            if min(C[i][2], C[j][2]) - max(C[i][0], C[j][0]) > 1e-6 and min(C[i][3], C[j][3]) - max(C[i][1], C[j][1]) > 1e-6]


def potriveste_placa(pr):
    """Placa automata = cuprinde piesele + margine."""
    if not pr.piese:
        return
    C = [pr.contur(c) for c in pr.piese.values()]
    m = pr.reguli['margine'] + 1.5 + pr.reguli['spatiu'] / 2
    x0, y0 = min(c[0] for c in C) - m, min(c[1] for c in C) - m
    x1, y1 = max(c[2] for c in C) + m, max(c[3] for c in C) + m
    pr.placa.update(x0=round(x0, 3), y0=round(y0, 3), w=math.ceil((x1 - x0) * 2) / 2, h=math.ceil((y1 - y0) * 2) / 2)


def aseaza(pr, spatiu=None, progres=lambda f, t='': None, anulat=lambda: False, variante=3, samanta=1, efort=1.0):
    """Incearca mai multe asezari si o pastreaza pe cea mai buna."""
    if not pr.piese:
        raise Eroare('Nu exista piese de asezat.')
    spatiu = pr.reguli['spatiu'] if spatiu is None else spatiu
    best = None
    for v in range(variante):
        q = pr.copie()
        _o_asezare(q, spatiu, samanta * 100 + v, lambda f, v=v: progres((v + f) / variante, 'Asezare piese'), anulat, efort)
        if q.placa['auto']:
            potriveste_placa(q)
        l, k = _incrucisari(q)
        A = q.placa['w'] * q.placa['h']
        g = 12 if q.reguli['straturi'] == 1 else 4
        s = l + g * k + 1000 * len(suprapuneri(q)) + (0.03 * A if q.placa['auto'] else 0)
        if best is None or s < best[0]:
            best = (s, q)
    pr.piese, pr.placa = best[1].piese, best[1].placa
    pr.fara_rute()
    return pr
