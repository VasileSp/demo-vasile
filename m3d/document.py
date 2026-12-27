"""Piesa = lista ordonata de operatii (arborele). Fiecare operatie se poate modifica; corpurile se recalculeaza.

Operatii:
  plan   : {"id", "tip": "plan", "nume", "vizibil", "fel": "paralel" | "inclinat", "baza": "XY"|"XZ"|"YZ", "cota": distanta
            fata de el; la cel inclinat si "axa": "x" | "y" = axa bazei in jurul careia se inclina, "unghi" [grade],
            "loc": unde este axa pe cealalta directie}. Oriunde se cere un plan ("plan": ...) se scrie numele unuia
            standard sau id-ul unei operatii `plan`. "fel": "suprafata": "baza" = suprafata unui corp (ca la extrude), "cota" =
            departarea de ea, spre exterior; "asezare" = locul calculat, refacut la fiecare schimbare a piesei.
  import : {"id", "tip": "import", "nume", "vizibil", "plan", "cota", "dx", "dy", "schita": Schita}
  desen  : la fel ca un import, dar facut in program (tabul Figuri 2D). Figurile se pot adauga si intr-un import.
  extrude: {"id", "tip": "extrude", "nume", "vizibil", "schita_id", "profil": [indicii elementelor], "dist", "sens",
            "baza", "uneste", "culoare": "#rrggbb" sau None / lipsa}
    baza  : {"tip": "schita"}                       planul desenului
            {"tip": "plan", "cota": c}              plan paralel, la cota c pe axa lui (Z la desenele din XY)
            {"tip": "fata", "op": id, "fata": f}    suprafata unei extrudari de mai sus: f = "start" | "sfarsit" sau
                                                    indicele liniei din profil care da suprafata laterala;
                                                    baza se muta singura cand extrudarea aceea se modifica
    uneste: True = se uneste cu corpurile de mai sus pe care le atinge pe o suprafata
  revolve: {"id", "tip": "revolve", "nume", "vizibil", "schita_id", "profil", "ax", "unghi": grade (360 = complet), "sens":
            "+" = pleaca spre normala desenului | "-" | "=" simetric, "uneste", "culoare", "grup"}
    ax    : axa, in planul desenului: {"tip": "linie", "op": desenul, "el": linia (si una ajutatoare)}, {"tip": "muchie",
            "m": elementul unui corp, ca la montaj}, {"tip": "axe", "op", "dir": 0 | 1}, {"tip": "plan", "dir": 0 | 1} = axa
            X / Y a planului, prin originea lui, sau {"tip": "puncte", "a", "b"} = prin doua puncte importante
    elementele lui: "cerc" cu "la": "rot" = cercul facut de inceputul elementului "el"; "start" / "sfarsit" = capetele,
            numai la rotirea incompleta
  montaj : {"id", "tip": "montaj", "nume", "vizibil", "corp": o extrudare a piesei montate, "reguli": [vezi montaj.py]}
    elementele regulilor: {"op", "tip": "cerc" | "muchie" | "punct" | "axa", "el": indicele elementului din profil,
    "la": "start" | "sfarsit" | "varf" (muchia dintre baze care pleaca din inceputul elementului)} sau o suprafata
    scrisa ca la `baza`. Locul de montaj poate fi si un cerc, o linie sau un capat din desenul 2D ("op" = importul).
    Se tin minte extrudarile, nu pozitiile: montajul se reface cand ele se modifica.
  muta   : {"id", "tip": "muta", "nume", "vizibil", "corp": o operatie a corpului mutat, "mod": "translatie" | "punct" | "rotatie" |
            "asaza"} si, dupa mod (celelalte sunt None): "d": [dx, dy, dz]; "a": punctul important de pe corp, "b": {"pct": punct
            important} sau {"d": [x, y, z]} = unde vine; "axa": 0 | 1 | 2 (X, Y, Z) sau {"m": un element cu directie}, "prin":
            "mijloc" (al corpului) | "origine" | {"pct": punct}, "unghi"; "fata": suprafata (ca la `baza`) care se asaza pe planul
            "plan", "sens": 1 = corpul ramane deasupra planului (spre normala) | -1. Desenele 2D nu se muta cu corpul.
  gol    : {"id", "tip": "gol", "nume", "vizibil", "schita_id", "profil", "baza", "sens": "+" | "-", "corp": o operatie
            a corpului gaurit, "fel": vezi gauri.py, "dist": adancimea sau None = strapuns, "unghi": inclinarea peretelui
            [grade], > 0 se largeste, "drept": portiunea dreapta la gaura de stanta, "filet": M,
            "surub": "tarod" | "trecere" | "lamaj" (lipsa = tarod), "gaura": diametrul gaurii de trecere,
            "lamaj", "lamaj_h": diametrul si adancimea lamajului}
            "cu": extrudarea cu care merge desenul, daca piesa a fost montata inainte de gol (altfel lipseste)
    in loc de schita_id / profil / baza: "sursa": {"op": alt gol, "la": "start" | "umar" | "mijloc" | "sfarsit"} = muchia lui
    gaura pusa direct pe un corp, fara desen (meniul Gauri): in loc de schita_id / profil: "pus": {"pct": un punct
            important sau None = originea piesei, "d": [dx, dy, dz] de la el}, "diam", "baza": suprafata din care porneste
            (intra perpendicular pe ea; locul se proiecteaza pe suprafata), "grup": gaurile facute odata
  copie2d: ca un import, dar cu "din": desenul copiat (planul lui) si datele copierii {"profil", "interior", "mod", "n"...}
  copie3d: {"id", "tip": "copie3d", "nume", "vizibil", "sursa": extrudare / gol / copie, "k": a cata copie, "mod":
            "liniar" | "circular" | "oglinda" | "simetric", "d": [dx, dy, dz], "axa", "c": centrul, "unghi", "uneste",
            "grup", "pct": punctul din care se iau centrul sau axele de simetrie (lipsa = "c"), "pe": "x" | "y" | "xy"}
    oglinda = simetrie cu oglindire; simetric = copia vine in locul simetric, dar neintoarsa (numai deplasata);
    pe: axa din punct fata de care se face, paralela cu prima ("x") sau a doua ("y") axa a planului; "xy" = 3 copii
    elementele unei copii se numesc "id copie:id original" (de ex. "7:3"); op("7:3") este operatia 3
    copia unui gol taie toate corpurile intalnite; in alt corp decat al originalului: "id copie:id corp:id gol"
  text   : {"id", "tip": "text", "nume", "vizibil", "corp", "baza": suprafata (plana), "pus": ca la gaura pusa direct = mijlocul textului,
            "text", "font": numele din litere.FONTURI, "h": inaltimea literelor mari, "unghi", "fel": "gravat" | "relief", "dist":
            adancimea sau inaltimea, "litere": Litere (contururile exacte, se salveaza cu piesa)}
  axe    : {"id", "tip": "axe", "nume", "vizibil", "punct": un punct important, "plan": "XY" | "XZ" | "YZ"} = doua axe
            prin punct, paralele cu axele planului
  Un punct important ("punct", "pct"): {"op": desenul sau corpul, "el": elementul, "la": ca la montaj, "pct": "centru" |
    "mijloc" | "capat" | "capat2"}, sau {"op": axele, "pct": "axe"} = locul unde se taie axele. Se muta cu forma lui.
    un desen venit din DXF Manager are si "dxf": fisierul lui (zlib + base64), ca sa se redeschida acolo cu cote cu tot
  cota   : {"id", "tip": "cota", "nume", "vizibil", "fel": "oriz" | "vert" | "alin" | "unghi", "a", "b": ce se masoara,
            "plan", "h": departarea liniei de cota}; la unghi: "s": [+-1, +-1] = latura aleasa a fiecarei linii, "r": raza.
            Vezi cote.py. Se calculeaza dupa toate operatiile, deci arata mereu piesa asa cum este.
  Desenele pot avea "sterse": elementele sterse, si "taiate": cele inlocuite de Trim cu bucatile ramase (adaugate la
    sfarsit, ca indicii sa nu se schimbe). Corpurile facute din ele raman. O copie 2D in care se deseneaza sau se taie
    devine "desen": nu mai urmeaza originalul.
Fisierul .m3d este JSON si contine elementele desenelor, deci nu mai are nevoie de fisierele DXF.
"""
import copy
import json
import math
import os
from functools import cached_property
from types import SimpleNamespace

import numpy as np
import shapely

from . import VERSIUNE, cote, dxf, gauri, litere, montaj, profile, solid, taiere

FORMAT = 11


PLAN0 = {"plan": "XY", "cota": 0.0, "dx": 0.0, "dy": 0.0, "nume": "Gauri"}      # "desenul" gaurilor puse direct pe corp


class Schita:
    """Desenul importat: elementele, profilele si liniile de afisat. Nu se modifica dupa import; stergerea unor
    elemente da alta schita (`fara`), cu aceiasi indici."""

    def __init__(self, elemente, info, sterse=frozenset(), puncte=None):
        self.elemente, self.info, self.sterse = elemente, info, frozenset(sterse)
        self.puncte = puncte or [profile.puncte(e) for e in elemente]
        self._fara = {}

    @cached_property
    def _gasite(self):
        return profile.gaseste(self.elemente, fara=self.sterse)

    @property
    def profile(self):
        return self._gasite[0]

    @property
    def copii(self):
        """Liniile desenate de doua ori: {dublura: linia pastrata}."""
        return self._gasite[1]

    @cached_property
    def _dupa_cheie(self):
        return {p.cheie: p for p in self.profile}

    @cached_property
    def in_profile(self):
        s = {i for p in self.profile for i in p.cheie}
        return s | {i for i, j in self.copii.items() if j in s}

    @cached_property
    def cutii(self):
        """Dreptunghiurile de incadrare ale elementelor (N x 4), cu o mica rezerva."""
        r = 2 * profile.SAGEATA
        return np.array([[*(P.min(axis=0) - r), *(P.max(axis=0) + r)] for P in self.puncte]).reshape(-1, 4)

    def cu(self, elemente):
        """Schita cu elemente adaugate la sfarsit."""
        return Schita(self.elemente + elemente, self.info, (), self.puncte + [profile.puncte(e) for e in elemente])

    def profil(self, cheie):
        """Profilul format de elementele date, chiar daca nu mai este intre cele de ales."""
        k = tuple(sorted(cheie))
        if k not in self._dupa_cheie and k and k[-1] < len(self.elemente):
            self._dupa_cheie[k] = next((p for p in profile.gaseste(
                self.elemente, fara=set(range(len(self.elemente))) - set(k))[0] if p.cheie == k), None)
        return self._dupa_cheie.get(k)

    def fara(self, sterse):
        """Schita fara elementele sterse (si fara dublurile lor)."""
        k = frozenset(sterse or ())
        if not k:
            return self
        if k not in self._fara:
            self._fara = {k: Schita(self.elemente, self.info, k, self.puncte)}
        return self._fara[k]

    def limite(self):
        P = np.vstack(self.puncte)
        return P.min(axis=0), P.max(axis=0)

    def deschise(self):
        """Numarul elementelor de contur care nu fac parte din niciun profil inchis."""
        return sum(1 for i, e in enumerate(self.elemente) if not e.get("aux") and i not in self.in_profile
                   and i not in self.sterse)


class _Tine(dict):
    """Rezultate tinute minte; peste limita pleaca cele nefolosite de cel mai mult timp (nu toate odata, altfel o piesa
    mare s-ar recalcula mereu de la zero)."""

    def __init__(self, limita):
        super().__init__()
        self.limita = limita

    def __getitem__(self, k):
        v = self.pop(k)
        super().__setitem__(k, v)
        return v

    def __setitem__(self, k, v):
        self.pop(k, None)
        while len(self) >= self.limita:
            del self[next(iter(self))]
        super().__setitem__(k, v)


