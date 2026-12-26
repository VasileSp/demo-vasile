"""Meniul Ansamblu: comanda care monteaza o piesa (un corp) pe alta, dupa reguli. Parte din Fereastra.

Se alege pe rand: un element de pe piesa, apoi locul unde vine. Dupa fiecare pereche piesa pleaca din locul ei si
se vede montata; regulile se aduna pana cand piesa este fixata cat trebuie."""
from PySide6 import QtWidgets

from . import montaj
from .solid import EroareSolid
from .vedere import C_CORP_SEL, C_SEL

TOATE = {"cerc", "muchie", "punct", "axa", "fata"}


class Ansamblu:
    # self: Fereastra (doc, v, p_mon, cmd...)
    def monteaza(self, filtru=None, oid=None):
        """Porneste comanda; oid = montajul de modificat."""
        if self.cmd is not None:
            self.opreste()
        if len(self.v.corpuri) < 2 and oid is None:
            QtWidgets.QMessageBox.information(
                self, "Ansamblu", "Pentru un montaj trebuie cel putin doua corpuri separate, vizibile.\n\n"
                "Corpurile unite la Extrude sunt o singura piesa: ca sa le montati, modificati extrudarea si alegeti "
                "\"Ramane corp separat\".")
            return
        o = self.doc.op(oid)
        self._alege(None)
        self.v.alege_corp(None)
        proba = dict(o, reguli=[dict(r) for r in o["reguli"]]) if o else \
            {"id": -1, "tip": "montaj", "corp": None, "reguli": []}
        self.cmd = {"tip": "montaj", "oid": oid, "op": proba, "pas": "a", "a": None, "ales": len(proba["reguli"]) - 1}
        self.p_mon.titlu.setText("Monteaza piesa" if o is None else "Modifica " + o["nume"])
        self.p_mon.fel.blockSignals(True)
        self.p_mon.fel.setCurrentIndex(self.p_mon.fel.findData(filtru))
        self.p_mon.fel.blockSignals(False)
        self.panou.setCurrentWidget(self.p_mon)
        self._mon_arata()

    # ---- starea comenzii
    def _mon_piesa(self):
        """Id-ul corpului care se monteaza, dupa ce a fost ales."""
        k = self.cmd["op"]["corp"]
        return next((i for i, c in self.v.corpuri.items() if k in c["corp"]["membri"]), None) if k is not None else None

    def _mon_arata(self):
        """Piesa in pozitia data de reguli, lista, mesajul si evidentierile."""
        c, p = self.cmd, self.p_mon
        op, rg = c["op"], c["op"]["reguli"]
        self._arata_corpuri()
        s = self.doc.stare(c["oid"], op if rg else None)
        rau = s["rele"].get(op["id"], "")
        self.v.alege_corp(self._mon_piesa())
        c["ales"] = min(c["ales"], len(rg) - 1)
        p.a.setChecked(c["pas"] == "a")
        p.b.setChecked(c["pas"] == "b")
        p.a.setText(self._mon_text(c["a"]) if c["a"] else "alegeti pe piesa")
        p.b.setText("alegeti locul de montaj" if c["a"] else "")
        p.b.setEnabled(c["a"] is not None)
        p.pune_reguli([self._mon_regula(r, s["st"]) for r in rg], c["ales"])
        r = rg[c["ales"]] if rg else None
        p.pune_regula(r)
        ev = [(c["a"], C_SEL)] if c["a"] else []
        if r and not c["a"]:
            try:
                ev = [(self.doc.element(r[k], s["st"]), cul) for k, cul in (("a", C_SEL), ("b", C_CORP_SEL))]
            except EroareSolid:
                pass
        self.v.arata_elemente(ev)
        c["bun"] = bool(rg) and not rau and (p.dist.valoare() is not None)
        p.b_ok.setEnabled(c["bun"])
        if rau:
            p.spune(rau + " Stergeti sau schimbati o regula.", True)
        elif not rg:
            p.spune("Piesa aleasa intai este cea care se muta.")
        else:
            n = s["libere"].get(op["id"], 0)
            p.spune("Piesa este fixata complet." if n == 0 else
                    f"Piesa mai are {self._mon_libere(n)} (rotire sau deplasare). "
                    "Adaugati inca o regula sau apasati OK.")
        self._indica()
        self._stare()
        self.v.randeaza()

    @staticmethod
    def _mon_libere(n):
        return "1 miscare libera" if n == 1 else f"{n} miscari libere"

    def _mon_text(self, el):
        return f"{el['text']}  ({self.doc.op(el['ref']['op'])['nume']})"

    def _mon_regula(self, r, st):
        try:
            a, b = (self._mon_text(self.doc.element(r[k], st)) for k in "ab")
        except EroareSolid as e:
            return f"{montaj.FELURI[r['fel']]}: {e}"
        return f"{montaj.FELURI[r['fel']]}: {a} - {b}"

    def _mon_indica(self):
        c = self.cmd
        f = self.p_mon.fel.currentData()
        ce = {"centre": "un cerc", "axe": "o suprafata cilindrica sau un cerc", "muchii": "o muchie dreapta",
              "suprafete": "o suprafata plana", "puncte": "un varf sau un cerc"}.get(
                  f, "un cerc, o muchie, un varf sau o suprafata")
        if c["pas"] == "a":
            return f"Ansamblu: alegeti {ce} de pe piesa care se monteaza." if not c["op"]["reguli"] else \
                f"Ansamblu: inca o regula - alegeti {ce} de pe piesa - sau OK. Esc = renunta."
        return "Ansamblu: alegeti locul unde vine, pe alt corp sau in desenul 2D."

    # ---- alegerea cu mouse-ul
    def _mon_tipuri(self):
        """Felurile de elemente care se pot alege acum."""
        f, a = self.p_mon.fel.currentData(), self.cmd["a"]
        t = set(montaj.ELEMENTE[f]) if f else set(TOATE)
        if a and not f:
            t = {x for x in t if montaj.fel_regula(a["tip"], x)}
        return t

    def _mon_element(self, x, y):
        c, piesa = self.cmd, self._mon_piesa()
        admise = {}
        for k, d in self.v.corpuri.items():
            if (k == piesa) if (c["pas"] == "a" and c["op"]["reguli"]) else (c["pas"] == "a" or k != piesa):
                if "el" not in d:
                    d["el"] = self.doc.elemente(d["corp"])
                admise[k] = d["el"]
        tip = self._mon_tipuri()
        el = self.v.element_la(x, y, tip, admise)
        if el is None and c["pas"] == "b":       # locul poate fi si in desenul 2D (se vede si prin corpuri)
            sch = {}
            for k, d in self.v.schite.items():
                if "el" not in d:
                    d["el"] = self.doc.elemente_schita(k, self.doc.stare(c["oid"])["st"])
                sch[k] = d["el"]
            el = self.v.element_la(x, y, tip, sch, prin=True)
        if el or not tip & {"fata", "axa"}:
            return el
        f = self.v.fata_la(x, y)
        if not f or f[0] not in admise:
            return None
        d = self.v.corpuri[f[0]]
        fp = d["fete"][f[1]]
        if fp is None:
            return self.doc.axa_la(d["corp"], f[2]) if "axa" in tip else None
        if "fata" not in tip:
            return None
        ref = self.doc.refera(d["corp"], *self._pe_fata(f[2], fp))
        return dict(self.doc.element(ref, d["corp"]["st"]), fata=f[1]) if ref else None

    def _mon_peste(self, x, y):
        self.v.sub_element(self._mon_element(x, y) if x >= 0 else None)

    def _mon_clic(self, x, y):
        c = self.cmd
        el = self._mon_element(x, y)
        self.v.sub_element()
        if el is None:
            return
        op = c["op"]
        if c["pas"] == "a":
            c["a"], c["pas"] = el, "b"
            if not op["reguli"]:
                op["corp"] = el["ref"]["op"]
        else:
            r, bun = self.doc.regula(op, c["a"]["ref"], el["ref"], c["oid"], self.p_mon.fel.currentData())
            op["reguli"].append(r)
            c.update(a=None, pas="a", ales=len(op["reguli"]) - 1)
        self._mon_arata()

    # ---- panoul
    def _mon_cere(self, ce):
        c = self.cmd
        if ce == "a":                            # se alege din nou elementul de pe piesa
            c["a"], c["pas"] = None, "a"
            if not c["op"]["reguli"]:
                c["op"]["corp"] = None
        self._mon_arata()

    def _mon_ales(self, k):
        if self.cmd is not None and k >= 0:
            self.cmd["ales"] = k
            self._mon_arata()

    def _mon_actiune(self, ce):
        c, p = self.cmd, self.p_mon
        if c is None or not c["op"]["reguli"]:
            return
        rg = c["op"]["reguli"]
        r = rg[c["ales"]]
        if ce == "sterge":
            rg.pop(c["ales"])
            if not rg:
                c["op"]["corp"], c["a"], c["pas"] = None, None, "a"
        elif ce == "intoarce":
            r["sens"] = -r["sens"]
        else:
            if p.dist.valoare() is not None:
                r["dist"] = p.dist.valoare()
            if r["fel"] == "muchii":
                r["mod"] = p.mod.currentData()
        self._mon_arata()

    def _mon_gata(self):
        if self.cmd is None or not self.cmd["bun"]:
            return
        op, oid = self.cmd["op"], self.cmd["oid"]
        if oid is None:
            oid = self.doc.monteaza(op["corp"], op["reguli"])["id"]
        else:
            self.doc.modifica(oid, reguli=op["reguli"], corp=op["corp"])
        self.opreste()
        self._pune_ales(oid)
