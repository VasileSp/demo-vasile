"""Stanta Studio - interfata ghidata pe etape: Piesa > Banda > Pasii > Stanta 3D > Desene.

`GhidMixin` construieste fereastra (campurile tehnice stau in sectiunile "Avansat"), variantele de asezare pe
banda si tragerea poansoanelor cu mouse-ul intre pasi. Calculul ramane in stanta_calc.py."""
from PySide6.QtCore import Qt, QSize, QRectF, QPointF, Signal
from PySide6.QtGui import QColor, QPainter, QPixmap, QPolygonF, QIcon, QPen
from PySide6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QLineEdit,
                               QComboBox, QCheckBox, QPushButton, QToolButton, QTabWidget, QTableWidget,
                               QHeaderView, QSplitter, QScrollArea, QTextBrowser, QListWidget, QListWidgetItem,
                               QSlider, QAbstractItemView, QStatusBar, QFrame, QMessageBox)

from matplotlib.figure import Figure
from matplotlib.patches import Polygon as MPoly, Rectangle
from matplotlib.transforms import Affine2D
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT

import pasi
import stanta_calc as sc

ACC = "#1f5fa8"
fnum = sc.fnum

STAGES = [("Piesa", "Desenul si materialul"), ("Banda", "Asezarea pe tabla"), ("Pasii", "Ce se taie la fiecare pas"),
          ("Stanta 3D", "Constructia si simularea"), ("Desene", "Executie si export")]
STAGE_TAB = [0, 0, 0, 1, 2]
T_PLAN, T_3D, T_DRAW, T_REP = 0, 1, 2, 3


class Canvas(FigureCanvasQTAgg):
    def __init__(self, w=8, h=4):
        self.fig = Figure(figsize=(w, h), facecolor="white")
        super().__init__(self.fig)


class StepBar(QWidget):
    """Cele 5 etape, numerotate; bifa verde = parcursa, rosu = are erori."""
    picked = Signal(int)

    def __init__(self):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(8, 6, 8, 6)
        h.setSpacing(4)
        self.btn = []
        for i, (t, d) in enumerate(STAGES):
            b = QPushButton()
            b.setObjectName("stage")
            b.setMinimumHeight(44)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=i: self.picked.emit(k))
            h.addWidget(b, 1)
            self.btn.append(b)
            if i < len(STAGES) - 1:
                a = QLabel("›")
                a.setStyleSheet("font-size:16pt; color:#8a99a8;")
                h.addWidget(a)
        self.show_state(0, False, set(), False)

    def show_state(self, cur, ready, seen, err):
        for i, b in enumerate(self.btn):
            t, d = STAGES[i]
            bad = err and i == 2
            done = i in seen and i != cur and ready
            mark = "!" if bad else ("✓" if done else str(i + 1))
            b.setText(f"{mark}   {t}\n{d}")
            b.setEnabled(ready or i == 0)
            b.setProperty("st", "cur" if i == cur else ("bad" if bad else ("done" if done else "")))
            b.style().unpolish(b)
            b.style().polish(b)


class Fold(QWidget):
    """Sectiune care se deschide la click ("Avansat"): campurile de care nu e nevoie de obicei."""

    def __init__(self, title="Avansat"):
        super().__init__()
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 2, 0, 0)
        v.setSpacing(2)
        self.b = QToolButton()
        self.b.setObjectName("fold")
        self.b.setText(title)
        self.b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.b.setArrowType(Qt.RightArrow)
        self.b.setCheckable(True)
        self.b.toggled.connect(self._tog)
        v.addWidget(self.b)
        self.body = QWidget()
        self.form = QFormLayout(self.body)
        self.form.setContentsMargins(10, 2, 0, 4)
        self.body.setVisible(False)
        v.addWidget(self.body)

    def _tog(self, on):
        self.b.setArrowType(Qt.DownArrow if on else Qt.RightArrow)
        self.body.setVisible(on)

    def open(self, on=True):
        self.b.setChecked(on)


class Pages(QWidget):
    """Paginile etapelor: se vede numai cea curenta, cu inaltimea ei (QStackedWidget o ia pe cea mai mare)."""

    def __init__(self):
        super().__init__()
        self.v = QVBoxLayout(self)
        self.v.setContentsMargins(0, 0, 0, 0)
        self.w = []

    def addWidget(self, w):
        w.setVisible(not self.w)
        self.v.addWidget(w)
        self.w.append(w)

    def setCurrentIndex(self, i):
        for k, w in enumerate(self.w):
            w.setVisible(k == i)


def strip_icon(piece, L, b, w=190, h=84):
    """Miniatura unei asezari: trei piese pe banda."""
    pm = QPixmap(w, h)
    pm.fill(QColor("white"))
    pts = sc.segs_pts(sc.segs_xform(piece["outer"], L["ang"]), 6.0)
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    x0, y0 = min(xs), min(ys)
    n = 3
    tw = (n - 1) * L["p"] + L["W"] + 2 * b
    k = min((w - 8) / tw, (h - 8) / L["B"])
    ox, oy = (w - tw * k) / 2, (h - L["B"] * k) / 2
    g = QPainter(pm)
    g.setRenderHint(QPainter.Antialiasing)
    g.setPen(QPen(QColor("#777"), 1))
    g.setBrush(QColor("#f4ecd8"))
    g.drawRect(QRectF(ox, oy, tw * k, L["B"] * k))
    g.setPen(QPen(QColor(ACC), 1))
    g.setBrush(QColor("#9fc3e8"))
    for i in range(n):
        g.drawPolygon(QPolygonF([QPointF(ox + (b + i * L["p"] + x - x0) * k, oy + (L["B"] - b - (y - y0)) * k)
                                 for x, y in zip(xs, ys)]))
    g.end()
    return pm


