"""Editorul de schema si simularea."""
import math
import re
import time

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFont, QKeySequence, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QHBoxLayout,
                               QLabel, QLineEdit, QMainWindow, QPushButton, QSlider, QSplitter, QTableWidget, QTableWidgetItem, QToolBar, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from schema import biblioteci as B
from schema import fire, placi
from schema.model import FARA_CABLAJ, GEN, LEDURI, Eroare, Schema, capsule_potrivite, frumos, info, model_piesa, numar
from schema.motor import Motor
from schema.simboluri import simbol

from .cod_ui import FereastraCod
from .comun import Istoric, Vedere, eroare
from .osciloscop import Grafic, Osciloscop, eficace, medie

G = 1.27
GRUPE = [('Surse', ['GND', 'ALIM', 'VDC', 'VAC', 'GEN', 'IDC', 'ETICHETA']), ('Pasive', ['R', 'C', 'CE', 'L', 'POT', 'TRAFO']),
         ('Comutare / indicatoare', ['COMUTATOR', 'BUTON', 'RELEU', 'SIGURANTA', 'BEC', 'LED']),
         ('Placi cu program (Arduino, ESP)', list(placi.PLACI)),
         ('Instrumente', ['VOLTMETRU', 'AMPERMETRU', 'WATTMETRU', 'OSCILOSCOP'])]
CLASE = [('Tranzistoare bipolare', ('bjt',)), ('MOSFET / JFET / IGBT', ('mos', 'igbt')), ('Diode', ('dioda',)), ('Punti redresoare', ('punte',)),
         ('Amplificatoare operationale', ('ao',)), ('Comparatoare', ('comp',)), ('Stabilizatoare', ('stab', 'ref')), ('Timere 555', ('t555',)),
         ('Optocuploare', ('opto',)), ('Tiristoare', ('tir',)), ('Porti logice', ('logic',)), ('Bistabile / numaratoare', ('secv',))]
NUMEP = dict(val='Valoare', putere='Putere [W]', tensiune='Tensiune max [V]', rs='Rezistenta serie [ohm]', pozitie='Pozitie cursor [%]', imax='Curent max [A]',
             lp='Inductanta primar [H]', rp='Rezistenta primar [ohm]', frecventa='Frecventa [Hz]', faza='Faza [grade]', forma='Forma', offset='Offset [V]',
             umplere='Factor umplere [%]', inchis='Inchis', rezistenta='Rezistenta bobina [ohm]', mod='Mod', usb='Alimentata prin USB')
CLED = dict(rosu='#ff2a1a', verde='#22d83a', galben='#ffc61a', albastru='#2a6bff', alb='#fff6d8')


