"""Comenzile care lucreaza cu forme intregi: Sterge 2D, Copiaza forma 2D, Copiaza corp sau gol 3D. Parte din Fereastra."""
import numpy as np

from . import solid
from .profile import nr
from .solid import EroareSolid, Plan

ROSU = "#d6453d"


class Copiere:
    # self: Fereastra (doc, v, p_st, p_cop, cmd...)
    # ================================================== Sterge 2D
    def sterge_2d(self):
        """Se aleg formele cu clic (inca un clic = se scoate din lista), OK le sterge pe toate odata."""
        if self.cmd is not None:
            alta = self.cmd["tip"] != "sterge2d"
            self.opreste()
            if not alta:
                return
        sel = self.sel
        self._alege(None)
        self.cmd = {"tip": "sterge2d", "oid": None, "ales": []}
        self.panou.setCurrentWidget(self.p_st)
        if sel:
            self._st_pune(sel[0], sel[1].cheie[0], sel[1])
        self._st_arata()

    def _st_elemente(self, sid, i, profil):
        """Elementele de sters pentru linia i / profilul de sub cursor, dupa ce s-a ales in panou."""
        fel = self.p_st.fel()
        if fel == "linie" or profil is None:
            return (i,) if i is not None else ()
        return tuple(self.doc.elemente_forma(sid, profil.cheie, interior=fel == "tot"))

    def _st_pune(self, sid, i, profil):
        e = self._st_elemente(sid, i, profil)
        if e:
            a = self.cmd["ales"]
            a.remove((sid, e)) if (sid, e) in a else a.append((sid, e))

    def _st_sub(self, x, y):
        ln = self.v.linie_la(x, y, aux=True)
        if self.p_st.fel() == "linie":
            return (ln[0], ln[1], None) if ln else None
        r = self.v.profil_la(x, y)
        if ln and (r is None or r[1] is None):   # linie deschisa sau axa: se sterge singura
            return ln[0], ln[1], None
        return (r[0], ln[1] if ln else None, r[1]) if r and r[1] else None

    def _st_linii(self, sid, e):
        s = self.v.schite.get(sid)
        return [s["plan"].p3(s["schita"].puncte[i]) for i in e] if s else []

    def _st_peste(self, x, y):
        r = self._st_sub(x, y) if x >= 0 else None
        self.v.sub_linii(self._st_linii(r[0], self._st_elemente(*r)) if r else ())

    def _st_clic(self, x, y):
        r = self._st_sub(x, y)
        if r:
            self._st_pune(*r)
            self._st_arata()

    def _st_arata(self):
        a = self.cmd["ales"]
        self.v.contururi([ln for sid, e in a for ln in self._st_linii(sid, e)], ROSU)
        n = len({(sid, i) for sid, e in a for i in e})
        folosit = [o["nume"] for o in self.doc.ops if o.get("profil") and
                   any(o["schita_id"] == sid and set(o["profil"]) & set(e) for sid, e in a)]
        self.p_st.b_ok.setEnabled(bool(a))
        self.p_st.spune(("" if not a else f"De sters: {len(a)} {'forma' if len(a) == 1 else 'forme'} ({n} linii). ") + (
            f"{', '.join(folosit)} raman asa cum sunt." if folosit else "" if a else
            "Clic pe forma pe care vreti sa o stergeti."))
        self._indica()
        self._stare()
        self.v.randeaza()

    def _st_gata(self):
        a = self.cmd["ales"] if self.cmd else []
        if not a:
            return
        d = {}
        for sid, e in a:
            d.setdefault(sid, set()).update(e)
        self.doc.sterge_2d(d)
        self.opreste()

    def _adu_inapoi(self):
        o = self.doc.op(self._oid())
        if o and o.get("sterse") and self.cmd is None:
            self.doc.modifica(o["id"], sterse=[])
            self.reface_tot()
            self._ales_in_arbore()

    # ================================================== Copiere
    def copiaza(self, fel=None, oid=None):
        """fel: "2d" sau "3d"; oid = copia de modificat."""
        if self.cmd is not None:
            self.opreste()
        o, sel, ales = self.doc.op(oid), self.sel, self._oid()
        if o:
            fel = "2d" if o["tip"] == "copie2d" else "3d"
        self._alege(None)
        self.v.alege_corp(None)
        self.v.sub_cursor()
        self.cmd = {"tip": "copiere", "oid": oid, "fel": fel, "pas": "ce", "ce": None, "bun": None}
        p = self.p_cop
        p.titlu.setText("Modifica " + o["nume"] if o else
                        "Copiaza o forma 2D" if fel == "2d" else "Copiaza un corp sau un gol")
        p.pune(fel, o)
        self.panou.setCurrentWidget(p)
        self._arata_corpuri()
        if o:
            self.cmd["ce"] = {"sid": o["din"], "elemente": tuple(o["elemente_sursa"])} if fel == "2d" else \
                {"sursa": o["sursa"]}
        elif fel == "2d" and sel:
            self.cmd["ce"] = {"sid": sel[0], "profil": sel[1]}
        elif fel == "3d" and ales is not None and self.doc.corp_al(ales):
            self._cop_sursa(ales)
        if o:
            self.cmd["pas"] = "gata"
        else:
            self._cop_urmeaza()
        self._cop_arata()

    def _cop_urmeaza(self):
        """Ce mai este de ales in vedere: forma, apoi centrul sau axele."""
        c, p = self.cmd, self.p_cop
        c["pas"] = "ce" if c["ce"] is None else "gata"
        if c["ce"] is None or p.mod.currentData() == "liniar" or p.pct:
            return
        axe = [q for q in self._toate_pct() if q["ref"]["pct"] == "axe"]
        if len(axe) == 1 and p.mod.currentData() != "circular":
            self._cop_pune_punct(axe[0]["ref"])      # o singura pereche de axe in piesa: acelea
        else:
            c["pas"] = "centru"

    def _cop_pune_punct(self, ref):
        p = self.p_cop
        p.pct = dict(ref)
        if self.cmd["fel"] == "3d" and p.mod.currentData() == "circular":
            n = self.doc.punct(ref, self.doc.stare(self.cmd["oid"])["st"]).n
            p.axa.setCurrentText("XYZ"[int(np.argmax(np.abs(n)))])      # se roteste in planul formei alese
            p._randuri()

    def _cop_sursa(self, oid):
        """Golul ales ramane gol; orice altceva inseamna corpul intreg."""
        o = self.doc.op(oid)
        if o["tip"] == "gol":
            self.cmd["ce"] = {"sursa": oid}
        else:
            self.cmd["ce"] = {"sursa": self.doc.corp_al(oid)["id"]}

    def _cop_elemente(self):
        c = self.cmd["ce"]
        return list(c["elemente"]) if "elemente" in c else \
            self.doc.elemente_forma(c["sid"], c["profil"].cheie, self.p_cop.interior.isChecked())

    def _cop_arata(self):
        c, p = self.cmd, self.p_cop
        if c is None or c["tip"] != "copiere":
            return
        self._t_prev.stop()
        rau, spus, linii, forme = "", "", [], []
        axe = self._cop_punct()
        ce, d = c["ce"], p.valori()
        c["bun"], c["op"] = None, None
        p.ce.setChecked(c["pas"] == "ce")
        p.b_centru.setChecked(c["pas"] == "centru")
        if ce is None:
            p.ce.setText("alegeti forma in desen" if c["fel"] == "2d" else "alegeti corpul sau golul")
        elif c["fel"] == "2d":
            nume = self.doc.op(ce["sid"])["nume"]
            p.ce.setText(f"{ce['profil'].descriere()}  ({nume})" if "profil" in ce else f"forma din {nume}")
        else:
            p.ce.setText(self.doc.nume(ce["sursa"]))
        p.form.setRowVisible(p.interior, c["fel"] == "2d" and (ce is None or "profil" in ce))
        if ce is None:
            spus = "Alegeti ce se copiaza."
        elif d is None:
            rau = "Valorile marcate cu rosu nu sunt bune."
        else:
            try:
                if d["mod"] in ("oglinda", "simetric") and not d["pct"]:
                    spus = "Alegeti axa: clic pe ea sau pe un punct (centru, mijloc, capat) prin care sa treaca."
                elif d["mod"] == "liniar" and not any(d["d"]):
                    spus = "Scrieti cat se deplaseaza fiecare copie."
                elif d["mod"] == "circular" and (not d["unghi"] or abs(d["n"] * d["unghi"]) > 360 - 1e-6):
                    rau = "Unghiul trebuie sa fie diferit de 0." if not d["unghi"] else \
                        (f"Copiile ar veni peste original: la {nr(abs(d['unghi']))}° incap cel mult "
                         f"{max(int((360 - 1e-6) / abs(d['unghi'])), 0)}.")
                elif c["fel"] == "2d":
                    date = dict(din=ce["sid"], elemente_sursa=self._cop_elemente(), **d)
                    date = self.doc.cu_punct_2d(date, c["oid"])
                    date["n"] = self.doc.cate(date)
                    sc = self.doc.schita_copie(date)
                    pl = self.doc.plan(self.doc.op(ce["sid"]))
                    linii = [pl.p3(P) for P in sc.puncte]
                    c["bun"] = dict(date, schita=sc)
                else:
                    n = self.doc.cate(d)
                    d.pop("n")
                    self._cop_verifica(ce["sursa"], n, d)
                    forme = self._cop_forme(ce["sursa"], n, d)
                    c["bun"] = dict(d, n=n)
                if c["bun"]:
                    n = c["bun"]["n"]
                    spus = f"{n} {'copie' if n == 1 else 'copii'} pe langa original."
            except EroareSolid as e:
                rau = str(e)
        gol = c["fel"] == "3d" and ce and self.doc.op(ce["sursa"])["tip"] == "gol"
        p.form.setRowVisible(p.uneste, c["fel"] == "3d" and not gol)
        (self.v.unealta if gol else lambda f: self.v.previzualizeaza(*f))(forme)
        self.v.alege_axe(axe)
        if c["pas"] == "centru":
            self._arata_alegere()
        else:
            self._pune_puncte([], None)
        self.v.contururi(linii + (self._st_linii(ce["sid"], self._cop_elemente()) if ce and c["fel"] == "2d" else []))
        if ce and c["fel"] == "3d":
            k = self.doc.corp_al(ce["sursa"])
            self.v.alege_corp(k and k["id"])
        self.v.cuprinde([q for ln in linii for q in ln] if linii else
                        [q for f in forme for q in solid.cutie(f)])
        p.b_ok.setEnabled(c["bun"] is not None)
        p.spune(rau or spus, bool(rau))
        self._indica()
        self._stare()
        self.v.randeaza()

    def _cop_punct(self):
        """Centrul sau axele, scrise in panou -> axele de simetrie de aratat."""
        p, c = self.p_cop, self.cmd
        cerc = p.mod.currentData() == "circular"
        p.b_centru.setText("alegeti un punct" if cerc else "alegeti axa sau un punct")
        if not p.pct:
            if cerc and c["pas"] != "centru":
                p.b_centru.setText("scris de mana")
            return ()
        try:
            q = self.doc.punct(p.pct, self.doc.stare(c["oid"])["st"])
        except EroareSolid as e:
            p.b_centru.setText(str(e))
            return ()
        p.b_centru.setText(q.text + ("" if p.pct["pct"] == "axe" else f"  ({self.doc.nume(p.pct['op'])})"))
        p.pune_plan(q.plan)
        din = self.doc.op(c["ce"]["sid"]) if c["ce"] and c["fel"] == "2d" else None
        for w, v in zip(p.c, q.p if c["fel"] == "3d" else self.doc.plan(din).p2(q.p) if din else ()):
            if w.text() != nr(v):
                w.pune(v)
        if p.mod.currentData() not in ("oglinda", "simetric"):
            return ()
        ax = self.v.capete_axe(q.p, Plan(q.plan))
        return {"x": ax[:1], "y": ax[1:], "xy": ax}[p.pe.currentData()]

    def _cop_verifica(self, sursa, n, d):
        oid = self.cmd["oid"]
        if oid is not None:
            self.doc.verifica_grup(oid, d)
            self.doc._verifica(dict(self.doc.op(oid), **d), oid)
            return
        for k in range(1, n + 1):
            try:
                self.doc._verifica(dict(tip="copie3d", vizibil=True, sursa=sursa, k=k, **d))
            except EroareSolid as e:
                raise EroareSolid(f"Copia {k}: {e}") from None

    def _cop_forme(self, sursa, n, d):
        s = self.doc.stare(self.cmd["oid"])
        g = s["st"][sursa]
        if "unelte" in g:
            f, T = g["unelte"], g["T"]
        else:
            f, T = [next(c["forma"] for c in s["corpuri"] if sursa in c["membri"])], np.eye(4)
        o, corp = self.doc.op(self.cmd["oid"]), next(c for c in s["corpuri"] if sursa in c["membri"])
        d = dict(d, sursa=sursa)
        return [solid.mutat(x, self.doc.miscare(d, k, s["st"], corp) @ T) for k in ([o["k"]] if o else range(1, n + 1)) for x in f]

    def _cop_indica(self):
        c = self.cmd
        if c["pas"] == "centru":
            return "Copiere: clic pe punctul in jurul caruia se roteste: centrul unui cerc, mijlocul unei muchii, un capat." \
                if self.p_cop.mod.currentData() == "circular" else \
                "Copiere: clic pe axa de simetrie sau pe un punct prin care sa treaca axele."
        if c["pas"] == "ce":
            return "Copiere: alegeti forma din desen." if c["fel"] == "2d" else \
                "Copiere: clic pe corpul de copiat sau pe peretele / marginea golului."
        if self.p_cop.mod.currentData() in ("oglinda", "simetric"):
            return "Copiere: alegeti fata de care axa, apoi Enter sau OK. Alte axe: apasati pe Axele prin. Esc = renunta."
        return "Copiere: scrieti cate copii si unde, apoi Enter sau OK. Esc = renunta."

    def _cop_sub(self, x, y):
        c = self.cmd
        if c["pas"] == "centru":
            if self.p_cop.mod.currentData() != "circular" and self.v.punct_la(x, y, self._toate_pct()) is None:
                a = self.v.linie_axa(x, y)
                if a and any(q["ref"] == {"op": a[0], "pct": "axe"} for q in self._toate_pct()):
                    return "axa", a, [np.array(self.v.axe[a[0]]["capete"][a[1]])]
            q = self._arata_alegere(x, y)
            return ("centru", q["ref"], []) if q else None
        if c["pas"] != "ce":
            return None
        if c["fel"] == "2d":
            r = self.v.profil_la(x, y)
            return ("ce", {"sid": r[0], "profil": r[1]}, r[:2]) if r and r[1] else None
        f = self.v.fata_la(x, y)
        if not f:
            return None
        k = self.doc.op_la(self.v.corpuri[f[0]]["corp"], f[2])
        return "ce", k, f

    def _cop_peste(self, x, y):
        r = self._cop_sub(x, y) if x >= 0 else None
        if r is None:
            self.v.sub_cursor()
        elif r[0] in ("centru", "axa"):
            self.v.sub_linii(r[2])
        elif self.cmd["fel"] == "2d":
            self.v.sub_cursor(*r[2])
        else:
            self.v.sub_fata(r[2][:2])

    def _cop_clic(self, x, y):
        r = self._cop_sub(x, y)
        self.v.sub_cursor()
        if r is None:
            return
        if r[0] == "centru":
            self._cop_pune_punct(r[1])
        elif r[0] == "axa":
            self._cop_pune_punct({"op": r[1][0], "pct": "axe"})
            self.p_cop.pe.setCurrentIndex(r[1][1])
        elif self.cmd["fel"] == "2d":
            self.cmd["ce"] = r[1]
        else:
            k = r[1]
            self._cop_sursa(k if isinstance(k, int) else int(k.split(":")[0]))
        self._cop_urmeaza()
        self._cop_arata()

    def _cop_actiune(self, ce):
        c = self.cmd
        if c is None or c["tip"] != "copiere":
            return
        if ce == "ce" and c["oid"] is not None:
            self._cop_arata()                    # originalul unei copii facute nu se schimba
            return
        if ce == "mod":
            self._cop_urmeaza()
        elif ce == "mana":                       # centrul scris de mana: nu se mai asteapta clicul
            c["pas"] = "gata" if c["ce"] else "ce"
            return
        else:
            c["pas"] = ce if ce == "centru" or c["pas"] != ce or not c["ce"] else "gata"
        self._cop_arata()

    def _cop_gata(self):
        if self.cmd is None:
            return
        self._cop_arata()
        c = self.cmd
        d, oid = c["bun"], c["oid"]
        if d is None:
            return
        if c["fel"] == "2d":
            if oid is None:
                d = {k: v for k, v in d.items() if k != "schita"}
                oid = self.doc.copiaza_2d(**d)["id"]
            else:
                self.doc.modifica(oid, **d)
        elif oid is None:
            oid = self.doc.copiaza_corp(c["ce"]["sursa"], **d)[-1]["id"]
        else:
            d = {k: v for k, v in d.items() if k != "n"}
            self.doc.modifica_copii(oid, **d)
        self.opreste()
        self._pune_ales(oid)

    def _cop_descriere(self, o):
        """Copia, in cuvinte, pentru arbore."""
        if o["mod"] in ("oglinda", "simetric"):
            r = o["pct"]
            ax = self.doc.op(r["op"])
            pl = ax["plan"] if ax["tip"] == "axe" else self.doc.plan(self._desenul(ax)).nume
            t = {"x": f"axa paralela cu {pl[0]}", "y": f"axa paralela cu {pl[1]}", "xy": "amandoua axele"}[o["pe"]]
            return f"{'in oglinda' if o['mod'] == 'oglinda' else 'simetric, neintors'}, fata de {t} ({ax['nume']})"
        if o["mod"] == "liniar":
            return "deplasare " + " / ".join(nr(x) for x in o["d"])
        return f"rotire {nr(o['unghi'])}°" + (f" ({self.doc.nume(o['pct']['op'])})" if o.get("pct") else "")

    def _desenul(self, o):
        """Operatia desenului din care s-a facut o."""
        while "schita" not in o:
            o = self.doc.op(o["schita_id"] if o.get("schita_id") else o["sursa"]["op"])
        return o
