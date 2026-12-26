# -*- coding: utf-8 -*-
"""Workbench-ul "Stante": comenzile, legatura cu calculul si constructia stantei in documentul FreeCAD (panoul pe
etape este in stante_ghid.py, desenul benzii in stante_banda.py).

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
UPPER_GROUPS = ("Partea_superioara", "Elemente_standard_sus")
PANEL = None                    # panoul deschis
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
def _clean_env():
    env = QtCore.QProcessEnvironment.systemEnvironment()
    for k in ("PYTHONHOME", "PYTHONPATH", "STANTA_JSON"):   # Python-ul sistemului, nu cel al FreeCAD
        env.remove(k)
    env.insert("PYTHONIOENCODING", "utf-8")
    return env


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
        self.p.setProcessEnvironment(_clean_env())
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


class Calc(QtCore.QObject):
    """wb_calc.py --server: porneste o singura data si raspunde rapid. Cererile stau la rand; una noua din acelasi
    grup (ex. "plan") o inlocuieste pe cea care inca asteapta."""
    _one = None

    @classmethod
    def get(cls):
        if cls._one is None:
            cls._one = cls()
        return cls._one

    def __init__(self):
        super().__init__()
        self.p, self.q, self.cur, self.buf = None, [], None, b""
        self.tmp = tempfile.mkdtemp(prefix="stante_wb_")
        QtWidgets.QApplication.instance().aboutToQuit.connect(self.stop)

    def _start(self):
        studio, python = config()
        self.p, self.buf = QtCore.QProcess(self), b""
        self.p.setProcessEnvironment(_clean_env())
        self.p.setWorkingDirectory(studio)
        self.p.readyReadStandardOutput.connect(self._read)
        self.p.readyReadStandardError.connect(self._read_err)
        self.p.finished.connect(self._died)
        self.p.start(python, [os.path.join(studio, "wb_calc.py"), "--server"])

    def _read_err(self):
        App.Console.PrintLog("wb_calc: " + bytes(self.p.readAllStandardError()).decode("utf-8", "replace") + "\n")

    def ask(self, req, on_done, on_line=None, group=None):
        if group:
            self.q = [r for r in self.q if r[3] != group]
        self.q.append((dict(req, result=os.path.join(self.tmp, "r.json")), on_done, on_line, group))
        self._next()

    def _next(self):
        if self.cur is not None or not self.q:
            return
        self.cur = self.q.pop(0)
        if self.p is None:
            self._start()
        self.p.write((json.dumps(self.cur[0]) + "\n").encode("ascii"))

    def _read(self):
        self.buf += bytes(self.p.readAllStandardOutput())
        *lines, self.buf = self.buf.split(b"\n")
        for ln in lines:
            ln = ln.decode("utf-8", "replace").rstrip()
            if ln.startswith("@@R "):
                self._answer(json.loads(ln[4:]))
            elif ln.startswith("@@ ") and self.cur and self.cur[2]:
                self.cur[2](ln[3:])

    def _answer(self, out):
        cur, self.cur = self.cur, None
        try:
            if cur:
                cur[1](out)
        except Exception:
            import traceback
            App.Console.PrintError(traceback.format_exc())
        self._next()

    def _died(self, *a):
        p, self.p = self.p, None
        if p is not None:
            p.deleteLater()
        if self.cur is not None:
            self._answer(dict(ok=False, error="Calculul s-a oprit (vezi Report view). Verificati instalarea Stanta Studio."))

    def stop(self):
        if self.p is not None:
            p, self.p, self.cur, self.q = self.p, None, None, []
            p.finished.disconnect()
            p.closeWriteChannel()
            if not p.waitForFinished(1500):
                p.kill()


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


PROPS = (("StantaSursa", "String"), ("StantaFisier", "String"), ("StantaParametri", "String"), ("StantaRezumat", "String"),
         ("StantaCheie", "String"), ("StantaDeschisa", "Float"))


def _props(grp):
    for k, t in PROPS:
        if not hasattr(grp, k):
            grp.addProperty("App::Property" + t, k, "Stanta")


def new_group(doc):
    grp = doc.addObject("App::DocumentObjectGroup", "Stanta")
    _props(grp)
    return grp


def build_in_group(model, doc, grp, say_=None):
    """Modelul calculat (fisier JSON) -> piesele 3D in grupul Stanta al documentului."""
    fc = fc_module()
    if say_:
        fc.status = say_
    fc.load_model(model)
    _props(grp)
    _clear_group(doc, grp)
    grp.StantaDeschisa = 0.0
    fc.build_3d(doc, parent=grp)
    doc.recompute()


def show_die(grp, on):
    """Ascunde / arata piesele stantei (la etapele cu desenul benzii se vede numai desenul)."""
    for o in grp.OutListRecursive:
        vo = getattr(o, "ViewObject", None)
        if vo is None or o.TypeId == "App::DocumentObjectGroup":
            continue
        aux = any(q.TypeId == "App::DocumentObjectGroup" and "Ajutatoare" in q.Label for q in o.InList)
        want = on and not aux
        if vo.Visibility != want:
            vo.Visibility = want


def set_transparency(grp, tr, cine=0):
    """Transparenta placilor si a elementelor de asamblare (cine: 0 = toate, 1 = sus, 2 = jos); poansoanele raman pline."""
    for g in grp.OutListRecursive:
        if g.TypeId != "App::DocumentObjectGroup":
            continue
        sus = any(k in (g.Name, g.Label) for k in UPPER_GROUPS)
        if not sus and not g.Label.startswith(("Partea_inferioara", "Elemente_standard_jos")):
            continue
        val = tr if cine == 0 or (cine == 1) == sus else 0
        for o in g.Group:
            vo = getattr(o, "ViewObject", None)
            if vo is None or o.Label.startswith(("Poanson ", "Pilot")) or not hasattr(vo, "Transparency"):
                continue
            if vo.Transparency != val:
                vo.Transparency = val


def close_die(grp):
    """Documente vechi salvate cu stanta deschisa: partea de sus revine la locul ei."""
    dz = getattr(grp, "StantaDeschisa", 0.0)
    if not dz:
        return
    for g in grp.OutListRecursive:
        if g.TypeId == "App::DocumentObjectGroup" and (g.Name in UPPER_GROUPS or g.Label in UPPER_GROUPS):
            for o in g.Group:
                if hasattr(o, "Placement"):
                    pl = o.Placement
                    pl.Base.z -= dz
                    o.Placement = pl
    grp.StantaDeschisa = 0.0


# ------------------------------------------------------------ panoul
def _grip(ov, w):
    """Latimea unui panou suprapus (overlay): FreeCAD o schimba numai prin marginea lui de tragere."""
    g = next((c for c in ov.findChildren(QtWidgets.QWidget) if "SizeGrip" in c.metaObject().className()), None)
    if g is None:
        return
    left = ov.mapTo(ov.window(), ov.rect().center()).x() < ov.window().width() / 2
    p = ov.mapToGlobal(QtCore.QPoint(w if left else ov.width() - w, ov.height() // 2))
    Qt = QtCore.Qt
    QtWidgets.QApplication.sendEvent(g, QtGui.QMouseEvent(
        QtCore.QEvent.MouseMove, QtCore.QPointF(g.mapFromGlobal(p)), QtCore.QPointF(p), Qt.NoButton, Qt.LeftButton,
        Qt.NoModifier))


def make_room(form, width=400, height=640):
    """Loc pentru panou, oricum sunt asezate ferestrele FreeCAD -> functia care reface asezarea dinainte."""
    dock = sp = ov = None
    w = form.parentWidget()
    while w is not None:
        n = w.metaObject().className()
        if dock is None and isinstance(w, QtWidgets.QDockWidget):
            dock = w
        elif n == "Gui::OverlaySplitter":
            sp = w
        elif n == "Gui::OverlayTabWidget":
            ov = w
        w = w.parentWidget()
    undo = []
    if dock is None:
        return lambda: None
    if ov is None:                                          # panou obisnuit, prins de marginea ferestrei
        mw = Gui.getMainWindow()
        for size, need, way in ((dock.width, width, QtCore.Qt.Horizontal), (dock.height, height, QtCore.Qt.Vertical)):
            old = size()
            if old < need:
                mw.resizeDocks([dock], [need], way)
                new = size()
                undo.append(lambda s=size, o=old, n=new, d=way: abs(s() - n) < 6 and mw.resizeDocks([dock], [o], d))
    else:
        old, sizes = ov.width(), sp.sizes() if sp is not None else []
        i = sp.indexOf(dock) if sp is not None else -1
        if old < width - 10:
            _grip(ov, width)
            undo.append(lambda: abs(ov.width() - width) < 12 and _grip(ov, old))
        if i >= 0 and len([q for q in sizes if q]) > 1 and sizes[i] < height:
            tot = sum(sizes)
            rest = max(120, tot - height)                   # arborele Model ramane vizibil dedesubt
            k = rest / max(1, tot - sizes[i])
            sp.setSizes([tot - rest if j == i else int(q * k) for j, q in enumerate(sizes)])
            undo.append(lambda: sp.setSizes(sizes))

    def back():
        for f in undo:
            try:
                f()
            except Exception:
                pass
    return back


def show_panel(state=None, stage=0):
    """Deschide panoul pe etape (sau trece panoul deschis la etapa ceruta)."""
    global PANEL
    import stante_ghid
    if PANEL is not None:
        PANEL.set_stage(stage)
        return PANEL
    if Gui.Control.activeDialog():
        QtWidgets.QMessageBox.information(Gui.getMainWindow(), "Stante", "Inchideti intai panoul deschis (Close).")
        return None
    import stante_extern
    if state is None and stante_extern.simulabila() is not None:      # stanta proiectata in alta parte: numai simularea
        return stante_extern.show(stante_extern.simulabila())
    if not check_config():
        return None
    g = find_stanta()
    if state is None and g is not None:
        try:
            state = json.loads(g.StantaParametri or "{}") or None
        except Exception:
            state = None
        _props(g)
        close_die(g)
    if App.ActiveDocument is None:              # fara document FreeCAD nu arata panoul
        App.newDocument("Stanta")
    PANEL = p = stante_ghid.GhidPanel(state, stage)
    if g is not None:
        p.doc, p.built = g.Document, g.StantaCheie or None
    elif not App.ActiveDocument.Objects:
        p.doc = App.ActiveDocument
    Gui.Control.showDialog(p)

    def widen():
        if PANEL is p:
            p.room = make_room(p.form)
            QtCore.QTimer.singleShot(200, lambda: PANEL is p and p.draw(True))
    QtCore.QTimer.singleShot(150, widen)
    return p


def auto_panel():
    """La alegerea workbench-ului: fara document -> panoul gol; cu un desen 2D deschis -> panoul cu piesa din el."""
    doc = App.ActiveDocument
    import stante_extern
    if doc is None or stante_extern.simulabila(doc) is not None:
        return show_panel()
    import stante_ghid
    if find_stanta(doc) is None and not Gui.Selection.getSelection():
        obs = stante_ghid._shapes(doc.Objects)
        if obs and all(stante_ghid._loose(o) for o in obs) and stante_ghid.drawing_objects(doc):
            return take_drawing(doc)


def take_drawing(doc):
    import stante_ghid
    try:
        src, s = stante_ghid.piece_from_drawing(stante_ghid.drawing_objects(doc), doc.Label)
    except Exception:
        return show_panel()                     # desen fara contur inchis: panoul gol, motivul se vede la buton
    p = show_panel()
    if p is not None:
        p.set_source(src, s)
    return p


# ------------------------------------------------------------ comenzile
class _Cmd:
    name, text, tip, ic = "", "", "", ""

    def GetResources(self):
        return {"Pixmap": icon(self.ic), "MenuText": self.text, "ToolTip": self.tip}

    def IsActive(self):
        return True


class CmdNew(_Cmd):
    name, ic = "Stante_Noua", "stante_noua"
    text, tip = "Stanta noua", "Incepe o stanta noua, intr-un document nou"

    def Activated(self):
        if PANEL is not None:
            PANEL.reject()
        if App.ActiveDocument is not None and find_stanta() is not None:
            App.newDocument("Stanta")
        show_panel()


class _Stage(_Cmd):
    n = 0

    def IsActive(self):
        return self.n == 0 or find_stanta() is not None

    def Activated(self):
        show_panel(None, self.n)


class CmdS1(_Stage):
    n, name, ic = 0, "Stante_Piesa", "stante_1"
    text, tip = "1. Piesa", "Desenul piesei, materialul si grosimea"


class CmdS2(_Stage):
    n, name, ic = 1, "Stante_Banda", "stante_2"
    text, tip = "2. Banda", "Asezarea piesei pe banda"


class CmdS3(_Stage):
    n, name, ic = 2, "Stante_Pasii", "stante_3"
    text, tip = "3. Pasii", "Ce se taie la fiecare pas; poansoanele se muta cu mouse-ul"


class CmdS4(_Stage):
    n, name, ic = 3, "Stante_3D", "stante_4"
    text, tip = "4. Stanta 3D", "Construieste stanta in document; deschidere si simulare"


class CmdS5(_Stage):
    n, name, ic = 4, "Stante_Desene", "stante_5"
    text, tip = "5. Desene", "Planse de executie, DXF, fisa de calcul"


class CmdSim(_Cmd):
    name, ic = "Stante_Simulare", "stante_3d"
    text, tip = "Simularea cursei", "Pentru o stanta proiectata separat, cu simularea scrisa in document"

    def IsActive(self):
        import stante_extern
        return PANEL is None and App.ActiveDocument is not None and stante_extern.simulabila() is not None

    def Activated(self):
        show_panel()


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


COMMANDS = [CmdNew, CmdS1, CmdS2, CmdS3, CmdS4, CmdS5, None, CmdSim, CmdStudio, CmdHelp]


def register():
    names = []
    for c in COMMANDS:
        if c is None:
            names.append("Separator")
            continue
        Gui.addCommand(c.name, c())
        names.append(c.name)
    return names
