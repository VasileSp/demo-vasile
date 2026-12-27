"""Panourile comenzilor Planuri, Figuri 2D, Trim si Masura (celelalte sunt in panouri.py)."""
from PySide6 import QtCore, QtGui, QtWidgets

from .panouri import Numar, PanouExtrude, _Panou
from .profile import nr
from .solid import Plan

W = QtWidgets


class PanouRevolve(PanouExtrude):
    """Ca la Extrude, cu axa si unghiul in locul bazei si al distantei; `cere` da "profil", "multe" sau felul axei."""

    def __init__(self):
        super().__init__()
        self.ax, self.unghi, self.e_ax = W.QComboBox(), Numar(360.0, pozitiv=True), W.QLabel()
        self.e_ax.setWordWrap(True)
        self.ax.setToolTip("Axa trebuie sa fie in planul desenului; profilul o poate atinge, dar nu o poate trece")
        for text, cod in (("Linie sau muchie (clic)", "linie"), ("Prin doua puncte (clic)", "puncte"),
                          ("Axa X a planului", "plan0"), ("Axa Y a planului", "plan1")):
            self.ax.addItem(text, cod)
        self.ax.activated.connect(lambda _i: self.cere.emit(self.ax.currentData()))
        for w in (self.baza, self.cota, self.dist):
            self.form.setRowVisible(w, False)
        k = self.form.getWidgetPosition(self.baza)[0]
        self.form.insertRow(k, "Axa", self.ax)
        self.form.insertRow(k + 1, "", self.e_ax)
        self.form.insertRow(k + 2, "Unghiul [°]", self.unghi)
        self.unghi.schimbat.connect(self.schimbat)
        self.unghi.returnPressed.connect(self.gata)

    def pune_plan(self, plan):
        super().pune_plan(plan)
        if hasattr(self, "ax"):
            for k in (0, 1):
                self.ax.setItemText(2 + k, f"Axa {plan.axe[k]} a planului")

    def fel_ax(self):
        return self.ax.currentData()

    def pune_ax(self, a):
        t = "linie" if a is None or a["tip"] in ("linie", "muchie", "axe") else a["tip"] + str(a.get("dir", ""))
        self.ax.setCurrentIndex(self.ax.findData(t))

    def arata_ax(self, text, lipsa):
        self.e_ax.setText(text)
        self.form.setRowVisible(self.e_ax, bool(text) and self.fel_ax() == "linie")
        self.ax.setStyleSheet("QComboBox { border:2px solid #e8590c; }" if lipsa else "")


class PanouPlan(_Panou):
    """Un plan paralel cu unul standard, inclinat fata de el sau pus pe suprafata unui corp."""
    TITLU = {"paralel": "Plan paralel", "inclinat": "Plan inclinat", "suprafata": "Plan pe suprafata"}

    def __init__(self):
        super().__init__("Plan paralel")
        self.fel = "paralel"
        self.baza, self.axa = W.QComboBox(), W.QComboBox()
        self.baza.addItems(list(Plan.AXE))
        for k in "xy":
            self.axa.addItem("", k)
        self.cota, self.loc, self.unghi = Numar(20.0), Numar(0.0), Numar(30.0)
        self.e_cota, self.e_loc = W.QLabel(), W.QLabel()
        self.fata, self.pe = W.QLabel(), None    # pe = suprafata aleasa (referinta)
        self.form.addRow("Suprafata", self.fata)
        self.form.addRow("Fata de planul", self.baza)
        self.form.addRow("Se inclina in jurul", self.axa)
        self.form.addRow("Unghiul [°]", self.unghi)
        self.form.addRow(self.e_loc, self.loc)
        self.form.addRow(self.e_cota, self.cota)
        for c in (self.baza, self.axa):
            c.activated.connect(self._randuri)
            c.activated.connect(lambda _i: self.schimbat.emit())
        for n in (self.cota, self.loc, self.unghi):
            n.schimbat.connect(self.schimbat)
            n.returnPressed.connect(self.gata)

    def pune(self, fel, o, baza="XY"):
        self.fel = o["fel"] if o else fel
        self.blockSignals(True)
        self.titlu.setText("Modifica " + o["nume"] if o else self.TITLU[fel])
        self.pe = dict(o["baza"]) if self.fel == "suprafata" and o else None
        self.baza.setCurrentText(o["baza"] if o and self.pe is None else baza)
        self.axa.setCurrentIndex(self.axa.findData(o.get("axa", "x")) if o else 0)
        self.cota.pune(o["cota"] if o else 20.0 if fel == "paralel" else 0.0)
        self.loc.pune(o.get("loc", 0.0) if o else 0.0)
        self.unghi.pune(o.get("unghi", 30.0) if o else 30.0)
        self.blockSignals(False)
        self._randuri()

    def _randuri(self, *_):
        p, inc, pe = Plan(self.baza.currentText()), self.fel == "inclinat", self.fel == "suprafata"
        self.form.setRowVisible(self.fata, pe)
        self.form.setRowVisible(self.baza, not pe)
        for k, t in enumerate(p.axe):
            self.axa.setItemText(k, f"axei paralele cu {t}")
        for w in (self.axa, self.unghi, self.loc):
            self.form.setRowVisible(w, inc)
        self.e_loc.setText(f"Axa este la {p.axe[1 - self.axa.currentIndex()]} [mm]")
        self.e_cota.setText("Departarea [mm]" if pe else f"Axa este la {p.axa[0]} [mm]" if inc else f"Distanta pe {p.axa[0]} [mm]")

    def din_punct(self, q):
        """Planul trece prin punctul 3D q."""
        p = Plan(self.baza.currentText())
        self.cota.pune(float(q @ p.axa[1]))
        if self.fel == "inclinat":
            self.loc.pune(float(q @ (p.y if self.axa.currentData() == "x" else p.x)))

    def valori(self):
        d = dict(fel=self.fel, baza=self.pe if self.fel == "suprafata" else self.baza.currentText(), cota=self.cota.valoare())
        if self.fel == "inclinat":
            d.update(axa=self.axa.currentData(), unghi=self.unghi.valoare(), loc=self.loc.valoare())
        return None if None in d.values() else d


