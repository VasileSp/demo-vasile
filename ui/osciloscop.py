"""Osciloscop cu 4 canale + graficele analizelor."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from schema.model import frumos

CULORI = ['#ffd84a', '#4ad7ff', '#ff6ad0', '#7dff7a']
TIMP = [1e-6, 2e-6, 5e-6, 1e-5, 2e-5, 5e-5, 1e-4, 2e-4, 5e-4, 1e-3, 2e-3, 5e-3, 1e-2, 2e-2, 5e-2, .1, .2, .5, 1, 2]
VOLT = [1e-3, 2e-3, 5e-3, .01, .02, .05, .1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 200]


class Ecran(QWidget):
    def __init__(self, o):
        super().__init__()
        self.o = o
        self.setMinimumSize(520, 330)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.cur = None
        self.setMouseTracking(True)

    def mouseMoveEvent(self, e):
        self.cur = e.position()
        self.update()

    def leaveEvent(self, e):
        self.cur = None
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        p.fillRect(self.rect(), QColor('#0a1a12'))
        for i in range(11):
            p.setPen(QPen(QColor('#3f6b52' if i == 5 else '#1d3a2a'), 1))
            p.drawLine(QPointF(i * W / 10, 0), QPointF(i * W / 10, H))
        for i in range(9):
            p.setPen(QPen(QColor('#3f6b52' if i == 4 else '#1d3a2a'), 1))
            p.drawLine(QPointF(0, i * H / 8), QPointF(W, i * H / 8))
        o = self.o
        d = o.cadru()
        p.setFont(QFont('Consolas', 9))
        if d is None:
            p.setPen(QColor('#7fae93'))
            p.drawText(self.rect(), Qt.AlignCenter, 'Porneste simularea si leaga cel putin un canal')
            return
        t, Y, t0, T = d
        for k in range(4):
            if Y[k] is None or not o.pornit[k].isChecked():
                continue
            y = Y[k] - (Y[k].mean() if o.ca[k].isChecked() else 0)
            v = VOLT[o.volt[k].currentIndex()]
            x = (t - t0) / T * W
            q = H / 2 - y / v * H / 8 - (1.5 - k) * 0 
            if len(x) > 2 * W:                        # pe coloane: minim si maxim, sa nu se piarda varfurile
                b = np.clip((x / W * int(W)).astype(int), 0, int(W) - 1)
                s = np.r_[0, np.flatnonzero(np.diff(b)) + 1]
                lo, hi = np.minimum.reduceat(q, s), np.maximum.reduceat(q, s)
                x = np.repeat(x[s], 2)
                q = np.c_[lo, hi].ravel()
            q = np.clip(q, -20, H + 20)
            p.setPen(QPen(QColor(CULORI[k]), 1.7))
            p.drawPolyline(QPolygonF([QPointF(a, c) for a, c in zip(x.tolist(), q.tolist())]))
        if self.cur is not None:
            x = self.cur.x()
            p.setPen(QPen(QColor('#9fb8a8'), 1, Qt.DashLine))
            p.drawLine(QPointF(x, 0), QPointF(x, H))
            tc, yy = t0 + x / W * T, 16
            p.setPen(QColor('#d6eadd'))
            p.drawText(QPointF(8, yy), f't = {frumos(tc, "s", 5)}')
            for k in range(4):
                if Y[k] is not None and o.pornit[k].isChecked() and t[0] <= tc <= t[-1]:
                    yy += 15
                    p.setPen(QColor(CULORI[k]))
                    p.drawText(QPointF(8, yy), f'{"ABCD"[k]} = {frumos(float(np.interp(tc, t, Y[k])), "V")}')


class Osciloscop(QWidget):
    """sursa(k) -> (t, y) pentru canalul k, sau None"""

    def __init__(self, titlu, sursa, par=None):
        super().__init__(par, Qt.Window)
        self.setWindowTitle(titlu)
        self.sursa, self.inghet = sursa, None
        self.ecran = Ecran(self)
        l = QVBoxLayout(self)
        l.addWidget(self.ecran, 1)
        g = QGridLayout()
        l.addLayout(g)
        self.timp = QComboBox()
        self.timp.addItems([frumos(v, 's') + '/div' for v in TIMP])
        self.timp.setCurrentIndex(TIMP.index(5e-3))
        g.addWidget(QLabel('Baza de timp'), 0, 0)
        g.addWidget(self.timp, 0, 1)
        self.trig = QComboBox()
        self.trig.addItems(['Declansare A', 'Declansare B', 'Declansare C', 'Declansare D', 'Fara declansare'])
        g.addWidget(self.trig, 0, 2)
        self.auto = QPushButton('Potriveste automat')
        self.auto.clicked.connect(self.potriveste)
        g.addWidget(self.auto, 0, 3)
        self.stop = QPushButton('Ingheata')
        self.stop.setCheckable(True)
        self.stop.toggled.connect(self._ingheata)
        g.addWidget(self.stop, 0, 4)
        self.pornit, self.volt, self.ca, self.mas = [], [], [], []
        for k in range(4):
            a = QCheckBox('Canal ' + 'ABCD'[k])
            a.setChecked(True)
            a.setStyleSheet(f'QCheckBox {{ background: #22332a; color: {CULORI[k]}; padding: 3px 6px; border-radius: 3px; }}')
            v = QComboBox()
            v.addItems([frumos(q, 'V') + '/div' for q in VOLT])
            v.setCurrentIndex(VOLT.index(2))
            c = QCheckBox('fara componenta continua')
            m = QLabel()
            m.setMinimumWidth(330)
            m.setFont(QFont('Consolas', 9))
            for i, w in enumerate((a, v, c, m)):
                g.addWidget(w, k + 1, i, 1, 2 if i == 3 else 1)
            self.pornit.append(a)
            self.volt.append(v)
            self.ca.append(c)
            self.mas.append(m)
        for w in [self.timp, self.trig] + self.volt:
            w.currentIndexChanged.connect(self.ecran.update)
        for w in self.pornit + self.ca:
            w.toggled.connect(self.ecran.update)
        self.resize(760, 560)
        self._prima = True

    def _ingheata(self, on):
        self.inghet = [self.sursa(k) for k in range(4)] if on else None
        self.ecran.update()

    def date(self):
        return self.inghet if self.inghet is not None else [self.sursa(k) for k in range(4)]

    def cadru(self):
        D = self.date()
        q = next((d for d in D if d is not None and len(d[0]) > 3), None)
        if q is None:
            return None
        t = q[0]
        T = TIMP[self.timp.currentIndex()] * 10
        t0 = max(t[-1] - T, t[0])
        k = self.trig.currentIndex()
        if k < 4 and D[k] is not None:
            y = D[k][1]
            i0 = max(np.searchsorted(t, t[-1] - 3 * T), 0)
            z = y[i0:]
            if len(z) > 4 and np.ptp(z) > 1e-9:
                m = (z.max() + z.min()) / 2
                f = np.flatnonzero((z[1:] > m) & (z[:-1] <= m)) + i0 + 1
                f = f[t[f] <= t[-1] - T]
                if len(f):
                    i = f[-1]
                    t0 = t[i - 1] + (m - y[i - 1]) / (y[i] - y[i - 1]) * (t[i] - t[i - 1])
        a, b = max(np.searchsorted(t, t0) - 1, 0), np.searchsorted(t, t0 + T) + 1
        return t[a:b], [None if d is None else d[1][a:b] for d in D], t0, T

    def potriveste(self):
        D = self.date()
        fr = None
        for k, d in enumerate(D):
            if d is None or len(d[0]) < 10:
                continue
            t, y = d
            i = np.searchsorted(t, t[-1] - max((t[-1] - t[0]) * .6, 1e-9))
            z = y[i:]
            m = np.abs(z - (z.mean() if self.ca[k].isChecked() else 0)).max()
            self.volt[k].setCurrentIndex(next((j for j, v in enumerate(VOLT) if v * 3.8 >= m), len(VOLT) - 1))
            fr = fr or frecventa(t[i:], z)
        if fr:
            self.timp.setCurrentIndex(next((j for j, v in enumerate(TIMP) if v * 10 >= 2.5 / fr), len(TIMP) - 1))

    def improspateaza(self):
        if self._prima:
            q = [d for d in self.date() if d is not None and len(d[0]) > 400]
            if q and q[0][0][-1] > 0.03:
                self._prima = False
                self.potriveste()
        self.ecran.update()
        for k, d in enumerate(self.date()):
            if d is None or len(d[0]) < 10:
                self.mas[k].setText('nelegat' if d is None else '')
                continue
            t, y = d
            i = np.searchsorted(t, t[-1] - max(TIMP[self.timp.currentIndex()] * 20, 1e-4))
            t, y = t[i:], y[i:]
            f = frecventa(t, y)
            self.mas[k].setText(f'Vvv {frumos(float(np.ptp(y)), "V", 3)}  med {frumos(medie(t, y), "V", 3)}  ef {frumos(eficace(t, y), "V", 3)}  f {frumos(f, "Hz", 4) if f else "--"}')


def medie(t, y):
    return float(np.trapezoid(y, t) / (t[-1] - t[0])) if len(t) > 1 and t[-1] > t[0] else float(y[-1])


def eficace(t, y):
    return max(medie(t, y.astype(float) ** 2), 0) ** .5


def frecventa(t, y):
    if len(y) < 5 or np.ptp(y) < 1e-6:
        return None
    m, h = (y.max() + y.min()) / 2, np.ptp(y) * .1
    s = np.where(y > m + h, 1, np.where(y < m - h, -1, 0))
    i = np.flatnonzero(s)
    f = i[1:][(s[i][1:] > 0) & (s[i][:-1] < 0)]
    return float((len(f) - 1) / (t[f[-1]] - t[f[0]])) if len(f) > 1 else None


class Grafic(QWidget):
    """rezultatul unei analize, cu alegerea semnalelor"""

    def __init__(self, titlu, x, sem, fel, par=None):
        super().__init__(par, Qt.Window)
        from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
        from matplotlib.figure import Figure
        from PySide6.QtWidgets import QListWidget, QListWidgetItem
        self.setWindowTitle(titlu)
        self.x, self.sem, self.fel = x, sem, fel
        self.fig = Figure(layout='constrained')
        self.cv = FigureCanvasQTAgg(self.fig)
        self.l = QListWidget()
        self.l.setMaximumWidth(210)
        for k, (n, ales) in enumerate((n, a) for n, _, a in sem):
            i = QListWidgetItem(n)
            i.setFlags(i.flags() | Qt.ItemIsUserCheckable)
            i.setCheckState(Qt.Checked if ales else Qt.Unchecked)
            self.l.addItem(i)
        self.l.itemChanged.connect(self.deseneaza)
        h = QHBoxLayout(self)
        v = QVBoxLayout()
        v.addWidget(NavigationToolbar2QT(self.cv, self))
        v.addWidget(self.cv, 1)
        h.addWidget(self.l)
        h.addLayout(v, 1)
        self.resize(980, 600)
        self.deseneaza()

    def deseneaza(self):
        self.fig.clear()
        ales = [self.sem[k][:2] for k in range(self.l.count()) if self.l.item(k).checkState() == Qt.Checked]
        if self.fel == 'bode':
            a, b = self.fig.subplots(2, 1, sharex=True)
            for n, y in ales:
                a.semilogx(self.x, 20 * np.log10(np.maximum(np.abs(y), 1e-12)), label=n)
                b.semilogx(self.x, np.degrees(np.unwrap(np.angle(y))))
            a.set_ylabel('Amplitudine [dB]')
            b.set_ylabel('Faza [grade]')
            b.set_xlabel('Frecventa [Hz]')
            axe = (a, b)
        else:
            a = self.fig.subplots()
            for n, y in ales:
                a.plot(self.x, y, label=n)
            a.set_xlabel('Timp [s]' if self.fel == 'tran' else 'Tensiunea sursei [V]')
            a.set_ylabel('V / A')
            axe = (a,)
        for q in axe:
            q.grid(True, which='both', alpha=.3)
        if ales:
            a.legend(loc='best')
        self.cv.draw_idle()
