"""Panourile din stanga, sub arbore: cate unul pentru fiecare comanda si unul pentru datele unui desen importat."""
import math

from PySide6 import QtCore, QtWidgets

from .gauri import FILETE, LAMAJ, MENIU, NUMAI_CERC, SURUB, TRECERE, filet_apropiat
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


def buton_multe():
    """Butonul care tine deschisa alegerea: fiecare clic adauga o forma."""
    b = W.QPushButton("+  Mai multe forme")
    b.setObjectName("camp")
    b.setCheckable(True)
    b.setToolTip("Cat este apasat, fiecare clic pe o forma o adauga; inca un clic pe ea o scoate.\n"
                 "La fel, oricand: Ctrl + clic pe forma.")
    return b


class PanouExtrude(_Panou):
    cere = QtCore.Signal(object)                 # "profil", "multe" sau felul bazei ales de utilizator

    def __init__(self):
        super().__init__("Extrude")
        self.profil = W.QPushButton()            # apasat = clicurile din vedere aleg profilul
        self.profil.setObjectName("camp")
        self.profil.setCheckable(True)
        self.profil.setToolTip("Apasati ca sa alegeti alt profil")
        self.profil.clicked.connect(lambda: self.cere.emit("profil"))
        self.multe = buton_multe()
        self.multe.clicked.connect(lambda: self.cere.emit("multe"))
        self.toate = W.QCheckBox()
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
        self.form.addRow(self.toate)
        self.form.addRow("Profil", self.profil)
        self.form.addRow("", self.multe)
        self.form.addRow("Baza", self.baza)
        self.form.addRow(self.e_cota, self.cota)
        self.form.addRow("Distanta [mm]", self.dist)
        self.form.addRow("Directia", self.sens)
        self.form.addRow(self.contact)
        self.form.addRow(self.unit)
        self.form.addRow(self.separat)
        self.atinge([])
        self.pune_grup(None, 0)
        self.cota.schimbat.connect(self.schimbat)
        self.cota.returnPressed.connect(self.gata)
        self.dist.schimbat.connect(self.schimbat)
        self.sens.currentIndexChanged.connect(self.schimbat)
        self.dist.returnPressed.connect(self.gata)
        self.pune_plan(Plan("XY"))

    def pune_plan(self, plan):
        """Directiile se numesc dupa axa piesei: XY -> Z+ / Z-."""
        ales = self.sens.currentData() or "+"
        axa = plan.axa[0]
        plus = plan.n @ plan.axa[1] > 0
        self.sens.blockSignals(True)
        self.sens.clear()
        for cod, sus in (("+", plus), ("-", not plus)):
            extra = {"Z+": " (in sus)", "Z-": " (in jos)", "N+": " (perpendicular)"}.get(axa + ("+" if sus else "-"), "")
            self.sens.addItem(f"{axa}{'+' if sus else '-'}{extra}", cod)
        self.sens.addItem("Simetric", "=")
        self.sens.setCurrentIndex(self.sens.findData(ales))
        self.sens.blockSignals(False)
        self.e_cota.setText(f"Cota {axa} [mm]")

    def pune_grup(self, oid, n):                 # si la PanouGol
        """oid = operatia care se modifica (atunci nu se mai adauga forme); n = cate s-au facut odata cu ea."""
        self.form.setRowVisible(self.multe, oid is None)
        self.form.setRowVisible(self.toate, n > 1)
        self.toate.setText(f"Se schimba toate cele {n} facute odata")
        self.toate.setChecked(n > 1)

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
        self.pune_planuri([(k, k, Plan(k)) for k in Plan.AXE])
        self.cota, self.dx, self.dy = Numar(), Numar(), Numar()
        self.e_cota, self.e_dx, self.e_dy = W.QLabel(), W.QLabel(), W.QLabel()
        self.b_inapoi = W.QPushButton("Adu inapoi ce s-a sters")
        self.form.addRow(self.info)
        self.form.addRow(self.b_inapoi)
        self.form.addRow("Planul", self.plan)
        self.form.addRow(self.e_cota, self.cota)
        self.form.addRow(self.e_dx, self.dx)
        self.form.addRow(self.e_dy, self.dy)
        self.plan.currentIndexChanged.connect(self._etichete)
        for n in (self.cota, self.dx, self.dy):
            n.returnPressed.connect(self.gata)
        self._etichete()
        self.b_ok.setText("Aplica")
        self.b_nu.setText("Inchide")

    def pune_planuri(self, planuri):
        """Planurile in care se poate aseza desenul: [(numele, ref, Plan)]."""
        self.planuri = {ref: pl for _t, ref, pl in planuri}
        self.plan.blockSignals(True)
        self.plan.clear()
        for t, ref, _pl in planuri:
            self.plan.addItem(t, ref)
        self.plan.blockSignals(False)

    def _etichete(self, *_):
        p = self.planuri.get(self.plan.currentData())
        if p:
            self.e_cota.setText(f"{p.axa[0]} al planului [mm]" if isinstance(p.ref, str) else f"Mutare pe {p.axa[0]} [mm]")
            self.e_dx.setText(f"Mutare pe {p.axe[0]} [mm]")
            self.e_dy.setText(f"Mutare pe {p.axe[1]} [mm]")

    def arata(self, o, s):
        """o = importul, s = desenul lui fara elementele sterse."""
        t = [f"<b>{o['nume']}</b>", f"Unitati in fisier: {s.info['unitati']}",
             f"Profile inchise: {len(s.profile)}"]
        if s.deschise():
            t.append(f"Linii care nu inchid un profil: {s.deschise()} (gri in desen)")
        aux = sum(1 for i, e in enumerate(s.elemente) if e.get("aux") and i not in s.sterse)
        if aux:
            t.append(f"Axe / linii ajutatoare: {aux}")
        if s.info["ignorate"]:
            t.append("Neimportate: " + ", ".join(f"{k} {n}" for k, n in s.info["ignorate"].items()))
        if o.get("sterse"):
            t.append(f"Linii sterse din desen: {len(o['sterse'])}")
        self.info.setText("<br>".join(t))
        self.form.setRowVisible(self.b_inapoi, bool(o.get("sterse")))
        self.titlu.setText("Desen importat" if o["tip"] == "import" else "Desen")
        self.plan.setCurrentIndex(self.plan.findData(o["plan"]))
        self._etichete()
        for c, k in ((self.cota, "cota"), (self.dx, "dx"), (self.dy, "dy")):
            c.pune(o[k])
        self.spune("")

    def valori(self):
        v = dict(plan=self.plan.currentData(), cota=self.cota.valoare(), dx=self.dx.valoare(), dy=self.dy.valoare())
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


