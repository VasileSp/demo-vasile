"""Fereastra cu programul unei placi: editor, verificare, monitor serial."""
import re

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QSyntaxHighlighter, QTextCharFormat, QTextCursor, QTextFormat
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSplitter, QTextEdit, QVBoxLayout, QWidget

from schema import placi
from schema.arduino import CONST, FUNC, MODIF, TIPURI, EroareCod, traduce

CUV = 'if else for while do switch case default break continue return true false enum sizeof'.split()


def _litera():
    f = QFont('Consolas')
    f.setPointSizeF(10.5)
    f.setStyleHint(QFont.Monospace)
    return f


class Culori(QSyntaxHighlighter):
    def __init__(self, doc):
        super().__init__(doc)

        def fmt(c, gros=False):
            f = QTextCharFormat()
            f.setForeground(QColor(c))
            if gros:
                f.setFontWeight(QFont.Bold)
            return f
        a = [(CUV, '#7a1fa2', True), (list(TIPURI) + list(MODIF), '#00798c', False), (list(FUNC) + ['Serial', 'min', 'max', 'abs', 'constrain', 'setup', 'loop'], '#c25a00', False),
             (list(CONST) + ['LED_BUILTIN'], '#1a5fb4', False)]
        self.reg = [(re.compile(r'\b(' + '|'.join(map(re.escape, c)) + r')\b'), fmt(k, g)) for c, k, g in a]
        self.reg += [(re.compile(r'\b\d[\w.]*'), fmt('#1a5fb4')), (re.compile(r'^\s*#\w+'), fmt('#5b6b2f')), (re.compile(r'"(?:[^"\\]|\\.)*"|\'(?:[^\'\\]|\\.)*\''), fmt('#2e7d32')),
                     (re.compile(r'//.*'), fmt('#7d8590'))]
        self.com = fmt('#7d8590')

    def highlightBlock(self, t):
        for r, f in self.reg:
            for m in r.finditer(t):
                self.setFormat(m.start(), m.end() - m.start(), f)
        self.setCurrentBlockState(0)
        i = 0 if self.previousBlockState() == 1 else t.find('/*')
        while i >= 0:
            j = t.find('*/', i)
            if j < 0:
                self.setCurrentBlockState(1)
                self.setFormat(i, len(t) - i, self.com)
                return
            self.setFormat(i, j + 2 - i, self.com)
            i = t.find('/*', j + 2)


class _Numere(QWidget):
    def sizeHint(self):
        return QSize(self.parent().latime(), 0)

    def paintEvent(self, e):
        self.parent().scrie_numere(self, e)


class Editor(QPlainTextEdit):
    def __init__(self):
        super().__init__()
        self.setFont(_litera())
        self.setStyleSheet('QPlainTextEdit { font-family: Consolas; font-size: 10.5pt; }')
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setTabStopDistance(2 * self.fontMetrics().horizontalAdvance(' '))
        self.nr = _Numere(self)
        self.blockCountChanged.connect(lambda _: self.setViewportMargins(self.latime(), 0, 0, 0))
        self.updateRequest.connect(lambda r, dy: self.nr.scroll(0, dy) if dy else self.nr.update())
        self.setViewportMargins(self.latime(), 0, 0, 0)
        self.cul = Culori(self.document())

    def latime(self):
        return 14 + self.fontMetrics().horizontalAdvance('9') * max(3, len(str(self.blockCount())))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        r = self.contentsRect()
        self.nr.setGeometry(QRect(r.left(), r.top(), self.latime(), r.height()))

    def scrie_numere(self, w, e):
        p = QPainter(w)
        p.fillRect(e.rect(), QColor('#eef1f5'))
        p.setFont(self.font())
        p.setPen(QColor('#8a93a0'))
        b = self.firstVisibleBlock()
        y = self.blockBoundingGeometry(b).translated(self.contentOffset()).top()
        while b.isValid() and y <= e.rect().bottom():
            h = self.blockBoundingRect(b).height()
            if b.isVisible():
                p.drawText(0, int(y), w.width() - 6, int(h), Qt.AlignRight | Qt.AlignVCenter, str(b.blockNumber() + 1))
            y += h
            b = b.next()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Tab:
            return self.insertPlainText('  ')
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            l = self.textCursor().block().text()[:self.textCursor().positionInBlock()]
            ind = re.match(r'\s*', l).group() + ('  ' if l.rstrip().endswith('{') else '')
            return self.insertPlainText('\n' + ind)
        if e.text() == '}':
            c = self.textCursor()
            l = c.block().text()[:c.positionInBlock()]
            if l and not l.strip():
                for _ in range(min(2, len(l))):
                    c.deletePreviousChar()
        super().keyPressEvent(e)

    def marcheaza(self, linie):
        s = []
        if linie and linie <= self.blockCount():
            x = QTextEdit.ExtraSelection()
            x.format.setBackground(QColor('#ffd9d4'))
            x.format.setProperty(QTextFormat.FullWidthSelection, True)
            c = QTextCursor(self.document().findBlockByNumber(linie - 1))
            x.cursor = c
            s = [x]
            self.setTextCursor(c)
            self.centerCursor()
        self.setExtraSelections(s)


PROGRAME = {
    'Led care clipeste': placi.EXEMPLU['avr'],
    'Buton si led': '''const int BUTON = 2;   // butonul leaga pinul la GND
const int LED = 4;

void setup() {
  pinMode(BUTON, INPUT_PULLUP);
  pinMode(LED, OUTPUT);
}

void loop() {
  digitalWrite(LED, digitalRead(BUTON) == LOW ? HIGH : LOW);
}
''',
    'Potentiometru pe seriala': '''// Pe ESP32 schimba A0 cu 34
void setup() {
  Serial.begin(9600);
}

void loop() {
  int x = analogRead(A0);
  Serial.print("citire ");
  Serial.println(x);
  delay(200);
}
''',
    'Comenzi pe seriala (1 / 0)': '''void setup() {
  Serial.begin(9600);
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.println("Trimite 1 sau 0");
}

void loop() {
  if (Serial.available() > 0) {
    char c = Serial.read();
    if (c == '1') digitalWrite(LED_BUILTIN, HIGH);
    if (c == '0') digitalWrite(LED_BUILTIN, LOW);
  }
}
''',
}


