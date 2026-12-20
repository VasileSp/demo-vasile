"""Stanta Studio - fereastra principala (PySide6 + pyvistaqt + matplotlib)."""
import os
import sys
import math
import time
import traceback

from PySide6.QtCore import Qt, QTimer, QSize, QThread, Signal
from PySide6.QtGui import QAction, QFont, QColor, QIcon, QPalette, QKeySequence
from PySide6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout,
                               QGroupBox, QLabel, QLineEdit, QComboBox, QCheckBox, QPushButton, QTabWidget,
                               QTableWidget, QTableWidgetItem, QHeaderView, QSplitter, QScrollArea, QFileDialog,
                               QMessageBox, QDialog, QDialogButtonBox, QTextBrowser, QListWidget, QListWidgetItem,
                               QSlider, QDoubleSpinBox, QSpinBox, QAbstractItemView, QToolBar, QStatusBar, QFrame,
                               QSizePolicy, QProgressDialog)

import matplotlib
matplotlib.use("QtAgg")
from matplotlib.figure import Figure                                         # noqa: E402
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT   # noqa: E402

import stanta_calc as sc                                                    # noqa: E402
import geom                                                                 # noqa: E402
import tole                                                                 # noqa: E402
import crestare                                                             # noqa: E402
import stanta_studio as app_mod                                             # noqa: E402

ACC = "#1f5fa8"
STYLE = f"""
QMainWindow, QWidget {{ font-family: 'Segoe UI'; font-size: 9pt; }}
QGroupBox {{ font-weight: 600; border: 1px solid #c9d2dc; border-radius: 6px; margin-top: 10px; padding: 6px 6px 4px 6px;
            background: #fbfcfd; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 8px; padding: 0 4px; color: {ACC}; }}
QPushButton {{ padding: 4px 10px; border: 1px solid #b7c3cf; border-radius: 4px; background: #f3f6f9; }}
QPushButton:hover {{ background: #e3ecf6; border-color: {ACC}; }}
QPushButton#big {{ background: {ACC}; color: white; font-weight: 600; font-size: 10pt; padding: 7px; border: none; }}
QPushButton#big:hover {{ background: #2a74c7; }}
QTabWidget::pane {{ border: 1px solid #c9d2dc; top: -1px; }}
QTabBar::tab {{ padding: 6px 14px; border: 1px solid #c9d2dc; border-bottom: none; background: #eef2f6;
               border-top-left-radius: 5px; border-top-right-radius: 5px; margin-right: 2px; }}
QTabBar::tab:selected {{ background: white; color: {ACC}; font-weight: 600; }}
QHeaderView::section {{ background: #e9eef4; padding: 4px; border: none; border-right: 1px solid #d4dbe3;
                        font-weight: 600; }}
QTableWidget {{ gridline-color: #e1e6ec; selection-background-color: #cfe2f7; selection-color: black; }}
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox {{ padding: 2px 4px; border: 1px solid #b7c3cf; border-radius: 3px;
                                                 background: white; }}
QLineEdit:read-only {{ background: #eef1f4; color: #555; }}
QToolBar {{ background: #20354d; spacing: 4px; padding: 3px; border: none; }}
QToolBar QToolButton {{ color: white; padding: 4px 8px; border-radius: 3px; }}
QToolBar QToolButton:hover {{ background: #30506f; }}
QLabel#head {{ font-size: 13pt; font-weight: 700; color: white; padding: 0 10px; }}
"""


def fnum(v, d=2):
    return sc.fnum(v, d)


class Canvas(FigureCanvasQTAgg):
    def __init__(self, w=8, h=4):
        self.fig = Figure(figsize=(w, h), facecolor="white")
        super().__init__(self.fig)