class PanouFigura(_Panou):
    """Cerc, dreptunghi, linie: primul punct, apoi marimile. Casutele urmaresc mouse-ul pana se scrie in ele."""
    TITLU = {"linie": "Linie", "dreptunghi": "Dreptunghi", "cerc": "Cerc"}
    MARIMI = {"linie": ("Lungimea [mm]", "Unghiul [°]"), "dreptunghi": ("Latimea [mm]", "Inaltimea [mm]"),
              "cerc": ("Diametrul [mm]", None)}
    enter = QtCore.Signal()

    def __init__(self):
        super().__init__("Linie")
        self.in_ = W.QComboBox()
        self.in_.setToolTip("Figurile din acelasi desen pot inchide impreuna un profil")
        self.p = [Numar(0.0), Numar(0.0)]
        self.m = [Numar(0.0), Numar(0.0)]
        self.e_p, self.e_m = [W.QLabel(), W.QLabel()], [W.QLabel(), W.QLabel()]
        self.scris = set()                       # casutele in care s-a scris: "p0", "p1", "m0", "m1"
        self.form.addRow("In desenul", self.in_)
        for k in range(2):
            self.form.addRow(self.e_p[k], self.p[k])
        for k in range(2):
            self.form.addRow(self.e_m[k], self.m[k])
        for f, ls in (("p", self.p), ("m", self.m)):
            for k, w in enumerate(ls):
                w.textEdited.connect(lambda _t, c=f"{f}{k}": (self.scris.add(c), self.schimbat.emit()))
                w.returnPressed.connect(self.enter)
        self.b_ok.setText("Pune")
        self.b_nu.setText("Gata")
        self.b_ok.clicked.disconnect()
        self.b_ok.clicked.connect(self.enter)

    def pune(self, fel, plan):
        self.titlu.setText(self.TITLU[fel])
        ce = {"cerc": "Centrul", "dreptunghi": "Coltul", "linie": "Inceputul"}[fel]
        for k in range(2):
            self.e_p[k].setText(f"{ce} {plan.axe[k]} [mm]")
            t = self.MARIMI[fel][k]
            self.form.setRowVisible(self.m[k], t is not None)
            if t:
                self.e_m[k].setText(t)

    def pune_desene(self, desene, ales):
        """desene = [(numele, id)]; None = desen nou."""
        self.in_.blockSignals(True)
        self.in_.clear()
        for t, k in [*desene, ("Desen nou", None)]:
            self.in_.addItem(t, k)
        self.in_.setCurrentIndex(max(self.in_.findData(ales), 0) if ales is not None else self.in_.count() - 1)
        self.in_.blockSignals(False)

    def pas(self, k):
        """0 = se alege primul punct, 1 = marimile."""
        for w in self.p:
            w.setEnabled(k == 0)
        for w in self.m:
            w.setEnabled(k == 1)
        self.scris -= {"m0", "m1"} if k == 0 else {"p0", "p1"}
        w = (self.p if k == 0 else self.m)[0]
        w.setFocus()
        w.selectAll()

    def arata(self, f, valori):
        """Valorile dupa mouse, numai in casutele in care nu s-a scris."""
        for k, (w, v) in enumerate(zip(self.p if f == "p" else self.m, valori)):
            if f"{f}{k}" not in self.scris and v is not None and w.text() != nr(v):
                w.setText(nr(v))
                w.setStyleSheet("")
                if w.hasFocus():
                    w.selectAll()

    def fixat(self, k):
        """Marimea scrisa de mana sau None."""
        return self.m[k].valoare() if f"m{k}" in self.scris else None

    def gresit(self):
        w = self.p if self.p[0].isEnabled() else self.m
        return any(not x.isHidden() and x.valoare() is None for x in w)


