"""Punctele importante (centre, mijlocuri, capete) puse in evidenta cu mouse-ul si comanda Axe. Parte din Fereastra."""
from .profile import nr
from .solid import EroareSolid

MULTE = 800                                       # peste atatea puncte se arata numai cele de sub cursor


class Puncte:
    # self: Fereastra (doc, v, p_axe, cmd...)
    # ---- punctele
    def _pct_desen(self, sid):
        s = self.v.schite[sid]
        if "pct" not in s:
            s["pct"] = self.doc.puncte_desen(sid)
        return s["pct"]

    def _el_corp(self, k):
        d = self.v.corpuri[k]
        if "el" not in d:
            d["el"] = self.doc.elemente(d["corp"])
        return d["el"]

    def _pct_corp(self, k):
        d = self.v.corpuri[k]
        if "pct" not in d or d.get("pct_el") is not self._el_corp(k):
            d["pct"], d["pct_el"] = self.doc.puncte_corp(d["corp"], self._el_corp(k)), self._el_corp(k)
        return d["pct"]

    def _pct_forma(self, sid, profil=None, linie=None):
        """Punctele unui profil sau ale unei singure linii din desen."""
        el = set(profil.cheie) if profil else {linie}
        return [p for p in self._pct_desen(sid) if p["el"] in el] if sid in self.v.schite else []

    def _muchie_la(self, x, y):
        """Muchia de corp de sub cursor -> (corpul, elementul) sau None."""
        e = self.v.element_la(x, y, {"cerc", "muchie"}, {k: self._el_corp(k) for k in self.v.corpuri}) \
            if self.v.corpuri else None
        return e and (next(k for k in self.v.corpuri if any(q is e for q in self._el_corp(k))), e)

    def _pct_muchie(self, k, e):
        r = e["ref"]
        lipite = [p for p in self._pct_corp(k) if e["linie"] is not None and p["fel"] == "capat" and
                  min(abs(p["p"] - c).max() for c in (e["linie"][0], e["linie"][-1])) < 1e-6]
        return [p for p in self._pct_corp(k) if p["ref"]["op"] == r["op"] and p["ref"]["el"] == r["el"] and
                p["ref"]["la"] == r["la"] and p["fel"] != "capat"] + lipite

    def _arata_pct(self, x, y, linie=None, profil=None, interior=False):
        """In afara comenzilor: punctele formei alese, ale celei de sub cursor si ale muchiei de sub cursor."""
        p = self._pct_forma(self.sel[0], self.sel[1]) if self.sel else []
        if x >= 0:
            m = self._muchie_la(x, y)
            if profil and not (m and interior):  # muchia de sub cursor, inaintea formei de dedesubt
                p = p + self._pct_forma(*profil)
            elif linie:
                p = p + self._pct_forma(linie[0], None, linie[1])
            if m:
                p = p + self._pct_muchie(*m)
        p = list({id(q): q for q in p}.values())
        ales = self.v.punct_la(x, y, p) if x >= 0 else None
        self._pune_puncte(p, ales)
        return ales

    def _pune_puncte(self, p, ales):
        if ales and "ecran" not in ales:
            ales.update(ecran=True, text=f"{ales['text']}   {self._coord(ales['p'])}")
        if self.v.arata_puncte(p, ales):
            self.v.render()

    @staticmethod
    def _coord(p):
        return "  ".join(f"{a} {nr(v)}" for a, v in zip("XYZ", p) if a != "Z" or abs(v) > 1e-6)

    # ---- alegerea unui punct intr-o comanda
    def _toate_pct(self):
        """Punctele care se pot alege acum: din desene, de pe corpuri si locurile unde se taie axele."""
        c = self.cmd
        if "puncte" not in c:
            st = self.doc.stare(c["oid"])["st"]
            p = [q for s in self.v.schite if s in st for q in self._pct_desen(s)]
            p += [q for k in self.v.corpuri for q in self._pct_corp(k)]
            if c["oid"] is not None:             # la modificare, numai ce exista inaintea operatiei
                p = [q for q in p if q["ref"]["op"] in st]
            p += [dict(ref={"op": k, "pct": "axe"}, fel="centru", p=a["p"], text=self.doc.op(k)["nume"], el=None)
                  for k, a in self.v.axe.items() if k in st] if c["tip"] != "axe" else []
            c["puncte"] = p
        return c["puncte"]

    def _alege_punct(self, x, y):
        """Punctul de sub cursor; pe un cerc sau pe o linie, departe de puncte: centrul, respectiv mijlocul lor."""
        p = self._toate_pct()
        q, local = self.v.punct_la(x, y, p), []
        if q is None or len(p) > MULTE:
            ln, m = self.v.linie_la(x, y), self._muchie_la(x, y)
            local = (self._pct_forma(ln[0], None, ln[1]) if ln else []) + (self._pct_muchie(*m) if m else [])
            chei = {tuple(a["ref"].items()) for a in local}
            local = [b for b in p if tuple(b["ref"].items()) in chei] if chei else []
            q = q or next((a for f in ("centru", "mijloc") for a in local if a["fel"] == f), None)
        return q, p if len(p) <= MULTE else local

    def _arata_alegere(self, x=-1, y=-1):
        q, p = self._alege_punct(x, y) if x >= 0 else (None, self._toate_pct())
        self._pune_puncte(p if len(p) <= MULTE else [], q)
        return q

    # ================================================== Axe
    def axe(self, oid=None):
        """Fiecare clic pe un punct traseaza doua axe prin el; oid = axele carora li se schimba punctul."""
        if self.cmd is not None:
            alta = self.cmd["tip"] != "axe"
            self.opreste()
            if not alta:
                return
        self._alege(None)
        self.v.alege_corp(None)
        o = self.doc.op(oid)
        self.cmd = {"tip": "axe", "oid": oid}
        self.p_axe.titlu.setText("Modifica " + o["nume"] if o else "Axe printr-un punct")
        self.p_axe.plan.setCurrentIndex(self.p_axe.plan.findData(o["plan"]) if o else 0)
        self.p_axe.spune("Clic pe alt punct: axele se muta acolo." if o else "Clic pe un punct: centru, mijloc sau capat.")
        self.panou.setCurrentWidget(self.p_axe)
        self._arata_corpuri()
        self._arata_alegere()
        self._indica()
        self._stare()
        self.v.randeaza()

    def _axe_peste(self, x, y):
        self._arata_alegere(x, y)

    def _axe_clic(self, x, y):
        q = self._arata_alegere(x, y)
        if q is None:
            return
        plan, oid = self.p_axe.plan.currentData(), self.cmd["oid"]
        try:
            if oid is not None:
                self.doc.modifica(oid, punct=dict(q["ref"]),
                                  plan=plan or self.doc.punct(q["ref"], self.doc.stare(oid)["st"]).plan)
                self.opreste()
                self._pune_ales(oid)
                return
            o = self.doc.axe(q["ref"], plan)
        except EroareSolid as e:
            self.p_axe.spune(str(e), True)
            return
        self.reface_tot()
        self.p_axe.spune(f"{o['nume']}: {q['text']}.\nClic pe alt punct = alte axe. Gata = inchide.")

    def _axe_gata(self):
        oid = self.cmd["oid"]
        if oid is not None and self.p_axe.plan.currentData():
            self.doc.modifica(oid, plan=self.p_axe.plan.currentData())
        self.opreste()

    def _axe_text(self, o):
        """Punctul prin care trec axele, in cuvinte."""
        try:
            q = self.doc.punct(o["punct"], self.doc.stare(o["id"])["st"])
        except EroareSolid as e:
            return str(e)
        return f"{q.text} ({self._coord(q.p)})"

    def _arata_axe(self):
        st = self.doc.stare()["st"]
        self.v.pune_axe({o["id"]: (st[o["id"]]["p0"], self.doc.plan_ref(o["plan"])) for o in self.doc.ops
                         if o["tip"] == "axe" and o["vizibil"] and o["id"] in st})
