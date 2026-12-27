"""Ansamblul: piese .m3d asezate una fata de alta prin potriviri (fara Qt; fereastra este in fereastra_ans.py).

piese     : {cheie: Piesa} - fiecare fisier .m3d o singura data, cu tot continutul lui: ansamblul se deschide si fara fisierele pieselor
instante  : [{"id", "piesa": cheia, "nume", "T": locul (4 x 4), "fixa", "vizibil"}] - aceeasi piesa poate fi pusa de mai multe ori;
            T cu determinantul -1 = piesa in oglinda
potriviri : [{"id", "nume", "fel": din potriviri.FELURI, "a", "b": {"i": instanta, "ref": elementul, ca in Document.element},
              "sens": +1 | -1, "val": mm sau grade, "bloc": la "blocat", locul lui a fata de b}]
Fisierul .m3a este JSON. Piesele nu se modifica aici: se modifica in fereastra principala, apoi `actualizeaza`."""
import json
import os
from contextlib import contextmanager
from functools import cached_property

import numpy as np
import shapely

from . import VERSIUNE, potriviri, solid
from .document import Document
from .potriviri import TOL_MM
from .solid import EroareSolid

FORMAT = 2                                        # 2 = are si piese in oglinda


class Piesa:
    """Un fisier .m3d citit: corpurile vizibile si elementele lor, in coordonatele piesei."""

    def __init__(self, text, cale=None, nume=None):
        self.text, self.cale = text, cale
        self.nume = nume or os.path.splitext(os.path.basename(cale or "Piesa"))[0]
        self.doc = Document.din_date(json.loads(text))
        self.stare = self.doc.stare()
        self.corpuri = [c for c in self.stare["corpuri"] if self.doc.op(c["id"])["vizibil"]]
        if not self.corpuri:
            raise ValueError(f"{self.nume}: piesa nu are niciun corp vizibil.")
        self._el = {}

    @classmethod
    def citeste(cls, cale, stiute=()):
        """Piesa din fisier; daca este deja printre cele stiute, neschimbata, nu se mai calculeaza o data."""
        with open(cale, encoding="utf-8") as fh:
            text = fh.read()
        return next((p for p in stiute if p.cale == cale and p.text == text), None) or cls(text, cale)

    @cached_property
    def cutie(self):
        b = [solid.cutie(c["forma"]) for c in self.corpuri]
        return np.min([x[0] for x in b], axis=0), np.max([x[1] for x in b], axis=0)

    @cached_property
    def mijloc(self):
        return sum(self.cutie) / 2

    @cached_property
    def marime(self):
        return max(float(np.linalg.norm(self.cutie[1] - self.cutie[0])), 1.0)

    def culoare(self, corp):
        return self.doc.op(corp["id"]).get("culoare")

    def element(self, ref):
        k = json.dumps(ref, sort_keys=True)
        if k not in self._el:
            self._el[k] = self.doc.element(ref, self.stare["st"])
        return self._el[k]

    @cached_property
    def _triunghiuri(self):
        return [(P, t, F, solid.fete(c["forma"])) for c in self.corpuri for P, t, _m, F in [solid.plasa(c["forma"], self.marime)]]

    def urma(self, ref):
        """Colturile triunghiurilor suprafetei plane alese (n x 3 x 3), cu toate bucatile ei din acelasi plan."""
        k = "urma" + json.dumps(ref, sort_keys=True)
        if k not in self._el:
            e, out = self.element(ref), [np.zeros((0, 3, 3))]
            for P, t, F, fete in self._triunghiuri:
                bune = [n for n, f in enumerate(fete)
                        if f and f[1] @ e["d"] > 1 - 1e-9 and abs((f[0] - e["p"]) @ e["d"]) < 1e-3]
                out.append(P[t[np.isin(F, bune)]])
            self._el[k] = np.concatenate(out)
        return self._el[k]

    @cached_property
    def elemente(self):
        """Muchiile, cercurile si varfurile tuturor corpurilor."""
        return [e for c in self.corpuri for e in self.doc.elemente(c)]


def mutat(el, T):
    """Elementul, in locul T al piesei lui."""
    R, t = T[:3, :3], T[:3, 3]
    return dict(el, p=R @ el["p"] + t, d=None if el["d"] is None else R @ el["d"],
                linie=None if el["linie"] is None else el["linie"] @ R.T + t)


