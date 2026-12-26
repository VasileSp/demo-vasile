"""Piesa = lista ordonata de operatii (arborele). Fiecare operatie se poate modifica; corpurile se recalculeaza.

Operatii:
  import : {"id", "tip": "import", "nume", "vizibil", "plan": "XY"|"XZ"|"YZ", "cota", "dx", "dy", "schita": Schita}
  extrude: {"id", "tip": "extrude", "nume", "vizibil", "schita_id", "profil": [indicii elementelor], "dist", "sens",
            "baza", "uneste", "culoare": "#rrggbb" sau None / lipsa}
    baza  : {"tip": "schita"}                       planul desenului
            {"tip": "plan", "cota": c}              plan paralel, la cota c pe axa lui (Z la desenele din XY)
            {"tip": "fata", "op": id, "fata": f}    suprafata unei extrudari de mai sus: f = "start" | "sfarsit" sau
                                                    indicele liniei din profil care da suprafata laterala;
                                                    baza se muta singura cand extrudarea aceea se modifica
    uneste: True = se uneste cu corpurile de mai sus pe care le atinge pe o suprafata
  montaj : {"id", "tip": "montaj", "nume", "vizibil", "corp": o extrudare a piesei montate, "reguli": [vezi montaj.py]}
    elementele regulilor: {"op", "tip": "cerc" | "muchie" | "punct" | "axa", "el": indicele elementului din profil,
    "la": "start" | "sfarsit" | "varf" (muchia dintre baze care pleaca din inceputul elementului)} sau o suprafata
    scrisa ca la `baza`. Locul de montaj poate fi si un cerc, o linie sau un capat din desenul 2D ("op" = importul).
    Se tin minte extrudarile, nu pozitiile: montajul se reface cand ele se modifica.
Fisierul .m3d este JSON si contine elementele desenelor, deci nu mai are nevoie de fisierele DXF.
"""
import json
import os
from types import SimpleNamespace

import numpy as np
import shapely

from . import VERSIUNE, dxf, montaj, profile, solid

FORMAT = 3


class Schita:
    """Desenul importat: elementele, profilele si liniile de afisat. Nu se modifica dupa import."""

    def __init__(self, elemente, info):
        self.elemente, self.info = elemente, info
        self.puncte = [profile.puncte(e) for e in elemente]
        self.profile, self.copii = profile.gaseste(elemente)      # copii: linii desenate de doua ori
        self._dupa_cheie = {p.cheie: p for p in self.profile}
        self.in_profile = {i for p in self.profile for i in p.cheie}
        self.in_profile |= {i for i, j in self.copii.items() if j in self.in_profile}

    def profil(self, cheie):
        return self._dupa_cheie.get(tuple(sorted(cheie)))

    def limite(self):
        P = np.vstack(self.puncte)
        return P.min(axis=0), P.max(axis=0)

    def deschise(self):
        """Numarul elementelor de contur care nu fac parte din niciun profil inchis."""
        return sum(1 for i, e in enumerate(self.elemente) if not e.get("aux") and i not in self.in_profile)


