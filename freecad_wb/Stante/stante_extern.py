# -*- coding: utf-8 -*-
"""Stante proiectate in afara Stanta Studio: constructia lor in FreeCAD si simularea cursei.

Modelul e un fisier JSON {nume, piese, simulare}:
  piese    = [{nume, grup, col, ops, vol, activ, std}]; ops ca la fc_stanta.build_part (add / cut / cyl), stanta inchisa
  simulare = {s, cursa, ritm, forta_presa, piese_cursa, zero, zero_text,
              piste:  {nume: [[unghi, valoare], ...]}      unghiul ciclului 0..360, 0 = berbecul sus, 180 = jos
              grupe:  {grupul din document: pista deplasarii pe Z}
              banda:  {z, x, stari: [{de: unghi, m: [plasa la cursa 1, 2, ... (ultima se repeta)]}], coada}
              bucati: [{nume, piesa, de: unghiul la care se desprinde, m: plasa, cicluri: [{z, x}, ...]}]
              forta: pista [kN], podea: [z, X, Y], faze: [[unghi, text]], sectiuni: [{nume, ax: x|y, la}]}
Plasa = {v, t, r}: varfuri [x, y] sau [x, y, dz] (dz = ridicat fata de banda, pentru limbi indoite), triunghiuri, contururi.
Simularea ramane scrisa in document (grupul Stanta, StantaSimulare), deci fisierul .FCStd se simuleaza singur.
Miscarea e numai in vedere (noduri Coin): piesele din document raman la locul lor."""
import bisect
import json
import math

import FreeCAD as App
import FreeCADGui as Gui
import Part
from PySide import QtCore, QtWidgets
from pivy import coin

import stante_banda as sb
import stante_sim
import stante_wb as wb

num = sb.num
Qt = QtCore.Qt


# ------------------------------------------------------------ constructia in document
def construieste(model, doc, say=None):
    """Modelul (cale JSON sau dict) -> grupul Stanta cu piesele 3D si simularea. -> (grupul, piesele invalide sau cu volum gresit)."""
    d = model if isinstance(model, dict) else json.load(open(model, encoding="utf-8"))
    fc = wb.fc_module()
    grp = wb.new_group(doc)
    grp.Label = d["nume"]
    grp.addProperty("App::PropertyString", "StantaSimulare", "Stanta")
    grp.StantaSimulare = json.dumps(d["simulare"])
    groups, rau = {}, []
    for i, p in enumerate(d["piese"]):
        if p["grup"] not in groups:
            g = groups[p["grup"]] = doc.addObject("App::DocumentObjectGroup", p["grup"])
            grp.addObject(g)
        sh = fc.build_part(p["ops"])
        if not sh.isValid() or p.get("vol") and abs(sh.Volume - p["vol"]) > 2e-3 * p["vol"] + 5:
            rau.append((p["nume"], round(sh.Volume), round(p.get("vol", 0))))
        o = doc.addObject("Part::Feature", "Piesa")
        o.Label, o.Shape = p["nume"], sh
        o.addProperty("App::PropertyBool", "Activa", "Stanta")
        o.Activa = bool(p.get("activ"))
        if p.get("mat"):
            o.addProperty("App::PropertyString", "Material", "Stanta")
            o.Material = p["mat"]
        o.ViewObject.ShapeColor = tuple(p["col"])
        groups[p["grup"]].addObject(o)
        if say and i % 25 == 0:
            say(f"piese: {i + 1} / {len(d['piese'])}")
    doc.recompute()
    return grp, rau


def simulabila(doc=None):
    """Grupul stantei cu simulare proprie din document, sau None."""
    g = wb.find_stanta(doc)
    return g if g is not None and getattr(g, "StantaSimulare", "") else None


# ------------------------------------------------------------ simularea
class Pista:
    def __init__(self, pct):
        self.a, self.v = [q[0] for q in pct], [q[1] for q in pct]

    def __call__(self, a):
        i = bisect.bisect_right(self.a, a)
        if i <= 0:
            return self.v[0]
        if i >= len(self.a):
            return self.v[-1]
        a0, a1 = self.a[i - 1], self.a[i]
        return self.v[i - 1] + (self.v[i] - self.v[i - 1]) * (a - a0) / (a1 - a0)


def _comuta(parent, forme):
    """Translatie + comutator cu formele date -> (translatia, comutatorul)."""
    s, t, w = coin.SoSeparator(), coin.SoTranslation(), coin.SoSwitch()
    s.addChild(t)
    s.addChild(w)
    for f in forme:
        w.addChild(f)
    parent.addChild(s)
    return t, w


