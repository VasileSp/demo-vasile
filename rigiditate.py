# -*- coding: utf-8 -*-
"""Stanta Studio - retinerea in gura activa, sageata placilor si flambajul poansoanelor.

Retinerea: deseurile / piesele raman intepenite in portiunea dreapta (latimea de taiere h) a gurii active pana cand
urmatoarele le imping sub ea; fiecare cere forta k_imp x F, care se aduna la forta presei.

Rigiditatea: pachetul de jos (placa activa + placa de baza inferioara) sta pe masa presei, care are o deschidere pentru
cadere. Sub forta de taiere pachetul se incovoaie, gura activa se inclina, iar apasarea laterala a tablei o deschide.
Deplasarea muchiei taietoare fata de poanson, impreuna cu incovoierea poansonului, trebuie sa ramana sub ADM din jocul
pe parte. Metoda: elemente finite pe o retea dreptunghiulara (placa subtire Kirchhoff, elementul cu 12 grade de libertate;
starea plana de tensiune pentru deschiderea gurii), cu deschiderile reale ale placilor; masa presei sprijina numai la
apasare. Placile sunt socotite asezate una pe alta (nu lipite): rigiditatile se aduna.
"""
import math

import numpy as np

E, NU = 210000.0, 0.3
ADM = 0.5                 # deplasarea admisa a muchiei taietoare, parte din jocul pe parte j
K_LAT = 0.35              # forta laterala la taiere / forta de taiere (uzual 0,30 - 0,38)
C_FLAMB = 2.5             # siguranta minima la flambaj
K_MASA = 1000.0           # rigiditatea mesei presei [N/mm3]
BAZE = (30.0, 35.0, 40.0, 50.0, 60.0, 70.0, 80.0, 100.0)      # grosimile placii de baza inferioare [mm]
P_ASP = 0.1               # aspiratia maxima intre poanson si deseu (vid sub deseu) [N/mm2]
MARJA_MASA = 10.0         # masa presei: deschiderea minima = gaurile de cadere + atat de jur imprejur [mm]


# ============================================================ retinerea in gura activa
def k_imp(mat, s):
    """Coeficientul fortei de impingere a unei piese prin gura activa (valori uzuale din literatura)."""
    m = (mat or "").lower()
    if "alum" in m or m.startswith("al"):
        return 0.05
    if "cupru" in m or "alam" in m or "bronz" in m:
        return 0.06
    return next(k for lim, k in ((0.1, 0.10), (0.5, 0.063), (2.5, 0.055), (6.5, 0.045), (1e9, 0.025)) if s <= lim + 1e-9)


def retentie(ops, s, h, mat, e, comb=False, k=None):
    """Cate piese stau in gura activa si cu ce forta. e = patrunderea poansonului [mm]. La stanta combinata piesa
    ramane sus in matrita (o scoate aruncatorul), numai deseurile gaurilor trec prin poansonul-matrita."""
    k = k or k_imp(mat, s)
    n = max(1, math.ceil((h - e) / s - 1e-9))
    rows = {}
    for o in ops:
        if comb and o["kind"] == "dec":
            continue
        A = o["die_poly"].area
        rows[o["id"]] = dict(n=n, F1=k * o["F"], F=n * k * o["F"], asp=(k * o["F"]) / (P_ASP * A) if A else 99.0)
    return dict(k=k, n=n, h=h, e=e, ops=rows, F=sum(r["F"] for r in rows.values()))


# ============================================================ reteaua si elementele
def masa_xy(v):
    """Deschiderea mesei presei: None, un numar (patrata / rotunda) sau "800x500" -> (LX, LY)."""
    if v in (None, "", "auto"):
        return None
    if isinstance(v, (int, float)):
        return float(v), float(v)
    try:
        q = [float(t.replace(",", ".")) for t in str(v).lower().replace("*", "x").split("x")]
    except ValueError:
        q = []
    if not 1 <= len(q) <= 2 or min(q) < 0:
        raise ValueError("Deschiderea mesei presei se scrie ca 600 sau 800x500 (0 = masa plina).")
    return q[0], q[-1]


