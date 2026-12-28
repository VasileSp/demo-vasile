"""Simulator de circuite + proiectare cablaj."""
import json
import multiprocessing
import os
import sys

AICI = os.path.dirname(os.path.abspath(__file__))
if AICI not in sys.path:
    sys.path.insert(0, AICI)


def _fereastra():
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QAction, QKeySequence
    from PySide6.QtWidgets import QFileDialog, QMainWindow, QMessageBox, QTabWidget

    from cablaj import exemple as ex_c
    from cablaj.model import Eroare as ErC
    from cablaj.model import Proiect
    from schema import exemple as ex_s
    from schema.model import Eroare as ErS
    from schema.model import Schema
    from ui.cablaj_ui import EditorCablaj
    from ui.comun import eroare
    from ui.schema_ui import EditorSchema

    class Fereastra(QMainWindow):
        def __init__(self):
            super().__init__()
            self.fis, self.murdar = None, False
            self.sch, self.cab = EditorSchema(), EditorCablaj()
            self.tab = QTabWidget()
            self.tab.addTab(self.sch, 'Schema si simulare')
            self.tab.addTab(self.cab, 'Cablaj')
            self.setCentralWidget(self.tab)
            self.sch.spre_cablaj.connect(self.fa_cablaj)
            for e in (self.sch, self.cab):
                e.modificat.connect(self.atins)
            m = self.menuBar().addMenu('Fisier')

            def act(mn, t, f, sc=None):
                a = QAction(t, self)
                a.triggered.connect(lambda *_: f())
                if sc:
                    a.setShortcut(QKeySequence(sc))
                mn.addAction(a)
            act(m, 'Nou', self.nou, 'Ctrl+N')
            act(m, 'Deschide...', self.deschide, 'Ctrl+O')
            act(m, 'Salveaza', self.salveaza, 'Ctrl+S')
            act(m, 'Salveaza ca...', lambda: self.salveaza(True), 'Ctrl+Shift+S')
            m.addSeparator()
            act(m, 'Iesire', self.close)
            m = self.menuBar().addMenu('Exemple')
            for n, f in ex_s.EXEMPLE.items():
                act(m, 'Schema: ' + n, lambda f=f: self.exemplu(f, 0))
            m.addSeparator()
            for n, f in ex_c.EXEMPLE.items():
                act(m, 'Cablaj generic: ' + n, lambda f=f: self.exemplu(f, 1))
            m = self.menuBar().addMenu('Ajutor')
            act(m, 'Comenzi', self.ajutor, 'F1')
            self.resize(1360, 820)
            self.titlu()

        def atins(self):
            self.murdar = True
            self.titlu()

        def titlu(self):
            self.setWindowTitle(('* ' if self.murdar else '') + (os.path.basename(self.fis) if self.fis else 'Proiect nou') + ' - Simulator de circuite')

        def sigur(self):
            if not self.murdar:
                return True
            r = QMessageBox.question(self, 'Proiect nesalvat', 'Salvezi modificarile?', QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            return r == QMessageBox.Discard or (r == QMessageBox.Save and self.salveaza())

        def pune(self, s, p, fis=None):
            self.sch.incarca(s)
            self.cab.incarca(p)
            self.fis, self.murdar = fis, False
            self.titlu()

        def nou(self):
            if self.sigur():
                self.pune(Schema(), Proiect())

        def exemplu(self, f, k):
            if self.sigur():
                self.pune(f() if k == 0 else Schema(), f() if k else Proiect())
                self.tab.setCurrentIndex(k)

        def deschide(self, f=None):
            if not self.sigur():
                return
            if not f:
                f, _ = QFileDialog.getOpenFileName(self, 'Deschide', '', 'Proiect circuit (*.circuit)')
            if f:
                try:
                    with open(f, encoding='utf-8') as g:
                        d = json.load(g)
                    s, p = Schema.din_dict(d['schema']), Proiect.din_json(json.dumps(d['cablaj']))
                except (OSError, ValueError, KeyError, TypeError, ErS, ErC) as e:
                    return eroare(self, f'Fisierul nu poate fi deschis: {e}')
                self.pune(s, p, f)

        def salveaza(self, ca=False):
            f = self.fis
            if ca or not f:
                f, _ = QFileDialog.getSaveFileName(self, 'Salveaza', 'circuit.circuit', 'Proiect circuit (*.circuit)')
                if not f:
                    return False
            t = os.path.splitext(os.path.basename(f))[0]
            for q in (self.sch.s, self.cab.pr):
                if q.titlu in ('Schema noua', 'Cablaj nou'):
                    q.titlu = t
            try:
                with open(f + '.tmp', 'w', encoding='utf-8') as g:
                    json.dump(dict(schema=self.sch.s.dict(), cablaj=self.cab.pr.dict()), g, ensure_ascii=False)
                os.replace(f + '.tmp', f)
            except OSError as e:
                eroare(self, f'Nu s-a putut salva: {e}')
                return False
            self.fis, self.murdar = f, False
            self.titlu()
            return True

        def fa_cablaj(self):
            self.sch.opreste()
            try:
                p, av = self.sch.s.spre_cablaj(self.cab.pr if self.cab.pr.piese else None)
            except (ErS, ErC, ValueError) as e:
                return eroare(self, e)
            if not p.piese:
                return eroare(self, 'Schema nu are piese cu capsula.')
            self.cab.pr = p
            self.cab.schimbat()
            self.tab.setCurrentIndex(1)
            self.cab.incadreaza()
            if av:
                QMessageBox.information(self, 'Trecerea in cablaj', 'De stiut:\n- ' + '\n- '.join(av[:15]))

        def ajutor(self):
            QMessageBox.information(self, 'Comenzi', '''<h3>Schema</h3>
Alege o piesa din stanga si da clic pe plansa. <b>R</b> roteste, <b>X</b> oglindeste, <b>Del</b> sterge, <b>Esc</b> renunta.<br>
Fir: clic pe un pin, apoi pe alt pin sau fir. Clic in gol pune un colt.<br>
Dublu clic pe o piesa ii deschide valorile. Rotita = zoom, butonul din mijloc = deplasare.<br>
Schema are nevoie de simbolul de masa (GND).<br>
<b>F5</b> porneste, <b>F6</b> opreste. In simulare: clic pe comutatoare si butoane, rotita pe potentiometru, dublu clic pe osciloscop,
cursorul pe un fir arata tensiunea.
<h3>Cablaj</h3>
<b>F9</b> in schema trece piesele aici. Sau alege capsule din stanga (dublu clic) si leaga padurile cu <b>L</b>, ori scrie legaturile in dreapta.<br>
<b>F9</b> aici asaza si ruteaza tot. Piesele fixate raman pe loc. <b>F8</b> verifica placa.''')

        def closeEvent(self, e):
            if not self.sigur():
                return e.ignore()
            self.sch.opreste()
            self.sch.motor.inchide()
            if self.cab.lucru:
                self.cab.lucru.opreste()
            e.accept()
    return Fereastra


def aplicatie():
    from PySide6.QtWidgets import QApplication
    from ui.comun import STIL
    a = QApplication.instance() or QApplication(sys.argv[:1])
    a.setStyle('Fusion')
    a.setStyleSheet(STIL)
    return a


def main():
    if '--autotest' in sys.argv:
        from teste import autotest
        i = sys.argv.index('--autotest')
        sys.exit(autotest(sys.argv[i + 1] if len(sys.argv) > i + 1 else None))
    a = aplicatie()
    w = _fereastra()()
    w.showMaximized()
    for f in sys.argv[1:]:
        if f.lower().endswith('.circuit') and os.path.exists(f):
            w.deschide(f)
    sys.exit(a.exec())


if __name__ == '__main__':
    multiprocessing.freeze_support()
    main()