class PanouGol(_Panou):
    """Gol: forma, felul golului (intrebat de fiecare data) si datele lui."""
    actiune = QtCore.Signal(str)                 # "forma", "multe", "intoarce"

    def __init__(self):
        super().__init__("Gol")
        self.forma = W.QPushButton()
        self.forma.setObjectName("camp")
        self.forma.setCheckable(True)
        self.forma.setToolTip("Apasati ca sa alegeti alta forma")
        self.forma.clicked.connect(lambda: self.actiune.emit("forma"))
        self.multe = buton_multe()
        self.multe.clicked.connect(lambda: self.actiune.emit("multe"))
        self.toate = W.QCheckBox()
        self.intrebare = W.QLabel("<b>Ce fel de gol este?</b>")
        self.fel = {k: W.QRadioButton(t) for k, t in (
            ("stanta", "Gaura de stanta"), ("stift", "Gaura de stift"), ("surub", "Gaura de surub"),
            ("simplu", "Alt gol, drept sau conic"))}
        self.grup = W.QButtonGroup(self)
        for r in self.fel.values():
            self.grup.addButton(r)
        self.drept, self.unghi = Numar(5.0, pozitiv=True), Numar(1.0, pozitiv=True)
        self.pereti = W.QComboBox()
        for t, k in (("Drepti", 0), ("Conici, se largeste", 1), ("Conici, se ingusteaza", -1)):
            self.pereti.addItem(t, k)
        self.m, self.din_meniu = 8, False        # surubul ales in meniul de la Peretii; il arata acum lista Surubul?
        self.surub = W.QComboBox()
        for k, t in SURUB.items():
            self.surub.addItem(t, k)
        self.filet = W.QComboBox()
        for m, (pas, _b) in FILETE.items():
            self.filet.addItem(f"M{m} x {nr(pas)}", m)
        self.gaura, self.lamaj, self.lamaj_h = (Numar(1.0, pozitiv=True) for _ in range(3))
        self.diametru = None                     # al cercului desenat
        self.strapuns = W.QComboBox()
        self.strapuns.addItem("Strapuns", True)
        self.strapuns.addItem("Pana la adancimea", False)
        self.dist = Numar(10.0, pozitiv=True)
        self.loc = W.QLabel()
        self.loc.setWordWrap(True)
        self.b_int = W.QPushButton("Din partea cealalta")
        self.b_int.setToolTip("Golul porneste de pe partea opusa a corpului")
        self.b_int.clicked.connect(lambda: self.actiune.emit("intoarce"))
        self.form.addRow(self.toate)
        self.form.addRow("Forma", self.forma)
        self.form.addRow("", self.multe)
        self.form.addRow(self.intrebare)
        for r in self.fel.values():
            self.form.addRow(r)
        self.form.addRow("Peretii", self.pereti)
        self.form.addRow("Gaura este", self.surub)
        self.form.addRow("Surubul", self.filet)
        self.form.addRow("Gaura Ø [mm]", self.gaura)
        self.form.addRow("Lamaj Ø [mm]", self.lamaj)
        self.form.addRow("Adancime lamaj [mm]", self.lamaj_h)
        self.form.addRow("Portiune dreapta [mm]", self.drept)
        self.form.addRow("Unghi pe perete [°]", self.unghi)
        self.form.addRow("Adancimea", self.strapuns)
        self.form.addRow("Adancimea [mm]", self.dist)
        self.form.addRow("Porneste de la", self.loc)
        self.form.addRow(self.b_int)
        self.surub.activated.connect(self._propune)
        self.filet.activated.connect(self._din_tabel)
        for n in (self.drept, self.unghi, self.dist, self.gaura, self.lamaj, self.lamaj_h):
            n.schimbat.connect(self.schimbat)
            n.returnPressed.connect(self.gata)
        self.filet.activated.connect(self._tine_filet)
        self.pereti.activated.connect(self._din_pereti)
        self.grup.buttonClicked.connect(self._din_pereti)
        for c in (self.pereti, self.surub, self.filet, self.strapuns):
            c.activated.connect(self._fel)
        self.grup.buttonClicked.connect(self._fel)

    def _gaura_meniu(self):
        """Gaura aleasa in lista Peretii (cod din MENIU) sau None."""
        k = self.pereti.currentData()
        return k if self.fel["simplu"].isChecked() and k in MENIU else None

    def fel_ales(self):
        k = self._gaura_meniu()
        return MENIU[k][1] if k else next((k for k, r in self.fel.items() if r.isChecked()), None)

    def _din_pereti(self, *_):
        """La o gaura de surub din lista Peretii, surubul se alege liber: diametrul cercului desenat nu conteaza."""
        k = self._gaura_meniu()
        if k and MENIU[k][2]:
            self.surub.setCurrentIndex(self.surub.findData(MENIU[k][2]))
            self.filet.setCurrentIndex(self.filet.findData(self.m))
            self.din_meniu = True
            self._din_tabel()
        elif self.din_meniu and self.fel["surub"].isChecked():
            self.din_meniu = False
            self._propune()

    def _tine_filet(self, *_):
        if self._gaura_meniu():
            self.m = self.filet.currentData()

    def _con(self):
        """Peretii: 0 = drepti, 1 = se largeste, -1 = se ingusteaza."""
        k = self.pereti.currentData()
        return 0 if k in MENIU else k

    def _fara_fel(self):
        self.grup.setExclusive(False)
        for r in self.fel.values():
            r.setChecked(False)
        self.grup.setExclusive(True)

    def pune(self, o, drept, unghi):
        """Datele golului o, sau cele de pornire: felul nu este ales, ca sa fie intrebat."""
        self._fara_fel()
        self.drept.pune(drept)
        self.unghi.pune(unghi)
        self.pereti.setCurrentIndex(0)
        self.strapuns.setCurrentIndex(0)
        self.surub.setCurrentIndex(0)
        self.diametru, self.din_meniu = None, False
        if o:
            self.fel[o["fel"]].setChecked(True)
            if o["fel"] == "stanta":
                self.drept.pune(o["drept"])
            if o["unghi"]:
                self.unghi.pune(abs(o["unghi"]))
                self.pereti.setCurrentIndex(self.pereti.findData(1 if o["unghi"] > 0 else -1))
            if o["dist"] is not None:
                self.strapuns.setCurrentIndex(1)
                self.dist.pune(o["dist"])
            if o.get("filet"):
                self.m = o["filet"]
                self.filet.setCurrentIndex(self.filet.findData(o["filet"]))
                self.surub.setCurrentIndex(self.surub.findData(o.get("surub") or "tarod"))
                self._din_tabel()
                for w, k in ((self.gaura, "gaura"), (self.lamaj, "lamaj"), (self.lamaj_h, "lamaj_h")):
                    if o.get(k):
                        w.pune(o[k])
        self._randuri()

    pune_grup = PanouExtrude.pune_grup

    def forma_noua(self, diametru):
        """S-a ales alta forma; diametru = al cercului sau None."""
        self.diametru, meniu = diametru, self._gaura_meniu()
        if diametru and not (meniu and self.din_meniu):
            self._propune()
        elif not diametru and (meniu or self.fel_ales() in NUMAI_CERC):
            self.pereti.setCurrentIndex(0)
            self._fara_fel()

    def _propune(self, *_):
        """Surubul potrivit cercului desenat, dupa felul gaurii."""
        if self.diametru:
            m = filet_apropiat(self.diametru, self.surub.currentData())
            self.filet.setCurrentIndex(self.filet.findData(m))
        self._din_tabel()

    def _din_tabel(self, *_):
        """Cotele din tabel ale surubului ales; dupa aceea se pot schimba de mana."""
        m, var = self.filet.currentData(), self.surub.currentData()
        self.gaura.setReadOnly(var == "tarod")   # burghiul pentru tarod este cel din tabel
        for w, v in ((self.gaura, FILETE[m][1] if var == "tarod" else TRECERE[m]), (self.lamaj, LAMAJ[m][0]),
                     (self.lamaj_h, LAMAJ[m][1])):
            w.pune(v)

    def cerc(self, da, forma):
        """Stiftul, surubul si gaurile din lista Peretii se intreaba numai la cercuri."""
        if da != (self.pereti.count() > 3):
            if da:
                self.pereti.insertSeparator(3)
                for k, (t, _f, _s) in MENIU.items():
                    self.pereti.addItem(t, k)
            while not da and self.pereti.count() > 3:
                self.pereti.removeItem(self.pereti.count() - 1)
        self.form.setRowVisible(self.intrebare, forma)
        for k, r in self.fel.items():
            self.form.setRowVisible(r, forma and (da or k not in NUMAI_CERC))
        self._randuri()

    def _fel(self, *_):
        self._randuri()
        self.schimbat.emit()

    def _randuri(self):
        f, vis = self.fel_ales(), self.form.setRowVisible
        for w in (self.filet, self.gaura):
            vis(w, f == "surub")
        vis(self.surub, f == "surub" and not self._gaura_meniu())      # varianta este aleasa deja in Peretii
        for w in (self.lamaj, self.lamaj_h):
            vis(w, f == "surub" and self.surub.currentData() == "lamaj")
        vis(self.drept, f == "stanta")
        vis(self.pereti, self.fel["simplu"].isChecked())
        vis(self.unghi, f == "stanta" or (f == "simplu" and self._con() != 0))
        vis(self.strapuns, f in ("simplu", "surub"))
        vis(self.dist, f in ("simplu", "surub") and not self.strapuns.currentData())

    def pune_loc(self, text, are):
        self.loc.setText(text)
        self.form.setRowVisible(self.loc, are)
        self.form.setRowVisible(self.b_int, are)

    def valori(self):
        """Datele golului sau None daca lipseste ori este gresita una."""
        f = self.fel_ales()
        d = dict(fel=f, dist=None, unghi=0.0, drept=0.0, filet=None, surub=None, gaura=None, lamaj=None, lamaj_h=None)
        if f is None:
            return None
        if f == "stanta":
            d.update(drept=self.drept.valoare(), unghi=self.unghi.valoare())
        if f == "simplu" and self._con():
            u = self.unghi.valoare()
            d["unghi"] = u and u * self._con()
        if f == "surub":
            d.update(filet=self.filet.currentData(), surub=self.surub.currentData())
            cote = {"tarod": (), "trecere": ("gaura",), "lamaj": ("gaura", "lamaj", "lamaj_h")}[d["surub"]]
            for k in cote:
                d[k] = getattr(self, k).valoare()
                if d[k] is None:
                    return None
        if f in ("simplu", "surub") and not self.strapuns.currentData():
            d["dist"] = self.dist.valoare()
            if d["dist"] is None:
                return None
        return None if d["drept"] is None or d["unghi"] is None or abs(d["unghi"]) > 80 else d


