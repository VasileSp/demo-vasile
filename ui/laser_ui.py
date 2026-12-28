"""Fereastra de export pentru laser: optiuni, previzualizare, verificare, placa de proba."""
import os

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QPushButton,
                               QVBoxLayout, QWidget)

from cablaj import laser
from cablaj.cupru import cupru

from .comun import eroare


class Previz(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(520, 420)
        self.a, self.w, self.h = None, 1, 1

    def pune(self, a, w, h):
        from .cablaj_ui import _cale
        self.a, self.w, self.h = a, w, h
        self.cale = _cale(a['desen'])
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(58, 62, 70))
        if not self.a:
            return
        w, h = laser.camp(self.w, self.h)
        k = min(self.width() / (w + 4), self.height() / (h + 4))
        p.translate(self.width() / 2, self.height() / 2)
        p.scale(k, -k)
        p.fillRect(QRectF(-w / 2 - 1, -h / 2 - 1, w + 2, h + 2), QColor(214, 140, 84))
        p.setPen(QPen(QColor(120, 70, 30), 0, Qt.DashLine))
        p.drawRect(QRectF(-self.w / 2, -self.h / 2, self.w, self.h))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 20, 20))
        p.drawPath(self.cale)
        p.setBrush(QColor(40, 90, 220))
        for x, y in self.a['repere']:
            p.drawEllipse(QPointF(x, y), laser.REPER_D / 2, laser.REPER_D / 2)


