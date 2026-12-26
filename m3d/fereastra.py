"""Fereastra principala: butoanele sus, arborele cu operatii in stanga, vederea 3D."""
import os

from PySide6 import QtCore, QtGui, QtWidgets

from . import DATA_VERSIUNE, VERSIUNE, solid
from .document import Document
from .iconite import iconita
from .panouri import PanouExtrude, PanouImport
from .profile import nr
from .solid import EroareSolid
from .vedere import Vedere

Qt, W = QtCore.Qt, QtWidgets
FILTRU = "Piesa modelare3d (*.m3d)"
STIL = """
QToolBar { background:#f7f9fb; border:0; border-bottom:1px solid #c9d2db; spacing:2px; padding:3px; }
QToolBar QToolButton { padding:3px 8px; border:1px solid transparent; border-radius:5px; color:#1f2a35; }
QToolBar QToolButton:hover { background:#e3edf7; border-color:#b5cbe0; }
QToolBar QToolButton:checked { background:#cfe2f5; border-color:#2c6fb0; }
QToolBar QToolButton:disabled { color:#9aa5b0; }
QToolBar::separator { background:#c9d2db; width:1px; margin:6px 5px; }
QTreeWidget { border:0; border-bottom:1px solid #c9d2db; background:white; color:#1f2a35; }
QTreeWidget::item { padding:4px 2px; }
QTreeWidget::item:selected { background:#cfe2f5; color:#10202f; }
QLabel#titlu { font-weight:600; font-size:11pt; color:#1d4f80; }
QLabel#cap { font-weight:600; padding:7px 10px; background:#e9eef3; color:#33414e; }
QPushButton { padding:5px 14px; }
QPushButton#ok { background:#2c6fb0; color:white; border:0; border-radius:4px; font-weight:600; }
QPushButton#ok:hover { background:#24609a; }
QPushButton#ok:disabled { background:#b8c4d0; }
"""