class Retea:
    """Retea nx x ny peste dreptunghiul [-X, X] x [-Y, Y]."""

    def __init__(self, X, Y, nmax=44):
        d = 2 * max(X, Y) / nmax
        self.nx, self.ny = max(8, round(2 * X / d)), max(8, round(2 * Y / d))
        self.X, self.Y = X, Y
        self.a, self.b = 2 * X / self.nx, 2 * Y / self.ny
        i, j = np.meshgrid(np.arange(self.nx), np.arange(self.ny), indexing="ij")
        n0 = (i * (self.ny + 1) + j).ravel()
        self.el = np.stack([n0, n0 + self.ny + 1, n0 + self.ny + 2, n0 + 1], 1)      # colturile, trigonometric
        self.nn = (self.nx + 1) * (self.ny + 1)
        gx, gy = np.meshgrid(np.linspace(-X, X, self.nx + 1), np.linspace(-Y, Y, self.ny + 1), indexing="ij")
        self.xy = np.stack([gx.ravel(), gy.ravel()], 1)

    def plin(self, G, k=5):
        """Partea plina (0 - 1) a fiecarui element acoperit de poligonul G."""
        import shapely
        t = (np.arange(k) + 0.5) / k
        x = (-self.X + self.a * (np.arange(self.nx)[:, None] + t)).ravel()
        y = (-self.Y + self.b * (np.arange(self.ny)[:, None] + t)).ravel()
        shapely.prepare(G)
        gx, gy = np.meshgrid(x, y, indexing="ij")
        c = shapely.contains_xy(G, gx.ravel(), gy.ravel()).reshape(self.nx, k, self.ny, k)
        return c.mean(axis=(1, 3)).ravel()

    def ponderi(self, P, f):
        """Punctele P -> nodurile elementului si ponderile lor, numai pe partea plina (f = plinul elementelor)."""
        u = np.clip((P[:, 0] + self.X) / self.a, 0, self.nx - 1e-9)
        v = np.clip((P[:, 1] + self.Y) / self.b, 0, self.ny - 1e-9)
        i, j = u.astype(int), v.astype(int)
        u, v = u - i, v - j
        N = np.stack([(1 - u) * (1 - v), u * (1 - v), u * v, (1 - u) * v], 1) + 0.02
        nf = np.zeros(self.nn)
        np.maximum.at(nf, self.el.ravel(), np.repeat(f, 4))
        nod = self.el[i * self.ny + j]
        N = N * np.where(nf[nod] > 0.2, nf[nod], 1e-9)
        return nod, N / N.sum(1, keepdims=True)

    def matrice(self, Ke, val, gl):
        from scipy.sparse import coo_matrix
        d = (self.el[:, :, None] * gl + np.arange(gl)).reshape(len(self.el), -1)
        m = d.shape[1]
        n = self.nn * gl
        return coo_matrix(((Ke[None] * val[:, None, None]).ravel(), (np.repeat(d, m, 1).ravel(), np.tile(d, (1, m)).ravel())),
                          shape=(n, n)).tocsc()


def _rezolva(K, f):
    from scipy.sparse.linalg import splu
    return splu(K, permc_spec="MMD_AT_PLUS_A", diag_pivot_thresh=0.0, options=dict(SymmetricMode=True)).solve(f)


def _gauss(a, b, n=4):
    g, w = np.polynomial.legendre.leggauss(n)
    return [((1 + u) * a / 2, (1 + v) * b / 2, p * q * a * b / 4) for u, p in zip(g, w) for v, q in zip(g, w)]


