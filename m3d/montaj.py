"""Regulile de montaj si rezolvarea lor: miscarea rigida care aduce piesa in locul cerut.

O regula: {"fel", "a": elementul de pe piesa, "b": elementul de pe locul de montaj, "sens": +1 | -1, "dist": mm, "mod"}
  centre    : centrul unui cerc in centrul altui cerc, cu axele pe aceeasi dreapta (dist = departarea pe axa)
  axe       : axele a doua suprafete cilindrice / cercuri pe aceeasi dreapta
  muchii    : doua muchii drepte suprapuse (mod "coincid") sau numai paralele (mod "paralele")
  suprafete : doua suprafete plane lipite (sens -1) sau in acelasi plan (sens +1); dist = departarea dintre ele
  puncte    : un varf (sau centrul unui cerc) intr-un varf (sau centru)
`sens` spune daca directiile celor doua elemente coincid (+1) sau sunt opuse (-1).
Un element este rezolvat de document in {"tip", "p": punct, "d": directie sau None}.
"""
import itertools
import math

import numpy as np

TOL_MM = 0.01               # desenele au rotunjiri: atat pot sa difere doua reguli fara sa se contrazica [mm]
TOL_DIR = 2e-4              # si directiile lor [radiani]

FELURI = {"centre": "Centre de cerc", "axe": "Axe", "muchii": "Muchii", "suprafete": "Suprafete", "puncte": "Puncte"}
# ce elemente se aleg pentru fiecare fel de regula
ELEMENTE = {"centre": {"cerc"}, "axe": {"axa", "cerc"}, "muchii": {"muchie"}, "suprafete": {"fata"},
            "puncte": {"punct", "cerc"}}
PERECHI = {("cerc", "cerc"): "centre", ("axa", "axa"): "axe", ("axa", "cerc"): "axe", ("muchie", "muchie"): "muchii",
           ("fata", "fata"): "suprafete", ("punct", "punct"): "puncte", ("cerc", "punct"): "puncte"}
NUME_EL = {"cerc": "cerc", "axa": "suprafata cilindrica", "muchie": "muchie", "fata": "suprafata", "punct": "varf"}


def fel_regula(a, b):
    """Felul regulii pentru doua feluri de elemente, sau None daca nu se pot imbina."""
    return PERECHI.get(tuple(sorted((a, b))))


def variante(fel):
    """Variantele de incercat la o regula noua, pe grupe, in ordinea preferintei."""
    if fel == "muchii":
        return [[{"mod": m, "sens": s} for s in (1, -1)] for m in ("coincid", "paralele")]
    if fel == "suprafete":
        return [[{"sens": -1}], [{"sens": 1}]]
    if fel == "puncte":
        return [[{"sens": 1}]]
    return [[{"sens": 1}, {"sens": -1}]]


# ------------------------------------------------------------ ecuatiile
def _sk(v):
    return np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])


def _exp(w):
    t = float(np.linalg.norm(w))
    if t < 1e-14:
        return np.eye(3) + _sk(w)
    k = _sk(w / t)
    return np.eye(3) + math.sin(t) * k + (1 - math.cos(t)) * k @ k


def _ecuatii(reguli, R, t, c, L):
    """Abaterile si derivatele lor fata de (rotatie, deplasare / L). Lungimile sunt impartite la L."""
    r, J = [], []

    def poz(A, p1, p2):                         # A (p1 mutat - p2) = 0
        q = R @ (p1 - c)
        r.append(A @ (q + c + t - p2) / L)
        J.append(np.hstack([-A @ _sk(q) / L, A]))

    def dire(d1, d2, s):                        # directiile coincid
        q = R @ d1
        r.append(q - s * d2)
        J.append(np.hstack([-_sk(q), np.zeros((3, 3))]))
    for g in reguli:
        a, b, fel, s, h = g["ga"], g["gb"], g["fel"], g["sens"], g.get("dist") or 0.0
        if fel == "puncte":
            poz(np.eye(3), a["p"], b["p"])
            continue
        dire(a["d"], b["d"], s)
        if fel == "centre":
            poz(np.eye(3), a["p"], b["p"] + b["d"] * h)
        elif fel == "suprafete":
            poz(b["d"][None, :], a["p"], b["p"] + b["d"] * h)
        elif fel == "axe" or g.get("mod") != "paralele":
            poz(np.eye(3) - np.outer(b["d"], b["d"]), a["p"], b["p"])
    return r, J