class Document:
    def __init__(self):
        self.ops, self.cale, self.modificat = [], None, False
        self.fise = {}                           # datele din indicatorul desenului tehnic, pe corp ("0" = toata piesa)
        self._undo, self._redo = [], []
        self._solide, self._uniri, self._montaje, self._unelte = _Tine(1000), _Tine(1000), _Tine(300), _Tine(4000)
        self._taieri, self._muchii, self._puncte, self._stari = _Tine(1500), _Tine(60), _Tine(300), _Tine(24)

    # -------------------------------------------------- operatii
    def op(self, oid):
        """Operatia; pentru un element de copie ("7:3") operatia originala (3)."""
        if isinstance(oid, str):
            oid = int(oid.split(":")[-1])
        return next((o for o in self.ops if o["id"] == oid), None)

    def _id(self):
        ids = [o["id"] for st in (*self._undo, *self._redo, self.ops) for o in st]
        return max(ids, default=0) + 1

    def nume(self, oid):
        """Numele pentru utilizator; "Copie 2 / Extrude 1" la elementele copiilor."""
        return " / ".join(self.op(int(k))["nume"] for k in str(oid).split(":")) if self.op(oid) else "?"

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
        return self.extrude_multe([dict(schita_id=schita_id, profil=list(cheie), dist=dist, sens=sens, baza=baza,
                                        uneste=uneste)])[0]

    def extrude_multe(self, date):
        """Cate o extrudare de fiecare forma, un singur pas de anulat; date = lista de operatii (dictionare)."""
        return self._pune_multe([dict(d, tip="extrude", vizibil=True, dist=float(d["dist"]),
                                      baza=dict(d.get("baza") or {"tip": "schita"})) for d in date], "Extrude")

    def revolve(self, date):
        """La fel, corpuri de rotatie."""
        return self._pune_multe([{"unghi": 360.0, "sens": "+", "uneste": False, **d, "tip": "revolve", "vizibil": True}
                                 for d in date], "Revolve")

    def _pune_multe(self, ops, nume):
        for o in ops:                            # intai se verifica, apoi intra in arbore
            self.calculeaza(o)
        self._inainte()
        grup = {"grup": self._id()} if len(ops) > 1 else {}
        for o in ops:
            o.update(id=self._id(), nume=self._nume(nume), **grup)
            self.ops.append(o)
        return ops

    def grup(self, oid):
        """Operatiile facute odata cu oid (si oid)."""
        x = self.op(oid)
        g = x.get("grup")
        return [o for o in self.ops if o["tip"] == x["tip"] and o.get("grup") == g and g is not None]

    def modifica_extrude(self, oid, comune, **d):
        """Schimba extrudarea oid cu d si, la cele facute odata cu ea, numai valorile din `comune`."""
        noi = [dict(o, **(d if o["id"] == oid else comune)) for o in self.grup(oid) or [self.op(oid)]]
        for o in noi:
            self.calculeaza(o)
        self._inainte()
        for o in noi:
            self.op(o["id"]).update(o)
        self._reface_2d()

    def modifica(self, oid, **val):
        o = self.op(oid)
        if all(o.get(k) == v for k, v in val.items()):
            return
        nou = dict(o, **val)
        if set(val) - {"nume", "vizibil", "culoare", "sterse"}:
            if o["tip"] in ("extrude", "revolve"):
                self.calculeaza(nou)
            elif o["tip"] in ("gol", "axe", "text", "muta"):
                self._verifica(nou, oid)
        self._inainte()
        self.op(oid).update(val)
        self._reface_2d({oid} if "schita" in val else ())

    def vizibil(self, oid, da):
        """Se aplica intregului corp. Afisarea nu este o modificare a piesei: nu intra in Anuleaza."""
        c = self.corp_al(oid)
        for k in (self._ops_corp(c) if c else [oid]):
            o = self.op(k)
            if o["vizibil"] != da:
                o["vizibil"] = da
                self.modificat = True

    def coloreaza(self, oid, culoare):
        """Culoarea intregului corp ("#rrggbb" sau None = cea obisnuita)."""
        m = self._ops_corp(self.corp_al(oid))
        if all(self.op(k).get("culoare") == culoare for k in m):
            return
        self._inainte()
        for k in m:                             # pe toate, ca sa ramana si daca se sterge prima extrudare
            self.op(k)["culoare"] = culoare

    def dependente(self, oid):
        """Operatiile care nu pot exista fara oid: folosesc desenul lui sau stau pe o suprafata a lui."""
        jos, n = {oid}, 0
        while len(jos) != n:                    # un desen poate sta si intr-un plan facut dupa el
            n = len(jos)
            self._leaga(jos)
        return [o for o in self.ops if o["id"] in jos and o["id"] != oid]

    def _leaga(self, jos):
        for o in self.ops:
            s = o.get("sursa")
            r = [g[k]["op"] for g in o.get("reguli", ()) for k in "ab"]
            r += [(x or {}).get("op") for x in (o.get("punct"), o.get("pct"), (o.get("pus") or {}).get("pct"))]
            r += [cote.op_ref(o[k]) for k in "ab" if o["tip"] == "cota"]
            ax = o.get("ax") or {}
            if o["tip"] == "muta":
                r += [(x or {}).get("op") for x in (o["a"], (o["b"] or {}).get("pct"), o["fata"])]
                r += [x.get(k, {}).get("op") for x, k in ((o["axa"], "m"), (o["prin"], "pct")) if isinstance(x, dict)]
            r += [ax.get("op")] + [(ax.get(k) or {}).get("op") for k in "mab"]
            r += [o["plan"]] if isinstance(o.get("plan"), int) else []
            b = o.get("baza")                    # la un plan este numele planului standard
            r += [o.get("corp"), o.get("cu"), o.get("schita_id"), o.get("din"), b.get("op") if isinstance(b, dict) else None,
                  s["op"] if isinstance(s, dict) else s]
            if {int(k) for x in r if x is not None for k in str(x).split(":")} & jos:
                jos.add(o["id"])

    def sterge(self, oid):
        self._inainte()
        jos = {oid} | {o["id"] for o in self.dependente(oid)}
        self.ops = [o for o in self.ops if o["id"] not in jos]
        self._reface_2d()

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
    def plan(self, o):
        if "din" in o:                          # copia 2D sta in planul desenului ei
            return self.plan(self.op(o["din"]))
        return self.plan_ref(o["plan"]).cu(o["cota"], o["dx"], o["dy"])

    def plan_ref(self, ref):
        """Planul standard sau cel facut in program (id-ul operatiei lui)."""
        if isinstance(ref, str):
            return solid.Plan(ref)
        o = self.op(ref)
        if o is None or o["tip"] != "plan":
            raise solid.EroareSolid("Planul folosit nu mai exista.")
        return solid.Plan.facut(o)

    def schita(self, o):
        """Desenul unui import / al unei copii 2D, fara elementele sterse."""
        return o["schita"].fara({*(o.get("sterse") or ()), *(o.get("taiate") or ())})

    def profil(self, o, st=None):
        """-> (operatia desenului, profilul). La golurile pornite din muchia altui gol, profilul acelei muchii."""
        if o.get("pus"):
            return PLAN0, self._cerc(o["diam"] / 2)
        if o.get("sursa"):
            st = st or self.stare(o.get("id"))["st"]
            g = st.get(o["sursa"]["op"])
            if not g or o["sursa"]["la"] not in g["p"]:
                raise solid.EroareSolid("Muchia golului folosit nu mai exista.")
            return g["s"], g["p"][o["sursa"]["la"]]
        s = self.op(o["schita_id"])
        p = s and s["schita"].profil(o["profil"])
        if not p:
            raise solid.EroareSolid("Profilul operatiei nu mai exista in desen.")
        return s, p

    def calculeaza(self, o, st=None):
        """Corpul unei operatii Extrude sau Revolve, inainte de montaje (pastrat pana se schimba datele lui)."""
        s, p = self.profil(o)
        if o.get("tip") == "revolve":
            r = self.rotirea(o, st)
            k = (s["schita"], p.cheie, r.cheie)
            if k not in self._solide:
                self._solide[k] = solid.revolve(p, r.pl, r.p, r.d, r.u[0], abs(r.u[1] - r.u[0]))
            return self._solide[k]
        d = self.baza_dist(o, st)
        pl = self.plan(s)
        k = (s["schita"], p.cheie, pl.cheie, d, o["dist"], o["sens"])
        if k not in self._solide:
            self._solide[k] = solid.extrude(p, pl.mutat(d), o["dist"], o["sens"])
        return self._solide[k]

    def volum(self, o):
        """Volumul unei extrudari sau al unui corp de rotatie, exact din aria profilului."""
        p = self.profil(o)[1]
        if o.get("tip") == "revolve":
            return self.rotirea(o).raza * p.arie * math.radians(o["unghi"])
        return p.arie * o["dist"]

    # ---- axa de rotatie
    def axa(self, o, st):
        """Axa operatiei Revolve, in spatiu -> (un punct, directia unitara, textul)."""
        a, s = o["ax"], self.op(o["schita_id"])
        if a["tip"] == "plan":
            pl = self.plan_ref(self.plan(s).ref)
            q, v, t = pl.o, (pl.x, pl.y)[a["dir"]], f"axa {pl.axe[a['dir']]} a planului {pl.nume}"
        elif a["tip"] == "linie":
            d = self.op(a["op"])
            e = d and "schita" in d and a["el"] < len(d["schita"].elemente) and d["schita"].elemente[a["el"]]
            if not e or e["t"] != "L":
                raise solid.EroareSolid("Linia aleasa ca axa nu mai exista.")
            if d is s and a["el"] in o["profil"]:         # exact latura profilului, cu capetele ei unite
                p = self.profil(o)[1]
                e = p.lant[p.idx.index(a["el"])]
            q, r = self.plan(d).p3([e["a"], e["b"]])
            v, t = r - q, f"o linie din {d['nume']}"
        elif a["tip"] == "muchie":
            e = self.element(a["m"], st)
            q, v, t = e["linie"][0], e["linie"][-1] - e["linie"][0], f"o muchie de la {self.nume(a['m']['op'])}"
        elif a["tip"] == "axe":
            if a["op"] not in st:
                raise solid.EroareSolid("Axele alese nu mai exista.")
            pl = self.plan_ref(self.op(a["op"])["plan"])
            q, v = st[a["op"]]["p0"], (pl.x, pl.y)[a["dir"]]
            t = f"{self.nume(a['op'])}, paralela cu {pl.axe[a['dir']]}"
        else:
            q, r = (self.punct(a[k], st).p for k in "ab")
            v, t = r - q, "prin doua puncte"
        L = float(np.linalg.norm(v))
        if L < 1e-6:
            raise solid.EroareSolid("Axa trebuie sa treaca prin doua puncte diferite.")
        return np.array(q, float), v / L, t

    def rotirea(self, o, st=None):
        """Datele rotirii, inainte de montaje: axa (p, d), w = de la axa spre profil, u = unghiurile de la inceput si de la
        sfarsit [grade], de la w spre normala planului; p2, d2, w2 = aceleasi in desen; raza = a centrului de greutate."""
        s, p = self.profil(o)
        if not 0 < o["unghi"] <= 360:
            raise solid.EroareSolid("Unghiul trebuie sa fie intre 0 si 360 de grade.")
        if o.get("ax") is None:
            raise solid.EroareSolid("Alegeti axa.")
        q, v, _t = self.axa(o, st if st is not None else self.stare(o.get("id"))["st"])
        pl = self.plan(s)
        if abs(v @ pl.n) > 1e-7 or abs((q - pl.o) @ pl.n) > 1e-4:
            raise solid.EroareSolid("Axa trebuie sa fie in planul desenului.")
        p2, d2 = np.array(pl.p2(q)), np.array([v @ pl.x, v @ pl.y])
        w2 = np.array([-d2[1], d2[0]])
        raza = float((np.array(profile.moment(p)) / p.arie - p2) @ w2)
        if raza < 0:
            w2, raza = -w2, -raza
        d2 = np.array([w2[1], -w2[0]])           # asa, rotirea pozitiva pleaca spre normala planului
        M = np.eye(4)
        M[:2, :2], M[:2, 3] = np.vstack([d2, w2]), [-d2 @ p2, -w2 @ p2]
        jos = float(profile.cutie([profile.mutat(e, M) for e in p.lant])[0][1])
        if jos < -profile.TOL:
            raise solid.EroareSolid("Axa trece prin profil. Profilul trebuie sa fie de o singura parte a ei (o poate atinge).")
        if jos < 1e-4:                           # capetele liniilor se leaga cu toleranta: profilul atinge exact axa
            p2, raza = p2 + w2 * jos, raza - jos
        u = {"+": (0.0, o["unghi"]), "-": (-o["unghi"], 0.0), "=": (-o["unghi"] / 2, o["unghi"] / 2)}[o["sens"]]
        d, w = pl.x * d2[0] + pl.y * d2[1], pl.x * w2[0] + pl.y * w2[1]
        q = pl.p3([p2])[0]
        return SimpleNamespace(pl=pl, p=q, d=d, w=w, u=u, p2=p2, d2=d2, w2=w2, raza=raza, plin=o["unghi"] >= 360,
                               cheie=(pl.cheie, *np.round(np.concatenate([q, d]), 10).tolist(), *u))

    def _geo_rev(self, oid, st):
        """Ca `_geo`, pentru un corp de rotatie: locul punctelor din profil la un unghi dat."""
        r, T, p = st[oid]["rev"], st[oid]["T"], st[oid]["p"]["start"]
        sr = lambda P: ((np.asarray(P, float).reshape(-1, 2) - r.p2) @ r.d2, (np.asarray(P, float).reshape(-1, 2) - r.p2) @ r.w2)

        def pct(P, u):
            (s, h), a = sr(P), np.radians(np.asarray(u, float)).reshape(-1, 1)
            Q = r.p + s[:, None] * r.d + h[:, None] * (np.cos(a) * r.w + np.sin(a) * r.pl.n)
            return Q @ T[:3, :3].T + T[:3, 3]
        return SimpleNamespace(oid=oid, p=p, r=r, T=T, sr=sr, pct=pct, dir=lambda v: T[:3, :3] @ v,
                               el=dict(zip(p.idx, p.lant)), h={} if r.plin else dict(zip(("start", "sfarsit"), r.u)),
                               spre=lambda u: T[:3, :3] @ (r.pl.n * math.cos(math.radians(u)) - r.w * math.sin(math.radians(u))))

    def _fete_rev(self, oid, st):
        g = self._geo_rev(oid, st)
        out, m = [], sum(g.r.u) / 2
        c = g.p.poligon.representative_point().coords[0]
        for (la, u), s in zip(g.h.items(), (-1, 1)):
            out.append((la, g.pct([c], u)[0], g.spre(u) * s))
        for i, e in g.el.items():                # laturile perpendiculare pe axa fac discuri
            if e["t"] == "L":
                t = profile.tangenta(e)
                if abs(t @ g.r.d2) < 1e-9:
                    out.append((i, g.pct([profile.mijloc(e)], m)[0], g.dir(g.r.d) * float(np.sign(np.array([t[1], -t[0]]) @ g.r.d2))))
        return out

    def _departare_rev(self, oid, q, st):
        g = self._geo_rev(oid, st)
        r = g.r
        v = g.T[:3, :3].T @ (np.asarray(q) - g.T[:3, 3]) - r.p
        s, x, y = float(v @ r.d), float(v @ r.w), float(v @ r.pl.n)
        h = math.hypot(x, y)
        pt = shapely.Point(r.p2 + r.d2 * s + r.w2 * h)
        dl, inn = float(g.p.poligon.exterior.distance(pt)), g.p.poligon.contains(pt)
        if r.plin:
            return dl
        m = sum(r.u) / 2
        a = (math.degrees(math.atan2(y, x)) - m + 180) % 360 - 180         # de la mijlocul rotirii
        cap = abs(abs(a) - (r.u[1] - r.u[0]) / 2)
        cap = h * math.sin(math.radians(min(cap, 90.0)))
        afara = abs(a) > (r.u[1] - r.u[0]) / 2
        return math.hypot(cap, 0.0 if inn else dl) if afara else min(dl, cap) if inn else dl

    def _element_rev(self, g, tip, i, la):
        """Ca `_element`: cercurile facute de colturi, axa si, la capetele rotirii incomplete, laturile profilului."""
        e, ref = g.el[i], {"op": g.oid, "tip": tip, "el": i, "la": la}
        d = g.dir(g.r.d)
        cap = profile.capete(e)
        if tip == "axa":
            s = g.sr(g.p.pts)[0]
            ln = g.pct([g.r.p2 + g.r.d2 * s.min(), g.r.p2 + g.r.d2 * s.max()], 0.0)
            raza = g.sr(cap)[1] if e["t"] == "L" else (0.0, 1.0)     # numai suprafata cilindrica are o raza
            return dict(ref=ref, tip=tip, p=ln.mean(axis=0), d=d, linie=ln, text="axa de rotatie",
                        r=float(raza[0]) if abs(raza[0] - raza[1]) < 1e-6 else None)
        if la == "rot":
            s, h = (float(v[0]) for v in g.sr([cap[0]]))
            u = np.linspace(*(g.r.u if not g.r.plin else (0.0, 360.0)), 73)
            return dict(ref=ref, tip=tip, p=g.pct([g.r.p2 + g.r.d2 * s], 0.0)[0], d=d, linie=g.pct(np.repeat([cap[0]], len(u), axis=0), u),
                        r=h, text=f"{montaj.NUME_EL[tip]} Ø{profile.nr(2 * h)}")
        u = g.h[la]
        if tip == "cerc":
            t = ("Ø" + profile.nr(2 * e["r"])) if e["t"] == "C" else ("R" + profile.nr(e["r"]))
            return dict(ref=ref, tip=tip, p=g.pct([e["c"]], u)[0], d=g.spre(u), linie=g.pct(profile.puncte(e), u),
                        r=e["r"], text=f"{montaj.NUME_EL[tip]} {t}")
        if tip == "punct":
            return dict(ref=ref, tip=tip, p=g.pct([cap[0]], u)[0], d=None, linie=None, text="varf")
        ln = g.pct([e["a"], e["b"]], u)
        L = float(np.linalg.norm(ln[1] - ln[0]))
        return dict(ref=ref, tip=tip, p=ln.mean(axis=0), d=(ln[1] - ln[0]) / L, linie=ln, text=f"muchie {profile.nr(L)} mm")

    def _este_rev(self, g, tip, i, la):
        """Exista elementul acesta la corpul de rotatie?"""
        e = g.el.get(i)
        if e is None:
            return False
        if tip == "axa":
            return True
        if la == "rot":
            return tip == "cerc" and e["t"] != "C" and float(g.sr([profile.capete(e)[0]])[1][0]) > 1e-6
        return la in g.h and (e["t"] in "CA" if tip == "cerc" else e["t"] == "L" if tip == "muchie" else e["t"] != "C")

    def _elemente_rev(self, oid, st):
        g, out = self._geo_rev(oid, st), []
        for j, (i, e) in enumerate(zip(g.p.idx, g.p.lant)):
            colt = len(g.p.lant) > 1 and float(profile.tangenta(e) @ profile.tangenta(g.p.lant[j - 1], True)) < 0.9998
            for tip, la in [("cerc", "rot")] * colt + [(t, la) for la in g.h for t in ("cerc", "muchie") + ("punct",) * colt]:
                if self._este_rev(g, tip, i, la):
                    out.append(self._element_rev(g, tip, i, la))
        return out

    def volum_corp(self, c):
        """Volumul unui corp din `evalueaza` (unit sau nu)."""
        if len(c["membri"]) == 1:
            return self.volum(self.op(c["id"]))
        rational = any(e.get("W") for k in c["membri"] for e in (c["st"][k]["p"] or {"start": SimpleNamespace(lant=[])})
                       ["start"].lant)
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
            a = pl.axa[1]
            return float((b["cota"] - pl.o @ a) * (pl.n @ a))
        if st is None:
            st = self.stare(o.get("id"))["st"]
        if b["op"] not in st:
            raise solid.EroareSolid("Suprafata de baza nu mai exista.")
        if o.get("cu"):                         # desenul merge cu piesa montata: totul se socoteste la locul din desen
            inv = np.linalg.inv(self._cu(o, st))
            st = {**st, b["op"]: dict(st[b["op"]], T=inv @ st[b["op"]]["T"])}
        f = next((f for f in self.fete_op(b["op"], st) if f[0] == b["fata"]), None)
        if f is None:
            raise solid.EroareSolid("Suprafata de baza nu mai exista.")
        if abs(f[2] @ pl.n) < 1 - 1e-9:
            raise solid.EroareSolid("Suprafata de baza nu este paralela cu planul desenului.")
        return round(float((f[1] - pl.o) @ pl.n), 9)

    @staticmethod
    def _cu(o, st):
        """Unde a dus montajul piesa cu care merge golul."""
        if not o.get("cu"):
            return np.eye(4)
        if o["cu"] not in st:
            raise solid.EroareSolid("Piesa in care se face golul nu mai exista.")
        return st[o["cu"]]["T"]

    @staticmethod
    def _inaltimi(o, d):
        """Capetele extrudarii fata de planul desenului: (start, sfarsit)."""
        h = o["dist"]
        return {"+": (d, d + h), "-": (d, d - h), "=": (d - h / 2, d + h / 2)}[o["sens"]]

    @staticmethod
    def _ops_corp(corp):
        """Operatiile din arbore ale unui corp."""
        return [k for k in corp["membri"] if isinstance(k, int)]

    @staticmethod
    def _cu_geometrie(corp):
        """Membrii cu geometrie proprie, fara operatia de proba (nu te poti sprijini pe ce tocmai faci)."""
        return [k for k in corp["membri"] if corp["st"][k]["p"] and k not in corp.get("proba", ())]

    def _geo(self, oid, st):
        """Geometria unei extrudari, a unui gol sau a unui desen, in pozitia din starea st."""
        g = st[oid]
        s, T = g["s"], g["T"]
        if "schita" in g["op"]:                  # cercurile si liniile desenului 2D pot fi loc de montaj
            sc = self.schita(s)
            i = [k for k, e in enumerate(sc.elemente) if not e.get("aux") and k not in sc.sterse]
            p = {"start": SimpleNamespace(idx=i, lant=[sc.elemente[k] for k in i])}
        else:
            p = g["p"]
        pl = self.plan(s)
        gol = g["op"]["tip"] == "gol"
        h, hc, k, salt = g["h"], g.get("hc", 0.0), g.get("k", 0.0), g.get("salt", 0.0)
        return SimpleNamespace(
            oid=oid, p=p["start"], pl=pl, T=T, h=h, gol=gol, k=k, umar=bool(salt),
            el={la: dict(zip(q.idx, q.lant)) for la, q in p.items()},
            infundat=not gol or not g["strapuns"],
            # cat s-a departat peretele la inaltimea x; sub lamaj peretele este mai aproape cu `salt`
            largire=lambda x: k * max(abs(x - h["start"]) - hc, 0.0) + (salt if abs(x - h["start"]) > hc + 1e-6 else 0),
            pct=lambda P, h: (pl.p3(P) + pl.n * h) @ T[:3, :3].T + T[:3, 3],
            dir=lambda v: T[:3, :3] @ v)

    def fete_op(self, oid, st):
        """Suprafetele plane: [(numele din `baza`, un punct, normala spre exteriorul materialului)]."""
        if not st[oid]["p"]:
            return []
        if "rev" in st[oid]:
            return self._fete_rev(oid, st)
        g = self._geo(oid, st)
        a, b = g.h["start"], g.h["sfarsit"]
        sg = -1 if g.gol else 1                  # peretii golului privesc spre interiorul lui
        n = g.dir(g.pl.n) * (1 if b > a else -1) * sg
        o0 = [[0.0, 0.0]]
        out = [] if g.gol else [("start", g.pct(o0, a)[0], -n)]
        if g.infundat:
            out.append(("sfarsit", g.pct(o0, b)[0], n))
        if g.umar:                               # fundul lamajului
            out.append(("mijloc", g.pct(o0, g.h["mijloc"])[0], n))
        for i, e in g.el["start"].items():
            if e["t"] == "L" and not g.k:
                t = profile.tangenta(e)
                out.append((i, g.pct([e["a"]], (a + b) / 2)[0], g.dir(g.pl.x * t[1] - g.pl.y * t[0]) * sg))
        return out

    def _departare(self, oid, q, st):
        """Cat de departe este punctul 3D q de suprafata extrudarii sau a golului."""
        if "rev" in st[oid]:
            return self._departare_rev(oid, q, st)
        g = self._geo(oid, st)
        q = g.T[:3, :3].T @ (np.asarray(q) - g.T[:3, 3])
        h = float((q - g.pl.o) @ g.pl.n)
        a, b = sorted((g.h["start"], g.h["sfarsit"]))
        pt = shapely.Point(g.pl.p2(q))
        dl = float(g.p.poligon.exterior.distance(pt))
        inn = g.p.poligon.contains(pt)
        perete = abs((-dl if inn else dl) - g.largire(min(max(h, a), b)))
        lat = float(np.hypot(perete, max(a - h, h - b, 0.0)))
        capete = ([] if g.gol else [g.h["start"]]) + ([g.h["sfarsit"]] if g.infundat else []) + (
            [g.h["mijloc"]] if g.umar else [])
        if not capete:
            return lat
        return min(lat, float(np.hypot(min(abs(h - c) for c in capete), 0.0 if inn else dl)))

    def op_la(self, corp, q):
        """Extrudarea din corp careia ii apartine punctul q de pe suprafata."""
        return min(self._cu_geometrie(corp), key=lambda k: self._departare(k, q, corp["st"]))

    def refera(self, corp, q, n):
        """Suprafata plana aleasa in vedere (punctul q, normala n) -> `baza` parametrica sau None."""
        gasit = []
        for k in self._cu_geometrie(corp):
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
        e = (g.el.get(la) or g.el["start"])[i]
        ref = {"op": g.oid, "tip": tip, "el": i, "la": la}
        n = g.dir(g.pl.n)
        cap = e["c"] if e["t"] == "C" else e["P"][0] if e["t"] == "S" else e["a"]
        if tip in ("cerc", "axa"):
            r = ("Ø" + profile.nr(2 * e["r"])) if e["t"] == "C" else ("R" + profile.nr(e["r"]))
            h = g.h[la] if tip == "cerc" else (g.h["start"] + g.h["sfarsit"]) / 2
            p = g.pct([e["c"]], h)[0]
            ln = g.pct(profile.puncte(e), h) if tip == "cerc" else \
                np.vstack([g.pct([e["c"]], g.h[k]) for k in ("start", "sfarsit")])
            return dict(ref=ref, tip=tip, p=p, d=n, linie=ln, r=None if g.k and tip == "axa" else e["r"],
                        text=f"{montaj.NUME_EL[tip]} {r}")
        if tip == "punct":
            return dict(ref=ref, tip=tip, p=g.pct([cap], g.h[la])[0], d=None, linie=None, text="varf")
        if la == "varf":
            f = g.el["sfarsit"][i]
            ln = np.vstack([g.pct([cap], g.h["start"]), g.pct([f["a"] if f["t"] != "S" else f["P"][0]], g.h["sfarsit"])])
            d = (ln[1] - ln[0]) / np.linalg.norm(ln[1] - ln[0]) if g.k else n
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
        elif "rev" in st[ref["op"]]:
            g = self._geo_rev(ref["op"], st)
            if self._este_rev(g, ref["tip"], ref["el"], ref["la"]):
                return self._element_rev(g, ref["tip"], ref["el"], ref["la"])
        else:
            g = self._geo(ref["op"], st)
            e = g.el["start"].get(ref["el"]) if ref["la"] in (*g.h, "varf", "") else None
            if ref["el"] not in (g.el.get(ref["la"]) or g.el["sfarsit"]):
                e = None
            if e and (ref["tip"] not in ("cerc", "axa") or e["t"] in "CA") and \
                    (ref["tip"] != "muchie" or ref["la"] == "varf" or e["t"] == "L"):
                return self._element(g, ref["tip"], ref["el"], ref["la"])
        raise solid.EroareSolid("Un element folosit la montaj nu mai exista in profil.")

    def elemente(self, corp):
        """Cercurile, muchiile si varfurile care exista pe corp, de ales pentru montaj."""
        out = []
        for k in self._cu_geometrie(corp):
            if "rev" in corp["st"][k]:
                out += self._elemente_rev(k, corp["st"])
                continue
            g = self._geo(k, corp["st"])
            for j, (i, e) in enumerate(zip(g.p.idx, g.p.lant)):
                colt = len(g.p.lant) > 1 and \
                    float(profile.tangenta(e) @ profile.tangenta(g.p.lant[j - 1], True)) < 0.9998
                for la in g.h:
                    if i not in g.el[la]:        # latura mica stinsa de peretele inclinat
                        continue
                    if e["t"] in "CA":
                        out.append(self._element(g, "cerc", i, la))
                    elif e["t"] == "L":
                        out.append(self._element(g, "muchie", i, la))
                    if colt:                     # racordarile tangente nu au colt adevarat
                        out.append(self._element(g, "punct", i, la))
                if colt and i in g.el["sfarsit"]:
                    out.append(self._element(g, "muchie", i, "varf"))
        da = self._pe_corp(corp["forma"], [e["p"][None, :] if e["linie"] is None else e["linie"] for e in out])
        return [e for e, d in zip(out, da) if d]

    # ---- punctele importante: centre, mijlocuri, capete
    @staticmethod
    def _puncte_el(e):
        """[(felul, punctul 2D, textul)] ale unui element de desen."""
        out = []
        if e["t"] in "CA":
            out.append(("centru", e["c"], ("centru Ø" + profile.nr(2 * e["r"])) if e["t"] == "C" else
                        "centru R" + profile.nr(e["r"])))
        if e["t"] != "C":
            a, b = profile.capete(e)
            if math.dist(a, b) > profile.TOL:
                out += [("mijloc", profile.mijloc(e), "mijloc"), ("capat", a, "capat"), ("capat2", b, "capat")]
        return out

    def puncte_desen(self, oid):
        """Punctele importante ale unui desen: [{"ref", "fel", "p", "text", "el"}]."""
        o = self.op(oid)
        sc, pl, out = self.schita(o), self.plan(o), []
        for i, e in enumerate(sc.elemente):
            if e.get("aux") or i in sc.sterse or i in sc.copii:
                continue
            for fel, q, text in self._puncte_el(e):
                out.append(dict(ref={"op": oid, "el": i, "la": "", "pct": fel}, fel=fel.rstrip("2"), p=pl.p3([q])[0],
                                text=text, el=i))
        return out

    def puncte_corp(self, corp, elemente=None, toate=False):
        """Punctele importante de pe muchiile unui corp; elemente = cele date de `elemente(corp)`; toate = si cele care nu mai
        sunt pe corp (verificarea lor costa)."""
        out = []
        for e in self.elemente(corp) if elemente is None else elemente:
            r = e["ref"]
            fel = {"cerc": "centru", "muchie": "mijloc", "punct": "capat"}.get(e["tip"])
            if fel:
                text = e["text"].replace("cerc", "centru") if fel == "centru" else fel
                out.append(dict(ref={"op": r["op"], "el": r["el"], "la": r["la"], "pct": fel}, fel=fel, p=e["p"], text=text,
                                el=None))
                if fel == "centru" and r["la"] != "rot":     # si mijlocul arcelor
                    st = corp["st"]
                    x = self._geo_rev(r["op"], st).el[r["el"]] if "rev" in st[r["op"]] else \
                        self._geo(r["op"], st).el[r["la"]][r["el"]]
                    if x["t"] == "A":
                        ref = dict(out[-1]["ref"], pct="mijloc")
                        out.append(dict(ref=ref, fel="mijloc", p=self.punct(ref, corp["st"]).p, text="mijloc", el=None))
        # din muchiile taiate de goluri sau de uniri raman numai punctele care mai exista
        if toate:
            return out
        da = self._pe_corp(corp["forma"], [q["p"][None, :] for q in out])
        return [q for q, d in zip(out, da) if d or q["fel"] == "centru"]

    def punct(self, ref, st):
        """Un punct important, in pozitia din starea st -> p (3D), plan (numele), n (normala lui), text."""
        o = self.op(ref["op"])
        if o is None or ref["op"] not in st:
            raise solid.EroareSolid("Punctul folosit nu mai exista.")
        if ref["pct"] == "axe":
            g = st[ref["op"]]
            return SimpleNamespace(p=g["p0"], plan=o["plan"], n=self.plan_ref(o["plan"]).n, text=o["nume"])
        if "schita" in o:
            e, pl = o["schita"].elemente, self.plan(o)
            q = next((x for x in self._puncte_el(e[ref["el"]]) if x[0] == ref["pct"]), None) \
                if ref["el"] < len(e) else None
            if q:
                return SimpleNamespace(p=pl.p3([q[1]])[0], plan=pl.ref, n=pl.n, text=q[2])
        elif "rev" in st[ref["op"]]:
            g = self._geo_rev(ref["op"], st)
            tip = {"centru": "cerc", "capat": "punct"}.get(ref["pct"], "muchie")
            e = g.el.get(ref["el"])
            if ref["pct"] == "mijloc" and e and e["t"] == "A":
                tip = "cerc"
            if self._este_rev(g, tip, ref["el"], ref["la"]):
                q = self._element_rev(g, tip, ref["el"], ref["la"])
                p = g.pct([profile.mijloc(e)], g.h[ref["la"]])[0] if ref["pct"] == "mijloc" else q["p"]
                # planul in care sta: cel al cercului, sau cel standard mai apropiat
                n = q["d"] if q["d"] is not None and tip == "cerc" else g.spre(g.h.get(ref["la"], 0.0))
                plan = g.r.pl.ref if abs(n @ g.r.pl.n) > 1 - 1e-9 else ("YZ", "XZ", "XY")[int(np.argmax(np.abs(n)))]
                return SimpleNamespace(p=p, plan=plan, n=n, text=q["text"].replace("cerc", "centru") if ref["pct"] == "centru"
                                       else ref["pct"])
        elif st[ref["op"]]["p"]:
            g = self._geo(ref["op"], st)
            la = ("start", "sfarsit") if ref["la"] == "varf" else (ref["la"],)
            els = [g.el.get(k, {}).get(ref["el"]) for k in la]
            n = g.dir(g.pl.n)
            plan = g.pl.ref                      # planul in care sta acum forma; dupa un montaj, cel standard mai apropiat
            if not np.allclose(g.T[:3, :3], np.eye(3)):
                plan = ("YZ", "XZ", "XY")[int(np.argmax(np.abs(n)))]
            if all(els):
                if ref["la"] == "varf":          # mijlocul unei muchii in lungul extrudarii
                    P = [g.pct([e["c"] if e["t"] == "C" else profile.capete(e)[0]], g.h[k])[0] for e, k in zip(els, la)]
                    return SimpleNamespace(p=(P[0] + P[1]) / 2, plan=plan, n=n, text="mijloc")
                q = next((x for x in self._puncte_el(els[0]) if x[0] == ref["pct"]), None)
                if q:
                    return SimpleNamespace(p=g.pct([q[1]], g.h[la[0]])[0], plan=plan, n=n, text=q[2])
        raise solid.EroareSolid("Punctul folosit nu mai exista in forma lui.")

    def axe(self, ref, plan=None):
        """Doua axe prin punctul ales, paralele cu axele planului (lipsa = planul desenului de care tine punctul)."""
        plan = plan or self.punct(ref, self.stare()["st"]).plan
        o = next((o for o in self.ops if o["tip"] == "axe" and o["punct"] == ref and o["plan"] == plan), None)
        if o is None:
            o = dict(tip="axe", nume=self._nume("Axe"), vizibil=True, punct=dict(ref), plan=plan)
            self._verifica(o)
            self._pune(o)
        return o

    def contururi_gol(self, corp):
        """Muchiile inchise ale golurilor din corp, din care poate porni alt gol: elemente cu tip "contur"."""
        out = []
        for k in self._cu_geometrie(corp):
            if "rev" in corp["st"][k]:
                continue
            g = self._geo(k, corp["st"])
            if g.gol:
                for la, p in corp["st"][k]["p"].items():
                    out.append(dict(ref={"op": k, "la": la}, tip="contur", p=None, d=None, profil=p,
                                    linie=g.pct(p.pts, g.h[la]), text=p.descriere()))
        return [e for e, d in zip(out, self._pe_corp(corp["forma"], [e["linie"] for e in out])) if d]

    def _pe_corp(self, forma, lin):
        """Care dintre liniile date se afla (macar in parte) pe muchiile corpului: unirile si golurile sterg din ele."""
        if id(forma) not in self._muchii:
            L = solid.muchii(forma)
            self._muchii[id(forma)] = (L, np.array([P.min(axis=0) for P in L]) - 0.05,
                                       np.array([P.max(axis=0) for P in L]) + 0.05, forma)
        L, mic, mare, _tine = self._muchii[id(forma)]

        def pe(q):                               # numai muchiile a caror cutie contine punctul
            for k in np.flatnonzero(((mic <= q) & (q <= mare)).all(axis=1)):
                A, D = L[k][:-1], np.diff(L[k], axis=0)
                t = np.clip(((q - A) * D).sum(1) / np.maximum((D * D).sum(1), 1e-18), 0, 1)
                if ((A + D * t[:, None] - q) ** 2).sum(1).min() < 0.05 ** 2:
                    return True
            return False
        out = []
        for P in lin:
            m = len(P)
            probe = P if m == 1 else [(P[i] + P[i + 1]) / 2 for i in sorted({(m - 1) // 2, (m - 1) // 5, m - 2})] \
                if m > 2 else [P[0] + (P[1] - P[0]) * f for f in (0.5, 0.13, 0.87)]
            out.append(any(pe(q) for q in probe))
        return out

    def elemente_schita(self, oid, st):
        """Cercurile, liniile si capetele lor dintr-un desen 2D, ca loc de montaj."""
        g, out = self._geo(oid, st), []
        for i, e in g.el["start"].items():
            if e["t"] in "CA":
                out.append(self._element(g, "cerc", i, "start"))
            elif e["t"] == "L":
                out += [self._element(g, "muchie", i, "start"), self._element(g, "punct", i, "start")]
        return out

    @staticmethod
    def _la_axa(g, q):
        """Punctul 3D fata de axa de rotatie: (in lungul ei, departarea)."""
        v = g.T[:3, :3].T @ (np.asarray(q) - g.T[:3, 3]) - g.r.p
        s = float(v @ g.r.d)
        return [s], [float(np.linalg.norm(v - g.r.d * s))]

    def axa_la(self, corp, q):
        """Suprafata cilindrica pe care se afla punctul q -> elementul "axa" sau None."""
        best = (0.6, None)                       # punctul vine de pe triunghiurile afisate, nu de pe cilindrul exact
        for k in self._cu_geometrie(corp):
            if "rev" in corp["st"][k]:
                g, d = self._geo_rev(k, corp["st"]), self._departare(k, q, corp["st"])
                if d < best[0]:                  # orice suprafata curba, in afara de discuri si capete
                    s, h = (float(v[0]) for v in self._la_axa(g, q))
                    pt = shapely.Point(g.r.p2 + g.r.d2 * s + g.r.w2 * h)
                    i, e = min(g.el.items(), key=lambda t: shapely.LineString(profile.puncte(t[1])).distance(pt))
                    if e["t"] != "L" or abs(profile.tangenta(e) @ g.r.d2) > 1e-9:
                        best = (d, self._element_rev(g, "axa", i, ""))
                continue
            g = self._geo(k, corp["st"])
            for i, e in g.el["start"].items():
                if e["t"] in "CA":
                    x = self._element(g, "axa", i, "")
                    v = q - x["p"]
                    h = float((g.T[:3, :3].T @ (q - g.T[:3, 3]) - g.pl.o) @ g.pl.n)
                    r = e["r"] + g.largire(h) * (1 if e["t"] == "C" or e["ccw"] else -1)
                    d = abs(float(np.linalg.norm(v - x["d"] * (v @ x["d"]))) - r)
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

    # ---- deplasarea unui corp
    DATE_MUTA = ("d", "a", "b", "axa", "prin", "unghi", "fata", "plan", "sens")

    def _mijloc(self, forma):
        k = ("mijloc", id(forma))
        if k not in self._taieri:
            self._taieri[k] = (sum(solid.cutie_exacta(forma)) / 2, forma)
        return self._taieri[k][0]

    def axa_mutarii(self, o, corp, st):
        """Axa de rotatie a operatiei `muta`: (punctul, directia)."""
        if isinstance(o["axa"], dict):
            e = self.element(o["axa"]["m"], st)
            return e["p"], e["d"]
        prin = o["prin"]
        p = np.zeros(3) if prin == "origine" else self._mijloc(corp["forma"]) if prin == "mijloc" else self.punct(prin["pct"], st).p
        return p, np.eye(3)[o["axa"]]

    def matrice_muta(self, o, corp, st):
        """Matricea (4 x 4) a operatiei `muta`."""
        M, mod = np.eye(4), o["mod"]
        if mod == "translatie":
            M[:3, 3] = o["d"]
        elif mod == "punct":
            if o["a"]["op"] not in corp["membri"]:
                raise solid.EroareSolid("Punctul ales nu mai este pe corpul mutat.")
            b = o["b"]
            M[:3, 3] = (self.punct(b["pct"], st).p if b.get("pct") else np.array(b["d"], float)) - self.punct(o["a"], st).p
        elif mod == "rotatie":
            M = solid.rotatie(*self.axa_mutarii(o, corp, st), o["unghi"])
        else:
            if o["fata"]["op"] not in corp["membri"]:
                raise solid.EroareSolid("Suprafata aleasa nu mai este pe corpul mutat.")
            f, pl, c = self.element(o["fata"], st), self.plan_ref(o["plan"]), self._mijloc(corp["forma"])
            t = -pl.n * o["sens"]                # suprafata priveste spre plan
            ax, cos = np.cross(f["d"], t), float(f["d"] @ t)
            s = float(np.linalg.norm(ax))
            if s > 1e-9:
                M = solid.rotatie(c, ax / s, math.degrees(math.atan2(s, cos)))
            elif cos < 0:                        # intoarsa pe dos, in jurul unei axe din plan
                M = solid.rotatie(c, pl.x, 180.0)
            p = M[:3, :3] @ f["p"] + M[:3, 3]
            M[:3, 3] += pl.n * float((pl.o - p) @ pl.n)
        M[np.abs(M) < 1e-13] = 0.0               # la 90 de grade cosinusul nu iese chiar 0
        return M

    def _deplaseaza(self, o, corpuri, st):
        corp = next((c for c in corpuri if o["corp"] in c["membri"]), None)
        if corp is None:
            raise solid.EroareSolid("Corpul mutat nu mai exista.")
        M = self.matrice_muta(o, corp, st)
        k = ("muta", id(corp["forma"]), M.tobytes())
        if k not in self._montaje:
            self._montaje[k] = (solid.mutat(corp["forma"], M), corp["forma"])
        corp["forma"] = self._montaje[k][0]
        for m in corp["membri"]:
            st[m] = dict(st[m], T=M @ st[m]["T"])

    def muta(self, corp, mod, **d):
        """Deplaseaza corpul din care face parte operatia `corp`; d = datele modului, vezi sus."""
        o = dict(dict.fromkeys(self.DATE_MUTA), tip="muta", vizibil=True, corp=corp, mod=mod, **d)
        self._verifica(o)
        return self._pune(dict(o, nume=self._nume("Rotatie" if mod == "rotatie" else "Deplasare")))

    # ---- corpurile
    def _uneste(self, a, b):
        k = (id(a), id(b))
        if k not in self._uniri:
            self._uniri[k] = (solid.uneste(a, b), a, b)      # a, b tinute in viata: id-urile raman unice
        return self._uniri[k][0]

    def stare(self, pana=None, proba=None):
        """Piesa dupa toate operatiile (sau numai cele dinaintea operatiei `pana`), plus operatia (operatiile) de `proba`.
        -> {"corpuri", "rele", "uniri", "st", "libere"}: corp = {"id": prima operatie, "forma", "membri", "st"};
        Rezultatul este tinut minte si dat tuturor: nu se modifica de cel care il primeste.
        rele = {op: mesaj}; uniri = {op: [corpurile cu care s-a unit]}; libere = {montaj: miscari ramase};
        st = {extrudare: {"d": distanta bazei, "T": unde a dus-o montajul (4 x 4)}}."""
        proba = [proba] if isinstance(proba, dict) else proba or []
        # id-urile raman unice cat timp operatiile si desenele sunt tinute in viata, langa rezultat
        cheie = (pana, repr([[(id(o), id(o.get("schita")))] + [x for x in o.items() if x[0] not in ("schita", "dxf")]
                             for o in self.ops]), repr(proba))
        if cheie not in self._stari:
            self._stari[cheie] = (self._stare(pana, proba), list(self.ops), [o.get("schita") for o in self.ops])
        return self._stari[cheie][0]

    def _stare(self, pana, proba):
        corpuri, rele, uniri, st, libere = [], {}, {}, {}, {}
        ops, masuri = [], []
        for o in self.ops:
            if o["id"] == pana:
                break
            if o["tip"] != "plan" or o["fel"] == "suprafata":
                (masuri if o["tip"] == "cota" else ops).append(o)
        ops += proba
        sir = 0                                  # pana unde s-au facut deja golurile, mai multe odata
        for i, o in enumerate(ops):
            if i < sir:
                continue
            try:
                if o["tip"] == "plan":
                    try:
                        self.asezare(o, st)
                    except solid.EroareSolid as e:
                        raise solid.EroareSolid(f"{e} Planul a ramas unde era.") from e
                    continue
                if o["tip"] == "muta":
                    self._deplaseaza(o, corpuri, st)
                    continue
                if o["tip"] == "montaj":
                    libere[o["id"]] = self._monteaza(o, corpuri, st)
                    continue
                if "schita" in o:
                    st[o["id"]] = dict(op=o, s=o, p=None, h={"start": 0.0}, T=np.eye(4))
                    continue
                if o["tip"] == "axe":
                    st[o["id"]] = dict(op=o, s=None, p=None, h={}, T=np.eye(4), p0=self.punct(o["punct"], st).p)
                    continue
                if o["tip"] == "gol":
                    sir = next((k for k in range(i, len(ops)) if ops[k]["tip"] != "gol"), len(ops))
                    if sir - i < 3 or not self._goleste_multe(ops[i:sir], corpuri, st, rele):
                        sir = 0
                        self._goleste(o, corpuri, st)
                    continue
                if o["tip"] == "text":
                    self._scrie(o, corpuri, st)
                    continue
                if o["tip"] == "copie3d":
                    nou = self._copie(o, corpuri, st)
                    if nou is None:              # copia unui gol: a intrat in corpul lui
                        continue
                else:
                    nou = {"id": o["id"], "forma": self.calculeaza(o, st), "membri": [o["id"]], "st": st}
                    s, p = self.profil(o)
                    a, b = self._inaltimi(o, self.baza_dist(o, st)) if o["tip"] == "extrude" else (0.0, 0.0)
                    st[o["id"]] = dict(op=o, s=s, p={"start": p, "sfarsit": p}, h={"start": a, "sfarsit": b},
                                       T=np.eye(4), **({} if o["tip"] == "extrude" else {"rev": self.rotirea(o, st)}))
                if o.get("uneste"):
                    corpuri, cu = self._adauga(corpuri, nou)
                    if cu:
                        uniri[o["id"]] = cu
                else:
                    corpuri.append(nou)
            except solid.EroareSolid as e:
                rele[o["id"]] = str(e)
        for o in masuri:                        # la urma: arata piesa asa cum a ramas
            try:
                st[o["id"]] = dict(op=o, s=None, p=None, h={}, T=np.eye(4), cota=self.masura(o, st))
            except solid.EroareSolid as e:
                rele[o["id"]] = str(e)
        if proba:
            for c in corpuri:
                c["proba"] = {o["id"] for o in proba}
        return dict(corpuri=corpuri, rele=rele, uniri=uniri, st=st, libere=libere)

    # ---- golurile
    def _adancime(self, forma, T, pl, sens):
        k = id(forma)
        if k not in self._puncte:
            self._puncte[k] = (solid.puncte(forma), solid.bombate(forma), forma)
        return solid.adancime(*self._puncte[k][:2], T, pl, sens)

    def _largit(self, p, d):
        k = (id(p), round(d, 10))
        if k not in self._unelte:
            try:
                self._unelte[k] = (profile.largit(p, d), p)
            except ValueError as e:
                raise solid.EroareSolid(str(e)) from None
        return self._unelte[k][0]

    def _trepte(self, p, d):
        k = (id(p), "trepte", round(d, 10))
        if k not in self._unelte:
            try:
                self._unelte[k] = (profile.trepte(p, d), p)
            except ValueError as e:
                raise solid.EroareSolid(str(e)) from None
        return self._unelte[k][0]

    def _in_arce(self, p):
        k = (id(p), "arce")
        if k not in self._unelte:
            try:
                self._unelte[k] = (profile.numai_arce(p), p)
            except ValueError as e:
                raise solid.EroareSolid(str(e)) from None
        return self._unelte[k][0]

    def _cu_raza(self, p, r):
        k = (id(p), "r", r)
        if k not in self._unelte:
            self._unelte[k] = (profile.Profil(p.idx, [dict(p.lant[0], r=r)]), p)
        return self._unelte[k][0]

    def _cerc(self, r):
        k = ("cerc", r)
        if k not in self._unelte:
            self._unelte[k] = (profile.Profil([0], [{"t": "C", "c": [0.0, 0.0], "r": r}]), None)
        return self._unelte[k][0]

    def loc_gaura(self, o, st, lipsa="Suprafata din care porneste gaura nu mai exista."):
        """Locul unei gauri puse direct pe corp: matricea care duce planul XY pe suprafata, cu Z in afara materialului."""
        f = next((f for f in self.fete_op(o["baza"]["op"], st) if f[0] == o["baza"]["fata"]), None) \
            if o["baza"]["op"] in st else None
        if f is None:
            raise solid.EroareSolid(lipsa)
        q = np.array(o["pus"]["d"], float)
        if o["pus"].get("pct"):
            q = q + self.punct(o["pus"]["pct"], st).p
        n = f[2]
        u = np.array([1.0, 0, 0]) if abs(n[2]) > 1 - 1e-9 else np.cross((0, 0, 1), n) / np.linalg.norm(n[:2])
        T = np.eye(4)
        T[:3, :3] = np.column_stack([u, np.cross(n, u), n])
        T[:3, 3] = q - n * float((q - f[1]) @ n)
        return T

    def loc_text(self, o, st):
        """Matricea care duce literele din planul XY pe suprafata lor."""
        return self.loc_gaura(o, st, "Suprafata pe care se scrie nu mai exista.") @ solid.rotatie((0, 0, 0), (0, 0, 1), o["unghi"])

    def prisme_text(self, o):
        """Literele ca volume, in planul XY."""
        k = ("text", o["litere"].nr, o["fel"], o["dist"])
        if k not in self._unelte:
            if not o["litere"].bucati:
                raise solid.EroareSolid("Scrieti textul.")
            self._unelte[k] = solid.prisme(o["litere"].profile, o["dist"], "+" if o["fel"] == "relief" else "-")
        return self._unelte[k]

    def text_la(self, corp, q):
        """Textul din corp ale carui litere contin punctul q de pe suprafata, sau None."""
        for k in corp["membri"]:
            s = corp["st"][k]
            if s["op"]["tip"] == "text":
                p = np.linalg.inv(s["T"]) @ (*q, 1.0)
                if abs(p[2]) <= s["op"]["dist"] + 0.01 and shapely.intersects_xy(s["op"]["litere"].poligon.buffer(0.02), p[0], p[1]):
                    return k
        return None

    def _scrie(self, o, corpuri, st):
        """Textul gravat sau in relief: intra in corpul lui."""
        corp = next((c for c in corpuri if o["corp"] in c["membri"]), None)
        if corp is None:
            raise solid.EroareSolid("Corpul pe care se scrie nu mai exista.")
        T, relief = self.loc_text(o, st), o["fel"] == "relief"
        kt = ("text", id(corp["forma"]), o["litere"].nr, relief, o["dist"], T.tobytes())
        if kt not in self._taieri:
            self._taieri[kt] = (solid.scris(corp["forma"], [solid.mutat(s, T) for s in self.prisme_text(o)], relief,
                                            o["litere"].arie * o["dist"]), corp["forma"], None)
        corp["forma"] = self._taieri[kt][0]
        corp["membri"] = corp["membri"] + [o["id"]]
        st[o["id"]] = dict(op=o, s=None, p=None, h={}, T=T)

    def fara_texte(self):
        """Aceeasi piesa, fara textele de pe ea: vederile desenului tehnic se fac mult mai iute, textele se deseneaza separat."""
        if not any(o["tip"] == "text" for o in self.ops):
            return self
        d = copy.copy(self)                      # rezultatele tinute minte raman comune
        d.ops = [o for o in self.ops if o["tip"] != "text"]
        return d

    def text(self, oid=None, **d):
        """Text nou pe un corp sau, cu oid, alte date pentru unul facut."""
        if oid is None:
            o = dict(d, tip="text", nume=self._nume("Text"), vizibil=True)
            self._verifica(o)
            return self._pune(o)
        self.modifica(oid, **d)
        return self.op(oid)

    def _pregateste(self, o, corpuri, st):
        """-> (corpul in care se face golul, starea golului)."""
        corp = next((c for c in corpuri if o["corp"] in c["membri"]), None)
        if corp is None:
            raise solid.EroareSolid("Corpul in care se face golul nu mai exista.")
        s, p = self.profil(o, st)
        if o.get("pus"):
            T, d = self.loc_gaura(o, st), 0.0
        elif o.get("sursa"):                       # porneste din muchia altui gol, oriunde l-a dus montajul
            g = st[o["sursa"]["op"]]
            T, d = g["T"], g["h"][o["sursa"]["la"]]
        else:
            d, T = self.baza_dist(o, st), self._cu(o, st)
        return corp, self._unealta_gol(o, s, p, d, T, corp["forma"])

    def _goleste(self, o, corpuri, st):
        """Scade golul din corpul lui si il trece in starea st."""
        corp, g = self._pregateste(o, corpuri, st)
        corp["forma"] = self._scade(corp["forma"], [g])
        st[o["id"]] = g
        corp["membri"] = corp["membri"] + [o["id"]]

    def _goleste_multe(self, sir, corpuri, st, rele):
        """Golurile consecutive, taiate odata din fiecare corp: mult mai iute decat pe rand, cu acelasi rezultat.
        -> False, fara sa schimbe nimic, daca golurile depind unul de altul si trebuie facute pe rand."""
        st1, rau = dict(st), {}
        cop = [dict(c) for c in corpuri]
        lucru = {}                               # corpul -> golurile lui
        for o in sir:
            try:
                corp, g = self._pregateste(o, cop, st1)
            except solid.EroareSolid as e:
                rau[o["id"]] = str(e)
                continue
            st1[o["id"]] = g
            corp["membri"] = corp["membri"] + [o["id"]]
            lucru.setdefault(corp["id"], []).append(g)
        for corp in cop:
            ramase, forma = lucru.get(corp["id"], []), corp["forma"]
            bune = []
            while ramase:
                # cel mai lung inceput taiat deja; altfel toate odata, iar daca nu se poate, unul singur
                n = next((n for n in range(len(ramase), 0, -1) if self._scazut(forma, ramase[:n])), 0)
                if not n:
                    n = len(ramase) if len(ramase) > 2 else 1
                    if n > 1 and not self._scade_lot(forma, ramase):
                        n = 1
                try:
                    forma = self._scade(forma, ramase[:n])
                    bune += ramase[:n]
                except solid.EroareSolid as e:   # n = 1
                    k = ramase[0]["op"]["id"]
                    rau[k] = str(e)
                    del st1[k]
                    corp["membri"] = [m for m in corp["membri"] if m != k]
                    if any(k in ((o.get("sursa") or {}).get("op"), (o.get("baza") or {}).get("op"), o["corp"]) for o in sir):
                        return False             # altele se sprijina pe golul care nu se poate face
                ramase = ramase[n:]
            # golurile strapunse s-au masurat pe corpul intreg: el trebuie sa fi ramas la fel de gros
            if any(g["strapuns"] and abs(self._adancime(corp["forma"], g["T"], self.plan(g["s"]), g["op"]["sens"]) -
                                         self._adancime(forma, g["T"], self.plan(g["s"]), g["op"]["sens"])) > 1e-7 for g in bune):
                return False
            corp["forma"] = forma
        for c, nou in zip(corpuri, cop):
            c.update(nou)
        st.update(st1)
        rele.update(rau)
        return True

    def _unealta_gol(self, o, s, p, d, T, forma):
        """Ce se scade din corpul `forma` si starea golului (vezi `stare`); p = forma golului, d = inaltimea de pornire."""
        baza = (p, d)
        fel, unghi = o["fel"], o.get("unghi") or 0.0
        if fel in gauri.NUMAI_CERC and p.lant[0]["t"] != "C":
            raise solid.EroareSolid("Gaura de stift sau de surub se face numai dintr-un cerc.")
        ps = None                                # gaura de sub lamaj
        if fel == "surub":
            var = o.get("surub") or "tarod"
            if var == "lamaj":
                if o["lamaj"] <= o["gaura"]:
                    raise solid.EroareSolid("Lamajul trebuie sa fie mai mare decat gaura de trecere.")
                ps = self._cu_raza(p, o["gaura"] / 2)
            p = self._cu_raza(p, {"tarod": gauri.FILETE[o["filet"]][1], "trecere": o.get("gaura"),
                                  "lamaj": o.get("lamaj")}[var] / 2)
        if fel in gauri.NUMAI_CERC:
            unghi = 0.0
        if unghi:
            p = self._in_arce(p)
        pl = self.plan(s).mutat(d)
        strapuns = fel in ("stanta", "stift") or o["dist"] is None
        sg = 1 if o["sens"] == "+" else -1
        h = self._adancime(forma, T, pl, o["sens"]) if strapuns else o["dist"]
        if h < 1e-6:
            raise solid.EroareSolid("Golul nu intalneste corpul in directia aleasa.")
        hc = 0.0
        if fel == "stanta":
            hc = o["drept"]
            if hc >= h - 1e-6:
                raise solid.EroareSolid(f"Portiunea dreapta trebuie sa fie mai mica decat grosimea ({profile.nr(h)} mm).")
        if ps:
            hc = o["lamaj_h"]
            if hc >= h - 1e-6:
                raise solid.EroareSolid(f"Lamajul trebuie sa fie mai putin adanc decat gaura ({profile.nr(h)} mm).")
        peste = 0.05 if strapuns else 0.0        # unealta iese putin din corp, ca sa nu ramana pelicula
        k = math.tan(math.radians(unghi))
        tr = self._trepte(p, k * (h - hc + peste)) if unghi else []
        pc = p                                   # forma la capatul golului
        if unghi:
            d0, _d1, p0, _p1 = next(t for t in tr if abs(t[1]) >= abs(k * (h - hc)) - 1e-9)
            pc = self._largit(p0, k * (h - hc) - d0)
        if ps:
            pc = ps
        cheie = (id(p), id(ps), pl.cheie, o["sens"], h, hc, unghi)
        if cheie not in self._unelte:
            u = []
            if hc or not unghi:
                u.append(solid.extrude(p, pl, hc if unghi or ps else h + peste, o["sens"]))
            if ps:
                u.append(solid.extrude(ps, pl, h + peste, o["sens"]))
            if unghi:
                u += [solid.con(p0, p1, pl.mutat(sg * (hc + d0 / k)), (d1 - d0) / k, o["sens"], unghi)
                      for d0, d1, p0, p1 in tr]
            self._unelte[cheie] = (u, p, ps)
        unelte = self._unelte[cheie][0]
        ph = {"start": (p, d), "sfarsit": (pc, d + sg * h)}
        if hc:
            ph["mijloc"] = (ps or p, d + sg * hc)
        if ps:
            ph["umar"] = (p, d + sg * hc)
        return dict(op=o, s=s, p={a: x[0] for a, x in ph.items()}, h={a: x[1] for a, x in ph.items()}, T=T,
                    unelte=unelte, strapuns=strapuns, hc=hc, k=k, baza=baza,
                    salt=ps.lant[0]["r"] - p.lant[0]["r"] if ps else 0.0)

    def _intalneste(self, g, T, forma):
        """Golul g, dus in locul T, da de materialul corpului? Se masoara pe lungimea golului original, ca o gaura sa nu
        treaca si in piesa pe care sta corpul gaurit."""
        k = ("intalneste", id(forma), id(g["unelte"]), T.tobytes())
        if k not in self._taieri:
            a, b = g["h"]["start"], g["h"]["sfarsit"]
            u = solid.mutat(solid.extrude(g["p"]["start"], self.plan(g["s"]).mutat(a), abs(b - a), "+" if b > a else "-"), T)
            x = solid.comun(u, forma)
            self._taieri[k] = (x is not None and solid.volum(x) > 1e-6 * g["p"]["start"].arie, forma, g["unelte"])
        return self._taieri[k][0]

    @staticmethod
    def _cheie_scade(forma, goluri):
        return (id(forma), *((id(g["unelte"]), g["T"].tobytes()) for g in goluri))

    def _scazut(self, forma, goluri):
        return (self._taieri.get(self._cheie_scade(forma, goluri)) or (None,))[0] is not None

    def _scade(self, forma, goluri):
        """Corpul fara golurile date (starile lor); refolosit cat nu se schimba."""
        k = self._cheie_scade(forma, goluri)
        if k not in self._taieri or self._taieri[k][0] is None:
            self._taieri[k] = (solid.scade(forma, [u for g in goluri for u in self.unelte(g)]), forma,
                               [g["unelte"] for g in goluri])
        return self._taieri[k][0]

    def _scade_lot(self, forma, goluri):
        """Taie toate golurile odata -> s-a putut? (fiecare trebuie sa scoata ceva, iar corpul sa ramana intreg)."""
        k = self._cheie_scade(forma, goluri)
        if k not in self._taieri:
            self._taieri[k] = (solid.scade_multe(forma, [self.unelte(g) for g in goluri]), forma, [g["unelte"] for g in goluri])
        return self._taieri[k][0] is not None

    def _verifica(self, o, pana=None):
        """Ridica EroareSolid daca operatia nu se poate face dupa cele dinaintea ei."""
        o = dict(o, id=o.get("id", -1))
        r = self.stare(pana, o)["rele"].get(o["id"])
        if r:
            raise solid.EroareSolid(r)

    def _pune(self, *ops):
        """Trece operatiile noi in arbore, ca un singur pas de anulat."""
        self._inainte()
        for o in ops:
            o["id"] = self._id()
            self.ops.append(o)
        return ops[0]

    @staticmethod
    def _nume_gol(d):
        if d.get("pus") and d["fel"] == "simplu":
            return "Gaura"
        return {"stift": "Stift", "stanta": "Stanta", "surub": {"trecere": "Trecere", "lamaj": "Lamaj"}.get(
            d.get("surub"), "Filet")}.get(d["fel"], "Gol")

    def modifica_gol(self, oid, **d):
        """Numele dat de program urmeaza felul golului; cel scris de utilizator ramane."""
        o = self.op(oid)
        vechi, nou = self._nume_gol(o), self._nume_gol(d)
        if vechi != nou and o["nume"].startswith(vechi + " ") and o["nume"][len(vechi) + 1:].isdigit():
            d["nume"] = self._nume(nou)
        self.modifica(oid, **d)

    def gol(self, **d):
        d.pop("id", None)
        o = dict(dict(tip="gol", nume=self._nume(self._nume_gol(d)), vizibil=True, dist=None, unghi=0.0, drept=0.0), **d)
        self._verifica(o)
        return self._pune(o)

    def gauri(self, date):
        """Mai multe gauri puse direct pe corpuri, un singur pas de anulat; date = lista de operatii (dictionare)."""
        ops = [dict(dict(tip="gol", vizibil=True, dist=None, unghi=0.0, drept=0.0), **d) for d in date]
        rele = self.stare(None, [dict(o, id=-1 - k) for k, o in enumerate(ops)])["rele"]
        for k in range(len(ops)):
            if -1 - k in rele:
                raise solid.EroareSolid((f"Gaura {k + 1}: " if len(ops) > 1 else "") + rele[-1 - k])
        self._inainte()
        grup = self._id()
        for o in ops:
            o.update(id=self._id(), nume=self._nume(self._nume_gol(o)), grup=grup)
            self.ops.append(o)
        return ops

    def modifica_gauri(self, oid, al_lui, toate=True, **d):
        """Felul si cotele (d) se schimba la toate golurile facute odata (sau numai la oid); al_lui = locul si forma,
        numai ale lui oid."""
        noi = []
        for o in self.grup(oid) if toate else [self.op(oid)]:
            o = dict(o, **d)
            if o["id"] == oid:
                o.update(al_lui)
            try:
                self._verifica(o, o["id"])
            except solid.EroareSolid as e:
                raise solid.EroareSolid(str(e) if o["id"] == oid else f"{o['nume']}: {e}") from e
            noi.append(o)
        self._inainte()
        for o in noi:
            v, nou = self.op(o["id"]), self._nume_gol(o)
            vechi = self._nume_gol(v)
            if vechi != nou and v["nume"].startswith(vechi + " ") and v["nume"][len(vechi) + 1:].isdigit():
                o["nume"] = self._nume(nou)
            v.update(o)
        self._reface_2d()

    def loc_gol(self, forma, pana, corpuri, sens=None):
        """De unde porneste un gol din forma data: {"corp", "sens", "baza"} sau None daca nu e in dreptul unui corp.
        Obisnuit porneste de pe fata cea mai de sus a corpului si coboara; sens = directia ceruta."""
        s = self.stare(pana)
        st = s["st"]
        if forma.get("sursa"):
            k, la = forma["sursa"]["op"], forma["sursa"]["la"]
            g = st[k]
            jos = la == "sfarsit" and g["strapuns"]          # de la capatul unei gauri strapunse se poate numai inapoi
            d = 1 if g["h"]["sfarsit"] > g["h"]["start"] else -1
            return dict(corp=k, sens=sens or ("+" if (d > 0) != jos else "-"))
        sc, p = self.profil(forma)
        pl, best = self.plan(sc), None
        sens = sens or "-"
        for c in s["corpuri"]:
            if c["id"] not in corpuri and not set(corpuri) & set(c["membri"]):
                continue
            # locul din desen si, la piesele montate facute din acelasi desen, locul unde le-a dus montajul
            ale = [k for k in self._ops_corp(c) if st[k]["s"] is sc and st[k]["op"]["tip"] in ("extrude", "revolve")]
            pe_loc = any(np.allclose(st[k]["T"], np.eye(4)) for k in ale)
            for cu in [None] + [k for k in ale if not np.allclose(st[k]["T"], np.eye(4))]:
                T = st[cu]["T"] if cu else np.eye(4)
                hi, lo = self._adancime(c["forma"], T, pl, "+"), -self._adancime(c["forma"], T, pl, "-")
                x = solid.comun(solid.mutat(solid.extrude(p, pl.mutat(lo - 1), hi - lo + 2, "+"), T), c["forma"])
                if x is None:
                    continue
                n = pl.n * (1 if sens == "-" else -1)
                v, o0 = T[:3, :3] @ n, T[:3, :3] @ pl.o + T[:3, 3]
                h = solid.departe(solid.puncte(x), solid.bombate(x), v) - float(o0 @ v)
                rang = (bool(cu) or pe_loc, h)          # intai corpurile facute din desenul formei, apoi cel mai de sus
                if best is None or rang > best[0]:
                    best = (rang, h, c, x, n, v, o0, cu)
        if best is None:
            return None
        _r, h, c, x, n, v, o0, cu = best
        cu = {"cu": cu} if cu else {}
        for f in solid.fete(x):
            if f and f[1] @ v > 1 - 1e-9 and abs((f[0] - o0) @ v - h) < 1e-5:
                b = self.refera(c, f[0], f[1])
                if b:
                    return dict(corp=b["op"], sens=sens, baza=b, **cu)
        a = pl.axa[1]
        e = solid.departe(solid.puncte(x), x, v) - float(o0 @ v)
        if solid.bombate(x) is not None or e > h + 1e-7:         # suprafata curba: putin deasupra varfului ei adevarat
            h = max(e, h) + 1e-4                                 # (muchiile din `puncte` sunt linii frante), sa nu ramana o pelicula
        return dict(corp=c["id"], sens=sens, baza={"tip": "plan", "cota": round(float((pl.o + n * h) @ a), 6)}, **cu)

    @staticmethod
    def unelte(g):
        """Corpurile scazute de un gol, in pozitia lui."""
        return g["unelte"] if np.array_equal(g["T"], np.eye(4)) else [solid.mutat(u, g["T"]) for u in g["unelte"]]

    # ---- copiile
    @staticmethod
    def cate(d):
        """Cate copii da asezarea aleasa."""
        return d["n"] if d["mod"] in ("liniar", "circular") else 3 if d["pe"] == "xy" else 1

    @staticmethod
    def matrice(o, k, axe=None, cutie=None):
        """Miscarea copiei k (1, 2, ...) fata de original. La simetrie: axe = directiile celor doua axe care trec prin
        o["c"], cutie = colturile formei copiate (mijlocul ei ajunge in locul simetric)."""
        M = np.eye(4)
        if o["mod"] in ("oglinda", "simetric"):
            c = np.array(o["c"], float)
            # fata de axa paralela cu X se schimba Y, si invers; la "xy": stanga-dreapta, sus-jos, apoi amandoua
            v = {"x": [axe[1]], "y": [axe[0]], "xy": [[axe[0]], [axe[1]], list(axe)][k - 1]}[o["pe"]]
            for u in v:
                if o["mod"] == "oglinda":
                    S = np.eye(4)
                    S[:3, :3] -= 2 * np.outer(u, u)
                    S[:3, 3] = 2 * u * float(c @ u)
                    M = S @ M
                else:
                    M[:3, 3] += 2 * u * float((c - (cutie[0] + cutie[1]) / 2) @ u)
            return M
        if o["mod"] == "liniar":
            M[:3, 3] = np.array(o["d"], float) * k
            return M
        a, c = np.zeros(3), np.array(o["c"], float)
        a["XYZ".index(o["axa"])] = 1.0
        u = math.radians(o["unghi"] * k)
        K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
        M[:3, :3] = np.eye(3) + math.sin(u) * K + (1 - math.cos(u)) * K @ K
        M[:3, 3] = c - M[:3, :3] @ c
        return M

    PESTE = "Copia ar veni chiar peste original: forma este asezata pe axa."

    def miscare(self, o, k, st, corp):
        """Miscarea copiei k a unui corp sau gol, cu punctul si axele ei din starea st."""
        if o["mod"] == "liniar":
            return self.matrice(o, k)
        if o.get("pct"):
            q = self.punct(o["pct"], st)
            o = dict(o, c=q.p)
        elif o["mod"] != "circular":
            raise solid.EroareSolid("Alegeti axele sau punctul prin care trec.")
        if o["mod"] == "circular":
            return self.matrice(o, k)
        g = st[o["sursa"]].get("gol", o["sursa"] if "unelte" in st[o["sursa"]] else None)
        pl = self.plan_ref(q.plan)
        cheie = ("sim", id(corp["forma"]), k, o["mod"], o["pe"], g, tuple(q.p), pl.cheie)
        if cheie in self._taieri:
            return self._taieri[cheie][0]
        cutie = None
        if o["mod"] == "simetric":
            if g is None:
                cutie = solid.cutie_exacta(corp["forma"])
            else:                                # din contururile golului: uneltele ies putin din corp
                G = self._geo(g, st)
                C = [c for la, p in st[g]["p"].items() for c in [profile.cutie(p.lant)]
                     for c in G.pct([[x, y] for x in (c[0][0], c[1][0]) for y in (c[0][1], c[1][1])], G.h[la])]
                cutie = np.min(C, axis=0), np.max(C, axis=0)
        M = self.matrice(o, k, (pl.x, pl.y), cutie)
        el = [(st[m], la, e) for m in ([g] if g is not None else self._cu_geometrie(corp))
              for la, p in st[m]["p"].items() for e in p.lant]
        rev = [self._geo_rev(m, st) for m in ([] if g is not None else self._cu_geometrie(corp)) if "rev" in st[m]]
        el = [t for t in el if "rev" not in t[0]]
        semn = lambda N: {self._amprenta(e, lambda q, s=s, la=la: self._loc(s, la, q, N)) for s, la, e in el} | {
            x for r in rev for x in self._amprenta_rev(r, N)}
        if semn(M) == semn(np.eye(4)):
            raise solid.EroareSolid(self.PESTE)
        self._taieri[cheie] = (M, corp["forma"])     # corpul tinut in viata: id-ul lui ramane unic
        return M

    @staticmethod
    def _amprenta_rev(g, N):
        """Cercurile unui corp de rotatie dus de miscarea N (si capetele, daca rotirea nu este completa)."""
        f = lambda q: tuple((np.round(N[:3, :3] @ q + N[:3, 3], 3) + 0.0).tolist())
        for e in g.p.lant:
            q = e["c"] if e["t"] == "C" else profile.capete(e)[0]
            s, h = (float(v[0]) for v in g.sr([q]))
            yield "rot", f(g.pct([g.r.p2 + g.r.d2 * s], 0.0)[0]), round(h, 3)
            if g.h:
                yield "cap", frozenset(f(g.pct([q], u)[0]) for u in g.h.values())

    def _loc(self, s, la, q, N):
        """Punctul 2D q de pe conturul `la` al elementului de stare s, dus de miscarea N."""
        pl = self.plan(s["s"])
        x = s["T"][:3, :3] @ (pl.p3([q])[0] + pl.n * s["h"][la]) + s["T"][:3, 3]
        return N[:3, :3] @ x + N[:3, 3]

    @staticmethod
    def _amprenta(e, f):
        """Acelasi lucru pentru doua elemente care se suprapun, oricare ar fi sensul lor; f = unde ajunge un punct."""
        r = lambda q: tuple((np.round(f(q), 3) + 0.0).tolist())
        if e["t"] == "C":
            return "C", r(e["c"]), round(e["r"], 3)
        return e["t"], frozenset(r(q) for q in profile.capete(e)), r(profile.mijloc(e))

    def _copie(self, o, corpuri, st):
        """Corpul nou, sau None daca s-a copiat un gol (in corpul lui)."""
        src, oid = o["sursa"], o["id"]
        if src not in st:
            raise solid.EroareSolid("Forma copiata nu mai exista.")
        corp = next((c for c in corpuri if src in c["membri"]), None)
        if corp is None:
            raise solid.EroareSolid("Corpul copiat nu mai exista.")
        M = self.miscare(o, o["k"], st, corp)
        g = st[src].get("gol", src if "unelte" in st[src] else None)
        if g is not None:
            G = st[g]
            T = M @ G["T"]
            atinse = [c for c in corpuri if self._intalneste(G, T, c["forma"])]
            if not atinse:
                raise solid.EroareSolid("Golul copiat nu intalneste niciun corp.")
            for c in sorted(atinse, key=lambda c: c is not corp):        # intai corpul originalului
                k = f"{oid}:{g}" if c is corp else f"{oid}:{c['id']}:{g}"
                st[k] = self._unealta_gol(G["op"], G["s"], *G["baza"], T, c["forma"])
                c["forma"] = self._scade(c["forma"], [st[k]])
                st.setdefault(oid, dict(op=o, s=None, p=None, h={}, T=np.eye(4), gol=k))
                c["membri"] = c["membri"] + [oid, k]
            return None
        kf = (id(corp["forma"]), "c", M.tobytes())
        if kf not in self._taieri:
            self._taieri[kf] = (solid.mutat(corp["forma"], M), corp["forma"], None)
        st[oid] = dict(op=o, s=None, p=None, h={}, T=np.eye(4))
        m = [oid]
        for k in corp["membri"]:
            if st[k]["p"] or st[k]["op"]["tip"] == "text":
                st[f"{oid}:{k}"] = dict(st[k], T=M @ st[k]["T"])
                m.append(f"{oid}:{k}")
        return {"id": oid, "forma": self._taieri[kf][0], "membri": m, "st": st}

    def copiaza_corp(self, sursa, n, **d):
        """n copii ale unui corp sau ale unui gol, fiecare o operatie; un singur pas de anulat."""
        ops, proba = [], self.op(sursa).get("culoare")
        grup = self._id()
        for k in range(1, n + 1):
            o = dict(dict(tip="copie3d", vizibil=True, sursa=sursa, k=k, grup=grup, culoare=proba, uneste=False), **d)
            self._verifica(o)
            ops.append(o)
        self._inainte()
        for o in ops:
            o["nume"] = self._nume("Copie")
            o["id"] = self._id()
            self.ops.append(o)
        return ops

    def modifica_copii(self, oid, **d):
        """Aceleasi date la toate copiile facute odata cu oid."""
        g = [o for o in self.ops if o["tip"] == "copie3d" and o["grup"] == self.op(oid)["grup"]]
        self.verifica_grup(oid, d)
        for o in g:
            self._verifica(dict(o, **d), o["id"])
        self._inainte()
        for o in g:
            self.op(o["id"]).update(d)
        self._reface_2d()

    def verifica_grup(self, oid, d):
        """La modificare raman atatea copii cate s-au facut: altele pot fi deja folosite de operatiile de mai jos."""
        n = sum(o["tip"] == "copie3d" and o["grup"] == self.op(oid)["grup"] for o in self.ops)
        d = dict(self.op(oid), **d)
        if d["mod"] in ("oglinda", "simetric") and self.cate(d) != n:
            raise solid.EroareSolid(f"La modificare raman {n} copii." if n > 1 else "La modificare ramane o copie.")

    # ---- desenele 2D
    def elemente_forma(self, sid, cheie, interior=False):
        """Indicii elementelor unei forme; cu `interior`, si tot ce se afla in ea."""
        sc = self.schita(self.op(sid))
        out = set(cheie)
        if interior:
            zona = sc.profil(cheie).poligon.buffer(1e-3)
            out |= {i for i, P in enumerate(sc.puncte) if i not in sc.sterse and
                    zona.contains(shapely.LineString(P))}
        return sorted(out)

    def sterge_2d(self, elemente):
        """Scoate elemente din desene ({desen: elementele}). Corpurile si golurile facute din ele raman."""
        nou = {}
        for sid, e in elemente.items():
            o, e = self.op(sid), set(e)
            for i, j in self.schita(o).copii.items():      # si liniile desenate de doua ori
                if j in e:
                    e.add(i)
            nou[sid] = sorted(set(o.get("sterse") or ()) | e)
        self._inainte()
        for sid, e in nou.items():
            self.op(sid)["sterse"] = e
            self.op(sid).pop("dxf", None)

    # ---- figurile desenate in program
    def desene_in(self, ref):
        """Desenele vizibile aflate chiar in planul dat (cele in care se pot adauga figuri)."""
        pl = self.plan_ref(ref)
        return [o for o in self.ops if "schita" in o and o["vizibil"] and pl.coplanar(self.plan(o))]

    @staticmethod
    def _trece(din, in_):
        """Matricea care duce coordonatele 2D ale planului `din` in cele ale planului coplanar `in_`."""
        P = np.array([in_.p2(q) for q in din.p3([(0, 0), (1, 0), (0, 1)])])
        M = np.eye(4)
        M[:2, 3] = P[0]
        M[:2, :2] = np.column_stack([P[1] - P[0], P[2] - P[0]])
        return M

    def _liber(self, o):
        """Datele desenului ca desen de sine statator: o copie 2D nu mai urmeaza originalul."""
        if o["tip"] != "copie2d":
            return dict(o)
        sus = self.op(o["din"])
        while "din" in sus:
            sus = self.op(sus["din"])
        return dict({k: v for k, v in o.items() if k in ("id", "nume", "vizibil", "schita", "sterse", "taiate")},
                    tip="desen", **{k: sus[k] for k in ("plan", "cota", "dx", "dy")})

    def _inlocuieste(self, o):
        self.ops[next(k for k, x in enumerate(self.ops) if x["id"] == o["id"])] = o

    def adauga_figura(self, elemente, plan="XY", in_=None):
        """Elemente noi, in coordonatele planului dat; in_ = desenul in care intra, None = desen nou. -> desenul."""
        elemente = [dict(e, strat=e.get("strat", "0")) for e in elemente]
        if in_ is None:
            return self._pune(dict(tip="desen", nume=self._nume("Desen"), vizibil=True, plan=plan, cota=0.0, dx=0.0, dy=0.0,
                                   schita=Schita(elemente, {"unitati": "mm (desenat aici)", "ignorate": {}})))
        o = self.op(in_)
        a, b = self.plan_ref(plan), self.plan(o)
        if not a.coplanar(b):
            raise solid.EroareSolid("Desenul ales nu este in planul de lucru.")
        M = self._trece(a, b)
        if not np.allclose(M, np.eye(4), atol=1e-12):
            elemente = [profile.mutat(e, M) for e in elemente]
        o = self._liber(o)
        o["schita"] = o["schita"].cu(elemente)
        o.pop("dxf", None)
        self._inainte()
        self._inlocuieste(o)
        return o

    def pune_desen(self, elemente, info, dxf_, plan, oid=None):
        """Desenul venit din DXF Manager (dxf_ = fisierul lui, impachetat). La modificare, elementele neschimbate isi
        pastreaza indicii, ca extrudarile si golurile facute din ele sa ramana legate."""
        if oid is None:
            return self._pune(dict(tip="desen", nume=self._nume("Desen complex"), vizibil=True, plan=plan, cota=0.0, dx=0.0,
                                   dy=0.0, schita=Schita(elemente, info), dxf=dxf_))
        o = self._liber(self.op(oid))
        sc, nou, tinut = self.schita(o), [], set()
        vechi = {}
        for i, e in enumerate(sc.elemente):
            if i not in sc.sterse:
                vechi.setdefault((self._amprenta(e, np.array), bool(e.get("aux"))), []).append(i)
        for e in elemente:
            k = (self._amprenta(e, np.array), bool(e.get("aux")))
            if vechi.get(k):
                tinut.add(vechi[k].pop(0))
            else:
                nou.append(e)
        o["taiate"] = sorted({*(o.get("taiate") or ()), *(i for i in range(len(sc.elemente)) if i not in sc.sterse | tinut)})
        if nou:
            o["schita"] = o["schita"].cu(nou)
        o["dxf"] = dxf_
        self._inainte()
        self._inlocuieste(o)
        return o

    def taieturi(self, sid, i):
        """Unde este taiata linia i de celelalte linii vizibile din planul ei: parametrii de la 0 la 1."""
        o = self.op(sid)
        pl, sc, tai = self.plan(o), self.schita(o), []
        e, r = sc.elemente[i], sc.cutii[i]
        for q in self.ops:
            if "schita" not in q or not (q["vizibil"] or q is o):
                continue
            p2 = self.plan(q)
            if not pl.coplanar(p2):
                continue
            s2 = self.schita(q)
            M = self._trece(p2, pl)
            ident = np.allclose(M, np.eye(4), atol=1e-12)
            if ident:
                C = s2.cutii
                k = np.flatnonzero((C[:, 0] <= r[2]) & (C[:, 2] >= r[0]) & (C[:, 1] <= r[3]) & (C[:, 3] >= r[1]))
            else:
                k = range(len(s2.elemente))
            for j in k:
                f = s2.elemente[j]
                if (q is o and (j == i or s2.copii.get(j) == i)) or j in s2.sterse or f.get("aux"):
                    continue
                tai += taiere.intersectii(e, f if ident else profile.mutat(f, M))
        return tai

    def bucata(self, sid, i, q, tai=None):
        """Bucata din linia i pe care ar taia-o Trim la punctul 2D q -> (de scos, [bucatile care raman])."""
        e = self.schita(self.op(sid)).elemente[i]
        return taiere.bucata(e, self.taieturi(sid, i) if tai is None else tai, taiere.proiectie(e, q)[0])

    def trim(self, sid, i, q):
        """Scoate bucata din linia i dintre taieturile vecine punctului q; fara taieturi, toata linia."""
        scos, raman = self.bucata(sid, i, q)
        o = self._liber(self.op(sid))
        dub = [j for j, k in self.schita(o).copii.items() if k == i]
        ce = "taiate" if raman else "sterse"
        o[ce] = sorted({*(o.get(ce) or ()), i, *dub})
        o.pop("dxf", None)
        if raman:
            o["schita"] = o["schita"].cu([dict(p, strat=o["schita"].elemente[i].get("strat", "0")) for p in raman])
        self._inainte()
        self._inlocuieste(o)
        return scos, raman

    # ---- planurile si masurile
    def asezare(self, o, st):
        """Locul unui plan pus pe o suprafata. Paralel cu un plan standard = axele si originea aceluia, deci coordonatele
        piesei; altfel, pe peretele unei extrudari: X pe muchia de jos, de la capatul ei, Y in sus."""
        b = o["baza"]
        f = next((f for f in self.fete_op(b["op"], st) if f[0] == b["fata"]), None) if b["op"] in st else None
        if f is None:
            raise solid.EroareSolid("Suprafata pe care sta planul nu mai exista.")
        _f, q, n = f
        q = q + n * o["cota"]
        for k in solid.Plan.AXE:
            p = solid.Plan(k)
            if abs(p.n @ n) > 1 - 1e-9:
                return {"std": k, "cota": round(float(q @ p.axa[1]), 9)}
        if "rev" in st[b["op"]]:                 # X in lungul axei la capete; pe un disc, spre normala desenului
            g = self._geo_rev(b["op"], st)
            x = g.dir(g.r.d) if b["fata"] in g.h else g.dir(g.r.w)
            c = g.pct([g.r.p2], 0.0)[0]
            c = c + n * float((q - c) @ n) if b["fata"] not in g.h else c + n * o["cota"]
            return {k: [round(float(v), 12) for v in w] for k, w in (("o", c), ("x", x), ("y", np.cross(n, x)))}
        g = self._geo(b["op"], st)
        e = g.el["start"].get(b["fata"])
        if e is None:                            # capetele extrudarii, fundul unei gauri: axele desenului
            x, y, c = g.dir(g.pl.x), g.dir(g.pl.y), q
        else:
            y, c = g.dir(g.pl.n), g.pct([e["a"], e["b"]], min(g.h["start"], g.h["sfarsit"]))
            x = np.cross(y, n)
            c = min(c, key=lambda v: float(v @ x)) + n * o["cota"]
        return {k: [round(float(v), 12) for v in w] for k, w in (("o", c), ("x", x), ("y", y))}

    def fa_plan(self, **d):
        if d["fel"] == "suprafata":
            d["asezare"] = self.asezare(d, self.stare()["st"])
        return self._pune(dict(tip="plan", nume=self._nume("Plan"), vizibil=True, **d))

    def capat_cota(self, ref, st, alt=None):
        """Punctul 3D masurat: un punct important, capatul unei muchii ("cap") sau piciorul perpendicularei din celalalt
        punct, `alt`, pe o linie ("pe")."""
        if "cap" in ref:
            return np.array(self.element(ref["m"], st)["linie"][ref["cap"]], float)
        if "pe" in ref:
            ln = self.element(ref["pe"], st)["linie"]
            u = (ln[-1] - ln[0]) / np.linalg.norm(ln[-1] - ln[0])
            return ln[0] + u * float((alt - ln[0]) @ u)
        return np.array(self.punct(ref, st).p, float)

    def masura(self, o, st):
        """Geometria unei cote (vezi cote.py), in starea st."""
        if o["fel"] == "unghi":
            return cote.unghi(self.element(o["a"], st)["linie"], self.element(o["b"], st)["linie"], o["s"], o["r"])
        a = self.capat_cota(o["a"], st)
        return cote.liniara(a, self.capat_cota(o["b"], st, a), o["fel"], self.plan_ref(o["plan"]), o["h"])

    def cota(self, **d):
        self.masura(d, self.stare()["st"])
        return self._pune(dict(tip="cota", nume=self._nume("Cota"), vizibil=True, **d))

    def schita_copie(self, d):
        """Desenul format din copiile unei forme; punctul si axele sunt deja in d["c"] (vezi `cu_punct_2d`)."""
        sc = self.op(d["din"])["schita"]
        if d["elemente_sursa"] and max(d["elemente_sursa"]) >= len(sc.elemente):
            raise solid.EroareSolid("Forma copiata nu mai exista.")
        src = [sc.elemente[i] for i in d["elemente_sursa"]]
        d = dict(d, axa="Z", d=[*d.get("d", (0, 0))[:2], 0.0], c=[*d.get("c", (0, 0))[:2], 0.0])
        sim, cutie, els = d["mod"] in ("oglinda", "simetric"), None, []
        if sim:
            cutie = [np.array([*c, 0.0]) for c in profile.cutie(src)]
        loc = {self._amprenta(e, np.array) for e in src}
        for k in range(1, self.cate(d) + 1):
            M = self.matrice(d, k, np.eye(3)[:2], cutie)
            nou = [profile.mutat(e, M) for e in src]
            if sim and {self._amprenta(e, np.array) for e in nou} == loc:
                raise solid.EroareSolid(self.PESTE)
            els += nou
        return Schita(els, {"unitati": "copie", "ignorate": {}})

    def cu_punct_2d(self, d, pana=None):
        """Datele unei copii 2D cu "c" luat din punctul ales, in coordonatele desenului copiat."""
        if not d.get("pct"):
            if d["mod"] in ("oglinda", "simetric"):
                raise solid.EroareSolid("Alegeti axele sau punctul prin care trec.")
            return d
        q, pl = self.punct(d["pct"], self.stare(pana)["st"]), self.plan(self.op(d["din"]))
        if d["mod"] in ("oglinda", "simetric") and \
                not self.plan_ref(q.plan).paralel(pl):
            raise solid.EroareSolid(f"Axele sunt in planul {self.plan_ref(q.plan).nume}, iar desenul este in planul {pl.nume}.")
        return dict(d, c=[round(v, 9) for v in pl.p2(q.p)])

    def _reface_2d(self, noi=()):
        """Copiile 2D urmeaza punctul dupa care au fost facute si desenul copiat; noi = desenele deja schimbate.
        Planurile puse pe o suprafata urmeaza suprafata."""
        noi = set(noi)
        for o in self.ops:
            if o["tip"] == "plan" and o["fel"] == "suprafata":
                try:
                    o["asezare"] = self.asezare(o, self.stare(o["id"])["st"])
                except solid.EroareSolid:        # `stare` spune ca suprafata nu mai exista
                    pass
            if o["tip"] == "copie2d" and (o.get("pct") or o["din"] in noi):
                try:
                    d = self.cu_punct_2d(o, o["id"])
                    if o["din"] in noi or d.get("c") != o.get("c"):
                        o.update(c=d.get("c"), schita=self.schita_copie(d))
                        noi.add(o["id"])
                except solid.EroareSolid:        # punctul nu mai exista: copia ramane unde era
                    pass

    def copiaza_2d(self, **d):
        """d: din, elemente_sursa, mod, n, d / c + unghi, pct, pe."""
        d = self.cu_punct_2d(d)
        d["n"] = self.cate(d)
        return self._pune(dict(dict(tip="copie2d", nume=self._nume("Copie 2D"), vizibil=True,
                                    schita=self.schita_copie(d)), **d))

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

    def atinse(self, forme, pana=None):
        """Corpurile (dinaintea operatiei `pana`) pe care le atinge macar una din forme."""
        return [c for c in self.evalueaza(pana)[0] if any(self._uneste(c["forma"], f) is not None for f in forme)]

    def se_ating(self, forme):
        """Se ating intre ele macar doua din forme?"""
        if len(forme) < 2:
            return False
        a, b = (np.array(x) for x in zip(*map(solid.cutie, forme)))
        return any((a[i] <= b[k]).all() and (a[k] <= b[i]).all() and self._uneste(forme[i], forme[k]) is not None
                   for i in range(len(forme)) for k in range(i + 1, len(forme)))

    def corp_al(self, oid):
        """Corpul unei extrudari sau al unui montaj."""
        o = self.op(oid)
        if o and o["tip"] in ("montaj", "muta"):
            oid = o["corp"]
        return next((c for c in self.evalueaza()[0] if oid in c["membri"]), None)

    def corpuri(self, vizibile=False):
        return [(self.op(c["id"]), c["forma"]) for c in self.evalueaza()[0]
                if self.op(c["id"])["vizibil"] or not vizibile]

    # -------------------------------------------------- fisier
    def date(self):
        """Piesa ca dictionar, asa cum se scrie in fisier."""
        ops = []
        for o in self.ops:
            d = dict(o)
            if "schita" in d:
                s = d.pop("schita")
                d["elemente"], d["info"] = s.elemente, s.info
            if "litere" in d:
                d["litere"] = d["litere"].bucati
            ops.append(d)
        return {"program": "modelare3d", "format": FORMAT, "versiune": VERSIUNE, "operatii": ops,
                **({"desene": self.fise} if self.fise else {})}

    def salveaza(self, cale):
        tmp = cale + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.date(), fh)
        os.replace(tmp, cale)                   # fisierul vechi ramane intreg daca scrierea esueaza
        self.cale, self.modificat = cale, False

    @classmethod
    def deschide(cls, cale):
        with open(cale, encoding="utf-8") as fh:
            d = json.load(fh)
        doc = cls.din_date(d)
        doc.cale = cale
        return doc

    @classmethod
    def din_date(cls, d):
        """Piesa din dictionarul citit din fisier (care nu se mai foloseste dupa aceea)."""
        if d.get("program") != "modelare3d" or "operatii" not in d:
            raise ValueError("Fisierul nu este o piesa modelare3d.")
        if d.get("format", 0) > FORMAT:
            raise ValueError(f"Piesa este facuta cu o versiune mai noua ({d.get('versiune')}). Actualizati programul.")
        doc = cls()
        doc.fise = d.get("desene") or {}
        for o in d["operatii"]:
            if "elemente" in o:
                o["schita"] = Schita(o.pop("elemente"), o.pop("info"))
            elif "litere" in o:
                o["litere"] = litere.Litere(o["litere"])
            elif o["tip"] == "extrude":
                o.setdefault("baza", {"tip": "schita"})
                o.setdefault("uneste", False)
            doc.ops.append(o)
        return doc