def _ke_placa(a, b):
    """Rigiditatea elementului de placa (w, dw/dx, dw/dy in colturi) pentru D = 1."""
    ex = [(0, 0), (1, 0), (0, 1), (2, 0), (1, 1), (0, 2), (3, 0), (2, 1), (1, 2), (0, 3), (3, 1), (1, 3)]

    def der(x, y, dx, dy):
        out = []
        for p, q in ex:
            c = math.perm(p, dx) * math.perm(q, dy) if p >= dx and q >= dy else 0
            out.append(c * x ** max(p - dx, 0) * y ** max(q - dy, 0))
        return out
    C = np.array([r for x, y in ((0, 0), (a, 0), (a, b), (0, b)) for r in (der(x, y, 0, 0), der(x, y, 1, 0), der(x, y, 0, 1))])
    Ci = np.linalg.inv(C)
    D = np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    K = np.zeros((12, 12))
    for x, y, w in _gauss(a, b):
        Q = np.array([der(x, y, 2, 0), der(x, y, 0, 2), [2 * t for t in der(x, y, 1, 1)]]) @ Ci
        K += w * Q.T @ D @ Q
    return K


def _ke_plan(a, b):
    """Rigiditatea elementului plan (ux, uy in colturi) pentru E x grosime = 1."""
    D = np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]]) / (1 - NU ** 2)
    K = np.zeros((8, 8))
    for x, y, w in _gauss(a, b, 2):
        dx = np.array([-(b - y), b - y, y, -y]) / (a * b)
        dy = np.array([-(a - x), -x, x, a - x]) / (a * b)
        B = np.zeros((3, 8))
        B[0, ::2], B[1, 1::2], B[2, ::2], B[2, 1::2] = dx, dy, dy, dx
        K += w * B.T @ D @ B
    return K


# ============================================================ incarcarile
def _taiere(op, segs, poly, pas):
    """Punctele de pe conturul taiat: pozitia, normala (dinspre deseu spre placa), lungimea."""
    import shapely
    import stanta_calc as sc
    q = np.asarray(sc.segs_pts(segs, 3.0), float)
    A, B = q[:-1], q[1:]
    L = np.hypot(*(B - A).T)
    k = L > 1e-9
    A, B, L = A[k], B[k], L[k]
    m = np.maximum(1, np.ceil(L / pas).astype(int))
    P = np.concatenate([a + (b - a) * ((np.arange(n) + 0.5) / n)[:, None] for a, b, n in zip(A, B, m)])
    t = np.repeat((B - A) / L[:, None], m, 0)
    dl = np.repeat(L / m, m)
    n = np.stack([t[:, 1], -t[:, 0]], 1)
    c = P + n * 0.3
    n[shapely.contains_xy(poly, c[:, 0], c[:, 1])] *= -1
    return P, n, dl


