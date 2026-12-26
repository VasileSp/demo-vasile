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
Fisierul .m3d este JSON si contine elementele desenelor, deci nu mai are nevoie de fisierele DXF.
"""
import json
import os

import numpy as np
import shapely

from . import VERSIUNE, dxf, profile, solid

FORMAT = 2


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
        self._undo, self._redo, self._solide, self._uniri = [], [], {}, {}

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
            if o.get("schita_id") in jos or o.get("baza", {}).get("op") in jos:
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

    def calculeaza(self, o):
        """Corpul unei operatii Extrude (pastrat pana se schimba datele lui)."""
        s, p = self.profil(o)
        d = self.baza_dist(o)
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
    def baza_dist(self, o):
        """Distanta, dupa normala desenului, de la planul desenului la baza extrudarii."""
        b = o.get("baza") or {"tip": "schita"}
        if b["tip"] == "schita":
            return 0.0
        pl = self.plan(self.op(o["schita_id"]))
        if b["tip"] == "plan":
            a = np.array(solid.Plan.AXA_COTA[pl.nume][1], float)
            return float((b["cota"] - pl.o @ a) * (pl.n @ a))
        ids = [x["id"] for x in self.ops]
        if b["op"] not in ids or ("id" in o and ids.index(b["op"]) >= ids.index(o["id"])):
            raise solid.EroareSolid("Suprafata de baza nu mai exista.")
        f = next((f for f in self.fete_op(self.op(b["op"])) if f[0] == b["fata"]), None)
        if f is None:
            raise solid.EroareSolid("Suprafata de baza nu mai exista.")
        if abs(f[2] @ pl.n) < 1 - 1e-9:
            raise solid.EroareSolid("Suprafata de baza nu este paralela cu planul desenului.")
        return round(float((f[1] - pl.o) @ pl.n), 9)

    def _inaltimi(self, o):
        """Capetele extrudarii fata de planul desenului: (start, sfarsit)."""
        d, h = self.baza_dist(o), o["dist"]
        return {"+": (d, d + h), "-": (d, d - h), "=": (d - h / 2, d + h / 2)}[o["sens"]]

    def fete_op(self, o):
        """Suprafetele plane ale unei extrudari: [(numele din `baza`, un punct, normala)]."""
        s, p = self.profil(o)
        pl = self.plan(s)
        a, b = self._inaltimi(o)
        out = [("start", pl.o + pl.n * a, pl.n), ("sfarsit", pl.o + pl.n * b, pl.n)]
        for i in p.cheie:
            e = s["schita"].elemente[i]
            if e["t"] == "L":
                t = np.subtract(e["b"], e["a"]) / np.hypot(*np.subtract(e["b"], e["a"]))
                out.append((i, pl.p3([e["a"]])[0], pl.x * t[1] - pl.y * t[0]))
        return out

    def _departare(self, o, q):
        """Cat de departe este punctul 3D q de suprafata extrudarii o."""
        s, p = self.profil(o)
        pl = self.plan(s)
        h = float((np.asarray(q) - pl.o) @ pl.n)
        a, b = sorted(self._inaltimi(o))
        pt = shapely.Point(pl.p2(q))
        dl = float(p.poligon.exterior.distance(pt))
        afara = max(a - h, h - b, 0.0)
        lat = float(np.hypot(dl, afara))
        cap = float(np.hypot(min(abs(h - a), abs(h - b)), 0.0 if p.poligon.contains(pt) else dl))
        return min(lat, cap)

    def op_la(self, corp, q):
        """Extrudarea din corp careia ii apartine punctul q de pe suprafata."""
        return min(corp["membri"], key=lambda k: self._departare(self.op(k), q))

    def refera(self, corp, q, n):
        """Suprafata plana aleasa in vedere (punctul q, normala n) -> `baza` parametrica sau None."""
        gasit = []
        for k in corp["membri"]:
            o = self.op(k)
            for nume, p, m in self.fete_op(o):
                if abs(m @ n) > 1 - 1e-9 and abs((p - q) @ n) < 1e-3:
                    gasit.append((self._departare(o, q), k, nume))
        if not gasit:
            return None
        _d, k, nume = min(gasit, key=lambda t: t[0])
        return {"tip": "fata", "op": k, "fata": nume}

    # ---- corpurile
    def _uneste(self, a, b):
        k = (id(a), id(b))
        if k not in self._uniri:
            if len(self._uniri) > 300:
                self._uniri.clear()
            self._uniri[k] = (solid.uneste(a, b), a, b)      # a, b tinute in viata: id-urile raman unice
        return self._uniri[k][0]

    def evalueaza(self, pana=None):
        """Corpurile dupa toate operatiile (sau numai cele dinaintea operatiei `pana`).
        -> (corpuri, rele, uniri): corp = {"id": prima operatie, "forma", "membri": [operatii]}; rele = {op: mesaj};
        uniri = {op: [corpurile cu care s-a unit]}."""
        corpuri, rele, uniri = [], {}, {}
        for o in self.ops:
            if o["id"] == pana:
                break
            if o["tip"] != "extrude":
                continue
            try:
                nou = {"id": o["id"], "forma": self.calculeaza(o), "membri": [o["id"]]}
                if o.get("uneste"):
                    lista, cu = self._adauga(corpuri, nou)
                    if cu:
                        uniri[o["id"]] = cu
                    corpuri = lista
                else:
                    corpuri.append(nou)
            except solid.EroareSolid as e:
                rele[o["id"]] = str(e)
        return corpuri, rele, uniri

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
        unit = {"id": atinse[0]["id"], "forma": forma,
                "membri": [m for c in atinse for m in c["membri"]] + nou["membri"]}
        ids = [c["id"] for c in atinse]
        return [unit if c["id"] == ids[0] else c for c in corpuri if c["id"] not in ids[1:]], ids

    def atinse(self, forma, pana=None):
        """Corpurile (dinaintea operatiei `pana`) pe care le atinge forma."""
        return [c for c in self.evalueaza(pana)[0] if self._uneste(c["forma"], forma) is not None]

    def corp_al(self, oid):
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
            else:
                o.setdefault("baza", {"tip": "schita"})
                o.setdefault("uneste", False)
            doc.ops.append(o)
        doc.cale = cale
        return doc