def _abateri(reguli, R, t, c, L):
    """-> (cea mai mare abatere de pozitie [mm], de directie)."""
    r, J = _ecuatii(reguli, R, t, c, L)
    mm = max((float(np.linalg.norm(x)) * L for x, j in zip(r, J) if np.any(j[:, 3:])), default=0.0)
    di = max((float(np.linalg.norm(x)) for x, j in zip(r, J) if not np.any(j[:, 3:])), default=0.0)
    return mm, di


def _porniri():
    """Cele 24 de rotatii ale cubului, de la cea mai mica: ocolesc pozitiile exact opuse, unde nu exista gradient."""
    out = []
    for p in itertools.permutations(range(3)):
        for s in itertools.product((1, -1), repeat=3):
            M = np.zeros((3, 3))
            M[range(3), p] = s
            if np.linalg.det(M) > 0:
                out.append(M)
    return sorted(out, key=lambda M: -np.trace(M))


PORNIRI = _porniri()


def unghi(R):
    return math.acos(max(-1.0, min(1.0, (float(np.trace(R)) - 1) / 2)))


def rezolva(reguli, c, L):
    """Miscarea piesei care indeplineste regulile, cat mai aproape de pozitia initiala.
    c = mijlocul piesei, L = marimea ei. -> (matricea 4 x 4 sau None daca se contrazic, miscarile ramase libere)."""
    best = None
    for R0 in PORNIRI:
        R, t = R0, np.zeros(3)
        # intai numai directiile, apoi numai deplasarea: piesa nu se rasuceste fara rost in jurul axelor libere
        for _k in range(40):
            r, J = _ecuatii(reguli, R, t, c, L)
            k = [i for i, j in enumerate(J) if not np.any(j[:, 3:])]
            if not k:
                break
            w = np.linalg.lstsq(np.vstack([J[i][:, :3] for i in k]), -np.concatenate([r[i] for i in k]), rcond=1e-9)[0]
            w = w / max(float(np.linalg.norm(w)), 1.0)
            R = _exp(w) @ R
            if np.linalg.norm(w) < 1e-13:
                break
        r, J = _ecuatii(reguli, R, t, c, L)
        t = np.linalg.lstsq(np.vstack(J)[:, 3:], -np.concatenate(r), rcond=1e-9)[0] * L
        for _k in range(40):
            r, J = _ecuatii(reguli, R, t, c, L)
            d = np.linalg.lstsq(np.vstack(J), -np.concatenate(r), rcond=1e-9)[0]
            w = d[:3]
            n = float(np.linalg.norm(w))
            if n > 1.0:
                d = d / n
                w = d[:3]
            R, t = _exp(w) @ R, t + d[3:] * L
            if np.linalg.norm(d) < 1e-13:
                break
        mm, di = _abateri(reguli, R, t, c, L)
        if mm > TOL_MM or di > TOL_DIR:
            continue
        u = unghi(R)
        if best is None or u < best[0] - 1e-6:
            best = (u, R, t)
        if u < math.radians(100):
            break
    if best is None:
        return None, 0
    _u, R, t = best
    U, _s, Vt = np.linalg.svd(R)
    R = U @ Vt
    sv = np.linalg.svd(np.vstack(_ecuatii(reguli, R, t, c, L)[1]), compute_uv=False)
    M = np.eye(4)
    M[:3, :3] = R
    M[:3, 3] = c + t - R @ c
    M[np.abs(M) < 1e-13] = 0.0
    return M, 6 - int(np.sum(sv > 1e-6 * sv[0]))