# ============================================================ dialoguri
class DbDialog(QDialog):
    """Alegerea unui desen din baza DXF Manager."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Desen din baza de desene (DXF Manager)")
        self.resize(640, 520)
        self.path = None
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.cb = QComboBox()
        self.cb.addItems(app_mod.db_candidates())
        b = QPushButton("Alta baza...")
        b.clicked.connect(self.other)
        h.addWidget(QLabel("Baza:"))
        h.addWidget(self.cb, 1)
        h.addWidget(b)
        v.addLayout(h)
        self.q = QLineEdit()
        self.q.setPlaceholderText("cauta dupa cod / denumire")
        v.addWidget(self.q)
        self.t = QTableWidget(0, 2)
        self.t.setHorizontalHeaderLabels(["Cod", "Denumire"])
        self.t.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.t.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.t.doubleClicked.connect(self.accept)
        v.addWidget(self.t, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.rows = []
        self.cb.currentIndexChanged.connect(self.load)
        self.q.textChanged.connect(self.fill)
        self.load()

    def other(self):
        f, _ = QFileDialog.getOpenFileName(self, "Baza de desene", "", "desene.db (*.db)")
        if f:
            self.cb.addItem(f)
            self.cb.setCurrentIndex(self.cb.count() - 1)

    def load(self, *_):
        try:
            self.rows = app_mod.db_rows(self.cb.currentText()) if self.cb.currentText() else []
        except Exception as ex:
            self.rows = []
            QMessageBox.warning(self, "Baza", str(ex))
        self.fill()

    def fill(self, *_):
        q = self.q.text().lower()
        rr = [r for r in self.rows if q in (r[0] + " " + r[1]).lower()]
        self.t.setRowCount(len(rr))
        for i, r in enumerate(rr):
            for k in (0, 1):
                it = QTableWidgetItem(r[k])
                it.setData(Qt.UserRole, r[2])
                self.t.setItem(i, k, it)

    def accept(self):
        r = self.t.currentRow()
        if r >= 0:
            self.path = self.t.item(r, 0).data(Qt.UserRole)
        super().accept()


class ToleDialog(QDialog):
    """Generatorul de tole de motor (stator + rotor) cu previzualizare."""
    FIELDS = [("De", "Diametru exterior stator De [mm]"), ("Di", "Diametru alezaj stator Di [mm]"),
              ("Z1", "Numar crestaturi stator Z1"), ("b0", "Deschiderea crestaturii b0 [mm]"),
              ("h0", "Inaltimea buzei h0 [mm]"), ("h1", "Inaltimea penei h1 [mm]"),
              ("b1", "Latimea sus b1 [mm]"), ("b2", "Latimea jos (fund rotund) b2 [mm]"),
              ("hs", "Adancimea crestaturii hs [mm]"), ("nmark", "Crestaturi sudura pe exterior (0 = fara)"),
              ("rmark", "Raza crestaturii de sudura [mm]"), ("nhole", "Gauri de prindere (0 = fara)"),
              ("dhole", "Diametrul gaurilor [mm]"), ("pcd", "Cercul gaurilor [mm]"),
              ("delta", "Intrefier delta [mm]"), ("Z2", "Numar crestaturi rotor Z2"),
              ("b0r", "Deschidere crestatura rotor b0r (0 = inchisa)"), ("h0r", "Buza rotor h0r [mm]"),
              ("hb", "Puntea crestaturii inchise hb [mm]"), ("d1", "Para: Ø sus d1 [mm]"),
              ("d2", "Para: Ø jos d2 [mm]"), ("hr", "Para: distanta intre centre hr [mm]"),
              ("Dax", "Diametrul axului [mm]"), ("bk", "Pana: latime b [mm] (0 = fara)"),
              ("tk", "Pana: adancime in butuc t2 [mm]")]
    INT = {"Z1", "Z2", "nmark", "nhole"}

    def __init__(self, parent, p=None):
        super().__init__(parent)
        self.setWindowTitle("Generator tole motor (stator + rotor)")
        self.resize(1150, 760)
        self.p = dict(tole.stator_default(), **(p or {}))
        self.doc = None
        h = QHBoxLayout(self)
        left = QWidget()
        f = QGridLayout(left)
        self.e = {}
        for i, (k, t) in enumerate(self.FIELDS):
            col = 0 if i < 14 else 2
            row = i if i < 14 else i - 14
            f.addWidget(QLabel(t), row, col)
            e = QLineEdit(fnum(self.p[k], 3))
            e.setMaximumWidth(80)
            e.editingFinished.connect(self.preview)
            f.addWidget(e, row, col + 1)
            self.e[k] = e
        self.rot = QCheckBox("Rotor in alezaj (aceeasi banda: stanta stator + rotor)")
        self.rot.setChecked(bool(self.p["rot"]))
        self.rot.toggled.connect(self.preview)
        f.addWidget(self.rot, 14, 0, 1, 4)
        self.info = QTextBrowser()
        self.info.setMaximumHeight(150)
        f.addWidget(self.info, 15, 0, 1, 4)
        bb = QDialogButtonBox()
        b1 = bb.addButton("Foloseste in stanta", QDialogButtonBox.AcceptRole)
        b2 = bb.addButton("Salveaza DXF produs...", QDialogButtonBox.ActionRole)
        bb.addButton("Renunta", QDialogButtonBox.RejectRole)
        b2.clicked.connect(self.save)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addWidget(bb, 16, 0, 1, 4)
        h.addWidget(left)
        self.cv = Canvas(6, 6)
        h.addWidget(self.cv, 1)
        self.preview()

    def params(self):
        p = dict(self.p)
        for k, e in self.e.items():
            v = sc.pnum(e.text(), k)
            p[k] = int(round(v)) if k in self.INT else v
        p["rot"] = self.rot.isChecked()
        return p

    def preview(self, *_):
        try:
            self.p = self.params()
            self.doc = tole.stator_doc(self.p)
            pc = sc.piece_from_doc(self.doc)
        except Exception as ex:
            self.doc = None
            self.info.setHtml(f"<b style='color:#b00'>{ex}</b>")
            return
        ax = self.cv.fig.gca()
        ax.clear()
        ax.set_aspect("equal")
        ax.axis("off")
        for sg in [pc["outer"]] + pc["holes"]:
            xs, ys = zip(*sc.segs_pts(sg, 1.0))
            ax.fill(xs + xs[:1], ys + ys[:1], fc="#9fb7cc" if sg is pc["outer"] else "white", ec="#123", lw=0.6)
        for ip in pc["inner"]:
            for sg in [ip["outer"]] + ip["holes"]:
                xs, ys = zip(*sc.segs_pts(sg, 1.0))
                ax.fill(xs, ys, fc="#bcd8a8" if sg is ip["outer"] else "white", ec="#123", lw=0.6)
        self.cv.fig.tight_layout()
        self.cv.draw_idle()
        rows = tole.stator_info(self.p)
        self.info.setHtml("<table cellpadding=2>" + "".join(f"<tr><td>{a}</td><td><b>{b}</b></td></tr>" for a, b in rows)
                          + "</table>")

    def save(self):
        if self.doc is None:
            return
        f, _ = QFileDialog.getSaveFileName(self, "Desenul de produs", "tola.dxf", "DXF (*.dxf)")
        if f:
            self.doc.saveas(f)


class EIDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("Tola de transformator E / I (fara deseu)")
        self.resize(820, 560)
        self.doc = None
        h = QHBoxLayout(self)
        f = QFormLayout()
        self.size = QComboBox()
        self.size.addItems([f"EI {x}" for x in tole.EI_SIZES])
        self.size.setCurrentText("EI 96")
        self.piece = QComboBox()
        self.piece.addItems(["E", "I"])
        self.dh = QLineEdit("0")
        f.addRow("Marimea (latimea E) ", self.size)
        f.addRow("Piesa", self.piece)
        f.addRow("Gauri de prindere Ø (0 = fara)", self.dh)
        lab = QLabel("E = 3a x 2a cu doua ferestre a/2 x 1,5a, I = 3a x a/2 (a = latimea / 3).\n"
                     "La tola E ferestrele se taie ca CRESTATURI pe infasuratoarea convexa (bifa se pune automat).")
        lab.setWordWrap(True)
        f.addRow(lab)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        w = QWidget()
        w.setLayout(f)
        h.addWidget(w)
        self.cv = Canvas(5, 5)
        h.addWidget(self.cv, 1)
        for x in (self.size.currentIndexChanged, self.piece.currentIndexChanged):
            x.connect(self.preview)
        self.dh.editingFinished.connect(self.preview)
        self.preview()

    def params(self):
        return dict(A=float(self.size.currentText().split()[1]), piece=self.piece.currentText(),
                    dhole=sc.pnum(self.dh.text(), "Ø"))

    def preview(self, *_):
        try:
            self.doc = tole.ei_doc(self.params())
            pc = sc.piece_from_doc(self.doc)
        except Exception as ex:
            self.doc = None
            QMessageBox.warning(self, "Tola EI", str(ex))
            return
        ax = self.cv.fig.gca()
        ax.clear()
        ax.set_aspect("equal")
        ax.axis("off")
        for sg in [pc["outer"]] + pc["holes"]:
            xs, ys = zip(*sc.segs_pts(sg, 2.0))
            ax.fill(xs, ys, fc="#9fb7cc" if sg is pc["outer"] else "white", ec="#123", lw=0.8)
        self.cv.draw_idle()


class NotchDialog(QDialog):
    """Crestare cu divizare unghiulara: un poanson, tola se roteste cu 360/Z."""

    def __init__(self, parent, piece, s, tau):
        super().__init__(parent)
        self.setWindowTitle("Crestare cu divizare unghiulara (presa de crestat)")
        self.resize(1100, 720)
        self.piece, self.s, self.tau = piece, s, tau
        v = QVBoxLayout(self)
        h = QHBoxLayout()
        self.cb = QComboBox()
        self.spm = QSpinBox()
        self.spm.setRange(20, 2000)
        self.spm.setValue(300)
        h.addWidget(QLabel("Contur:"))
        h.addWidget(self.cb, 1)
        h.addWidget(QLabel("Curse / min:"))
        h.addWidget(self.spm)
        self.bp = QPushButton("Porneste")
        self.bp.clicked.connect(self.toggle)
        h.addWidget(self.bp)
        v.addLayout(h)
        sp = QSplitter()
        self.txt = QTextBrowser()
        sp.addWidget(self.txt)
        self.cv = Canvas(6, 6)
        sp.addWidget(self.cv)
        sp.setSizes([380, 700])
        v.addWidget(sp, 1)
        self.items = []
        self.k, self.ph = 0, 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.cb.currentIndexChanged.connect(self.show_item)
        self.spm.valueChanged.connect(self.calc)
        self.calc()

    def calc(self, *_):
        cur = self.cb.currentIndex()
        self.items = crestare.analiza(self.piece, self.s, self.tau, self.spm.value())
        self.cb.blockSignals(True)
        self.cb.clear()
        self.cb.addItems([q["name"] for q in self.items])
        self.cb.setCurrentIndex(max(0, cur))
        self.cb.blockSignals(False)
        if not self.items:
            self.txt.setHtml("<b>Piesa nu are contururi cu crestaturi pe un cerc de baza.</b>")
            return
        self.show_item()

    def show_item(self, *_):
        if not self.items:
            return
        q = self.items[self.cb.currentIndex()]
        rows = [("Numar de crestaturi Z", str(q["Z"])),
                ("Unghiul de divizare", fnum(q["ang"], 4) + " grade" + ("" if q["uniform"] else " (NEUNIFORM!)")),
                ("Cercul de baza", "Ø" + fnum(2 * q["R"], 3)),
                ("Lungimea taiata pe cursa", fnum(q["L"]) + " mm"),
                ("Forta de taiere pe cursa", fnum(q["F"] / 1000, 2) + " kN"),
                ("Presa recomandata 1,3 (F + Fe)", fnum(q["Fp"] / 1000, 1) + " kN"),
                ("Timp pe tola", fnum(q["t"], 1) + f" s la {q['spm']} curse/min"),
                ("Tole pe ora", fnum(3600 / q["t"], 0))]
        self.txt.setHtml("<h3>" + q["name"] + "</h3><table cellpadding=3>" +
                         "".join(f"<tr><td>{a}</td><td><b>{b}</b></td></tr>" for a, b in rows) + "</table>"
                         "<p>Semifabricatul rotund (cu " + ("exteriorul" if q["ext"] else "alezajul") +
                         " deja taiat) se prinde pe masa divizoare; la fiecare cursa poansonul taie o crestatura, "
                         "apoi masa se roteste cu unghiul de divizare.</p>")
        self.k, self.ph = 0, 0.0
        self.draw()

    def draw(self):
        q = self.items[self.cb.currentIndex()]
        down = 0.45 <= self.ph < 0.7
        body, punch, _rot = crestare.frame_geom(q, self.k, self.ph >= 0.6)
        ax = self.cv.fig.gca()
        ax.clear()
        ax.set_aspect("equal")
        ax.axis("off")
        patch = sc._geom_patch
        ax.add_patch(patch(body, fc="#c8ccd2", ec="#444", lw=0.6))
        lift = 0.0 if down else (q["R"] * 0.12) * (1 - abs(math.cos(math.pi * self.ph)))
        from shapely import affinity
        ax.add_patch(patch(affinity.translate(punch, 0, lift), fc="#e0a63a" if not down else "#e8452c", ec="#7a5a10",
                           lw=0.8, alpha=0.9))
        R = q["R"]
        lim = R * 1.7 if not q["ext"] else R * 1.15
        ax.set_xlim(-lim, lim)
        ax.set_ylim(-lim, lim)
        ax.set_title(f"Crestatura {min(self.k + 1, q['Z'])} / {q['Z']}  -  rotire {fnum(q['ang'], 3)} grade pe cursa",
                     fontsize=10)
        self.cv.draw_idle()

    def toggle(self):
        if self.timer.isActive():
            self.timer.stop()
            self.bp.setText("Porneste")
        else:
            if self.items and self.k >= self.items[self.cb.currentIndex()]["Z"] - 1 and self.ph >= 0.99:
                self.k, self.ph = 0, 0.0
            self.timer.start(40)
            self.bp.setText("Opreste")

    def tick(self):
        if not self.items:
            return
        q = self.items[self.cb.currentIndex()]
        self.ph += 0.12
        if self.ph >= 1.0:
            if self.k >= q["Z"] - 1:
                self.ph = 1.0
                self.timer.stop()
                self.bp.setText("Porneste")
            else:
                self.ph = 0.0
                self.k += 1
        self.draw()

    def closeEvent(self, ev):
        self.timer.stop()
        super().closeEvent(ev)


class _FcWorker(QThread):
    """Genereaza proiectul FreeCAD in fundal (FreeCAD ruleaza ca proces separat, minimizat)."""
    msg = Signal(str)
    fin = Signal(object, str)

    def __init__(self, res, folder, name):
        super().__init__()
        self.res, self.folder, self.name = res, folder, name

    def run(self):
        import freecad_proiect as fp
        try:
            out = fp.generate(self.res, self.folder, self.name, log=self.msg.emit)
            self.fin.emit(out, "")
        except Exception as ex:
            self.fin.emit(None, f"{ex}\n\n{traceback.format_exc()}")


# ============================================================ fereastra principala
class Main(QMainWindow):
    def __init__(self, with3d=True):
        super().__init__()
        self.setWindowTitle(f"{app_mod.TITLU} {app_mod.VERSIUNE} - proiectarea si simularea stantelor")
        self.resize(1560, 960)
        self.piece, self.name, self.res, self.manual, self.path = None, "piesa", None, None, None
        self.with3d = with3d
        self.sim = dict(n=1, u=0.0, run=False, cache={}, built=False)
        self._busy = False
        self.build_menu()
        self.build_ui()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.sim_tick)
        self.status("Deschideti desenul de produs (DXF), generati o tola sau incercati exemplul.")

    # ---------------------------------------------------------------- meniu
    def build_menu(self):
        mb = self.menuBar()
        acts = {}

        def act(menu, text, fn, key=None):
            a = QAction(text, self)
            a.triggered.connect(fn)
            if key:
                a.setShortcut(QKeySequence(key))
            menu.addAction(a)
            acts[text] = a
            return a
        m = mb.addMenu("&Fisier")
        act(m, "Deschide desen de produs (DXF)...", self.open_dxf, "Ctrl+O")
        act(m, "Din baza de desene (DXF Manager)...", self.open_db)
        act(m, "Piesa exemplu", self.load_demo)
        m.addSeparator()
        act(m, "Deschide proiect .stanta...", self.open_project)
        act(m, "Salveaza proiect .stanta...", self.save_project, "Ctrl+S")
        m.addSeparator()
        act(m, "Export DXF + fisa PDF...", self.export, "Ctrl+E")
        act(m, "Proiect FreeCAD (3D + desene de executie)...", self.export_freecad, "Ctrl+F")
        act(m, "Instaleaza workbench-ul Stante in FreeCAD", self.install_workbench)
        m.addSeparator()
        act(m, "Iesire", self.close)
        m = mb.addMenu("&Tole")
        act(m, "Tola motor (stator + rotor)...", self.gen_tole)
        act(m, "Tola transformator E / I...", self.gen_ei)
        act(m, "Crestare cu divizare unghiulara...", self.open_notch)
        m = mb.addMenu("&Ajutor")
        act(m, "Manual PDF", self.open_manual, "F1")
        act(m, "Despre", self.about)
        tb = QToolBar("Principal")
        tb.setIconSize(QSize(16, 16))
        tb.setMovable(False)
        self.addToolBar(tb)
        h = QLabel("⚒  STANTA STUDIO")
        h.setObjectName("head")
        tb.addWidget(h)
        for t, fn in (("📂 Desen DXF", self.open_dxf), ("🗄 Din baza", self.open_db), ("⚙ Tole motor", self.gen_tole),
                      ("▭ Tola E/I", self.gen_ei), ("💾 Proiect", self.save_project),
                      ("📤 Export DXF + PDF", self.export), ("🧊 Proiect FreeCAD", self.export_freecad),
                      ("↻ Crestare divizare", self.open_notch),
                      ("❔ Manual", self.open_manual)):
            a = QAction(t, self)
            a.triggered.connect(fn)
            tb.addAction(a)

    # ---------------------------------------------------------------- interfata
    def build_ui(self):
        split = QSplitter(Qt.Horizontal)
        self.setCentralWidget(split)
        # ---- stanga: parametri
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setMinimumWidth(370)
        sa.setMaximumWidth(460)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        lw = QWidget()
        lv = QVBoxLayout(lw)
        g = QGroupBox("1. Desenul de produs")
        gv = QVBoxLayout(g)
        self.lbl_piece = QLabel("Nicio piesa.")
        self.lbl_piece.setWordWrap(True)
        gv.addWidget(self.lbl_piece)
        self.lbl_rec = QLabel("")
        self.lbl_rec.setWordWrap(True)
        self.lbl_rec.setStyleSheet("color:#1d5e2a;")
        gv.addWidget(self.lbl_rec)
        hb = QHBoxLayout()
        for t, fn in (("Desen DXF...", self.open_dxf), ("Din baza...", self.open_db), ("Exemplu", self.load_demo)):
            b = QPushButton(t)
            b.clicked.connect(fn)
            hb.addWidget(b)
        gv.addLayout(hb)
        hb = QHBoxLayout()
        for t, fn in (("Tola motor...", self.gen_tole), ("Tola E / I...", self.gen_ei)):
            b = QPushButton(t)
            b.clicked.connect(fn)
            hb.addWidget(b)
        gv.addLayout(hb)
        lv.addWidget(g)
        self.v = {}
        pr = sc.params_default()
        g = QGroupBox("2. Material si grosime")
        f = QFormLayout(g)
        self.cb_mat = QComboBox()
        self.cb_mat.addItems([m[0] for m in sc.MATERIALE] + [sc.ALT_MATERIAL])
        self.cb_mat.currentIndexChanged.connect(self.on_mat)
        f.addRow(self.cb_mat)
        self.v["tau"] = self._edit(f, "tau_f [N/mm2]", fnum(pr["tau"]))
        self.v["tau"].setReadOnly(True)
        self.v["s"] = self._edit(f, "Grosime s [mm]", fnum(pr["s"]))
        self.v["zp"] = self._edit(f, "Joc total [% din s] (auto = material)", "auto")
        self.v["zp"].setToolTip("Jocul TOTAL (pe ambele parti) in procente din grosimea tablei. auto = valoarea "
                                "materialului din lista (ex. tabla electrotehnica 10%: s 0,5 -> z 0,05, 0,025 pe parte).")
        self.v["ke"] = self._edit(f, "Extragere ke (0,02 - 0,12)", fnum(pr["ke"], 3))
        lv.addWidget(g)
        g = QGroupBox("3. Banda si pasi (auto = calculat)")
        f = QFormLayout(g)
        self.v["a"] = self._edit(f, "Punte intre piese a [mm]", "auto")
        self.v["b"] = self._edit(f, "Punte laterala b [mm]", "auto")
        self.v["ang"] = self._edit(f, "Unghi piesa [grade]", "auto")
        self.ck_knife = QCheckBox("Cutit de pas, latime [mm]")
        self.ck_knife.setChecked(True)
        self.v["kw"] = QLineEdit("auto")
        self.v["kw"].editingFinished.connect(self.recalc)
        self.ck_knife.toggled.connect(self.recalc)
        f.addRow(self.ck_knife, self.v["kw"])
        self.ck_pil = QCheckBox("Piloti (in gauri sau in deseu)")
        self.ck_pil.setChecked(True)
        self.ck_pil.toggled.connect(self.recalc)
        f.addRow(self.ck_pil)
        self.v["dmin"] = self._edit(f, "Perete minim in placa [mm]", "auto")
        self.cb_post = QComboBox()
        self.cb_post.addItems(["auto (cat mai putine)"] + [str(k) for k in range(1, sc.MAX_STEPS + 1)])
        self.cb_post.currentIndexChanged.connect(lambda *_: self.recalc(reset=True))
        f.addRow("Posturi (1 = combinata)", self.cb_post)
        self.cb_presa = QComboBox()
        self.cb_presa.addItems(sc.PRESE)
        self.cb_presa.currentIndexChanged.connect(self.recalc)
        f.addRow("Presa (1 post)", self.cb_presa)
        self.v["Fnom"] = self._edit(f, "Forta nominala presa [kN]", "")
        self.ck_crest = QCheckBox("Crestaturi separate (tole: cerc + crestaturi)")
        self.ck_crest.setChecked(True)
        self.ck_crest.toggled.connect(lambda *_: self.recalc(reset=True))
        f.addRow(self.ck_crest)
        self.ck_hull = QCheckBox("Crestaturi si pe contur necircular (ferestre E)")
        self.ck_hull.toggled.connect(lambda *_: self.recalc(reset=True))
        f.addRow(self.ck_hull)
        lv.addWidget(g)
        g = QGroupBox("4. Constructie (prindere cu bride)")
        f = QFormLayout(g)
        self.cb_col = QComboBox()
        self.cb_col.addItems([c[1] for c in sc.COLOANE])
        self.cb_col.currentIndexChanged.connect(self.recalc)
        f.addRow("Coloane", self.cb_col)
        self.v["Hd"] = self._edit(f, "Placa taietoare / matrita [mm]", fnum(sc.HD_PRACTIC))
        self.v["Hd"].setToolTip("Grosimea placilor active. Uzual 30 mm; auto = calcul cbrt(0,1 F) din seria standard.")
        self.v["lseg"] = self._edit(f, "Segment placa activa max [mm]", fnum(sc.LSEG))
        self.v["lseg"].setToolTip("Placa taietoare mai lunga se imparte in segmente calite (fiecare prins si centrat "
                                  "separat); imbinarile trec numai prin material plin.")
        self.v["h"] = self._edit(f, "Latime de taiere h [mm]", "auto")
        self.v["alfa"] = self._edit(f, "Unghi degajare alfa [grade]", "auto")
        lv.addWidget(g)
        b = QPushButton("Calculeaza stanta")
        b.setObjectName("big")
        b.clicked.connect(lambda: self.recalc(force=True))
        lv.addWidget(b)
        self.res_lbl = QLabel("")
        self.res_lbl.setWordWrap(True)
        self.res_lbl.setTextFormat(Qt.RichText)
        lv.addWidget(self.res_lbl)
        lv.addStretch(1)
        for cb in lw.findChildren(QComboBox):
            cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(10)
        sa.setWidget(lw)
        split.addWidget(sa)
        # ---- dreapta: taburi + tabelul operatiilor
        rs = QSplitter(Qt.Vertical)
        self.tabs = QTabWidget()
        rs.addWidget(self.tabs)
        # tab banda
        w = QWidget()
        vv = QVBoxLayout(w)
        self.cv_plan = Canvas(10, 4)
        vv.addWidget(NavigationToolbar2QT(self.cv_plan, w))
        vv.addWidget(self.cv_plan, 1)
        self.tabs.addTab(w, "Banda si pasii")
        # tab 3D + simulare
        w = QWidget()
        vv = QVBoxLayout(w)
        vv.setContentsMargins(2, 2, 2, 2)
        bar = QHBoxLayout()
        for t, fn in (("Iso", lambda: self.view("iso")), ("Fata", lambda: self.view("xz")),
                      ("Lateral", lambda: self.view("yz")), ("Sus", lambda: self.view("xy"))):
            b = QPushButton(t)
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.ck_tr = QCheckBox("Sus transparent")
        self.ck_tr.setChecked(True)
        self.ck_tr.toggled.connect(self.apply_look)
        bar.addWidget(self.ck_tr)
        self.ck_band = QCheckBox("Banda")
        self.ck_band.setChecked(True)
        self.ck_band.toggled.connect(self.apply_look)
        bar.addWidget(self.ck_band)
        bar.addWidget(QLabel("  Deschidere:"))
        self.sl_open = QSlider(Qt.Horizontal)
        self.sl_open.setRange(0, 100)
        self.sl_open.setValue(60)
        self.sl_open.setMaximumWidth(140)
        self.sl_open.valueChanged.connect(self.on_open)
        bar.addWidget(self.sl_open)
        bar.addSpacing(16)
        for t, fn in (("⏮ De la inceput", self.sim_reset), ("⏭ Cursa", self.sim_step)):
            b = QPushButton(t)
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.b_run = QPushButton("▶ Simulare")
        self.b_run.setStyleSheet(f"font-weight:600; color:{ACC};")
        self.b_run.clicked.connect(self.sim_toggle)
        bar.addWidget(self.b_run)
        bar.addWidget(QLabel("Viteza"))
        self.sl_speed = QSlider(Qt.Horizontal)
        self.sl_speed.setRange(1, 10)
        self.sl_speed.setValue(4)
        self.sl_speed.setMaximumWidth(100)
        bar.addWidget(self.sl_speed)
        bar.addStretch(1)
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
        sp3.setSizes([620, 170])
        vv.addWidget(sp3, 1)
        self.tabs.addTab(w, "Stanta 3D si simulare")
        # tab desene
        w = QWidget()
        vv = QVBoxLayout(w)
        hb = QHBoxLayout()
        hb.addWidget(QLabel("Desenul:"))
        self.cb_draw = QComboBox()
        self.cb_draw.setMinimumWidth(320)
        self.cb_draw.currentIndexChanged.connect(self.show_drawing)
        hb.addWidget(self.cb_draw)
        b = QPushButton("Export DXF + fisa PDF...")
        b.clicked.connect(self.export)
        hb.addWidget(b)
        b = QPushButton("Proiect FreeCAD (3D + desene)...")
        b.setToolTip("Modelul 3D complet al stantei si plansele de executie TechDraw, generate in FreeCAD")
        b.clicked.connect(self.export_freecad)
        hb.addWidget(b)
        hb.addStretch(1)
        vv.addLayout(hb)
        self.cv_draw = Canvas(10, 7)
        vv.addWidget(NavigationToolbar2QT(self.cv_draw, w))
        vv.addWidget(self.cv_draw, 1)
        self.tabs.addTab(w, "Desene de executie")
        # tab fisa
        self.report = QTextBrowser()
        self.tabs.addTab(self.report, "Fisa de calcul")
        self.tabs.currentChanged.connect(self.on_tab)
        # operatii
        ow = QWidget()
        oh = QHBoxLayout(ow)
        oh.setContentsMargins(2, 2, 2, 2)
        self.tbl = QTableWidget(0, 8)
        self.tbl.setHorizontalHeaderLabels(["Id", "Operatie", "Tip", "Contur", "L [mm]", "F [kN]", "Pas", "Dupa"])
        hh = self.tbl.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        for c_, w_ in ((0, 44), (2, 95), (3, 125), (4, 70), (5, 62), (6, 40), (7, 90)):
            self.tbl.setColumnWidth(c_, w_)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tbl.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.itemSelectionChanged.connect(self.on_sel)
        oh.addWidget(self.tbl, 1)
        bv = QVBoxLayout()
        for t, fn in (("◀ Pas - 1", lambda: self.move(-1)), ("Pas + 1 ▶", lambda: self.move(1)),
                      ("✦ Optimizeaza pasii", self.auto)):
            b = QPushButton(t)
            b.clicked.connect(fn)
            bv.addWidget(b)
        self.ck_grp = QCheckBox("Muta tot grupul\n(ex. toate crestaturile)")
        self.ck_grp.setChecked(True)
        bv.addWidget(self.ck_grp)
        bv.addStretch(1)
        oh.addLayout(bv)
        self.msgs = QListWidget()
        self.msgs.setMaximumWidth(430)
        self.msgs.setWordWrap(True)
        oh.addWidget(self.msgs)
        rs.addWidget(ow)
        rs.setSizes([680, 230])
        split.addWidget(rs)
        split.setSizes([360, 1200])
        self.setStatusBar(QStatusBar())

    def _edit(self, form, label, val):
        e = QLineEdit(val)
        e.setMaximumWidth(95)
        e.editingFinished.connect(self.recalc)
        form.addRow(label, e)
        return e

    def status(self, t):
        self.statusBar().showMessage(t)

    # ---------------------------------------------------------------- piesa
    def set_piece(self, pc, name, prm=None, manual=None):
        self.piece, self.name, self.manual = pc, name, manual
        if prm:
            self.set_params(prm)
        x0, y0, x1, y1 = sc.segs_bbox(pc["outer"])
        self.lbl_piece.setText(f"<b>{name}</b>: {fnum(x1 - x0)} x {fnum(y1 - y0)} mm, {len(pc['holes'])} gauri"
                               + (f", {len(pc['inner'])} piesa(e) interioara(e)" if pc.get("inner") else "") +
                               f", arie {fnum(pc['area'], 1)} mm2")
        try:
            self.lbl_rec.setText("Recunoscut: " + app_mod.recognized_summary(pc))
        except Exception:
            self.lbl_rec.setText("")
        self.sim_stop()
        self.recalc(force=True)

    def load_file(self, f):
        try:
            if f.lower().endswith(".stanta"):
                name, pc, prm, man = app_mod.load_project(f)
                self.path = f
                self.set_piece(pc, name, prm, man)
                return
            pc = sc.piece_from_file(f)
        except Exception as ex:
            QMessageBox.critical(self, "Piesa", f"Desenul nu se poate folosi:\n{ex}")
            return
        self.path = None
        self.set_piece(pc, os.path.splitext(os.path.basename(f))[0])

    def open_dxf(self):
        f, _ = QFileDialog.getOpenFileName(self, "Desenul de produs", "", "Desene (*.dxf *.stanta);;Toate (*.*)")
        if f:
            self.load_file(f)

    def open_db(self):
        if not app_mod.db_candidates():
            QMessageBox.information(self, "Baza", "Nu am gasit baza de desene a DXF Manager (desene.db). O puteti "
                                                  "alege din fereastra urmatoare.")
        d = DbDialog(self)
        if d.exec() and d.path:
            self.load_file(d.path)

    def load_demo(self):
        self.set_piece(sc.piece_from_doc(sc.demo_doc()), "exemplu")

    def gen_tole(self):
        d = ToleDialog(self, getattr(self, "_tole_p", None))
        if d.exec() and d.doc is not None:
            self._tole_p = d.p
            pc = sc.piece_from_doc(d.doc)
            self.cb_mat.setCurrentIndex([m[0] for m in sc.MATERIALE].index("Tabla electrotehnica (M400-50)"))
            self.v["s"].setText("0,5")
            self.ck_crest.setChecked(True)
            self.set_piece(pc, f"tola_{fnum(d.p['De'], 0)}x{fnum(d.p['Di'], 0)}_Z{d.p['Z1']}")

    def gen_ei(self):
        d = EIDialog(self)
        if d.exec() and d.doc is not None:
            p = d.params()
            self.cb_mat.setCurrentIndex([m[0] for m in sc.MATERIALE].index("Tabla electrotehnica (M400-50)"))
            self.v["s"].setText("0,5")
            self.ck_hull.setChecked(p["piece"] == "E")
            self.set_piece(sc.piece_from_doc(d.doc), f"tola_{p['piece']}{fnum(p['A'], 0)}")

    def open_notch(self):
        if self.piece is None:
            QMessageBox.information(self, "Crestare", "Alegeti intai piesa (ex. Tole -> Tola motor).")
            return
        try:
            prm = self.params()
        except ValueError as ex:
            QMessageBox.critical(self, "Crestare", str(ex))
            return
        NotchDialog(self, self.piece, prm["s"], prm["tau"]).exec()

    # ---------------------------------------------------------------- parametri
    def on_mat(self, *_):
        m = sc.material(self.cb_mat.currentText())
        if m:
            self.v["tau"].setText(fnum(m[1]))
            self.v["tau"].setReadOnly(True)
        else:
            self.v["tau"].setReadOnly(False)
            self.v["tau"].setFocus()
        self.recalc()

    def params(self):
        v = self.v
        pr = sc.params_default()
        m = sc.material(self.cb_mat.currentText())
        pr["mat"] = self.cb_mat.currentText()
        pr["tau"] = m[1] if m else sc.pnum(v["tau"].text(), "tau_f")
        pr["rho"] = m[2] if m else 7.85
        pr["s"] = sc.pnum(v["s"].text(), "Grosimea")
        t_ = v["zp"].text().strip().lower()
        pr["zp"] = None if t_ in ("", "auto") else sc.pnum(t_, "Jocul")
        t_ = v["Hd"].text().strip().lower()
        pr["Hd"] = None if t_ in ("", "auto") else sc.pnum(t_, "Grosimea placii taietoare")
        t_ = v["lseg"].text().strip().lower()
        pr["lseg"] = None if t_ in ("", "auto") else sc.pnum(t_, "Lungimea maxima a segmentului")
        pr["ke"] = sc.pnum(v["ke"].text(), "ke")

        def opt(k, n):
            t = v[k].text().strip().lower()
            return None if t in ("", "auto") else sc.pnum(t, n)
        pr["a"], pr["b"], pr["ang"] = opt("a", "Puntea a"), opt("b", "Puntea b"), opt("ang", "Unghiul")
        pr["kw"], pr["dmin"] = opt("kw", "Latimea cutitului"), opt("dmin", "Peretele minim")
        pr["presa"] = "manuala" if self.cb_presa.currentIndex() == 1 else "automata"
        pr["Fnom"] = opt("Fnom", "Forta nominala a presei")
        pr["posturi"] = None if self.cb_post.currentIndex() == 0 else self.cb_post.currentIndex()
        pr["knife"], pr["pilots"] = self.ck_knife.isChecked(), self.ck_pil.isChecked()
        pr["coloane"] = sc.COLOANE[self.cb_col.currentIndex()][0]
        pr["h"], pr["alfa"] = opt("h", "Latimea de taiere h"), opt("alfa", "Unghiul de degajare")
        pr["crest"], pr["hull"] = self.ck_crest.isChecked(), self.ck_hull.isChecked()
        return pr

    def set_params(self, pr):
        ws = [self.cb_mat, self.cb_post, self.cb_presa, self.cb_col, self.ck_knife, self.ck_pil, self.ck_crest,
              self.ck_hull]
        for w in ws:
            w.blockSignals(True)
        names = [m[0] for m in sc.MATERIALE]
        self.cb_mat.setCurrentIndex(names.index(pr["mat"]) if pr["mat"] in names else len(names))
        self.v["tau"].setReadOnly(pr["mat"] in names)
        A = lambda x, d=2: "auto" if x is None else fnum(x, d)
        self.v["tau"].setText(fnum(pr["tau"]))
        self.v["s"].setText(fnum(pr["s"], 3))
        self.v["zp"].setText("auto" if pr.get("zp") is None else fnum(pr["zp"]))
        self.v["Hd"].setText("auto" if not pr.get("Hd") else fnum(pr["Hd"]))
        self.v["lseg"].setText(fnum(pr.get("lseg") or sc.LSEG))
        self.v["ke"].setText(fnum(pr["ke"], 3))
        for k in ("a", "b", "ang", "kw", "dmin", "h", "alfa"):
            self.v[k].setText(A(pr.get(k)))
        self.v["Fnom"].setText("" if pr.get("Fnom") is None else fnum(pr["Fnom"]))
        self.cb_post.setCurrentIndex(0 if pr.get("posturi") is None else int(pr["posturi"]))
        self.cb_presa.setCurrentIndex(1 if pr.get("presa") == "manuala" else 0)
        self.cb_col.setCurrentIndex([c[0] for c in sc.COLOANE].index(pr.get("coloane", "diag")))
        self.ck_knife.setChecked(bool(pr.get("knife", True)))
        self.ck_pil.setChecked(bool(pr.get("pilots", True)))
        self.ck_crest.setChecked(bool(pr.get("crest", True)))
        self.ck_hull.setChecked(bool(pr.get("hull", False)))
        for w in ws:
            w.blockSignals(False)

    # ---------------------------------------------------------------- calcul
    def recalc(self, *_, force=False, reset=False):
        if self.piece is None or self._busy:
            return None
        if reset:
            self.manual = None
        try:
            prm = self.params()
        except ValueError as ex:
            self.status(str(ex))
            return None
        self._busy = True
        QApplication.setOverrideCursor(Qt.WaitCursor)
        t = time.time()
        try:
            self.res = sc.proiect(self.piece, prm, self.manual)
        except ValueError as ex:
            self.res = None
            QApplication.restoreOverrideCursor()
            self._busy = False
            QMessageBox.critical(self, "Stanta", str(ex))
            return None
        except Exception as ex:
            self.res = None
            QApplication.restoreOverrideCursor()
            self._busy = False
            QMessageBox.critical(self, "Stanta", f"Eroare la calcul:\n{ex}\n\n{traceback.format_exc()[-1500:]}")
            return None
        QApplication.restoreOverrideCursor()
        self._busy = False
        self.sim_stop()
        self.sim.update(n=1, u=0.0, cache={}, built=False)
        self._docs = {}
        self.show_res()
        self.status(f"Calculat in {time.time() - t:.1f} s: {len(self.res['ops'])} operatii in {self.res['nst']} "
                    f"pasi" + (" (pasi mutati manual)" if self.res.get("manual") else " (optimizat)"))
        return self.res

    def show_res(self):
        r = self.res
        self.draw_plan()
        sel = self.sel_id()
        self.tbl.blockSignals(True)
        self.tbl.setRowCount(len(r["ops"]))
        kind_col = {"perf": "#1f77b4", "dec": "#2ca02c", "cutit": "#d62728", "crest": "#9467bd", "deci": "#17becf"}
        for i, o in enumerate(r["ops"]):
            vals = [o["id"], o["name"], sc.OP_KINDS.get(o["kind"], o["kind"]), o["desc"], fnum(o["L"]),
                    fnum(o["F"] / 1000), str(o["step"]), ", ".join(o.get("after", [])[:4]) +
                    ("..." if len(o.get("after", [])) > 4 else "")]
            for c_, t in enumerate(vals):
                it = QTableWidgetItem(t)
                if c_ in (4, 5, 6):
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                if c_ == 2:
                    it.setForeground(QColor(kind_col.get(o["kind"], "#000")))
                if c_ == 6:
                    it.setFont(QFont("Segoe UI", 9, QFont.Bold))
                self.tbl.setItem(i, c_, it)
        self.tbl.blockSignals(False)
        if sel:
            self.select_id(sel)
        self.msgs.clear()
        for t in r["errs"]:
            it = QListWidgetItem("EROARE: " + t)
            it.setForeground(QColor("#b00000"))
            self.msgs.addItem(it)
        for t in r["warn"]:
            it = QListWidgetItem("Atentie: " + t)
            it.setForeground(QColor("#9a5b00"))
            self.msgs.addItem(it)
        if not r["errs"] and not r["warn"]:
            self.msgs.addItem("Fara erori si avertismente.")
        kind = "COMBINATA (1 post)" if r["comb"] else f"PROGRESIVA, {r['nst']} posturi"
        con = r.get("con") or {}
        self.res_lbl.setText(
            f"<div style='background:#eef4fb;border:1px solid #c5d6ea;border-radius:6px;padding:6px'>"
            f"<b style='color:{ACC};font-size:10pt'>Stanta {kind}</b><br>"
            f"Banda B = <b>{fnum(r['B'])}</b> mm, pas p = <b>{fnum(r['p'])}</b> mm, folosire <b>{fnum(100 * r['eta'], 1)}%</b><br>"
            f"Joc z = {fnum(r['z'], 3)} mm (j = {fnum(r['j'], 3)} pe parte)<br>"
            f"Forta F = <b>{fnum(r['F'] / 1000, 1)} kN</b>, presa recomandata <b>{fnum(r['Fpresa'] / 1000, 0)} kN</b><br>"
            f"Placa taietoare {fnum(r['PLx'], 0)} x {fnum(r['PLy'], 0)} x {fnum(r['Hd'], 0)} mm"
            + (f"<br>Inaltimea inchisa {fnum(con['Hinch'])} mm" if con else "") +
            (f"<br><span style='color:#b00'><b>{len(r['errs'])} erori</b></span>" if r["errs"] else "") + "</div>")
        self.report.setHtml(self.report_html())
        self.cb_draw.blockSignals(True)
        self.cb_draw.clear()
        self.cb_draw.addItems([t for t, _k in self.drawing_list()])
        self.cb_draw.blockSignals(False)
        self.on_tab(self.tabs.currentIndex())

    def report_html(self):
        r = self.res
        h = [f"<h2 style='color:{ACC}'>Fisa de calcul - {self.name}</h2>"]
        for e in r["errs"]:
            h.append(f"<p style='color:#b00'><b>EROARE:</b> {e}</p>")
        for title, rows in sc.report_rows(r):
            h.append(f"<h3 style='color:{ACC};margin-bottom:2px'>{title}</h3><table border=0 cellspacing=0 "
                     "cellpadding=3 width='100%'>")
            for i, (a, b) in enumerate(rows):
                bg = "#f3f6fa" if i % 2 else "white"
                h.append(f"<tr style='background:{bg}'><td width='32%' valign=top><b>{a}</b></td><td>{b}</td></tr>")
            h.append("</table>")
        if r["warn"]:
            h.append(f"<h3 style='color:#9a5b00'>Atentie</h3><ul>" + "".join(f"<li>{w}</li>" for w in r["warn"]) +
                     "</ul>")
        return "".join(h)

    # ---------------------------------------------------------------- planul benzii
    def draw_plan(self):
        fig = self.cv_plan.fig
        fig.clear()
        ax = fig.add_axes([0.01, 0.02, 0.98, 0.9])
        sc.draw_plan(ax, self.res)
        oid = self.sel_id()
        if oid:
            from matplotlib.patches import Polygon as MPoly
            ids = self.group_ids(oid)
            for o in self.res["ops"]:
                if o["id"] in ids:
                    pts = sc.segs_pts(sc.segs_xform(o["punch"] if o["kind"] == "cutit" else o["cut"], 0,
                                                    (o["step"] - 1) * self.res["p"], 0))
                    ax.add_patch(MPoly(pts, closed=True, fc="#ffd400", ec="#e05a00", lw=2.0, alpha=0.8, zorder=8))
        self.cv_plan.draw_idle()

    # ---------------------------------------------------------------- operatii / pasi
    def sel_id(self):
        r = self.tbl.currentRow()
        if r < 0 or self.tbl.item(r, 0) is None or not self.tbl.selectedItems():
            return None
        return self.tbl.item(r, 0).text()

    def select_id(self, oid):
        for i in range(self.tbl.rowCount()):
            if self.tbl.item(i, 0).text() == oid:
                self.tbl.blockSignals(True)
                self.tbl.selectRow(i)
                self.tbl.blockSignals(False)
                return

    def group_ids(self, oid):
        if not self.ck_grp.isChecked():
            return {oid}
        o = next(q for q in self.res["ops"] if q["id"] == oid)
        g = o.get("grp", "")
        if o["kind"] == "crest" and g:
            return {q["id"] for q in self.res["ops"] if q.get("grp") == g and q["kind"] == "crest"}
        if o["kind"] == "perf":                       # gauri identice (aceeasi lungime) din acelasi post
            return {q["id"] for q in self.res["ops"] if q["kind"] == "perf" and q.get("grp", "") == g
                    and q["step"] == o["step"] and abs(q["L"] - o["L"]) < 0.01}
        return {oid}

    def on_sel(self):
        if self.res:
            self.draw_plan()

    def move(self, d):
        if self.res is None:
            return
        if self.res.get("comb"):
            QMessageBox.information(self, "Stanta", "Stanta combinata (un post): toate operatiile sunt la aceeasi cursa.")
            return
        oid = self.sel_id()
        if oid is None:
            QMessageBox.information(self, "Stanta", "Alegeti o operatie din tabel.")
            return
        st = {o["id"]: o["step"] for o in self.res["ops"]}
        for i in self.group_ids(oid):
            st[i] = min(sc.MAX_STEPS, max(1, st[i] + d))
        dec = [o["id"] for o in self.res["ops"] if o["kind"] == "dec"][0]
        mx = max(v for k, v in st.items() if k != dec)
        if st[dec] <= mx:
            st[dec] = min(sc.MAX_STEPS, mx + 1)
        self.manual = st
        self.recalc()
        self.select_id(oid)
        self.draw_plan()

    def auto(self):
        self.manual = None
        self.recalc(force=True)

    # ---------------------------------------------------------------- taburi
    def on_tab(self, i):
        if self.res is None:
            return
        if i == 1:
            self.build_3d()
        elif i == 2:
            self.show_drawing()

    # ---------------------------------------------------------------- desene
    def drawing_list(self):
        r = self.res
        out = [("Banda (planul benzii)" if not r.get("blank") else "Semifabricat", "strip")]
        con = r.get("con")
        if con:
            out += [(pl["title"].capitalize() + f"  ({pl['file']})", "pl:" + pl["key"]) for pl in reversed(con["plates"])]
            out += [("Poansoane", "punch"), ("Sectiunea de ansamblu A-A", "sec")]
        return out

    def get_doc(self, key):
        if key in self._docs:
            return self._docs[key]
        r, con = self.res, self.res.get("con")
        if key == "strip":
            d = sc._strip_doc(r)
        elif key == "punch":
            d = sc._punch_doc(r)
        elif key == "sec":
            d = sc.section_doc(r, con)
        else:
            pl = [q for q in con["plates"] if q["key"] == key[3:]][0]
            d = sc.plate_doc(pl, r, con)
        self._docs[key] = d
        return d

    def show_drawing(self, *_):
        if self.res is None or self.cb_draw.currentIndex() < 0:
            return
        key = self.drawing_list()[self.cb_draw.currentIndex()][1]
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            doc = self.get_doc(key)
            fig = self.cv_draw.fig
            fig.clear()
            ax = fig.add_axes([0, 0, 1, 1])
            ax.axis("off")
            sc.draw_doc(ax, doc)
            sc.draw_doc_texts(ax)
            ax.callbacks.connect("xlim_changed", lambda a: sc.draw_doc_texts(a))
            self.cv_draw.draw_idle()
        except Exception as ex:
            self.status(f"Desenul nu s-a putut afisa: {ex}")
        finally:
            QApplication.restoreOverrideCursor()

    # ---------------------------------------------------------------- 3D
    def build_3d(self):
        if self.plotter is None or self.res is None or self.sim["built"]:
            return
        import vizual3d as v3
        pl = self.plotter
        pl.clear()
        self.actors = []
        r = self.res
        if not r.get("con"):
            pl.add_text("Constructia nu s-a putut calcula", font_size=10)
            self.sim["built"] = True
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            parts = v3.assembly(r)
            for q in parts:
                a = pl.add_mesh(q["mesh"], color=q["color"], smooth_shading=False, specular=0.3, specular_power=20,
                                show_edges=False, pbr=False)
                q["actor"] = a
                self.actors.append(q)
            self.lift_max = v3.open_lift(r)
            self.strip_actor = None
            self.prod = []
            for nm, m, colr in v3.product_meshes(r):
                if m is not None:
                    a = pl.add_mesh(m, color=colr)
                    a.SetVisibility(False)
                    self.prod.append((nm, a))
            pl.add_axes(line_width=2, labels_off=False)
            self.sim["built"] = True
            self.sim_frame(self.sim["n"], 0.0 if self.sim["n"] > 1 else 0.62, static=True)
            self.apply_look()
            self.view("iso")
            self.draw_force()
        finally:
            QApplication.restoreOverrideCursor()

    def apply_look(self, *_):
        if not getattr(self, "actors", None):
            return
        tr = self.ck_tr.isChecked()
        for q in self.actors:
            op = 0.28 if (tr and q["upper"] and q["kind"] == "placa") else 1.0
            q["actor"].GetProperty().SetOpacity(op)
        if self.strip_actor is not None:
            self.strip_actor.SetVisibility(self.ck_band.isChecked())
        self.plotter.render()

    def view(self, k):
        if self.plotter is None:
            return
        pl = self.plotter
        if k == "iso":
            pl.view_isometric()
            pl.camera.azimuth = -35
            pl.camera.elevation = 25
        elif k == "xz":
            pl.view_xz()
        elif k == "yz":
            pl.view_yz()
        else:
            pl.view_xy()
        pl.reset_camera()
        pl.camera.zoom(1.25)
        pl.render()

    def on_open(self, *_):
        if not self.timer.isActive() and self.sim.get("built"):
            self.set_lift(self.sl_open.value() / 100.0)
            self.plotter.render()

    def set_lift(self, f):
        z = f * self.lift_max
        for q in self.actors:
            if q["upper"]:
                q["actor"].SetPosition(0, 0, z)

    def strip_mesh(self, n, cut):
        import vizual3d as v3
        r = self.res
        K = r["nst"] + 2
        key = (min(n, K), cut)
        if key not in self.sim["cache"]:
            self.sim["cache"][key] = v3.strip_mesh(r, key[0], cut)
        return self.sim["cache"][key]

    def sim_frame(self, n, u, static=False):
        import vizual3d as v3
        r = self.res
        feed, lf, drop, cut = v3.cycle(u)
        if static:
            lf = self.sl_open.value() / 100.0
        self.set_lift(lf)
        m = self.strip_mesh(n, cut)
        if self.strip_actor is None or getattr(self, "_strip_key", None) != (min(n, r["nst"] + 2), cut):
            if self.strip_actor is not None:
                self.plotter.remove_actor(self.strip_actor, render=False)
            self.strip_actor = self.plotter.add_mesh(m, color=v3.COL["banda"], specular=0.6, specular_power=30,
                                                     render=False)
            self.strip_actor.SetVisibility(self.ck_band.isChecked())
            self._strip_key = (min(n, r["nst"] + 2), cut)
        dx = 0.0 if cut else (feed - 1.0) * r["p"]
        if r.get("blank"):
            dx = 0.0 if cut else (feed - 1.0) * (r["p"] + 30)
        self.strip_actor.SetPosition(dx, 0, 0)
        # piesele gata: cad prin placa (progresiva) / raman sus si sunt aruncate (combinata)
        con = r["con"]
        fall = (con["Z"]["pt"][1] if "pt" in con["Z"] else con["Hinch"] * 0.5) + con["Hb"] + 40
        deci_st = max([o["step"] for o in r["ops"] if o["kind"] == "deci"] or [0])
        for nm, a in self.prod:
            st_ = r["dec_step"] if nm == "piesa" else deci_st
            vis = cut and n >= st_ and drop < 0.98 and not static
            a.SetVisibility(bool(vis))
            if vis:
                if r.get("comb") and nm == "piesa":
                    z = lf * self.lift_max if drop < 0.5 else self.lift_max * lf
                    a.SetPosition(max(0.0, drop - 0.5) * 2 * (r["PLx"] * 0.8), 0, z)
                else:
                    a.SetPosition(0, 0, -drop * fall)
        st = sc.sim_stroke(r, n)
        self.sim_lbl.setText(
            f"<b style='font-size:12pt;color:{ACC}'>Cursa {n}</b><br>"
            f"Operatii care taie: {len(st['ops'])} din {len(r['ops'])}<br>"
            f"Forta cursei: <b>{fnum(st['F'] / 1000, 1)} kN</b><br>"
            f"Excentricitate fata de axa presei: {fnum(st['ecc'], 1)} mm<br>"
            f"Piese gata: <b>{st['pieces']}</b>" + ("<br><i>regim stabil: toate posturile lucreaza</i>" if st["full"] else
                                                     "<br><i>pornire: banda n-a ajuns la toate posturile</i>"))
        if not static:
            self.plotter.render()

    def draw_force(self):
        r = self.res
        fig = self.cv_force.fig
        fig.clear()
        ax = fig.add_axes([0.08, 0.30, 0.90, 0.62])
        n = self.sim["n"]
        N = max(n, r["nst"] + 1)
        xs = list(range(1, N + 1))
        Fs = [sc.sim_stroke(r, k)["F"] / 1000 for k in xs]
        ax.bar(xs, Fs, color=["#e8452c" if k == n else "#8fa9c6" for k in xs])
        ax.axhline(r["Fpresa"] / 1000, color="#c00", lw=1, ls="--")
        ax.text(0.6, r["Fpresa"] / 1000, " presa recomandata", va="bottom", fontsize=7, color="#c00")
        ax.set_xticks(xs)
        ax.tick_params(labelsize=7)
        ax.set_xlabel("cursa", fontsize=7, labelpad=1)
        ax.set_ylabel("F [kN]", fontsize=7)
        ax.set_ylim(0, r["Fpresa"] / 1000 * 1.18)
        self.cv_force.draw_idle()

    def sim_toggle(self):
        if self.res is None or self.res["errs"]:
            if self.res is not None:
                QMessageBox.warning(self, "Simulare", "Corectati intai erorile:\n" + "\n".join(self.res["errs"]))
            return
        self.tabs.setCurrentIndex(1)
        self.build_3d()
        if self.timer.isActive():
            self.sim_stop()
        else:
            self.timer.start(33)
            self.b_run.setText("⏸ Opreste")

    def sim_stop(self):
        if hasattr(self, "timer") and self.timer.isActive():
            self.timer.stop()
        if hasattr(self, "b_run"):
            self.b_run.setText("▶ Simulare")
        self.sim["step_only"] = False

    def sim_tick(self):
        if self.res is None or not self.sim.get("built"):
            self.sim_stop()
            return
        self.sim["u"] += 0.006 * self.sl_speed.value()
        if self.sim["u"] >= 1.0:
            self.sim["u"] = 0.0
            if self.sim.get("step_only"):
                self.sim_stop()
                self.sim_frame(self.sim["n"], 0.999)
                return
            self.sim["n"] += 1
            self.draw_force()
        self.sim_frame(self.sim["n"], self.sim["u"])

    def sim_step(self):
        if self.res is None or self.res["errs"]:
            return
        self.tabs.setCurrentIndex(1)
        self.build_3d()
        if self.timer.isActive():
            return
        self.sim["n"] += 1 if self.sim["u"] > 0 or self.sim.get("started") else 0
        self.sim["started"] = True
        self.sim["u"] = 0.0
        self.sim["step_only"] = True
        self.draw_force()
        self.timer.start(33)

    def sim_reset(self):
        self.sim_stop()
        self.sim.update(n=1, u=0.0, started=False)
        if self.sim.get("built"):
            self.sim_frame(1, 0.0)
            self.draw_force()

    # ---------------------------------------------------------------- fisiere
    def export(self):
        if self.res is None:
            QMessageBox.information(self, "Export", "Calculati intai stanta.")
            return
        if self.res["errs"]:
            QMessageBox.critical(self, "Export", "Corectati intai erorile:\n" + "\n".join(self.res["errs"]))
            return
        base = os.path.join(app_mod.BASE, "export")
        os.makedirs(base, exist_ok=True)
        folder = QFileDialog.getExistingDirectory(self, "Folderul pentru stanta (se creeaza un subfolder)", base)
        if not folder:
            return
        folder = os.path.join(folder, "stanta_" + self.name)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            files = sc.export_all(self.res, folder, self.name)
        except Exception as ex:
            QApplication.restoreOverrideCursor()
            QMessageBox.critical(self, "Export", f"Exportul a esuat:\n{ex}")
            return
        QApplication.restoreOverrideCursor()
        if QMessageBox.question(self, "Export", "Fisiere scrise in\n" + folder + "\n\n" +
                                "\n".join(os.path.basename(f) for f in files) + "\n\nDeschid fisa PDF?") == \
                QMessageBox.Yes:
            os.startfile(files[-1])

    def install_workbench(self):
        import io
        import contextlib
        import instaleaza_workbench as iw
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                iw.main([])
        except Exception as ex:
            QMessageBox.critical(self, "Workbench FreeCAD", f"Instalarea a esuat: {ex}")
            return
        QMessageBox.information(self, "Workbench FreeCAD", buf.getvalue() + "\nIn FreeCAD: meniul Stante, comanda "
                                "Stanta noua (piesa, parametrii, Calculeaza / Construieste 3D / Planse / Export).")

    def export_freecad(self):
        """Proiectul FreeCAD: modelul 3D (placi, poansoane, aruncatoare, arcuri, suruburi, stifturi, coloane) +
        plansele TechDraw (ansamblu, lista de componenta, banda, fiecare piesa), in fundal."""
        import freecad_proiect as fp
        if self.res is None or self.res["errs"] or not self.res.get("con"):
            QMessageBox.information(self, "Proiect FreeCAD", "Calculati intai stanta (fara erori).")
            return
        if getattr(self, "_fc_thread", None) is not None:
            QMessageBox.information(self, "Proiect FreeCAD", "Proiectul FreeCAD se genereaza deja.")
            return
        if not fp.find_freecad():
            QMessageBox.critical(self, "Proiect FreeCAD", "FreeCAD nu este instalat pe acest calculator.\n"
                                 "Instalati FreeCAD 1.x (freecad.org) - se cauta in Program Files\\FreeCAD*.")
            return
        base = os.path.join(app_mod.BASE, "export")
        os.makedirs(base, exist_ok=True)
        folder = QFileDialog.getExistingDirectory(self, "Folderul pentru proiectul FreeCAD (se creeaza un subfolder)",
                                                  base)
        if not folder:
            return
        folder = os.path.join(folder, "stanta_" + self.name + "_freecad")
        dlg = QProgressDialog("Pregatesc modelul ...", None, 0, 0, self)
        dlg.setWindowTitle("Proiect FreeCAD")
        dlg.setWindowModality(Qt.WindowModal)
        dlg.setMinimumWidth(460)
        dlg.setMinimumDuration(0)
        dlg.show()
        th = _FcWorker(self.res, folder, self.name)
        th.msg.connect(lambda m: (dlg.setLabelText(m), self.status("FreeCAD: " + m)))

        def done(out, err):
            dlg.close()
            self._fc_thread = None
            if err:
                QMessageBox.critical(self, "Proiect FreeCAD", "Generarea a esuat:\n" + err[-1500:])
                return
            names = "\n".join(os.path.relpath(f_, folder) for f_ in out["files"][:3])
            mb = QMessageBox(self)
            mb.setWindowTitle("Proiect FreeCAD")
            mb.setText(f"Gata: modelul 3D si {out['pages']} planse in\n{folder}\n\n{names}\n"
                       f"+ {max(0, len(out['files']) - 3)} planse DXF (desene_freecad)")
            b_pdf = mb.addButton("Deschide desenele PDF", QMessageBox.AcceptRole)
            b_fc = mb.addButton("Deschide in FreeCAD", QMessageBox.ActionRole)
            mb.addButton("Inchide", QMessageBox.RejectRole)
            mb.exec()
            if mb.clickedButton() is b_pdf:
                os.startfile(out["files"][2] if len(out["files"]) > 2 else folder)
            elif mb.clickedButton() is b_fc:
                fp.open_in_freecad(out["files"][0])
        th.fin.connect(done)
        self._fc_thread = th
        th.start()

    def save_project(self):
        if self.piece is None:
            return
        f, _ = QFileDialog.getSaveFileName(self, "Proiectul stantei", self.path or (self.name + ".stanta"),
                                           "Proiect Stanta Studio (*.stanta)")
        if not f:
            return
        try:
            app_mod.save_project(f, self.name, self.piece, self.params(), self.manual)
            self.path = f
            self.status("Proiect salvat: " + f)
        except Exception as ex:
            QMessageBox.critical(self, "Proiect", str(ex))

    def open_project(self):
        f, _ = QFileDialog.getOpenFileName(self, "Proiect", "", "Proiect Stanta Studio (*.stanta)")
        if f:
            self.load_file(f)

    def open_manual(self):
        for d in (app_mod.BASE, os.path.join(app_mod.BASE, "manual")):
            f = os.path.join(d, sc.MANUAL_NAME)
            if os.path.isfile(f):
                os.startfile(f)
                return
        QMessageBox.information(self, "Manual", sc.MANUAL_NAME + " nu a fost gasit langa program.")

    def about(self):
        QMessageBox.about(self, "Despre", f"<h3>{app_mod.TITLU} {app_mod.VERSIUNE}</h3>"
                                          f"<p>{app_mod.DATA_VERSIUNE}</p><p>Proiectarea si simularea stantelor de "
                                          "decupare plana: progresive si combinate, tole de motoare si transformatoare."
                                          f"</p><p><b>{app_mod.AUTOR}</b></p>")

    def closeEvent(self, ev):
        self.sim_stop()
        if self.plotter is not None:
            self.plotter.close()
        super().closeEvent(ev)


def run(argv):
    app = QApplication.instance() or QApplication(argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    w = Main()
    w.show()
    if len(argv) > 1 and os.path.isfile(argv[1]):
        w.load_file(argv[1])
    sys.exit(app.exec())