class PanouTrim(_Panou):
    def __init__(self):
        super().__init__("Trim")
        self.b_ok.setText("Gata")
        self.b_nu.hide()                         # se taie la fiecare clic; inapoi cu Anuleaza


class PanouMasura(_Panou):
    def __init__(self):
        super().__init__("Masura")
        self.plan = W.QComboBox()
        self.a, self.b = W.QLabel(), W.QLabel()
        self.rez = W.QLabel()
        self.rez.setWordWrap(True)
        self.rez.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.ramane = W.QCheckBox("Cota ramane pe piesa")
        self.ramane.setChecked(True)
        self.ramane.setToolTip("Fara bifa, masura se vede numai pana la urmatoarea")
        self.form.addRow("In planul", self.plan)
        self.form.addRow("De la", self.a)
        self.form.addRow("Pana la", self.b)
        self.form.addRow(self.ramane)
        self.form.addRow(self.rez)
        self.plan.activated.connect(lambda _i: self.schimbat.emit())
        self.b_ok.setText("Gata")
        self.b_nu.hide()

    def pune_planuri(self, planuri):
        """[(numele, ref, Plan)]"""
        ales = self.plan.currentData()
        self.plan.clear()
        for t, k in [("Dupa vedere", None)] + [(t, k) for t, k, _p in planuri]:
            self.plan.addItem(t, k)
        self.plan.setCurrentIndex(max(self.plan.findData(ales), 0))


