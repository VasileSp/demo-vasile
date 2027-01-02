"""Verificari: Copie rotita (profil -> punct de rotatie -> copia urmareste mouse-ul, click sau unghi tastat).
Rulare invizibila: python manual/verificari_copie_rotita.py [captura.png]"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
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


def new():
    a.modified = False
    a.new_drawing()
    return a.doc.modelspace()


def show():
    a.collect_geometry()
    a.render()
    a.ax.set_xlim(-120, 120)
    a.ax.set_ylim(-70, 70)
    a.canvas.draw()
    a.update()


def mv(x, y):
    px, py = a.ax.transData.transform((x, y))
    a.canvas.callbacks.process("motion_notify_event", MouseEvent("motion_notify_event", a.canvas, px, py))
    a._motion_flush()


def clk(x, y, button=1):
    mv(x, y)
    px, py = a.ax.transData.transform((x, y))
    for n_ in ("button_press_event", "button_release_event"):
        a.canvas.callbacks.process(n_, MouseEvent(n_, a.canvas, px, py, button=button))
    a.update()


def tool(m):
    a.mode.set(m)
    a.on_mode()
    a.update()


def typ(t):
    """Tastare in campul din zona de valori + Enter."""
    a.di.sync()
    a.di.fields[0]["var"].set(t)
    a.di.commit()
    a.update()


def pol(r, g):
    return r * math.cos(math.radians(g)), r * math.sin(math.radians(g))


def near(p, q, t=1e-9):
    return math.dist((p[0], p[1]), q) < t


def dashed():
    """Numarul de puncte al previzualizarii."""
    return len(a._preview.get_xdata())


# 1. cerc in afara centrului: fazele, previzualizarea, click
msp = new()
C = msp.add_circle((40, 0), 6)
msp.add_circle((0, 0), 10)
show()
tool("rotang")
clk(46, 0)
chk("profilul ales", a.sel == [C], a.sel)
clk(80, 50, button=3)
chk("click dreapta = selectia gata, se cere punctul", a.xphase == "center" and a.di.kind == "xy", (a.xphase, a.di.kind))
clk(0.5, 0.4)
chk("punctul de rotatie agatat in centru", a.xphase == "angle" and a.ra["c"] == (0, 0) and a.di.kind == "rot", a.ra)
mv(*pol(40, 30))
chk("unghiul langa cursor", a._ang_lbl.get_visible() and a._ang_lbl.get_text() == "∠ 30°", a._ang_lbl.get_text())
chk("unghiul in campul de jos", a.di.fields[0]["var"].get() == "30", a.di.fields[0]["var"].get())
xs, ys = a._preview.get_data()
i = list(xs).index(next(v for v in xs if math.isnan(v)))
m_ = (sum(xs[:i - 1]) / (i - 1), sum(ys[:i - 1]) / (i - 1))
chk("conturul provizoriu e la 30 de grade", near(m_, pol(40, 30), 0.2), m_)
mv(*pol(60, -50))
chk("sub axa: 310 si -50", a._ang_lbl.get_text() == "∠ 310°  (-50°)", a._ang_lbl.get_text())
if len(sys.argv) > 1:
    a.ax.figure.savefig(sys.argv[1])
n = len(msp)
clk(*pol(55, 30))
chk("click = copia la 30, originalul pe loc", len(msp) == n + 1 and near(msp[-1].dxf.center, pol(40, 30))
    and near(C.dxf.center, (40, 0)), msp[-1].dxf.center)
chk("ramane activ pentru alta copie", a.xphase == "angle" and a.ra is not None)
typ("45")
chk("45 tastat = fata de original, nu de ultima copie", near(msp[-1].dxf.center, pol(40, 45)), msp[-1].dxf.center)
typ("-30")
chk("-30 = sens invers", near(msp[-1].dxf.center, pol(40, -30)), msp[-1].dxf.center)
typ("360/7")
chk("360/7 = valoare exacta", near(msp[-1].dxf.center, pol(40, 360 / 7)), msp[-1].dxf.center)
typ("22,5")
chk("zecimale cu virgula", near(msp[-1].dxf.center, pol(40, 22.5)), msp[-1].dxf.center)
n = len(msp)
typ("0")
typ("360")
typ("abc")
chk("0, 360 si text gresit: nicio copie", len(msp) == n and a.ra is not None, len(msp) - n)
a.undo_dim()
chk("Ctrl+Z scoate doar ultima copie", len(msp) == n - 1)
a.di.fields[0]["var"].set("75")
mv(*pol(50, 10))
chk("valoarea tastata tine copia la 75 cand se misca mouse-ul", a._ang_lbl.get_text() == "∠ 75°", a._ang_lbl.get_text())
clk(*pol(50, 10))
chk("click cu 75 fixat = 75", near(msp[-1].dxf.center, pol(40, 75)), msp[-1].dxf.center)
mv(*pol(50, 120))
chk("dupa click mouse-ul da din nou unghiul", a._ang_lbl.get_text() == "∠ 120°", a._ang_lbl.get_text())
a.cancel_pick()
chk("Esc = gata: fara eticheta, fara contur provizoriu", a.ra is None and not a._ang_lbl.get_visible() and not dashed()
    and a.xphase == "select" and not a.sel)

# 2. punct agatat = unghi exact; Orto = din 90 in 90
msp = new()
C = msp.add_circle((40, 0), 6)
msp.add_point((31, 17))
show()
C and a.sel.append(C)
tool("rotang")
chk("profilul selectat inainte de buton: se cere direct punctul", a.xphase == "center" and a.sel == [C], a.xphase)
a.di.fields[0]["var"].set("0")
a.di.fields[1]["var"].set("0")
a.di.commit()
chk("punctul de rotatie tastat X, Y", a.ra is not None and a.ra["c"] == (0, 0), a.ra)
clk(31.3, 17.2)
chk("punct agatat: unghiul exact", near(msp[-1].dxf.center, pol(40, math.degrees(math.atan2(17, 31)))), msp[-1].dxf.center)
a.ortho.set(True)
clk(*pol(50, 100))
a.ortho.set(False)
chk("Orto: 100 devine 90", near(msp[-1].dxf.center, (0, 40)), msp[-1].dxf.center)
a.di.sync()
a.di.commit()
chk("Enter fara valoare = gata", a.ra is None and a.xphase == "select")

# 3. contur legat din linii + arc, punct de rotatie pe contur, arie si forma pastrate
msp = new()
msp.add_line((20, 0), (60, 0))
msp.add_arc((60, 10), 10, -90, 90)
msp.add_line((60, 20), (20, 20))
msp.add_line((20, 20), (20, 0))
show()
tool("rotang")
clk(40, 0)
a.finish_selection()
n = len(msp)
clk(20, 0)
typ("37")
R = list(msp)[n:]
g0 = dm.profile_props(list(msp)[:n])
g1 = dm.profile_props(R)
chk("tot conturul legat e copiat (3 linii + arc)", sorted(e.dxftype() for e in R) == ["ARC", "LINE", "LINE", "LINE"], R)
chk("copia e inchisa si are aceeasi arie", g1["closed"] and g0["area_net"] > 900
    and abs(g0["area_net"] - g1["area_net"]) < 1e-7, (g0["area_net"], g1["area_net"], g1["closed"]))
arc = next(e for e in R if e.dxftype() == "ARC")
chk("arcul rotit: centru si unghiuri", near(arc.dxf.center, tuple(u + v for u, v in zip((20, 0), (
    40 * math.cos(math.radians(37)) - 10 * math.sin(math.radians(37)),
    40 * math.sin(math.radians(37)) + 10 * math.cos(math.radians(37)))))) and abs(arc.dxf.start_angle - 307) < 1e-9,
    (arc.dxf.center, arc.dxf.start_angle))

# 4. polilinie cu bulge, gaura in ea, T = tot; punct in mijlocul profilului (fara directie de referinta)
msp = new()
msp.add_lwpolyline([(-30, -10, 0, 0, 0), (30, -10, 0, 0, 1), (30, 10, 0, 0, 0), (-30, 10, 0, 0, 1)], close=True,
                   format="xyseb")
msp.add_circle((30, 0), 4)
show()
tool("rotang")
a.cmd.set("T")
a.on_input()
chk("T = tot desenul", len(a.sel) == 2 and a.xphase == "center", (len(a.sel), a.xphase))
clk(0, 0)
mv(*pol(50, 60))
chk("punctul in mijlocul profilului: unghiul fata de axa X", a._ang_lbl.get_text() == "∠ 60°", a._ang_lbl.get_text())
typ("60")
chk("polilinia si gaura rotite impreuna", near(msp[-1].dxf.center, pol(30, 60)) and len(msp) == 4
    and msp[-2].dxftype() == "LWPOLYLINE" and msp[-2].closed and abs(msp[-2][1][4] - 1) < 1e-9, list(msp))

# 5. constrangeri si puncte fixe: originalul nu se misca, copia e independenta
msp = new()
L1 = msp.add_line((20, 0), (60, 0))
L2 = msp.add_line((20, 15), (60, 15))
msp.add_line((60, 0), (60, 15))
msp.add_line((20, 0), (20, 15))
show()
res_ = a.cstr_add("par", (L1, 0), (L2, 0)) if hasattr(a, "cstr_add") else None
a.update()
n_c = len(dm.cstr_all(a.doc))
E0 = [e for e in msp if e.dxftype() == "LINE"]
P0 = sorted(tuple(round(v, 6) for v in (*e.dxf.start, *e.dxf.end)) for e in E0)
tool("rotang")
a.sel = list(E0)
a.finish_selection()
n = len(msp)
clk(0, 0)
typ("30")
a.update()
P1 = sorted(tuple(round(v, 6) for v in (*e.dxf.start, *e.dxf.end)) for e in list(msp)[:n])
chk("originalul cu constrangeri ramane pe loc", P0 == P1 and len(msp) == n + 4, (P0, P1, len(msp)))
C_ = dm.cstr_all(a.doc)
uid = lambda e: dm.cstr_uid(e, create=False)
U = [uid(e) for e in msp if uid(e)]
chk("constrangerile copiei sunt ale ei (identificatori diferiti)", n_c == 1 and len(C_) == 2 and len(set(U)) == len(U), (n_c, len(C_), U))

# 6. desen R12 (POLYLINE) si alt desen deschis in timpul comenzii
import ezdxf
d12 = ezdxf.new("R12")
d12.modelspace().add_polyline2d([(20, 0), (50, 0), (50, 20), (20, 20)], close=True)
tmp = os.path.join(os.environ.get("TEMP", "."), "_copie_rotita_r12.dxf")
d12.saveas(tmp)
a.load_file(tmp)
show()
msp = a.doc.modelspace()
tool("rotang")
clk(35, 0)
a.finish_selection()
clk(0, 0)
typ("90")
pts = [tuple(round(c, 6) + 0.0 for c in (p.x, p.y)) for p in (v.dxf.location for v in list(msp)[-1].vertices)]
chk("POLYLINE din R12", pts == [(0, 20), (0, 50), (-20, 50), (-20, 20)], pts)
a.load_file(tmp)
chk("alt desen deschis: comanda o ia de la inceput", a.ra is None and not a.sel and a.xphase == "select")
os.remove(tmp)
a.di.sync()
tool("rotate")
chk("Rotire foloseste mai departe campul ei", a.di.kind == "gen", a.di.kind)

# 7. bara incape
bar = a.tool_bar
w_ = max(c.winfo_reqwidth() for c in bar.winfo_children())
chk(f"randurile barei incap in 1500 px (cel mai lat: {w_})", w_ <= 1500, [c.winfo_reqwidth() for c in bar.winfo_children()])
a.modified = False
a.destroy()
print(f"\n{ok[0]} corecte, {ok[1]} gresite")
sys.exit(1 if ok[1] else 0)