class Piesa(QGraphicsItem):
    def __init__(self, ed, c):
        super().__init__()
        self.ed, self.c, self.s = ed, c, simbol(c['lib'], c['nume'])
        self.setPos(c['x'], c['y'])
        self.setZValue(2)
        x0, y0, x1, y1 = self.s['cutie']
        q = [self.t(x, y) for x in (x0, x1) for y in (y0, y1)]
        self.r = QRectF(QPointF(min(p.x() for p in q), min(p.y() for p in q)), QPointF(max(p.x() for p in q), max(p.y() for p in q)))
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.fantoma = False

    def t(self, x, y):
        p = Schema.punct(None, {**self.c, 'x': 0, 'y': 0}, x, y)
        return QPointF(*p)

    def boundingRect(self):
        return self.r.adjusted(-9, -7, 9, 7)

    def shape(self):
        p = QPainterPath()
        p.addRect(self.r.adjusted(-.6, -.6, .6, .6))
        return p

    def text(self, p, x, y, t, h, cul, al=Qt.AlignCenter, gros=False):
        f = QFont('Segoe UI')
        f.setPixelSize(40)
        f.setBold(gros)
        p.save()
        p.translate(x, y)
        p.scale(h / 30, h / 30)
        p.setFont(f)
        p.setPen(QColor(cul))
        p.drawText(QRectF(-600 if al & Qt.AlignHCenter else 0 if al & Qt.AlignLeft else -1200, -40, 1200, 80), int(al | Qt.AlignVCenter), t)
        p.restore()

    def paint(self, p, o, w=None):
        c, s, st = self.c, self.s, self.ed.stare.get(self.c['ref'], {})
        if self.fantoma:
            p.setOpacity(.55)
        cul = QColor('#c2410c') if self.isSelected() else QColor('#1d3f8f')
        r = c['ref']
        if c['tip'] == 'LED':
            b = st.get('lum', 0)
            if b > .02:
                k = QColor(CLED.get(c['p']['val'], '#ff0000'))
                k.setAlphaF(min(.2 + .75 * b, .95))
                p.setPen(Qt.NoPen)
                p.setBrush(k)
                p.drawEllipse(self.r.center(), 2.6 + 1.4 * b, 2.6 + 1.4 * b)
        if c['tip'] == 'BEC' and st.get('lum', 0) > .01:
            k = QColor('#ffcf33')
            k.setAlphaF(min(st['lum'], 1) * .95)
            p.setPen(Qt.NoPen)
            p.setBrush(k)
            p.drawEllipse(QPointF(0, 0), 2.54, 2.54)
        for g in s['gr']:
            if g[0] == 'T':
                q = self.t(g[1], g[2])
                self.text(p, q.x(), q.y(), g[3], g[4], '#1d3f8f')
                continue
            pen = QPen(cul, max(g[-2] if g[0] != 'A' else g[-1], .18))
            pen.setCapStyle(Qt.RoundCap)
            p.setPen(pen)
            plin = g[-1] if g[0] != 'A' else 0
            p.setBrush(QBrush(cul) if plin == 2 else QBrush(QColor(255, 253, 225, 210)) if plin == 1 else Qt.NoBrush)
            if g[0] == 'L':
                q = QPolygonF([self.t(*a) for a in g[1]])
                p.drawPolygon(q) if g[1][0] == g[1][-1] or plin else p.drawPolyline(q)
            elif g[0] == 'C':
                p.drawEllipse(self.t(g[1], g[2]), g[3], g[3])
            else:
                p.drawPath(_arc(*[self.t(g[i], g[i + 1]) for i in (1, 3, 5)]))
        for k, a in enumerate(s['pini']):
            if a['ascuns']:
                continue
            e, d = self.t(a['x'], a['y']), self.t(a['dx'], a['dy'])
            p.setPen(QPen(cul, .18))
            p.drawLine(e, d)
            if (r, k) not in self.ed.legati and not self.fantoma:
                p.setPen(QPen(QColor('#d13c2a'), .15))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(e, .35, .35)
            v = d - e
            L = math.hypot(v.x(), v.y())
            if L < .1:
                continue
            u = v / L
            if not s['fara_nr'] and L > 1.5:
                m = (e + d) / 2
                self.text(p, m.x() + (.75 if abs(u.y()) > .5 else 0), m.y() - (.7 if abs(u.x()) > .5 else 0), a['n'], .85, '#a03030')
            if not s['fara_nume'] and a['nume'] not in ('', '~'):
                q = d + u * .5
                n = re.sub(r'~\{(.*?)\}', r'/\1', a['nume'])
                if abs(u.x()) > .5:
                    self.text(p, q.x(), q.y(), n, 1.0, '#33507a', Qt.AlignLeft if u.x() > 0 else Qt.AlignRight)
                else:
                    self.text(p, q.x(), q.y() + u.y() * .5, n, .95, '#33507a')
        if c['tip'] in placi.PLACI:
            q, b = self.r.center(), st.get('led', 0)
            self.text(p, q.x(), q.y() - 1.2, 'dublu clic: program', 1.0, '#8a93a0')
            p.setPen(QPen(QColor('#7a4a00'), .15))
            k = QColor('#ff8a00')
            k.setAlphaF(min(.1 + .9 * b, 1))
            p.setBrush(k)
            p.drawEllipse(QPointF(q.x(), q.y() + 1.2), .8, .8)
        self._mobil(p, st, cul)
        self._etichete(p, st)

    def _mobil(self, p, st, cul):
        t = self.c['tip']
        p.setPen(QPen(cul, .3))
        if t in ('COMUTATOR', 'BUTON'):
            on = self.c['p']['inchis']
            if t == 'BUTON':
                y = -.55 if on else -1.5
                p.drawLine(self.t(-2.2, y), self.t(2.2, y))
                p.drawLine(self.t(0, y), self.t(0, y - 1.5))
            else:
                p.drawLine(self.t(-1.65, -.1), self.t(1.7, -.1 if on else -2.0))
        elif t == 'RELEU':
            on = st.get('on', False)
            p.drawLine(self.t(5.08, 1.65), self.t(7.45 if on else 2.7, -1.75))
        elif t == 'SIGURANTA' and st.get('ars'):
            p.setPen(QPen(QColor('#d11'), .5))
            p.drawLine(self.t(-1.5, -1.5), self.t(1.5, 1.5))
            p.drawLine(self.t(-1.5, 1.5), self.t(1.5, -1.5))
        elif t == 'POT':
            x = self.r.right() + .4
            self.text(p, x, 2.4, f'{float(self.c["p"]["pozitie"]):.0f} %', 1.1, '#7a4a00', Qt.AlignLeft)

    def _etichete(self, p, st):
        c, t = self.c, self.c['tip']
        if t == 'GND':
            return
        if t in ('ALIM', 'ETICHETA'):
            sus = self.r.center().y() <= .1
            y = self.r.top() - 1 if sus else self.r.bottom() + 1
            self.text(p, self.r.center().x(), y, c['p']['val'], 1.5, '#8a1c1c', gros=True)
            return
        v = c['p'].get('val', '')
        if t in ('GEN', 'VAC'):
            v = f'{v} V  {c["p"]["frecventa"]} Hz'
        elif t == 'VDC':
            v = f'{v} V'
        elif t == 'BEC':
            v = f'{v} V / {c["p"]["putere"]} W'
        elif t == 'SIGURANTA':
            v = f'{v} A'
        elif t == 'RELEU':
            v = f'{v} V'
        if self.r.height() > self.r.width() and self.r.width() < 12:
            self.text(p, self.r.right() + .5, -.85, c['ref'], 1.35, '#222', Qt.AlignLeft, True)
            self.text(p, self.r.right() + .5, .95, v, 1.25, '#555', Qt.AlignLeft)
        else:
            self.text(p, self.r.center().x(), self.r.top() - 2.3, c['ref'], 1.35, '#222', gros=True)
            self.text(p, self.r.center().x(), self.r.top() - .7, v, 1.2, '#555')
        if t in ('VOLTMETRU', 'AMPERMETRU', 'WATTMETRU'):
            x, y = (self.r.right() + .6, 1.4) if t != 'WATTMETRU' else (-4.6, self.r.bottom() + .5)
            p.setPen(QPen(QColor('#22332a'), .2))
            p.setBrush(QColor('#0c2417'))
            p.drawRoundedRect(QRectF(x, y, 9.4, 2.7), .4, .4)
            self.text(p, x + 4.7, y + 1.35, st.get('text', '----'), 1.45, '#7dff9a', gros=True)
        if st.get('al'):
            self.text(p, self.r.center().x(), self.r.bottom() + 1.4, st['al'], 1.25, '#d11111', gros=True)


def _arc(a, m, b):
    """arc prin trei puncte"""
    ax, ay, bx, by, cx, cy = a.x(), a.y(), m.x(), m.y(), b.x(), b.y()
    d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
    p = QPainterPath(a)
    if abs(d) < 1e-9:
        p.lineTo(b)
        return p
    ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
    uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
    r = math.hypot(ax - ux, ay - uy)
    f = [math.atan2(y - uy, x - ux) for x, y in ((ax, ay), (bx, by), (cx, cy))]
    t1, t2 = (f[1] - f[0]) % (2 * math.pi), (f[2] - f[0]) % (2 * math.pi)
    if t1 > t2:
        t2 -= 2 * math.pi
    for k in range(1, 17):
        q = f[0] + t2 * k / 16
        p.lineTo(ux + r * math.cos(q), uy + r * math.sin(q))
    return p


