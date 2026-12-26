"""Piesa = lista ordonata de operatii (arborele). Fiecare operatie se poate modifica; corpurile se recalculeaza.

Operatii:
  import : {"id", "tip": "import", "nume", "vizibil", "plan": "XY"|"XZ"|"YZ", "cota", "dx", "dy", "schita": Schita}
  extrude: {"id", "tip": "extrude", "nume", "vizibil", "schita_id", "profil": [indicii elementelor], "dist", "sens"}
Fisierul .m3d este JSON si contine elementele desenelor, deci nu mai are nevoie de fisierele DXF.
"""
import json
import os

import numpy as np

from . import VERSIUNE, dxf, profile, solid

FORMAT = 1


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
        self._undo, self._redo, self._solide = [], [], {}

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

    def extrude(self, schita_id, cheie, dist, sens):
        o = dict(tip="extrude", nume=self._nume("Extrude"), vizibil=True, schita_id=schita_id, profil=list(cheie),
                 dist=float(dist), sens=sens)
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
        """Afisarea nu este o modificare a piesei: nu intra in Anuleaza."""
        o = self.op(oid)
        if o["vizibil"] != da:
            o["vizibil"] = da
            self.modificat = True

    def dependente(self, oid):
        return [o for o in self.ops if o.get("schita_id") == oid]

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
        k = (id(s["schita"]), p.cheie, s["plan"], s["cota"], s["dx"], s["dy"], o["dist"], o["sens"])
        if k not in self._solide:
            if len(self._solide) > 300:
                self._solide.clear()
            self._solide[k] = solid.extrude(p, self.plan(s), o["dist"], o["sens"])
        return self._solide[k]

    def volum(self, o):
        """Volumul unei extrudari, exact din aria profilului."""
        return self.profil(o)[1].arie * o["dist"]

    def corpuri(self, vizibile=False):
        return [(o, self.calculeaza(o)) for o in self.ops
                if o["tip"] == "extrude" and (o["vizibil"] or not vizibile)]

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
            doc.ops.append(o)
        doc.cale = cale
        return doc
