# -*- coding: utf-8 -*-
"""Workbench-ul "Stante": comenzile, panoul de parametri si constructia stantei in documentul FreeCAD.

Calculul (recunoasterea operatiilor, pasii, constructia, contururile) il face Stanta Studio, cu Python-ul
sistemului (wb_calc.py), pentru ca FreeCAD nu are bibliotecile lui (ezdxf). Modelul 3D se construieste aici, in
documentul deschis, cu aceleasi functii ca proiectul FreeCAD al aplicatiei (fc_stanta.build_3d); plansele de
executie se fac de FreeCAD pe consola, in fundal (mult mai repede decat in fereastra), si se unesc intr-un PDF.
"""
import importlib
import json
import os
import subprocess
import sys
import tempfile

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

WB_DIR = os.path.dirname(os.path.abspath(__file__))
SOURCES = [("demo", "Exemplu (placa cu gauri)"), ("tola", "Tola stator + rotor (exemplu)"),
           ("ei", "Tola E (transformator)"), ("dxf", "Desen de produs DXF ..."),
           ("stanta", "Proiect Stanta Studio (.stanta) ...")]
UPPER_GROUPS = ("Partea_superioara", "Elemente_standard_sus")
_RUNNING = []                   # procesele de calcul pornite (pastrate in viata pana la sfarsit)


def icon(name):
    return os.path.join(WB_DIR, "icons", name + ".svg")


def say(msg):
    App.Console.PrintMessage("Stante: " + msg + "\n")


# ------------------------------------------------------------ configuratia (scrisa la instalare)
def config():
    """-> (folderul Stanta Studio, Python-ul sistemului)."""
    c = {}
    p = os.path.join(WB_DIR, "stante_cfg.json")
    if os.path.isfile(p):
        try:
            c = json.load(open(p, encoding="utf-8"))
        except Exception:
            c = {}
    studio = c.get("studio") or os.environ.get("STANTA_STUDIO", "")
    python = c.get("python") or os.environ.get("STANTA_PYTHON", "")
    return studio, python


def check_config():
    studio, python = config()
    bad = []
    if not studio or not os.path.isfile(os.path.join(studio, "wb_calc.py")):
        bad.append(f"folderul Stanta Studio ({studio or 'nesetat'})")
    if not python or not os.path.isfile(python):
        bad.append(f"Python-ul sistemului ({python or 'nesetat'})")
    if bad:
        QtWidgets.QMessageBox.warning(Gui.getMainWindow(), "Stante",
                                      "Workbench-ul nu gaseste " + " si ".join(bad) + ".\n\nRulati din nou "
                                      "instaleaza_workbench.py din folderul Stanta Studio.")
        return False
    return True


def fc_module():
    """fc_stanta.py din Stanta Studio (constructia pieselor si plansele), reincarcat la fiecare folosire."""
    studio, _ = config()
    if studio not in sys.path:
        sys.path.insert(0, studio)
    os.environ.pop("STANTA_JSON", None)
    import fc_stanta
    return importlib.reload(fc_stanta)