def _fata(f, w, dv, col):
    """Fata plana -> nod Coin cu culoare plina si contur; dv = deplasarea spre privitor."""
    P, T = f.tessellate(0.1)
    s, c, k, h = coin.SoSeparator(), coin.SoCoordinate3(), coin.SoLightModel(), coin.SoShapeHints()
    k.model = coin.SoLightModel.BASE_COLOR
    h.vertexOrdering = coin.SoShapeHints.UNKNOWN_ORDERING
    L = [[q for e in x.OrderedEdges for q in _puncte(e)] for x in w]
    pts = list(P) + [q for x in L for q in x]
    c.point.setValues(0, len(pts), [tuple(q + dv) for q in pts])
    for x in (k, h, c, sb._color(tuple(0.35 + 0.65 * q for q in col))):
        s.addChild(x)
    F, ix = coin.SoIndexedFaceSet(), [i for t in T for i in (*t, -1)]
    F.coordIndex.setValues(0, len(ix), ix)
    s.addChild(F)
    s.addChild(sb._color((0.1, 0.1, 0.12)))
    E, ix, n = coin.SoIndexedLineSet(), [], len(P)
    for x in L:
        ix += list(range(n, n + len(x))) + [-1]
        n += len(x)
    E.coordIndex.setValues(0, len(ix), ix)
    s.addChild(E)
    return s


def _puncte(e):
    q = e.discretize(2) if e.Curve.TypeId == "Part::GeomLine" else e.discretize(Deflection=0.05)
    return q[::-1] if e.Orientation == "Reversed" else q


