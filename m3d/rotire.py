"""Comanda Revolve: profilul ales se roteste in jurul unei axe din planul lui. Parte din Fereastra."""
import numpy as np

from .profile import nr
from .solid import EroareSolid
from .vedere import C_SEL


class Rotire:
    # self: Fereastra (doc, v, p_rev, cmd, alese...)
    def revolve(self, oid=None):
        if self.cmd is not None:
            alta = self.cmd["tip"] != "revolve"
            self.opreste()
            if not alta:
                return
        alese, o, p = self.alese, self.doc.op(oid), self.p_rev
        if o:
            s = self.doc.op(o["schita_id"])
            if not s["vizibil"]:
                self.doc.vizibil(s["id"], True)
                self.reface_tot()
            alese = [(s["id"], s["schita"].profil(o["profil"]))]
        self.cmd = {"tip": "revolve", "oid": oid, "pas": "profil", "multe": False, "ax": dict(o["ax"]) if o else None,
                    "p1": None, "atinse": []}
        self._arata_corpuri()
        p.pune_grup(oid, len(self.doc.grup(oid)) if o else 0)
        p.titlu.setText("Modifica " + o["nume"] if o else "Revolve")
        p.pune_ax(self.cmd["ax"])
        p.unghi.pune(o["unghi"] if o else 360.0)
        if o:
            p.pune_plan(self.doc.plan(s))
            p.sens.setCurrentIndex(p.sens.findData(o["sens"]))
        (p.separat if o and not o["uneste"] and self._atingea(o) else p.unit).setChecked(True)
        self.panou.setCurrentWidget(p)
        self._pune_alese(alese)

    def _rev_dupa_forma(self, pas=None):
        """S-au ales formele: urmeaza axa."""
        pl = self.doc.plan(self.doc.op(self.sel[0]))
        self.cmd["pas"] = pas or "axa"
        self.p_rev.pune_plan(pl)
        if self.v.drept_pe(pl):
            self.v.priveste("izo", incadreaza=False)

    # ---- mouse-ul
    def _rev_axa_la(self, x, y):
        """Dreapta de sub cursor -> (axa ca referinta, linia de evidentiat) sau None."""
        st = self.doc.stare(self.cmd["oid"])["st"]
        r = self.v.linie_la(x, y, aux=True)
        if r and r[0] in st and self.doc.op(r[0])["schita"].elemente[r[1]]["t"] == "L":
            e = self.doc.op(r[0])["schita"].elemente[r[1]]
            return {"tip": "linie", "op": r[0], "el": r[1]}, self.doc.plan(self.doc.op(r[0])).p3([e["a"], e["b"]])
        a = self.v.linie_axa(x, y)
        if a and a[0] in st:
            return {"tip": "axe", "op": a[0], "dir": a[1]}, np.array(self.v.axe[a[0]]["capete"][a[1]])
        m = self._muchie_la(x, y)
        if m and m[1]["tip"] == "muchie":
            return {"tip": "muchie", "m": m[1]["ref"]}, m[1]["linie"]
        return None

    def _rev_peste(self, x, y):
        c = self.cmd
        if x < 0:
            self.v.sub_cursor()
        elif c["pas"] == "profil" or self._adauga_forme():
            r = self.v.profil_la(x, y)
            self.v.sub_cursor(*(r[:2] if r and r[1] else (None, None)))
        elif self.p_rev.fel_ax() == "puncte":
            self._arata_alegere(x, y)
        else:
            a = self._rev_axa_la(x, y)
            self.v.sub_linii([a[1]] if a else ())

    def _rev_clic(self, x, y):
        c, p = self.cmd, self.p_rev
        if c["pas"] == "profil" or self._adauga_forme():
            r = self.v.profil_la(x, y)
            if r and r[1]:
                self._comuta(r) if self._adauga_forme() else self._alege(r)
            elif r:
                self._indica("Linia aceasta nu face parte dintr-un profil inchis: contur intrerupt sau capat liber.")
            return
        if p.fel_ax() == "puncte":
            q = self._arata_alegere(x, y)
            if q is None:
                return
            if c["p1"] is None:
                c["p1"], c["ax"] = q, None
            else:
                c["ax"], c["p1"] = {"tip": "puncte", "a": dict(c["p1"]["ref"]), "b": dict(q["ref"])}, None
        else:
            a = self._rev_axa_la(x, y)
            if a is None:
                self._indica("Axa: clic pe o linie din desen, pe o axa sau pe o muchie dreapta.")
                return
            c["ax"] = a[0]
            p.pune_ax(a[0])
        self.v.sub_cursor()
        self._rev_arata()
        if c["ax"]:
            p.unghi.setFocus()
            p.unghi.selectAll()

    def _rev_cere(self, ce):
        """Butoanele Profil / Mai multe forme si lista axei."""
        c = self.cmd
        if c is None:
            return
        if ce in ("profil", "multe"):
            c["multe"] = ce == "multe" and not (c["multe"] and c["pas"] == "profil")
            c["pas"] = "profil" if ce == "profil" or c["multe"] or not self.sel else "axa"
        else:
            c["p1"] = None
            c["ax"] = {"tip": "plan", "dir": int(ce[-1])} if ce.startswith("plan") else None
            c["pas"], c["multe"] = "axa" if self.sel else "profil", False
        self._rev_arata()

    # ---- panoul si previzualizarea
    def _rev_date(self):
        c, p = self.cmd, self.p_rev
        d = dict(tip="revolve", ax=dict(c["ax"]), unghi=p.unghi.valoare(), sens=p.sens.currentData(),
                 uneste=bool(c.get("contact")) and p.unit.isChecked(), **({} if c["oid"] is None else {"id": c["oid"]}))
        return [dict(d, schita_id=sid, profil=list(pr.cheie)) for sid, pr in self.alese]

    def _rev_arata(self):
        c, p = self.cmd, self.p_rev
        self._t_prev.stop()
        n, forme, rau, spus, intre, linie = len(self.alese), [], "", "", False, None
        c["atinse"] = []
        p.profil.setChecked(c["pas"] == "profil" and not c["multe"])
        p.multe.setChecked(c["pas"] == "profil" and c["multe"])
        p.profil.setText("alegeti-l in desen" if not n else self._cate(n) if n > 1 else
                         f"{self.sel[1].descriere()}  ({self.doc.op(self.sel[0])['nume']})")
        p.ax.setEnabled(n > 0)
        u, text = p.unghi.valoare(), ""
        if n and c["ax"] is None:
            spus = "Alegeti axa: clic pe o linie din desen, pe o axa sau pe o muchie dreapta; ori alt fel, din lista." \
                if p.fel_ax() != "puncte" else "Clic pe primul punct al axei." if c["p1"] is None else "Clic pe al doilea punct al axei."
        elif n and (u is None or u > 360):
            rau = "Unghiul trebuie sa fie intre 0 si 360 de grade."
        elif n:
            try:
                q, v, text = self.doc.axa(self._rev_date()[0], self.doc.stare(c["oid"])["st"])
                P = np.vstack([self.doc.plan(self.doc.op(s)).p3(pr.pts) for s, pr in self.alese])
                h = (P - q) @ v
                r = 0.08 * float(np.ptp(h)) + 0.08 * float(np.linalg.norm(np.ptp(P, axis=0))) + 2
                linie = np.array([q + v * (h.min() - r), q + v * (h.max() + r)])
                forme = [self.doc.calculeaza(d) for d in self._rev_date()]
                c["atinse"] = self.doc.atinse(forme, c["oid"])
                intre = self.doc.se_ating(forme)
            except EroareSolid as e:
                forme, rau = [], str(e)
        p.arata_ax(text, n > 0 and c["ax"] is None)
        p.form.setRowVisible(p.sens, u is None or u < 360)
        c["contact"] = bool(c["atinse"]) or intre
        p.atinge([" + ".join(self.doc.nume(k) for k in a["membri"]) for a in c["atinse"]] + ["formele alese, intre ele"] * intre)
        self.v.previzualizeaza(*forme)
        self.v.contururi([linie] if linie is not None else [], C_SEL)
        if n and c["pas"] == "axa" and p.fel_ax() == "puncte" and c["ax"] is None:
            self._arata_alegere()
        else:
            self.v.arata_puncte()
        p.b_ok.setEnabled(bool(forme))
        if forme:
            spus = f"Volum: {nr(sum(map(self.doc.volum, self._rev_date())) / 1000, 3)} cm³"
            if n > 1:
                spus = f"{n} forme, fiecare cu corpul ei. " + ("Unele se ating sau se suprapun." if intre else spus)
        p.spune(rau or spus, bool(rau))
        self._indica()
        self._stare()
        self.v.randeaza()

    def _rev_indica(self):
        c = self.cmd
        if c["pas"] == "profil":
            return "Revolve: alegeti profilul (clic pe linia lui sau in interior)." if not c["multe"] else \
                "Revolve: clic pe o forma = se adauga, inca un clic pe ea = se scoate."
        if c["ax"] is None:
            return "Revolve: alegeti axa" + (" - clic pe doua puncte." if self.p_rev.fel_ax() == "puncte" else
                                             " - clic pe o linie din planul desenului, pe o axa sau pe o muchie dreapta.")
        return "Revolve: scrieti unghiul, apoi Enter sau OK. Clic pe alta linie = alta axa. Esc = renunta."

    def _rev_gata(self):
        if self.cmd is None:
            return
        self._rev_arata()
        if not self.p_rev.b_ok.isEnabled():
            return
        date, oid = self._rev_date(), self.cmd["oid"]
        try:
            if oid is None:
                for o in self.doc.revolve(date):
                    self.doc.vizibil(o["id"], True)
            elif self.p_rev.toate.isChecked():
                d = date[0]
                self.doc.modifica_extrude(oid, {k: d[k] for k in ("ax", "unghi", "sens") + (
                    ("uneste",) if self.cmd["contact"] else ())}, **d)
            else:
                self.doc.modifica(oid, **date[0])
        except EroareSolid as e:
            self.p_rev.spune(str(e), True)
            return
        self.opreste()

    def _rev_text(self, o):
        """Axa si unghiul, in cuvinte."""
        try:
            t = self.doc.axa(o, self.doc.stare(o["id"])["st"])[2]
        except EroareSolid as e:
            return str(e)
        return f"axa: {t}, {nr(o['unghi'])}°"
