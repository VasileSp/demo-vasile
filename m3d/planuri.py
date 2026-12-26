"""Tabul Planuri: planul de lucru (in care se deseneaza), planuri paralele, inclinate si pe suprafete. Parte din Fereastra."""
from .solid import EroareSolid, Plan


class Planuri:
    # self: Fereastra (doc, v, p_plan, cmd, plan_lucru...)
    def planuri(self):
        """Toate planurile care se pot alege: [(numele, ref, Plan)]."""
        return [(k, k, Plan(k)) for k in Plan.AXE] + [
            (o["nume"], o["id"], self.doc.plan_ref(o["id"])) for o in self.doc.ops if o["tip"] == "plan"]

    def plan_activ(self):
        """Planul de lucru; daca planul ales a fost sters sau anulat, din nou XY."""
        if not isinstance(self.plan_lucru, str) and not any(ref == self.plan_lucru for _t, ref, _p in self.planuri()):
            self.plan_lucru = "XY"
        return self.doc.plan_ref(self.plan_lucru)

    def alege_plan(self, ref):
        """Planul in care se deseneaza de acum inainte."""
        if self.cmd is not None:
            self.opreste()
        self.plan_lucru = ref
        self._arata_planuri()
        self._stare()
        pl = self.plan_activ()
        self._indica(f"Planul de lucru: {pl.nume}. Figurile si importul DXF se fac in el.")
        self.v.randeaza()

    def _arata_planuri(self, proba=None):
        """Planurile vizibile; cel de lucru este scos in evidenta."""
        a, d = self.plan_activ(), {}
        for o in self.doc.ops:
            if o["tip"] == "plan" and (o["vizibil"] or o["id"] == a.ref) and not (
                    proba is not None and self.cmd and self.cmd["oid"] == o["id"]):
                d[o["id"]] = (self.doc.plan_ref(o["id"]), o["id"] == a.ref and proba is None)
        if isinstance(a.ref, str) and proba is None and (a.ref != "XY" or self.taburi.currentIndex() == 1):
            d[a.ref] = (a, True)
        if proba is not None:
            d["proba"] = (proba, True)
        self.v.pune_planuri(d)

    def drept_pe_plan(self):
        self.v.priveste(self.plan_activ())

    # ---- plan nou / modificat
    def plan_nou(self, fel=None, oid=None):
        if self.cmd is not None:
            alta = self.cmd["tip"] != "plan" or self.p_plan.fel != fel
            self.opreste()
            if not alta:
                return
        o = self.doc.op(oid)
        baza = self.plan_lucru if isinstance(self.plan_lucru, str) else "XY"
        self._alege(None)
        self.v.alege_corp(None)
        self.p_plan.pune(fel, o, baza)
        self.cmd = {"tip": "plan", "oid": oid}
        self.panou.setCurrentWidget(self.p_plan)
        self._arata_corpuri()
        w = self.p_plan.cota if self.p_plan.fel == "paralel" else self.p_plan.unghi
        if self.p_plan.fel == "suprafata":
            self.v.arata_puncte()
            w = self.p_plan.cota
        elif self.v.drept_pe(Plan(self.p_plan.baza.currentText())):       # privit drept, distanta nu s-ar vedea
            self.v.priveste("izo", incadreaza=False)
        self._plan_arata()
        w.setFocus()
        w.selectAll()

    def _plan_arata(self):
        d, p = self.p_plan.valori(), self.p_plan
        self._t_prev.stop()
        rau, spus, pl = "", "Clic pe un punct (centru, mijloc, capat) = planul trece prin el.", None
        pe = p.fel == "suprafata"
        if pe:
            spus = "Planul merge cu suprafata daca piesa se modifica." if p.pe else "Clic pe o suprafata plana a unui corp."
            p.fata.setText(self.doc.nume(p.pe["op"]) if p.pe else "alegeti-o pe corp")
        if pe and p.pe is None:
            pass
        elif d is None:
            rau = "Valorile marcate cu rosu nu sunt bune."
        elif d["fel"] == "inclinat" and not d["unghi"] % 180:
            rau = "La unghiul 0 planul ar fi paralel: folositi Plan paralel."
        else:
            try:
                if pe:
                    d["asezare"] = self.doc.asezare(d, self.doc.stare(self.cmd["oid"])["st"])
                pl = Plan.facut(dict(d, id=0, nume="Plan nou"))
            except EroareSolid as e:
                rau = str(e)
        p.b_ok.setEnabled(pl is not None)
        p.spune(rau or spus, bool(rau))
        self._arata_planuri(pl)
        if not pe:
            self._arata_alegere()
        self._indica()
        self._stare()
        self.v.randeaza()

    def _plan_peste(self, x, y):
        if self.p_plan.fel == "suprafata":
            f = self.v.fata_la(x, y) if x >= 0 else None
            self.v.sub_fata(f[:2] if f and self.v.corpuri[f[0]]["fete"][f[1]] else None)
        else:
            self._arata_alegere(x, y)

    def _plan_clic(self, x, y):
        if self.p_plan.fel == "suprafata":
            f = self.v.fata_la(x, y)
            if not f:
                return
            c = self.v.corpuri[f[0]]
            fp = c["fete"][f[1]]
            b = self.doc.refera(c["corp"], *self._pe_fata(f[2], fp)) if fp else None
            if b is None:
                self._indica("Suprafata aceasta nu poate fi folosita." if fp else "Suprafata aleasa nu este plana.")
                return
            self.v.sub_fata()
            self.p_plan.pe = b
            self._plan_arata()
            self.p_plan.cota.setFocus()
            self.p_plan.cota.selectAll()
            return
        q = self._arata_alegere(x, y)
        if q is not None:
            self.p_plan.din_punct(q["p"])
            self._plan_arata()

    def _plan_gata(self):
        if self.cmd is None:
            return
        self._plan_arata()
        if not self.p_plan.b_ok.isEnabled():
            return
        d, oid = self.p_plan.valori(), self.cmd["oid"]
        try:
            if oid is None:
                oid = self.plan_lucru = self.doc.fa_plan(**d)["id"]
            else:
                self.doc.modifica(oid, **d)
        except EroareSolid as e:
            self.p_plan.spune(str(e), True)
            return
        self.opreste()
        self._pune_ales(oid)

    def _plan_text(self, o):
        from .profile import nr
        if o["fel"] == "suprafata":
            pl = Plan.facut(o)
            loc = "" if pl.axa[0] == "N" else f", {pl.axa[0]} {nr(float(pl.o @ pl.axa[1]))}"
            return (f"la {nr(o['cota'])} mm de" if o["cota"] else "pe") + f" suprafata de la {self.doc.nume(o['baza']['op'])}{loc}"
        p = Plan(o["baza"])
        if o["fel"] == "paralel":
            return f"paralel cu {o['baza']}, {p.axa[0]} {nr(o['cota'])}"
        k = "xy".index(o["axa"])
        return f"{nr(o['unghi'])}° fata de {o['baza']}, in jurul axei paralele cu {p.axe[k]} " \
               f"({p.axe[1 - k]} {nr(o['loc'])}, {p.axa[0]} {nr(o['cota'])})"
