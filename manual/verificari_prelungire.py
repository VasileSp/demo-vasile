"""Verificari: Prelungire = traiectoria pastrata pana la primul element intalnit (un singur click);
Intersectie = doua traiectorii prelungite pana se intalnesc. Rulare invizibila: python manual/verificari_prelungire.py"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent as _ME
for n in ("askyesno", "askyesnocancel", "askokcancel", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, n, lambda *a, **k: True)
a = dm.App(); a.confirm_discard = lambda *x, **k: True; a.attributes("-alpha", 0.0); a.update()
ok = [0, 0]
msgs = []
_st = a.set_status
a.set_status = lambda t, *k, **kw: (msgs.append(t), _st(t, *k, **kw))


def chk(name, cond, info=""):
    ok[0 if cond else 1] += 1; print(("OK  " if cond else "FAIL"), name, info)


def clk(x, y):
    px, py = a.ax.transData.transform((x, y))
    for n_, kw in (("motion_notify_event", {}), ("button_press_event", {"button": 1}),
                   ("button_release_event", {"button": 1})):
        a.canvas.callbacks.process(n_, _ME(n_, a.canvas, px, py, **kw))
    a.update()


def P(r, d):
    return (r * math.cos(math.radians(d)), r * math.sin(math.radians(d)))


def new():
    a.modified = False; a.new_drawing(); return a.doc.modelspace()


def view(x0, x1, y0, y1, m):
    a.collect_geometry(); a.render(); a.ax.set_xlim(x0, x1); a.ax.set_ylim(y0, y1); a.canvas.draw()
    a.mode.set(m); a.on_mode(); a.update()


def L():
    return sorted((round(e.dxf.start.x, 6) + 0, round(e.dxf.start.y, 6) + 0, round(e.dxf.end.x, 6) + 0,
                   round(e.dxf.end.y, 6) + 0) for e in a.doc.modelspace() if e.dxftype() == "LINE")


def A():
    return sorted((round(e.dxf.start_angle, 6), round(e.dxf.end_angle, 6)) for e in a.doc.modelspace()
                  if e.dxftype() == "ARC")


m = new(); m.add_line((0, 0), (50, 0)); m.add_line((80, -20), (80, 40)); m.add_line((100, -20), (100, 40))
m.add_circle((65, 0), 3)
view(-20, 120, -30, 60, "extend")
clk(45, 0)
chk("un singur click: linia se opreste la primul element din drum (cercul, 62;0)", L()[0] == (0, 0, 62, 0), L()[0])
clk(60, 0)
chk("al doilea click: trece prin cerc pana la iesirea din el (68;0)", L()[0] == (0, 0, 68, 0), L()[0])
clk(66, 0.05)
chk("al treilea click: pana la linia verticala 80", L()[0] == (0, 0, 80, 0), L()[0])
a.undo_dim(); a.update()
chk("Ctrl+Z = un pas inapoi", L()[0] == (0, 0, 68, 0), L()[0])
m = new(); m.add_line((0, 0), (50, 0))
view(-20, 120, -30, 60, "extend"); clk(45, 0)
chk("nimic in drum = mesaj, desenul neschimbat", L() == [(0, 0, 50, 0)] and "niciun element" in msgs[-1], msgs[-1])
m = new(); m.add_arc((0, 0), 100, 60, 80); m.add_arc((0, 0), 100, 85, 120)
view(-80, 80, 40, 120, "extend"); clk(*P(100, 78))
chk("arc: continua pe cerc pana in capatul arcului vecin (golul se inchide)", A() == [(60, 85), (85, 120)], A())
m = new(); m.add_arc((0, 0), 50, 0, 60); m.add_xline((0, 48), (1, 0), dxfattribs={"layer": dm.CONS_LAYER})
view(-80, 80, -20, 80, "extend"); clk(*P(50, 58))
chk("arc pana la linia infinita de constructie (y = 48)", abs(A()[0][1] - math.degrees(math.asin(0.96))) < 1e-6, A())
m = new(); m.add_line((0, 0), (50, 0)); m.add_line((80, 10), (80, 40))
view(-20, 120, -30, 60, "extend")
clk(45, 0)
chk("Prelungire NU foloseste prelungirea altui element (linia verticala nu e in drum)",
    L() == [(0, 0, 50, 0), (80, 10, 80, 40)] and "niciun element" in msgs[-1], L())
a.mode.set("extend2"); a.on_mode(); a.update(); clk(45, 0); clk(80, 35)
chk("Intersectie: amandoua se prelungesc pana se intalnesc (80;0)", L() == [(0, 0, 80, 0), (80, 0, 80, 40)], L())
m = new(); m.add_line((0, 0), (40, 40)); m.add_line((100, 0), (70, 30))
view(-20, 120, -20, 80, "extend2"); clk(38, 38); clk(72, 28)
chk("Intersectie oblica: coltul 50;50", L() == [(0, 0, 50, 50), (50, 50, 100, 0)] or
    sorted(L()) == sorted([(0, 0, 50, 50), (100, 0, 50, 50)]), L())
print("TOTAL", ok, "corecte" if not ok[1] else "GRESITE")
a.destroy()
sys.exit(1 if ok[1] else 0)