class PanouGauri(PanouGol):
    """Gauri puse direct pe un corp: felul si cotele (ca la Gol), suprafata si locurile."""
    FELURI = MENIU

    def __init__(self):
        self.cod, self.diam = None, None
        super().__init__()
        self.cod = W.QComboBox()
        for k, (t, _f, _s) in self.FELURI.items():
            self.cod.addItem(t, k)
        self.diam = Numar(10.0, pozitiv=True)
        self.filet.setCurrentIndex(self.filet.findData(8))
        self.form.setRowVisible(self.multe, False)
        self.b_fata, self.b_origine = W.QPushButton(), W.QPushButton()
        for k, b in (("fata", self.b_fata), ("origine", self.b_origine)):
            b.setObjectName("camp")
            b.setCheckable(True)
            b.clicked.connect(lambda _c, k=k: self.actiune.emit(k))
        self.b_origine.setToolTip("Apasati si alegeti un punct: coordonatele se masoara de la el")
        self.xyz = [Numar(0.0) for _ in "XYZ"]
        self.scris, self.axe = False, [0, 1]
        self.b_adauga, self.b_scoate = W.QPushButton("Adauga"), W.QPushButton("Scoate")
        self.b_adauga.clicked.connect(lambda: self.actiune.emit("adauga"))
        self.b_scoate.clicked.connect(lambda: self.actiune.emit("sterge"))
        self.b_scoate.setToolTip("Scoate gaura aleasa din lista")
        self.locuri = W.QListWidget()
        self.locuri.setFixedHeight(74)
        self.butoane = W.QWidget()
        h = W.QHBoxLayout(self.butoane)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.b_adauga)
        h.addWidget(self.b_scoate)
        self.form.insertRow(0, "Felul", self.cod)
        self.form.insertRow(1, "Diametrul [mm]", self.diam)
        self.form.addRow("Suprafata", self.b_fata)
        self.form.addRow("Masurat de la", self.b_origine)
        for x, w in zip("XYZ", self.xyz):
            self.form.addRow(f"{x} [mm]", w)
            w.textEdited.connect(self._scrie)
            w.schimbat.connect(self.schimbat)
            w.returnPressed.connect(self.enter)
        self.form.addRow(self.butoane)
        self.form.addRow(self.locuri)
        self.diam.schimbat.connect(self.schimbat)
        self.diam.returnPressed.connect(self.gata)
        self.cod.activated.connect(self._alt_fel)
        self._randuri()

    def fel_ales(self):
        return self.FELURI[self.cod.currentData()][1] if self.cod else None

    def _alt_fel(self, *_):
        s = self.FELURI[self.cod.currentData()][2]
        if s:
            self.surub.setCurrentIndex(self.surub.findData(s))
            self._din_tabel()
        self._fel()

    def pune_gaura(self, o, fel, drept, unghi, grup):
        """Datele gaurii o sau, la una noua, felul cerut din meniu; grup = cate gauri au fost facute odata."""
        self.blockSignals(True)
        self.pune(o, drept, unghi)
        if o:
            fel = o["surub"] if o["fel"] == "surub" else o["fel"]
            self.diam.pune(o["diam"])
        if fel:
            self.cod.setCurrentIndex(self.cod.findData(fel))
        if not o:
            s = self.FELURI[self.cod.currentData()][2]
            self.surub.setCurrentIndex(max(self.surub.findData(s), 0))
            self._din_tabel()
        self.toate.setText(f"Se schimba toate cele {grup} gauri facute odata")
        self.toate.setChecked(True)
        self.form.setRowVisible(self.toate, grup > 1)
        self.locuri.clear()
        self.fara_scris()
        self.blockSignals(False)
        self._randuri()

    def _randuri(self):
        super()._randuri()
        if not self.cod:
            return
        vis, f = self.form.setRowVisible, self.fel_ales()
        for w in (self.forma, self.intrebare, *self.fel.values(), self.surub, self.pereti, self.loc, self.b_int):
            vis(w, False)
        vis(self.unghi, f == "stanta")
        vis(self.diam, f != "surub")

    # ---- locurile
    def _scrie(self, *_):
        self.scris = True

    def enter(self):
        """Enter in casuta coordonatelor: intai adauga gaura, apoi (a doua oara) incheie."""
        if self.scris and self.b_adauga.isVisible() and self.window().focusWidget() in self.xyz:
            self.actiune.emit("adauga")
        else:
            self.gata.emit()

    def fara_scris(self):
        self.scris = False

    def pune_coordonate(self, d):
        for w, v in zip(self.xyz, d):
            w.pune(v)
        self.scris = False

    def pune_axe(self, axe):
        """Coordonatele care au rost pe suprafata aleasa (cea de-a treia o da suprafata)."""
        self.axe = axe

    def arata_locuri(self, da, una):
        vis = self.form.setRowVisible
        vis(self.b_origine, da)
        for k, w in enumerate(self.xyz):
            vis(w, da and k in self.axe)
        vis(self.butoane, da and not una)
        vis(self.locuri, da and not una)

    def pune_locuri(self, texte):
        r = self.locuri.currentRow() if len(texte) <= self.locuri.count() else -1     # cea noua devine aleasa
        self.locuri.clear()
        for t, rau in texte:
            it = W.QListWidgetItem(t)
            if rau:
                it.setForeground(QtCore.Qt.red)
                it.setToolTip(rau)
            self.locuri.addItem(it)
        self.locuri.setCurrentRow(min(r, len(texte) - 1) if r >= 0 else len(texte) - 1)
        self.b_scoate.setEnabled(bool(texte))

    def coordonate(self):
        d = [w.valoare() if k in self.axe else 0.0 for k, w in enumerate(self.xyz)]
        return None if None in d else d

    def valori(self):
        d = super().valori()
        if d is None:
            return None
        d["diam"] = d["gaura"] or 10.0 if d["fel"] == "surub" else self.diam.valoare()
        return None if d["diam"] is None else d