class PanouText(_Panou):
    """Textul de pe piesa: ce se scrie, cum si unde."""
    actiune = QtCore.Signal(str)

    def __init__(self):
        super().__init__("Text pe piesa")
        self.text = W.QPlainTextEdit()
        self.text.setPlaceholderText("Scrieti aici. Enter = rand nou")
        self.text.setFixedHeight(66)
        self.text.setTabChangesFocus(True)
        self.fel, self.font_ = W.QComboBox(), W.QComboBox()
        self.fel.addItem("Gravat (adancit)", "gravat")
        self.fel.addItem("In relief (iesit)", "relief")
        self.h, self.dist, self.unghi = Numar(8.0, pozitiv=True), Numar(0.5, pozitiv=True), Numar(0.0)
        self.h.setToolTip("Inaltimea literelor mari")
        self.b_fata, self.b_origine = W.QPushButton(), W.QPushButton()
        for b in (self.b_fata, self.b_origine):
            b.setObjectName("camp")
        self.b_fata.setToolTip("Clic pe piesa: textul vine acolo")
        self.b_origine.setToolTip("Apasati: coordonatele se masoara iar de la originea piesei; textul ramane pe loc")
        self.b_origine.clicked.connect(lambda: self.actiune.emit("origine"))
        self.xyz, self.axe = [Numar(0.0) for _ in "XYZ"], [0, 1]
        self.form.addRow(self.text)
        self.form.addRow("Felul", self.fel)
        self.form.addRow("Font", self.font_)
        self.form.addRow("Litere [mm]", self.h)
        self.form.addRow("Adancime [mm]", self.dist)
        self.form.addRow("Rotit [grade]", self.unghi)
        self.form.addRow("Suprafata", self.b_fata)
        self.form.addRow("Masurat de la", self.b_origine)
        for x, w in zip("XYZ", self.xyz):
            self.form.addRow(f"{x} [mm]", w)
        for w in (self.h, self.dist, self.unghi, *self.xyz):
            w.schimbat.connect(self.schimbat)
        self.text.textChanged.connect(self.schimbat)
        self.fel.activated.connect(self._fel)
        self.font_.activated.connect(self.schimbat)
        for t in ("Ctrl+Return", "Ctrl+Enter"):
            QtGui.QShortcut(QtGui.QKeySequence(t), self, self.gata.emit)

    def _fel(self, *_):
        self.form.labelForField(self.dist).setText("Inaltime relief [mm]" if self.fel.currentData() == "relief" else "Adancime [mm]")
        self.schimbat.emit()

    def pune(self, o):
        from .litere import fonturi
        self.blockSignals(True)
        if not self.font_.count():
            self.font_.addItems([f[0] for f in fonturi()])
        if self.font_.findText(o["font"]) < 0:   # font care lipseste pe acest calculator
            self.font_.addItem(o["font"])
        self.font_.setCurrentText(o["font"])
        self.fel.setCurrentIndex(self.fel.findData(o["fel"]))
        self.text.setPlainText(o["text"])
        self.text.selectAll()
        for w, k in ((self.h, "h"), (self.dist, "dist"), (self.unghi, "unghi")):
            w.pune(o[k])
        self.pune_coordonate((0.0, 0.0, 0.0))
        self._fel()
        self.blockSignals(False)

    def pune_axe(self, axe):
        self.axe = axe

    def pune_coordonate(self, d):
        for w, v in zip(self.xyz, d):
            w.pune(v)

    def arata_loc(self, da):
        self.form.setRowVisible(self.b_origine, da)
        for k, w in enumerate(self.xyz):
            self.form.setRowVisible(w, da and k in self.axe)

    def coordonate(self):
        d = [w.valoare() for w in self.xyz]
        return None if None in d else d

    def valori(self):
        d = dict(text=self.text.toPlainText(), fel=self.fel.currentData(), font=self.font_.currentText(), h=self.h.valoare(),
                 dist=self.dist.valoare(), unghi=self.unghi.valoare())
        return None if None in d.values() else d


