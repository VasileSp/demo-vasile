"""Potrivirile dintre piesele unui ansamblu si calculul lor (fara Qt).

O potrivire leaga doua elemente, `a` si `b`, de pe piese diferite: {"fel", "a", "b", "sens": +1 | -1, "val": mm sau grade}.
Un element: {"tip", "p": punct, "d": directie sau None, "r": raza sau None}; tip = "fata" (suprafata plana), "axa" (suprafata
cilindrica), "cerc" (muchie circulara), "muchie" (dreapta), "punct".

Fiecare piesa care nu este fixata are 6 necunoscute (rotirea si deplasarea ei). Potrivirile se scriu ca ecuatii, rezolvate
impreuna prin Gauss-Newton. Piesele se rotesc numai cat cer potrivirile; restul se face prin deplasare dreapta (ROTIRE).
Lungimile sunt impartite la L."""
import math

import numpy as np

from .montaj import PORNIRI, _exp, _sk

TOL_MM, TOL_DIR = 0.01, 2e-4                      # ca la montaj.py: desenele au rotunjiri
ROTIRE = 1e-3                                     # cat de "ieftina" este rotirea fata de deplasare; 1 = s-ar roti fara rost

FELURI = {"coincident": "Coincident", "concentric": "Concentric", "insertie": "Insertie", "paralel": "Paralel",
          "perpendicular": "Perpendicular", "tangent": "Tangent", "distanta": "Distanta", "unghi": "Unghi", "blocat": "Blocat"}
AJUTOR = {"coincident": "Suprafetele, muchiile sau punctele vin una peste alta",
          "concentric": "Axele a doua cercuri sau suprafete cilindrice vin pe aceeasi dreapta",
          "insertie": "Bolt in gaura: axele pe aceeasi dreapta si cercurile in acelasi plan",
          "paralel": "Directiile raman paralele", "perpendicular": "Directiile raman la 90 de grade",
          "tangent": "Suprafata cilindrica atinge o suprafata plana sau alta cilindrica",
          "distanta": "La o distanta data", "unghi": "La un unghi dat",
          "blocat": "Cele doua piese raman una fata de alta cum sunt acum"}
NUME_EL = {"cerc": "cerc", "axa": "suprafata cilindrica", "muchie": "muchie", "fata": "suprafata", "punct": "varf"}
LINII = {"axa", "muchie"}


def se_poate(a, b):
    """Felurile de potriviri intre doua feluri de elemente, prima fiind cea obisnuita."""
    k = {a, b}
    if k == {"fata"}:
        f = ["coincident", "distanta", "paralel", "perpendicular", "unghi"]
    elif k == {"fata", "axa"}:
        f = ["tangent", "coincident", "distanta", "paralel", "perpendicular", "unghi"]
    elif "fata" in k and "punct" not in k:       # cu o muchie sau cu un cerc
        f = ["coincident", "distanta", "paralel", "perpendicular", "unghi"]
    elif "punct" in k:
        f = ["coincident", "distanta"]
    elif k == {"cerc"}:
        f = ["insertie", "concentric", "distanta", "paralel", "perpendicular", "unghi"]
    elif k == {"axa"}:
        f = ["concentric", "tangent", "distanta", "paralel", "perpendicular", "unghi"]
    elif k == {"axa", "cerc"}:
        f = ["concentric", "distanta", "paralel", "perpendicular", "unghi"]
    else:                                        # muchie cu muchie, axa sau cerc
        f = ["coincident", "distanta", "paralel", "perpendicular", "unghi"]
    return f + ["blocat"]


def cu_valoare(fel):
    """Ce se scrie la felul acesta: "mm", "grade" sau None. La insertie, departarea dintre cercuri."""
    return {"distanta": "mm", "insertie": "mm", "unghi": "grade"}.get(fel)


def cu_sens(p, a, b):
    """Potrivirea se poate intoarce (celalalt sens al uneia dintre directii, cealalta parte a suprafetei)?"""
    fel, k = p["fel"], {a["tip"], b["tip"]}
    if fel in ("insertie", "concentric", "unghi") or fel == "tangent":
        return True
    if fel == "coincident":
        return k in ({"fata"}, {"muchie"}, {"fata", "cerc"}, {"muchie", "axa"}, {"muchie", "cerc"})
    if fel == "distanta":
        return "fata" in k or "punct" not in k
    return fel == "paralel" and (len(k) == 1 or k == {"axa", "cerc"} or k == {"fata", "cerc"})


