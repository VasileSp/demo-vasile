"""Editorul de cablaj: piese + legaturi -> autoplasare, autorutare, verificare, export."""
import math
import os

import shapely
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QKeySequence, QPainterPath, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGraphicsItem, QGraphicsScene,
                               QGroupBox, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMenu, QPlainTextEdit, QProgressBar,
                               QPushButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QToolBar, QToolButton, QTreeWidget, QTreeWidgetItem,
                               QVBoxLayout, QWidget)

from cablaj import capsule, exemple, export
from cablaj.cupru import cupru, latimi, verifica
from cablaj.model import Eroare, Proiect, fire, latime_pentru
from cablaj.plasare import aseaza, pas_asezare, potriveste_placa
from cablaj.rutare import fa_tot, ruteaza

from .comun import Istoric, Lucru, Vedere, eroare
from .laser_ui import ExportLaser

CUL = dict(F=QColor(46, 190, 90), B=QColor(222, 62, 52))


def _aseaza(pr, samanta, progres, anulat):
    return aseaza(pr, None, progres, anulat, samanta=samanta)


def _cale(g):
    p = QPainterPath()
    p.setFillRule(Qt.OddEvenFill)
    for a in shapely.get_parts(g).tolist():
        if a.geom_type == 'Polygon' and not a.is_empty:
            for r in [a.exterior, *a.interiors]:
                q = list(r.coords)
                p.moveTo(*q[0])
                for x in q[1:]:
                    p.lineTo(*x)
                p.closeSubpath()
    return p


class PiesaC(QGraphicsItem):
    def __init__(self, ed, c):
        super().__init__()
        self.ed, self.c = ed, c
        self.setPos(c['x'], c['y'])
        self.setFlag(QGraphicsItem.ItemIsSelectable)
        self.setZValue(5)
        q = ed.pr.contur(c)
        self.r = QRectF(q[0] - c['x'], q[1] - c['y'], q[2] - q[0], q[3] - q[1])
        zero = {**c, 'x': 0.0, 'y': 0.0}
        self.pad = []
        real, ed.pr.piese[c['ref']] = c, zero
        try:
            self.pad = ed.pr.paduri({c['ref']})
        finally:
            ed.pr.piese[c['ref']] = real
        for p in self.pad:
            p['cale'] = _cale(p['poly'])
        self.des = export.desen_piesa(ed.pr, zero)

    def boundingRect(self):
        return self.r.adjusted(-1, -1, 1, 1)

    def shape(self):
        p = QPainterPath()
        p.addRect(self.r)
        return p

    def paint(self, p, o, w=None):
        ales = self.isSelected()
        if ales:
            p.fillRect(self.r, QColor(255, 255, 255, 38))
        p.setPen(QPen(QColor('#ffffff' if ales else '#9aa4b2'), .16))
        for e in self.des:
            if e[0] == 'L':
                p.drawLine(QPointF(e[1], e[2]), QPointF(e[3], e[4]))
            else:
                p.drawEllipse(QPointF(e[1], e[2]), e[3], e[3])
        for q in self.pad:
            net = q['net']
            c = QColor('#d8b13a') if q['d'] else CUL['B' if q['straturi'] == 'B' else 'F'].lighter(135)
            if net and net == self.ed.evid:
                c = QColor('#ffffff')
            p.setPen(Qt.NoPen)
            p.setBrush(c if q['n'] else QColor('#30363f'))
            p.drawPath(q['cale'])
            if q['d']:
                p.setBrush(QColor('#101418'))
                p.drawEllipse(QPointF(q['x'], q['y']), q['d'] / 2, q['d'] / 2)
            if q['n'] and min(q['w'], q['h']) * p.worldTransform().m11() > 14:
                self._text(p, q['x'], q['y'], q['n'], min(q['w'], q['h']) * .5, '#101418' if not q['d'] else '#ffffff')
        r = self.r
        if any(q['e'] for q in self.pad) and p.worldTransform().m11() > 6:       # numele pinilor, spre mijlocul placii
            lung = r.height() >= r.width()
            for q in self.pad:
                s = 1 if (q['x'] < r.center().x() if lung else q['y'] < r.center().y()) else -1
                p.save()
                p.translate(q['x'], q['y'])
                if not lung:
                    p.rotate(90)
                self._text(p, s * (.8 + .5 * max(q['w'], q['h']) + .27 * len(q['e'].split('/')[0])), 0, q['e'].split('/')[0], .85, '#ffe9a8', True)
                p.restore()
        self._text(p, r.center().x(), r.center().y(), self.c['ref'] + (' *' if self.c['fix'] else ''), min(1.7, max(.9, min(r.width(), r.height()) * .4)), '#ffffff', True)

    def _text(self, p, x, y, t, h, cul, umbra=False):
        f = QFont('Segoe UI')
        f.setPixelSize(40)
        f.setBold(True)
        p.save()
        p.translate(x, y)
        p.scale(h / 30, h / 30)
        p.setFont(f)
        r = QRectF(-400, -40, 800, 80)
        if umbra:
            p.setPen(QColor(0, 0, 0, 200))
            p.drawText(r.translated(2.5, 2.5), Qt.AlignCenter, t)
        p.setPen(QColor(cul))
        p.drawText(r, Qt.AlignCenter, t)
        p.restore()


