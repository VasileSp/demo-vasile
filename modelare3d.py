"""modelare3d - pornire:  python modelare3d.py [desen.dxf ... | piesa.m3d]
Verificare:              python modelare3d.py --autotest raport.txt"""
import os
import sys
import traceback

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)


def _eroare(tip, val, tb):
    """Erorile neprevazute se scriu in erori.log si se arata; programul ramane deschis."""
    t = "".join(traceback.format_exception(tip, val, tb))
    if sys.stderr:
        sys.stderr.write(t)
    with open(os.path.join(BASE, "erori.log"), "a", encoding="utf-8") as fh:
        fh.write(t + "\n")
    from PySide6 import QtWidgets
    if QtWidgets.QApplication.instance():
        QtWidgets.QMessageBox.critical(None, "modelare3d", f"Eroare neprevazuta:\n{val}\n\nDetalii in erori.log")


def _asteapta(QtWidgets):
    """Fereastra mica aratata pana porneste programul."""
    from PySide6 import QtCore, QtGui
    from m3d import VERSIUNE
    r = QtGui.QGuiApplication.primaryScreen().devicePixelRatio()
    pm = QtGui.QPixmap(int(360 * r), int(120 * r))
    pm.setDevicePixelRatio(r)
    pm.fill(QtGui.QColor("#f7f9fb"))
    q = QtGui.QPainter(pm)
    q.setPen(QtGui.QPen(QtGui.QColor("#2c6fb0"), 3))
    q.drawRect(1, 1, 357, 117)
    for text, marime, y in ((f"modelare3d {VERSIUNE}", 20, 26), ("Se porneste...", 11, 70)):
        q.setFont(QtGui.QFont("Segoe UI", marime))
        q.setPen(QtGui.QColor("#1d4f80"))
        q.drawText(QtCore.QRect(0, y, 360, 40), QtCore.Qt.AlignCenter, text)
    q.end()
    s = QtWidgets.QSplashScreen(pm)
    s.show()
    return s


def main():
    if "--autotest" in sys.argv:
        from m3d import autotest
        k = sys.argv.index("--autotest")
        sys.exit(autotest.ruleaza(sys.argv[k + 1] if len(sys.argv) > k + 1 else "raport.txt"))
    from PySide6 import QtWidgets
    app = QtWidgets.QApplication(sys.argv)
    app.setStyle("Fusion")
    sys.excepthook = _eroare
    s = _asteapta(QtWidgets)                     # bibliotecile 3D se incarca in cateva secunde
    app.processEvents()
    from m3d.fereastra import Fereastra
    w = Fereastra()
    w.show()
    s.finish(w)
    w.primeste([os.path.abspath(a) for a in sys.argv[1:] if os.path.isfile(a)])
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
