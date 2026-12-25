# -*- coding: utf-8 -*-
"""Desenul piesei si al benzii in fereastra 3D a FreeCAD (vedere de sus) si mutarea poansoanelor cu mouse-ul.

Desenul e temporar (noduri Coin adaugate vederii, nu obiecte din document). Mouse-ul se citeste printr-un filtru Qt
pe fereastra vederii, ca sa mearga la fel in orice stil de navigare ales in FreeCAD."""
import math

from pivy import coin
from PySide import QtCore, QtWidgets

import pasi

KIND_RGB = {"perf": (0.12, 0.47, 0.71), "dec": (0.17, 0.63, 0.17), "cutit": (0.84, 0.15, 0.16),
            "crest": (0.58, 0.40, 0.74), "deci": (0.09, 0.75, 0.81)}
PAPER, STRIP, STEEL = (1.0, 1.0, 1.0), (0.955, 0.925, 0.85), (0.80, 0.85, 0.90)
INK, GREY = (0.2, 0.2, 0.2), (0.55, 0.55, 0.55)
VERDICT = {"ok": (0.13, 0.62, 0.30), "warn": (0.90, 0.55, 0.05), "bad": (0.82, 0.15, 0.15)}


def tint(c, k):
    return tuple(1.0 - (1.0 - v) * k for v in c)


def num(v, d=2):
    t = f"{v:.{d}f}"
    return (t.rstrip("0").rstrip(".") if "." in t else t).replace(".", ",")


def bbox(pts):
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return min(xs), min(ys), max(xs), max(ys)


def inside(pts, x, y):
    r, n = False, len(pts)
    for i in range(n):
        (x1, y1), (x2, y2) = pts[i], pts[i - 1]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            r = not r
    return r


# ------------------------------------------------------------ noduri Coin
def _color(c):
    n = coin.SoBaseColor()
    n.rgb = c
    return n


def _coords(pts, z):
    n = coin.SoCoordinate3()
    n.point.setValues(0, len(pts), [(x, y, z) for x, y in pts])
    return n


def poly(pts, fill=None, edge=None, width=1.0, z=0.0, dash=False):
    """Poligon plin (fill) si / sau contur (edge) la inaltimea z."""
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]
    s = coin.SoSeparator()
    if fill is not None:
        s.addChild(_color(fill))
        s.addChild(_coords(pts, z))
        f = coin.SoFaceSet()
        f.numVertices.setValue(len(pts))
        s.addChild(f)
    if edge is not None:
        s.addChild(line(list(pts) + [pts[0]], edge, width, z + 0.02, dash))
    return s


def line(pts, color=INK, width=1.0, z=0.0, dash=False):
    s = coin.SoSeparator()
    d = coin.SoDrawStyle()
    d.lineWidth = width
    if dash:
        d.linePattern = 0xFF18
    s.addChild(d)
    s.addChild(_color(color))
    s.addChild(_coords(pts, z))
    n = coin.SoLineSet()
    n.numVertices.setValue(len(pts))
    s.addChild(n)
    return s


def text(t, x, y, color=INK, size=14, z=1.0, center=True, bold=False):
    s = coin.SoSeparator()
    f = coin.SoFont()
    f.name = "Arial:Bold" if bold else "Arial"
    f.size = size
    s.addChild(f)
    s.addChild(_color(color))
    m = coin.SoTranslation()
    m.translation = (x, y, z)
    s.addChild(m)
    n = coin.SoText2()
    n.string = t
    n.justification = coin.SoText2.CENTER if center else coin.SoText2.LEFT
    s.addChild(n)
    return s


def moved(node, dx, dy=0.0, dz=0.0):
    s = coin.SoSeparator()
    m = coin.SoTranslation()
    m.translation = (dx, dy, dz)
    s.addChild(m)
    s.addChild(node)
    return s


def rect(x0, y0, x1, y1):
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