class PlansaC(Vedere):
    def __init__(self, ed):
        self.sc = QGraphicsScene(-1500, -1500, 3000, 3000)
        super().__init__(self.sc)
        self.ed = ed
        self.trage = self.leg = None
        self.linie = None

    def drawBackground(self, p, r):
        p.fillRect(r, QColor('#101418'))
        b = self.ed.pr.placa
        q = QRectF(b['x0'], b['y0'], b['w'], b['h'])
        p.fillRect(q, QColor('#1a222b'))
        k = self.transform().m11()
        if k > 3:
            s = 2.54
            p.setPen(QPen(QColor('#36414d'), 1.2 / k))
            v = r.intersected(q)
            if v.isValid():
                p.drawPoints([QPointF(i * s, j * s) for i in range(math.ceil(v.left() / s), int(v.right() / s) + 1) for j in range(math.ceil(v.top() / s), int(v.bottom() / s) + 1)])
        p.setPen(QPen(QColor('#e8d44d'), .25))
        p.drawRect(q)

    def pad(self, q):
        best = None
        for p in self.ed.P:
            if p['n']:
                d = p['poly'].distance(shapely.Point(q.x(), q.y()))
                if d < .4 and (best is None or d < best[0]):
                    best = (d, p)
        return best and best[1]

    def mousePressEvent(self, e):
        q, ed = self.mapToScene(e.position().toPoint()), self.ed
        if e.button() == Qt.RightButton:
            self.gata_leg()
            return
        if e.button() != Qt.LeftButton or ed.lucru:
            return super().mousePressEvent(e)
        p = self.pad(q)
        if ed.a_leaga.isChecked():
            if p is None:
                return self.gata_leg()
            if self.leg is None:
                self.leg = p
                ed.evidentiaza(p['net'])
                return
            a, self.leg = self.leg, None
            self.gata_leg()
            if (a['ref'], a['n']) != (p['ref'], p['n']):
                n = ed.pr.leaga((a['ref'], a['n']), (p['ref'], p['n']))
                ed.schimbat()
                ed.evidentiaza(n)
            return
        it = self.itemAt(e.position().toPoint())
        while it is not None and not isinstance(it, PiesaC):
            it = it.parentItem()
        ed.evidentiaza(p['net'] if p else None)
        if it is None:
            it = next((i for i in self.items(e.position().toPoint()) if isinstance(i, PiesaC)), None)
        if it is not None:
            if not it.isSelected() and not e.modifiers() & Qt.ControlModifier:
                self.sc.clearSelection()
            it.setSelected(True)
            self.trage = (q, [i for i in self.sc.selectedItems() if isinstance(i, PiesaC)], (0, 0))
            return
        self.setDragMode(self.DragMode.RubberBandDrag)
        super().mousePressEvent(e)

    def gata_leg(self):
        self.leg = None
        if self.linie:
            self.sc.removeItem(self.linie)
            self.linie = None

    def mouseMoveEvent(self, e):
        q = self.mapToScene(e.position().toPoint())
        if self.leg is not None:
            if self.linie is None:
                self.linie = self.sc.addLine(0, 0, 0, 0, QPen(QColor('#ffffff'), .25))
                self.linie.setZValue(20)
            self.linie.setLine(self.leg['x'], self.leg['y'], q.x(), q.y())
        elif self.trage:
            a, it, _ = self.trage
            s = pas_asezare(self.ed.pr)
            d = round((q.x() - a.x()) / s) * s, round((q.y() - a.y()) / s) * s
            self.trage = (a, it, d)
            for i in it:
                i.setPos(i.c['x'] + d[0], i.c['y'] + d[1])
        else:
            p = self.pad(q)
            self.ed.info.setText(f'{p["ref"]}.{p["n"]}   legatura: {p["net"] or "niciuna"}' if p else f'x {q.x() - self.ed.pr.placa["x0"]:.1f}   y {q.y() - self.ed.pr.placa["y0"]:.1f} mm')
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if self.trage:
            _, it, d = self.trage
            self.trage = None
            if d != (0, 0):
                for i in it:
                    i.c['x'], i.c['y'] = round(i.c['x'] + d[0], 4), round(i.c['y'] + d[1], 4)
                self.ed.pr.fara_rute()
                self.ed.schimbat()
            return
        super().mouseReleaseEvent(e)
        self.setDragMode(self.DragMode.NoDrag)

    def mouseDoubleClickEvent(self, e):
        it = next((i for i in self.items(e.position().toPoint()) if isinstance(i, PiesaC)), None)
        if it and not self.ed.lucru:
            self.trage = None
            self.ed.proprietati(it.c)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.gata_leg()
            self.ed.a_leaga.setChecked(False)
        elif e.key() == Qt.Key_R:
            self.ed.roteste()
        elif e.key() == Qt.Key_Delete:
            self.ed.sterge()
        else:
            super().keyPressEvent(e)