class Fereastra(W.QMainWindow):
    def __init__(self, setari=None):
        super().__init__()
        self.setari = setari or QtCore.QSettings("modelare3d", "modelare3d")
        self.doc = Document()
        self.sel = None                         # (sid, profil) ales in vedere
        self.cmd = None                         # comanda Extrude in lucru: {"oid": None sau id}
        self.setWindowIcon(iconita("extrude"))
        self.setStyleSheet(STIL)
        self.setAcceptDrops(True)
        self.resize(1360, 820)
        self._panouri()
        self._comenzi()
        self._t_prev = QtCore.QTimer(self, singleShot=True, interval=120)
        self._t_prev.timeout.connect(self._previzualizare)
        self.reface_tot()
        self._indica()

    # ================================================== constructia ferestrei
    def _panouri(self):
        self.v = Vedere(self)
        self.v.clic.connect(self._clic)
        self.v.peste.connect(self._peste)
        self.arbore = W.QTreeWidget()
        self.arbore.setHeaderHidden(True)
        self.arbore.setIconSize(QtCore.QSize(20, 20))
        self.arbore.setIndentation(16)
        self.arbore.setContextMenuPolicy(Qt.CustomContextMenu)
        self.arbore.setEditTriggers(W.QAbstractItemView.NoEditTriggers)
        self.arbore.setExpandsOnDoubleClick(False)
        self.arbore.customContextMenuRequested.connect(self._meniu_arbore)
        self.arbore.currentItemChanged.connect(self._ales_in_arbore)
        self.arbore.itemChanged.connect(self._schimbat_in_arbore)
        self.arbore.itemDoubleClicked.connect(lambda it, _c: self.modifica(self._oid(it)))
        self.p_ext, self.p_imp, gol = PanouExtrude(), PanouImport(), W.QWidget()
        self.p_ext.dist.pune(float(self.setari.value("dist", 20.0)))
        self.p_ext.gata.connect(self._extrude_gata)
        self.p_ext.renunta.connect(self.opreste)
        self.p_ext.schimbat.connect(lambda: self._t_prev.start())
        self.p_imp.gata.connect(self._import_aplica)
        self.p_imp.renunta.connect(lambda: self.arbore.setCurrentItem(None))
        self.panou = W.QStackedWidget()
        for p in (gol, self.p_ext, self.p_imp):
            self.panou.addWidget(p)
        cap = W.QLabel("Operatii")
        cap.setObjectName("cap")
        st = W.QSplitter(Qt.Vertical)
        st.addWidget(self.arbore)
        st.addWidget(self.panou)
        st.setSizes([430, 330])
        st.setCollapsible(0, False)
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
        sp.setSizes([300, 1060])
        sp.setCollapsible(0, False)
        sp.setCollapsible(1, False)
        self.setCentralWidget(sp)
        self.st_coord = W.QLabel()
        self.st_text = W.QLabel()
        self.statusBar().addWidget(self.st_text, 1)
        self.statusBar().addPermanentWidget(self.st_coord)

    def _act(self, text, f, ic=None, sc=None, ajutor=None):
        a = QtGui.QAction(text, self)
        if ic:
            a.setIcon(iconita(ic))
        if sc:
            a.setShortcut(sc)
        t = (ajutor or text) + (f"  ({QtGui.QKeySequence(sc).toString()})" if sc else "")
        a.setToolTip(t)
        a.triggered.connect(lambda *_: f())
        self.addAction(a)
        return a

    def _comenzi(self):
        A = self._act
        self.a_import = A("Import DXF", self.importa, "import", "Ctrl+I",
                          "Importa unul sau mai multe desene DXF in planul XY")
        self.a_ext = A("Extrude", self.extrude, "extrude", "E", "Extrudeaza profilul ales, si numai pe el")
        self.a_ext.setCheckable(True)
        self.a_undo = A("Anuleaza", lambda: self._istoric(self.doc.anuleaza), "undo", "Ctrl+Z")
        self.a_redo = A("Refa", lambda: self._istoric(self.doc.reface), "redo", "Ctrl+Y")
        ved = [A(t, lambda c=c: self.v.priveste(c), c, sc, "Vedere: " + t) for t, c, sc in
               (("Sus", "sus", "Ctrl+1"), ("Fata", "fata", "Ctrl+2"), ("Dreapta", "dreapta", "Ctrl+3"),
                ("Izometric", "izo", "Ctrl+4"))]
        inc = A("Incadreaza", self.v.incadreaza, "incadreaza", "F", "Toata piesa in fereastra")
        tb = W.QToolBar("Comenzi")
        tb.setMovable(False)
        tb.setContextMenuPolicy(Qt.PreventContextMenu)
        tb.setIconSize(QtCore.QSize(34, 34))
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.addToolBar(tb)
        self.toolbar = tb
        tb.addAction(self.a_import)
        b = tb.widgetForAction(self.a_import)
        m = W.QMenu(b)
        for pl in ("XY", "XZ", "YZ"):
            m.addAction(f"In planul {pl}" + (" (obisnuit)" if pl == "XY" else ""), lambda p=pl: self.importa(plan=p))
        b.setMenu(m)
        b.setPopupMode(W.QToolButton.MenuButtonPopup)
        tb.addAction(self.a_ext)
        tb.addSeparator()
        tb.addActions([self.a_undo, self.a_redo])
        tb.addSeparator()
        tb.addActions(ved + [inc])
        f = self.menuBar().addMenu("&Fisier")
        f.addAction(A("Piesa noua", self.nou, sc="Ctrl+N"))
        f.addAction(A("Deschide...", self.deschide, sc="Ctrl+O"))
        f.addAction(A("Salveaza", self.salveaza, sc="Ctrl+S"))
        f.addAction(A("Salveaza ca...", self.salveaza_ca, sc="Ctrl+Shift+S"))
        f.addSeparator()
        f.addAction(self.a_import)
        self.a_step = A("Exporta STEP...", self.exporta_step)
        f.addAction(self.a_step)
        f.addSeparator()
        f.addAction(A("Iesire", self.close))
        e = self.menuBar().addMenu("&Editare")
        e.addActions([self.a_undo, self.a_redo])
        e.addSeparator()
        self.a_modif = A("Modifica operatia", lambda: self.modifica(self._oid()), sc="F2")
        self.a_sterge = A("Sterge operatia", lambda: self.sterge(self._oid()), sc="Del")
        e.addActions([self.a_modif, self.a_sterge])
        v = self.menuBar().addMenu("&Vedere")
        v.addActions(ved + [inc])
        a = self.menuBar().addMenu("&Ajutor")
        a.addAction(A("Despre modelare3d", self._despre))
        for sc, fn in (("Esc", self._esc), ("Return", self._enter), ("Enter", self._enter)):
            s = QtGui.QShortcut(QtGui.QKeySequence(sc), self)
            s.activated.connect(fn)

    # ================================================== afisare
    def reface_tot(self):
        """Arborele si vederea dupa documentul curent."""
        for d in (self.v.schite, self.v.corpuri):
            for k in list(d):
                o = self.doc.op(k)
                if o is None or not o["vizibil"]:
                    (self.v.scoate_schita if d is self.v.schite else self.v.scoate_corp)(k)
        rele = {}
        for o in self.doc.ops:
            if o["tip"] == "import":
                if o["vizibil"]:
                    k = (o["plan"], o["cota"], o["dx"], o["dy"])
                    s = self.v.schite.get(o["id"])
                    if not s or s.get("k") != k or s["schita"] is not o["schita"]:
                        self.v.pune_schita(o["id"], o["schita"], self.doc.plan(o))
                        self.v.schite[o["id"]]["k"] = k
            else:
                try:
                    forma = self.doc.calculeaza(o)
                except EroareSolid as e:
                    rele[o["id"]] = str(e)
                    self.v.scoate_corp(o["id"])
                    continue
                c = self.v.corpuri.get(o["id"])
                if o["vizibil"] and (not c or c["forma"] is not forma):
                    self.v.pune_corp(o["id"], forma)
        self._arbore(rele)
        self._stare()
        self.v.randeaza()

    def _arbore(self, rele):
        ales = self._oid()
        self.arbore.blockSignals(True)
        self.arbore.clear()
        rad = W.QTreeWidgetItem([self._nume_piesa()])
        f = rad.font(0)
        f.setBold(True)
        rad.setFont(0, f)
        rad.setFlags(Qt.ItemIsEnabled)
        self.arbore.addTopLevelItem(rad)
        for o in self.doc.ops:
            if o["tip"] == "import":
                t = f"{o['nume']}   [{o['plan']}]"
                sf = "Desen 2D importat in planul " + o["plan"]
            else:
                t = f"{o['nume']}   {nr(o['dist'])} mm"
                sf = "Din " + self.doc.op(o["schita_id"])["nume"]
            it = W.QTreeWidgetItem(rad, [t])
            it.setIcon(0, iconita(o["tip"]))
            it.setData(0, Qt.UserRole, o["id"])
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            it.setCheckState(0, Qt.Checked if o["vizibil"] else Qt.Unchecked)
            if o["id"] in rele:
                it.setForeground(0, QtGui.QColor("#b3261e"))
                sf = rele[o["id"]]
            it.setToolTip(0, sf + "\nBifa: se vede / nu se vede. Dublu-clic: modifica.")
            if o["id"] == ales:
                self.arbore.setCurrentItem(it)
        rad.setExpanded(True)
        self.arbore.blockSignals(False)

    def _nume_piesa(self):
        return os.path.splitext(os.path.basename(self.doc.cale))[0] if self.doc.cale else "Piesa noua"

    def _stare(self):
        d = self.doc
        self.setWindowTitle(f"{'* ' if d.modificat else ''}{self._nume_piesa()} - modelare3d {VERSIUNE}")
        self.a_undo.setEnabled(d.poate_anula and not self.cmd)
        self.a_redo.setEnabled(d.poate_reface and not self.cmd)
        self.a_ext.setEnabled(any(o["tip"] == "import" for o in d.ops))
        self.a_ext.setChecked(self.cmd is not None)
        self.a_step.setEnabled(any(o["tip"] == "extrude" for o in d.ops))
        are = self._oid() is not None and not self.cmd
        self.a_modif.setEnabled(are)
        self.a_sterge.setEnabled(are)

    def _indica(self, text=None):
        if text is None:
            if self.cmd:
                text = ("Extrude: alegeti un profil (clic pe linia lui sau in interior)." if not self.sel else
                        "Extrude: scrieti distanta, apoi Enter sau OK. Esc = renunta.")
            elif not self.doc.ops:
                text = "Importati unul sau mai multe desene DXF (butonul Import DXF sau trageti fisierele aici)."
            elif self.sel:
                text = f"{self.sel[1].descriere()}, aria {nr(self.sel[1].arie, 2)} mm². Apasati Extrude."
            else:
                text = "Alegeti un profil, apoi Extrude.   Mouse: stanga = roteste, dreapta = muta, rotita = mareste."
        self.st_text.setText(text)

    # ================================================== arborele
    def _oid(self, it=None):
        it = it or self.arbore.currentItem()
        return it.data(0, Qt.UserRole) if it else None

    def _pune_ales(self, oid):
        r = self.arbore.topLevelItem(0)
        it = next((r.child(i) for i in range(r.childCount()) if r.child(i).data(0, Qt.UserRole) == oid), None) \
            if oid is not None else None
        self.arbore.setCurrentItem(it)

    def _ales_in_arbore(self, *_):
        if self.cmd:
            return
        o = self.doc.op(self._oid())
        self.v.alege_corp(o["id"] if o else None)
        if o and self.sel:
            self._alege(None)
        if o and o["tip"] == "import":
            self.p_imp.arata(o)
            self.panou.setCurrentWidget(self.p_imp)
        else:
            self.panou.setCurrentIndex(0)
        if o and o["tip"] == "extrude":
            v = self.doc.volum(o)
            self._indica(f"{o['nume']}: {self.doc.profil(o)[1].descriere()}, {nr(o['dist'])} mm, volum "
                         f"{nr(v / 1000, 3)} cm³. Dublu-clic in arbore = modifica.")
        else:
            self._indica()
        self._stare()
        self.v.render()

    def _schimbat_in_arbore(self, it, _c):
        o = self.doc.op(self._oid(it))
        if o:
            self.doc.vizibil(o["id"], it.checkState(0) == Qt.Checked)
            if self.sel and not self.doc.op(self.sel[0])["vizibil"]:
                self._alege(None)
            QtCore.QTimer.singleShot(0, self.reface_tot)     # nu se reface arborele chiar din semnalul lui

    def _meniu_arbore(self, p):
        it = self.arbore.itemAt(p)
        oid = self._oid(it) if it else None
        if oid is None or self.cmd:
            return
        self.arbore.setCurrentItem(it)
        m = W.QMenu(self)
        m.addAction("Modifica", lambda: self.modifica(oid))
        m.addAction("Redenumeste...", lambda: self.redenumeste(oid))
        m.addAction("Sterge", lambda: self.sterge(oid))
        m.exec(self.arbore.viewport().mapToGlobal(p))

    def redenumeste(self, oid):
        o = self.doc.op(oid)
        t, ok = W.QInputDialog.getText(self, "Redenumeste", "Numele operatiei:", text=o["nume"])
        if ok and t.strip():
            self.doc.modifica(oid, nume=t.strip())
            self.reface_tot()

    def modifica(self, oid):
        o = self.doc.op(oid)
        if not o or self.cmd:
            return
        if o["tip"] == "import":
            self._pune_ales(oid)
            self.p_imp.cota.setFocus()
            return
        s = self.doc.op(o["schita_id"])
        if not s["vizibil"]:
            self.doc.vizibil(s["id"], True)
            self.reface_tot()
        self._incepe(oid)
        self.p_ext.pune_plan(s["plan"])
        self.p_ext.sens.setCurrentIndex(self.p_ext.sens.findData(o["sens"]))
        self.p_ext.dist.pune(o["dist"])
        self._alege((s["id"], s["schita"].profil(o["profil"])))

    def sterge(self, oid):
        o = self.doc.op(oid)
        if not o or self.cmd:
            return
        dep = self.doc.dependente(oid)
        if dep and W.QMessageBox.question(
                self, "Sterge", f"{o['nume']} este folosit de: {', '.join(d['nume'] for d in dep)}.\n"
                "Le stergeti pe toate?") != W.QMessageBox.Yes:
            return
        self.doc.sterge(oid)
        self._dupa_istoric()

    # ================================================== vederea
    def _alege(self, sel):
        """Profilul ales: (sid, profil) sau None."""
        self.sel = sel if sel and sel[1] else None
        self.v.evidentiaza(*(self.sel or (None, None)))
        if self.sel and self.cmd is None:
            self.arbore.blockSignals(True)
            self.arbore.setCurrentItem(None)
            self.arbore.blockSignals(False)
            self.v.alege_corp(None)
            self.panou.setCurrentIndex(0)
        if self.cmd is not None:
            if self.sel:
                pl = self.doc.op(self.sel[0])
                self.p_ext.pune_plan(pl["plan"])
                if self.v.drept_pe(self.doc.plan(pl)):       # privit drept, inaltimea nu s-ar vedea
                    self.v.priveste("izo", incadreaza=False)
                self.p_ext.dist.setFocus()
                self.p_ext.dist.selectAll()
            self._previzualizare()
        self._indica()
        self._stare()
        self.v.render()

    def _clic(self, x, y):
        r = self.v.profil_la(x, y)
        if self.cmd is None and (r is None or r[2] == "interior"):
            corp = self.v.corp_la(x, y)
            folosit = r and any(o["schita_id"] == r[0] and tuple(o["profil"]) == r[1].cheie
                                for o in self.doc.ops if o["tip"] == "extrude")
            if corp is not None and (r is None or folosit):
                self._alege(None)
                self._pune_ales(corp)
                return
        if r and r[1] is None:
            self._indica("Linia aceasta nu face parte dintr-un profil inchis: contur intrerupt sau capat liber.")
            return
        if r is None and self.cmd is not None:
            return                               # clic in gol in timpul comenzii: profilul ales ramane
        if r is None:
            self.arbore.setCurrentItem(None)
        self._alege(r and r[:2])

    def _peste(self, x, y):
        if x < 0:
            self.v.sub_cursor()
            self.st_coord.setText("")
            return
        r = self.v.profil_la(x, y)
        self.v.sub_cursor(*(r[:2] if r and r[1] else (None, None)))
        q = self.v.pe_plan(x, y, solid.Plan("XY"))
        self.st_coord.setText(f"X {q[0]:.2f}   Y {q[1]:.2f}   " if q else "")

    # ================================================== Extrude
    def extrude(self):
        if self.cmd is not None:
            self.opreste()
            return
        sel = self.sel
        self._incepe(None)
        self._alege(sel)

    def _incepe(self, oid):
        self.cmd = {"oid": oid}
        if oid is None:
            self.p_ext.dist.pune(float(self.setari.value("dist", 20.0)))
        self.p_ext.titlu.setText("Extrude" if oid is None else "Modifica " + self.doc.op(oid)["nume"])
        self.panou.setCurrentWidget(self.p_ext)
        c = self.v.corpuri.get(oid)
        if c:                                    # corpul vechi se ascunde cat timp se modifica
            for a in c["actori"]:
                a.VisibilityOff()

    def _previzualizare(self):
        if self.cmd is None:
            return
        self._t_prev.stop()
        p, forma, rau = self.p_ext, None, ""
        if not self.sel:
            p.profil.setText("<i>alegeti-l in desen</i>")
        else:
            sid, pr = self.sel
            p.profil.setText(f"{pr.descriere()}<br><span style='color:#5b6670'>{self.doc.op(sid)['nume']}</span>")
            d = p.dist.valoare()
            if d is None:
                rau = "Distanta trebuie sa fie un numar mai mare decat 0."
            else:
                try:
                    forma = self.doc.calculeaza(self._date())
                except EroareSolid as e:
                    rau = str(e)
        self.v.previzualizeaza(forma)
        p.b_ok.setEnabled(forma is not None)
        p.spune(rau or (f"Volum: {nr(self.doc.volum(self._date()) / 1000, 3)} cm³" if forma else ""), bool(rau))
        self.v.randeaza()

    def _date(self):
        return dict(schita_id=self.sel[0], profil=list(self.sel[1].cheie), dist=self.p_ext.dist.valoare(),
                    sens=self.p_ext.sens.currentData())

    def _extrude_gata(self):
        if self.cmd is None:
            return
        self._previzualizare()
        if not self.p_ext.b_ok.isEnabled():
            return
        d, oid = self._date(), self.cmd["oid"]
        if oid is None:
            self.doc.extrude(d["schita_id"], d["profil"], d["dist"], d["sens"])
            self.setari.setValue("dist", d["dist"])
        else:
            self.doc.modifica(oid, **d)
        self.opreste()

    def opreste(self):
        """Inchide comanda in lucru."""
        c = self.v.corpuri.get(self.cmd and self.cmd["oid"])
        if c:
            for a in c["actori"]:
                a.VisibilityOn()
        self.cmd = None
        self._t_prev.stop()
        self.v.previzualizeaza()
        self.v.sub_cursor()
        self.panou.setCurrentIndex(0)
        self.reface_tot()
        self._alege(None)
        self._ales_in_arbore()

    def _esc(self):
        if self.cmd is not None:
            self.opreste()
        else:
            self.arbore.setCurrentItem(None)
            self._alege(None)

    def _enter(self):
        if self.cmd is not None:
            self._extrude_gata()
        elif self.p_imp.isAncestorOf(W.QApplication.focusWidget() or self):
            self._import_aplica()

    # ================================================== import
    def importa(self, cai=None, plan="XY"):
        if self.cmd is not None:
            self.opreste()
        if not cai:
            cai, _ = W.QFileDialog.getOpenFileNames(self, f"Import DXF in planul {plan}",
                                                    self.setari.value("dir_dxf", ""), "Desene DXF (*.dxf)")
            if not cai:
                return
            self.setari.setValue("dir_dxf", os.path.dirname(cai[0]))
        W.QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            noi, erori = self.doc.importa(cai, plan)
        finally:
            W.QApplication.restoreOverrideCursor()
        if noi:
            self._alege(None)
            self.reface_tot()
            if any(o["tip"] == "extrude" for o in self.doc.ops):
                self.v.incadreaza()
            else:
                self.v.priveste({"XY": "sus", "XZ": "fata", "YZ": "dreapta"}[plan])
            self._indica()
        if erori:
            W.QMessageBox.warning(self, "Import DXF", "Nu s-au putut importa:\n\n" + "\n".join(erori))

    def _import_aplica(self):
        o, v = self.doc.op(self._oid()), self.p_imp.valori()
        if not o or o["tip"] != "import":
            return
        if v is None:
            self.p_imp.spune("Valorile marcate cu rosu nu sunt numere.", True)
            return
        self.doc.modifica(o["id"], **v)
        self.reface_tot()
        self.p_imp.spune("Aplicat.")

    def dragEnterEvent(self, e):
        if any(u.toLocalFile().lower().endswith((".dxf", ".m3d")) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.primeste([u.toLocalFile() for u in e.mimeData().urls()])

    def primeste(self, cai):
        """Fisiere date in linia de comanda sau trase in fereastra."""
        pr = [c for c in cai if c.lower().endswith(".m3d")]
        if pr:
            self.deschide(pr[0])
        dx = [c for c in cai if c.lower().endswith(".dxf")]
        if dx:
            self.importa(dx)

    # ================================================== istoric si fisiere
    def _istoric(self, f):
        if self.cmd is None and f():
            self._dupa_istoric()

    def _dupa_istoric(self):
        self._alege(None)
        self.reface_tot()
        self._ales_in_arbore()

    def _pot_inchide(self):
        """Intreaba de salvare daca piesa e modificata."""
        if not self.doc.modificat:
            return True
        B = W.QMessageBox
        r = B.question(self, "modelare3d", f"Salvati modificarile piesei \"{self._nume_piesa()}\"?",
                       B.Save | B.Discard | B.Cancel)
        return r == B.Discard or (r == B.Save and self.salveaza())

    def _pune_doc(self, doc):
        if self.cmd is not None:
            self.opreste()
        self._alege(None)
        self.doc = doc
        for d, f in ((self.v.schite, self.v.scoate_schita), (self.v.corpuri, self.v.scoate_corp)):
            for k in list(d):
                f(k)
        self.arbore.setCurrentItem(None)
        self.reface_tot()
        self.v.priveste("izo" if any(o["tip"] == "extrude" for o in doc.ops) else "sus")
        self._indica()

    def nou(self):
        if self._pot_inchide():
            self._pune_doc(Document())

    def deschide(self, cale=None):
        if not self._pot_inchide():
            return
        if not cale:
            cale, _ = W.QFileDialog.getOpenFileName(self, "Deschide", self.setari.value("dir_m3d", ""), FILTRU)
            if not cale:
                return
        try:
            doc = Document.deschide(cale)
        except (OSError, ValueError, KeyError) as e:
            W.QMessageBox.critical(self, "Deschide", f"Piesa nu poate fi deschisa:\n{cale}\n\n{e}")
            return
        self.setari.setValue("dir_m3d", os.path.dirname(cale))
        self._pune_doc(doc)

    def salveaza(self):
        return self._scrie(self.doc.cale) if self.doc.cale else self.salveaza_ca()

    def salveaza_ca(self):
        c = self.doc.cale or os.path.join(self.setari.value("dir_m3d", ""), "piesa.m3d")
        c, _ = W.QFileDialog.getSaveFileName(self, "Salveaza ca", c, FILTRU)
        return bool(c) and self._scrie(c)

    def _scrie(self, cale):
        try:
            self.doc.salveaza(cale)
        except OSError as e:
            W.QMessageBox.critical(self, "Salveaza", f"Piesa nu a putut fi salvata:\n{cale}\n\n{e}")
            return False
        self.setari.setValue("dir_m3d", os.path.dirname(cale))
        self.reface_tot()
        return True

    def exporta_step(self):
        c = self.doc.corpuri(vizibile=True)
        if not c:
            W.QMessageBox.information(self, "Exporta STEP", "Niciun corp nu este vizibil.")
            return
        baza = os.path.join(self.setari.value("dir_m3d", ""), self._nume_piesa() + ".step")
        cale, _ = W.QFileDialog.getSaveFileName(self, "Exporta STEP (corpurile vizibile)", baza, "STEP (*.step *.stp)")
        if cale:
            try:
                solid.scrie_step([f for _o, f in c], cale)
                self._indica("Exportat: " + cale)
            except EroareSolid as e:
                W.QMessageBox.critical(self, "Exporta STEP", str(e))

    def _despre(self):
        W.QMessageBox.about(self, "modelare3d", f"<b>modelare3d {VERSIUNE}</b> ({DATA_VERSIUNE})<br>"
                            "Modelare 3D pentru partea tehnologica.")

    def closeEvent(self, e):
        if self._pot_inchide():
            self.v.close()
            e.accept()
        else:
            e.ignore()
