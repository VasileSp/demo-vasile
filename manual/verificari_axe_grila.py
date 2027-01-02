"""Verificari: grila oprita la pornire; axele X / Y pe tot ecranul la orice zoom, alese cu click oriunde pe ele.
Rulare invizibila: python manual/verificari_axe_grila.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
import numpy as np
from matplotlib.backend_bases import MouseEvent

for _n in ("askyesno", "askyesnocancel", "askokcancel", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: True)
a = dm.App()
a.confirm_discard = lambda *x, **k: True
a.attributes("-alpha", 0.0)
a.geometry("1600x950+0+0")
a.update()
ok = [0, 0]


def chk(name, cond, info=""):
    ok[0 if cond else 1] += 1
    print(("OK  " if cond else "FAIL"), name, "" if cond else info)


def view(x0, x1, y0, y1):
    a.ax.set_xlim(x0, x1)
    a.ax.set_ylim(y0, y1)
    a.canvas.draw()
    a.update()


def red():
    """(latimea acoperita de axa X, inaltimea acoperita de axa Y) in imaginea de pe ecran, 0..1."""
    a.canvas.draw()
    im = np.asarray(a.canvas.buffer_rgba()).astype(int)
    m = (im[..., 0] > 190) & (im[..., 1] < 140) & (im[..., 2] < 140)
    H, W = m.shape
    px, py = a.ax.transData.transform((0, 0))
    r, c = int(round(H - py)), int(round(px))
    out = []
    for band, n in ((m[max(r - 2, 0):r + 3].any(axis=0) if 0 <= r < H else None, W),
                    (m[:, max(c - 2, 0):c + 3].any(axis=1) if 0 <= c < W else None, H)):
        i = np.nonzero(band)[0] if band is not None else []
        out.append((i[-1] - i[0] + 1) / n if len(i) else 0.0)
    return out


def clk(x, y):
    px, py = a.ax.transData.transform((x, y))
    for n_ in ("motion_notify_event", "button_press_event", "button_release_event"):
        a.canvas.callbacks.process(n_, MouseEvent(n_, a.canvas, px, py, button=1))
    a.update()


a.modified = False
a.new_drawing()
chk("grila e oprita la pornire", not a.grid_on.get() and not a._grid_art and a._grid_s is None)
a.event_generate("<F7>") if a.focus_get() else (a.grid_on.set(True), a.update_grid())
a.update()
if not a.grid_on.get():
    a.grid_on.set(True)
    a.update_grid()
chk("grila se poate porni", a.grid_on.get() and a._grid_s)
a.grid_on.set(False)
a.update_grid()

msp = a.doc.modelspace()
msp.add_lwpolyline([(20, 10), (100, 10), (100, 50), (20, 50)], close=True)
a.collect_geometry()
a.render(keep_view=False)
a.show_axes.set(True)
a.toggle_axes()
w, h = red()
chk("la bifare: axele tin cat tot ecranul", w > 0.97 and h > 0.97, (w, h))
L0 = max(e.dxf.start.distance(e.dxf.end) for e in a.axes_ents())
for name, v in (("micsorat de 20 de ori", (-2000, 2000, -1100, 1100)), ("marit", (-6, 12, -5, 5)),
                ("deplasat", (-900, 100, -60, 500))):
    view(*v)
    w, h = red()
    chk(f"{name}: tot de la margine la margine", w > 0.97 and h > 0.97, (w, h))
chk("liniile din fisier raman putin mai lungi decat desenul", len(a.axes_ents()) == 2 and
    L0 == max(e.dxf.start.distance(e.dxf.end) for e in a.axes_ents()) and L0 < 250, L0)
view(-2000, 2000, -1100, 1100)
e = a.pick_entity(1500, 3)
chk("click pe axa departe de desen = axa X", e is not None and dm.main_axis(e) == "x", e)
a.mode.set("offset")
a.on_mode()
a.cmd.set("25")
a.on_input()
clk(1500, 1)
n = [e for e in msp if e.dxftype() == "LINE" and dm.is_profile_entity(e)]
chk("Offset 25 cu click departe pe axa X", len(n) == 1 and abs(abs(n[0].dxf.start.y) - 25) < 1e-9, n)
a.mode.set("")
a.on_mode()

# agatare: intersectia axei cu un element adaugat mult in afara desenului; niciun capat de axa in mijlocul liniei
msp.add_line((700, -50), (700, 50))
a.collect_geometry()
P = {(round(x, 6), round(y, 6)): k for (x, y), k in zip(a.snap_pts, a.snap_kinds)}
chk("intersectia cu axa X la 700;0", (700.0, 0.0) in P, sorted(P)[:5])
ends = [(round(p.x, 6), round(p.y, 6)) for e in a.axes_ents() for p in (e.dxf.start, e.dxf.end)]
chk("nicio agatare pe capetele axelor", not any(q in P for q in ends) and max(abs(c) for q in P for c in q) <= 700, ends)
a.doc.saveas(os.path.join(os.environ.get("TEMP", "."), "_axe.dxf"))
d = dm.read_dxf(os.path.join(os.environ.get("TEMP", "."), "_axe.dxf"))
os.remove(os.path.join(os.environ.get("TEMP", "."), "_axe.dxf"))
chk("DXF salvat: 2 axe pe stratul AXE", sum(1 for e in d.modelspace() if dm.main_axis(e)) == 2)
c = msp.add_line((5, 7), (60, 7), dxfattribs={"layer": dm.AXES_LAYER})
chk("alta linie de pe stratul AXE nu se intinde", dm.main_axis(c) is None)
msp.delete_entity(c)
a.show_axes.set(False)
a.toggle_axes()
view(-50, 150, -50, 70)
K = [x for x in a.ax.get_children() if isinstance(x, dm.Line2D) and x.get_color() == "#e00000"]
chk("debifat: axele dispar", not a.axes_ents() and not K, K)
a.modified = False
a.destroy()
print(f"\n{ok[0]} corecte, {ok[1]} gresite")
sys.exit(1 if ok[1] else 0)