class CapsulaProprie(QDialog):
    def __init__(self, par):
        super().__init__(par)
        self.setWindowTitle('Capsula proprie')
        f = QFormLayout(self)
        self.nume = QLineEdit('CAPSULA-1')
        self.r = QComboBox()
        self.r.addItems(['Un rand de pini', 'Doua randuri de pini'])
        self.n = QSpinBox(minimum=1, maximum=80, value=4)

        def d(v, mi=0.0, ma=200.0):
            return QDoubleSpinBox(minimum=mi, maximum=ma, value=v, singleStep=.1, decimals=2, suffix=' mm')
        self.pas, self.dist, self.pad, self.g, self.bx, self.by = d(5.08, .5), d(15.24, 1), d(2.4, .4, 20), d(1.2, .3, 15), d(20), d(10)
        self.pre = QLineEdit('X')
        for a, b in (('Nume', self.nume), ('Asezare', self.r), ('Numar de pini', self.n), ('Pasul dintre pini', self.pas), ('Distanta dintre randuri', self.dist),
                     ('Diametrul padului', self.pad), ('Gaura', self.g), ('Corp, latime X', self.bx), ('Corp, latime Y', self.by), ('Prefix nume piese', self.pre)):
            f.addRow(a, b)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(self.ok)
        b.rejected.connect(self.reject)
        f.addRow(b)

    def ok(self):
        n, r = self.n.value(), self.r.currentIndex() + 1
        if not self.nume.text().strip() or not self.pre.text().strip().isalpha():
            return eroare(self, 'Completeaza numele capsulei si un prefix format din litere.')
        if r == 2 and n % 2:
            return eroare(self, 'La doua randuri numarul de pini trebuie sa fie par.')
        if self.g.value() >= self.pad.value() - .3:
            return eroare(self, 'Padul trebuie sa fie cu cel putin 0,3 mm mai mare decat gaura.')
        if n > r and self.pad.value() >= self.pas.value() or r == 2 and self.pad.value() >= self.dist.value():
            return eroare(self, 'Padurile s-ar atinge intre ele: mareste pasul sau micsoreaza padul.')
        self.cap = capsule.generic(self.nume.text().strip(), n, self.pas.value(), r, self.dist.value(), self.pad.value(), self.g.value(), self.bx.value(), self.by.value(), self.pre.text().strip())
        self.accept()


