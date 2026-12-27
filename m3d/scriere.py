"""Butonul Text: text gravat sau in relief pe o suprafata plana a unui corp. Parte din Fereastra.

Se scrie textul in panou, apoi clic pe piesa: mijlocul textului vine acolo (langa un punct important se prinde de el).
Alt clic il muta; coordonatele se pot scrie. Cat se alege se vad numai literele; corpul se taie la OK."""
import numpy as np
import shapely
from PySide6 import QtCore, QtWidgets

from . import litere
from .profile import nr
from .solid import EroareSolid


class Scriere:
    # self: Fereastra (doc, v, p_text, cmd...)
    def text(self, oid=None):
        if self.cmd is not None:
            alta = self.cmd["tip"] != "text"
            self.opreste()
            if not alta:
                return
        o, p, s = self.doc.op(oid), self.p_text, self.setari
        self._alege(None)
        self.v.alege_corp(None)
        self.v.sub_cursor()
        self.cmd = {"tip": "text", "oid": oid, "baza": None, "pct": None, "n": None, "zona": None, "litere": None, "bun": None}
        self._arata_corpuri()
        if not self.v.corpuri:
            self.opreste()
            self._indica("Pentru text trebuie intai un corp vizibil.")
            return
        p.titlu.setText("Modifica " + o["nume"] if o else "Text pe piesa")
        p.pune(o or {"text": "", "fel": s.value("text_fel", "gravat"), "font": s.value("text_font", "Arial"),
                     "h": float(s.value("text_h", 8.0)), "dist": float(s.value("text_dist", 0.5)), "unghi": 0.0})
        self.panou.setCurrentWidget(p)
        if o:
            self.cmd.update(baza=dict(o["baza"], corp=o["corp"]), pct=o["pus"].get("pct"))
            p.pune_coordonate(o["pus"]["d"])
        self._txt_suprafata()
        self._txt_arata()
        p.text.setFocus()

    def _txt_st(self):
        return self.doc.stare(self.cmd["oid"])["st"]

    def _txt_suprafata(self):
        """Dupa alegerea suprafetei: normala ei si conturul (in planul ei), pentru a spune daca textul iese din ea."""
        c = self.cmd
        c["n"] = c["zona"] = None
        if c["baza"] is None:
            return
        try:
            T = self.doc.loc_gaura({"baza": c["baza"], "pus": {"d": [0, 0, 0]}}, self._txt_st())
        except EroareSolid:
            return
        c["n"], c["T0"] = T[:3, 2], T
        self.p_text.pune_axe([k for k in range(3) if abs(c["n"][k]) < 1 - 1e-6])
        for x in self.v.corpuri.values():
            if c["baza"]["op"] in x["corp"]["membri"]:
                V, F = x["plasa"]
                Q = ((V - T[:3, 3]) @ T[:3, :3])[F]
                Q = Q[(np.abs(Q[:, :, 2]) < 1e-3).all(axis=1), :, :2]
                c["zona"] = shapely.union_all(shapely.polygons(Q)).buffer(1e-3) if len(Q) else None

    def _txt_date(self):
        """Datele operatiei, sau None cat timp lipseste ceva."""
        c, d = self.cmd, self.p_text.valori()
        q = self.p_text.coordonate()
        if d is None or not d["text"].strip():
            return None
        k = (d["text"], d["font"], d["h"])
        if c["litere"] is None or c["litere"][0] != k:
            o = self.doc.op(c["oid"])            # nemodificat: contururile salvate, chiar daca fontul lipseste aici
            c["litere"] = k, o["litere"] if o and (o["text"], o["font"], o["h"]) == k else litere.scrie(*k)
        if q is None or c["baza"] is None:
            return None
        b = {k: v for k, v in c["baza"].items() if k != "corp"}
        return dict(d, corp=c["baza"]["corp"], baza=b, pus={"pct": c["pct"], "d": q}, litere=c["litere"][1])

    def _txt_arata(self):
        c, p = self.cmd, self.p_text
        if c is None or c["tip"] != "text":
            return
        self._t_prev.stop()
        rau, spus, forme = "", "", None
        c["bun"] = d = self._txt_date()
        p.arata_loc(c["baza"] is not None)
        st = self._txt_st()
        if c["baza"] is None:
            p.b_fata.setText("clic pe piesa")
        else:
            n, q = c["n"], c.get("T0", np.eye(4))[:3, 3]
            k = 0 if n is None else int(np.argmax(np.abs(n)))
            p.b_fata.setText(self.doc.nume(c["baza"]["op"]) + ("" if n is None else f"  ({'XYZ'[k]} {nr(q[k])})"
                                                               if abs(n[k]) > 1 - 1e-6 else "  (inclinata)"))
            try:
                p.b_origine.setText(self.doc.punct(c["pct"], st).text if c["pct"] else "originea piesei (0, 0)")
            except EroareSolid as e:
                rau = str(e)
        if p.valori() is None or p.coordonate() is None:
            rau = "Valorile marcate cu rosu nu sunt bune."
        elif not p.valori()["text"].strip():
            spus = "Scrieti textul in caseta de sus."
        elif c["baza"] is None:
            spus = "Clic pe piesa, acolo unde vine mijlocul textului."
        elif not rau:
            try:
                T = self.doc.loc_text(d, st)
                forme = d["litere"], T
                pol = d["litere"].poligon
                a, b, x, y = pol.bounds
                spus = f"Textul are {nr(x - a, 1)} x {nr(y - b, 1)} mm."
                if c["zona"] is not None:
                    M = np.linalg.inv(c["T0"]) @ T
                    pol = shapely.affinity.affine_transform(pol, [M[0, 0], M[0, 1], M[1, 0], M[1, 1], M[0, 3], M[1, 3]])
                    if not pol.intersects(c["zona"]):
                        rau = "Textul nu este pe suprafata aleasa."
                    elif not c["zona"].covers(pol):
                        spus += " Atentie: o parte din el iese din suprafata."
            except EroareSolid as e:
                rau = str(e)
        self.v.scris(*forme or (None, None))
        p.b_ok.setEnabled(d is not None and not rau)
        p.spune(rau or spus, bool(rau))
        self._indica()
        self._stare()
        self.v.randeaza()

    @staticmethod
    def _txt_indica():
        return "Text: scrieti textul in panou, apoi clic pe piesa unde vine mijlocul lui. Alt clic = il muta. OK = gata, Esc = renunta."

    # ---- mouse
    def _txt_peste(self, x, y):
        f = self._gau_plana(x, y) if x >= 0 else None
        self.v.sub_fata(f and f[:2])
        self._pune_puncte([], self.v.punct_la(x, y, self._toate_pct()) if x >= 0 else None)

    def _txt_clic(self, x, y):
        c, p = self.cmd, self.p_text
        f, pct = self._gau_plana(x, y), self.v.punct_la(x, y, self._toate_pct())
        if not f and pct and c["baza"]:          # centrul unei gauri nu este pe suprafata: ea ramane cea aleasa
            c["pct"] = dict(pct["ref"])
            p.pune_coordonate((0.0, 0.0, 0.0))
            self._txt_arata()
            return
        if not f:
            self._indica("Text: suprafata trebuie sa fie plana.")
            return
        d = self.v.corpuri[f[0]]
        q, n = self._pe_fata(f[2], d["fete"][f[1]])
        b = self.doc.refera(d["corp"], q, n)
        if b is None:
            self._indica("Text: pe suprafata aceasta nu se poate scrie.")
            return
        vechi, c["baza"], c["pct"] = c["baza"], dict(b, corp=b["op"]), dict(pct["ref"]) if pct else None
        if c["baza"] != vechi or c["zona"] is None:
            self._txt_suprafata()
        drept = np.abs(n).max() > 1 - 1e-6       # pe suprafetele drepte: milimetri intregi
        p.pune_coordonate([0.0] * 3 if pct else [round(float(v), 0 if drept else 2) + 0.0 for v in q])
        self._txt_arata()
        p.text.setFocus()

    # ---- panoul
    def _txt_actiune(self, ce):
        """Apasarea pe "Masurat de la": coordonatele se scriu de acum de la originea piesei; textul ramane pe loc."""
        c = self.cmd
        if c is None or c["tip"] != "text" or ce != "origine" or not c["pct"]:
            return
        d = self.p_text.coordonate()
        if d is not None:
            q = self.doc.punct(c["pct"], self._txt_st()).p + d
            c["pct"] = None
            self.p_text.pune_coordonate([round(float(v), 4) + 0.0 for v in q])
        self._txt_arata()

    def _txt_gata(self):
        if self.cmd is None:
            return
        self._txt_arata()
        d, oid = self.cmd["bun"], self.cmd["oid"]
        if not self.p_text.b_ok.isEnabled():
            return
        for k in ("fel", "font", "h", "dist"):
            self.setari.setValue("text_" + k, d[k])
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            oid = self.doc.text(oid, **d)["id"]
        except EroareSolid as e:
            self.p_text.spune(str(e), True)
            return
        finally:
            QtWidgets.QApplication.restoreOverrideCursor()
        self.opreste()
        self._pune_ales(oid)

    def _txt_text(self, o):
        t = " ".join(o["text"].split())
        return f"\"{t[:24] + ('...' if len(t) > 24 else '')}\""