# ------------------------------------------------------------ calculul (Python-ul sistemului, in fundal)
class Bridge(QtCore.QObject):
    """Porneste wb_calc.py; on_line(text) pentru fiecare mesaj de progres, on_done(raspuns) la sfarsit."""

    def __init__(self, req, on_line, on_done):
        super().__init__()
        studio, python = config()
        self.tmp = tempfile.mkdtemp(prefix="stante_wb_")
        req = dict(req, result=os.path.join(self.tmp, "r.json"))
        q = os.path.join(self.tmp, "q.json")
        with open(q, "w", encoding="utf-8") as fh:
            json.dump(req, fh)
        self.req, self.on_line, self.on_done, self.buf = req, on_line, on_done, ""
        self.p = QtCore.QProcess(self)
        env = QtCore.QProcessEnvironment.systemEnvironment()
        for k in ("PYTHONHOME", "PYTHONPATH", "STANTA_JSON"):   # Python-ul sistemului, nu cel al FreeCAD
            env.remove(k)
        env.insert("PYTHONIOENCODING", "utf-8")
        self.p.setProcessEnvironment(env)
        self.p.setWorkingDirectory(studio)
        self.p.setProcessChannelMode(QtCore.QProcess.MergedChannels)
        self.p.readyReadStandardOutput.connect(self._read)
        self.p.finished.connect(self._fin)
        _RUNNING.append(self)
        self.p.start(python, [os.path.join(studio, "wb_calc.py"), q])

    def _read(self):
        self.buf += bytes(self.p.readAllStandardOutput()).decode("utf-8", "replace")
        *lines, self.buf = self.buf.split("\n")
        for ln in lines:
            ln = ln.rstrip()
            if ln.startswith("@@ "):
                self.on_line(ln[3:])
            elif ln:
                App.Console.PrintLog("wb_calc: " + ln + "\n")

    def _fin(self, *a):
        self._read()
        r = self.req["result"]
        try:
            out = json.load(open(r, encoding="utf-8"))
        except Exception:
            out = dict(ok=False, error="Calculul s-a oprit fara raspuns (vezi Report view).")
        try:
            self.on_done(out)
        finally:
            if self in _RUNNING:
                _RUNNING.remove(self)


# ------------------------------------------------------------ stanta din documentul activ
def find_stanta(doc=None):
    doc = doc or App.ActiveDocument
    if doc is None:
        return None
    for o in doc.Objects:
        if o.TypeId == "App::DocumentObjectGroup" and hasattr(o, "StantaParametri"):
            return o
    return None


def _clear_group(doc, grp):
    for o in list(grp.OutListRecursive):
        try:
            doc.removeObject(o.Name)
        except Exception:
            pass


def build_in_document(out, src, panel_state):
    """Raspunsul calculului (cu modelul) -> piesele 3D in documentul activ (sau intr-unul nou)."""
    fc = fc_module()
    fc.load_model(out["model"])
    doc = App.ActiveDocument
    grp = find_stanta(doc)
    if doc is None or (grp is None and doc.Objects):
        safe = "".join(c if c.isalnum() else "_" for c in out["name"]) or "Stanta"
        doc = App.newDocument("Stanta_" + safe)
        grp = None
    if grp is None:
        grp = doc.addObject("App::DocumentObjectGroup", "Stanta")
        for k, t in (("StantaSursa", "App::PropertyString"), ("StantaFisier", "App::PropertyString"),
                     ("StantaParametri", "App::PropertyString"), ("StantaRezumat", "App::PropertyString"),
                     ("StantaDeschisa", "App::PropertyFloat")):
            grp.addProperty(t, k, "Stanta")
    else:
        _clear_group(doc, grp)
    grp.Label = "Stanta " + out["name"]
    grp.StantaSursa = src.get("kind", "demo")
    grp.StantaFisier = src.get("path", "") or ""
    grp.StantaParametri = json.dumps(panel_state)
    grp.StantaRezumat = json.dumps(out["summary"])
    grp.StantaDeschisa = 0.0
    say(f"construiesc {len(fc.M['parts'])} piese si {len(fc.M['hw'])} elemente de asamblare ...")
    fc.build_3d(doc, parent=grp)
    doc.recompute()
    try:
        v = Gui.activeDocument().activeView()
        v.viewIsometric()
        Gui.SendMsgToActiveView("ViewFit")
    except Exception:
        pass
    return doc, grp


def apply_colors(doc):
    """Culorile salvate de FreeCAD pe consola (proprietatile Culoare / Transparenta) -> vederea 3D."""
    for o in doc.Objects:
        vo = getattr(o, "ViewObject", None)
        if vo is None:
            continue
        if hasattr(o, "Culoare"):
            try:
                vo.ShapeColor = tuple(o.Culoare)[:3]
                vo.Transparency = int(getattr(o, "Transparenta", 0))
            except Exception:
                pass
        if not o.Visibility:
            vo.Visibility = False


