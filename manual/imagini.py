"""Imaginile manualului Stanta Studio: porneste programul invizibil si salveaza capturi in manual/img.
    python manual/imagini.py"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE)
os.chdir(BASE)
IMG = os.path.join(HERE, "img")
os.makedirs(IMG, exist_ok=True)

from PySide6.QtWidgets import QApplication   # noqa: E402
import gui                                    # noqa: E402
import stanta_calc as sc                      # noqa: E402
import tole                                   # noqa: E402

app = QApplication(sys.argv)
app.setStyle("Fusion")
app.setStyleSheet(gui.STYLE)


def pump(t=0.5):
    e = time.time() + t
    while time.time() < e:
        app.processEvents()


def save(w, name):
    w.grab().save(os.path.join(IMG, name + ".png"))
    print("img", name)


w = gui.Main()
w.resize(1500, 950)
w.setWindowOpacity(0.0)
w.show()
pump(1)
w.load_demo()
pump(2)
for i, nm in enumerate(("banda", "3d", "desene", "fisa")):
    w.tabs.setCurrentIndex(i)
    pump(4)
    save(w, nm)
w.tabs.setCurrentIndex(1)
pump(1)
w.sim_toggle()
pump(3)
save(w, "simulare")
w.sim_stop()
# tola de motor
w.cb_mat.setCurrentIndex([m[0] for m in sc.MATERIALE].index("Tabla electrotehnica (M400-50)"))
w.v["s"].setText("0,5")
w.ck_crest.setChecked(True)
w.set_piece(sc.piece_from_doc(tole.stator_doc(tole.stator_default())), "tola")
pump(3)
w.tabs.setCurrentIndex(0)
pump(2)
save(w, "tola_banda")
w.tabs.setCurrentIndex(2)
pump(4)
save(w, "tola_desen")
w.tabs.setCurrentIndex(0)
pump(1)
row = next(i for i, o in enumerate(w.res["ops"]) if o["kind"] == "perf" and o["L"] < 60)
w.tbl.selectRow(row)
pump(0.5)
w.move(1)
pump(2)
save(w, "tola_mutat")
for nm, mk in (("dlg_tola", lambda: gui.ToleDialog(w)), ("dlg_ei", lambda: gui.EIDialog(w)),
               ("dlg_crestare", lambda: gui.NotchDialog(w, w.piece, 0.5, 360))):
    d = mk()
    d.setWindowOpacity(0.0)
    d.show()
    pump(2.5)
    save(d, nm)
    d.close()
w.close()
print("gata")
