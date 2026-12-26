# -*- coding: utf-8 -*-
"""Panoul ghidat al workbench-ului "Stante": 1 Piesa > 2 Banda > 3 Pasii > 4 Stanta 3D > 5 Desene.

Calculul il face Stanta Studio (stante_wb.Calc = wb_calc.py --server, cu Python-ul sistemului); desenul benzii si
mutarea poansoanelor sunt in stante_banda.py; stanta 3D se construieste in documentul FreeCAD."""
import json
import math
import os

import FreeCAD as App
import FreeCADGui as Gui
from PySide import QtCore, QtGui, QtWidgets

import stante_banda as sb
import stante_sim
import stante_wb as wb

num = sb.num
Qt = QtCore.Qt
STAGES = ["Piesa", "Banda", "Pasii", "Stanta 3D", "Desene"]
HINTS = ["Alegeti piesa, apoi materialul si grosimea tablei.",
         "Alegeti asezarea piesei pe banda. Prima varianta consuma cea mai putina tabla.",
         "Trageti cu mouse-ul un poanson de pe banda in alt pas. Verde = se poate, rosu = ordine gresita.",
         "Stanta se construieste in documentul FreeCAD. La Simulare se vad banda, piesele si deseurile care cad.",
         "Scoateti plansele de executie, fisierele DXF si fisa de calcul."]
FIELDS = ("s", "zp", "a", "b", "ang", "kw", "dmin", "Fnom", "Hd", "Hb", "lseg", "h", "alfa", "kr")
CHECKS = {"pilots": True, "knife": True, "crest": True, "hull": False}
CSS = """
QPushButton { min-width: 0px; }
QPushButton#pas { min-width: 0px; padding: 6px 0px; border: 1px solid #b8c4d0; border-radius: 4px; background: #eef2f6; color: #26323e; }
QPushButton#pas:checked { background: #1f5fa8; color: white; border-color: #1f5fa8; font-weight: bold; }
QPushButton#pas:disabled { color: #a3adb7; }
QPushButton#mare { min-width: 0px; padding: 9px; font-weight: bold; background: #1f5fa8; color: white; border-radius: 4px; border: none; }
QPushButton#mare:hover { background: #2a72c4; }
QPushButton#mare:disabled { background: #c9d2da; color: #7b8791; }
QLabel#titlu { font-size: 15px; font-weight: bold; }
QLabel#stare { border-radius: 4px; padding: 7px; background: #eef2f6; color: #26323e; }
QToolButton#avansat { border: none; font-weight: bold; padding: 4px 0px; }
"""


# ------------------------------------------------------------ piesa din FreeCAD
def _plane(face):
    """Reperul plan al fetei: (origine, u, v), cu u, v aliniate cu axele globale cand se poate."""
    n = face.normalAt(*[sum(q) / 2 for q in (face.ParameterRange[:2], face.ParameterRange[2:])])
    for d in (App.Vector(1, 0, 0), App.Vector(0, 1, 0)):
        if abs(n.dot(d)) < 0.9:
            u = (d - n * n.dot(d)).normalize()
            break
    return face.CenterOfMass, u, n.cross(u)


def _wire_segs(wire, to2d):
    """Conturul (Wire) -> elementele exacte (linii + arce); celelalte curbe devin linii scurte (0,01 mm)."""
    out = []
    for e in wire.OrderedEdges:
        a, b = e.ParameterRange
        rev = e.Orientation == "Reversed"
        if rev:
            a, b = b, a
        P = lambda t: to2d(e.valueAt(t))
        c = e.Curve
        if c.TypeId == "Part::GeomLine":
            out.append({"k": "L", "s": P(a), "e": P(b)})
        elif c.TypeId == "Part::GeomCircle":
            C, m = to2d(c.Center), (a + b) / 2
            cuts = [a, m, b] if e.isClosed() else [a, b]
            for t0, t1 in zip(cuts, cuts[1:]):
                s, q, f = P(t0), P((t0 + t1) / 2), P(t1)
                ccw = (q[0] - s[0]) * (f[1] - q[1]) - (q[1] - s[1]) * (f[0] - q[0]) > 0
                out.append({"k": "A", "s": s, "e": f, "c": C, "R": c.Radius, "ccw": ccw})
        else:
            pts = [to2d(v) for v in e.discretize(Deflection=0.01)]
            if math.dist(pts[0], P(a)) > math.dist(pts[-1], P(a)):
                pts.reverse()
            out += [{"k": "L", "s": p, "e": q} for p, q in zip(pts, pts[1:]) if math.dist(p, q) > 1e-7]
    for i, g in enumerate(out):                       # capetele legate exact
        g["s"] = out[i - 1]["e"]
    return out


def _shapes(objs):
    """Obiectele cu geometrie din lista (grupurile si straturile desfacute)."""
    out, seen = [], set()

    def add(o):
        if o.Name in seen:
            return
        seen.add(o.Name)
        shp = getattr(o, "Shape", None)
        if shp is not None and not shp.isNull() and shp.Edges:
            out.append(o)
        else:
            for q in getattr(o, "Group", None) or ():
                add(q)
    for o in objs:
        add(o)
    return out


def _loose(o):
    """Element de desen (linie, arc, polilinie importate din DXF), nu schita sau corp."""
    return not o.Shape.Faces and not o.isDerivedFrom("Sketcher::SketchObject")


def drawing_objects(doc=None):
    """Elementele vizibile ale desenului 2D deschis in FreeCAD (planul XY)."""
    doc = doc or App.ActiveDocument
    if doc is None:
        return []
    return [o for o in _shapes(doc.Objects) if _loose(o) and getattr(o.ViewObject, "Visibility", True)
            and max(abs(o.Shape.BoundBox.ZMin), abs(o.Shape.BoundBox.ZMax)) < 1e-6]


def piece_from_drawing(objs, name):
    """Linii si arce separate (desen DXF deschis in FreeCAD) -> contururile inchise ale piesei."""
    import Part
    wires = [Part.Wire(q) for q in Part.sortEdges([e for o in objs for e in o.Shape.Edges])]
    shut = [w for w in wires if w.isClosed()]
    if not shut:
        raise ValueError("Desenul nu are niciun contur inchis. Verificati colturile: liniile trebuie sa se atinga.")
    to2d = lambda p: (round(p.x, 7), round(p.y, 7))
    return dict(kind="segs", name=name, segs=[_wire_segs(w, to2d) for w in shut]), None