# ------------------------------------------------------------ ecuatiile
# Fiecare primitiva da (abaterea, derivata dupa pa, da, pb, db); `lung` = abaterea este o lungime.
I3 = np.eye(3)
Z = np.zeros((3, 3))
z = np.zeros((1, 3))


def _dir(a, b, s):
    return a["d"] - s * b["d"], Z, I3, Z, -s * I3, False


def _cos(a, b, c):
    """Produsul directiilor = c."""
    return np.array([a["d"] @ b["d"] - c]), z, b["d"][None], z, a["d"][None], False


def _pct(a, b, h=0.0):
    return a["p"] - b["p"] - b["d"] * h if h else a["p"] - b["p"], I3, Z, -I3, -h * I3, True


def _plan(a, b, h, n):
    """Distanta dintre puncte, dupa normala suprafetei n (a sau b), = h."""
    d, v = n["d"], a["p"] - b["p"]
    return np.array([v @ d - h]), d[None], v[None] if n is a else z, -d[None], v[None] if n is b else z, True


def _lin(a, b, d):
    """Punctul celuilalt este pe dreapta lui d (a sau b)."""
    v, k = a["p"] - b["p"], _sk(d["d"])
    return np.cross(v, d["d"]), -k, _sk(v) if d is a else Z, k, _sk(v) if d is b else Z, True


def _de_dreapta(a, b, h, d):
    """Distanta de la punctul celuilalt la dreapta lui d = h."""
    v = a["p"] - b["p"]
    t = float(v @ d["d"])
    w = v - t * d["d"]
    m = float(np.linalg.norm(w))
    if m < 1e-9:                                 # chiar pe dreapta: orice directie este buna
        w = np.cross(d["d"], (1.0, 0, 0) if abs(d["d"][0]) < 0.9 else (0, 1.0, 0))
    u = w / np.linalg.norm(w)
    return np.array([m - h]), u[None], -t * u[None] if d is a else z, -u[None], -t * u[None] if d is b else z, True


def _de_punct(a, b, h):
    v = a["p"] - b["p"]
    m = float(np.linalg.norm(v))
    u = v / m if m > 1e-9 else np.array([1.0, 0, 0])
    return np.array([m - h]), u[None], z, -u[None], z, True


def _ecuatii(p, a, b):
    """Primitivele potrivirii p intre elementele a si b (in pozitia lor de acum)."""
    fel, s, v, ta, tb = p["fel"], p.get("sens", 1), p.get("val") or 0.0, a["tip"], b["tip"]
    plan = b if tb == "fata" else a if ta == "fata" else None
    alt = a if plan is b else b
    if fel == "blocat":
        return [_dir(dict(d=a["x"][k]), dict(d=b["x"][k]), 1) for k in (0, 1)] + [_pct(a, b)]
    if fel == "insertie":
        return [_dir(a, b, s), _pct(a, b, v)]
    if fel == "concentric":
        return [_dir(a, b, s), _lin(a, b, b)]
    if fel == "unghi":
        c = math.radians(v)
        linie = plan is not None and alt["tip"] in LINII         # unghiul dintre o dreapta si o suprafata
        return [_cos(a, b, math.sin(c) * s if linie else math.cos(c) * s)]
    if fel in ("paralel", "perpendicular"):
        la90 = (plan is not None and alt["tip"] in LINII) != (fel == "perpendicular")
        return [_cos(a, b, 0.0)] if la90 else [_dir(a, b, s)]
    if fel == "tangent":
        if plan:
            return [_cos(a, b, 0.0), _plan(a, b, alt["r"] * s * (1 if plan is b else -1), plan)]
        return [_dir(a, b, 1 if a["d"] @ b["d"] >= 0 else -1),
                _de_dreapta(a, b, a["r"] + b["r"] if s > 0 else abs(a["r"] - b["r"]), b)]
    # coincident si la distanta
    if plan:
        h = v * (1 if fel == "distanta" else 0)
        if alt["tip"] == "punct":
            return [_plan(a, b, h * s * (1 if plan is b else -1), plan)]
        if alt["tip"] in LINII:
            return [_cos(a, b, 0.0), _plan(a, b, h * s * (1 if plan is b else -1), plan)]
        return [_dir(a, b, s), _plan(a, b, h * (1 if plan is b else -1), plan)]
    if "punct" in (ta, tb):
        d = next((x for x in (a, b) if x["tip"] in LINII), None)
        if d is None:
            return [_de_punct(a, b, v)] if fel == "distanta" else [_pct(a, b)]
        return [_de_dreapta(a, b, v, d)] if fel == "distanta" else [_lin(a, b, d)]
    return [_dir(a, b, s), _de_dreapta(a, b, v, b) if fel == "distanta" else _lin(a, b, b)]


