"""Fereastra principala: butoanele sus, arborele cu operatii in stanga, vederea 3D."""
import os

from PySide6 import QtCore, QtGui, QtWidgets

from . import DATA_VERSIUNE, VERSIUNE, cote, gauri, montaj, solid
from .ansamblu import Ansamblu
from .copiere import Copiere
from .deplasare import Deplasare
from .desen_complex import DesenComplex
from .document import Document
from .figuri import Figuri
from .gaurire import Gaurire
from .goluri import Goluri
from .iconite import iconita, mostra
from .masura import Masura
from .panouri import PanouAxe, PanouCopiere, PanouExtrude, PanouGauri, PanouGol, PanouImport, PanouMontaj, PanouSterge
from .panouri2 import PanouFigura, PanouMasura, PanouMuta, PanouPlan, PanouRevolve, PanouText, PanouTrim
from .planuri import Planuri
from .profile import nr
from .puncte import Puncte
from .rotire import Rotire
from .scriere import Scriere
from .solid import EroareSolid
from .vedere import C_CORP, Vedere

Qt, W = QtCore.Qt, QtWidgets
CULORI = (("Otel", "#b9c4cf"), ("Gri inchis", "#6b7682"), ("Albastru", "#4f8fd0"), ("Verde", "#57a773"),
          ("Galben", "#f2c230"), ("Portocaliu", "#ee8a3a"), ("Rosu", "#d6554d"), ("Violet", "#9270c2"),
          ("Bronz", "#c08a4e"), ("Alb", "#f4f4f1"))
FILTRU = "Piesa modelare3d (*.m3d)"
STIL = """
QToolBar { background:#f7f9fb; border:0; border-bottom:1px solid #c9d2db; spacing:2px; padding:3px; }
QToolBar QToolButton { padding:3px 6px; border:1px solid transparent; border-radius:5px; color:#1f2a35; }
QToolBar QToolButton:hover { background:#e3edf7; border-color:#b5cbe0; }
QToolBar QToolButton:checked { background:#cfe2f5; border-color:#2c6fb0; }
QToolBar QToolButton:disabled { color:#9aa5b0; }
QToolBar::separator { background:#c9d2db; width:1px; margin:6px 5px; }
QTreeWidget { border:0; border-bottom:1px solid #c9d2db; background:white; color:#1f2a35; }
QTreeWidget::item { padding:4px 2px; }
QTreeWidget::item:selected { background:#cfe2f5; color:#10202f; }
QTabWidget::pane { border:0; }
QTabBar { background:#e9eef3; }
QTabBar::tab { padding:5px 18px; margin:3px 1px 0 3px; border:1px solid #c9d2db; border-bottom:0; color:#33414e;
  border-top-left-radius:5px; border-top-right-radius:5px; background:#dde5ec; }
QTabBar::tab:selected { background:#f7f9fb; color:#1d4f80; font-weight:600; }
QTabBar::tab:hover:!selected { background:#e6eef6; }
QLabel#titlu { font-weight:600; font-size:11pt; color:#1d4f80; }
QLabel#cap { font-weight:600; padding:7px 10px; background:#e9eef3; color:#33414e; }
QPushButton { padding:5px 14px; }
QPushButton#camp { text-align:left; padding:5px 8px; background:white; border:1px solid #b5c0ca; border-radius:3px; }
QPushButton#camp:checked { border:2px solid #e8590c; background:#fff4ec; }
QPushButton#ok { background:#2c6fb0; color:white; border:0; border-radius:4px; font-weight:600; }
QPushButton#ok:hover { background:#24609a; }
QPushButton#ok:disabled { background:#b8c4d0; }
"""