class PanouSterge(_Panou):
    def __init__(self):
        super().__init__("Sterge forme 2D")
        self.ce = W.QComboBox()
        for t, k in (("Forma aleasa", "forma"), ("Forma cu tot ce e in ea", "tot"), ("O singura linie", "linie")):
            self.ce.addItem(t, k)
        self.ce.activated.connect(lambda _i: self.schimbat.emit())
        self.form.addRow("Se sterge", self.ce)
        self.b_ok.setText("Sterge")

    def fel(self):
        return self.ce.currentData()


class PanouAxe(_Panou):
    def __init__(self):
        super().__init__("Axe printr-un punct")
        self.plan = W.QComboBox()
        for t, k in (("Ca desenul formei", None), ("X si Y", "XY"), ("X si Z", "XZ"), ("Y si Z", "YZ")):
            self.plan.addItem(t, k)
        self.form.addRow("Paralele cu", self.plan)
        self.b_ok.setText("Gata")
        self.b_nu.hide()                         # axele se fac la fiecare clic; se scot cu Anuleaza


class PanouCopiere(_Panou):
    actiune = QtCore.Signal(str)                 # "ce", "centru", "mod", "mana"
    MODURI = {"liniar": "In linie", "circular": "In cerc, in jurul unui punct", "oglinda": "In oglinda, fata de axe",
              "simetric": "Simetric, fara oglindire"}

    def __init__(self):
        super().__init__("Copiaza")
        self.ce, self.b_centru = W.QPushButton(), W.QPushButton()
        for cod, b in (("ce", self.ce), ("centru", self.b_centru)):
            b.setCheckable(True)
            b.setObjectName("camp")
            b.clicked.connect(lambda _c, cod=cod: self.actiune.emit(cod))
        self.et_centru = W.QLabel()
        self.pct = None                          # punctul ales, ca in document.py; None = coordonatele scrise
        self.pe = W.QComboBox()
        for k in ("x", "y", "xy"):
            self.pe.addItem("", k)
        self.pune_plan(Plan("XY"))
        self.interior = W.QCheckBox("Si tot ce se afla in ea")
        self.mod = W.QComboBox()
        for k, t in self.MODURI.items():
            self.mod.addItem(t, k)
        self.n = W.QSpinBox()
        self.n.setRange(1, 200)
        self.d = [Numar(0.0) for _ in "XYZ"]
        self.c = [Numar(0.0) for _ in "XYZ"]
        self.axa = W.QComboBox()
        self.axa.addItems(list("XYZ"))
        self.unghi = Numar(90.0)
        self.uneste = W.QCheckBox("Se uneste cu corpurile pe care le atinge")
        self.form.addRow("Ce se copiaza", self.ce)
        self.form.addRow(self.interior)
        self.form.addRow("Asezare", self.mod)
        self.form.addRow("Numar de copii", self.n)
        for x, w in zip("XYZ", self.d):
            self.form.addRow(f"Pas pe {x} [mm]", w)
        self.form.addRow("Axa paralela cu", self.axa)
        self.form.addRow(self.et_centru, self.b_centru)
        for x, w in zip("XYZ", self.c):
            self.form.addRow(f"Centrul {x} [mm]", w)
            w.textEdited.connect(self._de_mana)
        self.form.addRow("Fata de axa", self.pe)
        self.form.addRow("Unghi intre copii [°]", self.unghi)
        self.form.addRow(self.uneste)
        for w in (*self.d, *self.c, self.unghi):
            w.schimbat.connect(self.schimbat)
            w.returnPressed.connect(self.gata)
        self.n.valueChanged.connect(self.schimbat)
        self.interior.toggled.connect(self.schimbat)
        self.uneste.toggled.connect(self.schimbat)
        for w in (self.axa, self.pe):
            w.activated.connect(self._schimbat)
        self.mod.activated.connect(self._alt_mod)

    def pune(self, fel, o):
        self.tip = fel
        self.blockSignals(True)
        self.n.setValue(o.get("n", 1) if o else 1)
        self.n.setEnabled(not o or fel == "2d")
        self.interior.setChecked(False)
        self.uneste.setChecked(bool(o and o.get("uneste")))
        self.mod.setCurrentIndex(self.mod.findData(o["mod"]) if o else 0)
        self.axa.setCurrentText(o.get("axa", "Z") if o else "Z")
        for w, k in ((self.d, "d"), (self.c, "c")):
            for x, v in zip(w, [*(o[k] if o else ()), 0.0, 0.0, 0.0]):
                x.pune(v)
        self.unghi.pune(o["unghi"] if o else 90.0)
        self.pct = o and o.get("pct")
        self.pe.setCurrentIndex(self.pe.findData(o and o.get("pe") or "y"))
        self.blockSignals(False)
        self._randuri()

    def pune_plan(self, plan):
        """Axele se numesc dupa planul lor."""
        x, y = plan.axe
        for k, t in enumerate((f"paralela cu {x}", f"paralela cu {y}", "amandoua (3 copii)")):
            self.pe.setItemText(k, t)

    def _de_mana(self, *_):
        self.pct = None                          # centrul scris de mana nu mai urmeaza punctul ales
        self.actiune.emit("mana")

    def _alt_mod(self, *_):
        self._randuri()
        self.actiune.emit("mod")

    def _schimbat(self, *_):
        self._randuri()
        self.schimbat.emit()

    def _randuri(self):
        vis, mod, tri = self.form.setRowVisible, self.mod.currentData(), self.tip == "3d"
        linie, cerc = mod == "liniar", mod == "circular"
        for k, (a, b) in enumerate(zip(self.d, self.c)):
            vis(a, linie and (tri or k < 2))
            vis(b, cerc and "XYZ"[k] != (self.axa.currentText() if tri else "Z"))
        vis(self.axa, cerc and tri)
        vis(self.n, linie or cerc)
        vis(self.b_centru, not linie)
        self.et_centru.setText("Centrul" if cerc else "Axele prin")
        vis(self.pe, not linie and not cerc)
        vis(self.unghi, cerc)

    def valori(self):
        k = 3 if self.tip == "3d" else 2
        d = dict(mod=self.mod.currentData(), n=self.n.value(), d=[w.valoare() for w in self.d[:k]],
                 c=[w.valoare() for w in self.c[:k]], unghi=self.unghi.valoare(),
                 pct=self.pct if self.mod.currentData() != "liniar" else None, pe=self.pe.currentData())
        if None in d["d"] or None in d["c"] or d["unghi"] is None:
            return None
        if k == 3:
            d.update(axa=self.axa.currentText(), uneste=self.uneste.isChecked())
        return d
