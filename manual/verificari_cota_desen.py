"""Verificari fara ecran: editarea cotei direct pe desen (valoare + sageti stanga/dreapta, sus/jos, simetric).
Rulare: python manual/verificari_cota_desen.py  (fereastra e transparenta, nu ocupa ecranul)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: False)
app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


def ev(kind, x, y, button=None, dbl=False):
    px, py = app.ax.transData.transform((x, y))
    app.canvas.callbacks.process(kind, MouseEvent(kind, app.canvas, px, py, button=button, dblclick=dbl))


def dbl(x, y):
    ev("motion_notify_event", x, y)
    ev("button_press_event", x, y, 1, dbl=True)
    ev("button_release_event", x, y, 1)
    app.update()


def rng():
    P = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE"][0]
    xs = [round(p[0], 6) for p in P.get_points()]
    ys = [round(p[1], 6) for p in P.get_points()]
    return (min(xs), max(xs)), (min(ys), max(ys))


def dims():
    return [e for e in app.doc.modelspace() if e.dxftype() == "DIMENSION"]


def textpt(d):
    p = d.dxf.get("text_midpoint") or d.dxf.get("defpoint")
    return p[0], p[1]


app.modified = False
app.new_drawing()
app.modified = False
app.ax.set_xlim(-80, 220)
app.ax.set_ylim(-80, 130)
app.canvas.draw()
app.update()
for m, pts in (("rect", ["0;0", "@100;50"]), ("horiz", ["0;0", "100;0", "50;-20"]),
               ("vert", ["100;0", "100;50", "130;25"])):
    app.mode.set(m)
    app.on_mode()
    for p in pts:
        app.cmd.set(p)
        app.on_input()
app.mode.set("")
app.on_mode()
app.canvas.draw()
app.update()
di = app.dim_inline
H = [d for d in dims() if abs(dm.dim_geom(d)["u"][0]) > 0.5][0]

dbl(*textpt(H))
chk("dublu-click pe cota: editorul pe desen (nu fereastra)", di.visible and getattr(app, "dim_dialog", None) is None)
chk("valoarea 100 in editor", di.var.get() == "100", di.var.get())
chk("sageti stanga / dreapta", di.a_neg.cget("text") == "◀" and di.a_pos.cget("text") == "▶")
chk("implicit simetric", di.side == "sym" and "SIMETRIC" in di.hint.cget("text"), di.hint.cget("text"))
fx, fy = di.f.winfo_x(), di.f.winfo_y()
cw = app.canvas.get_tk_widget()
chk("editorul e pe desen", 0 <= fx < cw.winfo_width() and 0 <= fy < cw.winfo_height(), (fx, fy))
di.var.set("120")
di.apply()
app.update()
chk("simetric 120: -10..110", rng()[0] == (-10, 110), rng())
chk("editorul s-a inchis dupa Enter", not di.visible)
app.undo_dim()

H = [d for d in dims() if abs(dm.dim_geom(d)["u"][0]) > 0.5][0]
dbl(*textpt(H))
di.toggle("pos")
chk("sageata dreapta aprinsa", di.side == di.ends["pos"] and "dreapta" in di.hint.cget("text"), di.hint.cget("text"))
di.var.set("130")
di.apply()
app.update()
chk("dreapta 130: 0..130", rng()[0] == (0, 130), rng())
app.undo_dim()

H = [d for d in dims() if abs(dm.dim_geom(d)["u"][0]) > 0.5][0]
dbl(*textpt(H))
di.toggle("neg")
di.var.set("80")
di.apply()
app.update()
chk("stanga 80: 20..100", rng()[0] == (20, 100), rng())
app.undo_dim()

H = [d for d in dims() if abs(dm.dim_geom(d)["u"][0]) > 0.5][0]
dbl(*textpt(H))
di.toggle("pos")
di.toggle("pos")
chk("al doilea click pe aceeasi sageata = simetric", di.side == "sym")
di.cycle()
chk("Tab: o parte", di.side == di.ends["neg"])
di.e.focus_force()
app.update()
di.e.event_generate("<Escape>", when="now")
app.update()
chk("Esc: editorul se inchide, desen neschimbat", not di.visible and rng()[0] == (0, 100), rng())

V = [d for d in dims() if abs(dm.dim_geom(d)["u"][1]) > 0.5][0]
dbl(*textpt(V))
chk("cota verticala: sageti sus / jos", di.a_pos.cget("text") == "▲" and di.a_neg.cget("text") == "▼")
di.toggle("pos")
di.var.set("70")
di.apply()
app.update()
chk("sus 70: 0..70 pe Y", rng()[1] == (0, 70), rng())
app.undo_dim()

V = [d for d in dims() if abs(dm.dim_geom(d)["u"][1]) > 0.5][0]
dbl(*textpt(V))
di.var.set("40+20")
di.apply()
app.update()
chk("simetric vertical cu calcul 40+20: -5..55", rng()[1] == (-5, 55), rng())
app.undo_dim()

H = [d for d in dims() if abs(dm.dim_geom(d)["u"][0]) > 0.5][0]
dbl(*textpt(H))
di.full()
app.update()
chk("⋯ deschide fereastra completa", getattr(app, "dim_dialog", None) is not None and not di.visible)
app.dim_dialog.close()

app.mode.set("dimedit")
app.on_mode()
H = [d for d in dims() if abs(dm.dim_geom(d)["u"][0]) > 0.5][0]
x_, y_ = textpt(H)
ev("motion_notify_event", x_, y_)
ev("button_press_event", x_, y_, 1)
ev("button_release_event", x_, y_, 1)
app.update()
chk("Editeaza cota + click pe text: editorul pe desen", di.visible)
ev("button_press_event", 180, 100, 1)
ev("button_release_event", 180, 100, 1)
app.update()
chk("click in alta parte: editorul se inchide", not di.visible)

# tutorialul ruleaza singur si da rezultatul descris
from dxf_manager import TutorialDialog, TUTORIALS
t_ = next(t for t in TUTORIALS if t[1] == "Editarea cotei pe desen")
app.modified = False
app.new_drawing()
app.modified = False
x0, x1, y0, y1 = t_[2]
app.ax.set_xlim(x0, x1)
app.ax.set_ylim(y0, y1)
app.canvas.draw()
app.update()
td = TutorialDialog.__new__(TutorialDialog)
td.app, td._mark = app, None
td._clear_mark = lambda: None
td._show_click = lambda x, y: None
steps_ok = []
for _s, acts in t_[5]:
    for a_ in acts:
        TutorialDialog._do(td, a_)
        app.update()
    steps_ok.append(rng()[0])
chk("tutorialul: simetric 120 (-10..110), apoi dreapta 140 (0..140)",
    steps_ok[2] == (-10, 110) and steps_ok[4] == (0, 140), steps_ok)

bad = [r for r in res if not r[0]]
for ok, n, info in res:
    print(("OK   " if ok else "GRESIT ") + n + ("" if ok else f"   {info}"))
print(f"\n{len(res) - len(bad)}/{len(res)} verificari trecute")
app.modified = False
app.destroy()
sys.exit(1 if bad else 0)