class Fereastra(Ansamblu, Goluri, Gaurire, Copiere, Puncte, Planuri, Figuri, Masura, Rotire, Scriere, Deplasare, DesenComplex, W.QMainWindow):
    def __init__(self, setari=None):
        super().__init__()
        self.setari = setari or QtCore.QSettings("modelare3d", "modelare3d")
        self.doc = Document()
        self.alese = []                         # formele alese in vedere: [(sid, profil)]
        self.f_ans = None                       # fereastra Ansamblu, daca este deschisa
        self.dxfm = None                        # DXF Manager deschis pentru un desen de aici (vezi desen_complex.py)
        self.plan_lucru, self.desen_lucru = "XY", None       # unde intra figurile desenate
        self.cmd = None                         # comanda in lucru: {"tip", "oid": None sau id...}
        self.setWindowIcon(iconita("extrude"))
        self.setStyleSheet(STIL)
        self.setAcceptDrops(True)
        self.resize(1360, 820)
        self._panouri()
        self._comenzi()
        self._t_prev = QtCore.QTimer(self, singleShot=True, interval=120)
        self._t_prev.timeout.connect(self._reia)
        self.reface_tot()
        self._indica()
        self._potriveste()

    def showEvent(self, e):
        super().showEvent(e)
        QtCore.QTimer.singleShot(0, self._potriveste)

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
        self.p_ext, self.p_imp, self.p_mon, gol = PanouExtrude(), PanouImport(), PanouMontaj(), W.QWidget()
        self.p_ext.dist.pune(float(self.setari.value("dist", 20.0)))
        self.p_ext.gata.connect(self._extrude_gata)
        self.p_ext.renunta.connect(self.opreste)
        self.p_ext.schimbat.connect(lambda: self._t_prev.start())
        self.p_ext.cere.connect(self._cere)
        self.p_imp.gata.connect(self._import_aplica)
        self.p_imp.renunta.connect(lambda: self.arbore.setCurrentItem(None))
        self.panou = W.QStackedWidget()
        self.p_mon.gata.connect(self._mon_gata)
        self.p_mon.renunta.connect(self.opreste)
        self.p_mon.cere.connect(self._mon_cere)
        self.p_mon.filtru.connect(lambda: self.cmd and self._mon_arata())
        self.p_mon.regula.connect(self._mon_ales)
        self.p_mon.actiune.connect(self._mon_actiune)
        self.p_gol, self.p_st, self.p_cop, self.p_axe = PanouGol(), PanouSterge(), PanouCopiere(), PanouAxe()
        self.p_gauri, self.p_plan, self.p_fig = PanouGauri(), PanouPlan(), PanouFigura()
        self.p_trim, self.p_mas, self.p_rev, self.p_text = PanouTrim(), PanouMasura(), PanouRevolve(), PanouText()
        self.p_muta = PanouMuta()
        self.p_rev.cere.connect(self._rev_cere)
        self.p_fig.enter.connect(self._fig_enter)
        for p, gata, act in ((self.p_gol, self._gol_gata, self._gol_actiune), (self.p_st, self._st_gata, None),
                             (self.p_cop, self._cop_gata, self._cop_actiune), (self.p_axe, self._axe_gata, None),
                             (self.p_gauri, self._gau_gata, self._gau_actiune), (self.p_plan, self._plan_gata, None),
                             (self.p_fig, self.opreste, None), (self.p_trim, self.opreste, None),
                             (self.p_mas, self._mas_gata, None), (self.p_rev, self._rev_gata, None),
                             (self.p_text, self._txt_gata, self._txt_actiune),
                             (self.p_muta, self._mut_gata, self._mut_actiune)):
            p.gata.connect(gata)
            p.renunta.connect(self.opreste)
            p.schimbat.connect(lambda: self._t_prev.start())
            if act:
                p.actiune.connect(act)
        self.p_imp.b_inapoi.clicked.connect(self._adu_inapoi)
        for p in (gol, self.p_ext, self.p_imp, self.p_mon, self.p_gol, self.p_st, self.p_cop, self.p_axe, self.p_gauri,
                  self.p_plan, self.p_fig, self.p_trim, self.p_mas, self.p_rev, self.p_text, self.p_muta):
            self.panou.addWidget(p)
        self.panou.currentChanged.connect(self._potriveste)
        cap = W.QLabel("Operatii")
        cap.setObjectName("cap")
        st = W.QSplitter(Qt.Vertical)
        st.addWidget(self.arbore)
        st.addWidget(self.panou)
        st.splitterMoved.connect(lambda *_: setattr(self, "_mutat", True))
        self.sp_stanga, self._mutat = st, False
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
        self.taburi = W.QTabWidget()
        self.taburi.setSizePolicy(W.QSizePolicy.Preferred, W.QSizePolicy.Fixed)
        tot = W.QWidget()
        lay = W.QVBoxLayout(tot)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self.taburi)
        lay.addWidget(sp, 1)
        self.setCentralWidget(tot)
        self.st_coord = W.QLabel()
        self.st_text = W.QLabel()
        self.statusBar().addWidget(self.st_text, 1)
        self.st_plan = W.QLabel()
        self.st_plan.setToolTip("Planul in care se deseneaza si se importa (tabul Planuri)")
        self.statusBar().addPermanentWidget(self.st_coord)
        self.statusBar().addPermanentWidget(self.st_plan)

    def _potriveste(self, *_):
        """Panoul comenzii cat ii trebuie, restul pentru arbore (daca utilizatorul nu a mutat el despartirea)."""
        P = W.QSizePolicy
        for i in range(self.panou.count()):      # paginile ascunse nu mai cer loc
            self.panou.widget(i).setSizePolicy(P.Preferred, P.Preferred if i == self.panou.currentIndex() else P.Ignored)
        h = sum(self.sp_stanga.sizes())
        if h and not self._mutat:
            p = max(self.panou.currentWidget().sizeHint().height() + 10, round(h * 0.55))
            self.sp_stanga.setSizes([max(h - p, 140), min(p, h - 140)])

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
        self.a_rev = A("Revolve", self.revolve, "revolve", "R", "Roteste profilul ales in jurul unei axe din planul lui")
        self.a_rev.setCheckable(True)
        self.a_gol = A("Gol", self.gol, "gol", "G", "Scoate din corp forma aleasa: stanta, stift, surub, drept sau conic")
        self.a_gol.setCheckable(True)
        self.a_gauri = A("Gauri", lambda: None, "gauri", ajutor="Pune gauri direct pe un corp, la coordonate sau in puncte")
        m_gau = W.QMenu("&Gauri", self)
        for cod, (text, _f, _s) in PanouGauri.FELURI.items():
            m_gau.addAction(text + "...", lambda c=cod: self.gauri(c))
        self.m_gau = m_gau
        self.a_text = A("Text", self.text, "text3d", ajutor="Scrie un text pe piesa, gravat sau in relief")
        self.a_text.setCheckable(True)
        self.a_st2d = A("Sterge 2D", self.sterge_2d, "sterge2d", ajutor="Sterge forme sau linii din desen")
        self.a_st2d.setCheckable(True)
        self.a_axe = A("Axe", self.axe, "axe", "A", "Traseaza axe printr-un punct ales, paralele cu X si Y")
        self.a_axe.setCheckable(True)
        self.a_cop = A("Copiere", lambda: None, "copiere", ajutor="Copiaza forme 2D, corpuri sau goluri")
        self.a_c2 = A("Copiaza o forma 2D...", lambda: self.copiaza("2d"), "copie2d")
        self.a_c3 = A("Copiaza un corp sau un gol...", lambda: self.copiaza("3d"), "copie3d")
        m_cop = W.QMenu("&Copiere", self)
        m_cop.addActions([self.a_c2, self.a_c3])
        self.a_ans = A("Ansamblu", self.ansamblu, "ansamblu", ajutor="Montaj din mai multe piese .m3d, cu potriviri")
        m_ans = W.QMenu("&Ansamblu", self)
        m_ans.addAction(iconita("ansamblu"), "Ansamblu din piese .m3d...", self.ansamblu)
        m_ans.addSeparator()
        self.a_mon = m_ans.addAction(iconita("montaj"), "Monteaza un corp din piesa aceasta...", lambda: self.monteaza())
        m_ans.addSeparator()
        for cod, text in montaj.FELURI.items():
            m_ans.addAction(text, lambda c=cod: self.monteaza(c))
        self.m_ans = m_ans
        self.a_cul = A("Culoare", lambda: None, "culoare", ajutor="Culoarea corpului ales")
        self.a_desen = A("Desen tehnic", self.desen_tehnic, "plansa", "Ctrl+D",
                         "Face singur desenul tehnic al piesei: vederi, sectiune, cote, indicator; se salveaza DXF sau PDF")
        self.a_undo = A("Anuleaza", lambda: self._istoric(self.doc.anuleaza), "undo", "Ctrl+Z")
        self.a_redo = A("Refa", lambda: self._istoric(self.doc.reface), "redo", "Ctrl+Y")
        ved = [A(t, lambda c=c: self.v.priveste(c), c, sc, "Vedere: " + t) for t, c, sc in
               (("Sus", "sus", "Ctrl+1"), ("Fata", "fata", "Ctrl+2"), ("Dreapta", "dreapta", "Ctrl+3"),
                ("Izometric", "izo", "Ctrl+4"))]
        inc = A("Incadreaza", self.v.incadreaza, "incadreaza", "F", "Toata piesa in fereastra")
        self.a_mut = {k: A(t, lambda m=m: self.muta(*m), "mut_" + k, ajutor=aj) for k, m, t, aj in (
            ("translatie", ("translatie",), "Translatie", "Muta un corp cu o distanta pe X, Y si Z"),
            ("punct", ("punct",), "Punct pe punct", "Duce un punct al corpului in alt punct, pe o suprafata sau in planul de lucru"),
            ("rx", ("rotatie", 0), "Roteste X", "Roteste un corp in jurul unei axe paralele cu X"),
            ("ry", ("rotatie", 1), "Roteste Y", "Roteste un corp in jurul unei axe paralele cu Y"),
            ("rz", ("rotatie", 2), "Roteste Z", "Roteste un corp in jurul unei axe paralele cu Z"),
            ("rm", ("rotatie", "m"), "Roteste pe o axa", "Roteste un corp in jurul unei muchii, linii, gauri sau al unui cerc"),
            ("asaza", ("asaza",), "Asaza pe plan", "Pune o suprafata plana a corpului pe un plan"))}
        # taburile Planuri, Figuri 2D, Masura
        self.a_plan = {k: A(k, lambda k=k: self.alege_plan(k), "plan" + k, ajutor=f"Se deseneaza in planul {k}")
                       for k in solid.Plan.AXE}
        self.a_ppar = A("Plan paralel", lambda: self.plan_nou("paralel"), "plan_paralel",
                        ajutor="Plan nou, paralel cu XY, XZ sau YZ")
        self.a_pinc = A("Plan inclinat", lambda: self.plan_nou("inclinat"), "plan_inclinat",
                        ajutor="Plan nou, la un unghi fata de XY, XZ sau YZ")
        self.a_psup = A("Plan pe suprafata", lambda: self.plan_nou("suprafata"), "plan_suprafata",
                        ajutor="Plan nou, pe o suprafata plana a unui corp")
        self.a_pal = A("Alege planul", lambda: None, "plan", ajutor="Planul de lucru, dintre cele facute")
        self.m_pal = W.QMenu(self)
        self.m_pal.aboutToShow.connect(self._meniu_planuri)
        self.a_pdr = A("Vedere pe plan", self.drept_pe_plan, "vedere_plan", "Ctrl+5", "Priveste drept planul de lucru")
        self.a_fig = {k: A(t, lambda k=k: self.figura(k), k, sc, aj) for k, t, sc, aj in (
            ("linie", "Linie", "L", "Linii legate una de alta: clic la fiecare capat"),
            ("dreptunghi", "Dreptunghi", "D", "Dreptunghi din doua colturi sau cu marimile scrise"),
            ("cerc", "Cerc", "C", "Cerc din centru si diametru"))}
        self.a_trim = A("Trim", self.trim, "trim", "T", "Taie bucata de linie dintre doua intersectii")
        self.a_mas = {k: A(t, lambda k=k: self.masoara(k), "cota_" + k, ajutor=aj) for (k, t), aj in zip(
            cote.FELURI.items(), ("Distanta orizontala intre doua puncte", "Distanta verticala intre doua puncte",
                                  "Distanta in linie dreapta intre doua puncte sau pana la o linie",
                                  "Unghiul dintre doua linii sau muchii"))}
        self.a_complex = A("Desenare complexa", self.deschide_dxfm, "complex",
                           ajutor="Deseneaza in DXF Manager, cu proiectia corpurilor ca reper; desenul vine inapoi aici")
        for a in (*self.a_plan.values(), self.a_ppar, self.a_pinc, self.a_psup, *self.a_fig.values(), self.a_trim, *self.a_mas.values(),
                  *self.a_mut.values()):
            a.setCheckable(True)
        tb = self.toolbar = self._bara("Piesa")
        tb.addAction(self.a_import)
        b = tb.widgetForAction(self.a_import)
        m = W.QMenu(b)
        for pl in ("XY", "XZ", "YZ"):
            m.addAction(f"In planul {pl}" + (" (obisnuit)" if pl == "XY" else ""), lambda p=pl: self.importa(plan=p))
        b.setMenu(m)
        b.setPopupMode(W.QToolButton.MenuButtonPopup)
        tb.addAction(self.a_ext)
        tb.addAction(self.a_rev)
        tb.addAction(self.a_gol)
        tb.addAction(self.a_gauri)
        b = tb.widgetForAction(self.a_gauri)
        b.setMenu(m_gau)
        b.setPopupMode(W.QToolButton.InstantPopup)
        tb.addAction(self.a_text)
        tb.addAction(self.a_ans)
        b = tb.widgetForAction(self.a_ans)
        b.setMenu(m_ans)
        b.setPopupMode(W.QToolButton.MenuButtonPopup)
        tb.addAction(self.a_cul)
        b = tb.widgetForAction(self.a_cul)
        b.setMenu(self._meniu_culori(W.QMenu(b)))
        b.setPopupMode(W.QToolButton.InstantPopup)
        tb.addSeparator()
        tb.addActions([self.a_st2d, self.a_axe, self.a_cop])
        tb.addSeparator()
        tb.addAction(self.a_desen)
        b = tb.widgetForAction(self.a_cop)
        b.setMenu(m_cop)
        b.setPopupMode(W.QToolButton.InstantPopup)
        t_plan, t_fig, t_mas = self._bara("Planuri"), self._bara("Figuri 2D"), self._bara("Masura")
        t_mut = self._bara("Deplasare")
        t_mut.addActions([*self.a_mut.values()])
        t_plan.addActions([*self.a_plan.values()])
        t_plan.addSeparator()
        t_plan.addActions([self.a_ppar, self.a_pinc, self.a_psup, self.a_pal, self.a_pdr])
        t_fig.addActions([*self.a_fig.values(), self.a_trim])
        t_fig.addSeparator()
        t_fig.addAction(self.a_complex)
        t_fig.addSeparator()
        t_fig.addActions([self.a_st2d, self.a_axe, self.a_cop])
        t_mas.addActions([*self.a_mas.values()])
        for t, a, m in ((t_plan, self.a_pal, self.m_pal), (t_fig, self.a_cop, m_cop)):
            b = t.widgetForAction(a)
            b.setMenu(m)
            b.setPopupMode(W.QToolButton.InstantPopup)
        for t in (tb, t_plan, t_fig, t_mas, t_mut):
            t.addSeparator()
            t.addActions([self.a_undo, self.a_redo])
            t.addSeparator()
            t.addActions(ved + [inc])
        self.taburi.currentChanged.connect(lambda _i: (self._arata_planuri(), self.v.randeaza()))
        f = self.menuBar().addMenu("&Fisier")
        f.addAction(A("Piesa noua", self.nou, sc="Ctrl+N"))
        f.addAction(A("Deschide...", self.deschide, sc="Ctrl+O"))
        f.addAction(A("Salveaza", self.salveaza, sc="Ctrl+S"))
        f.addAction(A("Salveaza ca...", self.salveaza_ca, sc="Ctrl+Shift+S"))
        f.addSeparator()
        f.addAction(self.a_import)
        self.a_step = A("Exporta STEP...", self.exporta_step)
        f.addAction(self.a_step)
        f.addAction(self.a_desen)
        f.addSeparator()
        f.addAction(A("Iesire", self.close))
        e = self.menuBar().addMenu("&Editare")
        e.addActions([self.a_undo, self.a_redo])
        e.addSeparator()
        self.a_modif = A("Modifica operatia", lambda: self.modifica(self._oid()), sc="F2")
        self.a_sterge = A("Sterge operatia", self._del, sc="Del")
        e.addActions([self.a_modif, self.a_sterge, self.a_st2d])
        m = self.menuBar().addMenu("&Planuri")
        m.addActions([*self.a_plan.values()])
        m.addSeparator()
        m.addActions([self.a_ppar, self.a_pinc, self.a_psup, self.a_pdr])
        m = self.menuBar().addMenu("Figuri &2D")
        m.addActions([*self.a_fig.values(), self.a_trim])
        m.addSeparator()
        m.addAction(self.a_complex)
        self.menuBar().addMenu(m_gau)
        self.menuBar().addMenu(m_cop)
        self.menuBar().addMenu("&Deplasare").addActions([*self.a_mut.values()])
        self.menuBar().addMenu(m_ans)
        self.menuBar().addMenu("&Masura").addActions([*self.a_mas.values()])
        v = self.menuBar().addMenu("&Vedere")
        v.addActions(ved + [inc])
        a = self.menuBar().addMenu("&Ajutor")
        a.addAction(A("Despre modelare3d", self._despre))
        for sc, fn in (("Esc", self._esc), ("Return", self._enter), ("Enter", self._enter)):
            s = QtGui.QShortcut(QtGui.QKeySequence(sc), self)
            s.activated.connect(fn)

    def _bara(self, nume):
        """Un tab de butoane."""
        tb = W.QToolBar(nume)
        tb.setMovable(False)
        tb.setContextMenuPolicy(Qt.PreventContextMenu)
        tb.setIconSize(QtCore.QSize(34, 34))
        tb.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        self.taburi.addTab(tb, nume)
        return tb

    def _meniu_planuri(self):
        self.m_pal.clear()
        for t, ref, _p in self.planuri():
            a = self.m_pal.addAction(t, lambda ref=ref: self.alege_plan(ref))
            a.setCheckable(True)
            a.setChecked(ref == self.plan_lucru)

    # ================================================== afisare
    def reface_tot(self):
        """Arborele si vederea dupa documentul curent."""
        for k in list(self.v.schite):
            o = self.doc.op(k)
            if o is None or not o["vizibil"]:
                self.v.scoate_schita(k)
        for o in self.doc.ops:
            if "schita" in o:
                if o["vizibil"]:
                    pl, sc = self.doc.plan(o), self.doc.schita(o)
                    k = pl.cheie
                    s = self.v.schite.get(o["id"])
                    if not s or s.get("k") != k or s["schita"] is not sc:
                        self.v.pune_schita(o["id"], sc, pl)
                        self.v.schite[o["id"]]["k"] = k
        self._arata_corpuri()
        _c, rele, uniri = self.doc.evalueaza()
        self._arata_axe()
        self._arata_cote()
        self._arata_planuri()
        self._arbore(rele, uniri)
        self._stare()
        self.v.randeaza()

    def _arata_corpuri(self):
        """Corpurile vizibile; in timpul unei comenzi, asa cum erau inaintea operatiei care se modifica."""
        c = self.cmd or {"oid": None}
        proba = c.get("op")
        if isinstance(proba, dict) and not proba.get("reguli", True):
            proba = None
        s = self.doc.stare(c["oid"], proba)
        viz = {c["id"]: c for c in s["corpuri"] if self.doc.op(c["id"])["vizibil"]}
        for k in list(self.v.corpuri):
            if k not in viz:
                self.v.scoate_corp(k)
        for k, c in viz.items():
            a, cul = self.v.corpuri.get(k), self.doc.op(k).get("culoare")
            if a and a["forma"] is c["forma"]:
                a["corp"] = c
                self.v.coloreaza(k, cul)
            else:
                self.v.pune_corp(k, c, cul)

    def _arbore(self, rele, uniri):
        ales = self._oid()
        al_cui = {k: c["id"] for c in self.doc.evalueaza()[0] for k in c["membri"]}      # operatia -> corpul ei
        self.arbore.blockSignals(True)
        self.arbore.clear()
        rad = W.QTreeWidgetItem([self._nume_piesa()])
        f = rad.font(0)
        f.setBold(True)
        rad.setFont(0, f)
        rad.setFlags(Qt.ItemIsEnabled)
        self.arbore.addTopLevelItem(rad)
        for o in self.doc.ops:
            if o["tip"] in ("import", "desen"):
                pl = self.doc.plan_ref(o["plan"]).nume
                t = f"{o['nume']}   [{pl}]"
                sf = f"Desen 2D {'importat' if o['tip'] == 'import' else 'facut'} in planul {pl}"
            elif o["tip"] == "plan":
                t = f"{o['nume']}   {self._plan_text(o)}"
                sf = "Plan de lucru" if o["id"] == self.plan_lucru else "Plan"
            elif o["tip"] == "cota":
                t = f"{o['nume']}   {self._cota_text(o)}"
                sf = "Cota se schimba odata cu piesa"
            elif o["tip"] == "montaj":
                pe = dict.fromkeys(self.doc.op(r["b"]["op"])["nume"] for r in o["reguli"])
                t = f"{o['nume']}   {self.doc.op(o['corp'])['nume']} pe {', '.join(pe)}"
                sf = "Reguli: " + ", ".join(montaj.FELURI[r["fel"]].lower() for r in o["reguli"])
            elif o["tip"] == "muta":
                t = f"{o['nume']}   {self.doc.nume(o['corp'])}: {self._mut_text(o)}"
                sf = "Corpul este deplasat; desenele 2D raman pe loc"
            elif o["tip"] == "axe":
                t = f"{o['nume']}   {self._axe_text(o)}"
                sf = "Axe paralele cu {} si {}".format(*self.doc.plan_ref(o["plan"]).axe)
            elif o["tip"] == "gol":
                t = f"{o['nume']}   {self._text_gol(o)}"
                sf = self._fel_gol(o) + " in " + self.doc.nume(o["corp"])
            elif o["tip"] == "text":
                t = f"{o['nume']}   {self._txt_text(o)}"
                sf = f"{'In relief' if o['fel'] == 'relief' else 'Gravat'} pe {self.doc.nume(o['corp'])}: litere de {nr(o['h'])} mm, {nr(o['dist'])} mm"
            elif o["tip"] in ("copie2d", "copie3d"):
                din = self.doc.op(o["din"] if o["tip"] == "copie2d" else o["sursa"])["nume"]
                t = f"{o['nume']}   {din}" + (f" x {o['n']}" if o["tip"] == "copie2d" else "")
                sf = f"Copie dupa {din}: {self._cop_descriere(o)}"
                if o["id"] in uniri:
                    t += f"   (unit cu {', '.join(self.doc.nume(k) for k in uniri[o['id']])})"
            elif o["tip"] == "revolve":
                t = f"{o['nume']}   {nr(o['unghi'])}°"
                sf = f"Din {self.doc.op(o['schita_id'])['nume']}, {self._rev_text(o)}"
                if o["id"] in uniri:
                    t += f"   (unit cu {', '.join(self.doc.nume(k) for k in uniri[o['id']])})"
            else:
                t = f"{o['nume']}   {nr(o['dist'])} mm"
                sf = f"Din {self.doc.op(o['schita_id'])['nume']}, baza: {self._text_baza(o)}"
                if o["id"] in uniri:
                    cu = ", ".join(self.doc.op(k)["nume"] for k in uniri[o["id"]])
                    t += f"   (unit cu {cu})"
            it = W.QTreeWidgetItem(rad, [t])
            it.setIcon(0, iconita("cota_" + o["fel"] if o["tip"] == "cota" else "text3d" if o["tip"] == "text" else o["tip"]))
            it.setData(0, Qt.UserRole, o["id"])
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable | Qt.ItemIsUserCheckable)
            gazda = o.get("corp") if o["tip"] in ("montaj", "gol", "text", "muta") else \
                o["sursa"] if o["tip"] == "copie3d" and self.doc.op(o["sursa"])["tip"] == "gol" else None
            corp = al_cui.get(gazda if o["tip"] in ("montaj", "muta") else o["id"]) if gazda is not None else None
            viz = self.doc.op(corp if corp is not None else gazda if gazda is not None else o["id"])["vizibil"]
            it.setCheckState(0, Qt.Checked if viz else Qt.Unchecked)
            if o["id"] in rele:
                it.setForeground(0, QtGui.QColor("#b3261e"))
                sf = rele[o["id"]]
            it.setToolTip(0, sf + "\nBifa: se vede / nu se vede. Dublu-clic: modifica.")
            if o["id"] == ales:
                self.arbore.setCurrentItem(it)
        rad.setExpanded(True)
        self.arbore.blockSignals(False)

    @staticmethod
    def _fel_gol(o):
        return "Gaura simpla" if o.get("pus") and o["fel"] == "simplu" else gauri.FELURI[o["fel"]]

    @staticmethod
    def _text_gol(o):
        ad = "strapuns" if o["dist"] is None else f"{nr(o['dist'])} mm"
        if o.get("pus") and o["fel"] != "surub":
            ad = f"Ø{nr(o['diam'])} {ad}"
            if o["fel"] == "stanta":
                return f"Ø{nr(o['diam'])}, {nr(o['drept'])} mm drept + {nr(o['unghi'])}°"
        if o["fel"] == "stanta":
            return f"{nr(o['drept'])} mm drept + {nr(o['unghi'])}°"
        if o["fel"] != "surub":
            return ad + (f", {nr(o['unghi'])}°" if o["fel"] == "simplu" and o.get("unghi") else "")
        var = o.get("surub")
        return f"M{o['filet']} {ad}" if var in (None, "tarod") else f"M{o['filet']}, Ø{nr(o['gaura'])}" + (
            f" + Ø{nr(o['lamaj'])} x {nr(o['lamaj_h'])}" if var == "lamaj" else "") + (
            "" if o["dist"] is None else f", {ad}")

    def _text_baza(self, o):
        """Baza extrudarii, in cuvinte."""
        b = o["baza"]
        try:
            pl = self.doc.plan(self.doc.op(o["schita_id"]))
            axa, a = pl.axa
            c = pl.mutat(self.doc.baza_dist(o)).o
            cota = f"{axa} {nr(sum(x * y for x, y in zip(c, a)))}"
        except EroareSolid as e:
            return str(e)
        if b["tip"] == "fata":
            return f"{self.doc.op(b['op'])['nume']}, {cota}"
        return f"{'Planul desenului' if b['tip'] == 'schita' else 'Plan'}, {cota}"

    def _nume_piesa(self):
        return os.path.splitext(os.path.basename(self.doc.cale))[0] if self.doc.cale else "Piesa noua"

    def _stare(self):
        d = self.doc
        self.setWindowTitle(f"{'* ' if d.modificat else ''}{self._nume_piesa()} - modelare3d {VERSIUNE}")
        liber = not self.cmd or self.cmd["tip"] in ("figura", "trim")       # aici fiecare clic este un pas terminat
        self.a_undo.setEnabled(d.poate_anula and liber)
        self.a_redo.setEnabled(d.poate_reface and liber)
        tip = self.cmd["tip"] if self.cmd else None
        for k, a in self.a_plan.items():
            a.setChecked(self.plan_lucru == k)
        self.a_ppar.setChecked(tip == "plan" and self.p_plan.fel == "paralel")
        self.a_pinc.setChecked(tip == "plan" and self.p_plan.fel == "inclinat")
        self.a_psup.setChecked(tip == "plan" and self.p_plan.fel == "suprafata")
        self.a_psup.setEnabled(len(self.v.corpuri) > 0)
        for k, a in self.a_fig.items():
            a.setChecked(tip == "figura" and self.cmd["fel"] == k)
        mut = (self.p_muta.mod(), self.p_muta.axa.currentData()) if tip == "muta" else ()
        for k, a in self.a_mut.items():
            a.setChecked(bool(mut) and k == (mut[0] if mut[0] != "rotatie" else "r" + {0: "x", 1: "y", 2: "z"}.get(mut[1], "m")))
            a.setEnabled(len(self.v.corpuri) > 0)
        for k, a in self.a_mas.items():
            a.setChecked(tip == "masura" and self.cmd["fel"] == k)
            a.setEnabled(len(self.v.schite) + len(self.v.corpuri) > 0)
        self.a_complex.setEnabled(self.dxfm is None)
        self.a_trim.setChecked(tip == "trim")
        self.a_trim.setEnabled(len(self.v.schite) > 0)
        self.st_plan.setText(f"Plan de lucru: {self.plan_activ().nume}  ")
        self.a_ext.setEnabled(any("schita" in o for o in d.ops))
        self.a_rev.setEnabled(self.a_ext.isEnabled())
        for a, tip in ((self.a_rev, "revolve"), (self.a_gol, "gol"), (self.a_st2d, "sterge2d"), (self.a_axe, "axe"),
                       (self.a_text, "text")):
            a.setChecked(self.cmd is not None and self.cmd["tip"] == tip)
        self.a_gauri.setEnabled(len(self.v.corpuri) > 0)
        self.m_gau.setEnabled(len(self.v.corpuri) > 0)
        self.a_gol.setEnabled(len(self.v.corpuri) > 0)
        self.a_text.setEnabled(len(self.v.corpuri) > 0)
        self.a_st2d.setEnabled(len(self.v.schite) > 0)
        self.a_c2.setEnabled(len(self.v.schite) > 0)
        self.a_c3.setEnabled(len(self.v.corpuri) > 0)
        self.a_axe.setEnabled(len(self.v.schite) + len(self.v.corpuri) > 0)
        self.a_cop.setEnabled(len(self.v.schite) + len(self.v.corpuri) > 0)
        self.a_ext.setChecked(self.cmd is not None and self.cmd["tip"] == "extrude")
        ans = self.cmd is None and len(self.v.corpuri) > 0
        for a in self.m_ans.actions()[2:]:       # montajul corpurilor din piesa; ansamblul din piese se poate deschide oricand
            a.setEnabled(ans)
        self.a_desen.setEnabled(ans)
        self.a_step.setEnabled(any(o["tip"] in ("extrude", "revolve") for o in d.ops))
        are = self._oid() is not None and not self.cmd
        self.a_modif.setEnabled(are)
        self.a_sterge.setEnabled(are or (self.sel is not None and not self.cmd))
        self.a_cul.setEnabled(are and d.corp_al(self._oid()) is not None)

    def _indica(self, text=None):
        if text is None:
            if self.cmd and self.cmd["tip"] == "montaj":
                text = self._mon_indica()
            elif self.cmd and self.cmd["tip"] == "gol":
                text = self._gol_indica()
            elif self.cmd and self.cmd["tip"] == "revolve":
                text = self._rev_indica()
            elif self.cmd and self.cmd["tip"] == "text":
                text = self._txt_indica()
            elif self.cmd and self.cmd["tip"] == "muta":
                text = self._mut_indica()
            elif self.cmd and self.cmd["tip"] == "gauri":
                text = self._gau_indica()
            elif self.cmd and self.cmd["tip"] == "copiere":
                text = self._cop_indica()
            elif self.cmd and self.cmd["tip"] == "masura":
                text = self._mas_indica()
            elif self.cmd and self.cmd["tip"] == "figura":
                text = f"{self.p_fig.TITLU[self.cmd['fel']]} in planul {self.cmd['pl'].nume}: " + (
                    "alegeti primul punct. Esc = gata." if self.cmd["p1"] is None else
                    "clic sau scrieti marimea si Enter. Esc = alt inceput.")
            elif self.cmd and self.cmd["tip"] == "trim":
                text = "Trim: clic pe bucata de linie care trebuie sa dispara. Esc = gata, Ctrl+Z = inapoi."
            elif self.cmd and self.cmd["tip"] == "plan":
                text = ("Plan: clic pe o suprafata plana a unui corp." if self.p_plan.pe is None else
                        "Plan: Enter sau OK. Clic pe alta suprafata = se muta acolo. Esc = renunta.") \
                    if self.p_plan.fel == "suprafata" else "Plan: scrieti distanta sau unghiul, ori clic pe un punct prin care sa treaca. Enter = OK, Esc = renunta."
            elif self.cmd and self.cmd["tip"] == "axe":
                text = "Axe: clic pe un punct - centrul unui cerc, mijlocul unei linii sau muchii, un capat. Esc = gata."
            elif self.cmd and self.cmd["tip"] == "sterge2d":
                text = "Sterge 2D: clic pe formele de sters (inca un clic = ramane), apoi Enter sau Sterge. Esc = renunta."
            elif self.cmd:
                n = len(self.alese)
                text = ("Extrude: alegeti un profil (clic pe linia lui sau in interior). Se pot alege mai multe." if not n else
                        f"Extrude: {self._cate(n)}. Clic pe alta = se adauga, inca un clic pe ea = se scoate."
                        if self._adauga_forme() else
                        "Extrude: alegeti baza - clic pe o suprafata a unui corp sau planul, din lista Baza."
                        if self.cmd["baza"] is None else
                        "Extrude: scrieti distanta, apoi Enter sau OK. " +
                        ("Ctrl + clic = inca o forma. " if self.cmd["oid"] is None else "") + "Esc = renunta.")
            elif not self.doc.ops:
                text = "Importati desene DXF (butonul Import DXF sau trageti fisierele aici) sau desenati in tabul Figuri 2D."
            elif len(self.alese) > 1:
                text = f"{self._cate(len(self.alese))}. Apasati Extrude, Gol sau Del. Ctrl + clic = adauga sau scoate o forma."
            elif self.sel:
                text = (f"{self.sel[1].descriere()}, aria {nr(self.sel[1].arie, 2)} mm². Apasati Extrude, Gol, Copiere sau Del. "
                        "Ctrl + clic = inca o forma.")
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
        corp = self.doc.corp_al(o["id"]) if o and "schita" not in o else None
        self.v.alege_corp(corp and corp["id"])
        self.v.alege_axe(self.v.axe[o["id"]]["capete"] if o and o["id"] in self.v.axe else ())
        self.v.alege_cota(o and o["id"])
        if o and self.sel:
            self._alege(None)
        if o and o["tip"] in ("import", "desen"):
            self.p_imp.pune_planuri(self.planuri())
            self.p_imp.arata(o, self.doc.schita(o))
            self.panou.setCurrentWidget(self.p_imp)
        else:
            self.panou.setCurrentIndex(0)
        if corp:
            n, s = sum(self.doc.op(k)["tip"] in ("extrude", "revolve") for k in corp["membri"]), self.doc.stare()
            ce = s["rele"].get(o["id"]) or (
                f"{self.doc.profil(o)[1].descriere()}, {nr(o['dist'])} mm." if o["tip"] == "extrude" else
                f"{self.doc.profil(o)[1].descriere()}, {self._rev_text(o)}." if o["tip"] == "revolve" else
                f"{self._fel_gol(o)}, {self._text_gol(o)}." if o["tip"] == "gol" else
                f"{self._txt_text(o)}, {'in relief' if o['fel'] == 'relief' else 'gravat'} {nr(o['dist'])} mm." if o["tip"] == "text" else
                f"copie, {self._cop_descriere(o)}." if o["tip"] == "copie3d" else
                f"{self._mut_text(o)}." if o["tip"] == "muta" else
                "piesa fixata complet." if not s["libere"].get(o["id"]) else
                f"piesa mai are {self._mon_libere(s['libere'][o['id']])}.")
            self._indica(f"{o['nume']}: {ce}   "
                         f"Corpul{f' (unit din {n} corpuri)' if n > 1 else ''}: "
                         f"{nr(self.doc.volum_corp(corp) / 1000, 3)} cm³.   Dublu-clic in arbore = modifica.")
        elif o and o["tip"] == "copie2d":
            self._indica(f"{o['nume']}: {o['n']} copii, {self._cop_descriere(o)}. Dublu-clic in arbore = modifica.")
        elif o and o["tip"] == "axe":
            self._indica(f"{o['nume']}: {self._axe_text(o)}. Dublu-clic in arbore = alt punct.")
        elif o and o["tip"] == "plan":
            self._indica(f"{o['nume']}: {self._plan_text(o)}. Dublu-clic = modifica; clic dreapta = plan de lucru.")
        elif o and o["tip"] == "cota":
            self._indica(f"{o['nume']}: {self._cota_text(o)}. Dublu-clic in arbore = muta cota, Del = sterge.")
        elif o and "schita" not in o:
            self._indica(f"{o['nume']}: {self.doc.evalueaza()[1].get(o['id'], '')} Dublu-clic in arbore = modifica.")
        else:
            self._indica()
        self._stare()
        self.v.render()

    def _schimbat_in_arbore(self, it, _c):
        o = self.doc.op(self._oid(it))
        if o:
            self.doc.vizibil(o["id"], it.checkState(0) == Qt.Checked)
            if any(not self.doc.op(sid)["vizibil"] for sid, _p in self.alese):
                self._pune_alese([a for a in self.alese if self.doc.op(a[0])["vizibil"]])
            QtCore.QTimer.singleShot(0, self.reface_tot)     # nu se reface arborele chiar din semnalul lui

    def _meniu_arbore(self, p):
        it = self.arbore.itemAt(p)
        oid = self._oid(it) if it else None
        if oid is None or self.cmd:
            return
        self.arbore.setCurrentItem(it)
        m = W.QMenu(self)
        if self.doc.op(oid)["tip"] == "plan":
            m.addAction("Foloseste ca plan de lucru", lambda: self.alege_plan(oid))
        if self.doc.op(oid)["tip"] in ("import", "desen") and self.dxfm is None:
            m.addAction("Modifica in DXF Manager", lambda: self.deschide_dxfm(oid))
        m.addAction("Modifica", lambda: self.modifica(oid))
        m.addAction("Redenumeste...", lambda: self.redenumeste(oid))
        if self.doc.corp_al(oid):
            self._meniu_culori(m.addMenu(iconita("culoare"), "Culoarea corpului"))
            m.addAction("Deplaseaza corpul...", self.muta)
            m.addAction("Copiaza golul..." if self.doc.op(oid)["tip"] == "gol" else "Copiaza corpul...",
                        lambda: self.copiaza("3d"))
        m.addAction("Sterge", lambda: self.sterge(oid))
        m.exec(self.arbore.viewport().mapToGlobal(p))

    def _meniu_culori(self, m):
        for nume, c in CULORI:
            m.addAction(mostra(c), nume, lambda c=c: self.culoare(None if c == C_CORP else c))
        m.addSeparator()
        m.addAction("Alta culoare...", self.alta_culoare)
        return m

    def culoare(self, c):
        """Coloreaza corpul ales in arbore (None = culoarea obisnuita)."""
        oid = self._oid()
        if self.cmd is None and oid is not None and self.doc.corp_al(oid):
            self.doc.coloreaza(oid, c)
            self.reface_tot()

    def alta_culoare(self):
        corp = self.doc.corp_al(self._oid())
        if self.cmd is not None or not corp:
            return
        k = corp["id"]
        veche = self.doc.op(k).get("culoare")
        d = W.QColorDialog(QtGui.QColor(veche or C_CORP), self)
        d.setWindowTitle("Culoarea corpului")

        def arata(c):                            # se vede pe corp in timp ce se alege
            if k in self.v.corpuri:
                self.v.coloreaza(k, c)
                self.v.render()
        d.currentColorChanged.connect(lambda c: arata(c.name()))
        if d.exec() == W.QDialog.Accepted:
            self.culoare(d.currentColor().name())
        else:
            arata(veche)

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
        if o["tip"] == "plan":
            self.plan_nou(oid=oid)
            return
        if o["tip"] == "cota":
            self.masoara(oid=oid)
            return
        if o["tip"] in ("import", "desen"):
            self._pune_ales(oid)
            self.p_imp.cota.setFocus()
            return
        if o["tip"] == "montaj":
            self.monteaza(oid=oid)
            return
        if o["tip"] == "muta":
            self.muta(oid=oid)
            return
        if o["tip"] == "text":
            self.text(oid)
            return
        if o["tip"] == "gol" and o.get("pus"):
            self.gauri(oid=oid)
            return
        if o["tip"] == "gol":
            self.gol(oid)
            return
        if o["tip"] == "axe":
            self.axe(oid)
            return
        if o["tip"] in ("copie2d", "copie3d"):
            self.copiaza(oid=oid)
            return
        if o["tip"] == "revolve":
            self.revolve(oid)
            return
        s = self.doc.op(o["schita_id"])
        if not s["vizibil"]:
            self.doc.vizibil(s["id"], True)
            self.reface_tot()
        self._incepe(oid)
        self.p_ext.pune_plan(self.doc.plan(s))
        self.p_ext.sens.setCurrentIndex(self.p_ext.sens.findData(o["sens"]))
        self.p_ext.dist.pune(o["dist"])
        self.cmd["baza"] = dict(o["baza"])
        if o["baza"]["tip"] == "plan":
            self.p_ext.cota.pune(o["baza"]["cota"])
        (self.p_ext.separat if not o["uneste"] and self._atingea(o) else self.p_ext.unit).setChecked(True)
        self._alege((s["id"], s["schita"].profil(o["profil"])))

    def _del(self):
        """Del: operatia aleasa in arbore sau forma aleasa in desen."""
        if self._oid() is not None:
            self.sterge(self._oid())
        elif self.sel and self.cmd is None:
            self.sterge_2d()

    def sterge(self, oid):
        o = self.doc.op(oid)
        if not o or self.cmd:
            return
        dep = [d for d in self.doc.dependente(oid) if d["tip"] != "cota"]      # cotele se sterg cu ce masoara, fara intrebare
        if dep and W.QMessageBox.question(
                self, "Sterge", f"{o['nume']} este folosit de: {', '.join(d['nume'] for d in dep)}.\n"
                "Le stergeti pe toate?") != W.QMessageBox.Yes:
            return
        self.doc.sterge(oid)
        self._dupa_istoric()

    # ================================================== vederea
    @property
    def sel(self):
        """Prima forma aleasa sau None."""
        return self.alese[0] if self.alese else None

    @staticmethod
    def _cate(n):
        return "O forma aleasa" if n == 1 else f"{n} forme alese"

    def _alege(self, sel):
        """O singura forma aleasa: (sid, profil) sau None."""
        self._pune_alese([sel[:2]] if sel and sel[1] else [])

    def _adauga_forme(self):
        """Clicul pe o forma o adauga la cele alese (sau o scoate), in loc sa le inlocuiasca?"""
        c = self.cmd
        if c is None:
            return self.v.ctrl()
        return c["oid"] is None and (self.v.ctrl() or (c["multe"] and c["pas"] == "profil"))

    def _comuta(self, sel):
        """Adauga forma la cele alese sau o scoate daca era aleasa."""
        k = (sel[0], sel[1].cheie)
        ramase = [a for a in self.alese if (a[0], a[1].cheie) != k]
        if len(ramase) == len(self.alese):
            if ramase:
                a, b = (self.doc.plan(self.doc.op(x[0])) for x in (self.sel, sel))
                if a.n @ b.n < 1 - 1e-9:
                    self._indica("Formele alese odata trebuie sa fie in acelasi plan sau in plane paralele.")
                    return
            ramase.append(sel[:2])
        self._pune_alese(ramase, self.cmd and self.sel and self.cmd["pas"])

    def _pune_alese(self, alese, pas=None):
        """pas = la ce pas ramane comanda; lipsa = trece la alegerea bazei."""
        self.alese = alese
        self.v.evidentiaza(alese)
        if self.sel and self.cmd is None:
            self.arbore.blockSignals(True)
            self.arbore.setCurrentItem(None)
            self.arbore.blockSignals(False)
            self.v.alege_corp(None)
            self.v.alege_axe()
            self.panou.setCurrentIndex(0)
        if self.cmd is None:
            self._arata_pct(-1, -1)
        else:
            self.v.arata_puncte()
            if self.cmd["tip"] == "revolve":
                if self.sel:
                    self._rev_dupa_forma(pas)
                self._rev_arata()
            elif self.sel:
                self.cmd["pas"] = pas or ("baza" if self.v.corpuri else "profil")
                pl = self.doc.op(self.sel[0])
                self.p_ext.pune_plan(self.doc.plan(pl))
                if self.v.drept_pe(self.doc.plan(pl)):       # privit drept, inaltimea nu s-ar vedea
                    self.v.priveste("izo", incadreaza=False)
                self.p_ext.dist.setFocus()
                self.p_ext.dist.selectAll()
            self._previzualizare()
        self._indica()
        self._stare()
        self.v.render()

    def _clic(self, x, y):
        f = self.cmd and {"montaj": self._mon_clic, "gol": self._gol_clic, "sterge2d": self._st_clic,
                          "copiere": self._cop_clic, "axe": self._axe_clic,
                          "gauri": self._gau_clic, "muta": self._mut_clic, "text": self._txt_clic, "plan": self._plan_clic, "figura": self._fig_clic,
                          "trim": self._trim_clic, "masura": self._mas_clic, "revolve": self._rev_clic}.get(self.cmd["tip"])
        if f:
            f(x, y)
            return
        if self._adauga_forme():
            r = self.v.profil_la(x, y)
            if r and r[1]:
                self._comuta(r)
            elif r:
                self._indica("Linia aceasta nu face parte dintr-un profil inchis: contur intrerupt sau capat liber.")
            return
        if self.cmd is not None and self.cmd["pas"] == "baza" and self._clic_baza(x, y):
            return
        k = self.v.cota_la(x, y) if self.cmd is None else None
        if k is not None:
            self._alege(None)
            self._pune_ales(k)
            return
        r = self.v.profil_la(x, y)
        if self.cmd is None and (r is None or r[2] == "interior"):
            a = self.v.linie_axa(x, y)
            if a:
                self._alege(None)
                self._pune_ales(a[0])
                return
            f = self.v.fata_la(x, y)
            corp = f and self.v.corpuri[f[0]]["corp"]
            corp = f and (self.doc.text_la(corp, f[2]) or self.doc.op_la(corp, f[2]))
            folosit = r and any(o["schita_id"] == r[0] and tuple(o["profil"]) == r[1].cheie
                                for o in self.doc.ops if o.get("profil"))
            if corp is not None and (r is None or folosit):
                self._alege(None)
                self._pune_ales(corp if isinstance(corp, int) else int(corp.split(":")[0]))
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
        f = self.cmd and {"montaj": self._mon_peste, "gol": self._gol_peste, "sterge2d": self._st_peste,
                          "copiere": self._cop_peste, "axe": self._axe_peste,
                          "gauri": self._gau_peste, "muta": self._mut_peste, "text": self._txt_peste, "plan": self._plan_peste, "figura": self._fig_peste,
                          "trim": self._trim_peste, "masura": self._mas_peste, "revolve": self._rev_peste}.get(self.cmd["tip"])
        if f:
            f(x, y)
            return
        if x < 0:
            self.v.sub_cursor()
            self.st_coord.setText("")
            if self.cmd is None:
                self._arata_pct(-1, -1)
            return
        q = self.v.pe_plan(x, y, solid.Plan("XY"))
        self.st_coord.setText(f"X {q[0]:.2f}   Y {q[1]:.2f}   " if q else "")
        if self.cmd is not None and self.cmd["pas"] == "baza" and not self._adauga_forme():
            f = self.v.fata_la(x, y)
            if f:
                self.v.sub_fata(f[:2] if self._fata_buna(f)[0] else None)
                return
        r = self.v.profil_la(x, y)
        self.v.sub_cursor(*(r[:2] if r and r[1] else (None, None)))
        if self.cmd is None:
            self._arata_pct(x, y, self.v.linie_la(x, y), r[:2] if r and r[1] else None,
                            bool(r) and r[2] == "interior")

    # ================================================== Extrude
    def extrude(self):
        if self.cmd is not None:
            alta = self.cmd["tip"] != "extrude"
            self.opreste()
            if not alta:
                return
        alese = self.alese
        self._incepe(None)
        self._pune_alese(alese)

    def _incepe(self, oid):
        self.cmd = {"tip": "extrude", "oid": oid}
        self._arata_corpuri()                    # la modificare: corpurile dinaintea operatiei
        # daca exista deja corpuri, baza trebuie aleasa; altfel este planul desenului
        self.cmd.update(pas="profil", baza=None if self.v.corpuri else {"tip": "schita"}, atinse=[],
                        multe=not self.v.corpuri)    # fara corpuri clicul nu mai are alt rost: aduna forme
        self.p_ext.pune_grup(oid, len(self.doc.grup(oid)) if oid is not None else 0)
        self.p_ext.unit.setChecked(True)
        if oid is None:
            self.p_ext.dist.pune(float(self.setari.value("dist", 20.0)))
        self.p_ext.titlu.setText("Extrude" if oid is None else "Modifica " + self.doc.op(oid)["nume"])
        self.panou.setCurrentWidget(self.p_ext)

    def _atingea(self, o):
        try:
            return bool(self.doc.atinse([self.doc.calculeaza(o)], o["id"]))
        except EroareSolid:
            return False

    # ---- baza
    def _fata_buna(self, f):
        """Suprafata f (corp, indice, punct) poate fi baza? -> (normala sau None, motivul)."""
        fp = self.v.corpuri[f[0]]["fete"][f[1]]
        if fp is None:
            return None, "Suprafata aleasa nu este plana."
        if self.sel and abs(fp[1] @ self.doc.plan(self.doc.op(self.sel[0])).n) < 1 - 1e-9:
            return None, "Suprafata aleasa nu este paralela cu planul desenului."
        return fp, ""

    def _clic_baza(self, x, y):
        f = self.v.fata_la(x, y)
        if not f or not self.sel:
            return False
        fp, rau = self._fata_buna(f)
        b = self.doc.refera(self.v.corpuri[f[0]]["corp"], *self._pe_fata(f[2], fp)) if fp else None
        if b is None:
            self._indica(rau or "Suprafata aceasta nu poate fi folosita ca baza.")
            return True
        self.cmd["baza"] = b
        self.v.sub_fata()
        self.v.baza(f[:2])
        # directia porneste din corp in afara
        n = self.doc.plan(self.doc.op(self.sel[0])).n
        s = self.p_ext.sens
        if s.currentData() != "=":
            s.setCurrentIndex(s.findData("+" if fp[1] @ n > 0 else "-"))
        self._dupa_baza(self.p_ext.dist)
        return True

    @staticmethod
    def _pe_fata(q, fp):
        """Punctul de sub cursor, adus exact pe planul fetei; normala ei."""
        p, n = fp
        return q - n * float((q - p) @ n), n

    def _cere(self, ce):
        """Utilizatorul a apasat pe Profil sau a ales felul bazei din lista."""
        if self.cmd is None:
            return
        if ce in ("profil", "multe"):            # clicul urmator: alta forma in locul celor alese, respectiv inca una
            c = self.cmd
            c["multe"] = ce == "multe" and not (c["multe"] and c["pas"] == "profil")
            c["pas"] = "profil" if ce == "profil" or c["multe"] or not self.v.corpuri or not self.sel else "baza"
            self._previzualizare()
            self._indica()
            return
        self.v.baza()
        self.cmd["pas"] = "baza" if self.v.corpuri else "profil"
        if ce == "fata":
            self.cmd["baza"] = None              # urmeaza clicul pe suprafata
            self._dupa_baza(None)
        elif ce == "plan":
            self.cmd["baza"] = {"tip": "plan", "cota": self.p_ext.cota.valoare() or 0.0}
            self._dupa_baza(self.p_ext.cota)
        else:
            self.cmd["baza"] = {"tip": "schita"}
            self._dupa_baza(self.p_ext.dist)

    def _dupa_baza(self, camp):
        self._previzualizare()
        self._indica()
        if camp:
            camp.setFocus()
            camp.selectAll()

    def _reia(self):
        """S-a schimbat ceva in panoul comenzii."""
        f = self.cmd and {"extrude": self._previzualizare, "gol": self._gol_arata, "sterge2d": self._st_arata,
                          "copiere": self._cop_arata, "gauri": self._gau_arata, "plan": self._plan_arata,
                          "figura": self._fig_arata, "masura": self._mas_arata, "revolve": self._rev_arata,
                          "text": self._txt_arata, "muta": self._mut_arata}.get(self.cmd["tip"])
        if f:
            f()

    def _previzualizare(self):
        if self.cmd is None or self.cmd["tip"] != "extrude":
            return
        self._t_prev.stop()
        p, c, forme, rau, spus, intre = self.p_ext, self.cmd, [], "", "", False
        c["atinse"] = []
        n = len(self.alese)
        p.profil.setChecked(c["pas"] == "profil" and not c["multe"])
        p.multe.setChecked(c["pas"] == "profil" and c["multe"])
        p.profil.setText("alegeti-l in desen" if not n else self._cate(n) if n > 1 else
                         f"{self.sel[1].descriere()}  ({self.doc.op(self.sel[0])['nume']})")
        if c["baza"] and c["baza"]["tip"] == "plan" and p.cota.valoare() is not None:
            c["baza"]["cota"] = p.cota.valoare()
        self._arata_baza()
        if self.sel:
            if c["baza"] is None:
                spus = "Alegeti baza: clic pe o suprafata a unui corp sau planul, din lista."
            elif p.dist.valoare() is None:
                rau = "Distanta trebuie sa fie un numar mai mare decat 0."
            elif c["baza"]["tip"] == "plan" and p.cota.valoare() is None:
                rau = "Cota planului nu este un numar."
            else:
                try:
                    forme = [self.doc.calculeaza(d) for d in self._date()]
                    c["atinse"] = self.doc.atinse(forme, c["oid"])
                    intre = self.doc.se_ating(forme)
                except EroareSolid as e:
                    forme, rau = [], str(e)
        c["contact"] = bool(c["atinse"]) or intre
        p.atinge([" + ".join(self.doc.nume(k) for k in a["membri"]) for a in c["atinse"]] + ["formele alese, intre ele"] * intre)
        self.v.previzualizeaza(*forme)
        p.b_ok.setEnabled(bool(forme))
        if forme:
            spus = f"Volum: {nr(sum(map(self.doc.volum, self._date())) / 1000, 3)} cm³"
            if n > 1:
                spus = f"{n} forme, fiecare cu extrudarea ei. " + ("Unele se ating sau se suprapun." if intre else spus)
        p.spune(rau or spus, bool(rau))
        self.v.randeaza()

    def _arata_baza(self):
        """Lista Baza dupa starea comenzii."""
        p, b = self.p_ext, self.cmd["baza"]
        plan_d, fata = "Planul desenului", None
        if self.sel:
            o = {"schita_id": self.sel[0]}
            plan_d = self._text_baza(dict(o, baza={"tip": "schita"}))
            if b and b["tip"] == "fata":
                fata = self._text_baza(dict(o, baza=b))
        p.pune_baza(b and b["tip"], plan_d, fata)
        p.baza.setEnabled(self.sel is not None)

    def _date(self):
        """Operatiile, cate una de fiecare forma aleasa."""
        c, p = self.cmd, self.p_ext
        d = dict(dist=p.dist.valoare(), sens=p.sens.currentData(), baza=dict(c["baza"]),
                 uneste=bool(c.get("contact")) and p.unit.isChecked(), **({} if c["oid"] is None else {"id": c["oid"]}))
        return [dict(d, schita_id=sid, profil=list(pr.cheie)) for sid, pr in self.alese]

    def _extrude_gata(self):
        if self.cmd is None:
            return
        self._previzualizare()
        if not self.p_ext.b_ok.isEnabled():
            return
        date, oid = self._date(), self.cmd["oid"]
        if oid is None:
            for o in self.doc.extrude_multe(date):
                self.doc.vizibil(o["id"], True)  # si corpul cu care s-a unit, daca era ascuns
            self.setari.setValue("dist", date[0]["dist"])
        elif self.p_ext.toate.isChecked():
            d = date[0]
            comune = {k: d[k] for k in ("dist", "sens", "baza") + (("uneste",) if self.cmd["contact"] else ())}
            try:
                self.doc.modifica_extrude(oid, comune, **d)
            except EroareSolid as e:
                self.p_ext.spune(str(e), True)
                return
        else:
            self.doc.modifica(oid, **date[0])
        self.opreste()

    def opreste(self):
        """Inchide comanda in lucru."""
        self.cmd = None
        self._t_prev.stop()
        self.v.previzualizeaza()
        self.v.baza()
        self.v.arata_elemente()
        self.v.sub_cursor()
        self.v.cota_proba()
        self.st_coord.setText("")
        self.panou.setCurrentIndex(0)
        self.reface_tot()
        self._alege(None)
        self._ales_in_arbore()

    def _esc(self):
        if self.cmd is not None and self.cmd["tip"] == "figura" and self.cmd["p1"] is not None:
            self._fig_pas(None)                  # intai se lasa linia inceputa, apoi comanda
        elif self.cmd is not None:
            self.opreste()
        else:
            self.arbore.setCurrentItem(None)
            self._alege(None)

    def _enter(self):
        if self.cmd is not None:
            {"montaj": self._mon_gata, "gol": self._gol_gata, "sterge2d": self._st_gata, "copiere": self._cop_gata,
             "axe": self._axe_gata, "muta": self._mut_gata, "gauri": self.p_gauri.enter, "text": self._txt_gata, "plan": self._plan_gata,
             "figura": self._fig_enter, "trim": self.opreste, "masura": self._mas_gata, "revolve": self._rev_gata,
             "extrude": self._extrude_gata}[self.cmd["tip"]]()
        elif self.p_imp.isAncestorOf(W.QApplication.focusWidget() or self):
            self._import_aplica()

    # ================================================== import
    def importa(self, cai=None, plan=None):
        """plan: lipsa = planul de lucru (XY daca nu s-a ales altul)."""
        if self.cmd is not None:
            self.opreste()
        pl = self.doc.plan_ref(plan) if plan else self.plan_activ()
        plan = pl.ref
        if not cai:
            cai, _ = W.QFileDialog.getOpenFileNames(self, f"Import DXF in planul {pl.nume}",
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
            if any(o["tip"] in ("extrude", "revolve") for o in self.doc.ops):
                self.v.incadreaza()
            else:
                self.v.priveste(pl)
            self._indica()
        if erori:
            W.QMessageBox.warning(self, "Import DXF", "Nu s-au putut importa:\n\n" + "\n".join(erori))

    def _import_aplica(self):
        o, v = self.doc.op(self._oid()), self.p_imp.valori()
        if not o or o["tip"] not in ("import", "desen"):
            return
        if v is None:
            self.p_imp.spune("Valorile marcate cu rosu nu sunt numere.", True)
            return
        self.doc.modifica(o["id"], **v)
        self.reface_tot()
        self.p_imp.spune("Aplicat.")

    def dragEnterEvent(self, e):
        if any(u.toLocalFile().lower().endswith((".dxf", ".m3d", ".m3a")) for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.primeste([u.toLocalFile() for u in e.mimeData().urls()])

    def primeste(self, cai):
        """Fisiere date in linia de comanda sau trase in fereastra."""
        pr = [c for c in cai if c.lower().endswith(".m3d")]
        if pr:
            self.deschide(pr[0])
        an = [c for c in cai if c.lower().endswith(".m3a")]
        if an:
            self.ansamblu(an[0])
        dx = [c for c in cai if c.lower().endswith(".dxf")]
        if dx:
            self.importa(dx)

    # ================================================== istoric si fisiere
    def _istoric(self, f):
        if self.cmd is None:
            if f():
                self._dupa_istoric()
        elif self.cmd["tip"] in ("figura", "trim") and f():
            self.reface_tot()
            if self.cmd["tip"] == "figura":
                self._fig_dupa_anulare()
            else:
                self.cmd["tai"] = {}
                self.v.sub_cursor()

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
        self.plan_lucru, self.desen_lucru = "XY", None
        for d, f in ((self.v.schite, self.v.scoate_schita), (self.v.corpuri, self.v.scoate_corp)):
            for k in list(d):
                f(k)
        self.arbore.setCurrentItem(None)
        self.reface_tot()
        self.v.priveste("izo" if any(o["tip"] in ("extrude", "revolve") for o in doc.ops) else "sus")
        self._indica()

    def nou(self):
        if self._pot_inchide():
            self._pune_doc(Document())

    def deschide(self, cale=None):
        if cale and cale.lower().endswith(".m3a"):
            self.ansamblu(cale)
            return
        if not self._pot_inchide():
            return
        if not cale:
            cale, _ = W.QFileDialog.getOpenFileName(self, "Deschide", self.setari.value("dir_m3d", ""),
                                                     "Piese si ansambluri modelare3d (*.m3d *.m3a)")
            if not cale:
                return
            if cale.lower().endswith(".m3a"):
                self.ansamblu(cale)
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

    def desen_tehnic(self):
        if self.cmd:
            return
        if not self.doc.corpuri(vizibile=True):
            W.QMessageBox.information(self, "Desen tehnic", "Niciun corp nu este vizibil.")
            return
        from .plansa import FereastraDesen
        ales = self._oid()
        self.f_desen = FereastraDesen(self, self.doc, self.setari, self.doc.corp_al(ales) if ales is not None else None, self._nume_piesa())
        self.f_desen.finished.connect(lambda _r: self._stare())
        self.f_desen.open()

    def ansamblu(self, cale=None):
        """Fereastra Ansamblu, una singura; cale = ansamblul de deschis."""
        if self.f_ans is None:
            from .fereastra_ans import FereastraAnsamblu
            self.f_ans = FereastraAnsamblu(self, self.setari)
            self.f_ans.show()
        self.f_ans.raise_()
        self.f_ans.activateWindow()
        if cale:
            self.f_ans.deschide(cale)

    def _despre(self):
        W.QMessageBox.about(self, "modelare3d", f"<b>modelare3d {VERSIUNE}</b> ({DATA_VERSIUNE})<br>"
                            "Modelare 3D pentru partea tehnologica.")

    def closeEvent(self, e):
        if self.dxfm and W.QMessageBox.question(
                self, "modelare3d", "DXF Manager este inca deschis cu un desen pentru aceasta piesa. Daca inchideti acum, "
                "desenul nu mai ajunge in 3D.\nInchideti oricum?") != W.QMessageBox.Yes:
            e.ignore()
            return
        if self.f_ans and not self.f_ans.close():
            e.ignore()
            return
        if self._pot_inchide():
            self.v.close()
            e.accept()
        else:
            e.ignore()
