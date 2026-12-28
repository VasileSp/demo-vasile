"""Elemente comune de interfata."""
import multiprocessing as mp

from PySide6.QtCore import QObject, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QGraphicsView, QMessageBox

STIL = '''
QWidget { font-family: "Segoe UI"; font-size: 9.5pt; }
QMainWindow, QToolBar { background: #eef1f5; }
QToolBar { border: 0; border-bottom: 1px solid #c9d0da; spacing: 3px; padding: 3px; }
QToolButton { padding: 5px 9px; border: 1px solid transparent; border-radius: 4px; }
QToolButton:hover { background: #dde6f2; border-color: #b4c6de; }
QToolButton:checked { background: #c7daf3; border-color: #7ea6d8; }
QToolButton#porneste { background: #1f9d45; color: white; font-weight: 600; }
QToolButton#opreste { background: #c9302c; color: white; font-weight: 600; }
QToolButton#porneste:disabled, QToolButton#opreste:disabled { background: #cfd5dc; color: #8a929c; }
QToolButton#tot { background: #2463b0; color: white; font-weight: 600; }
QToolButton#tot:disabled { background: #cfd5dc; color: #8a929c; }
QTreeWidget, QListWidget, QTableWidget, QPlainTextEdit { border: 1px solid #c9d0da; background: white; }
QGroupBox { border: 1px solid #c9d0da; border-radius: 4px; margin-top: 9px; padding-top: 6px; }
QGroupBox::title { subcontrol-origin: margin; left: 8px; color: #3c4a5c; }
'''


def eroare(par, text, titlu='Atentie'):
    QMessageBox.warning(par, titlu, str(text))


class Istoric:
    """anulare / refacere pe baza de instantanee"""

    def __init__(self, ia, pune):
        self.ia, self.pune = ia, pune
        self.goleste()

    def goleste(self):
        self.l, self.k = [self.ia()], 0

    def noteaza(self):
        s = self.ia()
        if s != self.l[self.k]:
            self.l = self.l[max(0, self.k - 60):self.k + 1] + [s]
            self.k = len(self.l) - 1
            return True
        return False

    def muta(self, d):
        if 0 <= self.k + d < len(self.l):
            self.k += d
            self.pune(self.l[self.k])


class Vedere(QGraphicsView):
    """zoom pe rotita, deplasare cu butonul din mijloc sau spatiu"""

    def __init__(self, scena):
        super().__init__(scena)
        self.setRenderHint(QPainter.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setMouseTracking(True)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self._pan = None

    def wheelEvent(self, e):
        f = 1.15 ** (e.angleDelta().y() / 120)
        if 0.8 < self.transform().m11() * f < 120:
            self.scale(f, f)

    def mousePressEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self._pan = e.position()
            self.setCursor(Qt.ClosedHandCursor)
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._pan is not None:
            d = e.position() - self._pan
            self._pan = e.position()
            self.horizontalScrollBar().setValue(int(self.horizontalScrollBar().value() - d.x()))
            self.verticalScrollBar().setValue(int(self.verticalScrollBar().value() - d.y()))
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.MiddleButton:
            self._pan = None
            self.unsetCursor()
            return
        super().mouseReleaseEvent(e)

    def incadreaza(self, r, extra=6):
        if r is None or r.isEmpty():
            r = QRectF(-60, -40, 120, 80)
        self.fitInView(r.adjusted(-extra, -extra, extra, extra), Qt.KeepAspectRatio)
        if self.transform().m11() > 14:
            self.resetTransform()
            self.scale(14, 14)
            self.centerOn(r.center())


def _executa(con, f, arg):
    try:
        ult = [0.0]

        def pas(v, t=''):
            import time
            if time.perf_counter() - ult[0] > .05:
                ult[0] = time.perf_counter()
                con.send(('p', float(v), t))
        r = f(*arg, pas, lambda: False)
        con.send(('r', r, ''))
    except Exception as x:                           # orice esec ajunge la utilizator
        con.send(('r', None, str(x) or type(x).__name__))
    con.close()


class Lucru(QObject):
    """calcul lung in alt proces; f trebuie sa fie o functie de modul: f(*arg, progres, anulat)"""
    pas = Signal(float, str)
    gata = Signal(object, str)

    def __init__(self, f, arg, par=None):
        super().__init__(par)
        c = mp.get_context('spawn')
        self.con, alt = c.Pipe(False)
        self.p = c.Process(target=_executa, args=(alt, f, arg), daemon=True)
        self.p.start()
        alt.close()
        self.t = QTimer(self, interval=40)
        self.t.timeout.connect(self._vezi)
        self.t.start()

    def _vezi(self):
        try:
            while self.con.poll():
                m = self.con.recv()
                if m[0] == 'p':
                    self.pas.emit(m[1], m[2])
                else:
                    self._gata(m[1], m[2])
                    return
        except (EOFError, OSError):
            self._gata(None, 'Calculul s-a oprit neasteptat.')

    def _gata(self, r, e):
        self.t.stop()
        self.gata.emit(r, e)

    def opreste(self):
        if self.t.isActive():
            self.p.kill()
            self._gata(None, 'Oprit.')
