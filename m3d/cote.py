"""Geometria cotelor (masurilor): orizontala, verticala, aliniata, unghiulara.

Ce se masoara ("a", "b" in document.py):
  un punct important                       {"op", "el", "la", "pct"} sau {"op": axele, "pct": "axe"}
  capatul unei linii sau muchii            {"cap": 0 | -1, "m": elementul, ca la montaj}
  distanta pana la o linie                 {"pe": elementul}  (numai "b": piciorul perpendicularei din a)
  la unghi, doua linii sau muchii drepte   elementele, ca la montaj
O cota este {"val", "text", "ajut": [liniile ajutatoare], "linie": linia de cota (N x 3), "sageti": [(varful, directia)],
"mij": locul textului, "u": directia liniei la mijloc, "o", "v", "w": planul in care se muta cu mouse-ul}."""
import math

import numpy as np

from .profile import nr
from .solid import EroareSolid

FELURI = {"oriz": "Orizontala", "vert": "Verticala", "alin": "Aliniata", "unghi": "Unghiulara"}


def op_ref(r):
    """Operatia de care tine un capat de cota."""
    return r["op"] if "op" in r else (r.get("m") or r["pe"])["op"]


def _unitar(v):
    return v / np.linalg.norm(v)


def liniara(a, b, fel, pl, h):
    d = b - a
    if fel == "alin":
        if np.linalg.norm(d) < 1e-9:
            raise EroareSolid("Punctele sunt in acelasi loc.")
        u = _unitar(d)
        v = np.cross(pl.n, u)
        v = _unitar(v) if np.linalg.norm(v) > 1e-6 else pl.x
    else:
        u, v = (pl.x, pl.y) if fel == "oriz" else (pl.y, pl.x)
    L = float(d @ u)
    if abs(L) < 1e-9:
        raise EroareSolid(f"Distanta {'orizontala' if fel == 'oriz' else 'verticala'} este 0.")
    A = a + v * h
    B = A + u * L
    s = u if L > 0 else -u
    return dict(val=abs(L), text=nr(abs(L)), ajut=[(p, q) for p, q in ((a, A), (b, B)) if np.linalg.norm(q - p) > 1e-9],
                linie=np.array([A, B]), sageti=[(A, -s), (B, s)], mij=(A + B) / 2, u=s, o=a, v=v, w=u, fel=fel, d=d)


def unghi(l1, l2, s, r):
    d1, d2 = _unitar(l1[-1] - l1[0]), _unitar(l2[-1] - l2[0])
    c = float(d1 @ d2)
    if abs(c) > 1 - 1e-12:
        raise EroareSolid("Liniile sunt paralele: intre ele nu este unghi.")
    w = l2[0] - l1[0]                            # varful: punctul de pe prima linie cel mai apropiat de a doua
    V = l1[0] + d1 * float((w @ d1 - c * (w @ d2)) / (1 - c * c))
    e1, e2 = d1 * s[0], d2 * s[1]
    t = math.acos(min(max(float(e1 @ e2), -1.0), 1.0))
    n = _unitar(e2 - e1 * float(e1 @ e2))
    x = np.linspace(0, t, max(int(math.degrees(t) / 3), 4) + 1)
    arc = V + r * (np.cos(x)[:, None] * e1 + np.sin(x)[:, None] * n)
    ajut = []
    for ln, e, p in ((l1, e1, arc[0]), (l2, e2, arc[-1])):
        k = sorted(float((q - V) @ e) for q in (ln[0], ln[-1]))
        cap = k[1] if r > k[1] else k[0] if r < k[0] else None      # arcul cade in afara liniei: se prelungeste
        if cap is not None:
            ajut.append((V + e * max(cap, 0.0), p))
    m = t / 2
    mij = V + r * (math.cos(m) * e1 + math.sin(m) * n)
    return dict(val=math.degrees(t), text=nr(math.degrees(t)) + "°", ajut=ajut, linie=arc, sageti=[(arc[0], -n), (
        arc[-1], n * math.cos(t) - e1 * math.sin(t))], mij=mij, u=n * math.cos(m) - e1 * math.sin(m), o=V, v=d1, w=d2,
        fel="unghi", d=None)