class EditorCablaj(QMainWindow):
    modificat = Signal()

    def __init__(self):
        super().__init__()
        self.pr = Proiect()
        self.P, self.evid, self.lucru = [], None, None
        self.item = {}
        self.pl = PlansaC(self)
        self.ist = Istoric(lambda: self.pr.json(), self._din_istoric)
        self._bara()
        sp = QSplitter()
        sp.addWidget(self._stanga())
        sp.addWidget(self.pl)
        sp.addWidget(self._dreapta())
        sp.setSizes([250, 900, 330])
        sp.setStretchFactor(1, 1)
        self.setCentralWidget(sp)
        self.info = QLabel()
        self.prog = QProgressBar(maximum=1000)
        self.prog.setFixedWidth(230)
        self.prog.hide()
        self.b_opr = QPushButton('Renunta')
        self.b_opr.hide()
        self.b_opr.clicked.connect(self._renunta)
        self.statusBar().addWidget(self.info, 1)
        self.statusBar().addPermanentWidget(self.prog)
        self.statusBar().addPermanentWidget(self.b_opr)
        self.redesen()

    # ---- interfata
    def _bara(self):
        b = QToolBar(movable=False)
        self.addToolBar(b)
        self.blocabile = []

        def act(t, f, sc=None, tip='', nume=None, ck=False):
            a = QAction(t, self, checkable=ck)
            (a.toggled if ck else a.triggered).connect(lambda *x: f(*x) if ck else f())
            if sc:
                a.setShortcut(QKeySequence(sc))
                a.setShortcutContext(Qt.WidgetWithChildrenShortcut)
            a.setToolTip(tip + (f' ({sc})' if sc else ''))
            b.addAction(a)
            self.addAction(a)
            if nume:
                b.widgetForAction(a).setObjectName(nume)
            self.blocabile.append(a)
            return a
        self.a_leaga = act('Leaga paduri', lambda on: None if on else self.pl.gata_leg(), 'L', 'Clic pe un pad, apoi pe altul', ck=True)
        b.addSeparator()
        act('Fa tot automat', self.fa_tot, 'F9', 'Asaza piesele si ruteaza; reia pana ies toate legaturile', 'tot')
        act('Autoplasare', self.autoplasare, tip='Asaza automat piesele care nu sunt fixate')
        act('Autorutare', self.autorutare, tip='Trage traseele cat mai groase')
        act('Sterge traseele', self.sterge_trasee)
        act('Verifica', self.verificare, 'F8', 'Izolatie, scurtcircuite, legaturi lipsa, latime, curent')
        b.addSeparator()
        act('Roteste', self.roteste, tip='R')
        act('Fixeaza', self.fixeaza, tip='Piesa fixata nu este mutata de autoplasare')
        act('Sterge', self.sterge, tip='Del')
        act('Anuleaza', lambda: self.ist.muta(-1), 'Ctrl+Z')
        act('Refa', lambda: self.ist.muta(1), 'Ctrl+Y')
        act('Incadreaza', self.incadreaza, 'Home')
        b.addSeparator()
        t = QToolButton(text='Export', popupMode=QToolButton.InstantPopup)
        m = QMenu(t)
        for n, f in (('PDF 1:1 (cablaj, montaj, lista de piese)', self.ex_pdf), ('Gerber + gauri (.zip) pentru fabrica', self.ex_gerber),
                     ('Laser MOPA / fibra: vopsea + corodare sau ablatie (DXF)...', self.ex_laser), ('DXF cu conturul cuprului (frezare, CAD)', self.ex_dxf), ('Lista de piese (.csv)', self.ex_csv)):
            m.addAction(n, f)
        t.setMenu(m)
        b.addWidget(t)
        self.vede = {}
        for k, n in (('F', 'Sus'), ('B', 'Jos'), ('fire', 'Legaturi')):
            c = QCheckBox(n)
            c.setChecked(True)
            c.toggled.connect(lambda *_: self.redesen())
            self.vede[k] = c
            b.addWidget(c)

    def _stanga(self):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(4, 4, 4, 4)
        self.cauta = QLineEdit()
        self.cauta.setPlaceholderText('Cauta capsula: DIP-8, TO-220...')
        self.cauta.setClearButtonEnabled(True)
        self.arb = QTreeWidget()
        self.arb.setHeaderHidden(True)
        self.arb.itemDoubleClicked.connect(self._adauga)
        l.addWidget(self.cauta)
        l.addWidget(self.arb, 1)
        x = QLabel('Dublu clic adauga piesa pe placa.')
        l.addWidget(x)
        for t, f in (('Capsula proprie...', self.capsula_proprie), ('Importa .kicad_mod...', self.importa)):
            q = QPushButton(t)
            q.clicked.connect(lambda *_, f=f: f())
            l.addWidget(q)
        self.t = QTimer(singleShot=True, interval=220)
        self.t.timeout.connect(self._umple)
        self.cauta.textChanged.connect(lambda: self.t.start())
        self._umple()
        return w

    def _umple(self):
        self.arb.clear()
        q = self.cauta.text().strip().lower().split()
        g = {}
        for n, f in {**capsule.CATALOG, **{k: v for k, v in self.pr.capsule.items() if k not in capsule.CATALOG}}.items():
            if all(a in (n + ' ' + f['descr'] + ' ' + f['grup']).lower() for a in q):
                if f['grup'] not in g:
                    g[f['grup']] = QTreeWidgetItem(self.arb, [f['grup']])
                    g[f['grup']].setExpanded(bool(q))
                i = QTreeWidgetItem(g[f['grup']], [n])
                i.setToolTip(0, f['descr'])
                i.setData(0, Qt.UserRole, n)
        if q:
            try:
                from schema.biblioteci import db
                r = db().execute('select lib,nume from caps where ' + ' and '.join(["(lib||' '||nume) like ?"] * len(q)) + ' order by length(nume) limit 200', [f'%{a}%' for a in q]).fetchall()
            except FileNotFoundError:
                r = []
            if r:
                a = QTreeWidgetItem(self.arb, [f'Biblioteca KiCad ({len(r)}{"+" if len(r) == 200 else ""})'])
                a.setExpanded(True)
                for lib, n in r:
                    i = QTreeWidgetItem(a, [n])
                    i.setToolTip(0, f'{lib}:{n}')
                    i.setData(0, Qt.UserRole, f'{lib}:{n}')

    def _dreapta(self):
        t = self.tab = QTabWidget()
        w = QWidget()
        l = QVBoxLayout(w)
        l.addWidget(QLabel('O legatura pe rand:  NUME: piesa.pad piesa.pad ...\nLa placi merge si numele pinului: A1.D9, A1.GND'))
        self.txt = QPlainTextEdit()
        self.txt.setFont(QFont('Consolas', 9))
        self.txt.setPlaceholderText('GND: U1.1 C1.2 J1.2\nVCC: U1.8 C1.1 J1.1')
        l.addWidget(self.txt, 1)
        b = QPushButton('Aplica legaturile')
        b.clicked.connect(self.aplica_text)
        l.addWidget(b)
        self.tn = QTableWidget(0, 4)
        self.tn.setHorizontalHeaderLabels(['Legatura', 'Cere [A]', 'Min / mediu [mm]', 'Duce [A]'])
        self.tn.verticalHeader().hide()
        self.tn.horizontalHeader().setStretchLastSection(True)
        self.tn.itemChanged.connect(self._curent)
        self.tn.itemSelectionChanged.connect(lambda: self.tn.currentRow() >= 0 and self.tn.item(self.tn.currentRow(), 0) and self.evidentiaza(self.tn.item(self.tn.currentRow(), 0).text()))
        l.addWidget(self.tn, 1)
        t.addTab(w, 'Legaturi')
        w = QWidget()
        f = QFormLayout(w)

        def d(k, mi, ma, pas=.1):
            s = QDoubleSpinBox(minimum=mi, maximum=ma, singleStep=pas, decimals=2, suffix=' mm')
            s.setKeyboardTracking(False)
            s.valueChanged.connect(lambda v, k=k: self._regula(k, v))
            self.reg[k] = s
            return s
        self.reg = {}
        self.str = QComboBox()
        self.str.addItems(['1 strat (cupru jos)', '2 straturi'])
        self.str.currentIndexChanged.connect(lambda i: self._regula('straturi', i + 1))
        f.addRow('Straturi', self.str)
        for k, n, mi, ma in (('traseu_max', 'Traseu maxim', .2, 15), ('traseu_min', 'Traseu minim', .1, 5), ('izolatie', 'Izolatie', .1, 5), ('margine', 'Distanta la margine', 0, 10),
                             ('spatiu', 'Spatiu intre piese', 0, 20), ('via_d', 'Trecere: diametru', .5, 5), ('via_gaura', 'Trecere: gaura', .2, 3)):
            f.addRow(n, d(k, mi, ma))
        self.plan = QComboBox()
        self.plan.currentTextChanged.connect(lambda v: self._regula('plan', '' if v == 'fara' else v))
        f.addRow('Umple cu cupru', self.plan)
        g = QGroupBox('Placa')
        h = QFormLayout(g)
        self.auto = QCheckBox('Marime automata')
        self.auto.toggled.connect(self._placa)
        self.pw, self.ph = [QDoubleSpinBox(minimum=5, maximum=400, decimals=1, suffix=' mm') for _ in range(2)]
        for s in (self.pw, self.ph):
            s.setKeyboardTracking(False)
            s.valueChanged.connect(self._placa)
        h.addRow(self.auto)
        h.addRow('Latime', self.pw)
        h.addRow('Inaltime', self.ph)
        f.addRow(g)
        t.addTab(w, 'Reguli')
        self.lv = QListWidget()
        self.lv.setWordWrap(True)
        self.lv.itemClicked.connect(self._spre)
        t.addTab(self.lv, 'Verificare')
        return t

    # ---- stare
    def incarca(self, pr):
        self._renunta()
        self.pr = pr
        self.ist.goleste()
        self.evid = None
        self.lv.clear()
        self._umple()
        self.redesen()
        self.incadreaza()

    def _din_istoric(self, t):
        if self.lucru:
            return
        self.pr = Proiect.din_json(t)
        self.redesen()
        self.modificat.emit()

    def schimbat(self):
        if self.pr.placa['auto'] and not self.pr.trasee:
            potriveste_placa(self.pr)
        self.redesen()
        if self.ist.noteaza():
            self.modificat.emit()

    def redesen(self):
        sc, pr = self.pl.sc, self.pr
        ales = {i.c['ref'] for i in sc.selectedItems() if isinstance(i, PiesaC)}
        self.pl.linie = None
        sc.clear()
        self.P = pr.paduri()
        for s in 'BF':
            if self.vede[s].isChecked() and pr.trasee:
                for n, g in (self.cu if getattr(self, '_cheie', None) == id(pr.trasee) and self._reg == str(pr.reguli) else self._cupru())[s].items():
                    c = QColor(CUL[s])
                    c.setAlpha(170)
                    if n == self.evid:
                        c = QColor(255, 255, 255, 190)
                    i = sc.addPath(_cale(g), QPen(Qt.NoPen), c)
                    i.setZValue(1 if s == 'B' else 2)
        r = pr.reguli
        for v in pr.vias:
            for d, c in ((r['via_d'], '#c9ced6'), (r['via_gaura'], '#101418')):
                sc.addEllipse(v['x'] - d / 2, v['y'] - d / 2, d, d, QPen(Qt.NoPen), QColor(c)).setZValue(3)
        self.item = {}
        for k, c in pr.piese.items():
            i = self.item[k] = PiesaC(self, c)
            sc.addItem(i)
            i.setSelected(k in ales)
        if self.vede['fire'].isChecked():
            for n, a, b in (pr.nerutate if pr.trasee else fire(pr, self.P)):
                q = sc.addLine(*a, *b, QPen(QColor('#ffffff' if n == self.evid else '#ff9d3c' if pr.trasee else '#d9d26a'), .32 if n == self.evid or pr.trasee else .14))
                q.setZValue(8)
        self._panou()

    def _cupru(self):
        self.cu = cupru(self.pr, self.P)
        self._cheie, self._reg = id(self.pr.trasee), str(self.pr.reguli)
        return self.cu

    def _panou(self):
        pr = self.pr
        self._tacut = True
        t = pr.text_legaturi()
        if self.txt.toPlainText() != t:
            self.txt.setPlainText(t)
        L = latimi(pr, self.P) if pr.trasee else {}
        self.tn.setRowCount(len(pr.nets))
        for k, n in enumerate(pr.nets):
            q = L.get(n)
            for j, v in enumerate((n, f'{pr.curent[n]:g}' if pr.curent.get(n) else '', f'{q[0]:.2f} / {q[1]:.2f}' if q else '', f'{q[3]:.1f}' if q else '')):
                i = QTableWidgetItem(v)
                if j != 1:
                    i.setFlags(i.flags() & ~Qt.ItemIsEditable)
                if j == 3 and q and pr.curent.get(n, 0) > q[3]:
                    i.setForeground(QColor('#c00'))
                self.tn.setItem(k, j, i)
        self.tn.resizeColumnsToContents()
        for k, s in self.reg.items():
            s.setValue(pr.reguli[k])
        self.str.setCurrentIndex(pr.reguli['straturi'] - 1)
        self.plan.clear()
        self.plan.addItems(['fara'] + list(pr.nets))
        self.plan.setCurrentText(pr.reguli['plan'] or 'fara')
        self.auto.setChecked(pr.placa['auto'])
        self.pw.setValue(pr.placa['w'])
        self.ph.setValue(pr.placa['h'])
        self.pw.setEnabled(not pr.placa['auto'])
        self.ph.setEnabled(not pr.placa['auto'])
        self._tacut = False

    def _regula(self, k, v):
        if self._tacut or self.lucru or self.pr.reguli[k] == v:
            return
        self.pr.reguli[k] = round(v, 3) if isinstance(v, float) else v
        if k not in ('plan', 'spatiu'):
            self.pr.fara_rute()                          # traseele vechi nu mai respecta regula noua
        self.schimbat()

    def _placa(self, *_):
        if self._tacut or self.lucru:
            return
        b = self.pr.placa
        b['auto'] = self.auto.isChecked()
        if not b['auto']:
            b['w'], b['h'] = self.pw.value(), self.ph.value()
        self.pr.fara_rute()
        self.schimbat()

    def _curent(self, i):
        if self._tacut or i.column() != 1:
            return
        n = self.tn.item(i.row(), 0).text()
        try:
            v = float(i.text().replace(',', '.') or 0)
            if v < 0:
                raise ValueError
        except ValueError:
            eroare(self, 'Curentul se scrie ca numar, in amperi.')
            return self._panou()
        self.pr.curent[n] = v
        if not v:
            self.pr.curent.pop(n)
        else:
            w = latime_pentru(v, self.pr.reguli['cupru_um'], self.pr.reguli['delta_t'])
            self.info.setText(f'{n}: pentru {v:g} A trebuie un traseu de cel putin {w:.2f} mm (IPC-2221, cupru {self.pr.reguli["cupru_um"]:g} um, +{self.pr.reguli["delta_t"]:g} C)')
        self.ist.noteaza() and self.modificat.emit()

    def evidentiaza(self, n):
        if n != self.evid:
            self.evid = n
            QTimer.singleShot(0, self.redesen)

    def incadreaza(self):
        b = self.pr.placa
        r = QRectF(b['x0'], b['y0'], b['w'], b['h'])
        for i in self.item.values():
            r = r.united(i.sceneBoundingRect())
        self.pl.incadreaza(r, 3)

    # ---- editare
    def _adauga(self, i, _=0):
        n = i.data(0, Qt.UserRole)
        if n and not self.lucru:
            f = self.pr.capsule.get(n) or capsule.CATALOG.get(n)
            if f is None:
                from schema.model import capsula_kicad
                try:
                    f = capsula_kicad(n)
                except ValueError as e:
                    return eroare(self, e)
            self.adauga(f)

    def adauga(self, f):
        s = pas_asezare(self.pr)
        q = [self.pr.contur(c) for c in self.pr.piese.values()]
        k = f['contur']
        x, y = (max(a[2] for a in q) + 2 - k[0], min(a[1] for a in q) - k[1]) if q else (0, 0)
        if q and max(a[2] for a in q) - min(a[0] for a in q) > 110:
            x, y = min(a[0] for a in q) - k[0], max(a[3] for a in q) + 2 - k[1]
        self.pr.adauga(f, x=round(x / s) * s, y=round(y / s) * s)
        self.pr.fara_rute()
        self.schimbat()
        self.incadreaza()

    def capsula_proprie(self):
        d = CapsulaProprie(self)
        if d.exec():
            if d.cap['nume'] in capsule.CATALOG or d.cap['nume'] in self.pr.capsule:
                return eroare(self, 'Exista deja o capsula cu acest nume.')
            self.adauga(d.cap)
            self._umple()

    def importa(self):
        n, _ = QFileDialog.getOpenFileName(self, 'Importa capsula KiCad', '', 'Capsula KiCad (*.kicad_mod)')
        if n:
            try:
                with open(n, encoding='utf-8') as g:
                    f = capsule.din_kicad(g.read())
            except (ValueError, TypeError, IndexError, OSError) as e:
                return eroare(self, f'Capsula nu poate fi citita: {e}')
            self.adauga(f)
            self._umple()

    def alese(self):
        return [i.c for i in self.pl.sc.selectedItems() if isinstance(i, PiesaC)]

    def roteste(self):
        if self.lucru or not self.alese():
            return
        for c in self.alese():
            a = self.pr.contur(c)
            c['rot'] = (c['rot'] + 90) % 360
            b = self.pr.contur(c)
            s = pas_asezare(self.pr)
            c['x'] += round((a[0] + a[2] - b[0] - b[2]) / 2 / s) * s
            c['y'] += round((a[1] + a[3] - b[1] - b[3]) / 2 / s) * s
        self.pr.fara_rute()
        self.schimbat()

    def fixeaza(self):
        for c in self.alese():
            c['fix'] = not c['fix']
        self.schimbat()

    def sterge(self):
        if not self.lucru and self.alese():
            for c in self.alese():
                self.pr.sterge(c['ref'])
            self.pl.sc.clearSelection()
            self.schimbat()

    def sterge_trasee(self):
        self.pr.fara_rute()
        self.schimbat()

    def aplica_text(self):
        if self.lucru:
            return
        try:
            self.pr.din_text(self.txt.toPlainText())
        except Eroare as e:
            return eroare(self, e)
        self.schimbat()

    def proprietati(self, c):
        d = QDialog(self)
        d.setWindowTitle(c['ref'])
        f = QFormLayout(d)
        r, v = QLineEdit(c['ref']), QLineEdit(c['val'])
        f.addRow('Nume', r)
        f.addRow('Valoare', v)
        f.addRow('Capsula', QLabel(f'{c["capsula"]}\n{self.pr.capsule[c["capsula"]]["descr"]}'))
        for p in self.pr.paduri({c['ref']})[:30]:
            if p['n'] and p['net']:
                b = QPushButton(f'Dezleaga padul {p["n"]} ({p["net"]})')
                b.clicked.connect(lambda *_, b=b, n=p['n']: (self.pr.dezleaga(c['ref'], n), b.setEnabled(False)))
                f.addRow(b)
        b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        b.accepted.connect(d.accept)
        b.rejected.connect(d.reject)
        f.addRow(b)
        if d.exec():
            try:
                self.pr.redenumeste(c['ref'], r.text())
            except Eroare as e:
                eroare(self, e)
            c['val'] = v.text()
        self.schimbat()

    # ---- calcule in fundal
    def _porneste(self, f, arg, dupa):
        if self.lucru:
            return
        self.lucru = l = Lucru(f, arg, self)
        for a in self.blocabile:
            a.setEnabled(False)
        self.tab.setEnabled(False)
        self.prog.setValue(0)
        self.prog.show()
        self.b_opr.show()
        l.pas.connect(lambda v, t: (self.prog.setValue(int(v * 1000)), self.info.setText(t)))

        def gata(r, e):
            self.lucru = None
            for a in self.blocabile:
                a.setEnabled(True)
            self.tab.setEnabled(True)
            self.prog.hide()
            self.b_opr.hide()
            self.info.setText('')
            if e == 'Oprit.':
                return
            if e:
                return eroare(self, e)
            self.pr = r
            self.schimbat()
            self.incadreaza()
            if dupa:
                self.verificare()
        l.gata.connect(gata)

    def _renunta(self):
        if self.lucru:
            self.lucru.opreste()

    def fa_tot(self):
        self._porneste(fa_tot, (self.pr,), True)

    def autoplasare(self):
        self._porneste(_aseaza, (self.pr, int.from_bytes(os.urandom(2))), False)

    def autorutare(self):
        self._porneste(ruteaza, (self.pr,), True)

    # ---- verificare
    def verificare(self):
        L = verifica(self.pr)
        self.lv.clear()
        ne = sum(v['tip'] == 'eroare' for v in L)
        for v in L:
            i = QListWidgetItem(('EROARE  ' if v['tip'] == 'eroare' else 'Atentie  ') + v['text'])
            i.setForeground(QColor('#b00000' if v['tip'] == 'eroare' else '#8a5a00'))
            i.setData(Qt.UserRole, (v['x'], v['y']))
            self.lv.addItem(i)
        if not L:
            self.lv.addItem('Nicio problema gasita.')
        if self.pr.trasee:
            q = latimi(self.pr, self.P)
            tot = sum(a[2] for a in q.values())
            med = sum(a[1] * a[2] for a in q.values()) / tot if tot else 0
            self.info.setText(f'{len(self.pr.nets)} legaturi, {len(self.pr.nerutate)} nerutate, {len(self.pr.vias)} treceri, latime medie {med:.2f} mm, placa {self.pr.placa["w"]:g} x {self.pr.placa["h"]:g} mm, {ne} erori')
        self.tab.setCurrentIndex(2 if L else 0)

    def _spre(self, i):
        q = i.data(Qt.UserRole)
        if q and q[0] is not None:
            self.pl.centerOn(*q)

    # ---- export
    def _bun(self):
        if not self.pr.trasee:
            return eroare(self, 'Placa nu este rutata inca.')
        e = [v for v in verifica(self.pr) if v['tip'] == 'eroare']
        if e:
            from PySide6.QtWidgets import QMessageBox
            return QMessageBox.question(self, 'Export', f'Placa are {len(e)} erori (prima: {e[0]["text"]}).\nExporti totusi?') == QMessageBox.Yes
        return True

    def _nume(self):
        return ''.join(c if c.isalnum() or c in ' -_' else '_' for c in self.pr.titlu).strip() or 'cablaj'

    def _fisier(self, ext, filtru):
        if ext in ('zip', 'pdf', 'dxf') and not self._bun():
            return
        f, _ = QFileDialog.getSaveFileName(self, 'Export', f'{self._nume()}.{ext}', filtru)
        return f

    def _ex(self, ext, filtru, fn):
        f = self._fisier(ext, filtru)
        if f:
            try:
                fn(self.pr, f)
            except (OSError, ValueError) as e:
                return eroare(self, f'Exportul nu a reusit: {e}')
            self.info.setText(f'Salvat: {f}')

    def ex_pdf(self):
        self._ex('pdf', 'PDF (*.pdf)', export.pdf)

    def ex_gerber(self):
        self._ex('zip', 'Gerber (*.zip)', export.gerber)

    def ex_dxf(self):
        self._ex('dxf', 'DXF (*.dxf)', export.dxf)

    def ex_laser(self):
        if self._bun():
            self.laser = ExportLaser(self, self.pr, self._nume())
            self.laser.exec()

    def ex_csv(self):
        self._ex('csv', 'CSV (*.csv)', export.csv_piese)