class PanouMuta(_Panou):
    """Deplasarea unui corp: felul ei si datele fiecaruia."""
    actiune = QtCore.Signal(str)                 # ce se alege in vedere: "corp", "a", "b", "axa", "prin", "fata"; "mod", "mana"
    MODURI = {"translatie": "Translatie pe X, Y, Z", "punct": "Punct pe punct", "rotatie": "Rotatie in jurul unei axe",
              "asaza": "Suprafata pe un plan"}

    def __init__(self):
        super().__init__("Deplaseaza un corp")
        self.c_mod = W.QComboBox()
        for k, t in self.MODURI.items():
            self.c_mod.addItem(t, k)
        self.b_corp, self.b_a, self.b_b, self.b_m, self.b_prin, self.b_fata = (W.QPushButton() for _ in range(6))
        for k, b in (("corp", self.b_corp), ("a", self.b_a), ("b", self.b_b), ("axa", self.b_m), ("prin", self.b_prin), ("fata", self.b_fata)):
            b.setObjectName("camp")
            b.setCheckable(True)
            b.clicked.connect(lambda _c, k=k: self.actiune.emit(k))
        self.d, self.la = ([Numar(0.0) for _ in "XYZ"] for _ in range(2))
        self.axa, self.prin, self.unghi = W.QComboBox(), W.QComboBox(), Numar(90.0)
        for t, k in (("X", 0), ("Y", 1), ("Z", 2), ("O muchie sau o axa (clic)", "m")):
            self.axa.addItem(t, k)
        for t, k in (("Mijlocul corpului", "mijloc"), ("Originea (0, 0, 0)", "origine"), ("Un punct ales (clic)", "pct")):
            self.prin.addItem(t, k)
        self.plan, self.sens = W.QComboBox(), 1
        self.xyz_cap = W.QLabel("Punctul ajunge la:")
        self.b_int = W.QPushButton("De partea cealalta a planului")
        self.b_int.clicked.connect(self._intoarce)
        self.form.addRow("Felul", self.c_mod)
        self.form.addRow("Corpul", self.b_corp)
        for x, w in zip("XYZ", self.d):
            self.form.addRow(f"Pe {x} [mm]", w)
        self.form.addRow("Punctul de pe corp", self.b_a)
        self.form.addRow("Vine in", self.b_b)
        self.form.addRow(self.xyz_cap)
        for x, w in zip("XYZ", self.la):
            self.form.addRow(f"{x} [mm]", w)
            w.textEdited.connect(lambda *_: self.actiune.emit("mana"))
        self.form.addRow("Axa", self.axa)
        self.form.addRow("", self.b_m)
        self.form.addRow("Trece prin", self.prin)
        self.form.addRow("", self.b_prin)
        self.form.addRow("Unghiul [°]", self.unghi)
        self.unghi.setToolTip("Pozitiv = invers acelor de ceas, privit dinspre varful axei; negativ = in sensul lor")
        self.form.addRow("Suprafata", self.b_fata)
        self.form.addRow("Pe planul", self.plan)
        self.form.addRow(self.b_int)
        for w in (*self.d, self.unghi, *self.la):
            w.returnPressed.connect(self.gata)
        for w in (*self.d, self.unghi):
            w.schimbat.connect(self.schimbat)
        self.plan.activated.connect(lambda *_: self.schimbat.emit())
        for w in (self.c_mod, self.axa, self.prin):
            w.activated.connect(self._alt)

    def mod(self):
        return self.c_mod.currentData()

    def pune_planuri(self, planuri):
        """[(numele, ref, Plan)]"""
        self.plan.clear()
        for t, ref, _pl in planuri:
            self.plan.addItem(t, ref)

    def pune(self, o, mod, axa, plan):
        """Datele deplasarii o sau cele de pornire."""
        o = o or dict.fromkeys(("d", "a", "b", "axa", "prin", "unghi", "fata", "plan", "sens"))
        mod = o.get("mod") or mod
        self.blockSignals(True)
        self.c_mod.setCurrentIndex(self.c_mod.findData(mod))
        for w, v in zip(self.d, o["d"] or (0.0, 0.0, 0.0)):
            w.pune(v)
        self.pune_la((o["b"] or {}).get("d") or (0.0, 0.0, 0.0))
        a = o["axa"] if o["axa"] is not None else 2 if axa is None else axa
        self.axa.setCurrentIndex(self.axa.findData("m" if isinstance(a, dict) else a))
        self.prin.setCurrentIndex(self.prin.findData("pct" if isinstance(o["prin"], dict) else o["prin"] or "mijloc"))
        self.unghi.pune(90.0 if o["unghi"] is None else o["unghi"])
        self.plan.setCurrentIndex(max(self.plan.findData(plan if o["plan"] is None else o["plan"]), 0))
        self.sens = o["sens"] or 1
        self.blockSignals(False)
        self._randuri()

    def pune_la(self, p):
        for w, v in zip(self.la, p):
            w.pune(v)

    def la_valoare(self):
        """Tastatura, in casuta care urmeaza de scris."""
        w = {"translatie": self.d[0], "rotatie": self.unghi}.get(self.mod())
        if w:
            w.setFocus()
            w.selectAll()

    def _alt(self, *_):
        self._randuri()
        self.actiune.emit("mod")

    def _intoarce(self):
        self.sens = -self.sens
        self.schimbat.emit()

    def _randuri(self):
        vis, mod = self.form.setRowVisible, self.mod()
        rot, m = mod == "rotatie", self.axa.currentData() == "m"
        vis(self.b_corp, mod in ("translatie", "rotatie"))
        for w in self.d:
            vis(w, mod == "translatie")
        for w in (self.b_a, self.b_b):
            vis(w, mod == "punct")
        for w in (self.xyz_cap, *self.la):
            vis(w, False)
        vis(self.axa, rot)
        vis(self.b_m, rot and m)
        vis(self.prin, rot and not m)
        vis(self.b_prin, rot and not m and self.prin.currentData() == "pct")
        vis(self.unghi, rot)
        for w in (self.b_fata, self.plan, self.b_int):
            vis(w, mod == "asaza")

    def valori(self):
        """Valorile modului ales sau None daca una este gresita."""
        v = dict(d=[w.valoare() for w in self.d], la=[w.valoare() for w in self.la], unghi=self.unghi.valoare(),
                 axa=self.axa.currentData(), prin=self.prin.currentData(), plan=self.plan.currentData(), sens=self.sens)
        gresit = {"translatie": None in v["d"], "punct": None in v["la"], "rotatie": v["unghi"] is None, "asaza": False}[self.mod()]
        return None if gresit else v
