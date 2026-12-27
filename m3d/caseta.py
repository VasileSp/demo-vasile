"""Textele puse pe desenul tehnic: caseta in care se scriu, chiar pe foaie, si comanda ei. Parte din `cotare.Cotare`.
Datele: `Document.fise[corp]["texte"]` = [{"t": textul (cu randuri), "loc": [x, y] = coltul din stanga sus, in mm pe hartie,
"h": inaltimea literelor}]. Cheia unui text pe foaie este ("w", i)."""
import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets

from .adaosuri import PAS_TEXT

Qt, W = QtCore.Qt, QtWidgets
MARIMI = (2.5, 3.5, 5.0, 7.0, 10.0, 14.0)


class Caseta(W.QPlainTextEdit):
    """Caseta de text de pe foaie: Enter = rand nou; clic in alta parte sau Ctrl+Enter = gata; Esc = renunta."""
    gata = QtCore.Signal(str)

    def __init__(self, vizor, loc, h, text):
        super().__init__(vizor)
        self.vizor, self.loc, self.h, self._inchisa = vizor, loc, h, False
        self.setLineWrapMode(W.QPlainTextEdit.NoWrap)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("QPlainTextEdit { background: #fffbe6; border: 2px solid #2c6fb0; color: #10304f; padding: 0px; }")
        self.document().setDocumentMargin(2)
        self.setPlainText(text)
        self.moveCursor(QtGui.QTextCursor.End)
        self.textChanged.connect(self.aseaza)
        self.aseaza()
        self.show()
        self.setFocus()

    def aseaza(self):
        """Peste locul textului, cu literele cat vor fi pe foaie."""
        f = QtGui.QFont("Arial")
        f.setPixelSize(max(round(self.h * self.vizor.z / 0.716), 11))        # 0,716 = inaltimea literei mari
        self.setFont(f)
        m, t = QtGui.QFontMetrics(f), self.toPlainText().split("\n")
        self.resize(max(max(m.horizontalAdvance(x) for x in t) + m.averageCharWidth() * 3, 90) + 8, m.lineSpacing() * len(t) + 10)
        p = self.vizor.pe_ecran(self.loc)
        self.move(round(p.x()) - 4, round(p.y()) - 4 - max(m.ascent() - m.capHeight(), 0))

    def inchide(self, da=True):
        if not self._inchisa:
            self._inchisa = True
            self.vizor.caseta = None
            self.hide()
            self.deleteLater()
            self.gata.emit(self.toPlainText() if da else "\0")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.inchide(False)
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and e.modifiers() & Qt.ControlModifier:
            self.inchide()
        else:
            super().keyPressEvent(e)

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if e.reason() != Qt.PopupFocusReason:    # meniul cu Copiaza / Lipeste nu inchide caseta
            self.inchide()


class Texte:
    # self: FereastraDesen
    def _scrie_text(self, loc, i=None):
        """Deschide caseta la locul dat (coltul din stanga sus) sau pe textul i."""
        x = (self.fisa().get("texte") or [])[i] if i is not None else {"t": "", "loc": loc, "h": self.h_text}
        loc = [min(max(float(loc[0]), 0.0), self.info.w - 5), min(max(float(loc[1]), 5.0), self.info.h)] if i is None else x["loc"]
        if self.un:
            self.unealta(None)
        self.ales = None
        if i is not None:                        # cat se scrie, cel vechi nu se vede dedesubt
            self._straturi(i)
        c = self.vizor.caseta = Caseta(self.vizor, loc, x["h"], x["t"])
        c.gata.connect(lambda t: self._text_gata(t, i, loc, x["h"]))
        self.ajutor.setText("Scrieti textul. Enter = rand nou; clic in alta parte sau Ctrl+Enter = gata; Esc = renunta.")

    def _text_gata(self, t, i, loc, h):
        texte = self.fisa().get("texte") or []
        t = "\n".join(r.rstrip() for r in t.rstrip().split("\n"))
        if t == "\0" or not t and i is None or i is not None and texte[i]["t"] == t:
            self._straturi()
            self._stari()
        elif i is None:
            self._pune(texte=[*texte, {"t": t, "loc": [round(q, 2) for q in loc], "h": h}])
        else:                                    # un text golit se sterge
            self._pune(texte=[{**m, "t": t} if k == i else m for k, m in enumerate(texte) if k != i or t])
        self.vizor.setFocus()

    def _dublu_clic(self, p):
        """Dublu-clic pe un text: se modifica. -> False daca nu este niciunul acolo."""
        o = self._obiect(p) if self.info and self.taburi.currentIndex() else None
        if o is None or o.cheie[0] != "w":
            return False
        self._scrie_text(None, o.cheie[1])
        return True

    def marimea_textului(self, h):
        """Din meniu: marimea textului ales sau, daca nu este ales niciunul, a celor care urmeaza."""
        a = self.ales
        if a and a[0] == "w":
            self._pune(texte=[{**m, "h": h} if i == a[1] else m for i, m in enumerate(self.fisa()["texte"])])
            self.ales = a
            self._semne()
        else:
            self.h_text = h
        self._stari()


def cutie(t, loc, h, latime):
    """Coltul din stanga sus, latimea si inaltimea unui text, pe hartie."""
    r = t.split("\n")
    return np.array(loc, float), max(latime(x, h) for x in r), h * (1 + PAS_TEXT * (len(r) - 1))