# ------------------------------------------------------------ vederea
def covered(view, panel):
    """Cati pixeli din stanga / dreapta vederii sunt acoperiti de panou (in FreeCAD 1.1 el poate pluti peste vedere)."""
    try:
        vp = view.graphicsView().viewport()
        w = panel
        while w.parentWidget() is not None and not isinstance(w, QtWidgets.QDockWidget) \
                and not w.parentWidget().isAncestorOf(vp):
            w = w.parentWidget()
        if not w.isVisible():
            return 0, 0
        a = w.mapToGlobal(QtCore.QPoint(0, 0)).x() - vp.mapToGlobal(QtCore.QPoint(0, 0)).x()
        b = a + w.width()
        W = vp.width()
        if b <= 0 or a >= W or b - a > 0.8 * W:
            return 0, 0
        return (0, W - a) if (a + b) / 2 > W / 2 else (b, 0)
    except Exception:
        return 0, 0


def _shift(cam, view, height, left, right):
    vp = view.graphicsView().viewport()
    rgt = cam.orientation.getValue().multVec(coin.SbVec3f(1, 0, 0))
    k = (right - left) / 2.0 * height / max(1, vp.height())
    p = cam.position.getValue()
    cam.position.setValue(*[p[i] + rgt[i] * k for i in range(3)])


def look_down(view, box, panel):
    """Vedere de sus, ortogonala, cu dreptunghiul box incadrat in partea neacoperita de panou."""
    view.setCameraType("Orthographic")
    vp = view.graphicsView().viewport()
    left, right = covered(view, panel)
    W, H = max(50, vp.width() - left - right), max(50, vp.height())
    x0, y0, x1, y1 = box
    h = max((y1 - y0), (x1 - x0) * H / W) * 1.06
    cam = view.getCameraNode()
    cam.orientation.setValue(coin.SbRotation(0, 0, 0, 1))
    cam.position.setValue((x0 + x1) / 2, (y0 + y1) / 2, 1000.0)
    cam.focalDistance.setValue(1000.0)
    cam.height.setValue(h)
    _shift(cam, view, h, left, right)


def look_iso(view, panel):
    """Vedere izometrica a stantei, incadrata in partea neacoperita de panou."""
    view.setCameraType("Orthographic")
    vp = view.graphicsView().viewport()
    left, right = covered(view, panel)
    cam = view.getCameraNode()
    cam.orientation.setValue(coin.SbRotation(0.424708, 0.175920, 0.339851, 0.820473))
    cam.viewAll(view.getSceneGraph(), coin.SbViewportRegion(max(50, vp.width()), max(50, vp.height())))
    W, H = max(50, vp.width() - left - right), max(50, vp.height())
    h = cam.height.getValue() * max(1.0, H / W) * 0.98
    cam.height.setValue(h)
    _shift(cam, view, h, left, right)


