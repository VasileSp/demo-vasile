"""Fereastra Ansamblu: montaje din mai multe piese .m3d, cu potriviri ca in alte programe CAD.

Se deschide din butonul Ansamblu al ferestrei principale. Calculul este in `asamblare.py` si `potriviri.py`."""
import os

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from . import VERSIUNE, potriviri, solid
from .asamblare import Asamblare, Piesa
from .copiere_ans import CopiereAns, PanouCopiereAns
from .iconite import iconita
from .panouri import Numar, _Panou
from .profile import nr
from .solid import EroareSolid
from .vedere import C_CORP_SEL, C_SEL
from .vedere_ans import VedereAns

Qt, W = QtCore.Qt, QtWidgets
FILTRU, FILTRU_PIESE = "Ansamblu modelare3d (*.m3a)", "Piesa modelare3d (*.m3d)"
TOATE = {"cerc", "muchie", "punct", "axa", "fata"}


class PanouPotrivire(_Panou):
    cere = QtCore.Signal(str)                     # "a" / "b": se alege din nou
    fel = QtCore.Signal(str)
    intoarce = QtCore.Signal()

    def __init__(self):
        super().__init__("Potrivire")
        self.a, self.b = W.QPushButton(), W.QPushButton()
        for k, b, t in (("a", self.a, "Piesa care vine"), ("b", self.b, "Locul ei")):
            b.setObjectName("camp")
            b.setCheckable(True)
            b.clicked.connect(lambda _c, k=k: self.cere.emit(k))
            self.form.addRow(t, b)
        g = W.QWidget()
        gr = W.QGridLayout(g)
        gr.setContentsMargins(0, 2, 0, 2)
        gr.setSpacing(3)
        self.feluri = {}
        for n, (k, t) in enumerate(potriviri.FELURI.items()):
            b = W.QToolButton()
            b.setIcon(iconita("p_" + k))
            b.setIconSize(QtCore.QSize(26, 26))
            b.setText(t)
            b.setToolTip(potriviri.AJUTOR[k])
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setCheckable(True)
            b.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Fixed)
            b.clicked.connect(lambda _c, k=k: self.fel.emit(k))
            gr.addWidget(b, n // 3, n % 3)
            self.feluri[k] = b
        self.form.addRow(g)
        self.val = Numar(0.0)
        self.form.addRow("Distanta [mm]", self.val)
        self.val.schimbat.connect(self.schimbat)
        self.val.returnPressed.connect(self.gata)
        self.b_int = W.QPushButton("Intoarce")
        self.b_int.setToolTip("Celalalt sens, sau de partea cealalta a suprafetei")
        self.b_int.clicked.connect(self.intoarce)
        self.form.addRow(self.b_int)

    def arata(self, a, b, pas, fel, feluri, p=None, sens=False):
        """Textele, felurile care se potrivesc elementelor alese si, daca are, valoarea."""
        self.a.setText(a or "alegeti pe piesa")
        self.b.setText(b or ("alegeti pe alta piesa" if a else ""))
        self.b.setEnabled(bool(a))
        self.a.setChecked(pas == "a")
        self.b.setChecked(pas == "b")
        for k, x in self.feluri.items():
            x.setChecked(k == fel)
            x.setEnabled(k in feluri)
        u = p and potriviri.cu_valoare(p["fel"])
        self.form.setRowVisible(self.val, bool(u))
        self.form.setRowVisible(self.b_int, bool(sens))
        if u:
            self.form.labelForField(self.val).setText({"mm": "Distanta [mm]", "grade": "Unghi [grade]"}[u])
            if self.val.valoare() != p["val"] and not self.val.hasFocus():
                self.val.blockSignals(True)
                self.val.pune(p["val"])
                self.val.blockSignals(False)


class FereastraAnsamblu(CopiereAns, W.QMainWindow):
    def __init__(self, principala, setari):
        super().__init__()
        from .fereastra import STIL
        self.principala, self.setari = principala, setari
        self.ans = Asamblare()
        self.cmd = None                           # potrivirea in lucru: {"pas", "a", "b", "fel", "id", "p", "pas_nou"}
        self.mod, self.S = None, None             # "muta" / "roteste"; sistemul piesei trase cu mouse-ul
        self.setWindowIcon(iconita("ansamblu"))
        self.setStyleSheet(STIL)
        self.setAcceptDrops(True)
        self.resize(1280, 800)
        self._fereastra()
        self._comenzi()
        self._t = QtCore.QTimer(self, singleShot=True, interval=250)
        self._t.timeout.connect(self._valoare)
        self._t_cop = QtCore.QTimer(self, singleShot=True, interval=150)
        self._t_cop.timeout.connect(self._cop_arata)
        self.reface()

    # ================================================== constructia ferestrei
    def _fereastra(self):
        self.v = VedereAns(self)
        self.v.clic.connect(self._clic)
        self.v.peste.connect(self._peste)
        self.v.tras.connect(self._tras)
        self.v.lasat.connect(self._lasat)
        self.arbore = W.QTreeWidget()
        self.arbore.setHeaderHidden(True)
        self.arbore.setIconSize(QtCore.QSize(20, 20))
        self.arbore.setIndentation(14)
        self.arbore.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.arbore.setExpandsOnDoubleClick(False)
        self.arbore.setContextMenuPolicy(Qt.CustomContextMenu)
        self.arbore.customContextMenuRequested.connect(self._meniu)
        self.arbore.currentItemChanged.connect(self._ales)
        self.arbore.itemChanged.connect(self._bifat)
        self.arbore.itemDoubleClicked.connect(lambda it, _c: self.modifica(self._oid(it)))
        self.p = PanouPotrivire()
        self.p.cere.connect(self._cere)
        self.p.fel.connect(self._fel)
        self.p.intoarce.connect(self._intoarce)
        self.p.schimbat.connect(lambda: self._t.start())
        self.p.gata.connect(self._gata)
        self.p.renunta.connect(self._renunta)
        self.panou = W.QStackedWidget()
        self.panou.addWidget(self.p)
        self.p_cop = PanouCopiereAns()
        self.p_cop.actiune.connect(self._cop_actiune)
        self.p_cop.schimbat.connect(lambda: self._t_cop.start())
        self.p_cop.gata.connect(self._gata)
        self.p_cop.renunta.connect(self._renunta)
        self.panou.addWidget(self.p_cop)
        self.panou.hide()                         # numai cat este o comanda in lucru
        cap = W.QLabel("Piese si potriviri")
        cap.setObjectName("cap")
        st = W.QSplitter(Qt.Vertical)
        st.addWidget(self.arbore)
        st.addWidget(self.panou)
        st.setStretchFactor(0, 1)
        st.setCollapsible(0, False)
        self.sp = st
        stanga = W.QWidget()
        lay = W.QVBoxLayout(stanga)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(cap)
        lay.addWidget(st)
        sp = W.QSplitter()
        sp.addWidget(stanga)
        sp.addWidget(self.v)
        sp.setStretchFactor(1, 1)
        sp.setSizes([330, 950])
        sp.setCollapsible(0, False)
        sp.setCollapsible(1, False)
        self.setCentralWidget(sp)
        self.st_text = W.QLabel()
        self.statusBar().addWidget(self.st_text, 1)

    def _act(self, text, f, ic=None, sc=None, ajutor=None, bifa=False):
        a = QtGui.QAction(text, self)
        if ic:
            a.setIcon(iconita(ic))
        if sc:
            a.setShortcut(sc)
        a.setToolTip((ajutor or text) + (f"  ({QtGui.QKeySequence(sc).toString()})" if sc else ""))
        a.setCheckable(bifa)
        a.triggered.connect(lambda *_: f())
        self.addAction(a)
        return a

    def _comenzi(self):
        A = self._act
        self.a_adauga = A("Adauga piese", self.adauga, "adauga_piesa", "Ctrl+I", "Aduce in ansamblu una sau mai multe piese .m3d")
        self.a_curenta = A("Piesa deschisa acum in program", self.adauga_curenta, "piesa")
        self.a_copie = A("Inca una", self.copiaza, "copie3d", ajutor="Pune inca o data piesa aleasa")
        self.a_cop = A("Copiere", self._cop_buton, "copiere", "C", "Copiaza o piesa in linie, in cerc, in oglinda sau simetric", True)
        self.a_potr = A("Potrivire", self.potriveste, "potrivire", "P", "Leaga doua piese: coincident, concentric, insertie, tangent...", True)
        self.a_fix = A("Fixeaza", self.fixeaza, "fixeaza", ajutor="Piesa aleasa sta pe loc; celelalte vin la ea", bifa=True)
        self.a_muta = A("Muta", lambda: self._mod("muta"), "muta", "M", "Se trage piesa cu mouse-ul; potrivirile raman", True)
        self.a_rot = A("Roteste", lambda: self._mod("roteste"), "roteste", "R", "Se roteste piesa cu mouse-ul; potrivirile raman", True)
        self.a_act = A("Actualizeaza", self.actualizeaza, "actualizeaza", "F5", "Citeste din nou piesele modificate intre timp")
        self.a_undo = A("Anuleaza", lambda: self._istoric(self.ans.anuleaza), "undo", "Ctrl+Z")
        self.a_redo = A("Refa", lambda: self._istoric(self.ans.reface), "redo", "Ctrl+Y")
        self.a_sterge = A("Sterge", self.sterge, sc="Del")
        ved = [A(t, lambda c=c: self.v.priveste(c), c, sc, "Vedere: " + t) for t, c, sc in
               (("Sus", "sus", "Ctrl+1"), ("Fata", "fata", "Ctrl+2"), ("Dreapta", "dreapta", "Ctrl+3"), ("Izometric", "izo", "Ctrl+4"))]
        ved.append(A("Incadreaza", self.v.incadreaza, "incadreaza", "F", "Tot ansamblul in fereastra"))
        tb = self.toolbar = self.addToolBar("Ansamblu")
        tb.setMovable(False)
        tb.setContextMenuPolicy(Qt.PreventContextMenu)
        tb.setIconSize(QtCore.QSize(34, 34))
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        tb.addAction(self.a_adauga)
        b, m = tb.widgetForAction(self.a_adauga), W.QMenu(self)
        m.addAction("Din fisiere...", self.adauga)
        m.addAction(self.a_curenta)
        b.setMenu(m)
        b.setPopupMode(W.QToolButton.MenuButtonPopup)
        tb.addActions([self.a_copie, self.a_cop])
        b, m = tb.widgetForAction(self.a_cop), W.QMenu("&Copiere", self)
        for k, t in PanouCopiereAns.MODURI.items():
            m.addAction(t + "...", lambda k=k: self.copiere(k))
        m.addSeparator()
        m.addAction(self.a_copie)
        b.setMenu(m)
        b.setPopupMode(W.QToolButton.MenuButtonPopup)
        self.m_cop = m
        tb.addSeparator()
        tb.addAction(self.a_potr)
        b, m = tb.widgetForAction(self.a_potr), W.QMenu(self)
        for k, t in potriviri.FELURI.items():
            m.addAction(iconita("p_" + k), t, lambda k=k: self.potriveste(k))
        b.setMenu(m)
        b.setPopupMode(W.QToolButton.MenuButtonPopup)
        self.m_potr = m
        tb.addActions([self.a_fix, self.a_muta, self.a_rot])
        tb.addSeparator()
        tb.addAction(self.a_act)
        tb.addSeparator()
        tb.addActions([self.a_undo, self.a_redo])
        tb.addSeparator()
        tb.addActions(ved)
        f = self.menuBar().addMenu("&Fisier")
        f.addAction(A("Ansamblu nou", self.nou, sc="Ctrl+N"))
        f.addAction(A("Deschide...", self.deschide, sc="Ctrl+O"))
        f.addAction(A("Salveaza", self.salveaza, sc="Ctrl+S"))
        f.addAction(A("Salveaza ca...", self.salveaza_ca, sc="Ctrl+Shift+S"))
        f.addSeparator()
        f.addActions([self.a_adauga, self.a_curenta, self.a_act])
        self.a_step = A("Exporta STEP...", self.exporta_step)
        f.addAction(self.a_step)
        f.addSeparator()
        f.addAction(A("Inchide", self.close))
        e = self.menuBar().addMenu("&Editare")
        e.addActions([self.a_undo, self.a_redo])
        e.addSeparator()
        e.addActions([self.a_copie, self.a_fix, self.a_sterge])
        self.menuBar().addMenu(self.m_cop)
        m = self.menuBar().addMenu("&Potriviri")
        m.addAction(self.a_potr)
        m.addSeparator()
        m.addActions(self.m_potr.actions())
        self.menuBar().addMenu("&Vedere").addActions(ved)
        for sc, fn in (("Esc", self._esc), ("Return", self._gata), ("Enter", self._gata)):
            QtGui.QShortcut(QtGui.QKeySequence(sc), self).activated.connect(fn)

    # ================================================== afisare
    def reface(self):
        for i in list(self.v.piese):
            x = self.ans.inst(i)
            if x is None or not x["vizibil"]:
                self.v.scoate_piesa(i)
        for x in self.ans.instante:
            if x["vizibil"]:
                self.v.pune_piesa(x["id"], self.ans.piese[x["piesa"]], x["T"])
        self._arbore()
        self._stare()
        self._evidentiaza()
        if self.cmd and self.cmd.get("cop"):     # s-a ascuns o piesa in timpul copierii
            self._cop_arata()
        self.v.randeaza()

    def _oid(self, it=None):
        it = it or self.arbore.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _arbore(self):
        ales, A = self._oid(), self.ans
        rele, libere = A.rele(), A.libere()
        self.arbore.blockSignals(True)
        self.arbore.clear()
        r = [W.QTreeWidgetItem([t]) for t in (self._nume(), f"Potriviri ({len(A.potriviri)})")]
        for x in r:
            f = x.font(0)
            f.setBold(True)
            x.setFont(0, f)
            x.setFlags(Qt.ItemIsEnabled)
        self.arbore.addTopLevelItem(r[0])
        if A.potriviri:
            self.arbore.addTopLevelItem(r[1])
        nume = {x["id"]: x["nume"] for x in A.instante}
        for x in A.instante:
            n = libere.get(x["id"], 6)
            t = "fixata" if x["fixa"] else "asezata" if not n else self._libere(n)
            if A.in_oglinda(x):
                t += ", in oglinda"
            it = W.QTreeWidgetItem(r[0], [f"{x['nume']}   ({t})"])
            it.setIcon(0, iconita("fixeaza" if x["fixa"] else "piesa"))
            it.setCheckState(0, Qt.Checked if x["vizibil"] else Qt.Unchecked)
            it.setToolTip(0, f"{A.piese[x['piesa']].cale or 'Piesa nesalvata'}\nBifa: se vede / nu se vede. Dublu-clic: deschide piesa in program.")
            self._it(it, x["id"], ales)
        for p in A.potriviri:
            v = potriviri.cu_valoare(p["fel"])
            t = f"   {nr(p['val'])}{'°' if v == 'grade' else ' mm'}" if v and (p["val"] or p["fel"] != "insertie") else ""
            it = W.QTreeWidgetItem(r[1], [f"{p['nume']}{t}   {nume[p['a']['i']]} - {nume[p['b']['i']]}"])
            it.setIcon(0, iconita("p_" + p["fel"]))
            it.setToolTip(0, rele.get(p["id"], potriviri.AJUTOR[p["fel"]] + "\nDublu-clic: modifica."))
            if p["id"] in rele:
                it.setForeground(0, QtGui.QColor("#b3261e"))
            self._it(it, p["id"], ales)
        for x in r:
            x.setExpanded(True)
        self.arbore.blockSignals(False)
        self._rele = rele

    def _it(self, it, k, ales):
        it.setData(0, Qt.UserRole, k)
        if k == ales:
            self.arbore.setCurrentItem(it)

    @staticmethod
    def _libere(n):
        return "1 miscare libera" if n == 1 else f"{n} miscari libere"

    def pune_ales(self, k):
        r = [self.arbore.topLevelItem(j) for j in range(self.arbore.topLevelItemCount())]
        self.arbore.setCurrentItem(next((x.child(n) for x in r for n in range(x.childCount()) if self._oid(x.child(n)) == k), None)
                                   if k is not None else None)

    def _ales(self, *_):
        self._evidentiaza()
        self._stare()
        self.v.render()

    def _evidentiaza(self):
        """Piesa sau potrivirea aleasa in arbore; in timpul comenzii, elementele alese."""
        c, k = self.cmd, self._oid()
        p = self.ans.potr(c["id"] if c and c["id"] is not None else k)
        self.v.alege_piesa(k if self.ans.inst(k) and not c else c.get("i") if c else None)
        capete = [(c["el"], C_SEL)] if c and c.get("cop") else [(c["a"], C_SEL), (c["b"], C_CORP_SEL)] if c else [(p["a"], C_SEL), (p["b"], C_CORP_SEL)] if p else []
        ev = []
        for q, cul in capete:
            try:
                if q and self.ans.inst(q["i"])["vizibil"]:
                    ev.append((dict(self.ans.element(q), fata=(q["i"], None)), cul))
            except EroareSolid:
                pass
        self.v.arata_elemente(ev)

    def _nume(self):
        return os.path.splitext(os.path.basename(self.ans.cale))[0] if self.ans.cale else "Ansamblu nou"

    def _stare(self, text=None):
        A, c, k = self.ans, self.cmd, self._oid()
        x, p = A.inst(k), A.potr(k)
        self.setWindowTitle(f"{'* ' if A.modificat else ''}{self._nume()} - Ansamblu - modelare3d {VERSIUNE}")
        self.a_undo.setEnabled(bool(A._undo) and not c)
        self.a_redo.setEnabled(bool(A._redo) and not c)
        for a in (self.a_copie, self.a_fix):
            a.setEnabled(x is not None and not c)
        self.a_fix.setChecked(bool(x and x["fixa"]))
        self.a_sterge.setEnabled((x or p) is not None and not c)
        doua = sum(q["vizibil"] for q in A.instante) > 1
        self.a_potr.setEnabled(doua)
        self.m_potr.setEnabled(doua)
        for a in self.m_potr.actions():
            a.setEnabled(doua)
        cop = bool(c and c.get("cop"))
        self.a_potr.setChecked(c is not None and not cop)
        self.a_cop.setChecked(cop)
        for a in (self.a_cop, *self.m_cop.actions()):
            if a is not self.a_copie:
                a.setEnabled(any(q["vizibil"] for q in A.instante))
        for a, m in ((self.a_muta, "muta"), (self.a_rot, "roteste")):
            a.setEnabled(bool(A.instante))
            a.setChecked(self.mod == m)
        self.a_act.setEnabled(bool(A.instante))
        self.a_step.setEnabled(bool(A.instante))
        if text is None:
            if cop:
                text = self._cop_text()
            elif c:
                text = {"a": "Potrivire: clic pe piesa care vine - o suprafata, un cerc, o muchie, un varf.",
                        "b": "Potrivire: clic pe alta piesa, unde vine. Esc = se alege din nou."}.get(
                    c["pas"], "Potrivire: urmatorul clic incepe alta. Enter sau OK = gata.")
            elif self.mod:
                text = ("Muta: trageti o piesa cu mouse-ul (langa piese se roteste vederea). Esc = gata." if self.mod == "muta" else
                        "Roteste: trageti de o piesa ca sa se roteasca. Esc = gata.")
            elif not A.instante:
                text = "Adauga piese aduce piese .m3d (sau trageti fisierele aici). Prima ramane fixata, celelalte vin la ea."
            elif p:
                text = self._rele.get(p["id"]) or f"{p['nume']}: {potriviri.AJUTOR[p['fel']].lower()}. Dublu-clic in arbore = modifica."
            elif x:
                text = f"{x['nume']}: " + ("fixata." if x["fixa"] else "se poate muta cat o lasa potrivirile.") + \
                    " Clic dreapta in arbore = mai multe."
            else:
                text = "Potrivire leaga doua piese.   Mouse: stanga = roteste, dreapta = muta, rotita = mareste."
        self.st_text.setText(text)

    # ================================================== piesele
    def adauga(self, cai=None):
        if not cai:
            cai, _ = W.QFileDialog.getOpenFileNames(self, "Adauga piese", self.setari.value("dir_m3d", ""), FILTRU_PIESE)
            if not cai:
                return
            self.setari.setValue("dir_m3d", os.path.dirname(cai[0]))
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        piese, erori = [], []
        try:
            for c in cai:
                try:
                    piese.append(Piesa.citeste(c, [*self.ans.piese.values(), *piese]))
                except (OSError, ValueError, KeyError, EroareSolid) as e:
                    erori.append(f"{os.path.basename(c)}: {e}")
            self._pune(piese)
        finally:
            W.QApplication.restoreOverrideCursor()
        if erori:
            W.QMessageBox.warning(self, "Adauga piese", "Nu s-au putut aduce:\n\n" + "\n".join(erori))

    def _pune(self, piese):
        if not piese:
            return
        self._inchide_cmd()
        prima = not self.ans.instante
        noi = self.ans.adauga(piese)
        self.reface()
        if prima:
            self.v.priveste("izo")
        else:
            self.v.incadreaza()
        self.pune_ales(noi[-1]["id"])

    def adauga_curenta(self):
        """Piesa deschisa in fereastra principala; se salveaza intai, ca ansamblul sa stie de unde se actualizeaza."""
        w = self.principala
        if not w.doc.corpuri(vizibile=True):
            W.QMessageBox.information(self, "Ansamblu", "Piesa deschisa in program nu are niciun corp vizibil.")
            return
        if (w.doc.modificat or not w.doc.cale) and not w.salveaza():
            return
        self.adauga([w.doc.cale])

    def copiaza(self):
        if self.ans.inst(self._oid()):
            x = self.ans.copiaza(self._oid())
            self.reface()
            self.v.incadreaza()
            self.pune_ales(x["id"])

    def fixeaza(self):
        x = self.ans.inst(self._oid())
        if x and not self.cmd:
            self.ans.fixeaza(x["id"], not x["fixa"])
            self.reface()

    def sterge(self):
        k = self._oid()
        x = self.ans.inst(k)
        if self.cmd or not (x or self.ans.potr(k)):
            return
        n = sum(k in (p["a"]["i"], p["b"]["i"]) for p in self.ans.potriviri) if x else 0
        if n and W.QMessageBox.question(self, "Sterge", f"{x['nume']} are {n} {'potrivire' if n == 1 else 'potriviri'}, care se sterg odata cu ea.\n"
                                        "O stergeti?") != W.QMessageBox.Yes:
            return
        self.ans.sterge(k)
        self.reface()

    def actualizeaza(self):
        self._inchide_cmd()
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            noi, erori = self.ans.actualizeaza()
        finally:
            W.QApplication.restoreOverrideCursor()
        self.reface()
        self._stare(f"Piese actualizate: {', '.join(noi)}." if noi else "Nicio piesa nu s-a schimbat pe disc.")
        if erori:
            W.QMessageBox.warning(self, "Actualizeaza", "Nu s-au putut citi:\n\n" + "\n".join(erori))

    def _meniu(self, p):
        it = self.arbore.itemAt(p)
        k = self._oid(it) if it else None
        if k is None or self.cmd:
            return
        self.arbore.setCurrentItem(it)
        m, x = W.QMenu(self), self.ans.inst(k)
        if x:
            m.addAction(iconita("fixeaza"), "Elibereaza" if x["fixa"] else "Fixeaza", self.fixeaza)
            m.addAction(iconita("copie3d"), "Inca una", self.copiaza)
            m.addAction(iconita("copiere"), "Copiaza...", self.copiere)
            m.addAction("Deschide piesa in program", lambda: self.modifica(k))
        else:
            m.addAction("Modifica", lambda: self.modifica(k))
        m.addAction("Redenumeste...", lambda: self.redenumeste(k))
        m.addAction("Sterge", self.sterge)
        m.exec(self.arbore.viewport().mapToGlobal(p))

    def redenumeste(self, k):
        t, da = W.QInputDialog.getText(self, "Redenumeste", "Numele:", text=(self.ans.inst(k) or self.ans.potr(k))["nume"])
        if da and t.strip():
            self.ans.redenumeste(k, t.strip())
            self.reface()

    def modifica(self, k):
        """Dublu-clic in arbore: potrivirea in panou, piesa in fereastra principala."""
        if self.cmd or k is None:
            return
        x = self.ans.inst(k)
        if x is None:
            self.potriveste(k=k)
            return
        c = self.ans._gaseste(self.ans.piese[x["piesa"]])
        if c is None:
            W.QMessageBox.information(self, "Ansamblu", "Fisierul piesei nu mai este la locul lui. Ansamblul are piesa inauntru si merge mai "
                                      "departe, dar ea nu se poate modifica de aici.")
            return
        w = self.principala
        if not w.doc.cale or os.path.normcase(os.path.abspath(w.doc.cale)) != os.path.normcase(os.path.abspath(c)):
            w.deschide(c)
        w.raise_()
        w.activateWindow()
        self._stare("Dupa ce modificati si salvati piesa, apasati aici Actualizeaza (F5).")

    def _bifat(self, it, _c):
        k = self._oid(it)
        if self.ans.inst(k):
            self.ans.vizibil(k, it.checkState(0) == Qt.Checked)
            QtCore.QTimer.singleShot(0, self.reface)          # nu se reface arborele chiar din semnalul lui

    # ================================================== potrivirile
    def potriveste(self, fel=None, k=None):
        """Porneste comanda; fel = felul cerut din meniu, k = potrivirea de modificat."""
        if self.cmd and self.cmd.get("cop"):
            self._renunta()
        if self.cmd and fel is None and k is None:
            self._gata()
            return
        self._inchide_cmd()
        self._mod(None)
        self._cmd_noua(fel)
        if k is not None:
            p = self.ans.potr(k)
            self.cmd.update(id=k, a=p["a"], b=p["b"], fel=p["fel"], pas=None, p=p)
        self._arata_panou(self.p)
        self._arata()

    def _arata_panou(self, p):
        self.panou.setCurrentWidget(p)
        self.panou.show()
        h = sum(self.sp.sizes())
        q = min(p.sizeHint().height() + 10, h - 140)
        self.sp.setSizes([h - q, q])

    def _cop_buton(self):
        c = self.cmd and self.cmd.get("cop")
        self.copiere(self.p_cop.mod.currentData() if c else "liniar")

    def _cmd_noua(self, fel=None):
        # pus = s-a scris deja un pas in istoric: urmatoarele schimbari raman in acelasi pas, iar Renunta il anuleaza
        self.cmd = {"pas": "a", "a": None, "b": None, "fel": fel, "id": None, "p": None, "pus": False, "rau": "", "clic": {},
                    "T0": self.ans.locuri()}                 # orice schimbare porneste de unde erau piesele la inceput

    def _inchide_cmd(self):
        self._t.stop()
        self._t_cop.stop()
        self.cmd = None
        for i in [i for i in self.v.piese if i < 0]:          # copiile de proba
            self.v.scoate_piesa(i)
        self.v.alege_axe()
        self.panou.hide()
        self.v.sub_element()
        self._evidentiaza()

    def _text_el(self, q):
        try:
            return f"{self.ans.element(q)['text']}  ({self.ans.inst(q['i'])['nume']})" if q else ""
        except EroareSolid:
            return "nu mai exista: alegeti din nou"

    def _arata(self):
        c = self.cmd
        p = self.ans.potr(c["id"]) if c["id"] is not None else c["p"]
        feluri, sens = list(potriviri.FELURI), False
        if c["a"] and c["b"]:
            try:
                a, b = self.ans.element(c["a"]), self.ans.element(c["b"])
                feluri, sens = self.ans.feluri(a, b), p and potriviri.cu_sens(p, a, b)
            except EroareSolid as e:
                c["rau"] = c["rau"] or str(e)
        self.p.titlu.setText("Potrivire noua" if c["id"] is None else self.ans.potr(c["id"])["nume"])
        self.p.arata(self._text_el(c["a"]), self._text_el(c["b"]), c["pas"], p["fel"] if p else c["fel"], feluri, p, sens)
        self.p.b_ok.setEnabled(c["id"] is not None and not c["rau"])
        if c["rau"]:
            self.p.spune(c["rau"], True)
        elif c["id"] is not None:
            n = self.ans.libere()
            t = ["fixata" if self.ans.inst(i)["fixa"] else "asezata complet" if not n.get(i) else self._libere(n[i])
                 for i in (c["a"]["i"], c["b"]["i"])]
            fete = p["fel"] == "coincident" and all(p[k]["ref"]["tip"] == "fata" for k in "ab")
            cum = "" if not fete else "Suprafetele sunt la nivel. Intoarce = se lipesc.\n" if p["sens"] > 0 else \
                "Suprafetele sunt lipite. Intoarce = la nivel.\n"
            self.p.spune(f"{cum}{self.ans.inst(c['a']['i'])['nume']}: {t[0]}.\n{self.ans.inst(c['b']['i'])['nume']}: {t[1]}.")
        else:
            self.p.spune("Felul se alege singur dupa ce atingeti; se poate schimba si dupa aceea." if not c["fel"] or not c["a"] else
                         potriviri.AJUTOR[c["fel"]] + ".")
        self._evidentiaza()
        self._stare()
        self.v.randeaza()

    def _tipuri(self):
        """Felurile de elemente care se pot alege acum."""
        c, t = self.cmd, set(TOATE)
        if c["pas"] == "b":
            ta = self.ans.element(c["a"])["tip"]
            t = {x for x in t if not c["fel"] or c["fel"] in potriviri.se_poate(ta, x)}
        elif c["fel"] and c["pas"] == "a":
            t = {x for x in t if any(c["fel"] in potriviri.se_poate(x, y) for y in TOATE)}
        return t

    def _element(self, x, y):
        c = self.cmd
        return self.v.element_piesa(x, y, self._tipuri(), {c["a"]["i"]} if c["pas"] == "b" else ())

    def _peste(self, x, y):
        if self.cmd and self.cmd.get("cop"):
            self._cop_peste(x, y)
        elif self.cmd:
            e = self._element(x, y) if x >= 0 else None
            self.v.sub_element(e and e[1])

    def _clic(self, x, y):
        if self.cmd is None:
            f = self.v.fata_la(x, y)
            self.pune_ales(f[0][0] if f else None)
            return
        if self.cmd.get("cop"):
            self._cop_clic(x, y)
            return
        if self.cmd["pas"] is None:              # cea de dinainte este gata: incepe alta
            self._valoare_acum()
            if self.cmd["rau"]:
                return
            self._cmd_noua()
        c, e = self.cmd, self._element(x, y)
        self.v.sub_element()
        if e is None:
            self._arata()
            return
        q, T = {"i": e[0], "ref": e[1]["ref"]}, self.ans.inst(e[0])["T"]
        c["clic"]["b" if c["pas"] == "b" else "a"] = np.linalg.solve(T[:3, :3], e[1].get("clic", e[1]["p"]) - T[:3, 3])
        if c["pas"] == "a":
            c.update(a=q, pas="b" if not c["b"] else None)
        else:
            c.update(b=q, pas=None)
        if c["a"] and c["b"]:
            self._incearca()
        self._arata()

    def _incearca(self, **d):
        """Pune potrivirea cu elementele alese sau o schimba pe cea pusa; daca nu se poate, ramane de ales alt fel."""
        c, A = self.cmd, self.ans
        c["rau"], clic = "", tuple(c["clic"].get(k) for k in "ab")
        clic = clic if all(q is not None for q in clic) else None
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            with A.de_la(c["T0"]):
                if c["id"] is None:
                    propus = "p" not in d
                    c["p"] = dict(d.pop("p", None) or A.propune(c["a"], c["b"], c["fel"]), **d)
                    c["id"] = self._sau_intors(c["p"], propus, lambda p: A.potriveste(p, clic))["id"]
                else:
                    p = A.potr(c["id"])
                    propus = d.get("fel", p["fel"]) != p["fel"] or c["a"] != p["a"] or c["b"] != p["b"]
                    if propus:
                        d = {**A.propune(c["a"], c["b"], d.get("fel", p["fel"])), **d}
                    self._sau_intors(d, propus, lambda p: A.modifica(c["id"], clic, **p))
                    if c["pus"]:
                        A._undo.pop()            # crearea si schimbarile ei sunt un singur pas de anulat
            c["pus"] = True
            self.v.aseaza({x["id"]: x["T"] for x in A.instante})
        except EroareSolid as e:
            c["rau"] = str(e)
        finally:
            W.QApplication.restoreOverrideCursor()
        self._arbore()

    def _sau_intors(self, p, propus, f):
        """f(p); daca sensul a fost propus de program si nu se poate asa, se incearca si celalalt sens."""
        try:
            return f(p)
        except EroareSolid:
            c = self.cmd
            if not propus or p["fel"] not in ("coincident", "paralel", "concentric", "insertie") or \
                    not potriviri.cu_sens(p, self.ans.element(c["a"]), self.ans.element(c["b"])):
                raise
            try:
                return f(dict(p, sens=-p["sens"]))
            except EroareSolid:
                pass
            raise

    def _cere(self, k):
        c = self.cmd
        c["pas"] = k if k == "a" or c["a"] else "a"
        if c["id"] is None:
            c[k], c["p"], c["rau"] = None, None, ""
        self._arata()

    def _fel(self, k):
        c = self.cmd
        if c["a"] and c["b"]:
            c["fel"] = k
            self._incearca(**({"fel": k} if c["id"] is not None else {}))
        else:
            c["fel"] = None if c["fel"] == k else k
        self._arata()

    def _intoarce(self):
        c = self.cmd
        p = self.ans.potr(c["id"]) if c["id"] is not None else c["p"]
        self._incearca(**({} if c["id"] is not None else {"p": p}), sens=-p["sens"])
        self._arata()

    def _valoare(self):
        """S-a scris alta distanta sau alt unghi."""
        c = self.cmd
        if not c:
            return
        v, p = self.p.val.valoare(), self.ans.potr(c["id"]) if c["id"] is not None else c["p"]
        if not p or not potriviri.cu_valoare(p["fel"]):
            return
        if v is None:
            c["rau"] = "Valoarea marcata cu rosu nu este buna."
        elif v != p["val"] or c["rau"]:
            self._incearca(**({} if c["id"] is not None else {"p": p}), val=v)
        self._arata()

    def _valoare_acum(self):
        if self._t.isActive():
            self._t.stop()
            self._valoare()

    def _gata(self):
        if self.cmd is None:
            return
        if self.cmd.get("cop"):
            self._cop_gata()
            return
        self._valoare_acum()
        if self.cmd["rau"]:
            return
        k = self.cmd["id"]
        self._inchide_cmd()
        self.reface()
        self.pune_ales(k)

    def _renunta(self):
        """Piesele se intorc unde erau inaintea potrivirii in lucru."""
        c = self.cmd
        if c and c.get("pus"):
            self.ans.anuleaza()
            self.ans._redo.clear()
        self._inchide_cmd()
        self.reface()

    def _esc(self):
        if self.cmd and self.cmd["pas"] == "b" and self.cmd["id"] is None:
            self._cere("a")
        elif self.cmd:
            self._renunta()
        elif self.mod:
            self._mod(None)
        else:
            self.pune_ales(None)

    # ================================================== mutarea cu mouse-ul
    def _mod(self, m):
        if m and self.cmd:
            (self._renunta if self.cmd.get("cop") else self._gata)()
        self.mod = None if m == self.mod else m
        self.v.prinde = self._prinde if self.mod else None
        self._stare()

    def _prinde(self, x, y):
        f = self.v.fata_la(x, y)
        if not f:
            return False
        i = f[0][0]
        self.pune_ales(i)
        S = self.ans.trage_incepe(i)
        if S is None:
            self._stare(f"{self.ans.inst(i)['nume']} este fixata. Butonul Fixeaza o elibereaza.")
            return False
        T = S.T[i]
        self.S = {"S": S, "i": i, "q": np.linalg.inv(T)[:3, :3] @ (f[2] - T[:3, 3]), "p0": f[2], "xy": (x, y), "misc": False}
        self.v.arata_elemente()
        return True

    def _tras(self, x, y):
        d = self.S
        if d is None:
            return
        S, i = d["S"], d["i"]
        q = S.T[i][:3, :3] @ d["q"] + S.T[i][:3, 3]
        cam = self.v.renderer.GetActiveCamera()
        n, up = np.array(cam.GetDirectionOfProjection()), np.array(cam.GetViewUp())
        dr = np.cross(n, up)
        dr /= np.linalg.norm(dr)
        up = np.cross(dr, n)
        if self.mod == "muta":
            r, v = self.v.raza(x, y)
            spre = r + v * float((d["p0"] - r) @ v)          # in planul ecranului, prin punctul prins
            for f in (1.0, 0.5, 0.2):
                if S.trage(i, q, q + (spre - q) * f):
                    break
        else:
            k = 0.008 / self.v.devicePixelRatioF()
            S.trage(i, q, rot=(up * (x - d["xy"][0]) - dr * (y - d["xy"][1])) * k)
        d["xy"], d["misc"] = (x, y), True
        self.v.aseaza(S.T)
        self.v.render()

    def _lasat(self):
        d, self.S = self.S, None
        if d and d["misc"]:
            self.ans.trage_gata(d["S"])
        self.reface()

    # ================================================== istoric si fisiere
    def _istoric(self, f):
        if self.cmd is None and f():
            self.reface()

    def _pot_inchide(self):
        if not self.ans.modificat:
            return True
        B = W.QMessageBox
        r = B.question(self, "Ansamblu", f"Salvati modificarile ansamblului \"{self._nume()}\"?", B.Save | B.Discard | B.Cancel)
        return r == B.Discard or (r == B.Save and self.salveaza())

    def _pune_ans(self, a):
        self._inchide_cmd()
        self._mod(None)
        for i in list(self.v.piese):
            self.v.scoate_piesa(i)
        self.arbore.setCurrentItem(None)
        self.ans = a
        self.reface()
        self.v.priveste("izo")

    def nou(self):
        if self._pot_inchide():
            self._pune_ans(Asamblare())

    def deschide(self, cale=None):
        if not self._pot_inchide():
            return
        if not cale:
            cale, _ = W.QFileDialog.getOpenFileName(self, "Deschide ansamblul", self.setari.value("dir_m3d", ""), FILTRU)
            if not cale:
                return
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            a = Asamblare.deschide(cale)
            rau = None
        except (OSError, ValueError, KeyError, EroareSolid) as e:
            rau = str(e)
        finally:
            W.QApplication.restoreOverrideCursor()
        if rau:
            W.QMessageBox.critical(self, "Deschide", f"Ansamblul nu poate fi deschis:\n{cale}\n\n{rau}")
            return
        self.setari.setValue("dir_m3d", os.path.dirname(cale))
        self._pune_ans(a)
        n = [a.piese[k].nume for k in a.schimbate()]
        if n:
            self._stare(f"Modificate intre timp: {', '.join(n)}. Apasati Actualizeaza (F5) ca sa le aduceti asa cum sunt acum.")

    def salveaza(self):
        return self._scrie(self.ans.cale) if self.ans.cale else self.salveaza_ca()

    def salveaza_ca(self):
        c = self.ans.cale or os.path.join(self.setari.value("dir_m3d", ""), "ansamblu.m3a")
        c, _ = W.QFileDialog.getSaveFileName(self, "Salveaza ansamblul", c, FILTRU)
        return bool(c) and self._scrie(c)

    def _scrie(self, cale):
        try:
            self.ans.salveaza(cale)
        except OSError as e:
            W.QMessageBox.critical(self, "Salveaza", f"Ansamblul nu a putut fi salvat:\n{cale}\n\n{e}")
            return False
        self.setari.setValue("dir_m3d", os.path.dirname(cale))
        self._arbore()
        self._stare()
        return True

    def exporta_step(self):
        c, _ = W.QFileDialog.getSaveFileName(self, "Exporta STEP (piesele vizibile)",
                                             os.path.join(self.setari.value("dir_m3d", ""), self._nume() + ".step"), "STEP (*.step *.stp)")
        if c:
            try:
                solid.scrie_step(self.ans.forme(), c)
                self._stare("Exportat: " + c)
            except EroareSolid as e:
                W.QMessageBox.critical(self, "Exporta STEP", str(e))

    def dragEnterEvent(self, e):
        if any(u.toLocalFile().lower().endswith((".m3d", ".m3a")) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.primeste([u.toLocalFile() for u in e.mimeData().urls()])

    def primeste(self, cai):
        a = [c for c in cai if c.lower().endswith(".m3a")]
        if a:
            self.deschide(a[0])
        p = [c for c in cai if c.lower().endswith(".m3d")]
        if p:
            self.adauga(p)

    def closeEvent(self, e):
        if self._pot_inchide():
            self._inchide_cmd()
            self.ans.modificat = False
            self.v.close()
            self.principala.f_ans = None
            e.accept()
        else:
            e.ignore()
