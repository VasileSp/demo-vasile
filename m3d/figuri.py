"""Tabul Figuri 2D: linie, dreptunghi, cerc si Trim, in planul de lucru. Parte din Fereastra."""
import math

import numpy as np

from . import taiere
from .profile import nr, puncte
from .solid import EroareSolid

ROSU = "#d6453d"


class Figuri:
    # self: Fereastra (doc, v, p_fig, p_trim, cmd, plan_lucru, desen_lucru...)
    # ================================================== linie, dreptunghi, cerc
    def figura(self, fel):
        if self.cmd is not None:
            alta = self.cmd["tip"] != "figura" or self.cmd["fel"] != fel
            self.opreste()
            if not alta:
                return
        pl = self.plan_activ()
        if self.sel:                             # desenul formei alese, daca este in planul de lucru
            self.desen_lucru = self.sel[0]
        self._alege(None)
        self.v.alege_corp(None)
        n = np.array(self.v.renderer.GetActiveCamera().GetDirectionOfProjection())
        if abs(float(n @ pl.n)) < 0.5:           # planul se vede prea din lateral ca sa se poata desena
            self.v.priveste(pl)
        self.cmd = {"tip": "figura", "oid": None, "fel": fel, "pl": pl, "p1": None, "uv": None, "lant": None}
        self.p_fig.scris = set()
        self.p_fig.pune(fel, pl)
        self._fig_desene()
        self.panou.setCurrentWidget(self.p_fig)
        self._fig_pas(None)
        self._stare()
        self.v.randeaza()

    def _fig_desene(self):
        ds = self.doc.desene_in(self.plan_lucru)
        ids = [o["id"] for o in ds]
        if self.desen_lucru not in ids:
            self.desen_lucru = ids[-1] if ids else None
        self.p_fig.pune_desene([(o["nume"], o["id"]) for o in ds], self.desen_lucru)

    def _fig_pas(self, p1, lant=None):
        """p1 = primul punct (coordonate in planul de lucru) sau None = urmeaza sa fie ales."""
        c = self.cmd
        c.update(p1=p1, uv=None, lant=lant)
        self.p_fig.pas(0 if p1 is None else 1)
        if p1 is not None:
            self.p_fig.arata("p", p1)
        self._fig_arata()

    def _pas_grila(self):
        """Pasul coordonatelor rotunde la marirea de acum."""
        px = self.v._pas_pixel()
        return max([s for s in (0.01, 0.05, 0.1, 0.5, 1, 5, 10, 50, 100) if s <= 8 * px], default=0.01)

    def _fig_punct(self, x, y):
        """Punctul de sub cursor -> (coordonatele in planul de lucru, punctul important sau None, exact?)."""
        c, pl = self.cmd, self.cmd["pl"]
        if "origine" not in c:
            c["origine"] = dict(ref=None, fel="capat", p=np.zeros(3), text="originea", el=None)
            c["origine2"] = [c["origine"]] if abs(pl.o @ pl.n) < 1e-9 else []
        q = self.v.punct_la(x, y, self._toate_pct() + c["origine2"])
        if q is not None:
            return np.array(pl.p2(q["p"])), q, True
        ln = self.v.linie_la(x, y)
        if ln and pl.coplanar(self.v.schite[ln[0]]["plan"]):
            s = self.v.schite[ln[0]]
            e, z = s["schita"].elemente[ln[1]], self.v.pe_plan(x, y, s["plan"])
            if z:
                p = s["plan"].p3(taiere.pct(e, taiere.proiectie(e, z)[0]))[0]
                return np.array(pl.p2(p)), dict(ref=None, fel="mijloc", p=p, text="pe linie", el=None), True
        z = self.v.pe_plan(x, y, pl)
        if z is None:
            return None, None, False
        g = self._pas_grila()
        z = np.round(np.array(z) / g) * g
        if c["fel"] == "linie" and c["p1"] is not None:      # aproape orizontala / verticala: chiar asa
            for k in range(2):
                if abs(z[k] - c["p1"][k]) < 6 * self.v._pas_pixel():
                    z[k] = c["p1"][k]
        return z, None, False

    def _fig_elemente(self):
        """Figura dupa mouse si dupa ce s-a scris -> (elementele, marimile de aratat); elemente None = nu e gata."""
        c, p = self.cmd, self.p_fig
        a, uv = np.array(c["p1"]), c["uv"]
        d = None if uv is None else uv - a
        m0, m1 = p.fixat(0), p.fixat(1)
        if c["fel"] == "cerc":
            D = m0
            if D is None and d is not None:
                D = 2 * float(np.hypot(*d))
                if not c["exact"]:
                    g = self._pas_grila()
                    D = round(D / g) * g
            return ([{"t": "C", "c": a.tolist(), "r": D / 2}] if D and D > 1e-6 else None), (D, None)
        if c["fel"] == "dreptunghi":
            s = np.where(d < 0, -1.0, 1.0) if d is not None else np.ones(2)
            L = [m if m is not None else None if d is None else abs(float(d[k])) for k, m in enumerate((m0, m1))]
            if None in L or min(abs(v) for v in L) < 1e-6:
                return None, L
            b = a + s * np.array(L)
            q = [[a[0], a[1]], [b[0], a[1]], [b[0], b[1]], [a[0], b[1]]]
            q = [[float(v) for v in z] for z in q]
            return [{"t": "L", "a": q[k], "b": q[(k + 1) % 4]} for k in range(4)], L
        if m1 is not None:
            t = math.radians(m1)
        elif d is not None and np.hypot(*d) > 1e-9:
            t = math.atan2(d[1], d[0])
        else:
            t = 0.0
        u = np.array([math.cos(t), math.sin(t)])
        L = m0 if m0 is not None else None if d is None else \
            float(d @ u) if m1 is not None else float(np.hypot(*d))
        b = None if L is None else (uv if m0 is None and m1 is None else a + u * L)
        ok = L is not None and abs(L) > 1e-6
        return ([{"t": "L", "a": a.tolist(), "b": [float(v) for v in np.round(b, 9)]}] if ok else None), (L, math.degrees(t))

    def _fig_arata(self, q=None):
        """Previzualizarea; q = punctul important de sub cursor."""
        c, p = self.cmd, self.p_fig
        if c is None or c["tip"] != "figura":
            return
        self._t_prev.stop()
        pl, els = c["pl"], None
        if c["p1"] is None:
            if c["uv"] is not None:
                p.arata("p", c["uv"])
            spus = {"cerc": "Centrul cercului", "dreptunghi": "Primul colt", "linie": "Inceputul liniei"}[c["fel"]] + \
                ": clic in desen sau scrieti coordonatele si Enter."
        else:
            els, m = self._fig_elemente()
            p.arata("m", m)
            spus = {"cerc": "Clic pe cerc sau scrieti diametrul si Enter.",
                    "dreptunghi": "Clic pe coltul opus sau scrieti marimile si Enter.",
                    "linie": "Clic pe capatul liniei sau scrieti lungimea, unghiul si Enter."}[c["fel"]]
        rau = p.gresit()
        c["els"] = None if rau else els
        p.b_ok.setEnabled(not rau and (c["p1"] is None or els is not None))
        p.spune("Valorile marcate cu rosu nu sunt bune." if rau else spus, rau)
        self.v.contururi([pl.p3(puncte(e)) for e in els or ()] or (
            [] if c["p1"] is None else [pl.p3([c["p1"]] * 2)]))
        t = self._toate_pct()
        self._pune_puncte(t if len(t) <= 300 else [], q)
        self._indica()
        self.v.randeaza()

    def _fig_peste(self, x, y):
        c = self.cmd
        if x < 0:
            self.st_coord.setText("")
            self._fig_arata()
            return
        c["uv"], q, c["exact"] = self._fig_punct(x, y)
        if c["uv"] is not None:
            self.st_coord.setText("   ".join(f"{a} {nr(v)}" for a, v in zip(c["pl"].axe, c["uv"])) + "   ")
        self._fig_arata(q)

    def _fig_clic(self, x, y):
        c = self.cmd
        uv, q, c["exact"] = self._fig_punct(x, y)
        if uv is None:
            return
        c["uv"] = uv
        if c["p1"] is None:
            self._fig_p1()
        else:
            self._fig_arata(q)
            self._fig_pune()

    def _fig_p1(self):
        """Primul punct: cel din casute (mouse-ul le-a completat pe cele in care nu s-a scris)."""
        p, c = self.p_fig, self.cmd
        if c["uv"] is not None:
            p.arata("p", c["uv"])
        v = [w.valoare() for w in p.p]
        if None in v:
            self._fig_arata()
            return
        if c["uv"] is not None:                  # coordonatele exacte ale punctului ales, nu cele rotunjite in casuta
            v = [v[k] if f"p{k}" in p.scris else float(c["uv"][k]) for k in range(2)]
        self._fig_pas(v, v)

    def _fig_enter(self):
        if self.cmd is None or self.cmd["tip"] != "figura":
            return
        if self.cmd["p1"] is None:
            self._fig_p1()
        else:
            self._fig_arata()
            self._fig_pune()

    def _fig_pune(self):
        c = self.cmd
        els = c.get("els")
        if not els:
            self.p_fig.spune("Marimea este 0: clic in alt loc sau scrieti valoarea.", True)
            return
        try:
            o = self.doc.adauga_figura(els, self.plan_lucru, self.p_fig.in_.currentData())
        except EroareSolid as e:
            self.p_fig.spune(str(e), True)
            return
        self.desen_lucru = o["id"]
        lant, b = c["lant"], els[0].get("b")
        c.pop("puncte", None)
        self.p_fig.scris -= {"m0", "m1"}
        self.reface_tot()
        self._fig_desene()
        # linia continua din capatul ei, pana se inchide conturul
        if c["fel"] == "linie" and math.dist(b, lant) > 1e-6:
            self._fig_pas(b, lant)
        else:
            self._fig_pas(None)

    def _fig_dupa_anulare(self):
        self.cmd.pop("puncte", None)
        self._fig_desene()
        self._fig_pas(None)

    # ================================================== Trim
    def trim(self):
        if self.cmd is not None:
            alta = self.cmd["tip"] != "trim"
            self.opreste()
            if not alta:
                return
        self._alege(None)
        self.v.alege_corp(None)
        self.cmd = {"tip": "trim", "oid": None, "tai": {}}
        self.p_trim.spune("Clic pe bucata de linie care trebuie sa dispara: se taie pana la liniile vecine care o "
                          "intersecteaza.")
        self.panou.setCurrentWidget(self.p_trim)
        self._indica()
        self._stare()

    def _trim_sub(self, x, y):
        """-> (desenul, linia, punctul 2D de sub cursor, bucata scoasa, bucatile care raman) sau None."""
        ln = self.v.linie_la(x, y)
        if not ln:
            return None
        q = self.v.pe_plan(x, y, self.v.schite[ln[0]]["plan"])
        if q is None:
            return None
        t = self.cmd["tai"]
        if ln not in t:
            t[ln] = self.doc.taieturi(*ln)
        return (*ln, q, *self.doc.bucata(*ln, q, t[ln]))

    def _trim_peste(self, x, y):
        r = self._trim_sub(x, y) if x >= 0 else None
        self.v.sub_linii([self.v.schite[r[0]]["plan"].p3(puncte(r[3]))] if r else (), ROSU)
        if r and not r[4]:
            self._indica("Trim: linia aceasta nu este taiata de alta. Un clic o sterge toata.")
        else:
            self._indica()

    def _trim_clic(self, x, y):
        r = self._trim_sub(x, y)
        if not r:
            return
        o = self.doc.op(r[0])
        self.doc.trim(*r[:3])
        folosit = [p["nume"] for p in self.doc.ops if p.get("profil") and p.get("schita_id") == r[0] and r[1] in p["profil"]]
        self.cmd["tai"] = {}
        self.v.sub_cursor()
        self.reface_tot()
        L = sum(math.dist(a, b) for a, b in zip(*(lambda P: (P[:-1], P[1:]))(puncte(r[3]).tolist())))
        t = f"S-au scos {nr(L)} mm din {o['nume']}." if r[4] else f"Linia intreaga ({nr(L)} mm) s-a sters."
        if folosit:
            t += f" {', '.join(folosit)} raman asa cum sunt."
        if o["tip"] == "copie2d":
            t += f" {o['nume']} nu mai urmeaza desenul dupa care a fost copiata."
        self.p_trim.spune(t + "\nClic pe alta bucata, sau Gata. Inapoi: Ctrl+Z.")