# ------------------------------------------------------------ panoul de parametri
class StantaPanel:
    """Panoul din stanga (Task panel): piesa, materialul, grosimea, jocul, placile, tipul stantei; butoanele
    Calculeaza / Construieste 3D / Planse de executie / Export DXF + fisa PDF."""

    def __init__(self, state=None):
        self.busy = False
        self.out = None
        w = QtWidgets.QWidget()
        w.setWindowTitle("Stanta")
        lay = QtWidgets.QVBoxLayout(w)
        f = QtWidgets.QFormLayout()
        f.setRowWrapPolicy(QtWidgets.QFormLayout.WrapAllRows)     # eticheta deasupra: incape in orice latime
        lay.addLayout(f)
        self.cb_src = QtWidgets.QComboBox()
        for k, t in SOURCES:
            self.cb_src.addItem(t, k)
        f.addRow("Piesa", self.cb_src)
        h = QtWidgets.QHBoxLayout()
        self.ed_path = QtWidgets.QLineEdit()
        self.ed_path.setPlaceholderText("fisierul piesei (DXF) sau al proiectului (.stanta)")
        b = QtWidgets.QPushButton("...")
        b.setMaximumWidth(30)
        b.clicked.connect(self.browse)
        h.addWidget(self.ed_path)
        h.addWidget(b)
        f.addRow("Fisier", h)
        self.ed_name = QtWidgets.QLineEdit()
        f.addRow("Nume", self.ed_name)
        self.cb_mat = QtWidgets.QComboBox()
        self.cb_mat.addItem("(din piesa / implicit)", "")
        f.addRow("Material", self.cb_mat)
        self.ed = {}
        for k, t, d, tip in (("s", "Grosimea tablei s [mm]", "", "gol = implicit (exemplu 1,5; tole 0,5)"),
                             ("zp", "Joc total [% din s]", "auto", "auto = din tabelul materialelor"),
                             ("Hd", "Placa activa H [mm]", "30", "grosimea placii taietoare / matritei; auto = calcul"),
                             ("lseg", "Segment placa activa max [mm]", "300",
                              "placa taietoare mai lunga se imparte in segmente calite"),
                             ("posturi", "Numar de posturi", "auto", "auto = optim; 1 = stanta combinata")):
            e = QtWidgets.QLineEdit(d)
            e.setToolTip(tip)
            e.setPlaceholderText(tip)
            self.ed[k] = e
            f.addRow(t, e)
        self.cb_presa = QtWidgets.QComboBox()
        self.cb_presa.addItems(["automata", "manuala"])
        f.addRow("Presa", self.cb_presa)
        self.ck_pil = QtWidgets.QCheckBox("piloti de centrare")
        self.ck_pil.setChecked(True)
        self.ck_kn = QtWidgets.QCheckBox("cutit de pas")
        self.ck_kn.setChecked(True)
        h2 = QtWidgets.QHBoxLayout()
        h2.addWidget(self.ck_pil)
        h2.addWidget(self.ck_kn)
        f.addRow("", h2)
        g = QtWidgets.QGridLayout()
        self.bt = {}
        for i, (k, t, ic) in enumerate((("calc", "Calculeaza", "stante_calc"),
                                        ("b3d", "Construieste 3D", "stante_3d"),
                                        ("planse", "Planse de executie", "stante_planse"),
                                        ("export", "Export DXF + fisa PDF", "stante_export"))):
            bt = QtWidgets.QPushButton(QtGui.QIcon(icon(ic)), t)
            bt.clicked.connect(getattr(self, "do_" + k))
            g.addWidget(bt, i, 0)
            self.bt[k] = bt
        lay.addLayout(g)
        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMinimumHeight(200)
        lay.addWidget(self.log)
        self.form = w
        self.cb_src.currentIndexChanged.connect(self.src_changed)
        self._load_materials()
        if state:
            self.set_state(state)
        self.src_changed()

    # ---- Task panel
    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Close

    def reject(self):
        Gui.Control.closeDialog()
        return True

    def accept(self):
        return self.reject()

    # ---- starea panoului
    def _load_materials(self):
        def done(out):
            cur = self.cb_mat.currentData()
            for m in out.get("materials", []):
                self.cb_mat.addItem(m, m)
            if cur:
                i = self.cb_mat.findData(cur)
                if i >= 0:
                    self.cb_mat.setCurrentIndex(i)
            if self._pending_mat:
                i = self.cb_mat.findData(self._pending_mat)
                if i >= 0:
                    self.cb_mat.setCurrentIndex(i)
        self._pending_mat = None
        Bridge({"cmd": "info"}, lambda m: None, done)

    def state(self):
        return dict(src=self.cb_src.currentData(), path=self.ed_path.text().strip(), name=self.ed_name.text().strip(),
                    mat=self.cb_mat.currentData() or "", presa=self.cb_presa.currentText(),
                    pilots=self.ck_pil.isChecked(), knife=self.ck_kn.isChecked(),
                    **{k: e.text().strip() for k, e in self.ed.items()})

    def set_state(self, st):
        i = self.cb_src.findData(st.get("src", "demo"))
        self.cb_src.setCurrentIndex(max(0, i))
        self.ed_path.setText(st.get("path", ""))
        self.ed_name.setText(st.get("name", ""))
        self._pending_mat = st.get("mat") or None
        i = self.cb_mat.findData(st.get("mat", ""))
        if i >= 0:
            self.cb_mat.setCurrentIndex(i)
        self.cb_presa.setCurrentText(st.get("presa", "automata"))
        self.ck_pil.setChecked(bool(st.get("pilots", True)))
        self.ck_kn.setChecked(bool(st.get("knife", True)))
        for k, e in self.ed.items():
            if k in st:
                e.setText(str(st[k]))

    def src_changed(self, *a):
        k = self.cb_src.currentData()
        self.ed_path.setEnabled(k in ("dxf", "stanta"))

    def browse(self):
        k = self.cb_src.currentData()
        flt = "Proiect Stanta Studio (*.stanta)" if k == "stanta" else "Desen DXF (*.dxf)"
        p, _ = QtWidgets.QFileDialog.getOpenFileName(Gui.getMainWindow(), "Piesa", self.ed_path.text(), flt)
        if p:
            self.ed_path.setText(p)
            if k not in ("dxf", "stanta"):
                self.cb_src.setCurrentIndex(self.cb_src.findData("stanta" if p.lower().endswith(".stanta")
                                                                 else "dxf"))

    def request(self, cmd, out_dir=None):
        st = self.state()
        prm = {}
        for k in ("s", "zp", "Hd", "lseg", "posturi"):
            v = st[k].replace(",", ".")
            if v and v.lower() != "auto":
                prm[k] = v
            elif k != "s":
                prm[k] = "auto"
        if st["mat"]:
            prm["mat"] = st["mat"]
        prm.update(presa=st["presa"], pilots=st["pilots"], knife=st["knife"])
        req = {"cmd": cmd, "src": {"kind": st["src"], "path": st["path"]}, "prm": prm, "name": st["name"]}
        if out_dir:
            req["out"] = out_dir
        return req, st

    # ---- jurnal
    def line(self, t):
        self.log.appendPlainText(t)
        self.log.verticalScrollBar().setValue(self.log.verticalScrollBar().maximum())
        QtWidgets.QApplication.processEvents()

    def set_busy(self, b):
        self.busy = b
        for bt in self.bt.values():
            bt.setEnabled(not b)
        if b:
            QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        else:
            QtWidgets.QApplication.restoreOverrideCursor()

    def show_summary(self, s):
        L = [f"{'Stanta combinata' if s['comb'] else 'Stanta progresiva'}: {s['nst']} "
             f"{'posturi' if s['nst'] > 1 else 'post'}, {len(s['ops'])} operatii",
             f"material {s['mat']}, s = {s['s']} mm, joc z = {s['z']:.3f} (j = {s['j']:.3f} pe parte)",
             f"pas p = {s['p']:.2f} mm, banda B = {s['B']:.2f} mm",
             f"forta F = {s['F']:.1f} kN, presa >= {s['Fpresa']:.0f} kN",
             f"placa activa {s['PL'][0]:.0f} x {s['PL'][1]:.0f} x {s['Hd']:.0f} mm"
             + (f", inaltimea inchisa {s['Hinch']:.0f} mm" if s.get("Hinch") else ""), "", "Operatii:"]
        for o in s["ops"]:
            L.append(f"  pasul {o['step']}: {o['id']} {o['kind']}  ({o['F']:.1f} kN)")
        L += ["", "Placi:"] + [f"  {p['title']}  {p['dims']}  ({p['mat']})" for p in s["plates"]]
        if s["screws"]:
            L += ["", "Prindere:"] + [f"  {a}: {b}" for a, b in s["screws"]]
        if s["warn"]:
            L += ["", "Atentie:"] + ["  " + w for w in s["warn"]]
        self.line("\n".join(L))

    # ---- actiuni
    def _run(self, cmd, after, out_dir=None):
        if self.busy or not check_config():
            return
        req, st = self.request(cmd, out_dir)
        self.log.clear()
        self.set_busy(True)

        def done(out):
            self.set_busy(False)
            if not out.get("ok"):
                if out.get("summary"):
                    self.show_summary(out["summary"])
                self.line("EROARE: " + str(out.get("error", "")))
                if out.get("trace"):
                    App.Console.PrintError(out["trace"] + "\n")
                return
            self.out = out
            if not self.ed_name.text().strip():
                self.ed_name.setText(out.get("name", ""))
            after(out, req, st)
        Bridge(req, self.line, done)

    def do_calc(self):
        self._run("calc", lambda out, req, st: self.show_summary(out["summary"]))

    def do_b3d(self):
        def after(out, req, st):
            self.show_summary(out["summary"])
            self.line("")
            self.line("Construiesc modelul 3D in document ...")
            self.set_busy(True)
            try:
                build_in_document(out, req["src"], dict(st, name=out["name"]))
                self.line("Gata: modelul 3D este in document (grupul Stanta).")
            except Exception as ex:
                import traceback
                App.Console.PrintError(traceback.format_exc())
                self.line(f"EROARE la constructie: {ex}")
            finally:
                self.set_busy(False)
        self._run("calc", after)

    def _ask_dir(self, sub):
        name = self.ed_name.text().strip() or "stanta"
        doc = App.ActiveDocument
        base = os.path.dirname(doc.FileName) if doc is not None and doc.FileName else \
            os.path.join(os.path.expanduser("~"), "Documents")
        d = QtWidgets.QFileDialog.getExistingDirectory(Gui.getMainWindow(), "Folderul in care se scriu fisierele",
                                                       base)
        if not d:
            return None
        return os.path.join(d, sub.format(name="".join(c if c.isalnum() or c in "-_" else "_" for c in name)))

    def do_planse(self):
        out_dir = self._ask_dir("stanta_{name}_freecad")
        if not out_dir:
            return

        def after(out, req, st):
            pdf = [f for f in out.get("files", []) if f.lower().endswith(".pdf")]
            fcstd = [f for f in out.get("files", []) if f.lower().endswith(".fcstd")]
            self.line(f"Gata: {out.get('pages', 0)} planse in {out.get('folder')}")
            if pdf:
                os.startfile(pdf[0])
            if fcstd:
                r = QtWidgets.QMessageBox.question(
                    Gui.getMainWindow(), "Stante", "Plansele sunt in PDF (deschis acum).\n\nDeschid si proiectul "
                    "FreeCAD cu plansele TechDraw? (la stantele mari, FreeCAD recalculeaza vederile cateva minute)")
                if r == QtWidgets.QMessageBox.Yes:
                    d = App.openDocument(fcstd[0])
                    apply_colors(d)
        self._run("desene", after, out_dir)

    def do_export(self):
        out_dir = self._ask_dir("stanta_{name}")
        if not out_dir:
            return

        def after(out, req, st):
            self.line(f"Gata: {len(out.get('files', []))} fisiere in {out.get('folder')}")
            for f in out.get("files", []):
                self.line("  " + os.path.basename(f))
            os.startfile(out["folder"])
        self._run("export", after, out_dir)


