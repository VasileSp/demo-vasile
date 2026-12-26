"""Panourile din stanga, sub arbore: Extrude (nou / modificare) si datele unui desen importat."""
import math

from PySide6 import QtCore, QtWidgets

from .montaj import FELURI
from .profile import nr
from .solid import Plan

W = QtWidgets


class Numar(W.QLineEdit):
    """Camp numeric in mm; accepta virgula sau punct."""
    schimbat = QtCore.Signal()

    def __init__(self, v=0.0, pozitiv=False):
        super().__init__(nr(v))
        self.pozitiv = pozitiv
        self.textEdited.connect(self._verifica)

    def valoare(self):
        """Numarul sau None daca textul nu e bun."""
        try:
            v = float(self.text().strip().replace(",", "."))
        except ValueError:
            return None
        return v if math.isfinite(v) and abs(v) < 1e5 and (v > 0 or not self.pozitiv) else None

    def pune(self, v):
        self.setText(nr(v))
        self._verifica()

    def _verifica(self, *_):
        self.setStyleSheet("" if self.valoare() is not None else "background:#ffd9d6")
        self.schimbat.emit()


class _Panou(W.QWidget):
    gata = QtCore.Signal()
    renunta = QtCore.Signal()
    schimbat = QtCore.Signal()

    def __init__(self, titlu):
        super().__init__()
        v = W.QVBoxLayout(self)
        v.setContentsMargins(10, 8, 10, 10)
        self.titlu = W.QLabel(titlu)
        self.titlu.setObjectName("titlu")
        v.addWidget(self.titlu)
        self.form = W.QFormLayout()
        self.form.setVerticalSpacing(7)
        v.addLayout(self.form)
        self.mesaj = W.QLabel()
        self.mesaj.setWordWrap(True)
        v.addWidget(self.mesaj)
        h = W.QHBoxLayout()
        self.b_ok, self.b_nu = W.QPushButton("OK"), W.QPushButton("Renunta")
        self.b_ok.setObjectName("ok")
        self.b_ok.clicked.connect(self.gata)
        self.b_nu.clicked.connect(self.renunta)
        h.addWidget(self.b_ok)
        h.addWidget(self.b_nu)
        v.addLayout(h)
        v.addStretch(1)

    def spune(self, text, rau=False):
        self.mesaj.setText(text)
        self.mesaj.setStyleSheet("color:#b3261e" if rau else "color:#44525f")