def piece_from_selection():
    """Schita / fata / piesa selectata in FreeCAD -> (sursa pentru calcul, grosimea sau None)."""
    import Part
    sel = Gui.Selection.getSelectionEx()
    obs = _shapes([q.Object for q in sel])
    if not sel or obs and all(_loose(o) for o in obs):      # desen DXF deschis: un click pe el inseamna tot desenul
        draw = obs if len(obs) > 1 else drawing_objects(sel[0].Document if sel else None)
        if draw:
            return piece_from_drawing(draw, draw[0].Document.Label)
    if not sel:
        raise ValueError("Selectati intai in FreeCAD piesa: o schita, o fata plana sau un corp de tabla.")
    ob = sel[0].Object
    shp = getattr(ob, "Shape", None)
    if shp is None or shp.isNull():
        raise ValueError(f"{ob.Label} nu are geometrie.")
    face = next((q for q in sel[0].SubObjects if q.ShapeType == "Face"), None)
    s = None
    if face is None and shp.Faces:
        flat = [f for f in shp.Faces if f.Surface.TypeId == "Part::GeomPlane"]
        if not flat:
            raise ValueError(f"{ob.Label} nu are nicio fata plana.")
        face = max(flat, key=lambda f: f.Area)
    if face is not None:
        if face.Surface.TypeId != "Part::GeomPlane":
            raise ValueError("Fata selectata nu este plana.")
        org, u, v = _plane(face)
        wires = face.Wires
        if shp.Solids:
            n = u.cross(v)
            h = [q.Point.dot(n) for q in shp.Vertexes]
            s = round(max(h) - min(h), 3) or None
    else:
        wires = [w for w in shp.Wires if w.isClosed()]
        if not wires:
            raise ValueError(f"{ob.Label} nu are contururi inchise.")
        f = Part.Face(max(wires, key=lambda w: w.BoundBox.DiagonalLength))
        org, u, v = _plane(f)
        if f.normalAt(0, 0).z < 0:
            v = v * -1
    to2d = lambda p: (round((p - org).dot(u), 7), round((p - org).dot(v), 7))
    return dict(kind="segs", name=ob.Label, segs=[_wire_segs(w, to2d) for w in wires]), s


# ------------------------------------------------------------ panoul
class Fold(QtWidgets.QWidget):
    def __init__(self, title):
        super().__init__()
        v = QtWidgets.QVBoxLayout(self)
        v.setContentsMargins(0, 4, 0, 0)
        self.b = QtWidgets.QToolButton(objectName="avansat", text="Avansat: " + title, checkable=True)
        self.b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.b.setArrowType(Qt.RightArrow)
        self.w = QtWidgets.QWidget()
        self.form = QtWidgets.QFormLayout(self.w)
        self.form.setContentsMargins(12, 0, 0, 0)
        self.w.hide()
        self.b.toggled.connect(lambda on: (self.w.setVisible(on), self.b.setArrowType(Qt.DownArrow if on else Qt.RightArrow)))
        v.addWidget(self.b)
        v.addWidget(self.w)