class GhidMixin:
    """Partea de interfata a ferestrei principale (Main din gui.py)."""

    # ================================================================ constructia ferestrei
    def _page(self, title, hint):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(4, 4, 4, 4)
        t = QLabel(title)
        t.setStyleSheet(f"font-size:13pt; font-weight:600; color:{ACC};")
        v.addWidget(t)
        h = QLabel(hint)
        h.setWordWrap(True)
        h.setStyleSheet("color:#4c5966;")
        v.addWidget(h)
        self.pages.addWidget(w)
        return v

    def _btn(self, text, fn, big=False, tip=""):
        b = QPushButton(text)
        if big:
            b.setObjectName("big")
        if tip:
            b.setToolTip(tip)
        b.clicked.connect(lambda *_: fn())
        return b

    def build_ui(self):
        self.stage, self.seen = 0, {0}
        self._undo, self._drag, self._var_key, self._view_keep = [], None, None, False
        self._sel_art, self._hit = [], None
        self.setAcceptDrops(True)
        root = QWidget()
        rv = QVBoxLayout(root)
        rv.setContentsMargins(0, 0, 0, 0)
        rv.setSpacing(0)
        self.setCentralWidget(root)
        self.steps = StepBar()
        self.steps.picked.connect(self.set_stage)
        rv.addWidget(self.steps)
        split = QSplitter(Qt.Horizontal)
        rv.addWidget(split, 1)
        split.addWidget(self._build_left())
        split.addWidget(self._build_right())
        split.setStretchFactor(1, 1)
        split.setSizes([390, 1170])
        self.setStatusBar(QStatusBar())
        self.cb_presa.setEnabled(False)
        self.set_stage(0)

    def _build_left(self):
        self.v = {}
        pr = sc.params_default()
        left = QWidget()
        left.setMinimumWidth(372)
        left.setMaximumWidth(470)
        ol = QVBoxLayout(left)
        ol.setContentsMargins(4, 0, 4, 6)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lw = QWidget()
        lv = QVBoxLayout(lw)
        lv.setContentsMargins(2, 2, 6, 2)
        self.pages = Pages()
        lv.addWidget(self.pages)
        self._page_piece(pr)
        self._page_strip()
        self._page_steps()
        self._page_die()
        self._page_out()
        self.res_lbl = QLabel("")
        self.res_lbl.setWordWrap(True)
        self.res_lbl.setTextFormat(Qt.RichText)
        lv.addWidget(self.res_lbl)
        self.lbl_chk = QLabel("Verificari")
        self.lbl_chk.setStyleSheet(f"font-weight:600; color:{ACC};")
        lv.addWidget(self.lbl_chk)
        self.msgs = QListWidget()
        self.msgs.setWordWrap(True)
        self.msgs.setMinimumHeight(90)
        self.msgs.setMaximumHeight(170)
        lv.addWidget(self.msgs)
        lv.addStretch(1)
        for cb in lw.findChildren(QComboBox):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(10)
        sa.setWidget(lw)
        ol.addWidget(sa, 1)
        nav = QHBoxLayout()
        self.b_back = self._btn("‹ Inapoi", lambda: self.set_stage(self.stage - 1))
        self.b_next = self._btn("Inainte ›", lambda: self.set_stage(self.stage + 1), big=True)
        nav.addWidget(self.b_back)
        nav.addWidget(self.b_next, 1)
        ol.addLayout(nav)
        return left

    def _page_piece(self, pr):
        v = self._page("1. Piesa", "Alegeti desenul piesei si materialul. Restul se calculeaza singur.")
        v.addWidget(self._btn("Deschide desenul (DXF)...", self.open_dxf, big=True))
        hb = QHBoxLayout()
        hb.addWidget(self._btn("Din baza...", self.open_db, tip="Baza de desene a DXF Manager"))
        hb.addWidget(self._btn("Piesa exemplu", self.load_demo))
        v.addLayout(hb)
        hb = QHBoxLayout()
        hb.addWidget(self._btn("Tola motor...", self.gen_tole))
        hb.addWidget(self._btn("Tola E / I...", self.gen_ei))
        v.addLayout(hb)
        self.lbl_piece = QLabel("Puteti trage si fisierul DXF direct peste fereastra.")
        self.lbl_piece.setWordWrap(True)
        v.addWidget(self.lbl_piece)
        self.lbl_rec = QLabel("")
        self.lbl_rec.setWordWrap(True)
        self.lbl_rec.setStyleSheet("color:#1d5e2a;")
        v.addWidget(self.lbl_rec)
        f = QFormLayout()
        self.cb_mat = QComboBox()
        self.cb_mat.addItems([m[0] for m in sc.MATERIALE] + [sc.ALT_MATERIAL])
        self.cb_mat.currentIndexChanged.connect(self.on_mat)
        f.addRow("Material", self.cb_mat)
        self.v["s"] = self._edit(f, "Grosime tabla [mm]", fnum(pr["s"]))
        v.addLayout(f)
        self.fold_mat = a = Fold("Avansat: rezistenta si joc")
        self.v["tau"] = self._edit(a.form, "tau_f [N/mm2]", fnum(pr["tau"]))
        self.v["tau"].setReadOnly(True)
        self.v["zp"] = self._edit(a.form, "Joc total [% din s]", "auto")
        self.v["zp"].setToolTip("Jocul TOTAL (pe ambele parti) in procente din grosimea tablei. auto = valoarea "
                                "materialului din lista (ex. tabla electrotehnica 10%: s 0,5 -> z 0,05, 0,025 pe parte).")
        self.v["ke"] = self._edit(a.form, "Extragere ke (0,02 - 0,12)", fnum(pr["ke"], 3))
        v.addWidget(a)

    def _page_strip(self):
        v = self._page("2. Banda", "Alegeti asezarea piesei pe banda. Prima varianta consuma cea mai putina tabla.")
        self.lst_var = QListWidget()
        self.lst_var.setIconSize(QSize(150, 66))
        self.lst_var.setMinimumHeight(250)
        self.lst_var.itemClicked.connect(self.on_variant)
        v.addWidget(self.lst_var)
        self.ck_pil = QCheckBox("Piloti (centreaza banda in gauri)")
        self.ck_pil.setChecked(True)
        self.ck_pil.toggled.connect(self.recalc)
        v.addWidget(self.ck_pil)
        self.ck_knife = QCheckBox("Cutit de pas (opreste banda la pas)")
        self.ck_knife.setChecked(True)
        self.ck_knife.toggled.connect(self.recalc)
        v.addWidget(self.ck_knife)
        a = Fold("Avansat: punti si unghi")
        self.v["a"] = self._edit(a.form, "Punte intre piese a [mm]", "auto")
        self.v["b"] = self._edit(a.form, "Punte laterala b [mm]", "auto")
        self.v["ang"] = self._edit(a.form, "Unghi piesa [grade]", "auto")
        self.v["kw"] = self._edit(a.form, "Latimea cutitului [mm]", "auto")
        v.addWidget(a)

    def _page_steps(self):
        v = self._page("3. Pasii", "Trageti cu mouse-ul un poanson de pe banda in alt pas. Verde = se poate, "
                                   "rosu = ordine gresita.")
        f = QFormLayout()
        self.cb_post = QComboBox()
        self.cb_post.addItems(["auto (cat mai putini)", "1 - stanta combinata"] +
                              [str(k) for k in range(2, sc.MAX_STEPS + 1)])
        self.cb_post.currentIndexChanged.connect(self.on_post)
        f.addRow("Numar de pasi", self.cb_post)
        v.addLayout(f)
        hb = QHBoxLayout()
        hb.addWidget(self._btn("✦ Propunerea programului", self.auto, tip="Revine la impartirea optima"))
        self.b_undo = self._btn("↶ Anuleaza mutarea", self.undo_move)
        self.b_undo.setEnabled(False)
        hb.addWidget(self.b_undo)
        v.addLayout(hb)
        self.ck_grp = QCheckBox("Muta impreuna gaurile / crestaturile identice")
        self.ck_grp.setChecked(True)
        self.ck_grp.toggled.connect(lambda *_: self.mark_selected())
        v.addWidget(self.ck_grp)
        a = Fold("Avansat: perete minim, presa, tole")
        self.v["dmin"] = self._edit(a.form, "Perete minim in placa [mm]", "auto")
        self.cb_presa = QComboBox()
        self.cb_presa.addItems(sc.PRESE)
        self.cb_presa.setToolTip("Conteaza numai la stanta combinata (1 pas)")
        self.cb_presa.currentIndexChanged.connect(self.recalc)
        a.form.addRow("Presa (la 1 pas)", self.cb_presa)
        self.v["Fnom"] = self._edit(a.form, "Forta nominala presa [kN]", "")
        self.ck_crest = QCheckBox("Crestaturi separate (tole: cerc + crestaturi)")
        self.ck_crest.setChecked(True)
        self.ck_crest.toggled.connect(lambda *_: self.recalc(reset=True))
        a.form.addRow(self.ck_crest)
        self.ck_hull = QCheckBox("Crestaturi si pe contur necircular (ferestre E)")
        self.ck_hull.toggled.connect(lambda *_: self.recalc(reset=True))
        a.form.addRow(self.ck_hull)
        v.addWidget(a)

    def _page_die(self):
        v = self._page("4. Stanta 3D", "Rotiti cu butonul stang, mariti cu rotita. Apasati Simulare ca sa vedeti "
                                       "cum lucreaza stanta.")
        f = QFormLayout()
        self.cb_col = QComboBox()
        self.cb_col.addItems([c[1] for c in sc.COLOANE])
        self.cb_col.currentIndexChanged.connect(self.recalc)
        f.addRow("Coloane", self.cb_col)
        self.v["Hd"] = self._edit(f, "Grosime placa taietoare [mm]", fnum(sc.HD_PRACTIC))
        self.v["Hd"].setToolTip("Grosimea placilor active. Uzual 30 mm; auto = calcul cbrt(0,1 F) din seria standard.")
        self.v["masa"] = self._edit(f, "Deschiderea mesei presei [mm]", "auto")
        self.v["masa"].setToolTip("Gaura din masa presei prin care cad piesele: 600 sau 800x500; 0 = masa plina. De ea "
                                  "depinde cat se incovoaie placile. auto = cat gaurile de cadere.")
        v.addLayout(f)
        a = Fold("Avansat: placa de baza, segmente, degajare")
        self.v["Hb"] = self._edit(a.form, "Placa de baza jos [mm]", "auto")
        self.v["Hb"].setToolTip("auto = aleasa ca muchia taietoare sa nu iasa din jocul de taiere sub sarcina.")
        self.v["lseg"] = self._edit(a.form, "Segment placa activa max [mm]", fnum(sc.LSEG))
        self.v["lseg"].setToolTip("Placa taietoare mai lunga se imparte in segmente calite (fiecare prins si centrat "
                                  "separat); imbinarile trec numai prin material plin.")
        self.v["h"] = self._edit(a.form, "Latime de taiere h [mm]", "auto")
        self.v["alfa"] = self._edit(a.form, "Unghi degajare alfa [grade]", "auto")
        self.v["kr"] = self._edit(a.form, "Coeficient de retinere", "auto")
        self.v["kr"].setToolTip("Forta care impinge o piesa prin gura activa / forta de taiere (0,03 - 0,1).")
        v.addWidget(a)

    def _page_out(self):
        v = self._page("5. Desene", "Alegeti ce vedeti in dreapta, apoi exportati.")
        hb = QHBoxLayout()
        self.b_draw = self._btn("Desenele", lambda: self.tabs.setCurrentIndex(T_DRAW))
        self.b_rep = self._btn("Fisa de calcul", lambda: self.tabs.setCurrentIndex(T_REP))
        hb.addWidget(self.b_draw)
        hb.addWidget(self.b_rep)
        v.addLayout(hb)
        self.lst_draw = QListWidget()
        self.lst_draw.setMinimumHeight(210)
        self.lst_draw.currentRowChanged.connect(self.on_draw_row)
        v.addWidget(self.lst_draw)
        v.addWidget(self._btn("Export DXF + fisa PDF...", self.export, big=True))
        v.addWidget(self._btn("Proiect FreeCAD (3D + planse)...", self.export_freecad,
                              tip="Modelul 3D complet al stantei si plansele de executie, generate in FreeCAD"))
        v.addWidget(self._btn("Salveaza proiectul...", self.save_project))

    def _build_right(self):
        rs = QSplitter(Qt.Vertical)
        self.tabs = QTabWidget()
        self.tabs.tabBar().hide()                     # se navigheaza numai prin etape
        self.tabs.setDocumentMode(True)
        rs.addWidget(self.tabs)
        # ---- planul benzii
        w = QWidget()
        vv = QVBoxLayout(w)
        vv.setContentsMargins(4, 4, 4, 4)
        hb = QHBoxLayout()
        self.lbl_plan = QLabel("")
        self.lbl_plan.setStyleSheet("font-size:10pt; font-weight:600; color:#333;")
        hb.addWidget(self.lbl_plan, 1)
        hb.addWidget(self._btn("⤢ Incadreaza", self.fit_plan, tip="Rotita = marire, butonul drept = deplasare"))
        vv.addLayout(hb)
        self.cv_plan = Canvas(10, 4)
        for ev, fn in (("button_press_event", self.plan_press), ("motion_notify_event", self.plan_motion),
                       ("button_release_event", self.plan_release), ("scroll_event", self.plan_scroll)):
            self.cv_plan.mpl_connect(ev, fn)
        vv.addWidget(self.cv_plan, 1)
        self.tabs.addTab(w, "Banda")
        # ---- 3D + simulare
        w = QWidget()
        vv = QVBoxLayout(w)
        vv.setContentsMargins(2, 2, 2, 2)
        bar = QHBoxLayout()
        self.b_run = QPushButton("▶ Simulare")
        self.b_run.setStyleSheet(f"font-weight:600; color:{ACC};")
        self.b_run.clicked.connect(self.sim_toggle)
        bar.addWidget(self.b_run)
        for t, fn in (("⏭ O cursa", self.sim_step), ("⏮ De la inceput", self.sim_reset)):
            bar.addWidget(self._btn(t, fn))
        bar.addWidget(QLabel("Viteza"))
        self.sl_speed = QSlider(Qt.Horizontal)
        self.sl_speed.setRange(1, 10)
        self.sl_speed.setValue(4)
        self.sl_speed.setMaximumWidth(100)
        bar.addWidget(self.sl_speed)
        bar.addSpacing(16)
        bar.addWidget(QLabel("Deschidere"))
        self.sl_open = QSlider(Qt.Horizontal)
        self.sl_open.setRange(0, 100)
        self.sl_open.setValue(60)
        self.sl_open.setMaximumWidth(140)
        self.sl_open.valueChanged.connect(self.on_open)
        bar.addWidget(self.sl_open)
        self.ck_tr = QCheckBox("Sus transparent")
        self.ck_tr.setChecked(True)
        self.ck_tr.toggled.connect(self.apply_look)
        bar.addWidget(self.ck_tr)
        self.ck_band = QCheckBox("Banda")
        self.ck_band.setChecked(True)
        self.ck_band.toggled.connect(self.apply_look)
        bar.addWidget(self.ck_band)
        bar.addStretch(1)
        for t, k in (("Iso", "iso"), ("Fata", "xz"), ("Lateral", "yz"), ("Sus", "xy")):
            bar.addWidget(self._btn(t, lambda k=k: self.view(k)))
        vv.addLayout(bar)
        sp3 = QSplitter(Qt.Vertical)
        if self.with3d:
            from pyvistaqt import QtInteractor
            self.plotter = QtInteractor(sp3)
            self.plotter.set_background("#2b3440", top="#7d8b99")
            sp3.addWidget(self.plotter.interactor)
        else:
            self.plotter = None
            sp3.addWidget(QLabel("3D dezactivat"))
        bot = QWidget()
        bl = QHBoxLayout(bot)
        bl.setContentsMargins(0, 0, 0, 0)
        self.sim_lbl = QLabel("")
        self.sim_lbl.setWordWrap(True)
        self.sim_lbl.setMinimumWidth(300)
        self.sim_lbl.setMaximumWidth(380)
        self.sim_lbl.setStyleSheet("font-size:10pt;")
        bl.addWidget(self.sim_lbl)
        self.cv_force = Canvas(8, 1.8)
        bl.addWidget(self.cv_force, 1)
        sp3.addWidget(bot)
        sp3.setSizes([640, 150])
        vv.addWidget(sp3, 1)
        self.tabs.addTab(w, "Stanta 3D")
        # ---- desene
        w = QWidget()
        vv = QVBoxLayout(w)
        vv.setContentsMargins(4, 4, 4, 4)
        self.cv_draw = Canvas(10, 7)
        vv.addWidget(NavigationToolbar2QT(self.cv_draw, w))
        vv.addWidget(self.cv_draw, 1)
        self.tabs.addTab(w, "Desene")
        # ---- fisa
        self.report = QTextBrowser()
        self.tabs.addTab(self.report, "Fisa de calcul")
        self.tabs.currentChanged.connect(self.on_tab)
        # ---- tabelul operatiilor (numai la etapa Pasii)
        self.ops_box = QWidget()
        oh = QHBoxLayout(self.ops_box)
        oh.setContentsMargins(4, 2, 4, 2)
        self.tbl = QTableWidget(0, 8)
        self.tbl.setHorizontalHeaderLabels(["Id", "Operatie", "Tip", "Contur", "L [mm]", "F [kN]", "Pas", "Dupa"])
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        for c_, w_ in ((0, 44), (2, 105), (3, 135), (4, 70), (5, 62), (6, 40), (7, 110)):
            self.tbl.setColumnWidth(c_, w_)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.itemSelectionChanged.connect(self.on_sel)
        oh.addWidget(self.tbl, 1)
        bv = QVBoxLayout()
        for t, fn in (("◀ Pas - 1", lambda: self.move(-1)), ("Pas + 1 ▶", lambda: self.move(1))):
            bv.addWidget(self._btn(t, fn))
        bv.addStretch(1)
        oh.addLayout(bv)
        rs.addWidget(self.ops_box)
        rs.setStretchFactor(0, 1)
        rs.setSizes([660, 230])
        return rs

    # ================================================================ etapele
    def set_stage(self, i):
        i = max(0, min(len(STAGES) - 1, i))
        if i > 0 and self.res is None:
            i = 0
        self.set_page(i)
        self._view_keep = False
        tab = STAGE_TAB[i]
        if self.tabs.currentIndex() != tab:
            self.tabs.setCurrentIndex(tab)            # on_tab reface continutul
        else:
            self.on_tab(tab)
        self.refresh_state()

    def set_page(self, i):
        self.stage = i
        self.seen.add(i)
        self.pages.setCurrentIndex(i)
        self.ops_box.setVisible(i == 2)

    def refresh_state(self):
        r = self.res
        err = bool(r and r["errs"])
        self.steps.show_state(self.stage, r is not None, self.seen, err)
        self.b_back.setEnabled(self.stage > 0)
        last = self.stage == len(STAGES) - 1
        self.b_next.setEnabled(r is not None and not last)
        self.b_next.setText("Gata" if last else f"Inainte: {STAGES[self.stage + 1][0]} ›")
        self.b_undo.setEnabled(bool(self._undo))
        show = r is not None
        self.res_lbl.setVisible(show)
        self.lbl_chk.setVisible(show)
        self.msgs.setVisible(show)
        self.cb_presa.setEnabled(self.cb_post.currentIndex() == 1)

    def on_tab(self, i):
        if i == T_3D and self.stage != 3:
            self.set_stage(3)
            return
        if i in (T_DRAW, T_REP):
            if self.stage != 4:
                self.set_page(4)
                self.refresh_state()
            for b, k in ((self.b_draw, T_DRAW), (self.b_rep, T_REP)):
                b.setStyleSheet(f"font-weight:600; color:{ACC};" if i == k else "")
        if i == T_PLAN:
            if self.stage > 2:
                self.set_stage(2)
                return
            if self.stage == 1:
                self.fill_variants()
            self.draw_plan()
        if self.res is None:
            return
        if i == T_3D:
            self.build_3d()
        elif i == T_DRAW:
            self.show_drawing()

    # ================================================================ fisierul tras peste fereastra
    @staticmethod
    def _drop_file(ev):
        for u in ev.mimeData().urls():
            f = u.toLocalFile()
            if f.lower().endswith((".dxf", ".stanta")):
                return f
        return None

    def dragEnterEvent(self, ev):
        if self._drop_file(ev):
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        f = self._drop_file(ev)
        if f:
            ev.acceptProposedAction()
            self.load_file(f)

    # ================================================================ variantele de asezare
    def fill_variants(self):
        r, pc = self.res, self.piece
        if r is None:
            return
        self.lst_var.setEnabled(not r.get("blank"))
        if r.get("blank"):
            self.lst_var.clear()
            self.lst_var.addItem("Presa manuala: se lucreaza cu semifabricate, nu cu banda.")
            self._var_key = None
            return
        key = (id(pc), r["a"], r["b"], r["kw"])
        if key != self._var_key:
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                self.variants = sc.strip_variants(pc, r["a"], r["b"], r["kw"])
            finally:
                QApplication.restoreOverrideCursor()
            self._var_key = key
            self.lst_var.clear()
            s, rho = r["prm"]["s"], r["prm"].get("rho", 7.85)
            for i, L in enumerate(self.variants):
                g = L["p"] * L["B"] * s * rho * 1e-3
                it = QListWidgetItem(QIcon(strip_icon(pc, L, r["b"])),
                                     (f"{fnum(100 * L['eta'], 1)}% folosit" + ("  ★" if i == 0 else "") +
                                      f"\nunghi {fnum(L['ang'])}°, {fnum(g, 1)} g / piesa\n"
                                      f"banda {fnum(L['B'])}, pas {fnum(L['p'])}"))
                it.setToolTip("Cel mai mic consum de tabla" if i == 0 else "Click = foloseste aceasta asezare")
                self.lst_var.addItem(it)
        cur = next((i for i, L in enumerate(self.variants)
                    if abs(L["ang"] - r["ang"]) < 1e-6 or
                    (abs(L["p"] - r["p"]) < 1e-6 and abs(L["B"] - r["B"]) < 1e-6)), -1)
        self.lst_var.setCurrentRow(cur)

    def on_variant(self, it):
        i = self.lst_var.row(it)
        if self._var_key is None or not 0 <= i < len(self.variants):
            return
        self.v["ang"].setText("auto" if i == 0 else fnum(self.variants[i]["ang"]))
        self.manual = None
        self._undo = []
        self.recalc()

    def on_post(self, *_):
        self.cb_presa.setEnabled(self.cb_post.currentIndex() == 1)
        self.recalc(reset=True)

    # ================================================================ desenul: piesa sau banda
    def fit_plan(self):
        self._view_keep = False
        self.draw_plan()

    def draw_plan(self):
        fig = self.cv_plan.fig
        lim = None
        if self._view_keep and fig.axes:
            lim = fig.axes[0].get_xlim(), fig.axes[0].get_ylim()
        fig.clear()
        self._drag, self._sel_art = None, []
        ax = fig.add_axes([0.01, 0.02, 0.98, 0.96])
        if self.piece is None:
            ax.axis("off")
            ax.text(0.5, 0.56, "Trageti aici desenul piesei (DXF)", ha="center", fontsize=17, color="#7b8794",
                    transform=ax.transAxes)
            ax.text(0.5, 0.48, "sau apasati „Deschide desenul” / „Piesa exemplu” din stanga", ha="center",
                    fontsize=10.5, color="#98a3ae", transform=ax.transAxes)
            self.lbl_plan.setText("")
            self.cv_plan.draw_idle()
            return
        if self.stage == 0 or self.res is None:
            self.draw_piece(ax)
        else:
            r = self.res
            sc.draw_plan(ax, r, title=False)
            if r.get("blank"):
                self.lbl_plan.setText(f"Semifabricat {fnum(r['p'])} x {fnum(r['B'])} mm, folosire "
                                      f"{fnum(100 * r['eta'], 1)}%")
            else:
                self.lbl_plan.setText(f"Banda {fnum(r['B'])} mm, pas {fnum(r['p'])} mm, unghi {fnum(r['ang'])}°, "
                                      f"folosire {fnum(100 * r['eta'], 1)}%" +
                                      ("   -   trageti un poanson in alt pas" if self.stage == 2 and not r["comb"]
                                       else ""))
            if self.stage == 2:
                self._draw_selected(ax)
        if lim:
            ax.set_xlim(lim[0])
            ax.set_ylim(lim[1])
        self.cv_plan.draw_idle()

    def draw_piece(self, ax):
        pc = self.piece
        ax.set_aspect("equal")
        ax.axis("off")

        def poly(segs, fc, ec, z):
            ax.add_patch(MPoly(sc.segs_pts(segs), closed=True, fc=fc, ec=ec, lw=1.4, zorder=z))
        poly(pc["outer"], "#cfe0f2", ACC, 2)
        for h in pc["holes"]:
            poly(h, "white", "#1f77b4" if sc.is_circle(h) else "#b0582a", 3)
        for ip in pc.get("inner", []):
            poly(ip["outer"], "#d9efd9", "#2c7a3f", 4)
            for h in ip["holes"]:
                poly(h, "white", "#2c7a3f", 5)
        x0, y0, x1, y1 = sc.segs_bbox(pc["outer"])
        d = max(x1 - x0, y1 - y0)
        kw = dict(arrowprops=dict(arrowstyle="<->", color="#666", lw=0.9))
        ax.annotate("", (x0, y0 - 0.07 * d), (x1, y0 - 0.07 * d), **kw)
        ax.text((x0 + x1) / 2, y0 - 0.085 * d, fnum(x1 - x0), ha="center", va="top", color="#333", fontsize=10)
        ax.annotate("", (x1 + 0.07 * d, y0), (x1 + 0.07 * d, y1), **kw)
        ax.text(x1 + 0.085 * d, (y0 + y1) / 2, fnum(y1 - y0), ha="left", va="center", color="#333", fontsize=10)
        if len(pc["holes"]) <= 14:
            for h in pc["holes"]:
                if sc.is_circle(h):
                    q = sc.segs_bbox(h)
                    ax.text((q[0] + q[2]) / 2, (q[1] + q[3]) / 2, f"Ø{fnum(q[2] - q[0])}", ha="center", va="center",
                            fontsize=8.5, color="#1f5fa8", zorder=6)
        ax.set_xlim(x0 - 0.12 * d, x1 + 0.2 * d)
        ax.set_ylim(y0 - 0.18 * d, y1 + 0.08 * d)
        self.lbl_plan.setText(f"{self.name}: {fnum(x1 - x0)} x {fnum(y1 - y0)} mm")

    def _op_pts(self, o, x=None):
        r = self.res
        x = (o["step"] - 1) * r["p"] if x is None else x
        pts = sc.segs_pts(sc.segs_xform(o["punch"] if o["kind"] == "cutit" else o["cut"], 0, x, 0))
        return [(q[0], min(q[1], r["B"])) for q in pts] if o["kind"] == "cutit" else pts

    def mark_selected(self):
        """Doar marcajul operatiei alese, fara redesenarea benzii."""
        if self.stage != 2 or self.res is None or not self.cv_plan.fig.axes:
            return
        for a in self._sel_art:
            a.remove()
        self._sel_art = []
        self._draw_selected(self.cv_plan.fig.axes[0])
        self.cv_plan.draw_idle()

    def _draw_selected(self, ax):
        oid = self.sel_id()
        if not oid:
            return
        ids = self.group_ids(oid)
        for o in self.res["ops"]:
            if o["id"] in ids:
                self._sel_art.append(ax.add_patch(MPoly(self._op_pts(o), closed=True, fc="#ffd400", ec="#e05a00",
                                                        lw=2.0, alpha=0.8, zorder=8)))

    # ================================================================ mouse-ul pe banda
    def op_at(self, x, y):
        """Operatia taiata chiar in pasul de sub mouse (cea mai mica, daca sunt mai multe)."""
        from shapely.geometry import Polygon, Point
        if self._hit is None or self._hit[0] is not self.res:
            self._hit = (self.res, sorted(((Polygon(self._op_pts(o)), o) for o in self.res["ops"]),
                                          key=lambda t: t[0].area))
        q = Point(x, y)
        return next((o for P, o in self._hit[1] if P.contains(q)), None)

    def step_at(self, x):
        r = self.res
        return max(1, min(r["nst"] + 1, sc.MAX_STEPS, int(round(x / r["p"])) + 1))

    def plan_scroll(self, ev):
        if ev.inaxes is None or self.piece is None or self._drag:
            return
        ax, k = ev.inaxes, 0.85 if ev.button == "up" else 1 / 0.85
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        ax.set_xlim(ev.xdata + (x0 - ev.xdata) * k, ev.xdata + (x1 - ev.xdata) * k)
        ax.set_ylim(ev.ydata + (y0 - ev.ydata) * k, ev.ydata + (y1 - ev.ydata) * k)
        self._view_keep = True
        self.cv_plan.draw_idle()

    def plan_press(self, ev):
        if ev.inaxes is None or self.piece is None:
            return
        if ev.button in (2, 3):
            self._drag = dict(pan=True, x=ev.xdata, y=ev.ydata)
            return
        if ev.button != 1 or self.stage != 2 or self.res is None:
            return
        o = self.op_at(ev.xdata, ev.ydata)
        if o is None:
            self.tbl.clearSelection()
            self.mark_selected()
            return
        self.select_id(o["id"])
        self.mark_selected()
        if self.res["comb"]:
            self.status("Stanta combinata: toate operatiile sunt la aceeasi cursa.")
            return
        self._drag = dict(pan=False, op=o, ids=self.group_ids(o["id"]), x=ev.xdata, y=ev.ydata, px=ev.x, k=o["step"],
                          on=False, chk={})

    def _drag_start(self, ax):
        """Fundalul se pastreaza, iar peste el se deseneaza doar ce se misca (rapid si la tole mari)."""
        d, r = self._drag, self.res
        self.cv_plan.draw()
        d["bg"] = self.cv_plan.copy_from_bbox(ax.bbox)
        d["tr"] = Affine2D()
        d["ghost"] = [ax.add_patch(MPoly(self._op_pts(q), closed=True, fc="#ffd400", ec="#e05a00", lw=1.8, alpha=0.75,
                                         zorder=11, animated=True, transform=d["tr"] + ax.transData))
                      for q in r["ops"] if q["id"] in d["ids"]]
        d["col"] = ax.add_patch(Rectangle((0, -2), r["p"], r["B"] + 4, lw=2, zorder=10, animated=True, alpha=0.25))
        d["txt"] = ax.text(0, 0, "", ha="center", va="top", fontsize=9.5, fontweight="bold", zorder=12, animated=True,
                           bbox=dict(boxstyle="round,pad=0.35", fc="white", ec="#777"))
        d["on"] = True

    def plan_motion(self, ev):
        d = self._drag
        if not d or ev.inaxes is None:
            if not d and ev.inaxes is not None and self.stage == 2 and self.res:
                hit = self.op_at(ev.xdata, ev.ydata) is not None
                self.cv_plan.setCursor(Qt.OpenHandCursor if hit else Qt.ArrowCursor)
            return
        ax, r = ev.inaxes, self.res
        if d["pan"]:
            dx, dy = d["x"] - ev.xdata, d["y"] - ev.ydata
            ax.set_xlim(*(q + dx for q in ax.get_xlim()))
            ax.set_ylim(*(q + dy for q in ax.get_ylim()))
            self._view_keep = True
            self.cv_plan.draw_idle()
            return
        if not d["on"]:
            if abs(ev.x - d["px"]) < 6:
                return
            self._drag_start(ax)
        k = max(1, min(self.step_at(ev.xdata), sc.MAX_STEPS))
        d["k"] = k
        if k not in d["chk"]:
            d["chk"][k] = self.check_move(d["op"]["id"], k)
        lvl, why = d["chk"][k]
        c = {"ok": "#2ca02c", "warn": "#e08a00", "bad": "#d02020"}[lvl]
        d["tr"].clear().translate(ev.xdata - d["x"], 0)
        d["col"].set_x((k - 1.5) * r["p"])
        d["col"].set_color(c)
        d["txt"].set_text(f"Pas {k}" + (f": {why}" if why else ""))
        d["txt"].set_color(c)
        x0, x1 = sorted(ax.get_xlim())
        d["txt"].set_position((min(max((k - 1) * r["p"], x0 + 0.2 * (x1 - x0)), x1 - 0.2 * (x1 - x0)), r["B"] + 6))
        self.cv_plan.restore_region(d["bg"])
        for a in [d["col"]] + d["ghost"] + [d["txt"]]:
            ax.draw_artist(a)
        self.cv_plan.blit(ax.bbox)

    def plan_release(self, ev):
        d, self._drag = self._drag, None
        if not d or d["pan"] or not d["on"]:
            return
        oid, k = d["op"]["id"], d["k"]
        lvl, why = d["chk"].get(k, ("ok", ""))
        if k == d["op"]["step"] or lvl == "bad":
            self.draw_plan()
            if lvl == "bad" and k != d["op"]["step"]:
                self.status("Nu s-a mutat: " + why)
            return
        self.move_to(oid, k)

    # ================================================================ mutarea operatiilor
    def moved_steps(self, oid, k):
        """Pasii dupa mutarea operatiei (cu grupul ei) in pasul k; decuparea ramane dupa toate celelalte."""
        return pasi.moved_steps(self.res["ops"], self.group_ids(oid), oid, k, sc.MAX_STEPS)

    def check_move(self, oid, k):
        """(ok / warn / bad, motivul) pentru mutarea operatiei in pasul k."""
        ops = self.res["ops"]
        o = next(q for q in ops if q["id"] == oid)
        if k == o["step"]:
            return "ok", ""
        st = self.moved_steps(oid, k)
        why = pasi.order_error(ops, st, oid)
        if why:
            return "bad", why
        new = [dict(q, step=st[q["id"]]) for q in ops]
        thin = [t for t in sc._min_dist(new, self.res["p"]) if t[2] < self.res["dmin"] - 1e-6]
        if thin:
            return "warn", f"perete subtire in placa ({fnum(min(t[2] for t in thin))} mm)"
        return "ok", "se poate"

    def move_to(self, oid, k):
        self._undo.append(dict(self.manual) if self.manual else None)
        self.manual = self.moved_steps(oid, k)
        self.recalc()
        self.select_id(oid)
        self.mark_selected()
        self.refresh_state()

    def move(self, d):
        if self.res is None:
            return
        if self.res.get("comb"):
            QMessageBox.information(self, "Stanta", "Stanta combinata (un pas): toate operatiile sunt la aceeasi cursa.")
            return
        oid = self.sel_id()
        if oid is None:
            QMessageBox.information(self, "Stanta", "Alegeti o operatie de pe banda sau din tabel.")
            return
        st = next(o["step"] for o in self.res["ops"] if o["id"] == oid)
        k = min(sc.MAX_STEPS, max(1, st + d))
        if k != st:
            self.move_to(oid, k)

    def undo_move(self):
        if self._undo:
            self.manual = self._undo.pop()
            self.recalc()
            self.refresh_state()

    def auto(self):
        if self.manual:
            self._undo.append(dict(self.manual))
        self.manual = None
        self.recalc(force=True)

    # ================================================================ lista desenelor
    def on_draw_row(self, i):
        if i >= 0 and self.res is not None and self.stage == 4:
            if self.tabs.currentIndex() != T_DRAW:
                self.tabs.setCurrentIndex(T_DRAW)
            else:
                self.show_drawing()