class Model:
    """Geometria pachetului pentru o constructie data; `calc(Hbi)` = deplasarile pentru grosimea Hbi a placii de baza."""

    def __init__(self, res, con):
        import stanta_calc as sc
        from shapely import affinity
        from shapely.geometry import box
        self.res, self.con = res, con
        self.comb = comb = bool(res.get("comb"))
        U = sc._union
        p, (cx, cy) = res["p"], res["cp"]
        X, Y = res["PLx"] / 2, res["PLy"] / 2
        self.R = R = Retea(con["BX"], con["BY"])
        gol = U([sc.segs_poly(q) for q in con["slug"]])
        self.gol = gol.bounds if not gol.is_empty else (0, 0, 0, 0)
        shoe = box(-R.X, -R.Y, R.X, R.Y)
        self.fb = R.plin(shoe.difference(gol))
        act = [pl for pl in con["plates"] if sc.bkey(pl) == ("pm" if comb else "pt")]
        cut = U([sc.segs_poly(sg) for pl in act for sg, lay, _t in pl["items"] if lay == "DESCHIDERI"])
        body = U([sc.segs_poly(sg) for pl in act for sg in pl["outlines"]]).difference(cut)
        self.fd = R.plin(body)
        self.Ha = act[0]["H"]                                        # inaltimea piesei active de jos
        for pl in act:                                              # imbinarile dintre segmente nu transmit nimic
            if pl.get("seg") and pl["seg"][0] < pl["seg"][1]:
                i = min(R.nx - 1, int((pl["seg"][3] + R.X) / R.a))
                self.fd.reshape(R.nx, R.ny)[i, :] = 0.0
        self.ops = []
        for o in res["ops"]:
            dx = (o["step"] - 1) * p - cx
            P, n, dl = _taiere(o, sc.segs_xform(o["cut"], 0, dx, -cy), affinity.translate(o["die_poly"], dx, -cy),
                               max(R.a, R.b) / 2)
            self.ops.append(dict(o=o, P=P, n=n, q=o["F"] * dl / dl.sum(), T=K_LAT * o["F"] * float(np.hypot(*(n * dl[:, None]).sum(0))) / dl.sum()))
        m = masa_xy(res["prm"].get("masa"))
        x0, y0, x1, y1 = self.gol
        self.masa_auto = m is None
        self.masa = (x0 - MARJA_MASA, y0 - MARJA_MASA, x1 + MARJA_MASA, y1 + MARJA_MASA) if m is None else \
            (-m[0] / 2, -m[1] / 2, m[0] / 2, m[1] / 2)
        self.k_p, self.k_w = _ke_plan(R.a, R.b), _ke_placa(R.a, R.b)
        self.poansoane()

    # ---- incovoierea pachetului
    def _sageata(self, Hbi):
        from scipy.sparse import diags
        R, D = self.R, E / (12 * (1 - NU ** 2))
        K = R.matrice(self.k_w, D * np.maximum(self.fb * Hbi ** 3 + self.fd * self.Ha ** 3, 1e-6 * Hbi ** 3), 3)
        f = np.zeros(R.nn * 3)
        fpl = np.maximum(self.fb, self.fd)
        for q in self.ops:
            nod, N = R.ponderi(q["P"] + (0 if self.comb and q["o"]["kind"] == "dec" else 1) * q["n"] * max(R.a, R.b) * 0.3, fpl)
            np.add.at(f, nod * 3, -q["q"][:, None] * N)
        x, y = R.xy.T
        x0, y0, x1, y1 = self.masa
        fn = np.zeros(R.nn)
        np.add.at(fn, R.el.ravel(), np.repeat(self.fb, 4) / 4)
        sup = ~((x > x0 + 1e-6) & (x < x1 - 1e-6) & (y > y0 + 1e-6) & (y < y1 - 1e-6)) & (fn > 0.05)
        if sup.sum() < 3:
            return None
        k = np.where(sup, K_MASA * R.a * R.b * fn, 0.0)
        on = sup.copy()
        for _ in range(12):                                         # masa apasa, nu trage
            d = np.zeros(R.nn * 3)
            d[::3] = np.where(on, k, 0.0) + 1e-3
            u = _rezolva(K + diags(d).tocsc(), f)
            new = sup & (u[::3] < 1e-9)
            if new.sum() < 3 or (new == on).all():
                break
            on = new
        return u

    # ---- deschiderea gurii active sub apasarea laterala
    def _deschidere(self, R, grosime, loads):
        """grosime = E-echivalent pe element [mm]; loads = [(P, n, q)] -> deplasarile nodurilor."""
        from scipy.sparse import identity
        g = np.maximum(grosime, 1e-6 * grosime.max())
        K = R.matrice(self.k_p if R is self.R else _ke_plan(R.a, R.b), E * g, 2)
        f = np.zeros((R.nn, 2))
        fpl = np.minimum(1.0, grosime / grosime.max() * 2)
        for P, n, q in loads:
            nod, N = R.ponderi(P + n * max(R.a, R.b) * 0.3, fpl)
            np.add.at(f, nod, (K_LAT * q)[:, None, None] * N[:, :, None] * n[:, None, :])
        mn = np.zeros(R.nn)                                         # rezultanta (taieturi deschise) o iau coloanele
        np.add.at(mn, R.el.ravel(), np.repeat(g, 4))
        f -= mn[:, None] / mn.sum() * f.sum(0)
        c = (R.xy * mn[:, None]).sum(0) / mn.sum()
        r = R.xy - c
        M = (r[:, 0] * f[:, 1] - r[:, 1] * f[:, 0]).sum()
        J = (mn * (r ** 2).sum(1)).sum()
        f -= M / J * mn[:, None] * np.stack([-r[:, 1], r[:, 0]], 1)
        u = _rezolva((K + 1e-7 * E * grosime.max() * identity(R.nn * 2)).tocsc(), f.ravel())
        return u.reshape(-1, 2)

    def calc(self, Hbi):
        """-> dict(sag, ops {id: (total, incovoiere, deschidere, poanson)}, max, crit)."""
        import stanta_calc as sc
        R, con, res = self.R, self.con, self.res
        u = self._sageata(Hbi)
        if u is None:
            return None
        w, rot = u[::3], np.stack([u[1::3], u[2::3]], 1)
        fpl = np.maximum(self.fb, self.fd)
        jos = [q for q in self.ops if not (self.comb and q["o"]["kind"] == "dec")]
        up = self._deschidere(R, self.fb * Hbi + self.fd * self.Ha, [(q["P"], q["n"], q["q"]) for q in jos])
        out, sag = {}, 0.0
        for q in self.ops:
            o, dec = q["o"], self.comb and q["o"]["kind"] == "dec"
            nod, N = R.ponderi(q["P"] + q["n"] * max(R.a, R.b) * 0.3 * (-1 if dec else 1), fpl)
            inc = -(rot[nod] * N[:, :, None]).sum(1) * self.Ha / 2
            sag = max(sag, float(-(w[nod] * N).sum(1).min()))
            if dec:                                                 # matrita e sus, langa portpoanson
                r2 = Retea(res["PLx"] / 2, res["PLy"] / 2)
                pl = next(p_ for p_ in con["plates"] if p_["key"] == "m")
                f2 = r2.plin(sc.segs_poly(pl["outlines"][0]).difference(sc.segs_poly(pl["items"][0][0])))
                if not hasattr(self, "_um"):
                    self._um = self._deschidere(r2, f2 * res["Hd"] + con["Hp"], [(q["P"], q["n"], q["q"])])
                nod, N = r2.ponderi(q["P"] + q["n"] * max(r2.a, r2.b) * 0.3, f2)
                des = (self._um[nod] * N[:, :, None]).sum(1)
            else:
                des = (up[nod] * N[:, :, None]).sum(1)
            dp = self.pu.get(o["id"], {}).get("dp", 0.0)
            tot = np.hypot(*(inc + des).T) + dp
            i = int(tot.argmax())
            out[o["id"]] = (float(tot[i]), float(np.hypot(*inc[i])), float(np.hypot(*des[i])), dp)
        crit = max(out, key=lambda k: out[k][0])
        return dict(Hbi=Hbi, sag=sag, ops=out, crit=crit, max=out[crit][0])

    # ---- poansoanele: flambaj si incovoiere laterala
    def poansoane(self):
        con, s = self.con, self.res["prm"]["s"]
        T = {q["o"]["id"]: q["T"] for q in self.ops}
        L = con["Lp"] - con["Hp"]
        a = s + 2.0 if self.comb else con["Hr"] + 1.0                 # iesirea din ghidare, la capatul cursei
        self.pu = {}
        for pu in con["punches"]:
            o = pu["op"]
            I, A = inertie_min(pu["poly"])
            Fcr = math.pi ** 2 * E * I / (0.7 * L) ** 2               # sus incastrat, jos ghidat
            t = T[o["id"]]
            dp = t * a ** 3 / (3 * E * I) + 1.2 * t * a / (E / (2 * (1 + NU)) * A)
            self.pu[o["id"]] = dict(I=I, A=A, L=L, Fcr=Fcr, c=Fcr / o["F"], T=t, dp=dp)