class Sim:
    """Starea e data numai de (cursa, unghi): arata(cursa, a) poate sari oriunde, inainte sau inapoi."""

    def __init__(self, view, grp):
        self.d = d = json.loads(grp.StantaSimulare)
        self.view, self.grp = view, grp
        self.p = {k: Pista(v) for k, v in d["piste"].items()}
        s = d["s"]
        self.root, self.nodes, self.tr = coin.SoSeparator(), [], {}
        ps = coin.SoPickStyle()
        ps.style = coin.SoPickStyle.UNPICKABLE
        self.root.addChild(ps)
        b = d["banda"]
        self.stari = [(q["de"], len(q["m"])) for q in b["stari"]]
        self.trb, self.swb = _comuta(self.root, [stante_sim.solid(m, 0.0, s, stante_sim.COL["banda"]) for q in b["stari"] for m in q["m"]])
        self.trc = None
        if b.get("coada"):                                 # banda care vine de pe rola
            x0, y0, x1, y1 = b["coada"]
            m = dict(v=[[x0, y0], [x1, y0], [x1, y1], [x0, y1]], t=[[0, 1, 2], [0, 2, 3]], r=[])
            self.trc, w = _comuta(self.root, [stante_sim.solid(m, 0.0, s, stante_sim.COL["banda"])])
            w.whichChild = 0
        self.buc = []
        for q in d["bucati"]:
            f = stante_sim.solid(q["m"], 0.0, s, stante_sim.COL["piesa" if q["piesa"] else "deseu"])
            self.buc.append((q, [_comuta(self.root, [f]) for _ in q["cicluri"]]))
        if d.get("podea"):
            z, X, Y = d["podea"]
            m = dict(v=[[-X, -Y], [X, -Y], [X, Y], [-X, Y]], t=[[0, 1, 2], [0, 2, 3]], r=[[0, 1, 2, 3]])
            self.root.addChild(stante_sim.solid(m, z - 3, z, stante_sim.COL["ladita"]))
        for g in grp.OutListRecursive:
            k = d["grupe"].get(g.Label) if g.TypeId == "App::DocumentObjectGroup" else None
            if not k:
                continue
            t = self.tr[g.Label] = (coin.SoTranslation(), self.p[k])
            for o in g.Group:
                r = getattr(o.ViewObject, "RootNode", None)
                if r is not None:
                    r.insertChild(t[0], 0)
                    self.nodes.append((r, t[0]))
        self.clip = coin.SoClipPlane()
        self.clip.on = False
        g = view.getSceneGraph()                           # inaintea pieselor, ca planul de sectiune sa le taie pe toate
        k = next((i for i in range(g.getNumChildren()) if g.getChild(i).isOfType(coin.SoSeparator.getClassTypeId())),
                 g.getNumChildren())
        g.insertChild(self.root, k)
        g.insertChild(self.clip, k)
        self.caps, self.capk = coin.SoSwitch(), {}         # fetele taiate; inaintea planului, ca sa nu le taie si pe ele
        g.insertChild(self.caps, k)
        self.arata(1, 0.0)

    def close(self):
        for r, t in self.nodes:
            try:
                r.removeChild(t)
            except Exception:
                pass
        self.nodes = []
        try:
            g = self.view.getSceneGraph()
            g.removeChild(self.root)
            g.removeChild(self.clip)
            g.removeChild(self.caps)
        except Exception:
            pass                                           # vederea a fost inchisa intre timp

    def arata(self, cursa, a):
        d, p = self.d, self.p
        self.cursa, self.a = cursa, a
        for t, f in self.tr.values():
            t.translation = (0, 0, f(a))
        b = d["banda"]
        z, x = p[b["z"]](a), p[b["x"]](a)
        i = max(k for k, (de, _) in enumerate(self.stari) if k == 0 or a >= de)
        self.swb.whichChild = sum(n for _, n in self.stari[:i]) + min(cursa, self.stari[i][1]) - 1
        self.trb.translation = (x, 0, z)
        if self.trc is not None:
            self.trc.translation = (0, 0, z)
        for q, C in self.buc:
            for j, ((t, w), c) in enumerate(zip(C, q["cicluri"])):
                on = cursa - j >= 1 and (j or a >= q["de"])
                w.whichChild = 0 if on else -1
                if on:
                    t.translation = (p[c["x"]](a) if c.get("x") else 0, 0, p[c["z"]](a))

    def sectiune(self, k):
        """k = numarul sectiunii din model, None = fara; ramane partea din spatele planului."""
        self.caps.whichChild = -1
        if k is None:
            self.clip.on = False
            return
        q = self.d["sectiuni"][k]
        n, pt = ((0, 1, 0), (0, q["la"], 0)) if q["ax"] == "y" else ((-1, 0, 0), (q["la"], 0, 0))
        self.clip.plane.setValue(coin.SbPlane(coin.SbVec3f(*n), coin.SbVec3f(*pt)))
        self.clip.on = True
        if k not in self.capk:
            self.capk[k] = self.caps.getNumChildren()
            self.caps.addChild(self._fete(n, pt))
        self.caps.whichChild = self.capk[k]

    def _fete(self, n, pt):
        """Fetele pline din planul de sectiune; fiecare se misca odata cu grupul ei."""
        n, pt = App.Vector(*n), App.Vector(*pt)
        d, tot = n.dot(pt), coin.SoSeparator()
        for g in self.grp.OutListRecursive:
            if g.TypeId != "App::DocumentObjectGroup":
                continue
            s = coin.SoSeparator()
            if g.Label in self.tr:
                s.addChild(self.tr[g.Label][0])
            for o in g.Group:
                if not hasattr(o, "Shape") or o.TypeId == "App::DocumentObjectGroup" or not o.ViewObject.Visibility:
                    continue
                b = o.Shape.BoundBox
                q = sorted((n.x * x + n.y * y for x, y in ((b.XMin, b.YMin), (b.XMax, b.YMax))))
                if not q[0] < d < q[1]:
                    continue
                try:
                    w = o.Shape.slice(n, d)
                    f = Part.makeFace(w, "Part::FaceMakerBullseye") if w else None
                except Exception:
                    continue                               # planul trece exact printr-o fata: ramane sectiunea goala
                if f is not None:
                    s.addChild(_fata(f, w, n * -0.05, o.ViewObject.ShapeColor[:3]))
            tot.addChild(s)
        return tot

    def forta(self):
        return self.p[self.d["forta"]](self.a) if self.d.get("forta") else 0.0

    def berbec(self):
        """Inaltimea berbecului peste punctul mort inferior."""
        return self.d["cursa"] / 2 * (1 + math.cos(math.radians(self.a)))

    def faza(self):
        return ([""] + [t for de, t in self.d["faze"] if self.a >= de])[-1]

    def piese(self):
        """(taiate, iesite din stanta)."""
        n = self.d["piese_cursa"]
        q = next((q for q in self.d["bucati"] if q["piesa"]), None)
        if q is None:
            return 0, 0
        return n * (self.cursa - (0 if self.a >= q["de"] else 1)), n * max(0, self.cursa - len(q["cicluri"]))