# ------------------------------------------------------------ rezolvarea
class Sistem:
    """leg = [(potrivirea, piesa a, elementul a, piesa b, elementul b)], elementele in coordonatele pieselor lor;
    grup = {piesa: necunoscuta de care tine}; piesele care lipsesc din el stau pe loc. Piesele cu aceeasi necunoscuta se
    misca impreuna, ca una singura. T = pozitiile de pornire, c = mijlocul fiecarei piese (in coordonatele ei)."""

    def __init__(self, leg, grup, T, c, L):
        self.leg, self.grup, self.L = leg, grup, L
        self.n = max(grup.values(), default=-1) + 1
        self.T = {k: np.array(M) for k, M in T.items()}
        self.c = np.zeros((self.n, 3))
        for g in range(self.n):                  # centrul de rotire al necunoscutei
            self.c[g] = np.mean([self._la(c[k], T[k]) for k, x in grup.items() if x == g], axis=0)

    @staticmethod
    def _la(p, T):
        return T[:3, :3] @ p + T[:3, 3]

    def _element(self, e, k):
        T = self.T[k]
        R = T[:3, :3]
        x = {"tip": e["tip"], "p": self._la(e["p"], T), "d": None if e.get("d") is None else R @ e["d"], "r": e.get("r")}
        if "x" in e:
            x["x"] = [R @ v for v in e["x"]]
        return x

    def ecuatii(self):
        """-> (abaterile, derivatele, care sunt lungimi)."""
        r, J, lung = [], [], []
        for p, ka, ea, kb, eb in self.leg:
            a, b = self._element(ea, ka), self._element(eb, kb)
            pr = _ecuatii(p, a, b)
            for i, (x, pa, da, pb, db, mm) in enumerate(pr):
                j = np.zeros((len(x), 6 * self.n))
                va, vb = (a["x"][i], b["x"][i]) if p["fel"] == "blocat" and i < 2 else (a["d"], b["d"])
                for k, e, dp, dd, v in ((ka, a, pa, da, va), (kb, b, pb, db, vb)):
                    g = self.grup.get(k)
                    if g is None:
                        continue
                    j[:, 6 * g:6 * g + 3] -= dp @ _sk(e["p"] - self.c[g])
                    j[:, 6 * g + 3:6 * g + 6] += dp * self.L
                    if v is not None:
                        j[:, 6 * g:6 * g + 3] -= dd @ _sk(v)
                f = 1 / self.L if mm else 1.0
                r.append(x * f)
                J.append(j * f)
                lung.append(np.full(len(x), mm))
        if not r:
            return np.zeros(0), np.zeros((0, 6 * self.n)), np.zeros(0, bool)
        return np.concatenate(r), np.vstack(J), np.concatenate(lung)

    def misca(self, x):
        """Muta piesele cu pasul x (rotire, deplasare / L pentru fiecare necunoscuta)."""
        M = []
        for g in range(self.n):
            w, t = x[6 * g:6 * g + 3], x[6 * g + 3:6 * g + 6] * self.L
            R, A = _exp(w), np.eye(4)
            A[:3, :3], A[:3, 3] = R, self.c[g] + t - R @ self.c[g]
            M.append(A)
            self.c[g] = self.c[g] + t
        for k, g in self.grup.items():
            self.T[k] = M[g] @ self.T[k]

    def buna(self, r=None, lung=None):
        if r is None:
            r, _J, lung = self.ecuatii()
        return bool((np.abs(r[lung]) * self.L <= TOL_MM).all() and (np.abs(r[~lung]) <= TOL_DIR).all())

    def rezolva(self, pasi=60):
        """-> True daca toate potrivirile se indeplinesc."""
        vechi, stagneaza, c0 = np.inf, 0, self.c.copy()
        # doua directii aproape paralele "se intalnesc" la mii de metri: asta nu este o potrivire
        P = np.array([M[:3, 3] for M in self.T.values()])
        departe = 20 * (self.L + float(np.linalg.norm(np.ptp(P, axis=0))))
        for _k in range(pasi):
            r, J, lung = self.ecuatii()
            if not len(r):
                return True
            e = float(np.linalg.norm(r))
            if e < 1e-13:
                break
            stagneaza = stagneaza + 1 if e > vechi * 0.9 else 0
            if stagneaza > 8:
                break
            vechi = e
            w = np.tile([ROTIRE] * 3 + [1.0] * 3, self.n)
            x = w * np.linalg.lstsq(J * w, -r, rcond=1e-9)[0]
            m = max(float(np.linalg.norm(x[6 * g:6 * g + 3])) for g in range(self.n))
            self.misca(x / m if m > 1 else x)
        self._curata()
        return self.buna() and float(np.linalg.norm(self.c - c0, axis=1).max(initial=0)) < departe

    def _curata(self):
        """Rotirile raman exacte dupa multi pasi."""
        for k in self.grup:
            U, _s, Vt = np.linalg.svd(self.T[k][:3, :3])
            self.T[k][:3, :3] = U @ Vt     # o piesa in oglinda ramane in oglinda
            self.T[k][np.abs(self.T[k]) < 1e-13] = 0.0

    def libere(self):
        """{piesa: cate miscari are inca}, socotind ca si celelalte se pot misca odata cu ea."""
        J = self.ecuatii()[1]
        if len(J):
            _u, s, Vt = np.linalg.svd(J)
            N = Vt[int(np.sum(s > 1e-6 * max(s[0], 1e-12))):]
        else:
            N = np.eye(6 * self.n)
        out = {}
        for k, g in self.grup.items():
            s = np.linalg.svd(N[:, 6 * g:6 * g + 6], compute_uv=False) if len(N) else np.zeros(1)
            out[k] = int(np.sum(s > 1e-6))
        return out

    def trage(self, k, q, spre=None, rot=None):
        """Mouse-ul: punctul q al piesei k merge spre `spre` (sau piesa se roteste cu vectorul rot), cat lasa potrivirile."""
        g = self.grup[k]
        J = self.ecuatii()[1]
        A = np.zeros((3, 6 * self.n))
        if rot is None:
            v = spre - q
            A[:, 6 * g:6 * g + 3], A[:, 6 * g + 3:6 * g + 6] = -_sk(q - self.c[g]), I3 * self.L
        else:
            v = np.asarray(rot, float)
            A[:, 6 * g:6 * g + 3] = I3
        if len(J):
            _u, s, Vt = np.linalg.svd(J)
            N = Vt[int(np.sum(s > 1e-6 * max(s[0], 1e-12))):]
        else:
            N = np.eye(6 * self.n)
        if not len(N):
            return False
        # dintre miscarile la fel de bune: cea in care piesele se rotesc si se duc cel mai putin
        w = np.tile([1.0] * 3 + [0.02 if rot is None else 1.0] * 3, self.n)
        B = A @ N.T
        G = (N * w) @ N.T + 1e-12 * np.eye(len(N))
        m = np.trace(B @ np.linalg.solve(G, B.T)) + 1e-30
        x = N.T @ np.linalg.solve(G, B.T @ np.linalg.lstsq(B @ np.linalg.solve(G, B.T) + 1e-9 * m * I3, v, rcond=None)[0])
        t = max(float(np.linalg.norm(x[6 * i:6 * i + 3])) for i in range(self.n))
        vechi = {i: M.copy() for i, M in self.T.items()}, self.c.copy()
        self.misca(x * min(1.0, 0.5 / max(t, 1e-12)))
        if self.rezolva(20):
            return True
        self.T, self.c = vechi
        return False