class Asamblare:
    def __init__(self):
        self.piese, self.instante, self.potriviri = {}, [], []
        self.cale, self.modificat = None, False
        self._undo, self._redo = [], []

    # ---- cautare
    def inst(self, i):
        return next((x for x in self.instante if x["id"] == i), None)

    def potr(self, k):
        return next((x for x in self.potriviri if x["id"] == k), None)

    def piesa(self, i):
        return self.piese[self.inst(i)["piesa"]]

    def element(self, cap):
        """Elementul unei potriviri, in locul lui din ansamblu."""
        x = self.inst(cap["i"])
        return mutat(self.piese[x["piesa"]].element(cap["ref"]), x["T"])

    def cutie(self):
        """Colturile intregului ansamblu, sau None."""
        P = []
        for x in self.instante:
            a, b = self.piese[x["piesa"]].cutie
            P += [x["T"][:3, :3] @ np.array([u, v, w]) + x["T"][:3, 3] for u in (a[0], b[0]) for v in (a[1], b[1]) for w in (a[2], b[2])]
        return (np.min(P, axis=0), np.max(P, axis=0)) if P else None

    # ---- istoric: starile sunt copii ale listelor; matricele nu se modifica pe loc
    def _poza(self):
        return dict(self.piese), [dict(x) for x in self.instante], [dict(p) for p in self.potriviri]

    def _inainte(self):
        self._undo.append(self._poza())
        del self._undo[:-200]
        self._redo.clear()
        self.modificat = True

    def _schimba(self, din, in_):
        if not din:
            return False
        in_.append(self._poza())
        self.piese, self.instante, self.potriviri = din.pop()
        self.modificat = True
        return True

    def anuleaza(self):
        return self._schimba(self._undo, self._redo)

    def reface(self):
        return self._schimba(self._redo, self._undo)

    def _id(self):
        return max((x["id"] for s in (*self._undo, *self._redo, self._poza()) for l in s[1:] for x in l), default=0) + 1

    # ---- piesele
    def adauga(self, piese):
        """Piese noi, puse una langa alta in dreapta celor de acum; un singur pas de anulat. Prima din ansamblu este fixata."""
        self._inainte()
        noi = []
        for p in piese:
            k = next((k for k, q in self.piese.items() if q is p or (q.text == p.text and q.nume == p.nume)), None)
            if k is None:
                k = f"p{max((int(q[1:]) for s in (*self._undo, *self._redo, self._poza()) for q in s[0]), default=0) + 1}"
                self.piese = {**self.piese, k: p}
            noi.append(self._pune(k, not self.instante))
        return noi

    def _pune(self, k, fixa=False):
        T, p, c = np.eye(4), self.piese[k], self.cutie()
        if c is not None:
            T[0, 3] = c[1][0] + 0.1 * max(p.marime, 10.0) - p.cutie[0][0]
        n, are = 1, {x["nume"] for x in self.instante}
        while f"{p.nume}:{n}" in are:
            n += 1
        x = {"id": self._id(), "piesa": k, "nume": f"{p.nume}:{n}", "T": T, "fixa": fixa, "vizibil": True}
        self.instante.append(x)
        return x

    def copiaza(self, i):
        """Inca o data aceeasi piesa, cu aceeasi orientare."""
        self._inainte()
        x = self._pune(self.inst(i)["piesa"])
        x["T"] = x["T"].copy()
        x["T"][:3, :3] = R = self.inst(i)["T"][:3, :3]
        p = self.piese[x["piesa"]]
        x["T"][:3, 3] = x["T"][:3, 3] + p.mijloc - R @ p.mijloc
        return x

    def copii(self, i, d):
        """Locurile copiilor piesei i, vezi copiere_ans.matrice."""
        from .copiere_ans import matrice
        return matrice(self.piesa(i), self.inst(i)["T"], d)

    def copiaza_la(self, i, locuri):
        """Copii ale piesei i in locurile date; un singur pas de anulat."""
        self._inainte()
        x, k, n = self.inst(i), self._id(), 1
        baza, are, noi = self.piese[x["piesa"]].nume, {q["nume"] for q in self.instante}, []
        for T in locuri:
            while f"{baza}:{n}" in are:
                n += 1
            noi.append({"id": k + len(noi), "piesa": x["piesa"], "nume": f"{baza}:{n}", "T": T, "fixa": False, "vizibil": True})
            n += 1
        self.instante += noi
        return noi

    @staticmethod
    def in_oglinda(x):
        return float(np.linalg.det(x["T"][:3, :3])) < 0

    def sterge(self, k):
        """O piesa (cu potrivirile ei) sau o potrivire."""
        self._inainte()
        self.instante = [x for x in self.instante if x["id"] != k]
        self.potriviri = [p for p in self.potriviri if p["id"] != k and k not in (p["a"]["i"], p["b"]["i"])]
        self.piese = {q: p for q, p in self.piese.items() if any(x["piesa"] == q for x in self.instante)}

    def fixeaza(self, i, da):
        self._inainte()
        self.inst(i)["fixa"] = da

    def vizibil(self, i, da):
        """Afisarea nu intra in Anuleaza."""
        self.inst(i)["vizibil"] = da
        self.modificat = True

    def redenumeste(self, k, nume):
        self._inainte()
        (self.inst(k) or self.potr(k))["nume"] = nume

    # ---- potrivirile
    def _leg(self, potr=None):
        """Potrivirile pentru `potriviri.Sistem`; cele ale caror elemente nu mai exista lipsesc."""
        out = []
        for p in self.potriviri if potr is None else potr:
            a, b = p["a"]["i"], p["b"]["i"]
            try:
                if p["fel"] == "blocat":
                    M, q = p["bloc"], self.piesa(a).mijloc
                    e = [dict(tip="punct", p=q, d=np.array([1.0, 0, 0]), x=list(np.eye(3)[:2])),
                         dict(tip="punct", p=M[:3, :3] @ q + M[:3, 3], d=np.array([1.0, 0, 0]), x=[M[:3, 0], M[:3, 1]])]
                else:
                    e = [self.piesa(p[k]["i"]).element(p[k]["ref"]) for k in "ab"]
            except EroareSolid:
                continue
            out.append((p, a, e[0], b, e[1]))
        return out

    def rele(self):
        """{potrivirea: mesajul}, pentru cele care nu sunt indeplinite."""
        leg = {t[0]["id"]: t for t in self._leg()}
        out = {}
        for p in self.potriviri:
            if p["id"] not in leg:
                out[p["id"]] = "Un element folosit nu mai exista pe piesa. Stergeti potrivirea sau alegeti-l din nou."
            elif not self._sistem([leg[p["id"]]], {}).buna():
                out[p["id"]] = "Potrivirea nu se poate indeplini impreuna cu celelalte."
        return out

    def _sistem(self, leg, grup):
        ale = {k for t in leg for k in (t[1], t[3])} | set(grup)
        inst = {x["id"]: x for x in self.instante if x["id"] in ale}
        return potriviri.Sistem(leg, grup, {k: x["T"] for k, x in inst.items()},
                                {k: self.piese[x["piesa"]].mijloc for k, x in inst.items()}, self._L())

    def _L(self):
        return max((p.marime for p in self.piese.values()), default=100.0)

    def _legate(self, i, leg, prin_fixe=False):
        """Piesele legate de i, direct sau prin altele; o piesa fixata opreste cautarea (miscarea nu trece prin ea)."""
        s, coada = {i}, [i]
        while coada:
            k = coada.pop()
            if self.inst(k)["fixa"] and not prin_fixe:
                continue
            for _p, a, _ea, b, _eb in leg:
                for x, y in ((a, b), (b, a)):
                    if x == k and y not in s:
                        s.add(y)
                        coada.append(y)
        return s

    def _aseaza(self, p):
        """Muta piesele ca sa se indeplineasca si potrivirea p. -> pozitiile noi sau None."""
        leg = self._leg([q for q in self.potriviri if q["id"] != p["id"]])
        nou = self._leg([p])
        if not nou:
            raise EroareSolid("Un element ales nu mai exista pe piesa.")
        a, b = p["a"]["i"], p["b"]["i"]
        fixa = {x["id"] for x in self.instante if x["fixa"]}
        T = {x["id"]: x["T"] for x in self.instante}
        c = {x["id"]: self.piese[x["piesa"]].mijloc for x in self.instante}
        L, ga, gb = self._L(), self._legate(a, leg), self._legate(b, leg)
        # Vine a, cu tot ce este prins de ea, ca o singura piesa. Daca este deja legata de o piesa fixata, se misca numai cat o mai
        # lasa potrivirile; daca nu ajunge, vine b la fel; abia la urma toate cele legate, fiecare cat poate.
        intreg = [(k, g) for k, g in ((a, ga), (b, gb)) if b not in ga and not g & fixa]
        if intreg and intreg[0][0] == a:
            return potriviri.cauta(nou, sorted(ga, key=lambda i: i != a), {k: T[k] for k in ga | gb}, c, L)
        tot = ga | gb
        leg = [t for t in leg if t[1] in tot and t[3] in tot] + nou
        misc = sorted(tot - fixa)
        if not misc:
            raise EroareSolid("Amandoua piesele sunt fixate: scoateti fixarea uneia.")
        cu = [self._purtate(k, x, leg[:-1]) for k, x in ((a, b), (b, a)) if k not in fixa]
        if intreg:
            S = self._sistem(leg, {k: 0 for k in cu[0]}) if a not in fixa else None
            return S.T if S and S.rezolva() else potriviri.cauta(nou, sorted(gb, key=lambda i: i != b), {k: T[k] for k in tot}, c, L)
        for g in [{k: 0 for k in q} for q in cu] + [{k: n for n, k in enumerate(misc)}]:
            S = self._sistem(leg, g)
            if S.rezolva():
                return S.T
        T = {i: T[i] for i in tot}
        for g in cu:                             # intoarse sau din alta pozitie de pornire
            r = potriviri.cauta(leg, g, T, c, L)
            if r:
                return r
        for g in cu:
            r = potriviri.cauta(leg, g[:1], T, c, L, misc)
            if r:
                return r
        return None

    def _purtate(self, k, opus, leg):
        """[k si piesele prinse numai de ea]: cele de care nu se ajunge altfel la o piesa fixata sau la `opus`."""
        out, vazute = [k], {k}
        for _p, a, _ea, b, _eb in leg:
            v = b if a == k else a if b == k else None
            if v is None or v in vazute:
                continue
            g, coada = {v}, [v]
            while coada:
                i = coada.pop()
                for _q, x, _ex, y, _ey in leg:
                    for m, n in ((x, y), (y, x)):
                        if m == i and n != k and n not in g:
                            g.add(n)
                            coada.append(n)
            vazute |= g
            if opus not in g and not any(self.inst(i)["fixa"] for i in g):
                out += sorted(g)
        return out

    @contextmanager
    def de_la(self, T):
        """Ce se face inauntru porneste din pozitiile T; la o eroare piesele raman unde erau."""
        acum = self.locuri()
        self._pune_locuri(T)
        try:
            yield
        except EroareSolid:
            self._pune_locuri(acum)
            raise

    def locuri(self):
        return {x["id"]: x["T"] for x in self.instante}

    def _pune_locuri(self, T):
        for x in self.instante:
            x["T"] = T.get(x["id"], x["T"])

    def propune(self, a, b, fel=None):
        """Potrivirea noua intre capetele a si b ({"i", "ref"}), cu sensul si valoarea luate din pozitia de acum."""
        ea, eb = self.element(a), self.element(b)
        if a["i"] == b["i"]:
            raise EroareSolid("Alegeti elemente de pe doua piese diferite.")
        f = self.feluri(ea, eb)
        fel = fel if fel in f else f[0]
        p = {"fel": fel, "a": a, "b": b, "sens": 1, "val": 0.0}
        ta, tb = ea["tip"], eb["tip"]
        cos = float(ea["d"] @ eb["d"]) if ea["d"] is not None and eb["d"] is not None else 1.0
        plan, alt = (eb, ea) if tb == "fata" else (ea, eb) if ta == "fata" else (None, None)
        v = ea["p"] - eb["p"]
        if fel == "blocat":
            p["bloc"] = np.linalg.inv(self.inst(b["i"])["T"]) @ self.inst(a["i"])["T"]
            return p
        if plan is not None:
            h = float((alt["p"] - plan["p"]) @ plan["d"])
        if fel == "coincident" and ta == tb == "fata":
            p["sens"] = 1 if cos > 0.9 else -1   # privesc deja in aceeasi parte: la nivel; altfel se lipesc
        elif fel == "tangent":
            p["sens"] = 1 if plan is None or h >= 0 else -1
        elif fel == "distanta" and plan is not None and alt["tip"] in ("punct", "axa", "muchie"):
            p.update(sens=1 if h >= 0 else -1, val=round(abs(h), 2))
        elif fel == "unghi":
            u = float(np.degrees(np.arccos(np.clip(cos, -1, 1))))
            if plan is not None and alt["tip"] in potriviri.LINII:
                p.update(sens=1 if u <= 90 else -1, val=round(abs(90 - u), 2))
            else:
                p["val"] = round(u, 2)
        else:
            p["sens"] = 1 if cos >= 0 else -1
            if fel == "distanta":
                if plan is not None:
                    p["val"] = round(h, 2)
                elif eb["tip"] in potriviri.LINII | {"cerc"} and ta != "punct":
                    p["val"] = round(float(np.linalg.norm(v - eb["d"] * (v @ eb["d"]))), 2)
                else:
                    d = next((e["d"] for e in (ea, eb) if e["tip"] in potriviri.LINII), None)
                    p["val"] = round(float(np.linalg.norm(v if d is None else v - d * (v @ d))), 2)
        return p

    @staticmethod
    def feluri(ea, eb):
        """Felurile de potriviri dintre doua elemente; tangenta numai la suprafete cu adevarat cilindrice."""
        f = potriviri.se_poate(ea["tip"], eb["tip"])
        return [x for x in f if x != "tangent" or all(e.get("r") for e in (ea, eb) if e["tip"] == "axa")]

    def incearca(self, p, clic=None):
        """Pozitiile pieselor cu potrivirea p (noua sau schimbata); ridica EroareSolid daca nu se poate.
        clic = punctele atinse cu mouse-ul pe cele doua piese, in coordonatele lor: vezi `_apropie`."""
        p = dict(p, id=p.get("id", -1))
        T = self._aseaza(p)
        if T is None:
            raise EroareSolid("Nu se poate impreuna cu celelalte potriviri. Alegeti alt fel, intoarceti-o sau stergeti alta.")
        return self._apropie(p, T, clic) if clic else T

    def _se_ating(self, p):
        """Elementele potrivirii p chiar se ating acum, nu sunt numai in acelasi plan sau pe aceeasi dreapta?"""
        a, b = self.element(p["a"]), self.element(p["b"])
        plan = b if b["tip"] == "fata" else a if a["tip"] == "fata" else None
        if plan is None:                         # pe aceeasi dreapta
            d = next(e["d"] for e in (a, b) if e["tip"] == "muchie")
            u, v = [(e["p"][None] if e["linie"] is None else e["linie"]) @ d for e in (a, b)]
            return bool(min(u.max(), v.max()) - max(u.min(), v.min()) > (-TOL_MM if len(u) == 1 or len(v) == 1 else TOL_MM))
        x = np.cross(plan["d"], np.eye(3)[np.argmin(np.abs(plan["d"]))])
        B, g = np.array([x, np.cross(plan["d"], x)]).T / np.linalg.norm(x), []
        for cap, e in ((p["a"], a), (p["b"], b)):
            if e["tip"] == "fata":
                q = self.inst(cap["i"])
                g.append(shapely.polygons((self.piese[q["piesa"]].urma(cap["ref"]) @ q["T"][:3, :3].T + q["T"][:3, 3]) @ B))
            else:
                g.append(np.array([shapely.Point(e["p"] @ B) if e["linie"] is None else shapely.LineString(e["linie"] @ B)]))
        if a["tip"] == b["tip"]:                 # pe triunghiuri: unirea lor ar tine de o suta de ori mai mult
            i, j = shapely.STRtree(g[1]).query(g[0], predicate="intersects")
            return bool(shapely.area(shapely.intersection(g[0][i], g[1][j])).sum() > 0.01 * min(shapely.area(q).sum() for q in g))
        return bool(shapely.distance(g[0][:, None], g[1][None]).min(initial=np.inf) <= TOL_MM)

    def _apropie(self, p, T, clic):
        """Doua suprafete pot fi in acelasi plan si totusi departe una de alta. Daca trebuie sa se atinga si nu se ating, piesa
        venita aluneca drept, cat o mai lasa potrivirile, ca punctele atinse cu mouse-ul sa ajunga unul langa altul."""
        a, b = p["a"]["i"], p["b"]["i"]
        acum = self.locuri()
        self._muta(T)
        try:
            k = {self.element(p[c])["tip"] for c in "ab"}
            if p["fel"] == "coincident":         # la nivel (sens +1) nu se ating; la axe si cercuri conteaza numai dreapta lor
                da = "fata" in k and "axa" not in k and not (k == {"fata"} and p["sens"] > 0) or k in ({"muchie"}, {"muchie", "punct"})
            else:
                da = p["fel"] == "tangent" and "fata" in k
            if not da or self._se_ating(p):
                return T
            la = {i: self.inst(i)["T"][:3, :3] @ c + self.inst(i)["T"][:3, 3] for i, c in ((a, clic[0]), (b, clic[1]))}
            leg = self._leg([q for q in self.potriviri if q["id"] != p["id"]])
            for i, j in ((a, b), (b, a)):
                if self.inst(i)["fixa"]:
                    continue
                g = self._purtate(i, j, leg)
                J = self._sistem(leg + self._leg([p]), {n: 0 for n in g}).ecuatii()[1][:, 3:]
                _u, s, Vt = np.linalg.svd(J)
                N = Vt[int(np.sum(s > 1e-6 * max(s[0], 1e-12))):]
                v = N.T @ (N @ (la[j] - la[i]))
                if np.linalg.norm(v) < TOL_MM:
                    continue
                M = np.eye(4)
                M[:3, 3] = v
                nou = {**T, **{n: M @ self.inst(n)["T"] for n in g}}
                self._pune_locuri(nou)
                if self._sistem(leg + self._leg([p]), {}).buna():
                    return nou
                self._muta(T)
            return T
        finally:
            self._pune_locuri(acum)

    def _muta(self, T):
        for x in self.instante:
            if x["id"] in T and not x["fixa"]:
                x["T"] = T[x["id"]]

    def potriveste(self, p, clic=None):
        """Pune potrivirea noua si muta piesele."""
        T = self.incearca(p, clic)
        self._inainte()
        n, are, baza = 1, {q["nume"] for q in self.potriviri}, potriviri.FELURI[p["fel"]]
        while f"{baza} {n}" in are:
            n += 1
        p = dict(p, id=self._id(), nume=f"{baza} {n}")
        self.potriviri.append(p)
        self._muta(T)
        return p

    def modifica(self, k, clic=None, **d):
        """Alta valoare, alt sens sau alt fel la potrivirea k."""
        v = self.potr(k)
        p = dict(v, **d)
        if p["fel"] != v["fel"]:
            vechi = potriviri.FELURI[v["fel"]] + " "
            if v["nume"].startswith(vechi) and v["nume"][len(vechi):].isdigit():
                n, are = 1, {q["nume"] for q in self.potriviri}
                while f"{potriviri.FELURI[p['fel']]} {n}" in are:
                    n += 1
                p["nume"] = f"{potriviri.FELURI[p['fel']]} {n}"
        T = self.incearca(p, clic)
        self._inainte()
        self.potr(k).update(p)
        self._muta(T)

    def libere(self):
        """{piesa: cate miscari mai are}; 0 = asezata complet."""
        leg, out, vazute = self._leg(), {x["id"]: 0 for x in self.instante if x["fixa"]}, set()
        for x in self.instante:
            if x["fixa"] or x["id"] in vazute:
                continue
            g = self._legate(x["id"], leg)
            vazute |= g
            m = sorted(k for k in g if not self.inst(k)["fixa"])
            out.update(self._sistem([t for t in leg if t[1] in g and t[3] in g], {k: n for n, k in enumerate(m)}).libere())
        return out

    # ---- mutarea cu mouse-ul
    def trage_incepe(self, i):
        """-> sistemul piesei i si al celor legate de ea, sau None daca piesa este fixata."""
        if self.inst(i)["fixa"]:
            return None
        leg = self._leg()
        g = self._legate(i, leg)
        m = sorted(k for k in g if not self.inst(k)["fixa"])
        S = self._sistem([t for t in leg if t[1] in g and t[3] in g], {k: n for n, k in enumerate(m)})
        return S if S.buna() else self._sistem([], {i: 0})       # potriviri stricate: se muta numai piesa

    def trage_gata(self, S):
        """Pozitiile la care s-a ajuns, un singur pas de anulat."""
        self._inainte()
        self._muta(S.T)

    # ---- piesele schimbate pe disc
    def _gaseste(self, p):
        """Fisierul piesei: unde era, altfel langa ansamblu."""
        langa = os.path.join(os.path.dirname(self.cale), os.path.basename(p.cale)) if self.cale and p.cale else None
        return next((c for c in (p.cale, langa) if c and os.path.isfile(c)), None)

    def schimbate(self):
        """{cheia: calea} pentru piesele al caror fisier s-a schimbat."""
        out = {}
        for k, p in self.piese.items():
            c = self._gaseste(p)
            try:
                if c and open(c, encoding="utf-8").read() != p.text:
                    out[k] = c
            except (OSError, UnicodeDecodeError):
                pass
        return out

    def actualizeaza(self):
        """Citeste din nou piesele schimbate si reface potrivirile. -> (numele celor schimbate, erori)."""
        noi, erori = {}, []
        for k, c in self.schimbate().items():
            try:
                noi[k] = Piesa.citeste(c)
                noi[k].nume = self.piese[k].nume
            except (OSError, ValueError, KeyError, EroareSolid) as e:
                erori.append(f"{os.path.basename(c)}: {e}")
        if noi:
            self._inainte()
            self.piese = {**self.piese, **noi}
            self._reia()
        return [p.nume for p in noi.values()], erori

    def _reia(self):
        """Reface pozitiile dupa ce s-au schimbat piesele; ce nu se mai poate ramane pe loc, cu mesaj."""
        leg, vazute = self._leg(), set()
        for x in self.instante:
            if x["fixa"] or x["id"] in vazute:
                continue
            g = self._legate(x["id"], leg)
            vazute |= g
            m = sorted(k for k in g if not self.inst(k)["fixa"])
            leg_g, T0 = [t for t in leg if t[1] in g and t[3] in g], self.locuri()
            # pe rand, pornind de la cele fixate: fiecare se asaza dupa cele deja asezate, care nu se mai misca
            puse = {k for k in g if self.inst(k)["fixa"]} or {m[0]}
            while puse != g:
                k = next(y for t in leg_g for x, y in ((t[1], t[3]), (t[3], t[1])) if x in puse and y not in puse)
                puse.add(k)
                S = self._sistem([t for t in leg_g if t[1] in puse and t[3] in puse and k in (t[1], t[3])], {k: 0})
                if S.rezolva():
                    self._muta(S.T)
            if self._sistem(leg_g, {}).buna():
                continue
            self._pune_locuri(T0)
            S = self._sistem(leg_g, {k: n for n, k in enumerate(m)})
            if S.rezolva():
                self._muta(S.T)

    # ---- fisiere
    def salveaza(self, cale):
        plat = lambda p: {k: v.tolist() if isinstance(v, np.ndarray) else v for k, v in p.items()}
        d = {"program": "modelare3d", "ansamblu": 2 if any(map(self.in_oglinda, self.instante)) else 1, "versiune": VERSIUNE,
             "piese": {k: {"nume": p.nume, "cale": p.cale, "date": p.text} for k, p in self.piese.items()},
             "instante": [plat(x) for x in self.instante], "potriviri": [plat(p) for p in self.potriviri]}
        tmp = cale + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        os.replace(tmp, cale)
        self.cale, self.modificat = cale, False

    @classmethod
    def deschide(cls, cale):
        with open(cale, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("program") != "modelare3d" or "ansamblu" not in d:
            raise ValueError("Fisierul nu este un ansamblu modelare3d.")
        if d["ansamblu"] > FORMAT:
            raise ValueError(f"Ansamblul este facut cu o versiune mai noua ({d.get('versiune')}). Actualizati programul.")
        a = cls()
        a.piese = {k: Piesa(p["date"], p["cale"], p["nume"]) for k, p in d["piese"].items()}
        a.instante = [dict(x, T=np.array(x["T"], float)) for x in d["instante"]]
        a.potriviri = [dict(p, **({"bloc": np.array(p["bloc"], float)} if "bloc" in p else {})) for p in d["potriviri"]]
        a.cale = cale
        return a

    def forme(self):
        """Corpurile vizibile, la locul lor (pentru STEP)."""
        return [solid.mutat(c["forma"], x["T"]) for x in self.instante if x["vizibil"] for c in self.piese[x["piesa"]].corpuri]