class PanouExtrude(_Panou):
    cere = QtCore.Signal(object)                 # "profil" sau felul bazei ales de utilizator

    def __init__(self):
        super().__init__("Extrude")
        self.profil = W.QPushButton()            # apasat = clicurile din vedere aleg profilul
        self.profil.setObjectName("camp")
        self.profil.setCheckable(True)
        self.profil.setToolTip("Apasati ca sa alegeti alt profil")
        self.profil.clicked.connect(lambda: self.cere.emit("profil"))
        self.baza = W.QComboBox()
        self.baza.setToolTip("De unde porneste extrudarea")
        for text, cod in (("alegeti baza...", None), ("", "schita"), ("Suprafata unui corp", "fata"),
                          ("Plan la o cota", "plan")):
            self.baza.addItem(text, cod)
        self.baza.model().item(0).setEnabled(False)
        self.baza.activated.connect(lambda _i: self.cere.emit(self.baza.currentData()))
        self.e_cota, self.cota = W.QLabel(), Numar(0.0)
        self.dist = Numar(20.0, pozitiv=True)
        self.sens = W.QComboBox()
        self.contact = W.QLabel()
        self.contact.setWordWrap(True)
        self.unit, self.separat = W.QRadioButton("Se uneste cu ele"), W.QRadioButton("Ramane corp separat")
        self.unit.setChecked(True)
        self.form.addRow("Profil", self.profil)
        self.form.addRow("Baza", self.baza)
        self.form.addRow(self.e_cota, self.cota)
        self.form.addRow("Distanta [mm]", self.dist)
        self.form.addRow("Directia", self.sens)
        self.form.addRow(self.contact)
        self.form.addRow(self.unit)
        self.form.addRow(self.separat)
        self.atinge([])
        self.cota.schimbat.connect(self.schimbat)
        self.cota.returnPressed.connect(self.gata)
        self.dist.schimbat.connect(self.schimbat)
        self.sens.currentIndexChanged.connect(self.schimbat)
        self.dist.returnPressed.connect(self.gata)
        self.pune_plan("XY")

    def pune_plan(self, plan):
        """Directiile se numesc dupa axa piesei: XY -> Z+ / Z-."""
        ales = self.sens.currentData() or "+"
        axa = Plan.AXA_COTA[plan][0]
        plus = sum(Plan.AXE[plan][2]) > 0
        self.sens.blockSignals(True)
        self.sens.clear()
        for cod, sus in (("+", plus), ("-", not plus)):
            extra = {"Z+": " (in sus)", "Z-": " (in jos)"}.get(axa + ("+" if sus else "-"), "")
            self.sens.addItem(f"{axa}{'+' if sus else '-'}{extra}", cod)
        self.sens.addItem("Simetric", "=")
        self.sens.setCurrentIndex(self.sens.findData(ales))
        self.sens.blockSignals(False)
        self.e_cota.setText(f"Cota {axa} [mm]")

    def pune_baza(self, cod, text_schita="", text_fata=None):
        self.baza.setItemText(1, text_schita)
        self.baza.setItemText(2, text_fata or "Suprafata unui corp")
        self.baza.setCurrentIndex(self.baza.findData(cod) if cod else 0)
        self.form.setRowVisible(self.cota, cod == "plan")
        self.baza.setStyleSheet("" if cod else "QComboBox { border:2px solid #e8590c; }")

    def atinge(self, nume):
        """Corpurile atinse: abia atunci are rost intrebarea daca se unesc."""
        self.contact.setText("<b>Atinge:</b> " + ", ".join(nume) if nume else "")
        for w in (self.contact, self.unit, self.separat):
            self.form.setRowVisible(w, bool(nume))


class PanouImport(_Panou):
    def __init__(self):
        super().__init__("Desen importat")
        self.info = W.QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        self.plan = W.QComboBox()
        self.plan.addItems(list(Plan.AXE))
        self.cota, self.dx, self.dy = Numar(), Numar(), Numar()
        self.e_cota, self.e_dx, self.e_dy = W.QLabel(), W.QLabel(), W.QLabel()
        self.form.addRow(self.info)
        self.form.addRow("Planul", self.plan)
        self.form.addRow(self.e_cota, self.cota)
        self.form.addRow(self.e_dx, self.dx)
        self.form.addRow(self.e_dy, self.dy)
        self.plan.currentTextChanged.connect(self._etichete)
        for n in (self.cota, self.dx, self.dy):
            n.returnPressed.connect(self.gata)
        self._etichete()
        self.b_ok.setText("Aplica")
        self.b_nu.setText("Inchide")

    def _etichete(self, *_):
        p = self.plan.currentText()
        self.e_cota.setText(f"{Plan.AXA_COTA[p][0]} al planului [mm]")
        self.e_dx.setText(f"Mutare pe {p[0]} [mm]")
        self.e_dy.setText(f"Mutare pe {p[1]} [mm]")

    def arata(self, o):
        s = o["schita"]
        t = [f"<b>{o['nume']}</b>", f"Unitati in fisier: {s.info['unitati']}",
             f"Profile inchise: {len(s.profile)}"]
        if s.deschise():
            t.append(f"Linii care nu inchid un profil: {s.deschise()} (gri in desen)")
        aux = sum(1 for e in s.elemente if e.get("aux"))
        if aux:
            t.append(f"Axe / linii ajutatoare: {aux}")
        if s.info["ignorate"]:
            t.append("Neimportate: " + ", ".join(f"{k} {n}" for k, n in s.info["ignorate"].items()))
        self.info.setText("<br>".join(t))
        self.plan.setCurrentText(o["plan"])
        self._etichete()
        for c, k in ((self.cota, "cota"), (self.dx, "dx"), (self.dy, "dy")):
            c.pune(o[k])
        self.spune("")

    def valori(self):
        v = dict(plan=self.plan.currentText(), cota=self.cota.valoare(), dx=self.dx.valoare(), dy=self.dy.valoare())
        return None if None in v.values() else v