def inertie_min(P):
    """Momentul de inertie minim (axa principala) si aria unei sectiuni shapely."""
    A = Sx = Sy = Ixx = Iyy = Ixy = 0.0
    for r, sg in [(P.exterior, 1)] + [(q, -1) for q in P.interiors]:
        c = np.asarray(r.coords)
        x, y, x1, y1 = c[:-1, 0], c[:-1, 1], c[1:, 0], c[1:, 1]
        k = x * y1 - x1 * y
        sg *= 1 if k.sum() > 0 else -1
        A += sg * k.sum() / 2
        Sx += sg * ((x + x1) * k).sum() / 6
        Sy += sg * ((y + y1) * k).sum() / 6
        Iyy += sg * ((x * x + x * x1 + x1 * x1) * k).sum() / 12
        Ixx += sg * ((y * y + y * y1 + y1 * y1) * k).sum() / 12
        Ixy += sg * ((x * y1 + 2 * x * y + 2 * x1 * y1 + x1 * y) * k).sum() / 24
    cx, cy = Sx / A, Sy / A
    Ixx, Iyy, Ixy = Ixx - A * cy * cy, Iyy - A * cx * cx, Ixy - A * cx * cy
    return (Ixx + Iyy) / 2 - math.hypot((Ixx - Iyy) / 2, Ixy), A