# ------------------------------------------------------------ panoul
class ExternPanel:
    """Panoul simularii pentru o stanta proiectata in afara Stanta Studio."""

    def __init__(self, grp):
        import stante_ghid
        self.doc, self.built, self.stage, self.busy = grp.Document, None, 0, False
        self.view = Gui.getDocument(self.doc.Name).activeView()
        self.room = lambda: None
        self.sim = Sim(self.view, grp)
        self.grp, d = grp, self.sim.d
        self.form = f = QtWidgets.QWidget()
        f.setWindowTitle("Simularea cursei")
        f.setStyleSheet(stante_ghid.CSS)
        v = QtWidgets.QVBoxLayout(f)

        def lab(name=None):
            w = QtWidgets.QLabel()
            w.setWordWrap(True)
            if name:
                w.setObjectName(name)
            v.addWidget(w)
            return w

        def btn(text, fn, name=None):
            w = QtWidgets.QPushButton(text)
            w.clicked.connect(lambda *_: fn())
            if name:
                w.setObjectName(name)
            return w

        def slider(text, a, b, val, fn):
            h, w, n = QtWidgets.QHBoxLayout(), QtWidgets.QSlider(Qt.Horizontal), QtWidgets.QLabel()
            w.setRange(a, b)
            w.setValue(val)
            w.setMinimumWidth(60)
            w.valueChanged.connect(fn)
            n.setMinimumWidth(48)
            h.addWidget(QtWidgets.QLabel(text))
            h.addWidget(w, 1)
            h.addWidget(n)
            v.addLayout(h)
            return w, n
        lab("titlu").setText(d["nume"])
        self.b_run = btn("▶ Porneste simularea", self.toggle, "mare")
        v.addWidget(self.b_run)
        h = QtWidgets.QHBoxLayout()
        h.addWidget(btn("O cursa", self.one_stroke))
        h.addWidget(btn("De la inceput", self.restart))
        v.addLayout(h)
        self.sl_a, self.l_a = slider("Unghi", 0, 3600, 0, self._scrub)
        self.sl_v, self.l_v = slider("Viteza", 5, 200, 60, lambda q: self.l_v.setText(f"{q}%"))
        self.l_v.setText("60%")
        self.ck_slow = QtWidgets.QCheckBox("Mai incet cat timp taie")
        self.ck_slow.setChecked(True)
        v.addWidget(self.ck_slow)
        self.l_st = lab("stare")
        self.l_st.setMinimumHeight(6 * f.fontMetrics().lineSpacing() + 16)     # fazele au 1 - 2 randuri
        self.l_st.setAlignment(Qt.AlignTop)
        self.pb = QtWidgets.QProgressBar()
        self.pb.setRange(0, 1000)
        v.addWidget(self.pb)
        self.cb_sec = QtWidgets.QComboBox()
        self.cb_sec.addItems(["Stanta intreaga"] + ["Sectiune: " + q["nume"] for q in d.get("sectiuni", [])])
        self.cb_sec.currentIndexChanged.connect(self.set_section)
        v.addWidget(self.cb_sec)
        self.sl_t, self.l_t = slider("Transparenta sus", 0, 90, 0, self.set_transp)
        self.l_t.setText("0%")
        v.addStretch(1)
        self.t = QtCore.QTimer(f, interval=33, timeout=self.tick)
        self.ceas = QtCore.QElapsedTimer()                 # viteza nu depinde de cat de repede deseneaza placa video
        self.ceas.start()
        self.one, self.quiet = False, False
        self.show_state()

    # ---- mersul simularii
    def toggle(self):
        self.one = False
        self.run(not self.t.isActive())

    def run(self, on):
        self.t.start() if on else self.t.stop()
        self.ceas.start()
        self.b_run.setText("Pauza" if on else "▶ Porneste simularea" if self.sim.cursa == 1 and self.sim.a == 0 else "▶ Continua")

    def one_stroke(self):
        self.one = True
        self.run(True)

    def restart(self):
        self.go(1, 0.0)

    def go(self, cursa, a):
        self.sim.arata(cursa, a)
        self.show_state()

    def tick(self):
        if simulabila(self.doc if self.doc in App.listDocuments().values() else None) is None:
            return self.reject()
        S = self.sim
        k = self.sl_v.value() / 100 * (0.12 if self.ck_slow.isChecked() and S.forta() > 0 and S.a < 180 else 1.0)
        a, c = S.a + min(0.12, self.ceas.restart() / 1000) * S.d["ritm"] * 6 * k, S.cursa
        if a >= 360:
            a, c = a - 360, c + 1
            if self.one:
                self.one, a = False, 0.0
                self.run(False)
        self.go(c, a)

    def _scrub(self, q):
        if self.quiet:
            return
        self.run(False)
        self.go(self.sim.cursa, q / 10)

    def show_state(self):
        S = self.sim
        self.quiet = True
        self.sl_a.setValue(int(S.a * 10))
        self.quiet = False
        self.l_a.setText(f"{S.a:.0f}°")
        F, P = S.forta(), S.d["forta_presa"]
        self.pb.setValue(int(1000 * min(1.0, F / P)))
        self.pb.setFormat(f"Forta acum {num(F, 0)} kN din {num(P, 0)} kN")
        t, i = S.piese()
        self.l_st.setText(f"<b>Cursa {S.cursa}</b><br>{S.faza()}<br>{num((S.a + S.d['zero']) % 360, 0)}° {S.d['zero_text']}, "
                          f"berbecul la {num(S.berbec(), 1)} mm peste punctul de jos<br>Piese taiate: {t}, iesite: {i}")

    # ---- vederea
    def set_section(self, i):
        self.sim.sectiune(i - 1 if i else None)
        self.look()

    def look(self):
        i = self.cb_sec.currentIndex()
        v = self.view
        x0, y0, z0, x1, y1, z1 = self.gabarit()
        if not i:
            rot = (0.424708, 0.175920, 0.339851, 0.820473)
            W, H = 0.80 * (x1 - x0) + 0.8 * (y1 - y0), 0.42 * (x1 - x0 + y1 - y0) + 0.85 * (z1 - z0)
        elif self.sim.d["sectiuni"][i - 1]["ax"] == "y":
            rot = (0.707107, 0.0, 0.0, 0.707107)           # din fata
            W, H = x1 - x0, z1 - z0
        else:
            rot = (0.5, 0.5, 0.5, 0.5)                     # din dreapta
            W, H = y1 - y0, z1 - z0
        v.setCameraType("Orthographic")
        vp, cam = v.graphicsView().viewport(), v.getCameraNode()
        cam.orientation.setValue(coin.SbRotation(*rot))    # direct: viewFront() e animat si ar muta camera dupa noi
        left, right = sb.covered(v, self.form)
        w, h = max(50, vp.width() - left - right), max(50, vp.height())
        hh = 1.08 * max(H, W * h / w)
        c = coin.SbVec3f((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        n = cam.orientation.getValue().multVec(coin.SbVec3f(0, 0, 1))
        cam.position.setValue(*[c[k] + n[k] * 5000 for k in range(3)])
        cam.nearDistance, cam.farDistance, cam.focalDistance = 1.0, 12000.0, 5000.0
        cam.height.setValue(hh)
        sb._shift(cam, v, hh, left, right)

    def gabarit(self):
        """Cutia stantei deschise, fara banda."""
        b = App.BoundBox()
        for g in self.grp.OutListRecursive:
            if hasattr(g, "Shape"):
                b.add(g.Shape.BoundBox)
        return b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax + self.sim.d["cursa"]

    def set_transp(self, q):
        """Partea care se ridica cu berbecul devine transparenta; piesele care taie raman pline."""
        self.l_t.setText(f"{q}%")
        for g in self.grp.OutListRecursive:
            if g.TypeId == "App::DocumentObjectGroup" and g.Label == "Partea_superioara":
                for o in g.Group:
                    if not getattr(o, "Activa", False) and o.ViewObject.Transparency != q:
                        o.ViewObject.Transparency = q

    # ---- Task panel (aceleasi nume ca la panoul pe etape)
    def set_stage(self, i):
        pass

    def getStandardButtons(self):
        return QtWidgets.QDialogButtonBox.Close

    def reject(self):
        self.t.stop()
        self.sim.close()
        if self.doc in App.listDocuments().values():
            self.set_transp(0)
        wb.PANEL = None
        self.room()
        Gui.Control.closeDialog()
        return True

    def accept(self):
        return self.reject()


def show(grp):
    """Deschide panoul simularii pentru stanta din documentul activ."""
    wb.PANEL = p = ExternPanel(grp)
    Gui.Control.showDialog(p)

    def widen():
        if wb.PANEL is p:
            p.room = wb.make_room(p.form, 400, 480)
            QtCore.QTimer.singleShot(200, lambda: wb.PANEL is p and p.look())
    QtCore.QTimer.singleShot(150, widen)
    return p
