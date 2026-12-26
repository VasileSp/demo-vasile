"""Tabul Masura: distante orizontale, verticale, aliniate si unghiuri, aratate ca niste cote. Parte din Fereastra."""
import numpy as np

from . import cote
from .profile import nr
from .solid import EroareSolid

NUME = {"oriz": "Distanta orizontala", "vert": "Distanta verticala", "alin": "Distanta", "unghi": "Unghiul"}


class Masura:
    # self: Fereastra (doc, v, p_mas, cmd...)
    def masoara(self, fel=None, oid=None):
        """Se aleg cele doua capete (sau cele doua linii), apoi locul cotei. oid = cota de mutat."""
        if self.cmd is not None:
            alta = self.cmd["tip"] != "masura" or self.cmd["fel"] != fel
            self.opreste()
            if not alta:
                return
        o, p = self.doc.op(oid), self.p_mas
        self._alege(None)
        self.v.alege_corp(None)
        fel = o["fel"] if o else fel
        self.cmd = {"tip": "masura", "oid": None, "edit": oid, "fel": fel, "a": None, "b": None, "pas": "a", "d": None}
        p.titlu.setText(f"Muta {o['nume']}" if o else f"Masura {cote.FELURI[fel].lower()}")
        p.pune_planuri(self.planuri())
        p.form.setRowVisible(p.plan, fel != "unghi")
        p.form.setRowVisible(p.ramane, not o)
        p.rez.setText("")
        if o:
            self.cmd.update(a=o["a"], b=o["b"], pas="loc")
            if fel != "unghi":
                p.plan.setCurrentIndex(p.plan.findData(o["plan"]))
            self.cmd["d"] = {k: o[k] for k in ("fel", "a", "b", "plan", "h", "s", "r") if k in o}
        self.panou.setCurrentWidget(p)
        self._mas_arata()

    def _mas_plan(self):
        """Planul in care se masoara orizontala si verticala: cel ales sau cel privit drept, altfel cel de lucru."""
        ales = self.p_mas.plan.currentData()
        if ales is not None:
            return self.doc.plan_ref(ales)
        a = self.plan_activ()
        if self.v.drept_pe(a):
            return a
        return next((p for _t, _r, p in self.planuri()[:3] if self.v.drept_pe(p)), a)

    # ---- ce este sub cursor
    def _mas_linie(self, x, y):
        """Linia dreapta de sub cursor: o muchie de corp sau o linie de desen -> elementul sau None."""
        m = self._muchie_la(x, y)
        if m and m[1]["tip"] == "muchie":
            return m[1]
        ln = self.v.linie_la(x, y)
        if ln and self.v.schite[ln[0]]["schita"].elemente[ln[1]]["t"] == "L":
            return self.doc.element({"op": ln[0], "tip": "muchie", "el": ln[1], "la": "start"}, self.doc.stare()["st"])
        return None

    def _mas_sub(self, x, y):
        """-> (datele de pus in cota, liniile de aratat, punctul important sau None) sau None."""
        c = self.cmd
        if c["fel"] == "unghi":
            e = self._mas_linie(x, y)
            return e and ({c["pas"]: dict(e["ref"])}, [e["linie"]], None)
        q = self.v.punct_la(x, y, self._toate_pct())
        if q is None:
            e = self._mas_linie(x, y)
            if e and c["pas"] == "a":            # o linie intreaga: capetele ei
                r = dict(e["ref"])
                return {"a": {"cap": 0, "m": r}, "b": {"cap": -1, "m": r}}, [e["linie"]], None
            if e:                                # de la primul punct, perpendicular pe linie
                u = e["linie"][-1] - e["linie"][0]
                pl = self._mas_plan()
                if c["fel"] == "alin" or abs(float(u @ (pl.x if c["fel"] == "oriz" else pl.y))) < 1e-6 * np.linalg.norm(u):
                    return {"b": {"pe": dict(e["ref"])}}, [e["linie"]], None
            q = self._alege_punct(x, y)[0]
            if q is None or q["fel"] != "centru":
                return None
        return {c["pas"]: dict(q["ref"])}, [], q

    def _mas_date(self, x, y):
        """Datele cotei cu linia ei trecuta pe sub cursor."""
        c = self.cmd
        d = dict(fel=c["fel"], a=c["a"], b=c["b"])
        st = self.doc.stare()["st"]
        p, r = self.v.raza(x, y) if x >= 0 else (None, None)

        def loc(g):                              # cursorul, in planul cotei
            n = np.cross(g["v"], g["w"])
            k = float(r @ n)
            return None if abs(k) < 1e-3 else p + r * float((g["o"] - p) @ n) / k - g["o"]
        if c["fel"] == "unghi":
            v = c["d"] or dict(s=[1, 1], r=1.0)
            d.update(s=v["s"], r=v["r"])
            m = loc(self.doc.masura(d, st)) if x >= 0 else None
            if m is not None and np.linalg.norm(m) > 1e-9:
                g = self.doc.masura(d, st)
                k = np.linalg.lstsq(np.column_stack([g["v"], g["w"]]), m, rcond=None)[0]
                d.update(s=[1 if v >= 0 else -1 for v in k], r=float(np.linalg.norm(m)))
            return d
        pl = self._mas_plan()
        d.update(plan=pl.ref, h=c["d"]["h"] if c["d"] else 0.0)
        g = self.doc.masura(d, st)
        m = loc(g) if x >= 0 else None
        if m is not None:
            d["h"] = float(m @ g["v"])
        return d

    # ---- afisarea
    def _mas_arata(self, x=-1, y=-1):
        c, p = self.cmd, self.p_mas
        if c is None or c["tip"] != "masura":
            return
        self._t_prev.stop()
        rau, g = "", None
        p.a.setText(self._mas_nume(c["a"]))
        p.b.setText(self._mas_nume(c["b"]))
        if c["pas"] == "loc":
            try:
                c["d"] = self._mas_date(x, y)
                g = self.doc.masura(c["d"], self.doc.stare()["st"])
                p.rez.setText(self._mas_text(g, c["d"]))
            except EroareSolid as e:
                rau = str(e)
                c.update(pas="b", b=None, d=None)
        self.v.cota_proba(g)
        p.spune(rau or {
            "a": "Clic pe prima linie." if c["fel"] == "unghi" else
            "Clic pe primul punct, sau pe o linie ca sa-i masurati lungimea.",
            "b": "Clic pe a doua linie." if c["fel"] == "unghi" else "Clic pe al doilea punct sau pe o linie.",
            "loc": "Clic unde sa stea cota."}[c["pas"]], bool(rau))
        if c["pas"] == "loc" or c["fel"] == "unghi":
            self._pune_puncte([], None)
        else:
            self._arata_alegere()
        if c["pas"] != "a":
            st = self.doc.stare()["st"]
            self.v.contururi([self.doc.element(c[k], st)["linie"] for k in "ab" if c[k]] if c["fel"] == "unghi" else [])
        else:
            self.v.contururi()
        self._indica()
        self._stare()
        self.v.randeaza()

    def _mas_nume(self, r):
        if r is None:
            return "-"
        st = self.doc.stare()["st"]
        try:
            if "pct" in r:
                q = self.doc.punct(r, st)
                return f"{q.text} ({self._coord(q.p)})"
            if "cap" in r:
                return "capat " + self.doc.element(r["m"], st)["text"]
            return self.doc.element(r.get("pe") or r, st)["text"]
        except EroareSolid as e:
            return str(e)

    def _mas_text(self, g, d):
        if d["fel"] == "unghi":
            return f"<b>Unghiul: {g['text']}</b>"
        t = f"<b>{NUME[d['fel']]}: {g['text']} mm</b>"
        if d["fel"] != "alin":
            t += f" (planul {self.doc.plan_ref(d['plan']).nume})"
        return t + "<br>Pe X: {}<br>Pe Y: {}<br>Pe Z: {}<br>In linie dreapta: {}".format(
            *(nr(abs(v)) for v in g["d"]), nr(np.linalg.norm(g["d"])))

    # ---- mouse
    def _mas_peste(self, x, y):
        c = self.cmd
        if c["pas"] == "loc":
            if x >= 0:
                self._mas_arata(x, y)
            return
        r = self._mas_sub(x, y) if x >= 0 else None
        self.v.sub_linii(r[1] if r else ())
        if c["fel"] != "unghi":
            p = self._toate_pct()
            self._pune_puncte(p if len(p) <= 800 else [], r and r[2])

    def _mas_clic(self, x, y):
        c = self.cmd
        if c["pas"] == "loc":
            self._mas_arata(x, y)
            if c["pas"] == "loc":
                self._mas_pune()
            return
        r = self._mas_sub(x, y)
        if r is None:
            return
        if c["pas"] == "a":
            self.p_mas.rez.setText("")
            c["d"] = None
        c.update(r[0])
        c["pas"] = "b" if c["b"] is None else "loc"
        self.v.sub_cursor()
        self._mas_arata(x, y)

    def _mas_pune(self):
        c = self.cmd
        d, edit = c["d"], c["edit"]
        if edit is not None:
            self.doc.modifica(edit, **d)
            self.opreste()
            self._pune_ales(edit)
            return
        g = self.doc.masura(d, self.doc.stare()["st"])
        if self.p_mas.ramane.isChecked():
            self.doc.cota(**d)
            self.reface_tot()
            g = None
        c.update(a=None, b=None, pas="a", d=None)
        c.pop("puncte", None)
        self._mas_arata()
        self.v.cota_proba(g)                     # cota care nu ramane se vede pana la masura urmatoare
        self.v.randeaza()

    def _mas_gata(self):
        self.opreste()

    def _mas_indica(self):
        c = self.cmd
        nume = f"Masura {cote.FELURI[c['fel']].lower()}: "
        if c["pas"] == "loc":
            return nume + "clic unde sa stea cota. Esc = gata."
        if c["fel"] == "unghi":
            return nume + ("clic pe prima linie sau muchie dreapta." if c["pas"] == "a" else "clic pe a doua linie.")
        return nume + ("clic pe un punct (centru, mijloc, capat) sau pe o linie intreaga." if c["pas"] == "a" else
                       "clic pe al doilea punct, sau pe o linie (distanta perpendiculara). Esc = gata.")

    def _cota_text(self, o):
        g = self.doc.stare()["st"].get(o["id"])
        if not g:
            return self.doc.stare()["rele"].get(o["id"], "")
        return f"{cote.FELURI[o['fel']].lower()} {g['cota']['text']}" + ("" if o["fel"] == "unghi" else " mm")

    def _arata_cote(self):
        st = self.doc.stare()["st"]
        self.v.pune_cote({o["id"]: st[o["id"]]["cota"] for o in self.doc.ops
                          if o["tip"] == "cota" and o["vizibil"] and o["id"] in st})