class ExportLaser(QDialog):
    ultimele = {}

    def __init__(self, par, pr, nume):
        super().__init__(par)
        self.pr, self.nume, self.scrise = pr, nume, []
        self.setWindowTitle('Export pentru laser (EzCad)')
        self.cu = cupru(pr)
        o = {**laser.optiuni(pr), **self.ultimele}
        c0 = pr.reguli['izolatie']

        def d(v, mi, ma, pas=.05, z=2):
            s = QDoubleSpinBox(decimals=z, minimum=mi, maximum=ma, value=v, singleStep=pas, suffix=' mm')
            s.valueChanged.connect(self._curand)
            return s

        def b(t, v, sfat):
            c = QCheckBox(t)
            c.setChecked(v)
            c.setToolTip(sfat)
            c.toggled.connect(self._curand)
            return c
        self.met, self.canal = {}, {}
        st = QVBoxLayout()
        for m, t, sfat in (('vopsea', 'Vopsea + corodare', 'Laserul arde vopseaua dintre trasee; cuprul descoperit se corodeaza.'),
                           ('ablatie', 'Ablatie directa', 'Laserul arde direct cuprul dintre trasee.')):
            g = QGroupBox(t)
            g.setCheckable(True)
            g.setChecked(m in o['metode'])
            g.setToolTip(sfat)
            g.toggled.connect(self._curand)
            f = QFormLayout(g)
            self.met[m] = g
            self.canal[m] = d(max(o['canal'][m], c0), c0, 5)
            f.addRow('Latimea canalului', self.canal[m])
            if m == 'vopsea':
                self.sub = d(o['subtaiere'], 0, .2, .005, 3)
                self.sub.setToolTip('Solutia mananca putin si sub vopsea, aproximativ cat grosimea cuprului.\nTraseele se deseneaza mai late cu atat pe fiecare parte.')
                f.addRow('Corodare sub vopsea', self.sub)
            st.addWidget(g)
        g = QGroupBox('Comun')
        f = QFormLayout(g)
        self.fasc = d(o['fascicul'], 0, .5, .01, 3)
        self.fasc.setToolTip('Latimea reala a unei linii arse. Conturul se retrage cu jumatate din ea.\nMasoar-o pe placa de proba.')
        f.addRow('Latimea fasciculului', self.fasc)
        self.tot = b('Arde tot cuprul liber', o['tot'], 'Dureaza mult mai mult, dar nu raman insule de cupru intre trasee.\nBifeaza la placi cu tensiunea retelei.')
        self.cen = b('Puncte de centrare in gauri', o['centre'], 'Ajuta burghiul sa intre exact in mijlocul padului.')
        self.rep = b('Trei repere in afara placii', o['repere'], 'Gauri de 1 mm pentru intoarcerea placii pe cealalta fata.\nTin si toate fisierele pe acelasi loc in EzCad.')
        for x in (self.tot, self.cen, self.rep):
            f.addRow(x)
        st.addWidget(g)
        self.stare = QLabel(wordWrap=True)
        self.stare.setMinimumWidth(300)
        self.stare.setTextInteractionFlags(Qt.TextSelectableByMouse)
        st.addWidget(self.stare)
        st.addStretch()
        aj = QLabel('In EzCad: importa DXF-ul fara sa-i schimbi marimea sau locul, selecteaza tot, Hatch (Ctrl+H) cu "All calc" bifat.\n'
                    'Fata JOS este deja oglindita: nu o mai oglindi. A doua fata: intoarce placa stanga - dreapta, ca o foaie de carte.', wordWrap=True)
        st.addWidget(aj)
        r = QHBoxLayout()
        for t, fn in (('Exporta...', self.exporta), ('Placa de proba...', self.proba), ('Inchide', self.reject)):
            q = QPushButton(t)
            q.setAutoDefault(False)
            q.clicked.connect(fn)
            r.addWidget(q)
            if fn == self.exporta:
                self.bex = q
        st.addLayout(r)
        self.care = QComboBox()
        self.care.currentIndexChanged.connect(self._arata)
        self.pv = Previz()
        dr = QVBoxLayout()
        dr.addWidget(self.care)
        dr.addWidget(self.pv, 1)
        dr.addWidget(QLabel('Negru = ce arde laserul. Asa trebuie sa se vada placa sub laser, cu cuprul in sus.', wordWrap=True))
        l = QHBoxLayout(self)
        l.addLayout(st)
        l.addLayout(dr, 1)
        self.L = []
        self.ceas = QTimer(self, singleShot=True, interval=350)
        self.ceas.timeout.connect(self.calculeaza)
        self.calculeaza()

    def opt(self):
        return dict(metode=[m for m, g in self.met.items() if g.isChecked()], canal={m: s.value() for m, s in self.canal.items()}, fascicul=self.fasc.value(),
                    subtaiere=self.sub.value(), tot=self.tot.isChecked(), centre=self.cen.isChecked(), repere=self.rep.isChecked())

    def _curand(self, *_):
        self.bex.setEnabled(False)
        self.ceas.start()

    def calculeaza(self):
        self.ceas.stop()
        o = self.opt()
        for s in self.canal.values():
            s.setEnabled(not o['tot'])
        self.setCursor(Qt.WaitCursor)
        self.L = laser.pregateste(self.pr, o, self.cu)
        self.unsetCursor()
        i = max(self.care.currentIndex(), 0)
        self.care.blockSignals(True)
        self.care.clear()
        self.care.addItems([f'Fata {laser.FETE[a["fata"]]} - {laser.METODE[a["metoda"]]}' for a in self.L])
        self.care.setCurrentIndex(min(i, len(self.L) - 1))
        self.care.blockSignals(False)
        self._arata()
        self.bex.setEnabled(bool(self.L))
        w, h = laser.camp(self.pr.placa['w'], self.pr.placa['h'], o['repere'])
        t = [f'Campul lentilei: cel putin {w:.0f} x {h:.0f} mm.'] + [f'{a["nume"]}: de ars {a["arie"] / 100:.1f} cm2' for a in self.L]
        pb = [f'{a["nume"]}: {x}' for a in self.L for x in a['probleme']]
        t += ['PROBLEME:'] + pb[:6] if pb else ['Verificat: cuprul ramas este la fel cu circuitul.'] if self.L else ['Alege cel putin o metoda.']
        self.stare.setText('\n'.join(t))
        self.stare.setStyleSheet('color: #d03020' if pb else '')

    def _arata(self, *_):
        if self.L:
            self.pv.pune(self.L[max(self.care.currentIndex(), 0)], self.pr.placa['w'], self.pr.placa['h'])

    def _gata(self, F):
        ExportLaser.ultimele = {k: v for k, v in self.opt().items() if k not in ('canal', 'subtaiere')}
        self.scrise = F
        self.stare.setStyleSheet('')
        self.stare.setText('Salvat in ' + os.path.dirname(F[0]) + ':\n' + '\n'.join(os.path.basename(f) for f in F))

    def exporta(self):
        if self.ceas.isActive():
            self.calculeaza()
        pb = [x for a in self.L for x in a['probleme']]
        if pb:
            from PySide6.QtWidgets import QMessageBox
            if QMessageBox.question(self, 'Export', f'Placa nu ar iesi corect ({pb[0]}).\nExporti totusi?') != QMessageBox.Yes:
                return
        f, _ = QFileDialog.getSaveFileName(self, 'Export laser (se adauga fata si metoda la nume)', f'{self.nume}.dxf', 'DXF (*.dxf)')
        if f:
            self._scrie(lambda: laser.scrie(self.pr, self.opt(), os.path.splitext(f)[0], self.L))

    def proba(self):
        if not self.opt()['metode']:
            return eroare(self, 'Alege cel putin o metoda.')
        d = QFileDialog.getExistingDirectory(self, 'Unde salvez placa de proba?')
        if d:
            self._scrie(lambda: laser.scrie_proba(self.opt(), d))

    def _scrie(self, fn):
        try:
            self._gata(fn())
        except OSError as e:
            eroare(self, f'Exportul nu a reusit: {e}')