class GhidPanel:
    """Task panel. Starea completa (piesa, parametrii, pasii mutati) se pastreaza in grupul Stanta din document."""

    def __init__(self, state=None, stage=0):
        self.src, self.src_name, self.steps, self.undo = None, "", None, []
        self.res, self.summary, self.err = None, None, ""
        self.stage, self.busy, self.quiet, self.wait = 0, False, True, 0
        self.fresh = False                          # piesa noua: materialul / grosimea vin de la calcul
        self.plan = self.motion = self.sim = self.doc = None
        self.one = False                            # simularea: numai o cursa
        self.vkey = self.built = None
        self.opened = False
        self.room = lambda: None                    # reface asezarea ferestrelor FreeCAD la inchidere
        self.form = QtWidgets.QWidget()
        self.form.setWindowTitle("Stanta")
        self.form.setWindowIcon(QtGui.QIcon(wb.icon("stante")))
        self.form.setStyleSheet(CSS)
        self._build()
        self.t_calc = QtCore.QTimer(self.form, singleShot=True, interval=350, timeout=self.calc)
        self.t_sim = QtCore.QTimer(self.form, interval=33, timeout=self._sim_tick)
        self.calcq = wb.Calc.get()
        self.calcq.ask({"cmd": "info"}, self._info)
        if state:
            self.set_state(state)
        self.quiet = False
        self.set_stage(stage if self.src else 0)
        if self.src:
            self.calc()

    # ---- constructia panoului
    def _btn(self, text, fn, big=False, tip="", ic=None):
        b = QtWidgets.QPushButton(text)
        if big:
            b.setObjectName("mare")
        if ic:
            b.setIcon(QtGui.QIcon(wb.icon(ic)))
        b.setToolTip(tip)
        b.clicked.connect(lambda *_: fn())
        return b

    def _edit(self, form, key, label, tip="gol = calculat de program"):
        e = QtWidgets.QLineEdit()
        e.setPlaceholderText("auto")
        e.setToolTip(tip)
        e.textEdited.connect(lambda *_: self.changed())
        self.ed[key] = e
        form.addRow(label, e)

    def _check(self, key, label):
        c = QtWidgets.QCheckBox(label)
        c.setChecked(CHECKS[key])
        c.toggled.connect(lambda *_: self.changed(reset=key in ("crest", "hull")))
        self.ck[key] = c
        return c

    def _combo(self, items, fn=None):
        c = QtWidgets.QComboBox()
        c.setSizeAdjustPolicy(QtWidgets.QComboBox.AdjustToMinimumContentsLengthWithIcon)
        c.addItems(items)
        c.currentIndexChanged.connect(lambda *_: (fn or self.changed)())
        return c

    def _build(self):
        lay = QtWidgets.QVBoxLayout(self.form)
        lay.setSpacing(8)
        h = QtWidgets.QHBoxLayout()
        h.setSpacing(3)
        self.bar = []
        for i, t in enumerate(STAGES):
            b = QtWidgets.QPushButton(f"{i + 1}\n{t}", objectName="pas", checkable=True)
            b.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Preferred)
            b.clicked.connect(lambda *_, i=i: self.set_stage(i))
            h.addWidget(b, 1)
            self.bar.append(b)
        lay.addLayout(h)
        h = QtWidgets.QHBoxLayout()
        self.b_back = self._btn("◀ Inapoi", lambda: self.set_stage(self.stage - 1))
        self.b_next = self._btn("Inainte ▶", lambda: self.set_stage(self.stage + 1), True)
        h.addWidget(self.b_back, 1)
        h.addWidget(self.b_next, 2)
        lay.addLayout(h)                            # sus: se vad si cand panoul nu incape pe inaltime
        self.l_title = QtWidgets.QLabel(objectName="titlu")
        self.l_hint = QtWidgets.QLabel(wordWrap=True)
        lay.addWidget(self.l_title)
        lay.addWidget(self.l_hint)
        self.ed, self.ck, self.pages = {}, {}, []
        for f in (self._p_piece, self._p_strip, self._p_steps, self._p_die, self._p_out):
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(0, 0, 0, 0)
            f(v)
            lay.addWidget(w)
            self.pages.append(w)
        self.l_state = QtWidgets.QLabel(objectName="stare", wordWrap=True)
        self.l_state.setTextFormat(Qt.RichText)
        lay.addWidget(self.l_state)
        lay.addStretch(1)
        P = QtWidgets.QSizePolicy                   # panoul se poate ingusta oricat (latimea o da FreeCAD)
        for w in self.form.findChildren(QtWidgets.QPushButton) + self.form.findChildren(QtWidgets.QLabel):
            if isinstance(w.parent(), QtWidgets.QComboBox):
                continue
            if isinstance(w, QtWidgets.QPushButton) or w.wordWrap():
                q = w.sizePolicy()
                q.setHorizontalPolicy(P.Ignored)
                w.setSizePolicy(q)
        for w in self.form.findChildren(QtWidgets.QComboBox):
            w.setMinimumContentsLength(6)
            w.setSizePolicy(P.Expanding, P.Fixed)
        for w in self.form.findChildren(QtWidgets.QLineEdit):
            w.setMinimumWidth(50)
        self.lst.setMinimumWidth(100)
        self.tree.setMinimumWidth(100)
        self.lst.setWordWrap(True)

    def _p_piece(self, v):
        v.addWidget(self._btn("Deschide desenul piesei (DXF) ...", self.open_dxf, ic="stante_deschide"))
        v.addWidget(self._btn("Ia piesa din FreeCAD", self.take_selection, ic="stante_selectie",
                              tip="Desenul DXF deschis in FreeCAD sau piesa selectata: schita, fata plana, corp de tabla"))
        h = QtWidgets.QHBoxLayout()
        b = QtWidgets.QPushButton("Exemple")
        m = QtWidgets.QMenu(b)
        for k, t in (("demo", "Placa cu gauri"), ("tola", "Tola de motor (stator + rotor)"), ("ei", "Tola E (transformator)")):
            m.addAction(t, lambda k=k: self.set_source(dict(kind=k)))
        b.setMenu(m)
        h.addWidget(b)
        h.addWidget(self._btn("Proiect .stanta ...", self.open_project))
        v.addLayout(h)
        self.l_piece = QtWidgets.QLabel("Nicio piesa aleasa.", wordWrap=True)
        v.addWidget(self.l_piece)
        f = QtWidgets.QFormLayout()
        self.cb_mat = self._combo([])
        f.addRow("Material", self.cb_mat)
        self._edit(f, "s", "Grosimea tablei [mm]", "Grosimea tablei din care se taie piesa")
        v.addLayout(f)
        a = Fold("jocul de taiere")
        self._edit(a.form, "zp", "Joc total [% din s]", "gol = din tabelul materialelor")
        v.addWidget(a)

    def _p_strip(self, v):
        self.lst = QtWidgets.QListWidget()
        self.lst.setIconSize(QtCore.QSize(120, 54))
        self.lst.setMinimumHeight(180)
        self.lst.itemClicked.connect(self.on_variant)
        v.addWidget(self.lst)
        v.addWidget(self._check("pilots", "Piloti (centreaza banda in gauri)"))
        v.addWidget(self._check("knife", "Cutit de pas (opreste banda la pas)"))
        a = Fold("punti si unghi")
        for k, t in (("a", "Punte intre piese a [mm]"), ("b", "Punte laterala b [mm]"), ("ang", "Unghi piesa [grade]"),
                     ("kw", "Latimea cutitului [mm]")):
            self._edit(a.form, k, t)
        v.addWidget(a)

    def _p_steps(self, v):
        f = QtWidgets.QFormLayout()
        self.cb_post = self._combo(["auto (cat mai putini)", "1 - stanta combinata"] + [str(k) for k in range(2, 13)],
                                   lambda: self.changed(reset=True))
        f.addRow("Numar de pasi", self.cb_post)
        v.addLayout(f)
        self.tree = QtWidgets.QTreeWidget()
        self.tree.setHeaderLabels(["Operatia", "Pas", "Forta"])
        self.tree.setRootIsDecorated(False)
        self.tree.setMinimumHeight(150)
        self.tree.header().setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        self.tree.header().setStretchLastSection(False)
        for c in (1, 2):
            self.tree.header().setSectionResizeMode(c, QtWidgets.QHeaderView.ResizeToContents)
        self.tree.itemClicked.connect(lambda it, *_: self.pick(it.data(0, Qt.UserRole)))
        v.addWidget(self.tree)
        h = QtWidgets.QHBoxLayout()
        self.b_l = self._btn("◀ Mai devreme", lambda: self.nudge(-1))
        self.b_r = self._btn("Mai tarziu ▶", lambda: self.nudge(1))
        h.addWidget(self.b_l)
        h.addWidget(self.b_r)
        v.addLayout(h)
        h = QtWidgets.QHBoxLayout()
        self.b_auto = self._btn("Propunere", self.auto, tip="Revine la impartirea optima")
        self.b_undo = self._btn("↶ Anuleaza", self.undo_move)
        h.addWidget(self.b_auto)
        h.addWidget(self.b_undo)
        v.addLayout(h)
        self.ck_grp = QtWidgets.QCheckBox("Muta impreuna gaurile identice")
        self.ck_grp.setChecked(True)
        self.ck_grp.toggled.connect(self._grouped)
        v.addWidget(self.ck_grp)
        a = Fold("perete minim, presa, tole")
        self._edit(a.form, "dmin", "Perete minim in placa [mm]")
        self.cb_presa = self._combo(["automata, cu banda", "manuala, semifabricat"])
        self.cb_presa.setToolTip("Conteaza numai la stanta combinata (1 pas)")
        a.form.addRow("Presa (la 1 pas)", self.cb_presa)
        self._edit(a.form, "Fnom", "Forta presei [kN]", "Avertizeaza daca presa nu ajunge")
        a.form.addRow(self._check("crest", "Crestaturi separate (tole)"))
        a.form.addRow(self._check("hull", "Crestaturi si pe contur necircular (E)"))
        v.addWidget(a)

    def _p_die(self, v0):
        self.w_die = QtWidgets.QWidget()            # datele stantei: ascunse cat merge simularea
        v = QtWidgets.QVBoxLayout(self.w_die)
        v.setContentsMargins(0, 0, 0, 0)
        v0.addWidget(self.w_die)
        f = QtWidgets.QFormLayout()
        self.cb_col = self._combo(["2 coloane pe diagonala", "2 coloane in spate", "4 coloane"])
        f.addRow("Coloane", self.cb_col)
        self._edit(f, "Hd", "Placa taietoare H [mm]", "Uzual 30 mm; gol = calculata din forta")
        self._edit(f, "masa", "Deschiderea mesei [mm]", "Gaura din masa presei prin care cad piesele: 600 sau 800x500; "
                   "0 = masa plina.\nDe ea depinde cat se incovoaie placile. Gol = cat gaurile de cadere")
        v.addLayout(f)
        a = Fold("placa de baza, segmente, degajare")
        self._edit(a.form, "Hb", "Placa de baza jos [mm]", "gol = aleasa ca muchia taietoare sa nu iasa din joc")
        self._edit(a.form, "lseg", "Segment placa max [mm]", "Placa mai lunga se imparte in segmente calite")
        self._edit(a.form, "h", "Latime de taiere h [mm]", "Portiunea dreapta a gurii active: aici raman tinute piesele")
        self._edit(a.form, "kr", "Coeficient de retinere", "Forta care impinge o piesa prin gura activa / forta de taiere (0,03 - 0,1)")
        self._edit(a.form, "alfa", "Unghi degajare [grade]")
        v.addWidget(a)
        self.b_3d = self._btn("Construieste stanta 3D", self.build3d, True, ic="stante_3d")
        v.addWidget(self.b_3d)
        v = v0
        h = QtWidgets.QHBoxLayout()
        self.b_open = self._btn("Deschide stanta", self.toggle_open)
        self.b_sim = self._btn("▶ Simulare", self.toggle_sim)
        h.addWidget(self.b_open)
        h.addWidget(self.b_sim)
        v.addLayout(h)
        g = QtWidgets.QGridLayout()
        g.setColumnStretch(1, 1)
        self.sl_tr = self._slider(0, 95, 0, self.set_transp, "Placile devin transparente; poansoanele, banda si piesele raman pline")
        self.cb_tr = self._combo(["toate placile", "numai sus", "numai jos"], lambda: self.set_transp())
        self.l_tr = QtWidgets.QLabel("0%")
        for i, w in enumerate((QtWidgets.QLabel("Transparenta"), self.sl_tr, self.l_tr)):
            g.addWidget(w, 0, i)
        g.addWidget(self.cb_tr, 1, 1, 1, 2)
        v.addLayout(g)
        self.w_sim = QtWidgets.QWidget()
        q = QtWidgets.QVBoxLayout(self.w_sim)
        q.setContentsMargins(0, 0, 0, 0)
        h = QtWidgets.QHBoxLayout()
        self.b_pause = self._btn("Pauza", self.pause_sim)
        self.b_step = self._btn("O cursa", self.step_sim, tip="O cursa a presei, apoi se opreste cu stanta sus")
        self.b_zero = self._btn("De la inceput", self.restart_sim)
        for w in (self.b_pause, self.b_step, self.b_zero):
            h.addWidget(w)
        q.addLayout(h)
        g = QtWidgets.QGridLayout()
        g.setColumnStretch(1, 1)
        self.sl_v = self._slider(10, 300, 100, lambda *_: self.l_v.setText(f"{num(self.sl_v.value() / 100, 1)}x"), "Viteza simularii")
        self.l_v = QtWidgets.QLabel("1x")
        for i, w in enumerate((QtWidgets.QLabel("Viteza"), self.sl_v, self.l_v)):
            g.addWidget(w, 0, i)
        q.addLayout(g)
        self.pb = QtWidgets.QProgressBar()
        self.pb.setRange(0, 1000)
        q.addWidget(self.pb)
        self.l_sim = QtWidgets.QLabel(objectName="stare", wordWrap=True)
        self.l_sim.setTextFormat(Qt.RichText)
        q.addWidget(self.l_sim)
        self.w_sim.hide()
        v.addWidget(self.w_sim)

    def _slider(self, a, b, val, fn, tip):
        s = QtWidgets.QSlider(Qt.Horizontal)
        s.setRange(a, b)
        s.setValue(val)
        s.setToolTip(tip)
        s.setMinimumWidth(60)
        s.valueChanged.connect(lambda *_: fn())
        return s

    def _p_out(self, v):
        self.b_out = []
        for t, fn, ic, tip in (
                ("Planse de executie (PDF) ...", self.do_sheets, "stante_planse", "Ansamblu, sectiune, lista de piese, planse cotate"),
                ("Fisiere DXF + fisa de calcul ...", self.do_export, "stante_export", "Un DXF pentru fiecare placa si poanson"),
                ("Salveaza proiectul .stanta ...", self.save_project, "stante", "Se deschide si in Stanta Studio"),
                ("Salveaza documentul FreeCAD", self.save_doc, "stante_3d", "Modelul 3D impreuna cu parametrii stantei")):
            b = self._btn(t, fn, ic=ic, tip=tip)
            v.addWidget(b)
            self.b_out.append(b)

    # ---- starea
    def _info(self, out):
        if wb.PANEL is not self:
            return                                  # panoul a fost inchis pana a venit raspunsul
        if not out.get("ok"):
            self.err = str(out.get("error", "Calculul nu porneste."))
            return self.refresh()
        self.quiet, cur = True, self._mat
        self.cb_mat.addItems([m for m in out["materials"]])
        self.cb_mat.setCurrentText(cur or out["defaults"]["mat"])
        if not self.ed["s"].text():
            self.ed["s"].setText(num(out["defaults"]["s"], 3))
        if not self.src:
            self.ed["Hd"].setText(num(out["defaults"]["Hd"]))
        self.quiet = False

    _mat = ""

    def state(self):
        return dict(v=2, src=self.src, name=self.src_name, steps=self.steps, mat=self.cb_mat.currentText() or self._mat,
                    posturi=self.cb_post.currentIndex(), presa=self.cb_presa.currentIndex(), col=self.cb_col.currentIndex(),
                    **{k: e.text().strip() for k, e in self.ed.items()}, **{k: c.isChecked() for k, c in self.ck.items()})

    def set_state(self, st):
        q, self.quiet = self.quiet, True
        if st.get("v") != 2:                        # documente facute cu panoul simplu
            st = dict(st, src=dict(kind=st.get("src", "demo"), path=st.get("path", "")), mat=st.get("mat", ""),
                      presa=int(st.get("presa") == "manuala"),
                      posturi=int(st["posturi"]) if str(st.get("posturi", "")).isdigit() else 0)
        self.src, self.src_name, self.steps = st.get("src"), st.get("name", ""), st.get("steps")
        self._mat = st.get("mat", "")
        if self._mat and self.cb_mat.count():
            self.cb_mat.setCurrentText(self._mat)
        for c, k in ((self.cb_post, "posturi"), (self.cb_presa, "presa"), (self.cb_col, "col")):
            c.setCurrentIndex(int(st.get(k) or 0))
        for k, e in self.ed.items():
            t = str(st.get(k) or "")
            e.setText("" if t == "auto" else t)
        for k, c in self.ck.items():
            c.setChecked(bool(st.get(k, CHECKS[k])))
        self.quiet = q

    def from_prm(self, prm):
        """Valorile venite cu piesa (tola, proiect .stanta) -> campurile panoului."""
        cols = ["diag", "spate", "4"]
        st = {k: num(prm[k], 4) for k in FIELDS if isinstance(prm.get(k), (int, float)) and not isinstance(prm[k], bool)}
        st.update({k: prm.get(k, d) for k, d in CHECKS.items()}, masa=prm.get("masa") or "")
        self.set_state(dict(st, v=2, src=self.src, name=self.src_name, steps=self.steps, mat=prm["mat"],
                            posturi=prm.get("posturi") or 0, presa=int(prm.get("presa") == "manuala"),
                            col=cols.index(prm["coloane"]) if prm.get("coloane") in cols else 0))

    def request(self, cmd, **kw):
        prm = {}
        for k in FIELDS:
            t = self.ed[k].text().strip().replace(",", ".")
            if t and t.lower() != "auto":
                try:
                    prm[k] = float(t)
                except ValueError:
                    raise ValueError(f"Valoare gresita: {self.ed[k].text()}")
            elif k != "s":
                prm[k] = None
        prm["masa"] = self.ed["masa"].text().strip()
        m = self.cb_mat.currentText() or self._mat
        if m:
            prm["mat"] = m
        prm.update({k: c.isChecked() for k, c in self.ck.items()}, posturi=self.cb_post.currentIndex() or None,
                   presa=("automata", "manuala")[self.cb_presa.currentIndex()],
                   coloane=("diag", "spate", "4")[self.cb_col.currentIndex()])
        r = dict(cmd=cmd, src=self.src, prm=prm, steps=self.steps, name=self.src_name)
        if self.fresh:                              # intai valorile piesei / proiectului
            keep = {k: prm[k] for k in ("mat", "s") if k in prm} if self.src["kind"] in ("dxf", "segs") else {}
            r["prm"] = keep
            r.pop("steps")
        return dict(r, **kw)

    def key(self):
        st = self.state()
        return json.dumps(st, sort_keys=True)

    def changed(self, reset=False):
        if self.quiet:
            return
        if reset:
            self.steps, self.undo = None, []
        self.t_calc.start()

    # ---- piesa
    def set_source(self, src, s=None):
        if self.busy:
            return
        self.src, self.src_name = src, src.get("name", "")
        self.steps, self.undo, self.fresh, self.vkey = None, [], True, None
        self.res = self.summary = None
        if s:
            self.quiet = True
            self.ed["s"].setText(num(s, 3))
            self.quiet = False
        self.calc()

    def open_dxf(self, path=None):
        path = path or QtWidgets.QFileDialog.getOpenFileName(Gui.getMainWindow(), "Desenul piesei", "", "Desen DXF (*.dxf)")[0]
        if path:
            self.set_source(dict(kind="dxf", path=path))

    def open_project(self, path=None):
        path = path or QtWidgets.QFileDialog.getOpenFileName(Gui.getMainWindow(), "Proiect Stanta Studio", "",
                                                             "Proiect (*.stanta)")[0]
        if path:
            self.set_source(dict(kind="stanta", path=path))

    def take_selection(self):
        try:
            src, s = piece_from_selection()
        except Exception as ex:
            QtWidgets.QMessageBox.information(Gui.getMainWindow(), "Stante", str(ex))
            return
        self.set_source(src, s)

    # ---- calculul rapid (banda + pasii)
    def calc(self):
        if not self.src:
            return self.refresh()
        try:
            req = self.request("plan")
        except ValueError as ex:
            self.err = str(ex)
            return self.refresh()
        self.t_calc.stop()
        self.wait += 1
        n, fresh = self.wait, self.fresh
        self.refresh()

        def done(out):
            if n != self.wait:
                return                              # intre timp s-a cerut alt calcul
            self.wait = 0
            if not out.get("ok"):
                self.err = str(out.get("error", "")).strip() or "Calculul nu a reusit."
                if out.get("trace"):
                    App.Console.PrintLog(out["trace"] + "\n")
                return self.refresh()
            self.err, self.fresh = "", False
            self.res, self.summary, self.steps = out["view"], out["summary"], out["steps"]
            self.src_name = self.src_name or out["name"]
            if fresh:
                self.from_prm(out["prm"])
            self.ensure_doc()
            self.store()
            self._fill_steps()
            self.draw(fit=fresh)
            self.ask_variants()
            self.refresh()
        self.calcq.ask(req, done, group="plan")

    def ask_variants(self):
        r = self.request("variants", steps=None)
        k = json.dumps([r["src"], {q: r["prm"].get(q) for q in ("s", "a", "b", "kw", "knife", "posturi", "presa", "mat")}],
                       sort_keys=True)
        if self.stage != 1 or k == self.vkey:
            return
        self.vkey = k
        self.lst.clear()
        self.lst.addItem("Caut variantele de asezare ...")

        def done(out):
            if self.vkey != k:
                return
            self.lst.clear()
            V = out.get("variants") or []
            for i, L in enumerate(V):
                it = QtWidgets.QListWidgetItem(self._strip_icon(L, out["b"]),
                                               f"{num(L['ang'])}°  folosire {num(100 * L['eta'], 1)}%"
                                               f"{'  (cea mai buna)' if i == 0 else ''}\nbanda {num(L['B'])} x pas {num(L['p'])}"
                                               f"\n{num(L['g'], 0)} g tabla / piesa")
                it.setData(Qt.UserRole, L["ang"])
                self.lst.addItem(it)
            if not V:
                self.lst.addItem("O singura asezare (semifabricat).")
            self.mark_variant()
        self.calcq.ask(r, done, group="variants")

    def mark_variant(self):
        for i in range(self.lst.count()):
            a = self.lst.item(i).data(Qt.UserRole)
            if a is not None and self.res and abs(a - self.res["ang"]) < 0.01:
                self.lst.setCurrentRow(i)

    def _strip_icon(self, L, b):
        px = QtGui.QPixmap(240, 108)
        px.fill(QtGui.QColor("white"))
        q = QtGui.QPainter(px)
        q.setRenderHint(QtGui.QPainter.Antialiasing)
        x0, y0, x1, y1 = sb.bbox(L["pts"])
        k = min(100 / L["B"], 236 / (2 * L["p"] + x1 - x0 + 2 * b))
        H = L["B"] * k
        top = (108 - H) / 2
        q.fillRect(QtCore.QRectF(0, top, 240, H), QtGui.QColor("#f4ecd8"))
        q.setPen(QtGui.QPen(QtGui.QColor("#1f5fa8"), 2))
        q.setBrush(QtGui.QColor("#a9c6e6"))
        for i in range(-1, 5):
            q.drawPolygon(QtGui.QPolygonF([QtCore.QPointF((x - x0 + b + i * L["p"]) * k + 2, top + H - (y - y0 + b) * k)
                                           for x, y in L["pts"]]))
        q.end()
        return QtGui.QIcon(px)

    def on_variant(self, it):
        a = it.data(Qt.UserRole)
        if a is not None:
            self.quiet = True
            self.ed["ang"].setText("" if self.lst.row(it) == 0 else num(a))
            self.quiet = False
            self.calc()

    # ---- pasii
    def _fill_steps(self):
        self.tree.clear()
        for o in self.res["ops"]:
            it = QtWidgets.QTreeWidgetItem([o["name"], str(o["step"]), num(o["F"], 1) + " kN"])
            it.setData(0, Qt.UserRole, o["id"])
            it.setForeground(0, QtGui.QBrush(QtGui.QColor.fromRgbF(*sb.KIND_RGB[o["kind"]])))
            self.tree.addTopLevelItem(it)
        self.pick(self.plan.sel if self.plan else None, False)

    def pick(self, oid, mark=True):
        for i in range(self.tree.topLevelItemCount()):
            it = self.tree.topLevelItem(i)
            it.setSelected(it.data(0, Qt.UserRole) == oid)
            if it.isSelected():
                self.tree.scrollToItem(it)
        if self.plan and mark:
            self.plan.sel = oid
            self.plan.mark()
        self.refresh()

    def _grouped(self, on):
        if self.plan:
            self.plan.grouped = on
            self.plan.mark()

    def moved(self, oid, st):
        self.undo.append(self.steps)
        self.steps = st
        self.calc()

    def nudge(self, d):
        if not (self.plan and self.plan.sel and self.res) or self.res["comb"]:
            return
        k = self.plan.op(self.plan.sel)["step"] + d
        if not 1 <= k <= self.res["max_steps"]:
            return
        s, why, st = self.plan.verdict(self.plan.sel, k)
        if s == "bad":
            self.err_move = why
            self.refresh()
        else:
            self.moved(self.plan.sel, st)

    err_move = ""

    def undo_move(self):
        if self.undo:
            self.steps = self.undo.pop()
            self.calc()

    def auto(self):
        if self.steps:
            self.undo.append(self.steps)
        self.steps = None
        self.calc()

    # ---- documentul si desenul
    def ensure_doc(self):
        """Documentul stantei: cel cu grupul Stanta, cel gol, altfel unul nou (documentul piesei ramane neatins)."""
        d = self.doc if self.doc is not None and self.doc in App.listDocuments().values() else App.ActiveDocument
        if d is None or (d.Objects and wb.find_stanta(d) is None):
            d = App.newDocument("Stanta")
        self.doc = d
        if App.ActiveDocument is not d:                       # piesa a fost luata din alt document
            App.setActiveDocument(d.Name)
            Gui.getMainWindow().setActiveWindow(Gui.getDocument(d.Name).activeView())
        if wb.find_stanta(d) is None:
            wb.new_group(d)
        else:
            self.built = wb.find_stanta(d).StantaCheie if hasattr(wb.find_stanta(d), "StantaCheie") else None
        return d

    def group(self):
        return wb.find_stanta(self.doc) if self.doc is not None and self.doc in App.listDocuments().values() else None

    def store(self):
        g = self.group()
        if g is None:
            return
        js = json.dumps(self.state())
        if g.StantaParametri != js:
            g.StantaParametri = js
            g.StantaSursa, g.StantaFisier = self.src["kind"], self.src.get("path", "")
            g.Label = "Stanta " + self.src_name
        g.StantaRezumat = json.dumps(self.summary)

    def view(self):
        try:
            return Gui.getDocument(self.doc.Name).activeView()
        except Exception:
            return None

    def draw(self, fit=False):
        """Desenul etapei curente: piesa (1), banda (2, 3) sau stanta 3D (4, 5)."""
        v = self.view() if self.group() else None
        if v is None or not hasattr(v, "getSceneGraph") or self.res is None:
            return
        flat = self.stage < 3
        wb.show_die(self.group(), not flat)
        if not flat:
            if self.plan:
                self.plan.close()
                self.plan = None
            if fit:
                sb.look_iso(v, self.form)
            return
        self.stop_motion()
        if self.plan is None:
            self.plan = sb.Plan(v, self.form, self.moved, lambda oid: self.pick(oid, False))
            self.plan.grouped = self.ck_grp.isChecked()
            fit = True
        old = self.plan.box
        if self.stage == 0:
            self.plan.show_piece(self.res)
        else:
            self.plan.show_strip(self.res, self.stage == 2)
        if fit or old != self.plan.box:
            self.plan.fit()
            for ms in (300, 900):
                QtCore.QTimer.singleShot(ms, lambda: self.plan and self.plan.refit())

    def set_stage(self, i):
        i = max(0, min(4, i))
        if self.busy or (i and self.res is None and self.src is None):
            i = self.stage if self.busy else 0
        self.stage, self.err_move = i, ""
        for k, w in enumerate(self.pages):
            w.setVisible(k == i)
        self.l_title.setText(f"{i + 1}. {STAGES[i]}")
        self.l_hint.setText(HINTS[i])
        self.refresh()
        QtCore.QTimer.singleShot(0, lambda: self.draw(True))
        if self.res is not None:
            if i == 1:
                self.ask_variants()
            if i == 3 and self.built != self.key() and not self.err:
                QtCore.QTimer.singleShot(50, self.build3d)

    def refresh(self):
        ok = self.res is not None and not self.err
        for i, b in enumerate(self.bar):
            b.setChecked(i == self.stage)
            b.setEnabled(not self.busy and (i == 0 or self.res is not None))
        self.b_back.setEnabled(self.stage > 0 and not self.busy)
        self.b_next.setEnabled(ok and self.stage < 4 and not self.busy)
        self.b_next.setVisible(self.stage < 4)
        for w in self.pages:
            w.setEnabled(not self.busy)
        built = ok and self.built is not None
        self.b_3d.setText("Construieste stanta 3D" if not built else "Reconstruieste stanta 3D" if self.built != self.key()
                          else "Stanta 3D este la zi")
        self.b_3d.setEnabled(ok and self.built != self.key())
        for b in (self.b_open, self.b_sim):
            b.setEnabled(built)
        for b in self.b_out:
            b.setEnabled(ok)
        self.b_undo.setEnabled(bool(self.undo))
        sel = bool(ok and self.plan and self.plan.sel and not self.res["comb"])
        self.b_l.setEnabled(sel)
        self.b_r.setEnabled(sel)
        if self.res and self.src:
            x0, y0, x1, y1 = self.res["piece"]["bbox"]
            self.l_piece.setText(f"<b>{self.src_name}</b>: {num(x1 - x0)} x {num(y1 - y0)} mm; {self.res['piece']['rec']}")
        self._status(ok)

    def _status(self, ok):
        def put(html, bg):
            self.l_state.setStyleSheet(f"background: {bg};")
            self.l_state.setText(html)
        if self.busy:
            return
        if self.err:
            return put("<b>Nu se poate calcula.</b><br>" + self.err.replace("\n", "<br>"), "#fbdcd9")
        if self.wait:
            return put("Calculez ...", "#eef2f6")
        if not ok:
            return put("Alegeti piesa: un desen DXF, o piesa selectata in FreeCAD sau un exemplu.", "#eef2f6")
        s = self.summary
        n = f"{s['nst']} pasi" if s["nst"] > 1 else "1 pas"
        t = (f"<b>{'Stanta combinata' if s['comb'] else 'Stanta progresiva'}, {n}, {len(s['ops'])} operatii</b><br>"
             f"Banda {num(s['B'])} mm, pas {num(s['p'])} mm<br>Forta {num(s['F'], 1)} kN, presa de cel putin "
             f"{num(s['Fpresa'], 0)} kN<br>Joc pe parte {num(s['j'], 3)} mm")
        if s.get("rig"):
            r = s["rig"]
            t += (f"<br>Placa de baza jos {num(r['Hbi'], 0)} mm: muchia taietoare se muta {num(r['max'], 3)} mm (admis "
                  f"{num(r['adm'], 3)})<br>Raman in gura activa {r['n']} bucati pe post, impingere {num(r['Fi'], 1)} kN")
        w = list(s["warn"])
        if self.err_move:
            w.insert(0, self.err_move)
        if w:
            t += "<br><b>De verificat:</b><br>" + "<br>".join("• " + q for q in w[:4])
            if len(w) > 4:
                t += f"<br>si inca {len(w) - 4}"
            self.l_state.setToolTip("\n".join(w))
        put(t, "#fdf0d0" if w else "#dff2e3")

    def set_busy(self, on, text=""):
        self.busy = on
        if on:
            self.l_state.setStyleSheet("background: #dbe8f7;")
            self.l_state.setText(text)
        self.refresh()

    def line(self, t):
        self.l_state.setText("<b>Lucrez ...</b><br>" + str(t).strip())

    def fail(self, out):
        self.set_busy(False)
        if out.get("trace"):
            App.Console.PrintError(out["trace"] + "\n")
        self.l_state.setStyleSheet("background: #fbdcd9;")
        self.l_state.setText("<b>Nu a reusit.</b><br>" + str(out.get("error", "")))

    # ---- etapa 4: stanta 3D
    def build3d(self):
        if self.busy or self.res is None or self.err or not self.group():
            return
        self.stop_motion()
        k = self.key()
        self.set_busy(True, "<b>Construiesc stanta 3D ...</b><br>La tolele cu multe crestaturi dureaza in jur de un minut.")

        def done(out):
            if not out.get("ok"):
                return self.fail(out)
            g = self.group()
            if g is None:
                return self.fail(dict(error="Documentul stantei a fost inchis."))
            try:
                self.summary = out["summary"]
                wb.build_in_group(out["model"], self.doc, g, self.line)
                self.built = g.StantaCheie = k
                self.store()
                self.set_transp()
            except Exception as ex:
                import traceback
                return self.fail(dict(error=str(ex), trace=traceback.format_exc()))
            self.set_busy(False)
            self.draw(True)
            if self.stage >= 3:
                self.set_open(True)
                sb.look_iso(self.view(), self.form)
        self.calcq.ask(self.request("calc"), done, self.line)

    def _motion(self):
        if self.motion is None and self.group():
            self.motion = stante_sim.Motion(self.group())
        return self.motion

    def lift(self):
        return max(60.0, 0.8 * float((self.summary or {}).get("Hinch") or 150.0))

    def set_open(self, on):
        if self._motion():
            self.opened = on
            self.motion.set(self.lift() if on else 0.0)
            self.b_open.setText("Inchide stanta" if on else "Deschide stanta")

    def toggle_open(self):
        self.stop_sim()
        self.set_open(not self.opened)

    # transparenta placilor
    def set_transp(self, val=None):
        if val is not None:
            self.sl_tr.setValue(val)                            # ajunge inapoi aici prin valueChanged
        tr, cine = self.sl_tr.value(), self.cb_tr.currentIndex()
        self.l_tr.setText(f"{tr}%")
        g = self.group()
        if g is not None and not self.quiet:
            wb.set_transparency(g, tr, cine)

    # simularea
    def toggle_sim(self):
        if self.sim or self.wait_sim:
            self.stop_sim()
            if self.tr0 is not None and self.sl_tr.value() == 85:
                self.set_transp(self.tr0)
            self.tr0 = None
            self.set_open(self.opened)
            return
        self.wait_sim = True
        self.b_sim.setText("Pregatesc ...")

        def done(out):
            if not self.wait_sim or not self._motion():
                return
            self.wait_sim = False
            if not out.get("ok"):
                self.b_sim.setText("▶ Simulare")
                return self.fail(out)
            self.sim = stante_sim.Sim(self.view(), self.motion, out["sim"])
            if self.sl_tr.value() < 50:                       # altfel gura activa nu se vede
                self.tr0 = self.sl_tr.value()                 # la oprire revine, daca nu ati schimbat-o intre timp
                self.set_transp(85)
            self.b_sim.setText("■ Opreste")
            self.w_sim.show()
            self.w_die.hide()
            self.l_state.hide()
            sb.look_iso(self.view(), self.form)
            self.one = False
            self.run_sim(True)
        self.calcq.ask(self.request("sim"), done)

    wait_sim, tr0 = False, None

    def run_sim(self, on):
        self.b_pause.setText("Pauza" if on else "Continua")
        self.t_sim.start() if on else self.t_sim.stop()
        self._sim_text()

    def pause_sim(self):
        self.one = False
        self.run_sim(not self.t_sim.isActive())

    def step_sim(self):
        self.one = True
        self.run_sim(True)

    def restart_sim(self):
        self.sim.reset()
        self._sim_text()

    def _sim_text(self):
        if not self.sim:
            return
        F, P = self.sim.forta(), self.sim.d["Fpresa"]
        self.pb.setValue(int(1000 * min(1.0, F / P)))
        self.pb.setFormat(f"Forta acum {num(F / 1000, 0)} kN din {num(P / 1000, 0)} kN")
        t = self.sim.text()
        if t != self.l_sim.text():
            self.l_sim.setText(t)

    def _sim_tick(self):
        if not self.group() or self.motion is None or self.sim is None:
            return self.stop_sim()
        self.sim.step(0.033 * self.sl_v.value() / 100)
        if self.one and self.sim.gata:
            self.one = False
            self.run_sim(False)
        self._sim_text()

    def stop_sim(self):
        self.t_sim.stop()
        self.wait_sim = False
        if self.sim:
            self.sim.close()
            self.sim = None
        self.w_sim.hide()
        self.w_die.show()
        self.l_state.show()
        self.b_sim.setText("▶ Simulare")

    def stop_motion(self):
        self.stop_sim()
        if self.motion:
            self.motion.close()
            self.motion = None
        self.opened = False
        self.b_open.setText("Deschide stanta")

    # ---- etapa 5
    def _ask_dir(self, sub):
        base = os.path.dirname(self.doc.FileName) if self.doc and self.doc.FileName else \
            os.path.join(os.path.expanduser("~"), "Documents")
        d = QtWidgets.QFileDialog.getExistingDirectory(Gui.getMainWindow(), "Folderul in care se scriu fisierele", base)
        safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in self.src_name or "stanta")
        return os.path.join(d, sub.format(safe)) if d else None

    def _files(self, cmd, folder, open_what):
        """Plansele / exportul: proces separat, ca panoul sa poata fi folosit intre timp la alt document."""
        if not folder or self.busy:
            return
        self.set_busy(True, "<b>Lucrez ...</b>")

        def done(out):
            if not out.get("ok"):
                return self.fail(out)
            self.set_busy(False)
            self.l_state.setStyleSheet("background: #dff2e3;")
            self.l_state.setText(f"<b>Gata:</b> {str(out['pages']) + ' planse' if out.get('pages') else str(len(out['files'])) + ' fisiere'}"
                                 f" in<br>{out['folder']}")
            if open_what:
                pdf = [f for f in out["files"] if f.lower().endswith(".pdf")]
                os.startfile(pdf[0] if open_what == "pdf" and pdf else out["folder"])
        wb.Bridge(self.request(cmd, out=folder), self.line, done)

    def do_sheets(self, folder=None, show="pdf"):
        self._files("desene", folder or self._ask_dir("stanta_{}_freecad"), show)

    def do_export(self, folder=None, show="folder"):
        self._files("export", folder or self._ask_dir("stanta_{}"), show)

    def save_project(self, path=None):
        path = path or QtWidgets.QFileDialog.getSaveFileName(Gui.getMainWindow(), "Salveaza proiectul",
                                                             self.src_name + ".stanta", "Proiect (*.stanta)")[0]
        if not path:
            return

        def done(out):
            if not out.get("ok"):
                return self.fail(out)
            self.l_state.setText("<b>Salvat:</b> " + out["path"])
        self.calcq.ask(self.request("save", out=path), done)

    def save_doc(self):
        if self.group():
            App.setActiveDocument(self.doc.Name)
            Gui.runCommand("Std_Save")

    # ---- Task panel
    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Close

    def reject(self):
        self.t_calc.stop()
        self.stop_motion()
        if self.plan:
            self.plan.close()
            self.plan = None
        if self.group():
            wb.show_die(self.group(), True)
        self.wait = -1
        wb.PANEL = None
        self.room()
        Gui.Control.closeDialog()
        return True

    def accept(self):
        return self.reject()