def show_panel(p):
    """Panoul in Task view; latimea panoului lateral (Combo view) se mareste ca sa incapa campurile."""
    if Gui.Control.activeDialog():
        Gui.Control.closeDialog()
    Gui.Control.showDialog(p)

    def widen():
        mw = Gui.getMainWindow()
        for d in mw.findChildren(QtWidgets.QDockWidget):
            if d.isVisible() and d.isAncestorOf(p.form) and d.width() < 430:
                mw.resizeDocks([d], [430], QtCore.Qt.Horizontal)
    QtCore.QTimer.singleShot(0, widen)
    return p


# ------------------------------------------------------------ comenzile
class _Cmd:
    name, text, tip, ic = "", "", "", ""
    need = False

    def GetResources(self):
        return {"Pixmap": icon(self.ic), "MenuText": self.text, "ToolTip": self.tip}

    def IsActive(self):
        return (find_stanta() is not None) if self.need else True


class CmdNew(_Cmd):
    name, ic = "Stante_Noua", "stante_noua"
    text, tip = "Stanta noua ...", "Alegeti piesa (exemplu, tola sau desen DXF) si parametrii; calcul, 3D, planse"

    def Activated(self):
        show_panel(StantaPanel())


class CmdParams(_Cmd):
    name, ic, need = "Stante_Parametri", "stante_calc", True
    text, tip = "Parametrii stantei ...", "Modificati parametrii stantei din document si refaceti-o"

    def Activated(self):
        g = find_stanta()
        try:
            st = json.loads(g.StantaParametri or "{}")
        except Exception:
            st = {}
        p = show_panel(StantaPanel(st))
        try:
            p.show_summary(json.loads(g.StantaRezumat))
        except Exception:
            pass


