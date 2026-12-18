"""Verificari fara ecran: intindere / comprimare prin tragerea capatului unei cote, cu puncte fixe.
Rulare: python manual/verificari_intindere.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
import os
import sys
import tempfile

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
app.geometry("1600x950+0+0")       # desenul destul de inalt (zona de valori de jos ocupa 44 px)
app.update()
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


def ev(kind, x, y, button=None):
    px, py = app.ax.transData.transform((x, y))
    app.canvas.callbacks.process(kind, MouseEvent(kind, app.canvas, px, py, button=button))


def press(x, y):
    ev("motion_notify_event", x, y)
    ev("button_press_event", x, y, 1)


def release(x, y):
    ev("button_release_event", x, y, 1)


def wait(ms=400):
    app.after(ms, app.quit)
    app.mainloop()


def xrange_():
    P = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE" and dm.is_profile_entity(e)]
    xs = [p[0] for p in P[0].get_points()]
    return round(min(xs), 6), round(max(xs), 6)


def dimval():
    D = [e for e in app.doc.modelspace() if e.dxftype() == "DIMENSION"]
    return round(dm.dim_geom(D[0])["value"], 6)


def setup():
    app.modified = False
    app.new_drawing()
    app.modified = False
    app.ax.set_xlim(-60, 220)
    app.ax.set_ylim(-80, 120)
    app.canvas.draw()
    app.update()
    for m, pts in (("rect", ["0;0", "@100;50"]), ("horiz", ["0;0", "100;0", "50;-20"])):
        app.mode.set(m)
        app.on_mode()
        for p in pts:
            app.cmd.set(p)
            app.on_input()
    app.mode.set("dimedit")
    app.on_mode()
    app.canvas.draw()
    app.update()


app.snap.set(True)
setup()
chk("desen de proba: latime 100, cota 100", xrange_() == (0, 100) and dimval() == 100, (xrange_(), dimval()))
hit = app.dim_end_at(100, 0)
chk("capatul din dreapta al cotei este gasit", hit is not None and hit[1] == "2", hit)

# 1. tragere fara puncte fixe: capatul din dreapta la 120
press(100, 0)
ev("motion_notify_event", 120, 0)
release(120, 0)
app.update()
chk("tragere la 120: piesa intinsa spre dreapta", xrange_() == (0, 120) and dimval() == 120, (xrange_(), dimval()))
app.undo_dim()
chk("Ctrl+Z: inapoi la 100", xrange_() == (0, 100) and dimval() == 100, (xrange_(), dimval()))

# 2. punct fix pe coltul din dreapta: comprimarea la 80 muta latura stanga
app.mode.set("fixpt")
app.on_mode()
press(100, 0)
release(100, 0)
chk("punct fix pus in 100;0", dm.fixed_points(app.doc) == [(100.0, 0.0)], dm.fixed_points(app.doc))
app.mode.set("dimedit")
app.on_mode()
press(100, 0)
ev("motion_notify_event", 80, 0)
release(80, 0)
app.update()
chk("cu 100;0 fix, cota 80: se muta latura stanga (20..100)", xrange_() == (20, 100) and dimval() == 80,
    (xrange_(), dimval()))
app.undo_dim()

# 3. click, mutare (previzualizare reala dupa oprire), click
press(100, 0)
release(100, 0)
chk("click simplu: capatul urmeaza mouse-ul", app._sd is not None and app._sd["carry"])
ev("motion_notify_event", 130, 0)
wait(500)
chk("previzualizare reala la 130 (punct fix -> latura stanga)", app._sd is not None and app._sd["applied"] == 130
    and xrange_() == (-30, 100), (app._sd and app._sd["applied"], xrange_()))
press(130, 0)
release(130, 0)
chk("al doilea click: valoarea ramane 130", app._sd is None and dimval() == 130, dimval())
app.undo_dim()
chk("Ctrl+Z dupa intindere: 100", xrange_() == (0, 100) and dimval() == 100, (xrange_(), dimval()))

# 4. valoare tastata in caseta
press(100, 0)
release(100, 0)
chk("caseta arata campul Valoare", app.di.visible and app.di.kind == "v")
app.di.fields[0]["var"].set("75,5")
app.di.commit()
chk("tastat 75,5 + Enter", dimval() == 75.5 and xrange_() == (24.5, 100), (dimval(), xrange_()))
app.undo_dim()

# 5. Esc in timpul previzualizarii: nimic schimbat
press(100, 0)
release(100, 0)
ev("motion_notify_event", 140, 0)
wait(500)
app.cancel_pick()
chk("Esc: previzualizarea se anuleaza", app._sd is None and xrange_() == (0, 100) and dimval() == 100,
    (xrange_(), dimval()))

# 6. ambele colturi fixe: intinderea e refuzata, desenul ramane
app.mode.set("fixpt")
app.on_mode()
press(0, 0)
release(0, 0)
app.mode.set("dimedit")
app.on_mode()
press(100, 0)
ev("motion_notify_event", 110, 0)
release(110, 0)
app.update()
chk("doua puncte fixe pe capetele cotei: refuzat, desen neschimbat",
    xrange_() == (0, 100) and dimval() == 100 and "fix" in app.status.cget("text"), app.status.cget("text"))

# 7. punctele fixe se salveaza in DXF si se scot cu click
fn = os.path.join(tempfile.gettempdir(), "_dxfmgr_fix.dxf")
app.doc.saveas(fn)
d2 = dm.ezdxf.readfile(fn)
chk("punctele fixe salvate in DXF", sorted(dm.fixed_points(d2)) == [(0.0, 0.0), (100.0, 0.0)], dm.fixed_points(d2))
app.mode.set("fixpt")
app.on_mode()
press(0, 0)
release(0, 0)
chk("click pe un punct fix = il scoate", dm.fixed_points(app.doc) == [(100.0, 0.0)], dm.fixed_points(app.doc))
chk("punctele fixe nu sunt profil", not any(dm.is_profile_entity(e) for e in app.doc.modelspace() if dm.is_fix_point(e)))
os.remove(fn)

# 8. tutorialul ruleaza singur si da rezultatul descris
from dxf_manager import TutorialDialog, TUTORIALS
t_ = next(t for t in TUTORIALS if t[1] == "Intindere cu puncte fixe")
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
for _s, acts in t_[5]:
    for a_ in acts:
        TutorialDialog._do(td, a_)
        app.update()
chk("tutorialul Intindere: placa 30..100, cota 70, punct fix 100;0",
    xrange_() == (30, 100) and dimval() == 70 and dm.fixed_points(app.doc) == [(100.0, 0.0)],
    (xrange_(), dimval(), dm.fixed_points(app.doc)))

# 9. punctele fixe raman pe loc si la Paralel / Translatie (cazul utilizatorului: varf fix, Paralel)
app.modified = False
app.new_drawing()
app.modified = False
app.ax.set_xlim(-120, 320)
app.ax.set_ylim(-60, 160)
app.canvas.draw()
app.update()
for m, pts in (("pline", ["0;0", "240;20", "80;100", "C"]), ("line", ["0;-30", "240;-30"])):
    app.mode.set(m)
    app.on_mode()
    for p in pts:
        app.cmd.set(p)
        app.on_input()
app.mode.set("fixpt")
app.on_mode()
press(80, 100)
release(80, 100)
chk("varf fix pus in 80;100", dm.fixed_points(app.doc) == [(80.0, 100.0)], dm.fixed_points(app.doc))
app.mode.set("paral")
app.on_mode()
press(120, 10)                                  # latura de jos 0;0 - 240;20
release(120, 10)
press(120, -30)                                 # linia de referinta orizontala
release(120, -30)
app.update()
PL = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE"][0]
pts_ = [tuple(round(v, 6) for v in p[:2]) for p in PL.get_points()]
a_, b_ = pts_[0], pts_[1]
chk("Paralel: latura de jos orizontala", abs(a_[1] - b_[1]) < 1e-6, pts_)
chk("Paralel: varful fix 80;100 a ramas pe loc", (80.0, 100.0) in pts_, pts_)
chk("Paralel: punctul fix nu s-a mutat", dm.fixed_points(app.doc) == [(80.0, 100.0)], dm.fixed_points(app.doc))
if abs(a_[1] - b_[1]) < 1e-6:
    app.undo_dim()
app.mode.set("move")
app.on_mode()
app.sel = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE"]
app.do_translate(10, 0, 0)
app.update()
PL = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE"][0]
chk("Translatie a piesei cu punct fix: anulata, piesa pe loc",
    (80.0, 100.0) in [tuple(round(v, 6) for v in p[:2]) for p in PL.get_points()]
    and "punctul fix" in app.status.cget("text"), app.status.cget("text"))

bad = [r for r in res if not r[0]]
for ok, n, info in res:
    print(("OK   " if ok else "GRESIT ") + n + ("" if ok else f"   {info}"))
print(f"\n{len(res) - len(bad)}/{len(res)} verificari trecute")
app.modified = False
app.destroy()
sys.exit(1 if bad else 0)
