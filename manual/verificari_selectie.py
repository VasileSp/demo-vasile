"""Verificari: selectia la Rotire / Rotire-copiere / Translatie / Oglindire - click pe profil = tot conturul legat,
Ctrl+click = un element, al doilea click = scoate conturul; apoi rotirea muta tot profilul.
Rulare invizibila: python manual/verificari_selectie.py"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent as _ME
for n in ("askyesno", "askyesnocancel", "askokcancel", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, n, lambda *a, **k: True)
a = dm.App(); a.confirm_discard = lambda *x, **k: True; a.attributes("-alpha", 0.0); a.update()
ok = [0, 0]


def chk(name, cond, info=""):
    ok[0 if cond else 1] += 1; print(("OK  " if cond else "FAIL"), name, info)


def clk(x, y, key=None):
    px, py = a.ax.transData.transform((x, y))
    for n_, kw in (("motion_notify_event", {}), ("button_press_event", {"button": 1}),
                   ("button_release_event", {"button": 1})):
        a.canvas.callbacks.process(n_, _ME(n_, a.canvas, px, py, key=key, **kw))
    a.update()


def setup():
    a.modified = False; a.new_drawing(); msp = a.doc.modelspace()
    for p, q in (((0, 0), (40, 0)), ((40, 0), (40, 20)), ((40, 20), (0, 20)), ((0, 20), (0, 0))):
        msp.add_line(p, q)
    msp.add_circle((20, 10), 4)
    msp.add_lwpolyline([(60, 0), (80, 0), (80, 20), (60, 20)], close=True)
    a.collect_geometry(); a.render()
    a.ax.set_xlim(-20, 100); a.ax.set_ylim(-20, 40); a.canvas.draw(); a.update()


for m in ("rotate", "rotcopy", "move", "mirror"):
    setup(); a.mode.set(m); a.on_mode(); a.update()
    clk(20, 0.1)
    chk(f"{m}: click pe o latura = tot dreptunghiul (4 linii)", len(a.sel) == 4
        and all(e.dxftype() == "LINE" for e in a.sel), [e.dxftype() for e in a.sel])
    clk(24, 10)
    chk(f"{m}: click pe gaura = se adauga gaura", len(a.sel) == 5, len(a.sel))
    clk(20, 0.1)
    chk(f"{m}: al doilea click pe dreptunghi = il scoate", len(a.sel) == 1, len(a.sel))
    clk(40.1, 10, key="control")
    chk(f"{m}: Ctrl+click = un singur element", len(a.sel) == 2, len(a.sel))
    a.cancel_pick()
setup(); a.mode.set("rotate"); a.on_mode(); a.update()
clk(20, 0.1); clk(24, 10)
a.finish_selection(); a.update()
if getattr(a, "rot_dialog", None) is not None:
    a.rot_dialog.destroy()
a.do_rotate((0, 0), 90, 1, {0})
L = sorted((round(e.dxf.start.x, 6), round(e.dxf.start.y, 6)) for e in a.doc.modelspace() if e.dxftype() == "LINE")
c = [e for e in a.doc.modelspace() if e.dxftype() == "CIRCLE"][0]
chk("Rotire 90° in jurul 0;0: dreptunghiul si gaura s-au rotit, profilul din dreapta nu",
    L == [(-20.0, 0.0), (-20.0, 40.0), (0.0, 0.0), (0.0, 40.0)] and tuple(round(v, 6) for v in c.dxf.center)[:2] == (-10, 20)
    and any(tuple(e.get_points("xy"))[0] == (60, 0) for e in a.doc.modelspace() if e.dxftype() == "LWPOLYLINE"), (L, c.dxf.center))
print("TOTAL", ok, "corecte" if not ok[1] else "GRESITE")
a.destroy()
sys.exit(1 if ok[1] else 0)