class CmdOpen(_Cmd):
    name, ic, need = "Stante_Deschide", "stante_deschide", True
    text, tip = "Deschide / inchide stanta", "Ridica partea de sus a stantei (vedere de montaj) sau o coboara"

    def Activated(self):
        g = find_stanta()
        doc = g.Document
        try:
            H = float(json.loads(g.StantaRezumat).get("Hinch") or 150.0)
        except Exception:
            H = 150.0
        dz = 0.0 if g.StantaDeschisa else round(0.8 * H)
        delta = dz - g.StantaDeschisa
        ups = [o for o in g.OutListRecursive if o.TypeId == "App::DocumentObjectGroup"
               and (o.Name in UPPER_GROUPS or o.Label in UPPER_GROUPS)]
        for grp in ups:
            for o in grp.Group:
                if hasattr(o, "Placement"):
                    pl = o.Placement
                    pl.Base.z += delta
                    o.Placement = pl
        g.StantaDeschisa = dz
        doc.recompute()


class CmdStudio(_Cmd):
    name, ic = "Stante_Studio", "stante"
    text, tip = "Deschide Stanta Studio", "Aplicatia completa: simularea benzii, desenele 2D, baza de desene"

    def Activated(self):
        if not check_config():
            return
        studio, python = config()
        exe = python.replace("python.exe", "pythonw.exe")
        if not os.path.isfile(exe):
            exe = python
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONHOME", "PYTHONPATH")}
        args = [exe, os.path.join(studio, "stanta_studio.py")]
        g = find_stanta()
        if g is not None and g.StantaFisier and os.path.isfile(g.StantaFisier):
            args.append(g.StantaFisier)
        subprocess.Popen(args, cwd=studio, env=env)


class CmdHelp(_Cmd):
    name, ic = "Stante_Manual", "stante_manual"
    text, tip = "Manualul", "Manualul Stanta Studio (PDF)"

    def Activated(self):
        studio, _ = config()
        p = os.path.join(studio, "Manual_Stanta_Studio.pdf")
        if os.path.isfile(p):
            os.startfile(p)


COMMANDS = [CmdNew, CmdParams, CmdOpen, CmdStudio, CmdHelp]


def register():
    names = []
    for c in COMMANDS:
        Gui.addCommand(c.name, c())
        names.append(c.name)
    return names
