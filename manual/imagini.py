"""Imaginile manualului Stanta Studio: porneste programul invizibil si salveaza capturi in manual/img.
    python manual/imagini.py            (exemplul si tola in paralel)
    python manual/imagini.py exemplu | tola"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, BASE)
os.chdir(BASE)
IMG = os.path.join(HERE, "img")
os.makedirs(IMG, exist_ok=True)

if len(sys.argv) < 2:
    ps = [subprocess.Popen([sys.executable, os.path.abspath(__file__), k]) for k in ("exemplu", "tola")]
    sys.exit(max(p.wait() for p in ps))
PART = sys.argv[1]

from PySide6.QtCore import Qt                  # noqa: E402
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


def ev(name, x, y):
    from matplotlib.backend_bases import MouseEvent
    p = w.cv_plan.fig.axes[0].transData.transform((x, y))
    w.cv_plan.callbacks.process(name, MouseEvent(name, w.cv_plan, *p, 1))


def drag_shot(o, k, name):
    """Captura in timpul tragerii operatiei o in pasul k, apoi eliberarea."""
    P, p = sc.segs_poly(o["cut"]).representative_point(), w.res["p"]
    x = P.x + (o["step"] - 1) * p
    ev("button_press_event", x, P.y)
    pump(0.5)
    for q in (0.5, 0.9):
        ev("motion_notify_event", x + q * (k - o["step"]) * p, P.y)
    save(w, name)
    ev("button_release_event", x + 0.9 * (k - o["step"]) * p, P.y)
    pump(1)


w = gui.Main()
w.setAttribute(Qt.WA_ShowWithoutActivating)
w.resize(1500, 950)
w.setWindowOpacity(0.0)
w.show()
pump(1)
if PART == "exemplu":
    save(w, "start")
    w.load_demo()
    for i, nm in enumerate(("piesa", "banda", "pasi", "3d", "desene")):
        w.set_stage(i)
        if i == 4:
            w.lst_draw.setCurrentRow(4)
        pump(2.5 if i > 2 else 1)
        save(w, nm)
    w.tabs.setCurrentIndex(3)
    pump(0.5)
    save(w, "fisa")
    w.set_stage(3)
    pump(0.5)
    w.sim_toggle()
    pump(3)
    save(w, "simulare")
    w.sim_stop()
    w.set_stage(2)
    pump(0.5)
    drag_shot(next(o for o in w.res["ops"] if o["id"] == "P1"), 2, "tragere")
    save(w, "tragere_gata")
    w.undo_move()
    drag_shot(next(o for o in w.res["ops"] if o["id"] == "D1"), 1, "tragere_rosu")
else:
    w.cb_mat.setCurrentIndex([m[0] for m in sc.MATERIALE].index("Tabla electrotehnica (M400-50)"))
    w.v["s"].setText("0,5")
    w.ck_crest.setChecked(True)
    w.set_piece(sc.piece_from_doc(tole.stator_doc(tole.stator_default())), "tola")
    w.set_stage(2)
    pump(1)
    save(w, "tola_banda")
    w.set_stage(4)
    w.lst_draw.setCurrentRow(5)
    pump(2)
    save(w, "tola_desen")
    w.set_stage(2)
    pump(0.5)
    cr = [o for o in w.res["ops"] if o["kind"] == "crest" and o["step"] == 3][0]
    drag_shot(cr, 2, "tola_mutat")
    for nm, mk in (("dlg_tola", lambda: gui.ToleDialog(w)), ("dlg_ei", lambda: gui.EIDialog(w)),
                   ("dlg_crestare", lambda: gui.NotchDialog(w, w.piece, 0.5, 360))):
        d = mk()
        d.setWindowOpacity(0.0)
        d.show()
        pump(2)
        save(d, nm)
        d.close()
w.close()
print("gata", PART)
