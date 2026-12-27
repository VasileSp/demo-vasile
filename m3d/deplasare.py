"""Tabul Deplasare: un corp mutat pe X, Y, Z, dus cu un punct al lui intr-un punct, rotit in jurul unei axe sau asezat cu o
suprafata pe un plan. Parte din Fereastra.

Cat se alege ceva de pe corp, el se vede unde era; dupa aceea, unde ajunge."""
import numpy as np

from . import solid
from .profile import nr
from .solid import EroareSolid
from .vedere import C_SEL

AXE = ("X", "Y", "Z")


class Deplasare:
    # self: Fereastra (doc, v, p_muta, cmd...)
    def muta(self, mod="translatie", axa=None, oid=None):
        """Porneste comanda; axa = 0, 1, 2 sau "m" (la rotatie); oid = deplasarea de modificat."""
        if self.cmd is not None:
            alta = self.cmd["tip"] != "muta" or (self.p_muta.mod(), self.p_muta.axa.currentData()) != (mod, axa if axa is not None else 2)
            self.opreste()
            if not alta:
                return
        o, ales, p = self.doc.op(oid), self._oid(), self.p_muta
        corp = self.doc.corp_al(ales) if ales is not None and "schita" not in self.doc.op(ales) else None
        self._alege(None)
        self.v.alege_corp(None)
        self.v.sub_cursor()
        self.cmd = {"tip": "muta", "oid": oid, "op": None, "pas": "corp", "corp": None, "a": None, "b": None, "m": None, "pct": None,
                    "fata": None}
        self._arata_corpuri()
        if not self.v.corpuri:
            self.opreste()
            self._indica("Pentru o deplasare trebuie intai un corp vizibil.")
            return
        p.titlu.setText("Modifica " + o["nume"] if o else "Deplaseaza un corp")
        p.pune_planuri(self._mut_planuri())
        p.pune(o, mod, axa, self.plan_activ().ref)
        self.panou.setCurrentWidget(p)
        c = self.cmd
        if o:
            c.update({k: o[k] for k in ("corp", "a", "b", "fata")})
            if isinstance(o["axa"], dict):
                c["m"] = o["axa"]["m"]
            if isinstance(o["prin"], dict):
                c["pct"] = o["prin"]["pct"]
        elif corp and corp["id"] in self.v.corpuri:
            c["corp"] = corp["id"]
        elif len(self.v.corpuri) == 1:
            c["corp"] = next(iter(self.v.corpuri))
        self._mut_urmeaza()
        self._mut_arata()

    def _mut_planuri(self):
        """Planurile de dinaintea operatiei."""
        st, oid = [], self.cmd["oid"]
        for o in self.doc.ops:
            if o["id"] == oid:
                break
            st.append(o["id"])
        return [x for x in self.planuri() if isinstance(x[1], str) or x[1] in st]

    def _mut_urmeaza(self):
        """Ce mai este de ales in vedere."""
        c, p = self.cmd, self.p_muta
        mod = p.mod()
        if mod == "punct":
            c["pas"] = "a" if c["a"] is None else "b"
        elif mod == "asaza":
            c["pas"] = "fata" if c["fata"] is None else "gata"
        elif c["corp"] is None:
            c["pas"] = "corp"
        elif mod == "rotatie" and p.axa.currentData() == "m" and c["m"] is None:
            c["pas"] = "axa"
        elif mod == "rotatie" and p.axa.currentData() != "m" and p.prin.currentData() == "pct" and c["pct"] is None:
            c["pas"] = "prin"
        else:
            c["pas"] = "gata"

    # ---- starea comenzii
    def _mut_st(self):
        return self.doc.stare(self.cmd["oid"])["st"]

    def _mut_corp(self):
        """Corpul mutat, asa cum era inainte."""
        k = self.cmd["corp"]
        return next((c for c in self.doc.stare(self.cmd["oid"])["corpuri"] if k in c["membri"]), None) if k is not None else None

    def _mut_date(self):
        """Datele operatiei; None = mai este ceva de ales, False = o valoare gresita."""
        c, p = self.cmd, self.p_muta
        v, mod = p.valori(), p.mod()
        if v is None:
            return False
        d = dict(dict.fromkeys(self.doc.DATE_MUTA), mod=mod, corp=c["corp"])
        if mod == "translatie":
            d["d"] = v["d"]
        elif mod == "punct":
            if c["a"] is None or c["b"] is None:
                return None
            d.update(a=c["a"], b=c["b"] if c["b"].get("pct") else {"d": v["la"]})
        elif mod == "asaza":
            if c["fata"] is None:
                return None
            d.update(fata=c["fata"], plan=v["plan"], sens=v["sens"])
        else:
            m, prin = v["axa"] == "m", v["prin"]
            if (m and c["m"] is None) or (not m and prin == "pct" and c["pct"] is None):
                return None
            d.update(axa={"m": c["m"]} if m else v["axa"], prin=None if m else {"pct": c["pct"]} if prin == "pct" else prin,
                     unghi=v["unghi"])
        return d if c["corp"] is not None else None

    def _mut_puncte(self):
        """Punctele care se pot alege la pasul acesta (`_toate_pct` le ia din comanda)."""
        c, st = self.cmd, self._mut_st()
        k = self._mut_vazut()
        if c["pas"] == "a":
            return [q for x in self.v.corpuri for q in self._pct_corp(x)]
        if c["pas"] not in ("b", "prin"):
            return []
        out = [q for s in self.v.schite if s in st for q in self._pct_desen(s)]
        out += [q for x in self.v.corpuri if x != k or c["pas"] == "prin" for q in self._pct_corp(x)]
        out += [dict(ref={"op": i, "pct": "axe"}, fel="centru", p=a["p"], text=self.doc.op(i)["nume"], el=None)
                for i, a in self.v.axe.items() if i in st]
        return out + [dict(ref=None, fel="capat", p=np.zeros(3), text="originea", el=None)] * (c["pas"] == "b")

    def _mut_vazut(self):
        """Corpul mutat, dintre cele din vedere."""
        k = self.cmd["corp"]
        return next((i for i, x in self.v.corpuri.items() if k in x["corp"]["membri"]), None) if k is not None else None

    def _mut_arata(self):
        c, p = self.cmd, self.p_muta
        if c is None or c["tip"] != "muta":
            return
        self._t_prev.stop()
        rau, spus, axa, el = "", "", (), []
        corp, st, d = self._mut_corp(), self._mut_st(), self._mut_date()
        c["bun"], c["op"], M = None, None, None
        if d is False:
            rau = "Valorile marcate cu rosu nu sunt bune."
        elif d:
            try:
                M = self.doc.matrice_muta(d, corp, st)
                o = dict(d, tip="muta", id=-1 if c["oid"] is None else c["oid"], vizibil=True)
                rau = self.doc.stare(c["oid"], o)["rele"].get(o["id"], "")
                if not rau and np.allclose(M, np.eye(4), atol=1e-9):
                    spus = "Corpul este deja acolo." if d["mod"] in ("punct", "asaza") else "Scrieti cat se deplaseaza." \
                        if d["mod"] == "translatie" else "Scrieti unghiul."
                elif not rau:
                    c["bun"] = d
                    if c["pas"] in ("b", "gata"):
                        c["op"] = o
                    q = M[:3, :3] @ self.doc._mijloc(corp["forma"]) + M[:3, 3] - self.doc._mijloc(corp["forma"])
                    spus = "Mijlocul corpului " + ("ramane pe loc." if np.linalg.norm(q) < 1e-6 else
                                                   "se muta cu " + ", ".join(f"{a} {nr(x)}" for a, x in zip(AXE, q) if abs(x) > 5e-4) + ".")
            except EroareSolid as e:
                rau = str(e)
        self._arata_corpuri()
        p.b_corp.setText(self.doc.nume(c["corp"]) if corp else "alegeti corpul")
        for k, b, gol in (("a", p.b_a, "alegeti punctul"), ("pct", p.b_prin, "alegeti punctul")):
            b.setText(self._mut_punct(c[k], st) if c[k] else gol)
        p.b_b.setText("" if c["a"] is None else "alegeti locul" if c["b"] is None else self._mut_punct(c["b"]["pct"], st) if c["b"].get("pct")
                      else "la coordonatele de mai jos")
        p.b_b.setEnabled(c["a"] is not None)
        p.b_fata.setText(self.doc.nume(c["fata"]["op"]) if c["fata"] else "alegeti-o pe corp")
        try:
            if c["m"]:
                e = self.doc.element(c["m"], st)
                p.b_m.setText(f"{e['text']}  ({self.doc.nume(c['m']['op'])})")
            else:
                p.b_m.setText("alegeti-o in vedere")
            if d and d["mod"] == "rotatie":
                q, u = self.doc.axa_mutarii(d, corp, st)
                a, b = solid.cutie(corp["forma"])
                L = 0.75 * float(np.linalg.norm(b - a))
                q = q + u * float(((a + b) / 2 - q) @ u)
                axa = [(q - u * L, q + u * L)]
            if c["fata"] and c["pas"] == "fata":
                el = [(self.doc.element(c["fata"], st), C_SEL)]
        except EroareSolid as e:
            rau = rau or str(e)
        for k, b in (("corp", p.b_corp), ("a", p.b_a), ("b", p.b_b), ("axa", p.b_m), ("prin", p.b_prin), ("fata", p.b_fata)):
            b.setChecked(c["pas"] == k)
        p.form.setRowVisible(p.xyz_cap, p.mod() == "punct" and c["a"] is not None)
        for w in p.la:
            p.form.setRowVisible(w, p.mod() == "punct" and c["a"] is not None)
        self.v.arata_elemente(el)
        self.v.alege_axe(axa)
        k = self._mut_vazut()
        self.v.alege_corp(k)
        c["puncte"] = self._mut_puncte()
        self._arata_alegere()
        if c["op"] and k in self.v.corpuri:
            self.v.cuprinde(solid.cutie(self.v.corpuri[k]["forma"]))
        p.b_ok.setEnabled(c["bun"] is not None)
        p.spune(rau or spus or {"corp": "Clic pe corpul care se deplaseaza.", "a": "Clic pe un punct al corpului: centru, mijloc sau capat.",
                                "b": "Clic pe punctul unde vine, sau scrieti coordonatele.",
                                "axa": "Clic pe o muchie dreapta, o linie din desen, un cerc sau o gaura.",
                                "prin": "Clic pe punctul prin care trece axa.",
                                "fata": "Clic pe suprafata plana care se asaza pe plan."}.get(c["pas"], ""), bool(rau))
        self._indica()
        self._stare()
        self.v.randeaza()

    def _mut_punct(self, ref, st):
        try:
            q = self.doc.punct(ref, st)
        except EroareSolid as e:
            return str(e)
        return q.text + ("" if ref["pct"] == "axe" else f"  ({self.doc.nume(ref['op'])})")

    def _mut_indica(self):
        c, mod = self.cmd, self.p_muta.mod()
        t = {"corp": "clic pe corpul care se deplaseaza.", "a": "clic pe punctul de pe corp care trebuie dus altundeva.",
             "b": "clic unde vine punctul: alt punct, o suprafata sau oriunde in planul de lucru." +
                  (" Alt clic il muta. Enter sau OK = gata." if c["b"] else ""),
             "axa": "clic pe muchia, linia, cercul sau gaura in jurul careia se roteste.",
             "prin": "clic pe punctul prin care trece axa.", "fata": "clic pe suprafata corpului care se asaza pe plan."}.get(c["pas"])
        return f"{self.p_muta.MODURI[mod]}: " + (t or "verificati datele, apoi Enter sau OK. Esc = renunta.")

    # ---- mouse
    def _mut_axa_la(self, x, y):
        """Elementul cu directie de sub cursor: muchie, cerc, linie din desen sau suprafata cilindrica."""
        e = self.v.element_la(x, y, {"cerc", "muchie"}, {k: self._el_corp(k) for k in self.v.corpuri})
        if e is None:
            st, sch = self._mut_st(), {}
            for k, d in self.v.schite.items():
                if k in st:
                    if "el" not in d:
                        d["el"] = self.doc.elemente_schita(k, st)
                    sch[k] = d["el"]
            e = self.v.element_la(x, y, {"cerc", "muchie"}, sch, prin=True)
        if e is None:
            f = self.v.fata_la(x, y)
            if f and self.v.corpuri[f[0]]["fete"][f[1]] is None:
                e = self.doc.axa_la(self.v.corpuri[f[0]]["corp"], f[2])
        return e

    def _mut_loc(self, x, y):
        """Punctul unde vine: unul important, altfel de pe suprafata altui corp sau din planul de lucru, rotunjit."""
        q = self._alege_punct(x, y)[0]
        if q is not None:
            return q
        g, f, pl = self._pas_grila(), self.v.fata_la(x, y), self.plan_activ()
        if f and f[0] != self._mut_vazut():
            fp, p = self.v.corpuri[f[0]]["fete"][f[1]], np.round(f[2] / g) * g
            if fp:                               # rotunjit in lungul suprafetei, nu in afara ei
                p = p - fp[1] * float((p - fp[0]) @ fp[1])
            return dict(ref=None, fel="capat", p=p, text="pe suprafata", el=None)
        z = self.v.pe_plan(x, y, pl)
        return None if z is None else dict(ref=None, fel="capat", p=pl.p3([np.round(np.array(z) / g) * g])[0], text="in planul de lucru",
                                           el=None)

    def _mut_peste(self, x, y):
        c = self.cmd
        if x < 0 or c["pas"] == "gata":
            self.v.sub_cursor()
            return
        if c["pas"] in ("a", "prin"):
            self._arata_alegere(x, y)
        elif c["pas"] == "b":
            q = self._mut_loc(x, y)
            self._pune_puncte(self._toate_pct() if len(self._toate_pct()) <= 800 else [], q)
        elif c["pas"] == "axa":
            self.v.sub_element(self._mut_axa_la(x, y))
        else:
            f = self.v.fata_la(x, y)
            self.v.sub_fata(f[:2] if f and (c["pas"] == "corp" or self.v.corpuri[f[0]]["fete"][f[1]]) else None)

    def _mut_clic(self, x, y):
        c, p = self.cmd, self.p_muta
        pas = c["pas"]
        if pas == "corp":
            f = self.v.fata_la(x, y)
            if not f:
                return
            c["corp"] = self.v.corpuri[f[0]]["corp"]["id"]
        elif pas == "fata":
            f = self._gau_plana(x, y)
            corp = f and self.v.corpuri[f[0]]["corp"]
            b = f and self.doc.refera(corp, *self._pe_fata(f[2], self.v.corpuri[f[0]]["fete"][f[1]]))
            if not b:
                return
            c.update(fata=b, corp=corp["id"])
        elif pas == "axa":
            e = self._mut_axa_la(x, y)
            if e is None:
                return
            c["m"] = e["ref"]
        elif pas in ("a", "prin"):
            q = self._arata_alegere(x, y)
            if q is None:
                return
            if pas == "prin":
                c["pct"] = dict(q["ref"])
            else:
                corp = next(i["corp"] for i in self.v.corpuri.values() if q["ref"]["op"] in i["corp"]["membri"])
                c.update(a=dict(q["ref"]), corp=corp["id"])
                if c["b"] is None:
                    p.pune_la(q["p"])
        elif pas == "b":
            q = self._mut_loc(x, y)
            if q is None:
                return
            p.pune_la(q["p"])
            c["b"] = {"pct": dict(q["ref"])} if q["ref"] else {"d": [float(v) for v in q["p"]]}
        else:
            return
        self.v.sub_cursor()
        self._mut_urmeaza()
        self._mut_arata()
        if c["pas"] == "gata":
            p.la_valoare()

    # ---- panoul
    def _mut_actiune(self, ce):
        c = self.cmd
        if c is None or c["tip"] != "muta":
            return
        if ce == "mod":
            self._mut_urmeaza()
        elif ce == "mana":                       # coordonatele scrise: nu mai urmeaza punctul ales
            c["b"] = {"d": None}
            self._t_prev.start()
            return
        elif c["pas"] == ce and (ce != "corp" or c["corp"] is not None):
            self._mut_urmeaza()
        else:
            c["pas"] = ce
        self._mut_arata()

    def _mut_gata(self):
        if self.cmd is None:
            return
        self._mut_arata()
        d, oid = self.cmd["bun"], self.cmd["oid"]
        if d is None:
            return
        try:
            if oid is None:
                d = dict(d)
                oid = self.doc.muta(d.pop("corp"), d.pop("mod"), **d)["id"]
            else:
                self.doc.modifica(oid, **d)
        except EroareSolid as e:
            self.p_muta.spune(str(e), True)
            return
        self.opreste()
        self._pune_ales(oid)

    def _mut_text(self, o):
        """Deplasarea, in cuvinte, pentru arbore."""
        st = self.doc.stare(o["id"])["st"]
        if o["mod"] == "translatie":
            return ", ".join(f"{a} {nr(x)}" for a, x in zip(AXE, o["d"]) if x)
        if o["mod"] == "punct":
            b = o["b"]
            return f"{self._mut_punct(o['a'], st)} in " + (self._mut_punct(b["pct"], st) if b.get("pct") else
                                                           "(" + "; ".join(nr(x) for x in b["d"]) + ")")
        if o["mod"] == "asaza":
            try:
                return f"asezat pe planul {self.doc.plan_ref(o['plan']).nume}"
            except EroareSolid as e:
                return str(e)
        if isinstance(o["axa"], dict):
            try:
                return f"{nr(o['unghi'])}° in jurul: {self.doc.element(o['axa']['m'], st)['text']}"
            except EroareSolid as e:
                return str(e)
        p = o["prin"]
        return f"{nr(o['unghi'])}° in jurul axei {AXE[o['axa']]}, prin " + (
            "mijlocul corpului" if p == "mijloc" else "origine" if p == "origine" else self._mut_punct(p["pct"], st))
