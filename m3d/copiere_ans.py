"""Comanda Copiere din fereastra Ansamblu: o piesa pusa inca de cateva ori, in linie, in cerc in jurul unui punct, in oglinda sau
simetric fata de axe. Copiile se vad inainte de OK si raman piese obisnuite. Parte din FereastraAnsamblu."""
import numpy as np
from PySide6 import QtWidgets as W

from . import solid
from .document import Document
from .panouri import PanouCopiere
from .solid import EroareSolid

PLANURI = {"XY": (0, 1), "XZ": (0, 2), "YZ": (1, 2)}


class PanouCopiereAns(PanouCopiere):
    """Ca in programul principal, cu planul axelor si cu axa elementului ales."""
    AXA_EL = "axa elementului ales"

    def __init__(self):
        self.plan = W.QComboBox()                # inainte de super(): _randuri o foloseste
        self.plan.addItems(list(PLANURI))
        super().__init__()
        self.axa.addItem(self.AXA_EL)
        self.form.insertRow(self.form.getWidgetPosition(self.pe)[0], "Axele in planul", self.plan)
        self.plan.activated.connect(self._schimbat)
        for w in (self.interior, self.uneste):
            self.form.setRowVisible(w, False)

    def _randuri(self):
        super()._randuri()
        k = self.pe.currentIndex()
        for n, a in enumerate(PLANURI[self.plan.currentText()]):
            self.pe.setItemText(n, f"paralela cu {'XYZ'[a]}")
        self.pe.setCurrentIndex(k)
        self.form.setRowVisible(self.plan, self.mod.currentData() in ("oglinda", "simetric"))