# ------------------------------------------------------------ planul
class Plan(QtCore.QObject):
    """Desenul din vedere. on_move(id, pasi) = poansonul a fost lasat in alt pas; on_pick(id) = click pe el."""

    def __init__(self, view, panel, on_move, on_pick):
        super().__init__()
        self.view, self.panel, self.on_move, self.on_pick = view, panel, on_move, on_pick
        self.d = None                       # view-ul primit de la calcul
        self.sel, self.grouped, self.edit = None, True, False
        self.drag = None
        self.root = coin.SoSeparator()
        ps = coin.SoPickStyle()
        ps.style = coin.SoPickStyle.UNPICKABLE
        self.root.addChild(ps)
        lm = coin.SoLightModel()
        lm.model = coin.SoLightModel.BASE_COLOR
        self.root.addChild(lm)
        sh = coin.SoShapeHints()            # poligoane concave
        sh.faceType = coin.SoShapeHints.UNKNOWN_FACE_TYPE
        sh.vertexOrdering = coin.SoShapeHints.UNKNOWN_ORDERING
        self.root.addChild(sh)
        self.body, self.over = coin.SoSeparator(), coin.SoSeparator()
        self.over.renderCaching = coin.SoSeparator.OFF
        self.root.addChild(self.body)
        self.root.addChild(self.over)
        view.getSceneGraph().addChild(self.root)
        self.vp = view.graphicsView().viewport()
        self.vp.installEventFilter(self)
        self.box = None

    def close(self):
        try:
            self.vp.removeEventFilter(self)
        except Exception:
            pass
        try:
            self.view.getSceneGraph().removeChild(self.root)
        except Exception:
            pass

    def fit(self):
        if self.box:
            self.cov = covered(self.view, self.panel)
            look_down(self.view, self.box, self.panel)

    def refit(self):
        """Panoul si-a schimbat locul dupa incadrare (FreeCAD il aseaza cu intarziere)."""
        if self.box and covered(self.view, self.panel) != self.cov:
            self.fit()

    def _paper(self, box):
        self.box = box
        self.body.addChild(poly(rect(*box), PAPER, (0.8, 0.8, 0.8), 1.0, -2.0))

    # ---- etapa 1: piesa
    def show_piece(self, d):
        self.d, self.edit = d, False
        self.body.removeAllChildren()
        self.over.removeAllChildren()
        pc = d["piece"]
        x0, y0, x1, y1 = pc["bbox"]
        m = 0.13 * max(x1 - x0, y1 - y0)
        self._paper((x0 - m * 1.6, y0 - m * 1.4, x1 + m, y1 + m))
        self.body.addChild(poly(pc["outer"], STEEL, INK, 2.0, 0.0))
        for h in pc["holes"]:
            self.body.addChild(poly(h["pts"], PAPER, KIND_RGB["perf"], 2.0, 0.1))
        for i in pc["inner"]:
            self.body.addChild(poly(i["outer"], tint(KIND_RGB["deci"], 0.4), INK, 1.5, 0.2))
            for h in i["holes"]:
                self.body.addChild(poly(h, PAPER, KIND_RGB["perf"], 1.5, 0.3))
        if len(pc["holes"]) <= 12:
            for h in pc["holes"]:
                if h["d"]:
                    self.body.addChild(text("Ø" + num(h["d"]), h["c"][0], h["c"][1] + h["d"] / 2 + 0.1 * m, KIND_RGB["perf"]))
        yy, xx = y0 - 0.55 * m, x0 - 0.55 * m
        for a, b in (((x0, yy), (x1, yy)), ((xx, y0), (xx, y1)), ((x0, y0), (x0, yy - 0.1 * m)),
                     ((x1, y0), (x1, yy - 0.1 * m)), ((x0, y0), (xx - 0.1 * m, y0)), ((x0, y1), (xx - 0.1 * m, y1))):
            self.body.addChild(line([a, b], GREY, 1.0, 0.4))
        self.body.addChild(text(num(x1 - x0) + " mm", (x0 + x1) / 2, yy - 0.42 * m, INK, 15, bold=True))
        self.body.addChild(text(num(y1 - y0) + " mm", xx - 0.45 * m, (y0 + y1) / 2, INK, 15, bold=True))

    # ---- etapele 2 si 3: banda
    def show_strip(self, d, edit):
        self.d, self.edit = d, edit and not d["comb"]
        self.body.removeAllChildren()
        self.over.removeAllChildren()
        p, B = d["p"], d["B"]
        xs = [q[0] for q in d["strip"]]
        xa, xb = min(xs), max(xs)
        u = max(B, (xb - xa) / 4)                       # masura pentru margini
        self._paper((xa - 0.08 * u, -0.34 * u, xb + 0.08 * u, B + 0.36 * u))
        self.top = ((xa + xb) / 2, B + 0.13 * u)
        self.body.addChild(poly(d["strip"], STRIP, INK, 1.5, 0.0))
        cell = {}
        for o in d["ops"]:
            c = KIND_RGB[o["kind"]]
            cell[o["id"]] = (poly(o["pts"], tint(c, 0.6), c, 1.5), poly(o["pts"], PAPER, tint(c, 0.7), 1.0))
        n = 0
        for k in range(1, d["nst"] + 1):
            x = (k - 1) * p
            self.body.addChild(line([(x, -0.05 * u), (x, B + 0.05 * u)], GREY, 1.0, 0.05, True))
            self.body.addChild(text("Pas " + str(k), x, -0.14 * u, INK, 16, bold=True))
            for o in d["ops"]:
                if o["step"] < k and o["kind"] != "cutit" or o["step"] == k:
                    n += 1
                    self.body.addChild(moved(cell[o["id"]][0 if o["step"] == k else 1], x, 0, 0.1 + 0.002 * n))
        if not d["blank"]:
            for o in d["ops"]:
                if o["kind"] != "cutit":
                    n += 1
                    self.body.addChild(moved(cell[o["id"]][1], d["nst"] * p, 0, 0.1 + 0.002 * n))
            self.body.addChild(text("deseu", d["nst"] * p, -0.14 * u, GREY, 13))
            self.body.addChild(text("sensul de avans  →", xa, -0.27 * u, GREY, 13, center=False))
        z = 0.2 + 0.002 * n
        for q in d["pilots"]:
            x, y, r = q["c"][0] + (d["dec_step"] - 1) * p, q["c"][1], q["d"] / 2
            self.body.addChild(poly([(x + 0.7 * r * math.cos(i * math.pi / 12), y + 0.7 * r * math.sin(i * math.pi / 12))
                                     for i in range(24)],
                                    (1.0, 0.5, 0.06), INK, 1.0, z))
        cx, cy = d["cp"]
        for a, b in (((cx - .05 * u, cy), (cx + .05 * u, cy)), ((cx, cy - .05 * u), (cx, cy + .05 * u))):
            self.body.addChild(line([a, b], (0.8, 0, 0), 2.0, z + 0.1))
        self.body.addChild(text("CP", cx + 0.03 * u, cy + 0.03 * u, (0.8, 0, 0), 13, z + 0.1, False))
        t = f"Semifabricat {num(p)} x {num(B)} mm" if d["blank"] else f"Banda {num(B)} mm    Pas {num(p)} mm"
        self.body.addChild(text(f"{t}    Folosire tabla {num(100 * d['eta'], 1)}%", (xa + xb) / 2, B + 0.26 * u, INK, 15,
                                bold=True))
        self.zt = z + 0.3
        self.mark()

    def ids(self, oid):
        return pasi.group_ids(self.d["ops"], oid, self.grouped)

    def op(self, oid):
        return next((o for o in self.d["ops"] if o["id"] == oid), None)

    def mark(self):
        """Evidentiaza poansonul ales (cu grupul lui)."""
        self.over.removeAllChildren()
        if not self.edit or self.sel is None or self.op(self.sel) is None:
            return
        for i in self.ids(self.sel):
            o = self.op(i)
            self.over.addChild(moved(poly(o["pts"], None, (1.0, 0.55, 0.0), 4.0), (o["step"] - 1) * self.d["p"], 0, self.zt))

    # ---- mouse
    def world(self, pos):
        r = self.vp.devicePixelRatioF()
        q = self.view.getPoint(int(pos.x() * r), int((self.vp.height() - 1 - pos.y()) * r))
        v = self.view.getViewDirection()
        if abs(v.z) < 0.2:
            return None
        t = -q.z / v.z
        return q.x + v.x * t, q.y + v.y * t

    def pixel(self, x, y):
        """Punctul din planul benzii -> pozitia in fereastra (pentru verificari)."""
        r = self.vp.devicePixelRatioF()
        a = self.view.getPointOnViewport(x, y, 0.0)
        return QtCore.QPointF(a[0] / r, self.vp.height() - 1 - a[1] / r)

    def op_at(self, x, y):
        best = None
        for o in self.d["ops"]:
            lx = x - (o["step"] - 1) * self.d["p"]
            b = bbox(o["pts"])
            if b[0] <= lx <= b[2] and b[1] <= y <= b[3] and inside(o["pts"], lx, y):
                A = (b[2] - b[0]) * (b[3] - b[1])
                if best is None or A < best[0]:
                    best = (A, o["id"])
        return best and best[1]

    def verdict(self, oid, k):
        """(ok / warn / bad, motivul, pasii noi) pentru mutarea operatiei in pasul k."""
        ops = self.d["ops"]
        st = pasi.moved_steps(ops, self.ids(oid), oid, k, self.d["max_steps"])
        why = pasi.order_error(ops, st, oid)
        if why:
            return "bad", "Nu se poate: " + why, st
        for a, b, dk, dist in self.d.get("thin", []):
            if st[b] - st[a] == dk:
                return "warn", f"Perete subtire in placa: {num(dist)} mm", st
        return "ok", "Se poate", st

    def eventFilter(self, obj, ev):
        try:
            t = ev.type()
            if not self.edit or t not in (QtCore.QEvent.MouseButtonPress, QtCore.QEvent.MouseMove,
                                          QtCore.QEvent.MouseButtonRelease, QtCore.QEvent.MouseButtonDblClick):
                return False
            if t == QtCore.QEvent.MouseMove:
                if self.drag is None:
                    return False
                self._motion(self.world(ev.position()))
                return True
            if ev.button() != QtCore.Qt.LeftButton:
                return False
            if t == QtCore.QEvent.MouseButtonRelease:
                if self.drag is None:
                    return False
                self._release()
                return True
            w = self.world(ev.position())
            oid = w and self.op_at(*w)
            if not oid:
                return False
            self.sel, self.drag = oid, dict(p0=w, k=self.op(oid)["step"], res=None)
            self.mark()
            self.on_pick(oid)
            return True
        except Exception:
            import traceback
            import FreeCAD as App
            App.Console.PrintError(traceback.format_exc())
            self.drag = None
            return False

    def _motion(self, w):
        if w is None:
            return
        g, d = self.drag, self.d
        o, p = self.op(self.sel), d["p"]
        dx, dy = w[0] - g["p0"][0], w[1] - g["p0"][1]
        if not g.get("on"):
            if max(abs(dx), abs(dy)) < 0.04 * p:
                return
            g["on"] = True
            g["ghost"] = coin.SoSeparator()
            g["tr"] = coin.SoTranslation()
            g["ghost"].addChild(g["tr"])
            for i in self.ids(self.sel):
                q = self.op(i)
                g["ghost"].addChild(moved(poly(q["pts"], tint(KIND_RGB[q["kind"]], 0.8), INK, 2.0), (q["step"] - 1) * p))
        k = min(d["max_steps"], max(1, o["step"] + int(round(dx / p))))
        k = min(k, d["nst"] + 1)
        if k != g["k"] or g["res"] is None:
            g["k"], g["res"] = k, self.verdict(self.sel, k)
            g["col"] = coin.SoSeparator()
            s, why, _ = g["res"] if k != o["step"] else ("ok", "Ramane in pasul " + str(k), None)
            c, x = VERDICT[s], (k - 1) * p
            g["col"].addChild(poly(rect(x - p / 2, -0.02 * d["B"], x + p / 2, 1.02 * d["B"]), None, c, 5.0, self.zt))
            g["col"].addChild(text((f"Pas {k}: " if k != o["step"] else "") + why, *self.top, c, 17, self.zt + 1,
                                   bold=True))
        g["tr"].translation = (dx, dy, self.zt + 0.3)
        self.over.removeAllChildren()
        self.over.addChild(g["col"])
        self.over.addChild(g["ghost"])

    def _release(self):
        g, self.drag = self.drag, None
        self.mark()
        if g.get("on") and g["res"] and g["k"] != self.op(self.sel)["step"] and g["res"][0] != "bad":
            self.on_move(self.sel, g["res"][2])