def verifica(res, con, Hbi=None):
    """Alege grosimea placii de baza inferioare (Hbi dat = numai verifica) -> dict cu rezultatele + avertismentele."""
    from stanta_calc import fnum
    m = Model(res, con)
    adm = ADM * res["j"]
    start = Hbi or con["Hb"]
    r = best = m.calc(start)
    warn = []
    if r is None:
        warn.append("Deschiderea mesei presei este mai mare decat placa de baza: puneti o placa intermediara pe masa "
                    "sau scrieti deschiderea reala.")
        return dict(ok=False, Hbi=start, adm=adm, warn=warn, pu=m.pu, masa=m.masa, masa_auto=m.masa_auto, r=None)
    if not Hbi:
        for H in [h for h in BAZE if h > start]:
            if best["max"] <= adm:
                break
            r = m.calc(H)
            if r["max"] < 0.97 * best["max"]:
                best = r
    ok = best["max"] <= adm
    if not ok:
        t, inc, des, dp = best["ops"][best["crit"]]
        name = next(o["name"] for o in res["ops"] if o["id"] == best["crit"])
        cauza, sol = max((inc, ("se incovoaie pachetul de jos", "micsorati deschiderea mesei presei (placa intermediara) sau "
                                "ingrosati placa de baza")),
                         (des, ("se deschide gura activa", "mariti placa activa sau strangeti-o intr-o rama")),
                         (dp, ("se incovoaie poansonul", "faceti poansonul cu calcai de sprijin")))[1]
        warn.append(f"{name}: sub sarcina muchia taietoare se muta {fnum(t, 3)} mm din jocul de {fnum(res['j'], 3)} mm pe "
                    f"parte (admis {fnum(adm, 3)}): {cauza}. Solutie: {sol}.")
    slab = sorted((v["c"], k) for k, v in m.pu.items() if v["c"] < C_FLAMB)
    if slab:
        nm = {o["id"]: o["name"] for o in res["ops"]}
        warn.append("Flambaj: " + ", ".join(f"{nm[k]} (siguranta {fnum(c, 1)})" for c, k in slab[:3]) +
                    (f" si inca {len(slab) - 3}" if len(slab) > 3 else "") + f", minim {fnum(C_FLAMB, 1)}: faceti poansonul "
                    "in trepte (corp mai gros deasupra partii care taie).")
    return dict(ok=ok, Hbi=best["Hbi"], adm=adm, warn=warn, pu=m.pu, masa=m.masa, masa_auto=m.masa_auto, r=best)
