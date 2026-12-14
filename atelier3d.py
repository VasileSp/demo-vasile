"""Atelier 3D - piese prelucrate dintr-un bloc (paralelipiped) de metal, pentru masinile atelierului:
Fidia (centru vertical, 3 axe: doar fata de sus) si Fermat WFT 13 (centru orizontal, 4 axe: masa indexata B,
fetele laterale). Operatii pe fete: planare, contur exterior, buzunare (si deschise), canale, gauri (filet, H7,
lamaj, tesitura), bride. Desenele DXF se pun pe o fata (schite). Piesa se vede in 3D in timp real (OpenCASCADE + VTK);
apoi operatiile automate, programul (postprocesoarele din DXF Manager) si simulatorul 3D.

Pornire: python atelier3d.py [proiect.a3d]   (necesita PySide6, pyvista, pyvistaqt, build123d)."""
import json
import math
import os
import sys
import time
import webbrowser

os.environ.setdefault("QT_API", "pyside6")
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
import pyvista as pv
from pyvistaqt import QtInteractor
import vtk

vtk.vtkMapper.SetResolveCoincidentTopologyToPolygonOffset()      # muchiile negre se vad peste fete

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import dxf_manager as dm      # noqa: E402
import calc3d as C            # noqa: E402

VERSIUNE = "1.0"
APP_NAME = "Atelier 3D"
PART_COLOR = "#c8d0d8"
SKETCH_COLOR = "#1f5fbf"
SEL_COLOR = "#ff8c00"
CLAMP_COLOR = "#c62828"

# campurile fiecarei operatii: (cheie, eticheta, tip) tip = f (numar), s (text), b (bifa), t (text pe mai multe
# randuri), forma / sursa / schita / contur / contururi / D (alegeri speciale)
FIELDS = {
    "planare": [("a", "Adaos planat [mm]", "f")],
    "contur": [("schita", "Schita (DXF)", "schita"), ("contur", "Conturul piesei", "contur")],
    "buzunar": [("forma", "Forma", "forma"), ("x", "X (colt / centru) [mm]", "f"), ("y", "Y (colt / centru) [mm]", "f"),
                ("L", "Lungime [mm]", "f"), ("W", "Latime [mm]", "f"), ("R", "Raza colturilor [mm]", "f"),
                ("D", "Diametru [mm]", "f"), ("schita", "Schita (DXF)", "schita"),
                ("contururi", "Contururi din schita", "contururi"), ("adancime", "Adancime [mm]", "f")],
    "canal": [("x1", "X inceput [mm]", "f"), ("y1", "Y inceput [mm]", "f"), ("x2", "X sfarsit [mm]", "f"),
              ("y2", "Y sfarsit [mm]", "f"), ("b", "Latimea canalului [mm]", "f"), ("adancime", "Adancime [mm]", "f")],
    "gauri": [("sursa", "Pozitii", "sursa"), ("puncte", "Pozitii X;Y (cate una pe rand)", "t"),
              ("schita", "Schita (DXF)", "schita"), ("D", "Diametru [mm]", "f"), ("strapunsa", "Strapunsa", "b"),
              ("adancime", "Adancime (infundata) [mm]", "f"), ("filet", "Filet (ex. M10), gol = fara", "s"),
              ("adancime_filet", "Adancimea filetului [mm]", "f"), ("h7", "Alezata H7", "b"),
              ("lamaj", "Lamaj Ø [mm], 0 = fara", "f"), ("adancime_lamaj", "Adancimea lamajului [mm]", "f"),
              ("tesitura", "Tesitura 45° [mm], 0 = fara", "f")],
    "brida": [("x", "Centru X [mm]", "f"), ("y", "Centru Y [mm]", "f"), ("L", "Lungime pe X [mm]", "f"),
              ("W", "Latime pe Y [mm]", "f"), ("H", "Inaltime peste fata [mm]", "f")],
}
OP_ICONS = {"planare": "▭", "contur": "◻", "buzunar": "▣", "canal": "▬", "gauri": "◎", "brida": "▮"}


def num(v):
    return dm.ro_num(round(float(v), 3))


def default_op(proj, tip, face):
    """Operatie noua cu valori potrivite pe mijlocul fetei."""
    fr = C.face_frame(proj, face)
    w, h = fr["w"], fr["h"]
    r = lambda v: round(v, 1)
    if tip == "planare":
        return dict(tip=tip, fata=face, a=1.0)
    if tip == "buzunar":
        return dict(tip=tip, fata=face, forma="dreptunghi", x=r(w * 0.3), y=r(h * 0.3), L=r(w * 0.4), W=r(h * 0.4),
                    R=6.0, D=30.0, schita=None, contururi=[], adancime=10.0)
    if tip == "canal":
        return dict(tip=tip, fata=face, x1=r(w * 0.2), y1=r(h / 2), x2=r(w * 0.8), y2=r(h / 2), b=12.0, adancime=6.0)
    if tip == "gauri":
        return dict(tip=tip, fata=face, sursa="lista", puncte=f"{r(w * 0.25)};{r(h / 2)}\n{r(w * 0.75)};{r(h / 2)}",
                    schita=None, D=8.5, strapunsa=True, adancime=20.0, filet="", adancime_filet=15.0, h7=False,
                    lamaj=0.0, adancime_lamaj=0.0, tesitura=0.5)
    if tip == "brida":
        return dict(tip=tip, fata=face, x=r(w / 2), y=10.0, L=60.0, W=25.0, H=30.0)
    if tip == "contur":
        return dict(tip=tip, fata=face, schita=None, contur=0)
    raise ValueError(tip)


def op_title(proj, k, op):
    t = op["tip"]
    if t == "planare":
        v = f"{num(op['a'])} mm"
    elif t == "buzunar":
        fm = op["forma"]
        v = (f"{num(op['L'])} x {num(op['W'])}" if fm == "dreptunghi" else f"Ø{num(op['D'])}" if fm == "cerc"
             else f"{len(op.get('contururi') or [])} contururi din schita") + f", adanc. {num(op['adancime'])}"
    elif t == "canal":
        v = f"latime {num(op['b'])}, adanc. {num(op['adancime'])}"
    elif t == "gauri":
        n = len(C.op_holes(proj, op))
        v = f"{n} x " + (op["filet"] if op.get("filet") else f"Ø{num(op['D'])}") + \
            (" strapunse" if op.get("strapunsa") else f" adanc. {num(op['adancime'])}") + (" H7" if op.get("h7") else "")
    elif t == "brida":
        v = f"{num(op['L'])} x {num(op['W'])}, H {num(op['H'])}"
    else:
        v = "din schita"
    return f"{OP_ICONS[t]} {k}. {C.OP_NAMES[t]}: {v}" + ("   (oprita)" if op.get("oprit") else "")