class FereastraCod(QDialog):
    def __init__(self, ed, ref):
        super().__init__(ed)
        self.ed, self.ref = ed, ref
        c = ed.s.piese[ref]
        self.tip = c['tip']
        self.fam = placi.PLACI[self.tip][1]
        self.setWindowTitle(f'{ref} - {placi.PLACI[self.tip][0]} - program')
        self.setWindowFlag(Qt.WindowMinMaxButtonsHint)
        self.cod = Editor()
        self.cod.setPlainText(c['p']['cod'])
        self.cod.textChanged.connect(self._scris)

        def but(t, f, tip=''):
            b = QPushButton(t)
            b.setAutoDefault(False)
            b.setToolTip(tip)
            b.clicked.connect(lambda *_: f())
            return b
        self.ex = QComboBox()
        self.ex.addItems(['Program exemplu...'] + list(PROGRAME))
        self.ex.activated.connect(self._exemplu)
        sus = QHBoxLayout()
        self.b_ver = but('Verifica', self.verifica, 'Cauta greseli in program')
        self.b_run = but('Incarca pe placa', self.incarca, 'Salveaza programul; daca simularea merge, o reporneste cu el')
        for w in (self.b_ver, self.b_run, self.ex):
            sus.addWidget(w)
        sus.addStretch(1)
        sus.addWidget(but('Proprietatile placii', lambda: ed.proprietati(ref)))
        self.msg = QLabel()
        self.msg.setWordWrap(True)
        self.mon = QPlainTextEdit()
        self.mon.setReadOnly(True)
        self.mon.setMaximumBlockCount(3000)
        self.mon.setStyleSheet('QPlainTextEdit { font-family: Consolas; font-size: 10pt; background: #10181f; color: #d6f5dd; }')
        self.trim = QLineEdit()
        self.trim.setPlaceholderText('Text de trimis placii, apoi Enter')
        self.trim.returnPressed.connect(self.trimite)
        self.sf = QComboBox()
        for t, v in (('sfarsit de linie', '\n'), ('fara sfarsit', ''), ('CR + LF', '\r\n')):
            self.sf.addItem(t, v)
        jos = QWidget()
        l = QVBoxLayout(jos)
        l.setContentsMargins(0, 0, 0, 0)
        r = QHBoxLayout()
        r.addWidget(QLabel('Monitor serial'))
        r.addWidget(self.trim, 1)
        r.addWidget(self.sf)
        r.addWidget(but('Trimite', self.trimite))
        r.addWidget(but('Goleste', self.mon.clear))
        l.addLayout(r)
        l.addWidget(self.mon)
        sp = QSplitter(Qt.Vertical)
        sp.addWidget(self.cod)
        sp.addWidget(jos)
        sp.setSizes([430, 190])
        a = QVBoxLayout(self)
        a.addLayout(sus)
        a.addWidget(sp, 1)
        a.addWidget(self.msg)
        self.resize(760, 720)

    def _piesa(self):
        c = self.ed.s.piese.get(self.ref)
        return c if c and c['tip'] == self.tip else None

    def _exemplu(self, k):
        if k:
            c = self.cod.textCursor()                     # prin cursor, ca sa poata fi anulat cu Ctrl+Z
            c.select(QTextCursor.Document)
            c.insertText(PROGRAME[self.ex.currentText()])
            self.ex.setCurrentIndex(0)

    def _scris(self):
        self.cod.setExtraSelections([])
        self.msg.setText('')
        c = self._piesa()
        if c:
            c['p']['cod'] = self.cod.toPlainText()
            self.ed.modificat.emit()

    def spune(self, t, bun=False):
        self.msg.setStyleSheet(f'font-weight:600; color:{"#1f7a3a" if bun else "#b3261e"}')
        self.msg.setText(t)

    def verifica(self):
        try:
            traduce(self.cod.toPlainText(), self.fam)
        except EroareCod as e:
            self.cod.marcheaza(e.linie)
            self.spune(str(e))
            return False
        self.cod.marcheaza(0)
        self.spune('Programul este corect.', True)
        return True

    def incarca(self):
        if not self._piesa():
            return self.spune('Placa nu mai este in schema.')
        if self.verifica():
            self.ed.ist.noteaza()
            if self.ed.ruleaza:
                self.ed.opreste()
                self.ed.porneste()
                self.spune('Program incarcat; simularea a repornit.', True)
            else:
                self.spune('Program incarcat. Porneste simularea cu F5.', True)

    def trimite(self):
        if not self.ed.ruleaza:
            return self.spune('Simularea nu merge; porneste-o cu F5.')
        self.ed._trimite(('serial', self.ref, self.trim.text() + self.sf.currentData()))
        self.trim.clear()

    def primit(self, t):
        b = self.mon.verticalScrollBar()
        jos = b.value() >= b.maximum() - 4
        c = QTextCursor(self.mon.document())
        c.movePosition(QTextCursor.End)
        c.insertText(t.replace('\r\n', '\n').replace('\r', ''))
        if jos:
            b.setValue(b.maximum())

    def eroare_rulare(self, linie, t):
        self.cod.marcheaza(linie)
        self.spune(f'Programul s-a oprit la linia {linie}: {t}')