class Fir(QGraphicsPathItem):
    def __init__(self, k, l):
        super().__init__()
        self.k = k
        p = QPainterPath(QPointF(*l[0]))
        for q in l[1:]:
            p.lineTo(*q)
        self.setPath(p)
        self.setZValue(1)
        self.setFlag(QGraphicsItem.ItemIsSelectable)

    def shape(self):
        from PySide6.QtGui import QPainterPathStroker
        s = QPainterPathStroker()
        s.setWidth(1)
        return s.createStroke(self.path())

    def paint(self, p, o, w=None):
        p.setPen(QPen(QColor('#e07a10' if self.isSelected() else '#b3261e'), .42 if self.isSelected() else .28, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPath(self.path())


class Plansa(Vedere):
    def __init__(self, ed):
        self.sc = QGraphicsScene(-2000, -2000, 4000, 4000)
        super().__init__(self.sc)
        self.ed = ed
        self.nou = self.fant = self.fir0 = self.trage = None
        self.urma = None
        self.setAcceptDrops(False)

    def drawBackground(self, p, r):
        p.fillRect(r, QColor('#fdfdfb'))
        k = self.transform().m11()
        if k < 2.2:
            return
        p.setPen(QPen(QColor('#c6ccd4'), 1.4 / k))
        s = 2.54
        x0, y0 = math.floor(r.left() / s), math.floor(r.top() / s)
        p.drawPoints([QPointF(i * s, j * s) for i in range(x0, int(r.right() / s) + 2) for j in range(y0, int(r.bottom() / s) + 2)])

    def poz(self, e):
        return self.mapToScene(e.position().toPoint())

    @staticmethod
    def prinde(q):
        return round(round(q.x() / G) * G, 3), round(round(q.y() / G) * G, 3)

    # ---- plasare piesa noua
    def incepe(self, arg):
        self.renunta()
        self.nou = dict(arg, rot=0, og=False)
        self._fantoma(self.mapToScene(self.viewport().rect().center()))
        self.setFocus()

    def _fantoma(self, q):
        if self.fant:
            self.sc.removeItem(self.fant)
        s = Schema()
        a = self.nou
        r = s.adauga(a['tip'], *self.prinde(q), rot=a['rot'], og=a['og'], lib=a.get('lib'), nume=a.get('nume'), capsula='', ref='X')
        self.fant = Piesa(self.ed, s.piese[r])
        self.fant.fantoma = True
        self.fant.setZValue(9)
        self.sc.addItem(self.fant)

    def renunta(self):
        for n in ('fant', 'urma'):
            if getattr(self, n):
                self.sc.removeItem(getattr(self, n))
            setattr(self, n, None)
        self.nou = self.fir0 = self.trage = None

    # ---- mouse
    def capat(self, q):
        """pin sau punct de fir sub cursor -> (x, y) sau None"""
        s, raza = self.ed.s, max(.9, 7 / self.transform().m11())
        best = None
        for c in s.piese.values():
            for p, xy in s.pini(c):
                d = math.hypot(xy[0] - q.x(), xy[1] - q.y())
                if d < raza and (best is None or d < best[0]):
                    best = (d, xy)
        if best:
            return best[1]
        g = self.prinde(q)
        for l in s.fire:
            for a, b in zip(l, l[1:]):
                if min(a[0], b[0]) - .01 <= g[0] <= max(a[0], b[0]) + .01 and min(a[1], b[1]) - .01 <= g[1] <= max(a[1], b[1]) + .01:
                    if math.hypot(g[0] - q.x(), g[1] - q.y()) < raza:
                        return g
        return None

    def mousePressEvent(self, e):
        q, ed = self.poz(e), self.ed
        if e.button() == Qt.RightButton:
            self.renunta()
            return
        if e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        if self.nou:
            a = self.nou
            try:
                x, y = self.prinde(q)
                ed.s.adauga(a['tip'], x, y, rot=a['rot'], og=a['og'], lib=a.get('lib'), nume=a.get('nume'), **a.get('p', {}))
            except Eroare as x:
                eroare(ed, x)
                self.renunta()
                return
            ed.schimbat()                            # redesenarea renunta la piesa; o reia pentru urmatorul clic
            self.nou = a
            self._fantoma(q)
            return
        if self.fir0:
            t = self.capat(q)
            z = t or self.prinde(q)
            l = fire.traseu(ed.s, self.fir0, z)
            a0 = self.fir0
            if l:
                ed.s.fire.append(l)
                ed.schimbat()
            self.renunta()
            if not t and z != a0:                    # in gol: continua firul
                self.fir0 = z
            return
        it = self.itemAt(e.position().toPoint())
        if ed.ruleaza and isinstance(it, Piesa) and it.c['tip'] in ('COMUTATOR', 'BUTON'):
            ed.comuta(it.c, True if it.c['tip'] == 'BUTON' else not it.c['p']['inchis'])
            self.apasat = it.c if it.c['tip'] == 'BUTON' else None
            return
        t = self.capat(q)
        if t and not ed.ruleaza:
            self.fir0 = t
            return
        if isinstance(it, Piesa):
            if not it.isSelected() and not e.modifiers() & Qt.ControlModifier:
                self.sc.clearSelection()
            it.setSelected(True)
            if not ed.ruleaza:
                self.trage = (self.prinde(q), [i for i in self.sc.selectedItems() if isinstance(i, Piesa)], (0, 0))
            return
        self.setDragMode(self.DragMode.RubberBandDrag if it is None else self.DragMode.NoDrag)
        super().mousePressEvent(e)

    apasat = None

    def mouseMoveEvent(self, e):
        q = self.poz(e)
        if self.nou:
            self.fant.setPos(*self.prinde(q))
            self.fant.c.update(x=self.fant.pos().x(), y=self.fant.pos().y())
        elif self.fir0:
            z = self.capat(q) or self.prinde(q)
            l = fire.traseu(self.ed.s, self.fir0, z)
            if self.urma:
                self.sc.removeItem(self.urma)
                self.urma = None
            if l:
                self.urma = Fir(-1, l)
                self.urma.setOpacity(.55)
                self.sc.addItem(self.urma)
        elif self.trage:
            a, it, _ = self.trage
            b = self.prinde(q)
            d = round(b[0] - a[0], 3), round(b[1] - a[1], 3)
            self.trage = (a, it, d)
            for i in it:
                i.setPos(i.c['x'] + d[0], i.c['y'] + d[1])
        else:
            self.setCursor(Qt.CrossCursor if not self.ed.ruleaza and self._pan is None and self.capat(q) else Qt.ArrowCursor)
            self.ed.arata_nod(q)
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.apasat is not None:
            self.ed.comuta(self.apasat, False)
            self.apasat = None
            return
        if self.trage:
            _, it, d = self.trage
            self.trage = None
            if d != (0, 0):
                self.ed.muta([i.c['ref'] for i in it], *d)
            return
        super().mouseReleaseEvent(e)
        self.setDragMode(self.DragMode.NoDrag)

    def mouseDoubleClickEvent(self, e):
        self.renunta()
        it = self.itemAt(e.position().toPoint())
        if isinstance(it, Piesa):
            self.ed.deschide(it.c['ref'])

    def wheelEvent(self, e):
        it = self.itemAt(e.position().toPoint())
        if self.ed.ruleaza and isinstance(it, Piesa) and it.c['tip'] == 'POT':
            self.ed.cursor(it.c, float(it.c['p']['pozitie']) + (2 if e.angleDelta().y() > 0 else -2))
            return
        super().wheelEvent(e)

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Escape:
            self.renunta()
            self.sc.clearSelection()
        elif self.nou and k in (Qt.Key_R, Qt.Key_X):
            if k == Qt.Key_R:
                self.nou['rot'] = (self.nou['rot'] + 90) % 360
            else:
                self.nou['og'] = not self.nou['og']
            self._fantoma(QPointF(self.fant.c['x'], self.fant.c['y']))
        elif k == Qt.Key_R:
            self.ed.roteste()
        elif k == Qt.Key_X and not e.modifiers():
            self.ed.roteste(True)
        elif k in (Qt.Key_Delete, Qt.Key_Backspace):
            self.ed.sterge()
        else:
            super().keyPressEvent(e)


class Biblioteca(QWidget):
    ales = Signal(dict)

    def __init__(self):
        super().__init__()
        l = QVBoxLayout(self)
        l.setContentsMargins(4, 4, 4, 4)
        self.cauta = QLineEdit()
        self.cauta.setPlaceholderText('Cauta piesa: BC547, 7805, op amp...')
        self.cauta.setClearButtonEnabled(True)
        self.sim = QCheckBox('Numai piese care pot fi simulate')
        self.sim.setChecked(True)
        self.arb = QTreeWidget()
        self.arb.setHeaderHidden(True)
        self.desc = QLabel()
        self.desc.setWordWrap(True)
        self.desc.setMinimumHeight(92)
        self.desc.setAlignment(Qt.AlignTop)
        for w in (self.cauta, self.sim, self.arb, self.desc):
            l.addWidget(w, 1 if w is self.arb else 0)
        self.t = QTimer(singleShot=True, interval=220)
        self.t.timeout.connect(self.umple)
        self.cauta.textChanged.connect(lambda: self.t.start())
        self.sim.toggled.connect(self.umple)
        self.arb.itemClicked.connect(self._clic)
        self.arb.currentItemChanged.connect(lambda i, _: self._arata(i))
        self.arb.itemExpanded.connect(self._desfa)
        self.umple()

    def umple(self):
        self.arb.clear()
        q = self.cauta.text().strip()
        if not q:
            for g, l in GRUPE:
                a = QTreeWidgetItem(self.arb, [g])
                for t in l:
                    i = QTreeWidgetItem(a, [GEN[t][5].split(' (')[0].split(';')[0].split(':')[0]])
                    i.setData(0, Qt.UserRole, dict(tip=t))
                a.setExpanded(True)
            for g, cl in CLASE:
                n = B.db().execute(f'select count(*) from piesa where clasa in ({",".join("?" * len(cl))})', cl).fetchone()[0]
                a = QTreeWidgetItem(self.arb, [f'{g} ({n})'])
                a.setData(0, Qt.UserRole + 1, cl)
                a.setChildIndicatorPolicy(QTreeWidgetItem.ShowIndicator)
            return
        for t, v in GEN.items():
            if q.lower() in v[5].lower():
                QTreeWidgetItem(self.arb, [v[5]]).setData(0, Qt.UserRole, dict(tip=t))
        cuv = q.split()
        c = ' and '.join(["(s.nume like ? or s.descr like ? or s.chei like ?)"] * len(cuv))
        r = B.db().execute(f"""select s.lib,s.nume,p.clasa from simb s {"" if self.sim.isChecked() else "left "}join piesa p on p.lib=s.lib and p.nume=s.nume
                             where {c} and s.lib not in ('power','Graphic','Simulation_SPICE')
                             order by (s.nume like ?) desc, p.clasa is null, length(s.nume), s.nume limit 300""",
                           [f'%{a}%' for a in cuv for _ in range(3)] + [cuv[0] + '%']).fetchall()
        for lib, n, cl in r:
            i = QTreeWidgetItem(self.arb, [n if cl else n + '   (doar cablaj)'])
            i.setData(0, Qt.UserRole, dict(tip='IC', lib=lib, nume=n))
            if not cl:
                i.setForeground(0, QColor('#8a8f98'))
        if not self.arb.topLevelItemCount():
            QTreeWidgetItem(self.arb, ['Nimic gasit' + ('. Debifeaza filtrul de mai sus.' if self.sim.isChecked() else '')])

    def _desfa(self, a):
        cl = a.data(0, Qt.UserRole + 1)
        if cl and not a.childCount():
            for lib, n in B.db().execute(f'select lib,nume from piesa where clasa in ({",".join("?" * len(cl))}) order by nume', cl):
                QTreeWidgetItem(a, [n]).setData(0, Qt.UserRole, dict(tip='IC', lib=lib, nume=n))

    def _arata(self, i):
        d = i and i.data(0, Qt.UserRole)
        if not d:
            return
        if d['tip'] != 'IC':
            self.desc.setText(GEN[d['tip']][5])
            return
        r, m = info(d['lib'], d['nume']), model_piesa(d['lib'], d['nume'])
        t = f'<b>{d["nume"]}</b><br>{r["descr"]}<br>'
        t += f'<span style="color:#1f7a3a">Test: {m["test"]}</span>' if m else '<span style="color:#a04000">Fara model de simulare; se poate folosi pentru cablaj.</span>'
        if r['foaie'].startswith('http'):
            t += f'<br><a href="{r["foaie"]}">foaia de catalog</a>'
        self.desc.setOpenExternalLinks(True)
        self.desc.setText(t)

    def _clic(self, i):
        d = i.data(0, Qt.UserRole)
        if d:
            self.ales.emit(d)


class Proprietati(QDialog):
    def __init__(self, ed, c):
        super().__init__(ed)
        self.ed, self.c = ed, c
        self.setWindowTitle(f'{c["ref"]} - {GEN[c["tip"]][5] if c["tip"] != "IC" else c["nume"]}')
        self.setMinimumWidth(420)
        f = QFormLayout(self)
        self.ref = QLineEdit(c['ref'])
        if not c['ref'].startswith('#'):
            f.addRow('Nume', self.ref)
        self.w = {}
        for k, v in c['p'].items():
            if k == 'cod':
                continue
            if k == 'forma':
                w = QComboBox()
                w.addItems(['sinus', 'dreptunghi', 'triunghi'])
                w.setCurrentText(v)
            elif k == 'mod':
                w = QComboBox()
                w.addItems(['CC', 'CA'])
                w.setCurrentText(v)
            elif k == 'val' and c['tip'] == 'LED':
                w = QComboBox()
                w.addItems(list(LEDURI))
                w.setCurrentText(v)
            elif isinstance(v, bool):
                w = QCheckBox()
                w.setChecked(v)
            else:
                w = QLineEdit(str(v))
            self.w[k] = w
            et = NUMEP.get(k, k)
            if k == 'val':
                et = {'VDC': 'Tensiune [V]', 'VAC': 'Tensiune eficace [V]', 'GEN': 'Amplitudine de varf [V]', 'IDC': 'Curent [A]', 'LED': 'Culoare', 'BEC': 'Tensiune nominala [V]',
                      'SIGURANTA': 'Curent nominal [A]', 'RELEU': 'Tensiune bobina [V]', 'TRAFO': 'Raport U1:U2', 'ALIM': 'Nume (contine tensiunea)', 'ETICHETA': 'Nume nod'}.get(c['tip'], et)
            f.addRow(et, w)
        self.cap = None
        if c['tip'] not in FARA_CABLAJ:
            self.cap = QComboBox()
            self.cap.setEditable(True)
            self.cap.setMaxVisibleItems(22)
            self.cap.addItems(_capsule(c))
            self.cap.setCurrentText(c['capsula'])
            f.addRow('Capsula pentru cablaj', self.cap)
        if c['tip'] == 'IC':
            m = model_piesa(c['lib'], c['nume'])
            l = QLabel(('Model verificat: ' + m['test']) if m else 'Fara model de simulare.')
            l.setWordWrap(True)
            f.addRow('Simulare', l)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(self.ok)
        b.rejected.connect(self.reject)
        f.addRow(b)

    def ok(self):
        c, nou = self.c, {}
        try:
            for k, w in self.w.items():
                v = w.isChecked() if isinstance(w, QCheckBox) else w.currentText() if isinstance(w, QComboBox) else w.text().strip()
                if isinstance(w, QLineEdit) and not (k == 'val' and c['tip'] in ('IC', 'TRAFO', 'ALIM', 'ETICHETA', *placi.PLACI)):
                    numar(v)
                if k in ('pozitie', 'umplere'):
                    v = min(max(numar(v), 0), 100)
                if k == 'val' and not str(v):
                    raise Eroare('Valoarea lipseste.')
                nou[k] = v
            self.ed.s.redenumeste(c['ref'], self.ref.text())
        except Eroare as e:
            return eroare(self, e)
        c['p'].update(nou)
        if self.cap:
            c['capsula'] = self.cap.currentText().strip()
        self.accept()


def _capsule(c):
    from cablaj.capsule import CATALOG
    if c['tip'] == 'IC':
        r = info(c['lib'], c['nume'])
        np_ = {a.split('=')[0] for a in r['pini'].split('|')}
        pr = [k for k, f in CATALOG.items() if {p['n'] for p in f['pads']} == np_]
        return list(dict.fromkeys(([c['capsula']] if c['capsula'] else []) + ([r['capsula']] if r['capsula'] else []) + capsule_potrivite(r, 60) + pr))
    np_ = {p['n'] for p in simbol(c['lib'], c['nume'])['pini']}
    return [k for k, f in CATALOG.items() if {p['n'] for p in f['pads']} >= np_]


class EditorSchema(QMainWindow):
    spre_cablaj = Signal()
    modificat = Signal()

    def __init__(self):
        super().__init__()
        self.s = Schema()
        self.stare, self.legati, self.item = {}, set(), {}
        self.ruleaza, self.motor, self.nl = False, Motor(), None
        self.osc, self.ferestre, self.coduri = {}, [], {}
        self.ist = Istoric(lambda: self.s.json(), self._din_istoric)
        self.pl = Plansa(self)
        self.bib = Biblioteca()
        self.bib.ales.connect(self._piesa_noua)
        sp = QSplitter()
        sp.addWidget(self.bib)
        sp.addWidget(self.pl)
        sp.setSizes([270, 1000])
        sp.setStretchFactor(1, 1)
        self.setCentralWidget(sp)
        self._bara()
        self.info = QLabel()
        self.timp = QLabel()
        self.statusBar().addWidget(self.info, 1)
        self.statusBar().addPermanentWidget(self.timp)
        self.ceas = QTimer(interval=30)
        self.ceas.timeout.connect(self._citeste)
        self.redesen()

    def _bara(self):
        b = QToolBar(movable=False)
        self.addToolBar(b)

        def act(t, f, sc=None, tip='', nume=None):
            a = QAction(t, self)
            a.triggered.connect(lambda *_: f())
            if sc:
                a.setShortcut(QKeySequence(sc))
                a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
            a.setToolTip(tip + (f' ({sc})' if sc else ''))
            b.addAction(a)
            self.addAction(a)
            if nume:
                b.widgetForAction(a).setObjectName(nume)
            return a
        self.a_run = act('Porneste', self.porneste, 'F5', 'Simulare interactiva', 'porneste')
        self.a_stop = act('Opreste', self.opreste, 'F6', 'Opreste simularea', 'opreste')
        self.a_stop.setEnabled(False)
        b.addWidget(QLabel(' Viteza '))
        self.vit = QComboBox()
        for t, v in (('timp real', 1), ('1/2', .5), ('1/10', .1), ('1/100', .01), ('1/1000', .001), ('maxima', 1e6)):
            self.vit.addItem(t, v)
        self.vit.currentIndexChanged.connect(lambda: self.ruleaza and self._trimite(('viteza', self.vit.currentData())))
        b.addWidget(self.vit)
        b.addSeparator()
        act('Punct static', self.an_op, tip='Tensiunile si curentii in regim continuu')
        act('In timp', self.an_tran, tip='Analiza in timp, cu grafic')
        act('Bode', self.an_ac, tip='Raspuns in frecventa')
        act('Baleiaj CC', self.an_dc, tip='Variaza tensiunea unei surse')
        b.addSeparator()
        act('Roteste', self.roteste, tip='R')
        act('Oglindeste', lambda: self.roteste(True), tip='X')
        act('Sterge', self.sterge, tip='Del')
        act('Dubleaza', self.dubleaza, 'Ctrl+D')
        act('Anuleaza', lambda: self.ist.muta(-1), 'Ctrl+Z')
        act('Refa', lambda: self.ist.muta(1), 'Ctrl+Y')
        act('Incadreaza', self.incadreaza, 'Home')
        b.addSeparator()
        act('Fa cablajul', self.spre_cablaj.emit, 'F9', 'Trece piesele si legaturile in editorul de cablaj', 'tot')

    # ---- model <-> plansa
    def _piesa_noua(self, d):
        if self.ruleaza:
            self.opreste()
        self.pl.incepe(d)

    def incarca(self, s):
        self.opreste()
        for w in self.coduri.values():
            w.close()
        self.coduri = {}
        self.s = s
        self.ist.goleste()
        self.redesen()
        self.incadreaza()

    def _din_istoric(self, t):
        import json
        self.opreste()
        self.s = Schema.din_dict(json.loads(t))
        self.redesen()
        self.modificat.emit()

    def schimbat(self):
        self.redesen()
        if self.ist.noteaza():
            self.modificat.emit()

    def redesen(self):
        self.pl.renunta()
        sc = self.pl.sc
        ales = {i.c['ref'] for i in sc.selectedItems() if isinstance(i, Piesa)}
        sc.clear()
        pin, self.nodfir, jon = self.s.noduri()
        nr = {}
        for n in list(pin.values()) + self.nodfir:
            nr[n] = nr.get(n, 0) + 1
        self.legati = {a for a, n in pin.items() if nr[n] > 1}
        self.pin = pin
        self.item = {}
        for r, c in self.s.piese.items():
            i = self.item[r] = Piesa(self, c)
            sc.addItem(i)
            i.setSelected(r in ales)
        for k, l in enumerate(self.s.fire):
            sc.addItem(Fir(k, l))
        for x, y in jon:
            e = sc.addEllipse(x - .5, y - .5, 1, 1, QPen(Qt.NoPen), QBrush(QColor('#b3261e')))
            e.setZValue(3)

    def incadreaza(self):
        r = QRectF()
        for i in self.item.values():
            r = r.united(i.sceneBoundingRect().adjusted(6, 4, -6, -4))
        self.pl.incadreaza(r)

    # ---- editare
    def muta(self, refs, dx, dy):
        s = self.s
        vechi = {xy for r in refs for _, xy in s.pini(s.piese[r])}
        for r in refs:
            c = s.piese[r]
            c['x'], c['y'] = round(c['x'] + dx, 3), round(c['y'] + dy, 3)
        ramase = {xy for r, c in s.piese.items() if r not in refs for _, xy in s.pini(c)}
        self._reface(lambda p: (round(p[0] + dx, 3), round(p[1] + dy, 3)) if p in vechi and p not in ramase else p)
        self.schimbat()

    def _reface(self, f):
        """firele prinse de pinii mutati: cele mutate la ambele capete se translateaza, celelalte se retraseaza"""
        s = self.s
        de_facut = []
        for l in s.fire:
            a, b = f(l[0]), f(l[-1])
            if a != l[0] or b != l[-1]:
                d = (a[0] - l[0][0], a[1] - l[0][1])
                if a != l[0] and b != l[-1] and abs(b[0] - l[-1][0] - d[0]) < 1e-3 and abs(b[1] - l[-1][1] - d[1]) < 1e-3:
                    l[:] = [(round(p[0] + d[0], 3), round(p[1] + d[1], 3)) for p in l]
                else:
                    de_facut.append((l, a, b))
        s.fire = [l for l in s.fire if not any(l is q[0] for q in de_facut)]
        for _, a, b in de_facut:
            q = fire.traseu(s, a, b)
            if q:
                s.fire.append(q)

    def alese(self):
        return [i.c for i in self.pl.sc.selectedItems() if isinstance(i, Piesa)]

    def roteste(self, oglinda=False):
        if self.ruleaza:
            return
        for c in self.alese():
            v = [xy for _, xy in self.s.pini(c)]
            if oglinda:
                c['og'] = not c['og']
                c['rot'] = -c['rot'] % 360
            else:
                c['rot'] = (c['rot'] + 90) % 360
            h = dict(zip(v, [xy for _, xy in self.s.pini(c)]))
            alt = {xy for r, q in self.s.piese.items() if q is not c for _, xy in self.s.pini(q)}
            self._reface(lambda p: h[p] if p in h and p not in alt else p)
        self.schimbat()

    def sterge(self):
        if self.ruleaza:
            return
        it = self.pl.sc.selectedItems()
        f = {i.k for i in it if isinstance(i, Fir)}
        self.s.fire = [l for k, l in enumerate(self.s.fire) if k not in f]
        for i in it:
            if isinstance(i, Piesa):
                self.s.piese.pop(i.c['ref'], None)
        self.pl.sc.clearSelection()
        self.schimbat()

    def dubleaza(self):
        import copy
        nou = []
        for c in self.alese():
            q = copy.deepcopy(c)
            q['ref'] = self.s.ref_nou(re.sub(r'\d+$', '', c['ref']))
            q['x'], q['y'] = round(q['x'] + 5.08, 3), round(q['y'] + 5.08, 3)
            self.s.piese[q['ref']] = q
            nou.append(q['ref'])
        self.schimbat()
        self.pl.sc.clearSelection()
        for r in nou:
            self.item[r].setSelected(True)

    def deschide(self, ref):
        c = self.s.piese[ref]
        if c['tip'] == 'OSCILOSCOP':
            return self.arata_osc(ref)
        if self.ruleaza and c['tip'] in ('COMUTATOR', 'BUTON'):
            return
        if c['tip'] == 'GND':
            return
        if c['tip'] in placi.PLACI:
            return self.arata_cod(ref)
        self.proprietati(ref)

    def proprietati(self, ref):
        c = self.s.piese.get(ref)
        if not c:
            return
        era = self.ruleaza
        if Proprietati(self, c).exec():
            if era:
                self.opreste()
            self.schimbat()
            if era:
                self.porneste()

    def arata_cod(self, ref):
        w = self.coduri.get(ref)
        if w is None or w.tip != self.s.piese[ref]['tip']:
            w = self.coduri[ref] = FereastraCod(self, ref)
        elif w.cod.toPlainText() != self.s.piese[ref]['p']['cod']:        # schimbat prin anulare
            w.cod.setPlainText(self.s.piese[ref]['p']['cod'])
        w.show()
        w.raise_()
        return w

    # ---- simulare interactiva
    def porneste(self):
        if self.ruleaza:
            return
        self.pl.renunta()
        try:
            self.nl = nl = self.s.netlist(viu=True)
            pas = self.s.pas_auto()
            self.motor.porneste(bool(nl['placi']))
        except (Eroare, RuntimeError, OSError) as e:
            return eroare(self, e, 'Simularea nu poate porni')
        self._avert(nl)
        self.t, self.D, self.col = np.zeros(0), np.zeros((0, 0), np.float32), {}
        self.lot, self.nlot, self.ritm = [], 0, (time.perf_counter(), 0.0, '')
        self.stare, self.arse, self.nr_tact = {}, set(), 0
        self.motor.con.send(('viu', nl['linii'], nl['ext'], pas, self.vit.currentData(), nl['placi'], nl['salt']))
        self.ruleaza = True
        for w in self.coduri.values():
            w.mon.clear()
        self.a_run.setEnabled(False)
        self.a_stop.setEnabled(True)
        self.bib.setEnabled(False)
        self.ceas.start()
        for r, c in self.s.piese.items():
            if c['tip'] == 'OSCILOSCOP' and any((r, k) in self.legati for k in range(4)):
                self.arata_osc(r)

    def _avert(self, nl):
        t = nl['avert'][:3]
        if nl['fara']:
            t = ['Fara model, NU sunt simulate: ' + ', '.join(nl['fara'])] + t
        self.info.setText('  |  '.join(t))
        self.info.setStyleSheet('color:#b03000; font-weight:600' if t else '')

    def _trimite(self, m):
        try:
            self.motor.con.send(m)
        except (OSError, EOFError):
            pass

    def opreste(self):
        self.pl.renunta()
        if not self.ruleaza:
            return
        self.ceas.stop()
        self.ruleaza = False
        self.motor.inchide()                     # procesul simularii se termina; altul porneste la nevoie
        self.a_run.setEnabled(True)
        self.a_stop.setEnabled(False)
        self.bib.setEnabled(True)
        self.stare = {r: {k: v for k, v in s.items() if k in ('text', 'al')} for r, s in self.stare.items()}
        self.pl.viewport().update()

    def comuta(self, c, on):
        c['p']['inchis'] = on
        self._trimite(('ext', {f'v{c["ref"]}_ctl'.lower(): 1.0 if on else 0.0}))
        self.pl.viewport().update()

    def cursor(self, c, v):
        v = min(max(v, 0), 100)
        c['p']['pozitie'] = v
        self._trimite(('ext', {f'v{c["ref"]}_ctl'.lower(): v / 100}))
        self.pl.viewport().update()

    def _citeste(self):
        con = self.motor.con
        try:
            n = 0
            while con.poll() and n < 200:
                m = con.recv()
                n += 1
                if m[0] == 'd':
                    if not self.col:
                        self.col = {a: i for i, a in enumerate(m[1])}
                    self.lot.append(m[2])
                    self.nlot += len(m[2])
                elif m[0] == 'serial':
                    if m[1] in self.s.piese:
                        if m[1] not in self.coduri:
                            self.coduri[m[1]] = FereastraCod(self, m[1])
                        self.coduri[m[1]].primit(m[2])
                elif m[0] == 'led':
                    for r, b in m[1].items():
                        self.stare.setdefault(r, {})['led'] = b
                    self.pl.viewport().update()
                elif m[0] == 'eroare' and len(m) == 4:            # programul de pe o placa
                    self.arata_cod(m[1]).eroare_rulare(m[2], m[3])
                elif m[0] == 'eroare':
                    self.opreste()
                    return eroare(self, 'Simularea s-a oprit:\n' + '\n'.join(m[1][:6]))
        except (EOFError, OSError):
            self.opreste()
            return eroare(self, 'Motorul de simulare s-a oprit neasteptat la acest circuit.')
        if not self.lot:
            return
        N = np.concatenate(self.lot)
        self.lot = []
        t = N[:, self.col['time']]
        maxim = 250000
        self.t = np.concatenate([self.t, t])[-maxim:]
        self.D = np.concatenate([self.D, N.astype(np.float32)])[-maxim:] if self.D.size else N.astype(np.float32)
        acum = time.perf_counter()
        if acum - self.ritm[0] > 1:
            v = (float(self.t[-1]) - self.ritm[1]) / (acum - self.ritm[0])
            self.ritm = (acum, float(self.t[-1]), f'   ({v:.2g} s simulate pe secunda)' if v < .9 * self.vit.currentData() else '')
        self.timp.setText(f'timp simulat {frumos(float(self.t[-1]), "s", 5)}{self.ritm[2]}   ')
        self.nr_tact += 1
        if self.nr_tact % 4 == 0:
            self._masoara()
        for o in self.osc.values():
            if o.isVisible():
                o.improspateaza()

    def v(self, nod):
        """tensiunea unui nod SPICE in timp"""
        if nod == '0':
            return np.zeros(len(self.t), np.float32)
        i = self.col.get(nod)
        return None if i is None else self.D[:, i]

    def i(self, ref):
        k = self.col.get(f'v{ref}_i#branch'.lower())
        return None if k is None else self.D[:, k]

    def _masoara(self):
        if len(self.t) < 5:
            return
        i0 = np.searchsorted(self.t, max(self.t[-1] - .1, self.t[0]))
        t = self.t[i0:]
        i1 = np.searchsorted(self.t, max(self.t[-1] - .04, self.t[0]))
        nod = self.nl['nod']
        if len(t) < 3:
            return

        def u(r, a, b):
            x, y = self.v(nod[(r, a)]), self.v(nod[(r, b)])
            return None if x is None or y is None else (x - y)[i0:]
        for r, c in self.s.piese.items():
            tip, st = c['tip'], self.stare.setdefault(r, {})
            if tip in ('VOLTMETRU', 'AMPERMETRU'):
                y = u(r, 0, 1) if tip == 'VOLTMETRU' else self.i(r)
                if y is None:
                    st['text'] = '----'
                    continue
                y = y if tip == 'VOLTMETRU' else y[i0:]
                ca = c['p']['mod'] == 'CA'
                x = eficace(t, y - medie(t, y)) if ca else medie(t, y)
                x = 0.0 if abs(x) < (1e-6 if tip == 'VOLTMETRU' else 1e-9) else x
                st['text'] = frumos(x, 'V' if tip == 'VOLTMETRU' else 'A') + ('~' if ca else '')
            elif tip == 'WATTMETRU':
                y, z = u(r, 2, 3), self.i(r)
                if y is not None and z is not None:
                    st['text'] = frumos(medie(t, y * z[i0:]), 'W')
            elif tip in ('LED', 'BEC', 'SIGURANTA'):
                y = self.i(r)
                if y is None:
                    continue
                if tip == 'LED':
                    m = max(medie(self.t[i1:], y[i1:]), 0)
                    st['lum'] = min(m / .012, 1) ** .6
                    st['al'] = f'prea mult: {frumos(m, "A", 3)}' if m > numar(c['p']['imax']) else ''
                elif tip == 'BEC':
                    a = medie(self.t[i1:], y[i1:].astype(float) ** 2) * numar(c['p']['val']) ** 2 / numar(c['p']['putere']) / numar(c['p']['putere'])
                    st['lum'] = min(a, 1) ** 1.5
                    st['al'] = 'supratensiune' if a > 1.3 else ''
                else:
                    m = eficace(t, y[i0:])
                    if m > 1.5 * numar(c['p']['val']) and self.t[-1] > .05 and r not in self.arse:
                        self.arse.add(r)
                        self._trimite(('ext', {f'v{r}_ctl'.lower(): 0.0}))
                        st.update(ars=True, al=f'ARSA la {frumos(m, "A", 3)}')
            elif tip in placi.PLACI:
                mare, fam = (0, ''), placi.PLACI[tip][1]
                for k, (_, nume, _) in enumerate(placi.pini(tip)):
                    q = placi.gpio(tip, nume)
                    a, b, o = (self.v(f'{r}_{q}{z}'.lower()) for z in ('dc', '?', 'cc')) if q is not None else (None,) * 3
                    b = self.v(nod[(r, k)])
                    if a is not None and b is not None and o is not None:
                        i = np.abs((a - b)[i0:] * (o[i0:] > .5)) / (25 if fam == 'avr' else 30)
                        mare = max(mare, (float(np.percentile(i, 90)), nume))
                lim = .012 if fam == 'esp8266' else .04
                st['al'] = f'{mare[1]}: {frumos(mare[0], "A", 3)} > {lim * 1000:.0f} mA' if mare[0] > lim else ''
            elif tip == 'RELEU':
                y = self.v(f'm_{r}'.lower())
                if y is not None:
                    st['on'] = bool(y[-1] > .7) or (st.get('on', False) and bool(y[-1] > .2))
            elif tip == 'R':
                y = u(r, 0, 1)
                if y is not None:
                    P = eficace(t, y) ** 2 / numar(c['p']['val'])
                    st['al'] = f'{frumos(P, "W", 3)} > {c["p"]["putere"]} W' if P > 1.05 * numar(c['p']['putere']) and self.t[-1] > .05 else ''
        self.pl.viewport().update()

    def arata_osc(self, r):
        o = self.osc.get(r)
        if o is None:
            def sursa(k, r=r):
                if (r, k) not in self.legati or not self.nl or not getattr(self, 'col', None):
                    return None
                y = self.v(self.nl['nod'].get((r, k), '?'))
                return None if y is None else (self.t, y)
            o = self.osc[r] = Osciloscop(f'Osciloscop {r}', sursa, self)
        o._prima = True
        o.show()
        o.raise_()

    def arata_nod(self, q):
        """tensiunea nodului de sub cursor"""
        if not self.ruleaza or not len(self.t):
            return
        z = self.pl.capat(q)
        if not z:
            return
        n = next((self.nl['nod'][(r, k)] for r, c in self.s.piese.items() for k, (_, xy) in enumerate(self.s.pini(c)) if xy == z), None)
        if n is None:
            for l, nume in zip(self.s.fire, self.nodfir):
                if any(min(a[0], b[0]) <= z[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= z[1] <= max(a[1], b[1]) for a, b in zip(l, l[1:])):
                    n = next((s for s, v in self.nl['nume'].items() if v == nume or (nume == '0' and s == '0')), None)
        y = n is not None and self.v(n)
        if y is not None and y is not False and len(y):
            i0 = np.searchsorted(self.t, self.t[-1] - .1)
            if len(self.t) - i0 > 2:
                t, w = self.t[i0:], y[i0:]
                self.info.setStyleSheet('')
                self.info.setText(f'Nod {self.nl["nume"].get(n, n)}:  acum {frumos(float(w[-1]), "V")}   medie {frumos(medie(t, w), "V")}   eficace {frumos(eficace(t, w), "V")}')

    # ---- analize
    def _analiza(self, comanda, pregateste=None):
        self.opreste()
        try:
            nl = self.s.netlist()
        except Eroare as e:
            eroare(self, e, 'Analiza nu poate porni')
            return None, None
        self._avert(nl)
        self.setCursor(Qt.WaitCursor)
        try:
            d, er = self.motor.ruleaza(nl['linii'], comanda, 60)
        except RuntimeError as e:
            d, er = {}, [str(e)]
        finally:
            self.unsetCursor()
        if not d:
            eroare(self, 'Analiza nu a reusit:\n' + '\n'.join(er[:6] or ['fara explicatii de la ngspice']))
            return None, None
        return nl, d

    def _semnale(self, nl, d, n):
        """[(nume afisat, valori, ales implicit)]"""
        osc = {nl['nod'].get((r, k)) for r, c in self.s.piese.items() if c['tip'] == 'OSCILOSCOP' for k in range(4) if (r, k) in self.legati}
        out = []
        for s, nume in nl['nume'].items():
            if s in d and len(d[s]) == n:
                out.append((f'V({nume})', d[s], s in osc))
        for r in nl['curenti']:
            y = d.get(f'v{r}_i#branch'.lower())
            if y is not None and len(y) == n:
                out.append((f'I({r})', y, False))
        if out and not any(a[2] for a in out):
            out = [(a, b, k < 3) for k, (a, b, _) in enumerate(out)]
        return out

    def _cere(self, titlu, campuri):
        q = QDialog(self)
        q.setWindowTitle(titlu)
        f = QFormLayout(q)
        w = []
        for n, v in campuri:
            if isinstance(v, list):
                e = QComboBox()
                e.addItems(v)
            else:
                e = QLineEdit(v)
            w.append(e)
            f.addRow(n, e)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(q.accept)
        b.rejected.connect(q.reject)
        f.addRow(b)
        if not q.exec():
            return None
        try:
            return [e.currentText() if isinstance(e, QComboBox) else numar(e.text()) for e in w]
        except Eroare as e:
            eroare(self, e)

    def _grafic(self, *a):
        g = Grafic(*a, self)
        self.ferestre.append(g)
        g.show()
        return g

    def an_op(self):
        nl, d = self._analiza('op')
        if not d:
            return
        q = QDialog(self)
        q.setWindowTitle('Punct static de functionare')
        t = QTableWidget(0, 2)
        t.setHorizontalHeaderLabels(['Marime', 'Valoare'])
        for n, v, _ in self._semnale(nl, d, 1):
            k = t.rowCount()
            t.insertRow(k)
            t.setItem(k, 0, QTableWidgetItem(n))
            t.setItem(k, 1, QTableWidgetItem(frumos(float(v[0]), 'A' if n[0] == 'I' else 'V')))
        t.horizontalHeader().setStretchLastSection(True)
        QVBoxLayout(q).addWidget(t)
        q.resize(360, 440)
        self.ferestre.append(q)
        q.show()

    def an_tran(self):
        f = max([numar(c['p']['frecventa']) for c in self.s.piese.values() if c['tip'] in ('GEN', 'VAC')] or [0])
        r = self._cere('Analiza in timp', [('Durata [s]', frumos(5 / f if f else 1, 's').replace(' ', '')), ('Pas maxim [s]', frumos(self.s.pas_auto(), 's').replace(' ', ''))])
        if not r:
            return
        T, p = r
        if not (0 < p < T) or T / p > 3e6:
            return eroare(self, 'Pasul trebuie sa fie mai mic decat durata, cu cel mult 3 milioane de pasi.')
        nl, d = self._analiza(f'tran {p:g} {T:g} 0 {p:g} uic')
        if d:
            self._grafic('Analiza in timp', d['time'], self._semnale(nl, d, len(d['time'])), 'tran')

    def an_ac(self):
        if not any(c['tip'] in ('GEN', 'VAC') for c in self.s.piese.values()):
            return eroare(self, 'Pentru raspunsul in frecventa e nevoie de un generator de functii (semnal de intrare, luat ca 1 V).')
        r = self._cere('Raspuns in frecventa', [('De la [Hz]', '10'), ('Pana la [Hz]', '1M')])
        if not r:
            return
        if not 0 < r[0] < r[1]:
            return eroare(self, 'Frecventele trebuie sa fie pozitive si in ordine crescatoare.')
        nl, d = self._analiza(f'ac dec 50 {r[0]:g} {r[1]:g}')
        if d:
            self._grafic('Raspuns in frecventa', d['frequency'].real, self._semnale(nl, d, len(d['frequency'])), 'bode')

    def an_dc(self):
        L = [r for r, c in self.s.piese.items() if c['tip'] in ('VDC', 'ALIM', 'GEN')]
        if not L:
            return eroare(self, 'Schema nu are nicio sursa de tensiune de variat.')
        r = self._cere('Baleiaj in curent continuu', [('Sursa', L), ('De la [V]', '0'), ('Pana la [V]', '12')])
        if not r:
            return
        n = ('V' + re.sub('[^A-Za-z0-9]', '_', r[0])).lower()          # in ngspice numele din circuit sunt cu litere mici
        if r[1] == r[2]:
            return eroare(self, 'Cele doua tensiuni trebuie sa difere.')
        nl, d = self._analiza(f'dc {n} {r[1]:g} {r[2]:g} {(r[2] - r[1]) / 200:g}')
        if d:
            x = next((d[k] for k in ('v-sweep', 'v(v-sweep)') if k in d), None)
            if x is None:
                return eroare(self, 'Analiza nu a intors axa tensiunii.')
            self._grafic(f'Baleiaj {r[0]}', x, self._semnale(nl, d, len(x)), 'dc')