class Document:
    def __init__(self):
        self.ops, self.cale, self.modificat = [], None, False
        self._undo, self._redo, self._solide, self._uniri, self._montaje = [], [], {}, {}, {}

    # -------------------------------------------------- operatii
    def op(self, oid):
        return next((o for o in self.ops if o["id"] == oid), None)

    def _id(self):
        ids = [o["id"] for st in (*self._undo, *self._redo, self.ops) for o in st]
        return max(ids, default=0) + 1

    def _nume(self, baza):
        n, are = 1, {o["nume"] for o in self.ops}
        while f"{baza} {n}" in are:
            n += 1
        return f"{baza} {n}"

    def _inainte(self):
        self._undo.append([dict(o) for o in self.ops])
        del self._undo[:-200]
        self._redo.clear()
        self.modificat = True

    def importa(self, cai, plan="XY"):
        """Importa unul sau mai multe desene ca un singur pas. -> (operatiile noi, erori)."""
        noi, erori = [], []
        for c in cai:
            try:
                els, info = dxf.citeste(c)
                if not els:
                    raise ValueError("desenul nu contine linii, arce, cercuri sau curbe")
                noi.append(dict(tip="import", nume=os.path.basename(c), vizibil=True, plan=plan, cota=0.0,
                                dx=0.0, dy=0.0, schita=Schita(els, info)))
            except Exception as e:              # un fisier stricat nu le opreste pe celelalte
                erori.append(f"{os.path.basename(c)}: {e}")
        if noi:
            self._inainte()
            for o in noi:
                o["id"] = self._id()
                self.ops.append(o)
        return noi, erori

    def extrude(self, schita_id, cheie, dist, sens, baza=None, uneste=False):
        o = dict(tip="extrude", nume=self._nume("Extrude"), vizibil=True, schita_id=schita_id, profil=list(cheie),
                 dist=float(dist), sens=sens, baza=baza or {"tip": "schita"}, uneste=uneste)
        self.calculeaza(o)                      # intai se verifica, apoi intra in arbore
        self._inainte()
        o["id"] = self._id()
        self.ops.append(o)
        return o

    def modifica(self, oid, **val):
        o = self.op(oid)
        if all(o.get(k) == v for k, v in val.items()):
            return
        nou = dict(o, **val)
        if o["tip"] == "extrude" and set(val) - {"nume", "vizibil"}:
            self.calculeaza(nou)
        self._inainte()
        self.op(oid).update(val)

    def vizibil(self, oid, da):
        """Se aplica intregului corp. Afisarea nu este o modificare a piesei: nu intra in Anuleaza."""
        c = self.corp_al(oid)
        for k in (c["membri"] if c else [oid]):
            o = self.op(k)
            if o["vizibil"] != da:
                o["vizibil"] = da
                self.modificat = True

    def coloreaza(self, oid, culoare):
        """Culoarea intregului corp ("#rrggbb" sau None = cea obisnuita)."""
        m = self.corp_al(oid)["membri"]
        if all(self.op(k).get("culoare") == culoare for k in m):
            return
        self._inainte()
        for k in m:                             # pe toate, ca sa ramana si daca se sterge prima extrudare
            self.op(k)["culoare"] = culoare

    def dependente(self, oid):
        """Operatiile care nu pot exista fara oid: folosesc desenul lui sau stau pe o suprafata a lui."""
        jos = {oid}
        for o in self.ops:                      # o operatie depinde numai de cele de deasupra ei
            r = {g[k]["op"] for g in o.get("reguli", ()) for k in "ab"} | {o.get("corp")}
            if o.get("schita_id") in jos or o.get("baza", {}).get("op") in jos or r & jos:
                jos.add(o["id"])
        return [o for o in self.ops if o["id"] in jos and o["id"] != oid]

    def sterge(self, oid):
        self._inainte()
        jos = {oid} | {o["id"] for o in self.dependente(oid)}
        self.ops = [o for o in self.ops if o["id"] not in jos]

    def anuleaza(self):
        return self._schimba(self._undo, self._redo)

    def reface(self):
        return self._schimba(self._redo, self._undo)

    def _schimba(self, din, in_):
        if not din:
            return False
        viz = {o["id"]: o["vizibil"] for o in self.ops}
        in_.append([dict(o) for o in self.ops])
        self.ops = din.pop()
        for o in self.ops:
            o["vizibil"] = viz.get(o["id"], o["vizibil"])
        self.modificat = True
        return True

    @property
    def poate_anula(self):
        return bool(self._undo)

    @property
    def poate_reface(self):
        return bool(self._redo)

    # -------------------------------------------------- geometrie
    @staticmethod
    def plan(o):
        return solid.Plan(o["plan"], o["cota"], o["dx"], o["dy"])

    def profil(self, o):
        s = self.op(o["schita_id"])
        p = s and s["schita"].profil(o["profil"])
        if not p:
            raise solid.EroareSolid("Profilul operatiei nu mai exista in desen.")
        return s, p

    def calculeaza(self, o, st=None):
        """Corpul unei operatii Extrude, inainte de montaje (pastrat pana se schimba datele lui)."""
        s, p = self.profil(o)
        d = self.baza_dist(o, st)
        k = (s["schita"], p.cheie, s["plan"], s["cota"], s["dx"], s["dy"], d, o["dist"], o["sens"])
        if k not in self._solide:
            if len(self._solide) > 300:
                self._solide.clear()
            self._solide[k] = solid.extrude(p, self.plan(s).mutat(d), o["dist"], o["sens"])
        return self._solide[k]

    def volum(self, o):
        """Volumul unei extrudari, exact din aria profilului."""
        return self.profil(o)[1].arie * o["dist"]

    def volum_corp(self, c):
        """Volumul unui corp din `evalueaza` (unit sau nu)."""
        m = [self.op(k) for k in c["membri"]]
        if len(m) == 1:
            return self.volum(m[0])
        rational = any(e.get("W") for o in m for e in self.profil(o)[1].lant)
        return solid.volum_plasa(c["forma"]) if rational else solid.volum(c["forma"])

    # ---- baza extrudarii
    def baza_dist(self, o, st=None):
        """Distanta, dupa normala desenului, de la planul desenului la baza extrudarii.
        st = starea dinaintea operatiei (vezi `stare`); lipsa = se calculeaza."""
        b = o.get("baza") or {"tip": "schita"}
        if b["tip"] == "schita":
            return 0.0
        pl = self.plan(self.op(o["schita_id"]))
        if b["tip"] == "plan":
            a = np.array(solid.Plan.AXA_COTA[pl.nume][1], float)
            return float((b["cota"] - pl.o @ a) * (pl.n @ a))
        if st is None:
            st = self.stare(o.get("id"))["st"]
        if b["op"] not in st:
            raise solid.EroareSolid("Suprafata de baza nu mai exista.")
        f = next((f for f in self.fete_op(b["op"], st) if f[0] == b["fata"]), None)
        if f is None:
            raise solid.EroareSolid("Suprafata de baza nu mai exista.")
        if abs(f[2] @ pl.n) < 1 - 1e-9:
            raise solid.EroareSolid("Suprafata de baza nu este paralela cu planul desenului.")
        return round(float((f[1] - pl.o) @ pl.n), 9)

    @staticmethod
    def _inaltimi(o, d):
        """Capetele extrudarii fata de planul desenului: (start, sfarsit)."""
        h = o["dist"]
        return {"+": (d, d + h), "-": (d, d - h), "=": (d - h / 2, d + h / 2)}[o["sens"]]

    def _geo(self, oid, st):
        """Geometria unei extrudari in pozitia ei din starea st."""
        o = self.op(oid)
        if o["tip"] == "import":                 # cercurile si liniile desenului 2D pot fi loc de montaj
            els = o["schita"].elemente
            i = [k for k, e in enumerate(els) if not e.get("aux")]
            s, p, a, b = o, SimpleNamespace(idx=i, lant=[els[k] for k in i]), 0.0, 0.0
        else:
            s, p = self.profil(o)
            a, b = self._inaltimi(o, st[oid]["d"])
        pl, T = self.plan(s), st[oid]["T"]
        return SimpleNamespace(oid=oid, p=p, pl=pl, T=T, h={"start": a, "sfarsit": b}, el=dict(zip(p.idx, p.lant)),
                               pct=lambda P, h: (pl.p3(P) + pl.n * h) @ T[:3, :3].T + T[:3, 3],
                               dir=lambda v: T[:3, :3] @ v)

    def fete_op(self, oid, st):
        """Suprafetele plane ale unei extrudari: [(numele din `baza`, un punct, normala spre exterior)]."""
        g = self._geo(oid, st)
        a, b = g.h["start"], g.h["sfarsit"]
        n = g.dir(g.pl.n) * (1 if b > a else -1)
        o0 = [[0.0, 0.0]]
        out = [("start", g.pct(o0, a)[0], -n), ("sfarsit", g.pct(o0, b)[0], n)]
        for i, e in g.el.items():
            if e["t"] == "L":
                t = profile.tangenta(e)
                out.append((i, g.pct([e["a"]], (a + b) / 2)[0], g.dir(g.pl.x * t[1] - g.pl.y * t[0])))
        return out

    def _departare(self, oid, q, st):
        """Cat de departe este punctul 3D q de suprafata extrudarii."""
        g = self._geo(oid, st)
        q = g.T[:3, :3].T @ (np.asarray(q) - g.T[:3, 3])
        h = float((q - g.pl.o) @ g.pl.n)
        a, b = sorted(g.h.values())
        pt = shapely.Point(g.pl.p2(q))
        dl = float(g.p.poligon.exterior.distance(pt))
        afara = max(a - h, h - b, 0.0)
        lat = float(np.hypot(dl, afara))
        cap = float(np.hypot(min(abs(h - a), abs(h - b)), 0.0 if g.p.poligon.contains(pt) else dl))
        return min(lat, cap)

    def op_la(self, corp, q):
        """Extrudarea din corp careia ii apartine punctul q de pe suprafata."""
        return min(corp["membri"], key=lambda k: self._departare(k, q, corp["st"]))

    def refera(self, corp, q, n):
        """Suprafata plana aleasa in vedere (punctul q, normala n) -> `baza` parametrica sau None."""
        gasit = []
        for k in corp["membri"]:
            for nume, p, m in self.fete_op(k, corp["st"]):
                if abs(m @ n) > 1 - 1e-9 and abs((p - q) @ n) < 1e-3:
                    # intai fetele care privesc in aceeasi parte, apoi cea mai apropiata extrudare
                    gasit.append((m @ n < 0, self._departare(k, q, corp["st"]), k, nume))
        if not gasit:
            return None
        _s, _d, k, nume = min(gasit, key=lambda t: t[:2])
        return {"tip": "fata", "op": k, "fata": nume}

    # ---- elementele pentru montaj
    def _element(self, g, tip, i, la):
        """Un cerc, o muchie, un varf sau o axa: {"ref", "tip", "p", "d", "linie", "text"}."""
        e, ref = g.el[i], {"op": g.oid, "tip": tip, "el": i, "la": la}
        n = g.dir(g.pl.n)
        cap = e["c"] if e["t"] == "C" else e["P"][0] if e["t"] == "S" else e["a"]
        if tip in ("cerc", "axa"):
            r = ("Ø" + profile.nr(2 * e["r"])) if e["t"] == "C" else ("R" + profile.nr(e["r"]))
            h = g.h[la] if tip == "cerc" else (g.h["start"] + g.h["sfarsit"]) / 2
            p = g.pct([e["c"]], h)[0]
            ln = g.pct(profile.puncte(e), h) if tip == "cerc" else \
                np.vstack([g.pct([e["c"]], g.h[k]) for k in ("start", "sfarsit")])
            return dict(ref=ref, tip=tip, p=p, d=n, linie=ln, text=f"{montaj.NUME_EL[tip]} {r}")
        if tip == "punct":
            return dict(ref=ref, tip=tip, p=g.pct([cap], g.h[la])[0], d=None, linie=None, text="varf")
        if la == "varf":
            ln, d = np.vstack([g.pct([cap], g.h[k]) for k in ("start", "sfarsit")]), n
        else:
            t = profile.tangenta(e)
            ln, d = g.pct([e["a"], e["b"]], g.h[la]), g.dir(g.pl.x * t[0] + g.pl.y * t[1])
        L = profile.nr(np.linalg.norm(ln[1] - ln[0]))
        return dict(ref=ref, tip=tip, p=ln.mean(axis=0), d=d, linie=ln, text=f"muchie {L} mm")

    def element(self, ref, st):
        """Elementul unei reguli, in pozitia din starea st."""
        o = self.op(ref["op"])
        if o is None or ref["op"] not in st:
            raise solid.EroareSolid("Un element folosit la montaj nu mai exista.")
        if ref["tip"] == "fata":
            f = next((f for f in self.fete_op(ref["op"], st) if f[0] == ref["fata"]), None)
            if f:
                return dict(ref=ref, tip="fata", p=f[1], d=f[2], linie=None, text="suprafata")
        else:
            g = self._geo(ref["op"], st)
            e = g.el.get(ref["el"])
            if e and (ref["tip"] not in ("cerc", "axa") or e["t"] in "CA") and \
                    (ref["tip"] != "muchie" or ref["la"] == "varf" or e["t"] == "L"):
                return self._element(g, ref["tip"], ref["el"], ref["la"])
        raise solid.EroareSolid("Un element folosit la montaj nu mai exista in profil.")

    def elemente(self, corp):
        """Cercurile, muchiile si varfurile unui corp, de ales pentru montaj."""
        out = []
        for k in corp["membri"]:
            g = self._geo(k, corp["st"])
            for j, (i, e) in enumerate(zip(g.p.idx, g.p.lant)):
                colt = len(g.p.lant) > 1 and \
                    float(profile.tangenta(e) @ profile.tangenta(g.p.lant[j - 1], True)) < 0.9998
                for la in ("start", "sfarsit"):
                    if e["t"] in "CA":
                        out.append(self._element(g, "cerc", i, la))
                    elif e["t"] == "L":
                        out.append(self._element(g, "muchie", i, la))
                    if colt:                     # racordarile tangente nu au colt adevarat
                        out.append(self._element(g, "punct", i, la))
                if colt:
                    out.append(self._element(g, "muchie", i, "varf"))
        return out

    def elemente_schita(self, oid, st):
        """Cercurile, liniile si capetele lor dintr-un desen 2D, ca loc de montaj."""
        g, out = self._geo(oid, st), []
        for i, e in g.el.items():
            if e["t"] in "CA":
                out.append(self._element(g, "cerc", i, "start"))
            elif e["t"] == "L":
                out += [self._element(g, "muchie", i, "start"), self._element(g, "punct", i, "start")]
        return out

    def axa_la(self, corp, q):
        """Suprafata cilindrica pe care se afla punctul q -> elementul "axa" sau None."""
        best = (0.6, None)                       # punctul vine de pe triunghiurile afisate, nu de pe cilindrul exact
        for k in corp["membri"]:
            g = self._geo(k, corp["st"])
            for i, e in g.el.items():
                if e["t"] in "CA":
                    x = self._element(g, "axa", i, "")
                    v = q - x["p"]
                    d = abs(float(np.linalg.norm(v - x["d"] * (v @ x["d"]))) - e["r"])
                    d += max(0.0, self._departare(k, q, corp["st"]) - 0.6)
                    if d < best[0]:
                        best = (d, x)
        return best[1]

    def _monteaza(self, o, corpuri, st):
        """Aplica un montaj pe lista de corpuri si pe starea st -> miscarile ramase libere."""
        corp = next((c for c in corpuri if o["corp"] in c["membri"]), None)
        if corp is None:
            raise solid.EroareSolid("Piesa montata nu mai exista.")
        if not o["reguli"]:
            return 6
        rg = []
        for r in o["reguli"]:
            if r["a"]["op"] not in corp["membri"] or r["b"]["op"] in corp["membri"]:
                raise solid.EroareSolid("Piesa montata si locul de montaj fac parte din acelasi corp.")
            rg.append(dict(r, ga=self.element(r["a"], st), gb=self.element(r["b"], st)))
        k = (id(corp["forma"]), tuple((r["fel"], r["sens"], r.get("dist") or 0.0, r.get("mod")) + tuple(
            float(v) for g in (r["ga"], r["gb"]) for w in (g["p"], g["d"]) if w is not None for v in w) for r in rg))
        if k not in self._montaje:
            if len(self._montaje) > 300:
                self._montaje.clear()
            a, b = solid.cutie(corp["forma"])
            M, liber = montaj.rezolva(rg, (a + b) / 2, max(float(np.linalg.norm(b - a)), 1.0))
            self._montaje[k] = (M, liber, None if M is None else solid.mutat(corp["forma"], M), corp["forma"])
        M, liber, forma, _tine = self._montaje[k]
        if M is None:
            raise solid.EroareSolid("Regulile montajului se contrazic.")
        corp["forma"] = forma
        for m in corp["membri"]:
            st[m] = dict(st[m], T=M @ st[m]["T"])
        return liber

    def regula(self, o, a, b, pana=None, fel=None):
        """Regula noua intre elementele a (de pe piesa) si b, potrivita cu cele din montajul o.
        -> (regula, True daca se poate indeplini)."""
        fel = fel or montaj.fel_regula(a["tip"], b["tip"])
        prima = None
        for grupa in montaj.variante(fel):
            bune = []
            for v in grupa:
                r = dict({"fel": fel, "a": a, "b": b, "dist": 0.0}, **v)
                prima = prima or r
                e = self.stare(pana, dict(o, reguli=o["reguli"] + [r]))
                if o["id"] not in e["rele"]:
                    T0 = self.stare(pana)["st"][a["op"]]["T"]
                    bune.append((montaj.unghi((e["st"][a["op"]]["T"] @ np.linalg.inv(T0))[:3, :3]), r))
            if bune:
                return min(bune, key=lambda t: t[0])[1], True
        return prima, False

    def monteaza(self, corp, reguli):
        o = dict(tip="montaj", nume=self._nume("Montaj"), vizibil=True, corp=corp, reguli=reguli)
        self._inainte()
        o["id"] = self._id()
        self.ops.append(o)
        return o

    # ---- corpurile
    def _uneste(self, a, b):
        k = (id(a), id(b))
        if k not in self._uniri:
            if len(self._uniri) > 300:
                self._uniri.clear()
            self._uniri[k] = (solid.uneste(a, b), a, b)      # a, b tinute in viata: id-urile raman unice
        return self._uniri[k][0]

    def stare(self, pana=None, proba=None):
        """Piesa dupa toate operatiile (sau numai cele dinaintea operatiei `pana`), plus operatia de `proba`.
        -> {"corpuri", "rele", "uniri", "st", "libere"}: corp = {"id": prima operatie, "forma", "membri", "st"};
        rele = {op: mesaj}; uniri = {op: [corpurile cu care s-a unit]}; libere = {montaj: miscari ramase};
        st = {extrudare: {"d": distanta bazei, "T": unde a dus-o montajul (4 x 4)}}."""
        corpuri, rele, uniri, st, libere = [], {}, {}, {}, {}
        ops = []
        for o in self.ops:
            if o["id"] == pana:
                break
            ops.append(o)
        for o in ops + ([proba] if proba else []):
            try:
                if o["tip"] == "montaj":
                    libere[o["id"]] = self._monteaza(o, corpuri, st)
                elif o["tip"] == "import":
                    st[o["id"]] = {"d": 0.0, "T": np.eye(4)}
                else:
                    nou = {"id": o["id"], "forma": self.calculeaza(o, st), "membri": [o["id"]], "st": st}
                    st[o["id"]] = {"d": self.baza_dist(o, st), "T": np.eye(4)}
                    if o.get("uneste"):
                        lista, cu = self._adauga(corpuri, nou)
                        if cu:
                            uniri[o["id"]] = cu
                        corpuri = lista
                    else:
                        corpuri.append(nou)
            except solid.EroareSolid as e:
                rele[o["id"]] = str(e)
        return dict(corpuri=corpuri, rele=rele, uniri=uniri, st=st, libere=libere)

    def evalueaza(self, pana=None):
        s = self.stare(pana)
        return s["corpuri"], s["rele"], s["uniri"]

    def _adauga(self, corpuri, nou):
        """Uneste corpul nou cu cele atinse -> (lista noua, id-urile corpurilor atinse)."""
        forma, atinse = nou["forma"], []
        for c in corpuri:
            u = self._uneste(c["forma"], forma)
            if u is not None:
                forma = u
                atinse.append(c)
        if not atinse:
            return corpuri + [nou], []
        unit = {"id": atinse[0]["id"], "forma": forma, "st": nou["st"],
                "membri": [m for c in atinse for m in c["membri"]] + nou["membri"]}
        ids = [c["id"] for c in atinse]
        return [unit if c["id"] == ids[0] else c for c in corpuri if c["id"] not in ids[1:]], ids

    def atinse(self, forma, pana=None):
        """Corpurile (dinaintea operatiei `pana`) pe care le atinge forma."""
        return [c for c in self.evalueaza(pana)[0] if self._uneste(c["forma"], forma) is not None]

    def corp_al(self, oid):
        """Corpul unei extrudari sau al unui montaj."""
        o = self.op(oid)
        if o and o["tip"] == "montaj":
            oid = o["corp"]
        return next((c for c in self.evalueaza()[0] if oid in c["membri"]), None)

    def corpuri(self, vizibile=False):
        return [(self.op(c["id"]), c["forma"]) for c in self.evalueaza()[0]
                if self.op(c["id"])["vizibil"] or not vizibile]

    # -------------------------------------------------- fisier
    def salveaza(self, cale):
        ops = []
        for o in self.ops:
            d = dict(o)
            if "schita" in d:
                s = d.pop("schita")
                d["elemente"], d["info"] = s.elemente, s.info
            ops.append(d)
        tmp = cale + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"program": "modelare3d", "format": FORMAT, "versiune": VERSIUNE, "operatii": ops}, fh)
        os.replace(tmp, cale)                   # fisierul vechi ramane intreg daca scrierea esueaza
        self.cale, self.modificat = cale, False

    @classmethod
    def deschide(cls, cale):
        with open(cale, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("program") != "modelare3d":
            raise ValueError("Fisierul nu este o piesa modelare3d.")
        if d.get("format", 0) > FORMAT:
            raise ValueError(f"Piesa este facuta cu o versiune mai noua ({d.get('versiune')}). Actualizati programul.")
        doc = cls()
        for o in d["operatii"]:
            if o["tip"] == "import":
                o["schita"] = Schita(o.pop("elemente"), o.pop("info"))
            elif o["tip"] == "extrude":
                o.setdefault("baza", {"tip": "schita"})
                o.setdefault("uneste", False)
            doc.ops.append(o)
        doc.cale = cale
        return doc