def cauta(leg, muta, T, c, L, cu=()):
    """Cauta o pozitie buna pentru piesele din `muta` (se misca ca una singura): de unde sunt, intoarse in jurul axelor primei
    piese, apoi din 24 de rotatii de pornire.
    cu = piesele care se misca si ele, fiecare singura. -> pozitiile (dictionar) sau None."""
    best = None
    nr = {k: 0 for k in muta} | {k: i for i, k in enumerate((k for k in cu if k not in muta), 1)}
    X = T[muta[0]][:3, :3]
    for R0 in [PORNIRI[0]] + [_exp(math.pi * X[:, k]) for k in range(3)] + PORNIRI[1:]:
        S = Sistem(leg, nr, T, c, L)
        if R0 is not PORNIRI[0]:
            A = np.eye(4)
            A[:3, :3], A[:3, 3] = R0, S.c[0] - R0 @ S.c[0]
            for k in muta:
                S.T[k] = A @ S.T[k]
        if not S.rezolva():
            continue
        u = sum(abs(3 - float(np.trace(S.T[k][:3, :3] @ T[k][:3, :3].T))) for k in nr)
        if best is None or u < best[0] - 1e-6:
            best = (u, S.T)
        if u < 2.1 * len(nr):                    # cel mult un sfert de tura: nu se cauta mai departe
            break
    return best and best[1]

