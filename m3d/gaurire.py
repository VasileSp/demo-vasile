"""Meniul Gauri: gauri puse direct pe un corp, la coordonate sau in puncte importante, fara desen. Parte din Fereastra.

Se alege felul gaurii, suprafata din care porneste (intra perpendicular pe ea), apoi locurile: clic pe puncte sau
coordonate scrise. Toate gaurile facute odata raman un grup: la modificare se pot schimba impreuna."""
import numpy as np

from .profile import nr
from .solid import EroareSolid


class Gaurire:
    # self: Fereastra (doc, v, p_gauri, cmd...)
    def gauri(self, fel=None, oid=None):
        """fel = unul din PanouGauri.FELURI; oid = gaura de modificat."""
        if self.cmd is not None:
            alta = self.cmd["tip"] != "gauri" or fel
            self.opreste()
            if not alta:
                return
        o, p = self.doc.op(oid), self.p_gauri
        self._alege(None)
        self.v.alege_corp(None)
        self.v.sub_cursor()
        self.cmd = {"tip": "gauri", "oid": oid, "pas": "fata", "baza": None, "n": None, "locuri": [], "pct0": None,
                    "op": None}
        self._arata_corpuri()
        if not self.v.corpuri:
            self.opreste()
            self._indica("Pentru o gaura trebuie intai un corp vizibil.")
            return
        p.titlu.setText("Modifica " + o["nume"] if o else "Gauri pe un corp")
        p.pune_coordonate((0.0, 0.0, 0.0))
        grup = len(self.doc.grup(oid)) if o else 0
        p.pune_gaura(o, fel, float(self.setari.value("gol_drept", 5.0)), float(self.setari.value("gol_unghi", 1.0)), grup)
        self.panou.setCurrentWidget(p)
        if o:
            self.cmd.update(baza=dict(o["baza"], corp=o["corp"]), locuri=[dict(o["pus"])], pas="puncte",
                            pct0=o["pus"].get("pct"))
            p.pune_coordonate(o["pus"]["d"])
            self._gau_fata()
        self._gau_arata()

    def _gau_fata(self):
        """Dupa alegerea suprafetei: normala ei si coordonatele care au rost pe ea."""
        c = self.cmd
        st = self.doc.stare(c["oid"])["st"]
        try:
            T = self.doc.loc_gaura({"baza": c["baza"], "pus": {"d": [0, 0, 0]}}, st)
        except EroareSolid:
            return
        c["n"], c["T"] = T[:3, 2], T
        self.p_gauri.pune_axe([k for k in range(3) if abs(c["n"][k]) < 1 - 1e-6])

    # ---- locurile
    def _gau_punct0(self):
        """De unde se masoara coordonatele scrise."""
        if not self.cmd["pct0"]:
            return np.zeros(3), "originea piesei (0, 0)"
        try:
            q = self.doc.punct(self.cmd["pct0"], self.doc.stare(self.cmd["oid"])["st"])
        except EroareSolid as e:
            return np.zeros(3), str(e)
        return q.p, f"{q.text} ({self._coord(q.p)})"

    def _gau_scris(self):
        """Locul din casutele de coordonate, daca s-a scris ceva in ele si nu a fost inca adaugat."""
        d = self.p_gauri.coordonate()
        return {"pct": self.cmd["pct0"], "d": d} if self.p_gauri.scris and d is not None else None

    def _gau_locuri(self):
        x = self._gau_scris()
        if self.cmd["oid"] is not None:
            return [x] if x else self.cmd["locuri"]
        return self.cmd["locuri"] + ([x] if x else [])

    def _gau_loc(self, pus):
        """-> (punctul de pe suprafata, textul)."""
        o = {"baza": self.cmd["baza"], "pus": pus}
        st = self.doc.stare(self.cmd["oid"])["st"]
        q = self.doc.loc_gaura(o, st)[:3, 3]
        t = " ".join(f"{'XYZ'[k]} {nr(q[k])}" for k in range(3) if abs(self.cmd["n"][k]) < 1 - 1e-6)
        if pus.get("pct") and not any(pus["d"]):
            t = f"{self.doc.punct(pus['pct'], st).text}: {t}"
        return q, t

    def _gau_pune(self, pus):
        """Adauga un loc; acelasi loc inca o data il scoate."""
        c = self.cmd
        if c["oid"] is not None:
            c["locuri"] = [pus]
            return
        q = self._gau_loc(pus)[0]
        vechi = [x for x in c["locuri"] if np.linalg.norm(self._gau_loc(x)[0] - q) < 1e-6]
        if vechi:
            c["locuri"] = [x for x in c["locuri"] if x not in vechi]
        else:
            c["locuri"].append(pus)

    # ---- afisarea
    def _gau_date(self):
        c, d = self.cmd, self.p_gauri.valori()
        if d is None or c["baza"] is None:
            return None
        b = {k: v for k, v in c["baza"].items() if k != "corp"}
        d = dict(d, baza=b, corp=c["baza"]["corp"], sens="-")
        return [dict(d, pus=x) for x in self._gau_locuri()]

    def _gau_arata(self):
        c, p = self.cmd, self.p_gauri
        if c is None or c["tip"] != "gauri":
            return
        self._t_prev.stop()
        rau, spus, unelte, texte = "", "", [], []
        c["op"], bune = None, []
        p.b_fata.setChecked(c["pas"] == "fata")
        p.b_origine.setChecked(c["pas"] == "origine")
        date = self._gau_date()
        if c["baza"] is None:
            p.b_fata.setText("alegeti-o pe corp")
            spus = "Clic pe suprafata din care porneste gaura. Gaura intra perpendicular pe ea."
        else:
            p.b_fata.setText(f"{self.doc.nume(c['baza']['op'])}  ({self._gau_cota()})")
            p.b_origine.setText(self._gau_punct0()[1])
        p.arata_locuri(c["baza"] is not None, c["oid"] is not None)
        if c["baza"] is not None:
            if date is None:
                rau = "Valorile marcate cu rosu nu sunt bune."
            elif p.scris and p.coordonate() is None:
                rau = "Coordonatele marcate cu rosu nu sunt bune."
            elif not date:
                spus = "Clic pe punctele unde vin gaurile (centru, mijloc, capat) sau scrieti coordonatele."
            else:
                ops = [dict(dict(tip="gol", vizibil=True), **d, id=-1 - k) for k, d in enumerate(date)]
                s = self.doc.stare(c["oid"], ops)
                for k, o in enumerate(ops):
                    r = s["rele"].get(o["id"])
                    if r:
                        rau = rau or (f"Gaura {k + 1}: " if len(ops) > 1 else "") + r
                    else:
                        bune.append(o)
                        g = s["st"][o["id"]]
                        unelte += self.doc.unelte(g)
                        spus = (f"{len(ops)} gauri. " if len(ops) > 1 else "") + self._gol_text(g, o)
                    try:
                        texte.append((f"{k + 1}.  {self._gau_loc(o['pus'])[1]}", r))
                    except EroareSolid as e:
                        texte.append((f"{k + 1}.  {e}", str(e)))
        c["op"] = bune
        p.pune_locuri(texte[:len(c["locuri"])] if c["oid"] is None else [])
        self.v.unealta()
        self._arata_corpuri()
        self.v.unealta(unelte)
        if c["pas"] == "fata":
            self._pune_puncte([], None)
        else:
            self._arata_alegere()
        p.b_ok.setEnabled(bool(bune) and not rau)
        p.spune(rau or spus, bool(rau))
        self._indica()
        self._stare()
        self.v.randeaza()

    def _gau_cota(self):
        n, q = self.cmd["n"], self.cmd["T"][:3, 3]
        k = int(np.argmax(np.abs(n)))
        return f"{'XYZ'[k]} {nr(q[k])}" if abs(n[k]) > 1 - 1e-6 else "inclinata"

    def _gau_indica(self):
        c = self.cmd
        if c["pas"] == "fata":
            return "Gauri: clic pe suprafata plana din care porneste gaura. Esc = renunta."
        if c["pas"] == "origine":
            return "Gauri: clic pe punctul de la care se masoara coordonatele."
        if c["oid"] is not None:
            return "Gauri: clic pe alt punct sau alte coordonate = gaura se muta acolo. Enter sau OK = gata."
        return "Gauri: clic pe punctele unde vin gaurile (inca un clic = se scoate) sau coordonate; apoi Enter sau OK."

    # ---- mouse
    def _gau_plana(self, x, y):
        f = self.v.fata_la(x, y)
        return f if f and self.v.corpuri[f[0]]["fete"][f[1]] else None

    def _gau_peste(self, x, y):
        if self.cmd["pas"] == "fata":
            f = self._gau_plana(x, y) if x >= 0 else None
            self.v.sub_fata(f and f[:2])
        else:
            self._arata_alegere(x, y)

    def _gau_clic(self, x, y):
        c = self.cmd
        if c["pas"] == "fata":
            f = self._gau_plana(x, y)
            if not f:
                self._indica("Gauri: suprafata trebuie sa fie plana.")
                return
            d = self.v.corpuri[f[0]]
            b = self.doc.refera(d["corp"], *self._pe_fata(f[2], d["fete"][f[1]]))
            if b is None:
                return
            c["baza"], c["pas"] = dict(b, corp=b["op"]), "puncte"
            self.v.sub_fata()
            self._gau_fata()
        else:
            q = self._arata_alegere(x, y)
            if q is None:
                return
            if c["pas"] == "origine":
                c["pct0"], c["pas"] = dict(q["ref"]), "puncte"
                self.p_gauri.scris = self.p_gauri.scris or c["oid"] is not None
            else:
                if c["oid"] is not None:         # gaura se muta in punct; coordonatele se masoara de acum de la el
                    c["pct0"] = dict(q["ref"])
                    self.p_gauri.pune_coordonate((0.0, 0.0, 0.0))
                self._gau_pune({"pct": dict(q["ref"]), "d": [0.0, 0.0, 0.0]})
        self._gau_arata()

    # ---- panoul
    def _gau_actiune(self, ce):
        c, p = self.cmd, self.p_gauri
        if c is None or c["tip"] != "gauri":
            return
        if ce == "fata":
            c["pas"] = "fata" if c["pas"] != "fata" or c["baza"] is None else "puncte"
        elif ce == "origine":
            if c["pct0"] and c["pas"] == "origine":      # a doua apasare: iar de la originea piesei
                c["pct0"] = None
            c["pas"] = "puncte" if c["pas"] == "origine" else "origine"
        elif ce == "adauga":
            x = self._gau_scris()
            if x and c["oid"] is None:
                self._gau_pune(x)
                p.fara_scris()
        elif ce == "sterge" and 0 <= p.locuri.currentRow() < len(c["locuri"]):
            c["locuri"].pop(p.locuri.currentRow())
        self._gau_arata()

    def _gau_gata(self):
        if self.cmd is None:
            return
        self._gau_arata()
        if not self.p_gauri.b_ok.isEnabled():
            return
        date, oid = self._gau_date(), self.cmd["oid"]
        if date[0]["fel"] == "stanta":
            self.setari.setValue("gol_drept", date[0]["drept"])
            self.setari.setValue("gol_unghi", date[0]["unghi"])
        try:
            if oid is None:
                oid = self.doc.gauri(date)[-1]["id"]
            else:
                d = dict(date[0])
                self.doc.modifica_gauri(oid, {"pus": d.pop("pus")}, self.p_gauri.toate.isChecked(), **d)
        except EroareSolid as e:
            self.p_gauri.spune(str(e), True)
            return
        self.opreste()
        self._pune_ales(oid)