class PanouMontaj(_Panou):
    """Ansamblu: elementul de pe piesa, locul unde vine, lista regulilor si datele regulii alese."""
    cere = QtCore.Signal(str)                    # "a" sau "b": ce se alege cu urmatorul clic
    filtru = QtCore.Signal()
    regula = QtCore.Signal(int)                  # alta regula aleasa in lista
    actiune = QtCore.Signal(str)                 # "intoarce", "sterge", "date"

    def __init__(self):
        super().__init__("Monteaza piesa")
        self.fel = W.QComboBox()
        self.fel.addItem("Automat, dupa ce alegeti", None)
        for cod, text in FELURI.items():
            self.fel.addItem(text, cod)
        self.fel.currentIndexChanged.connect(self.filtru)
        self.a, self.b = W.QPushButton(), W.QPushButton()
        for cod, x in (("a", self.a), ("b", self.b)):
            x.setObjectName("camp")
            x.setCheckable(True)
            x.clicked.connect(lambda _c, cod=cod: self.cere.emit(cod))
        self.lista = W.QListWidget()
        self.lista.setMaximumHeight(92)
        self.lista.setWordWrap(True)
        self.lista.currentRowChanged.connect(self.regula)
        self.dist = Numar(0.0)
        self.dist.schimbat.connect(lambda: self.actiune.emit("date"))
        self.dist.returnPressed.connect(self.gata)
        self.mod = W.QComboBox()
        self.mod.addItem("Suprapuse", "coincid")
        self.mod.addItem("Numai paralele", "paralele")
        self.mod.activated.connect(lambda _i: self.actiune.emit("date"))
        self.b_int, self.b_st = W.QPushButton("Intoarce"), W.QPushButton("Sterge regula")
        self.b_int.setToolTip("Intoarce piesa cu 180 de grade la aceasta regula")
        self.b_int.clicked.connect(lambda: self.actiune.emit("intoarce"))
        self.b_st.clicked.connect(lambda: self.actiune.emit("sterge"))
        bt = W.QWidget()
        h = W.QHBoxLayout(bt)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.b_int)
        h.addWidget(self.b_st)
        self.butoane = bt
        for t, x in (("Regula", self.fel), ("De pe piesa", self.a), ("Vine pe", self.b)):
            self.form.addRow(t, x)
        self.form.addRow(self.lista)
        self.form.addRow("Departare [mm]", self.dist)
        self.form.addRow("Muchiile", self.mod)
        self.form.addRow(bt)

    def pune_reguli(self, texte, ales):
        self.lista.blockSignals(True)
        self.lista.clear()
        self.lista.addItems(texte)
        self.lista.setCurrentRow(ales)
        self.lista.blockSignals(False)
        self.form.setRowVisible(self.lista, bool(texte))

    def pune_regula(self, r):
        """Datele regulii alese (None = niciuna)."""
        self.form.setRowVisible(self.butoane, r is not None)
        self.form.setRowVisible(self.dist, r is not None and r["fel"] in ("centre", "suprafete"))
        self.form.setRowVisible(self.mod, r is not None and r["fel"] == "muchii")
        if r is None:
            return
        self.b_int.setEnabled(r["fel"] != "puncte")
        self.dist.blockSignals(True)
        if self.dist.valoare() != r["dist"]:
            self.dist.pune(r["dist"])
        self.dist.blockSignals(False)
        self.mod.setCurrentIndex(max(self.mod.findData(r.get("mod")), 0))