class CopiereAns:
    # self: FereastraAnsamblu (ans, v, p_cop, cmd...)
    def copiere(self, mod="liniar"):
        """Porneste comanda pentru piesa aleasa in arbore."""
        era = self.cmd if self.cmd and self.cmd.get("cop") else None
        if era:                                  # alt fel, din meniu; acelasi buton inca o data = se inchide
            alt = self.p_cop.mod.currentData() != mod
            self._renunta()
            if not alt:
                self._stare()
                return
        elif self.cmd:
            self._gata()
            if self.cmd:                         # potrivirea in lucru nu este buna
                self._renunta()
        if not any(x["vizibil"] for x in self.ans.instante):
            return
        self._mod(None)
        x, viz = self.ans.inst(era["i"] if era else self._oid()), [x for x in self.ans.instante if x["vizibil"]]
        i = x["id"] if x and x["vizibil"] else viz[0]["id"] if len(viz) == 1 else None
        self.cmd = {"cop": True, "i": i, "el": None, "id": None, "a": None, "b": None, "pas": "ce", "T": []}
        self.p_cop.pune("3d", None)
        self.p_cop.mod.setCurrentIndex(self.p_cop.mod.findData(mod))
        self.p_cop._randuri()
        self._cop_urmeaza()
        self._cop_arata()
        self._arata_panou(self.p_cop)

    def _cop_urmeaza(self):
        c = self.cmd
        c["pas"] = "ce" if c["i"] is None else "gata" if self.p_cop.mod.currentData() == "liniar" or c["el"] else "centru"

    def _cop_date(self):
        """Datele copierii, cu directia axei; None = o valoare gresita."""
        c, p = self.cmd, self.p_cop
        d = p.valori()
        if d:
            e = self.ans.element(c["el"]) if c["el"] else None
            k = p.axa.currentIndex()
            d["dir"] = np.eye(3)[k] if k < 3 else e["d"] if e is not None else None
            d["axe"] = [np.eye(3)[k] for k in PLANURI[p.plan.currentText()]]
        return d

    def _cop_arata(self):
        """Copiile, inainte de OK, si ce mai este de ales."""
        c, p = self.cmd, self.p_cop
        if not c or not c.get("cop"):
            return
        self._t_cop.stop()
        rau, c["T"], axe, d = "", [], [], self._cop_date()
        if d is None:
            rau = "Valorile marcate cu rosu nu sunt bune."
        elif c["i"] is not None and not (d["mod"] == "liniar" and not any(d["d"])):
            try:
                if d["mod"] == "circular" and d["dir"] is None:
                    raise EroareSolid("Elementul ales nu are axa: alegeti un cerc, o gaura sau o muchie, ori X, Y, Z.")
                c["T"] = self.ans.copii(c["i"], d)
            except EroareSolid as e:
                rau = str(e)
            if d["mod"] != "liniar" and d["dir"] is not None:
                a, b = self.ans.cutie()
                o, L = np.array(d["c"], float), 0.6 * float(np.linalg.norm(b - a))
                axe = [d["dir"]] if d["mod"] == "circular" else [u for u, k in zip(d["axe"], "xy") if k in d["pe"]]
                axe = [(q - u * L, q + u * L) for u in axe for q in [o + u * float(((a + b) / 2 - o) @ u)]]
        for n, T in enumerate(c["T"], 1):        # copiile de proba au numere negative
            self.v.pune_piesa(-n, self.ans.piesa(c["i"]), T)
        for i in [i for i in self.v.piese if i < -len(c["T"])]:
            self.v.scoate_piesa(i)
        for (i, _n), q in self.v.corpuri.items():
            if i < 0:
                q["actori"][0].GetProperty().SetOpacity(0.55)
        n = len(c["T"])
        p.titlu.setText("Copiaza o piesa")
        p.ce.setText(self.ans.inst(c["i"])["nume"] if c["i"] is not None else "alegeti piesa")
        p.ce.setChecked(c["pas"] == "ce")
        p.b_centru.setChecked(c["pas"] == "centru")
        p.b_centru.setText(self._text_el(c["el"]) or "alegeti un punct sau scrieti")
        p.b_ok.setEnabled(bool(n) and not rau)
        p.spune(rau or ("Clic pe piesa care se copiaza." if c["i"] is None else "Scrieti pasul pe X, Y sau Z." if not n else
                        "O copie." if n == 1 else f"{n} copii."), bool(rau))
        self.v.alege_axe(axe)
        self._evidentiaza()
        self._stare()
        self.v.randeaza()

    def _cop_text(self):
        return "Copiere: " + {"ce": "clic pe piesa care se copiaza.",
                              "centru": "clic pe un cerc, o gaura, un colt sau o muchie (mijlocul ei), ori scrieti coordonatele."}.get(
            self.cmd["pas"], "verificati datele, apoi Enter sau OK. Esc = renunta.")

    def _cop_element(self, x, y):
        return self.v.element_piesa(x, y, {"cerc", "muchie", "punct", "axa"}, {i for i in self.v.piese if i < 0})

    def _cop_peste(self, x, y):
        e = self._cop_element(x, y) if x >= 0 and self.cmd["pas"] == "centru" else None
        self.v.sub_element(e and e[1])

    def _cop_clic(self, x, y):
        c, p = self.cmd, self.p_cop
        if c["pas"] == "ce":
            f = self.v.fata_la(x, y)
            if not f or f[0][0] < 0:
                return
            c["i"] = f[0][0]
        elif c["pas"] == "centru":
            e = self._cop_element(x, y)
            if e is None:
                return
            c["el"] = {"i": e[0], "ref": e[1]["ref"]}
            for w, v in zip(p.c, e[1]["p"]):
                w.pune(float(v))
            d = e[1]["d"]
            if d is not None and e[1]["tip"] in ("cerc", "axa"):      # se roteste in jurul axei cercului
                k = int(np.argmax(np.abs(d)))
                p.axa.setCurrentIndex(k if abs(d[k]) > 1 - 1e-9 else 3)
                p._randuri()
        else:
            return
        self.v.sub_element()
        self._cop_urmeaza()
        self._cop_arata()

    def _cop_actiune(self, ce):
        c = self.cmd
        if ce == "mana":                         # centrul scris nu mai este cel ales
            c["el"], c["pas"] = None, "gata" if c["i"] is not None else "ce"
            self._t_cop.start()
            return
        if ce == "mod" or c["pas"] == ce:
            self._cop_urmeaza()
        else:
            c["pas"] = ce
        self._cop_arata()

    def _cop_gata(self):
        self._cop_arata()
        c = self.cmd
        if not self.p_cop.b_ok.isEnabled():
            return
        noi = self.ans.copiaza_la(c["i"], c["T"])
        self._inchide_cmd()
        self.reface()
        self.pune_ales(noi[-1]["id"])
        self._stare(f"{noi[0]['nume']}: o copie pusa." if len(noi) == 1 else f"{len(noi)} copii puse: {noi[0]['nume']} ... {noi[-1]['nume']}.")


def matrice(piesa, T, d):
    """Locurile copiilor piesei aflate in T; d = datele din panou, cu "dir" (axa de rotatie) si "axe" (directiile axelor)."""
    m, out = T[:3, :3] @ piesa.mijloc + T[:3, 3], []
    for k in range(1, Document.cate(d) + 1):
        M = solid.rotatie(np.array(d["c"], float), d["dir"], d["unghi"] * k) if d["mod"] == "circular" else \
            Document.matrice(d, k, d["axe"], (m, m))
        if np.allclose(M, np.eye(4), atol=1e-7) or (d["mod"] == "oglinda" and np.linalg.norm(M[:3, :3] @ m + M[:3, 3] - m) < 1e-6):
            raise EroareSolid("O copie ar veni chiar peste piesa: schimbati numarul, unghiul sau punctul ales.")
        out.append(M @ T)
        out[-1][np.abs(out[-1]) < 1e-13] = 0.0
    return out