def segs_points(segs, z=0.0, step_deg=6.0):
    """Lant -> puncte 2D (arcele impartite) pentru desen."""
    pts = []
    for g in segs:
        pts.append(tuple(g["s"]))
        if g["k"] == "A":
            th = dm._arc_theta(g)
            n = max(2, int(math.degrees(th) / step_deg))
            a0 = math.atan2(g["s"][1] - g["c"][1], g["s"][0] - g["c"][0])
            sg = 1 if g["ccw"] else -1
            for k in range(1, n):
                u = a0 + sg * th * k / n
                pts.append((g["c"][0] + g["R"] * math.cos(u), g["c"][1] + g["R"] * math.sin(u)))
    pts.append(tuple(segs[-1]["e"]))
    return pts


def polylines_mesh(lines):
    """[Nx3] -> PolyData cu linii."""
    pts, cells, k = [], [], 0
    for L in lines:
        if len(L) < 2:
            continue
        pts.extend(L)
        cells.append([len(L)] + list(range(k, k + len(L))))
        k += len(L)
    if not pts:
        return None
    m = pv.PolyData(np.array(pts, float))
    m.lines = np.hstack(cells)
    return m


class NewDialog(QtWidgets.QDialog):
    """Piesa noua: dimensiunile blocului, masina, materialul."""

    def __init__(self, parent, proj=None):
        super().__init__(parent)
        self.setWindowTitle("Piesa noua - semifabricat")
        lay = QtWidgets.QFormLayout(self)
        p = proj or C.new_project()
        self.name = QtWidgets.QLineEdit(p["nume"])
        self.L, self.W, self.H = (self.spin(p["bloc"][k]) for k in ("L", "W", "H"))
        self.mach = QtWidgets.QComboBox()
        for k, v in C.MACHINE_NAMES.items():
            self.mach.addItem(v, k)
        self.mach.setCurrentIndex(list(C.MACHINE_NAMES).index(p["masina"]))
        self.mat = QtWidgets.QComboBox()
        self.mat.addItems(dm.PIECE_MATERIALS)
        self.mat.setCurrentText(p["material"])
        lay.addRow("Nume piesa:", self.name)
        lay.addRow("Lungime X [mm]:", self.L)
        lay.addRow("Latime Y [mm]:", self.W)
        lay.addRow("Inaltime Z [mm]:", self.H)
        lay.addRow("Masina:", self.mach)
        lay.addRow("Material:", self.mat)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addRow(bb)

    @staticmethod
    def spin(v):
        s = QtWidgets.QDoubleSpinBox()
        s.setRange(1, 5000)
        s.setDecimals(2)
        s.setValue(float(v))
        return s

    def values(self):
        return dict(nume=self.name.text().strip() or "PIESA", L=self.L.value(), W=self.W.value(), H=self.H.value(),
                    masina=self.mach.currentData(), material=self.mat.currentText())


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, path=None):
        super().__init__()
        self.proj = C.new_project()
        self.path = None
        self.dirty = False
        self.cur = None                 # indicele operatiei alese
        self.cur_face = "sus"
        self.part = None
        self.cam_ops = {}
        self.first_view = True
        self.resize(1500, 920)
        self._build_ui()
        self.timer = QtCore.QTimer(self, singleShot=True, interval=350, timeout=self.rebuild)
        if path:
            self.open_project(path)
        else:
            self.rebuild()
        self.update_title()

    # ------------------------------------------------------------------ interfata
    def _build_ui(self):
        self.setStyleSheet("""
            QMainWindow, QDockWidget { background: #eef2f6; }
            QTreeWidget, QPlainTextEdit, QTableWidget, QListWidget { background: white; border: 1px solid #c5ced8; }
            QToolBar { background: #1f3b57; spacing: 4px; padding: 4px; border: none; }
            QToolBar QToolButton { color: white; padding: 5px 9px; border-radius: 4px; font-size: 13px; }
            QToolBar QToolButton:hover { background: #2f5a82; }
            QToolBar QLabel { color: #cfe3f7; padding: 0 8px; }
            QDockWidget::title { background: #d7e0ea; padding: 5px; font-weight: bold; }
            QPushButton { padding: 5px 10px; }
        """)
        # vederea 3D
        self.plotter = QtInteractor(self)
        self.setCentralWidget(self.plotter.interactor)
        self.plotter.set_background("#c9d3de", top="#f4f7fa")
        self.plotter.enable_anti_aliasing("ssaa")
        self.plotter.add_axes(line_width=3, labels_off=False)
        # meniuri si bara
        mb = self.menuBar()
        m = mb.addMenu("&Fisier")
        self.act(m, "Piesa noua...", self.new_part, "Ctrl+N")
        self.act(m, "Deschide proiect...", self.open_dialog, "Ctrl+O")
        self.act(m, "Salveaza proiect", self.save, "Ctrl+S")
        self.act(m, "Salveaza proiect ca...", self.save_as)
        m.addSeparator()
        self.act(m, "Semifabricat / masina...", self.edit_block)
        self.act(m, "Importa DXF pe fata...", self.import_dxf, "Ctrl+I")
        m.addSeparator()
        self.act(m, "Export STEP...", lambda: self.export("step"))
        self.act(m, "Export STL...", lambda: self.export("stl"))
        m.addSeparator()
        self.act(m, "Iesire", self.close)
        mo = mb.addMenu("&Operatii")
        for t in ("planare", "contur", "buzunar", "canal", "gauri", "brida"):
            self.act(mo, f"{OP_ICONS[t]} {C.OP_NAMES[t]}", lambda _=False, t=t: self.add_op(t))
        mo.addSeparator()
        self.act(mo, "Sterge operatia", self.del_op, "Delete")
        self.act(mo, "Opreste / porneste operatia", self.toggle_op, "Ctrl+D")
        self.act(mo, "Muta operatia in sus", lambda: self.move_op(-1))
        self.act(mo, "Muta operatia in jos", lambda: self.move_op(1))
        mc = mb.addMenu("&CAM")
        self.act(mc, "Operatii automate + program (fata aleasa)", self.cam_generate, "F5")
        self.act(mc, "Salveaza programul...", self.cam_save)
        self.act(mc, "Simulator 3D (fata aleasa)", self.cam_simulate, "F6")
        mv = mb.addMenu("&Vedere")
        for name, f in (("Izometric", "iso"), ("Sus", "sus"), ("Fata", "fata"), ("Dreapta", "dreapta"),
                        ("Spate", "spate"), ("Stanga", "stanga")):
            self.act(mv, name, lambda _=False, f=f: self.view(f))
        self.show_sk = self.act(mv, "Arata schitele", self.redraw, checkable=True, checked=True)
        self.show_raw = self.act(mv, "Arata semifabricatul brut", self.redraw, checkable=True, checked=True)
        mh = mb.addMenu("&Ajutor")
        self.act(mh, "Despre", self.about)
        tb = QtWidgets.QToolBar("Operatii")
        tb.setMovable(False)
        tb.setIconSize(QtCore.QSize(18, 18))
        self.addToolBar(tb)
        lab = QtWidgets.QLabel("ATELIER 3D")
        lab.setStyleSheet("color: white; font: bold 14px 'Segoe UI'; padding: 0 12px;")
        tb.addWidget(lab)
        tb.addAction("🗋 Nou", self.new_part)
        tb.addAction("📂 Deschide", self.open_dialog)
        tb.addAction("💾 Salveaza", self.save)
        tb.addAction("📐 Importa DXF", self.import_dxf)
        tb.addSeparator()
        for t in ("planare", "contur", "buzunar", "canal", "gauri", "brida"):
            tb.addAction(f"{OP_ICONS[t]} {C.OP_NAMES[t]}", lambda t=t: self.add_op(t))
        tb.addSeparator()
        tb.addAction("⚙ Program", self.cam_generate)
        tb.addAction("▶ Simulator", self.cam_simulate)
        tb.addSeparator()
        tb.addAction("⟲ Izometric", lambda: self.view("iso"))
        # stanga: arborele + proprietatile
        dock = QtWidgets.QDockWidget("Piesa", self)
        dock.setFeatures(QtWidgets.QDockWidget.NoDockWidgetFeatures)
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        v.setContentsMargins(6, 6, 6, 6)
        r = QtWidgets.QHBoxLayout()
        r.addWidget(QtWidgets.QLabel("Fata:"))
        self.face_cb = QtWidgets.QComboBox()
        self.face_cb.currentIndexChanged.connect(self.on_face)
        r.addWidget(self.face_cb, 1)
        v.addLayout(r)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.itemSelectionChanged.connect(self.on_tree)
        self.tree.setMinimumHeight(220)
        v.addWidget(self.tree, 2)
        self.props_box = QtWidgets.QGroupBox("Proprietati")
        self.props = QtWidgets.QFormLayout(self.props_box)
        sc = QtWidgets.QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.props_box)
        v.addWidget(sc, 3)
        dock.setWidget(w)
        dock.setMinimumWidth(380)
        self.addDockWidget(QtCore.Qt.LeftDockWidgetArea, dock)
        # dreapta: CAM
        cd = QtWidgets.QDockWidget("Program CNC", self)
        cd.setFeatures(QtWidgets.QDockWidget.DockWidgetClosable | QtWidgets.QDockWidget.DockWidgetMovable)
        cw = QtWidgets.QWidget()
        cv = QtWidgets.QVBoxLayout(cw)
        cv.setContentsMargins(6, 6, 6, 6)
        self.cam_info = QtWidgets.QLabel("")
        self.cam_info.setWordWrap(True)
        cv.addWidget(self.cam_info)
        rb = QtWidgets.QHBoxLayout()
        for t, f in (("⚙ Genereaza", self.cam_generate), ("💾 Salveaza", self.cam_save), ("▶ Simulator", self.cam_simulate)):
            b = QtWidgets.QPushButton(t)
            b.clicked.connect(f)
            rb.addWidget(b)
        cv.addLayout(rb)
        self.cam_tab = QtWidgets.QTableWidget(0, 4)
        self.cam_tab.setHorizontalHeaderLabels(["Operatie", "Scula", "S", "F"])
        self.cam_tab.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeToContents)
        self.cam_tab.horizontalHeader().setStretchLastSection(True)
        self.cam_tab.verticalHeader().setVisible(False)
        self.cam_tab.setEditTriggers(QtWidgets.QAbstractItemView.NoEditTriggers)
        cv.addWidget(self.cam_tab, 2)
        self.prog = QtWidgets.QPlainTextEdit()
        self.prog.setReadOnly(True)
        self.prog.setFont(QtGui.QFont("Consolas", 9))
        cv.addWidget(self.prog, 3)
        cd.setWidget(cw)
        cd.setMinimumWidth(380)
        self.addDockWidget(QtCore.Qt.RightDockWidgetArea, cd)
        self.cam_dock = cd
        # jos: note
        nd = QtWidgets.QDockWidget("Note", self)
        nd.setFeatures(QtWidgets.QDockWidget.NoDockWidgetFeatures)
        self.notes = QtWidgets.QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.notes.setMaximumHeight(110)
        nd.setWidget(self.notes)
        self.addDockWidget(QtCore.Qt.BottomDockWidgetArea, nd)
        self.status = self.statusBar()

    def act(self, menu, text, fn, key=None, checkable=False, checked=False):
        a = QtGui.QAction(text, self)
        if key:
            a.setShortcut(key)
        if checkable:
            a.setCheckable(True)
            a.setChecked(checked)
        a.triggered.connect(fn)
        menu.addAction(a)
        return a

    def update_title(self):
        n = os.path.basename(self.path) if self.path else "fara nume"
        self.setWindowTitle(f"{APP_NAME} {VERSIUNE} - {self.proj['nume']} ({n}){' *' if self.dirty else ''}")

    def faces(self):
        return C.MACHINE_FACES[self.proj["masina"]]

    def fill_faces(self):
        self.face_cb.blockSignals(True)
        self.face_cb.clear()
        for f in self.faces():
            b = f" (B{num(self.proj['B'].get(f, 0))})" if self.proj["masina"] == "fermat" else ""
            self.face_cb.addItem(C.FACES[f] + b, f)
        if self.cur_face not in self.faces():
            self.cur_face = self.faces()[0]
        self.face_cb.setCurrentIndex(self.faces().index(self.cur_face))
        self.face_cb.blockSignals(False)

    # ------------------------------------------------------------------ arbore + proprietati
    def fill_tree(self):
        self.tree.blockSignals(True)
        self.tree.clear()
        b = self.proj["bloc"]
        root = QtWidgets.QTreeWidgetItem([f"Bloc {num(b['L'])} x {num(b['W'])} x {num(b['H'])} - "
                                          f"{self.proj['material']}"])
        root.setData(0, QtCore.Qt.UserRole, ("bloc", None))
        self.tree.addTopLevelItem(root)
        sel = None
        for f in C.FACES:
            ops = [(k, op) for k, op in enumerate(self.proj["ops"]) if op["fata"] == f]
            sks = [(k, s) for k, s in enumerate(self.proj["schite"]) if s["fata"] == f]
            if f not in self.faces() and not ops:
                continue
            ok = f in self.faces()
            fi = QtWidgets.QTreeWidgetItem([f"Fata {C.FACES[f]}" + ("" if ok else "  - NU se poate pe masina aleasa")])
            fi.setData(0, QtCore.Qt.UserRole, ("fata", f))
            if not ok:
                fi.setForeground(0, QtGui.QBrush(QtGui.QColor("#c62828")))
            root.addChild(fi)
            for k, s in sks:
                it = QtWidgets.QTreeWidgetItem([f"📐 Schita {k + 1}: {s['fisier']} ({len(s['contururi'])} contururi, "
                                                f"{len(s['cercuri'])} cercuri)"])
                it.setData(0, QtCore.Qt.UserRole, ("schita", k))
                it.setForeground(0, QtGui.QBrush(QtGui.QColor(SKETCH_COLOR)))
                fi.addChild(it)
            for k, op in ops:
                it = QtWidgets.QTreeWidgetItem([op_title(self.proj, k + 1, op)])
                it.setData(0, QtCore.Qt.UserRole, ("op", k))
                if op.get("oprit"):
                    it.setForeground(0, QtGui.QBrush(QtGui.QColor("#999")))
                fi.addChild(it)
                if k == self.cur:
                    sel = it
        self.tree.expandAll()
        if sel is not None:
            self.tree.setCurrentItem(sel)
        self.tree.blockSignals(False)

    def on_tree(self):
        it = self.tree.currentItem()
        if it is None:
            return
        kind, v = it.data(0, QtCore.Qt.UserRole)
        if kind == "op":
            self.cur = v
            self.cur_face = self.proj["ops"][v]["fata"]
        elif kind == "fata":
            self.cur = None
            self.cur_face = v
        elif kind == "schita":
            self.cur = None
            self.cur_face = self.proj["schite"][v]["fata"]
        else:
            self.cur = None
        if self.cur_face in self.faces():
            self.face_cb.blockSignals(True)
            self.face_cb.setCurrentIndex(self.faces().index(self.cur_face))
            self.face_cb.blockSignals(False)
        self.fill_props(kind, v)
        self.redraw()

    def on_face(self, _i):
        self.cur_face = self.face_cb.currentData() or self.cur_face
        self.cur = None
        self.fill_props("fata", self.cur_face)
        self.redraw()

    def clear_props(self):
        while self.props.rowCount():
            self.props.removeRow(0)

    def fill_props(self, kind, v):
        self.clear_props()
        if kind == "op":
            op = self.proj["ops"][v]
            self.props_box.setTitle(f"{C.OP_NAMES[op['tip']]} - fata {C.FACES[op['fata']]}")
            fr = C.face_frame(self.proj, op["fata"])
            hint = QtWidgets.QLabel(f"Fata {C.FACES[op['fata']]}: {num(fr['w'])} x {num(fr['h'])} mm, originea in "
                                    "coltul stanga-jos (vazuta din afara), adancimile de la fata finita.")
            hint.setWordWrap(True)
            hint.setStyleSheet("color: #555;")
            self.props.addRow(hint)
            for key, lab, typ in FIELDS[op["tip"]]:
                if not self.field_visible(op, key):
                    continue
                self.props.addRow(lab + ":", self.make_field(op, key, typ))
        elif kind == "schita":
            s = self.proj["schite"][v]
            self.props_box.setTitle(f"Schita {v + 1} - fata {C.FACES[s['fata']]}")
            self.props.addRow("Fisier:", QtWidgets.QLabel(s["fisier"]))
            self.props.addRow("Contururi inchise:", QtWidgets.QLabel(str(len(s["contururi"]))))
            self.props.addRow("Cercuri:", QtWidgets.QLabel(", ".join(sorted({f"Ø{num(2 * r)}" for _c, r in
                                                                              s["cercuri"]})) or "-"))
            b = QtWidgets.QPushButton("Sterge schita")
            b.clicked.connect(lambda: self.del_sketch(v))
            self.props.addRow(b)
        elif kind == "fata":
            fr = C.face_frame(self.proj, v)
            self.props_box.setTitle(f"Fata {C.FACES[v]}")
            self.props.addRow("Marime:", QtWidgets.QLabel(f"{num(fr['w'])} x {num(fr['h'])} mm, "
                                                          f"grosime {num(fr['depth'])} mm"))
            if self.proj["masina"] == "fermat":
                sp = QtWidgets.QDoubleSpinBox()
                sp.setRange(-360, 360)
                sp.setValue(float(self.proj["B"].get(v, 0)))
                sp.valueChanged.connect(lambda x, f=v: self.set_B(f, x))
                self.props.addRow("Masa B [°]:", sp)
            lab = QtWidgets.QLabel("Adaugati operatii din bara de sus (se pun pe fata aleasa).")
            lab.setWordWrap(True)
            self.props.addRow(lab)
        else:
            self.props_box.setTitle("Semifabricat")
            b = self.proj["bloc"]
            self.props.addRow("Bloc:", QtWidgets.QLabel(f"{num(b['L'])} x {num(b['W'])} x {num(b['H'])} mm"))
            self.props.addRow("Masina:", QtWidgets.QLabel(C.MACHINE_NAMES[self.proj["masina"]]))
            self.props.addRow("Material:", QtWidgets.QLabel(self.proj["material"]))
            bt = QtWidgets.QPushButton("Modifica...")
            bt.clicked.connect(self.edit_block)
            self.props.addRow(bt)

    @staticmethod
    def field_visible(op, key):
        if op["tip"] == "buzunar":
            fm = op["forma"]
            return key in {"dreptunghi": ("forma", "x", "y", "L", "W", "R", "adancime"),
                           "cerc": ("forma", "x", "y", "D", "adancime"),
                           "schita": ("forma", "schita", "contururi", "adancime")}[fm]
        if op["tip"] == "gauri":
            if key == "puncte":
                return op.get("sursa", "lista") == "lista"
            if key == "schita":
                return op.get("sursa") == "schita"
            if key == "adancime":
                return not op.get("strapunsa")
            if key == "adancime_filet":
                return bool(op.get("filet"))
            if key == "adancime_lamaj":
                return float(op.get("lamaj") or 0) > 0
        return True

    def sketches_of(self, face):
        return [(k, s) for k, s in enumerate(self.proj["schite"]) if s["fata"] == face]

    def make_field(self, op, key, typ):
        if typ == "f":
            w = QtWidgets.QDoubleSpinBox()
            w.setRange(-10000, 10000)
            w.setDecimals(3)
            w.setValue(float(op.get(key) or 0))
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda x: self.set_val(op, key, round(float(x), 4)))
            return w
        if typ == "s":
            w = QtWidgets.QLineEdit(str(op.get(key) or ""))
            w.editingFinished.connect(lambda: self.set_val(op, key, w.text().strip(), refill=True))
            return w
        if typ == "b":
            w = QtWidgets.QCheckBox()
            w.setChecked(bool(op.get(key)))
            w.toggled.connect(lambda x: self.set_val(op, key, bool(x), refill=True))
            return w
        if typ == "t":
            w = QtWidgets.QPlainTextEdit(str(op.get(key) or ""))
            w.setMaximumHeight(90)
            w.textChanged.connect(lambda: self.set_val(op, key, w.toPlainText()))
            return w
        if typ in ("forma", "sursa"):
            w = QtWidgets.QComboBox()
            opts = [("dreptunghi", "Dreptunghi"), ("cerc", "Cerc"), ("schita", "Din schita DXF")] if typ == "forma" \
                else [("lista", "Lista de pozitii"), ("schita", "Cercurile din schita DXF")]
            for k, t in opts:
                w.addItem(t, k)
            w.setCurrentIndex([k for k, _t in opts].index(op.get(key) or opts[0][0]))
            w.currentIndexChanged.connect(lambda _i: self.set_val(op, key, w.currentData(), refill=True))
            return w
        if typ == "schita":
            w = QtWidgets.QComboBox()
            sks = self.sketches_of(op["fata"])
            w.addItem("(alegeti)", None)
            for k, s in sks:
                w.addItem(f"Schita {k + 1}: {s['fisier']}", k)
            if op.get("schita") is not None:
                i = w.findData(op["schita"])
                w.setCurrentIndex(max(i, 0))
            w.currentIndexChanged.connect(lambda _i: self.set_val(op, key, w.currentData(), refill=True))
            if not sks:
                w.setToolTip("Fata nu are schite: Fisier -> Importa DXF pe fata")
            return w
        if typ == "contur":
            w = QtWidgets.QComboBox()
            s = self.proj["schite"][op["schita"]] if op.get("schita") is not None else None
            for i, sg in enumerate(s["contururi"] if s else []):
                w.addItem(self.contour_text(i, sg), i)
            if s and op.get("contur", 0) < w.count():
                w.setCurrentIndex(op.get("contur", 0))
            w.currentIndexChanged.connect(lambda _i: self.set_val(op, key, w.currentData()))
            return w
        if typ == "contururi":
            w = QtWidgets.QListWidget()
            w.setMaximumHeight(150)
            s = self.proj["schite"][op["schita"]] if op.get("schita") is not None else None
            for i, sg in enumerate(s["contururi"] if s else []):
                it = QtWidgets.QListWidgetItem(self.contour_text(i, sg))
                it.setFlags(it.flags() | QtCore.Qt.ItemIsUserCheckable)
                it.setCheckState(QtCore.Qt.Checked if i in (op.get("contururi") or []) else QtCore.Qt.Unchecked)
                w.addItem(it)

            def ch(_it):
                self.set_val(op, key, [i for i in range(w.count()) if w.item(i).checkState() == QtCore.Qt.Checked])
            w.itemChanged.connect(ch)
            return w
        return QtWidgets.QLabel("?")

    @staticmethod
    def contour_text(i, sg):
        xs = [g["s"][0] for g in sg]
        ys = [g["s"][1] for g in sg]
        from shapely.geometry import Polygon
        a = Polygon(dm.segs_ring(sg)).area
        return (f"C{i + 1}: {num(max(xs) - min(xs))} x {num(max(ys) - min(ys))} la X{num(min(xs))} Y{num(min(ys))}, "
                f"aria {num(a)}")

    def set_val(self, op, key, val, refill=False):
        if op.get(key) == val:
            return
        op[key] = val
        if op["tip"] == "buzunar" and key == "forma" and val == "schita" and op.get("schita") is None:
            sk = self.sketches_of(op["fata"])
            op["schita"] = sk[0][0] if sk else None
        if op["tip"] == "gauri" and key == "sursa" and val == "schita" and op.get("schita") is None:
            sk = self.sketches_of(op["fata"])
            op["schita"] = sk[0][0] if sk else None
        self.changed()
        if refill:
            QtCore.QTimer.singleShot(0, lambda: (self.fill_props("op", self.cur) if self.cur is not None else None))

    def changed(self):
        self.dirty = True
        self.cam_ops = {}
        self.update_title()
        self.timer.start()

    # ------------------------------------------------------------------ operatii
    def add_op(self, tip):
        face = self.cur_face if self.cur_face in self.faces() else self.faces()[0]
        if tip == "brida" and self.proj["masina"] != "fidia":
            QtWidgets.QMessageBox.information(self, APP_NAME, "Bridele se pun pe fata Sus (centrul vertical Fidia).\n"
                                              "La Fermat piesa se prinde pe masa; zona de prindere nu se prelucreaza.")
            return
        if tip == "contur" and face != "sus":
            QtWidgets.QMessageBox.information(self, APP_NAME, "Conturul exterior se face de pe fata Sus (Fidia).")
            return
        op = default_op(self.proj, tip, face)
        if tip in ("contur",):
            sk = self.sketches_of(face)
            if not sk:
                QtWidgets.QMessageBox.information(self, APP_NAME, "Conturul exterior vine dintr-o schita DXF: "
                                                  "Fisier -> Importa DXF pe fata (Sus).")
                return
            op["schita"] = sk[-1][0]
            cs = self.proj["schite"][op["schita"]]["contururi"]
            from shapely.geometry import Polygon
            op["contur"] = max(range(len(cs)), key=lambda i: Polygon(dm.segs_ring(cs[i])).area) if cs else 0
        self.proj["ops"].append(op)
        self.cur = len(self.proj["ops"]) - 1
        self.changed()
        self.fill_tree()
        self.fill_props("op", self.cur)
        self.rebuild()

    def del_op(self):
        if self.cur is None:
            return
        del self.proj["ops"][self.cur]
        self.cur = None
        self.changed()
        self.fill_tree()
        self.clear_props()
        self.rebuild()

    def toggle_op(self):
        if self.cur is None:
            return
        op = self.proj["ops"][self.cur]
        op["oprit"] = not op.get("oprit")
        self.changed()
        self.rebuild()

    def move_op(self, d):
        k = self.cur
        if k is None or not 0 <= k + d < len(self.proj["ops"]):
            return
        o = self.proj["ops"]
        o[k], o[k + d] = o[k + d], o[k]
        self.cur = k + d
        self.changed()
        self.fill_tree()

    def set_B(self, face, val):
        self.proj["B"][face] = float(val)
        self.changed()
        self.fill_faces()

    def del_sketch(self, k):
        used = [i + 1 for i, op in enumerate(self.proj["ops"]) if op.get("schita") == k]
        if used:
            QtWidgets.QMessageBox.warning(self, APP_NAME, f"Schita e folosita de operatiile {used}.")
            return
        del self.proj["schite"][k]
        for op in self.proj["ops"]:
            if op.get("schita") is not None and op["schita"] > k:
                op["schita"] -= 1
        self.changed()
        self.fill_tree()
        self.rebuild()

    # ------------------------------------------------------------------ 3D
    def rebuild(self):
        t0 = time.time()
        msg = []
        try:
            self.part, err = C.build_solid(self.proj)
            msg += err
        except Exception as ex:
            self.part = None
            msg.append(f"Solidul nu s-a putut construi: {ex}")
        self.fill_tree()
        self.redraw()
        b = self.proj["bloc"]
        vol = self.part.volume if self.part is not None else 0
        self.status.showMessage(f"Piesa: {num(vol / 1000)} cm³ (blocul {num(b['L'] * b['W'] * b['H'] / 1000)} cm³), "
                                f"refacuta in {time.time() - t0:.2f} s")
        self.notes.setPlainText("\n".join(msg) if msg else "Fara erori. Click pe o operatie in arbore = proprietatile ei.")
        self.fill_faces()

    def redraw(self):
        pl = self.plotter
        for n in list(pl.actors):
            if n.startswith("a3d_"):
                pl.remove_actor(n, render=False)
        if self.part is not None:
            try:
                v, t = C.solid_mesh(self.part)
                mesh = pv.PolyData(v, np.hstack([np.full((len(t), 1), 3), t]).ravel())
                mesh = mesh.compute_normals(feature_angle=35, split_vertices=True)
                ac = pl.add_mesh(mesh, color=PART_COLOR, smooth_shading=True, specular=0.35, specular_power=18,
                                 ambient=0.22, name="a3d_part", render=False)
                mp = ac.GetMapper()
                mp.SetResolveCoincidentTopologyToPolygonOffset()
                mp.SetRelativeCoincidentTopologyPolygonOffsetParameters(2.0, 2.0)    # fetele putin in spate
                em = polylines_mesh(C.solid_edges(self.part))
                if em is not None:
                    ae = pl.add_mesh(em, color="#1d2733", line_width=1.6, name="a3d_edges", render=False)
                    me = ae.GetMapper()
                    me.SetResolveCoincidentTopologyToPolygonOffset()
                    me.SetRelativeCoincidentTopologyLineOffsetParameters(-2.0, -2.0)
            except Exception as ex:
                self.notes.appendPlainText(f"Afisare: {ex}")
        b = self.proj["bloc"]
        if self.show_raw.isChecked():
            pl.add_mesh(pv.Box((0, b["L"], 0, b["W"], -b["H"], 0)), style="wireframe", color="#7a8a9c",
                        line_width=1, opacity=0.5, name="a3d_raw", render=False)
        # schite, operatia aleasa, bride
        sk_lines, sel_lines = [], []
        if self.show_sk.isChecked():
            for s in self.proj["schite"]:
                fr = C.face_frame(self.proj, s["fata"])
                for sg in s["contururi"]:
                    sk_lines.append([C.to_world(fr, x, y, 0.05) for x, y in segs_points(sg)])
                for c, r in s["cercuri"]:
                    sk_lines.append([C.to_world(fr, x, y, 0.05) for x, y in
                                     segs_points(dm.circle_segs(c, r))])
        if self.cur is not None and self.cur < len(self.proj["ops"]):
            op = self.proj["ops"][self.cur]
            fr = C.face_frame(self.proj, op["fata"])
            for sg in C.op_contours(self.proj, op):
                sel_lines.append([C.to_world(fr, x, y, 0.1) for x, y in segs_points(sg)])
            for x, y in C.op_holes(self.proj, op):
                sel_lines.append([C.to_world(fr, px, py, 0.1) for px, py in
                                  segs_points(dm.circle_segs((x, y), float(op["D"]) / 2))])
        m = polylines_mesh(sk_lines)
        if m is not None:
            pl.add_mesh(m, color=SKETCH_COLOR, line_width=1.5, name="a3d_sketch", render=False)
        m = polylines_mesh(sel_lines)
        if m is not None:
            pl.add_mesh(m, color=SEL_COLOR, line_width=4, name="a3d_sel", render=False)
        for k, op in enumerate(self.proj["ops"]):
            if op["tip"] == "brida" and not op.get("oprit"):
                fr = C.face_frame(self.proj, op["fata"])
                p0 = C.to_world(fr, op["x"] - op["L"] / 2, op["y"] - op["W"] / 2, 0)
                p1 = C.to_world(fr, op["x"] + op["L"] / 2, op["y"] + op["W"] / 2, op["H"])
                lo, hi = np.minimum(p0, p1), np.maximum(p0, p1)
                pl.add_mesh(pv.Box((lo[0], hi[0], lo[1], hi[1], lo[2], hi[2])), color=CLAMP_COLOR, opacity=0.8,
                            name=f"a3d_clamp{k}", render=False)
        # etichetele fetelor masinii
        pts, labs = [], []
        for f in self.faces():
            fr = C.face_frame(self.proj, f)
            pts.append(C.to_world(fr, fr["w"] / 2, fr["h"] / 2, 0.06 * max(b["L"], b["W"], b["H"])))
            labs.append(C.FACES[f].upper() + (f"  B{num(self.proj['B'].get(f, 0))}" if self.proj["masina"] == "fermat"
                                              else ""))
        pl.add_point_labels(np.array(pts), labs, font_size=13, text_color="#1f3b57", shape_color="white",
                            shape_opacity=0.75, point_size=1, show_points=False, name="a3d_labels",
                            always_visible=True, render=False)
        if self.first_view:
            self.view("iso")
            self.first_view = False
        pl.render()

    def view(self, f):
        pl = self.plotter
        {"iso": lambda: pl.view_vector((-1, -1.4, 1.1), viewup=(0, 0, 1)),
         "sus": lambda: pl.view_xy(), "fata": lambda: pl.view_vector((0, -1, 0), viewup=(0, 0, 1)),
         "dreapta": lambda: pl.view_vector((1, 0, 0), viewup=(0, 0, 1)),
         "spate": lambda: pl.view_vector((0, 1, 0), viewup=(0, 0, 1)),
         "stanga": lambda: pl.view_vector((-1, 0, 0), viewup=(0, 0, 1))}[f]()
        pl.reset_camera()
        pl.render()

    # ------------------------------------------------------------------ fisiere
    def ask_discard(self):
        if not self.dirty:
            return True
        r = QtWidgets.QMessageBox.question(self, APP_NAME, "Proiectul are modificari nesalvate. Le salvati?",
                                           QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No |
                                           QtWidgets.QMessageBox.Cancel)
        if r == QtWidgets.QMessageBox.Cancel:
            return False
        if r == QtWidgets.QMessageBox.Yes:
            return self.save()
        return True

    def new_part(self):
        if not self.ask_discard():
            return
        d = NewDialog(self)
        if d.exec() != QtWidgets.QDialog.Accepted:
            return
        v = d.values()
        self.proj = C.new_project(v["L"], v["W"], v["H"], v["masina"])
        self.proj.update(nume=v["nume"], material=v["material"])
        self.path, self.dirty, self.cur, self.first_view = None, False, None, True
        self.cur_face = self.faces()[0]
        self.rebuild()
        self.update_title()

    def edit_block(self):
        d = NewDialog(self, self.proj)
        d.setWindowTitle("Semifabricat / masina")
        if d.exec() != QtWidgets.QDialog.Accepted:
            return
        v = d.values()
        self.proj["bloc"] = dict(L=v["L"], W=v["W"], H=v["H"])
        self.proj.update(nume=v["nume"], masina=v["masina"], material=v["material"])
        bad = [k + 1 for k, op in enumerate(self.proj["ops"]) if op["fata"] not in self.faces()]
        if bad:
            QtWidgets.QMessageBox.warning(self, APP_NAME, f"Operatiile {bad} sunt pe fete pe care masina aleasa nu "
                                          "le poate prelucra (rosu in arbore).")
        self.first_view = True
        self.changed()
        self.rebuild()

    def open_dialog(self):
        if not self.ask_discard():
            return
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Deschide proiect", self.folder(),
                                                     "Proiect Atelier 3D (*.a3d)")
        if p:
            self.open_project(p)

    def open_project(self, p):
        try:
            with open(p, encoding="utf-8") as f:
                self.proj = json.load(f)
        except Exception as ex:
            QtWidgets.QMessageBox.critical(self, APP_NAME, f"Nu pot citi proiectul:\n{ex}")
            return
        self.path, self.dirty, self.cur, self.first_view = p, False, None, True
        self.cur_face = self.faces()[0]
        self.rebuild()
        self.update_title()

    def folder(self):
        return os.path.dirname(self.path) if self.path else os.path.join(BASE, "piese3d")

    def save(self):
        if not self.path:
            return self.save_as()
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.proj, f, ensure_ascii=False, indent=1)
        self.dirty = False
        self.update_title()
        self.status.showMessage(f"Salvat: {self.path}")
        return True

    def save_as(self):
        os.makedirs(self.folder(), exist_ok=True)
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Salveaza proiect",
                                                     os.path.join(self.folder(), self.proj["nume"] + ".a3d"),
                                                     "Proiect Atelier 3D (*.a3d)")
        if not p:
            return False
        self.path = p
        return self.save()

    def import_dxf(self):
        face = self.cur_face if self.cur_face in self.faces() else self.faces()[0]
        p, _ = QtWidgets.QFileDialog.getOpenFileName(self, f"DXF pe fata {C.FACES[face]}", self.folder(),
                                                     "Desene (*.dxf *.pld)")
        if not p:
            return
        d = QtWidgets.QDialog(self)
        d.setWindowTitle("Pozitia desenului pe fata")
        lay = QtWidgets.QFormLayout(d)
        fr = C.face_frame(self.proj, face)
        lay.addRow(QtWidgets.QLabel(f"Fata {C.FACES[face]} ({num(fr['w'])} x {num(fr['h'])} mm). Originea desenului "
                                    "se pune in punctul dX, dY al fetei\n(0, 0 = coltul stanga-jos)."))
        cb = QtWidgets.QComboBox()
        for f in self.faces():
            cb.addItem(C.FACES[f], f)
        cb.setCurrentIndex(self.faces().index(face))
        dx, dy, rot = (NewDialog.spin(0) for _ in range(3))
        for s_ in (dx, dy, rot):
            s_.setRange(-5000, 5000)
        lay.addRow("Fata:", cb)
        lay.addRow("dX [mm]:", dx)
        lay.addRow("dY [mm]:", dy)
        lay.addRow("Rotire [°]:", rot)
        bb = QtWidgets.QDialogButtonBox(QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel)
        bb.accepted.connect(d.accept)
        bb.rejected.connect(d.reject)
        lay.addRow(bb)
        if d.exec() != QtWidgets.QDialog.Accepted:
            return
        try:
            sk = C.sketch_from_dxf(p, dx.value(), dy.value(), rot.value())
        except Exception as ex:
            QtWidgets.QMessageBox.critical(self, APP_NAME, f"Nu pot citi desenul:\n{ex}")
            return
        sk["fata"] = cb.currentData()
        self.proj["schite"].append(sk)
        self.cur_face = sk["fata"]
        self.changed()
        self.rebuild()
        self.status.showMessage(f"Schita {sk['fisier']}: {len(sk['contururi'])} contururi, {len(sk['cercuri'])} "
                                f"cercuri pe fata {C.FACES[sk['fata']]}")

    def export(self, kind):
        if self.part is None:
            return
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, f"Export {kind.upper()}",
                                                     os.path.join(self.folder(), f"{self.proj['nume']}.{kind}"),
                                                     f"{kind.upper()} (*.{kind})")
        if not p:
            return
        from build123d import export_step, export_stl
        (export_step if kind == "step" else export_stl)(self.part, p)
        self.status.showMessage(f"Scris: {p}")

    # ------------------------------------------------------------------ CAM
    def cam_settings(self, face, doc):
        fermat = self.proj["masina"] == "fermat"
        return dict(z0=0.0, zend=100.0, smax=dm.FERMAT_SMAX["ax"] if fermat else 8000, zs=25.0,
                    name=(self.proj["nume"] + "_" + C.FACES[face]).upper()[:24], piece=self.proj["nume"],
                    origin=f"FATA {C.FACES[face].upper()}: COLT STANGA-JOS, Z0 PE FATA FINITA", coolant=True,
                    comments=True, incr=False, nnum=True, ij_incr=False, machine=self.proj["masina"], head="ax",
                    B=float(self.proj["B"].get(face, 0)) if fermat else 0.0, extents=None, blank3d=C.feat_blank(doc))

    def cam_generate(self):
        face = self.cur_face if self.cur_face in self.faces() else self.faces()[0]
        try:
            ops, notes, doc = C.face_ops(self.proj, face)
        except Exception as ex:
            QtWidgets.QMessageBox.critical(self, APP_NAME, f"Operatiile automate:\n{ex}")
            return None
        s = self.cam_settings(face, doc)
        lines = (dm.heidenhain_program if self.proj["masina"] == "fermat" else dm.fidia_program)(ops, s)
        self.cam_ops[face] = (ops, s, doc, lines)
        self.cam_tab.setRowCount(len(ops))
        for i, op in enumerate(ops):
            for j, v in enumerate((op["label"], f"T{op['T']} Ø{num(op['D'])} {op.get('tool', '')}",
                                   str(op.get("S", "")), str(op.get("F", "")))):
                self.cam_tab.setItem(i, j, QtWidgets.QTableWidgetItem(v))
        self.prog.setPlainText("\n".join(lines))
        self.cam_info.setText(f"<b>{C.MACHINE_NAMES[self.proj['masina']]}</b><br>Fata {C.FACES[face]}"
                              + (f", masa B{num(s['B'])}" if s["B"] or self.proj["masina"] == "fermat" else "")
                              + f": {len(ops)} operatii, {len(lines)} linii.")
        self.notes.setPlainText("\n".join(notes) if notes else "Operatiile automate: fara observatii.")
        self.cam_dock.show()
        return ops

    def cam_save(self):
        face = self.cur_face if self.cur_face in self.faces() else self.faces()[0]
        if face not in self.cam_ops and self.cam_generate() is None:
            return
        lines = self.cam_ops[face][3]
        ext = "H" if self.proj["masina"] == "fermat" else "nc"
        p, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Salveaza programul", os.path.join(
            self.folder(), f"{self.proj['nume']}_{C.FACES[face]}.{ext}"), f"Program (*.{ext})")
        if p:
            with open(p, "w", encoding="ascii", errors="replace", newline="\r\n") as f:
                f.write("\n".join(lines) + "\n")
            self.status.showMessage(f"Program scris: {p}")

    def cam_simulate(self, open_browser=True):
        face = self.cur_face if self.cur_face in self.faces() else self.faces()[0]
        if face not in self.cam_ops and self.cam_generate() is None:
            return None
        ops, s, doc, _lines = self.cam_ops[face]
        s = dict(s, target3d=C.feat_target(doc, 0.0))
        fermat = self.proj["masina"] == "fermat"
        data = (dm.fermat_sim_data if fermat else dm.fidia_sim_data)(ops, s, None)
        dm._SIM["data"] = data
        folder = dm.SIM_DIRS[1 if fermat else 0]
        url = f"http://127.0.0.1:{dm.sim_server()}/{folder}/index.html?abateri=1&t={int(time.time())}"
        if open_browser:
            webbrowser.open(url)
        self.status.showMessage(f"Simulator deschis in browser: {url}")
        return url

    def about(self):
        QtWidgets.QMessageBox.about(self, APP_NAME, f"<b>{APP_NAME} {VERSIUNE}</b><br>Piese prelucrate dintr-un bloc "
                                    "de metal: Fidia (3 axe, fata Sus) si Fermat WFT 13 (4 axe, masa indexata B).<br>"
                                    "Solide OpenCASCADE (build123d), vedere VTK.")

    def closeEvent(self, ev):
        if self.ask_discard():
            self.plotter.close()
            ev.accept()
        else:
            ev.ignore()


def main():
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setFont(QtGui.QFont("Segoe UI", 10))
    w = MainWindow(sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].endswith(".a3d") else None)
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
