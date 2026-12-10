"""Verificari fara ecran: profil cu varf dublat (inchis, 0 capete libere), Inchidere profil fara puncte de
separare, Offset fata de axe (o paralela si simetric).
Rulare: python manual/verificari_profil.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import ezdxf
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: False)
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


def demo_doc(path):
    """Jumatatea de sus = polilinie deschisa cu un varf dublat in mijloc; jumatatea de jos = linii + arc."""
    d = ezdxf.new("R2000")
    m = d.modelspace()
    m.add_lwpolyline([(100, 0, 0), (100, 40, 0), (50, 40, 0), (50, 40, 0), (0, 40, 0), (0, 0, 0)],
                     format="xyb", dxfattribs={"layer": "1"})
    m.add_line((0, 0), (20, 0))
    m.add_arc((50, 0), 30, 180, 360)
    m.add_line((80, 0), (100, 0))
    d.saveas(path)


tmp = os.path.join(tempfile.mkdtemp(), "profil_varf_dublat.dxf")
demo_doc(tmp)
doc = ezdxf.readfile(tmp)
prof = [e for e in doc.modelspace() if dm.is_profile_entity(e)]
p = dm.profile_props(prof)
chk("varf dublat: profilul e INCHIS, 0 capete libere", p["closed"] and p["free"] == 0,
    [(lp["closed"], lp["free"]) for lp in p["loops"]])
chk("varf dublat: aria corecta (4000 + pi*30^2/2)", p["area_net"] is not None
    and abs(p["area_net"] - (4000 + 3.141592653589793 * 450)) < 1e-6, p["area_net"])


def square(a, b):
    """Patrat 10 x 10 cu coltul din dreapta-jos la x = a (latura de jos) si x = b (latura din dreapta)."""
    return [("L", (0, 0), (a, 0)), ("L", (b, 0), (b, 10)), ("L", (b, 10), (0, 10)), ("L", (0, 10), (0, 0))]


# zgomot numeric chiar la pragul rotunjirii la 0,0001 mm (10,00004999.. / 10,00005000..): coltul NU e rupt
for a_, b_ in ((10.00005 + 1e-8, 10.00005 - 1e-8), (10.00004999999, 10.00005000001)):
    pr = square(a_, b_)
    chk(f"precizie: gol {abs(a_ - b_):.0e} mm la pragul de rotunjire -> inchis, 0 capete libere",
        not dm.open_ends(pr) and (dm.order_segments(pr) or (0, False))[1], len(dm.open_ends(pr)))
pr = square(10.0, 10.00006)
chk("precizie: gol real de 0,00006 mm -> 2 capete libere", len(dm.open_ends(pr)) == 2, len(dm.open_ends(pr)))

app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()


def ev(kind, x, y, button=None):
    px, py = app.ax.transData.transform((x, y))
    app.canvas.callbacks.process(kind, MouseEvent(kind, app.canvas, px, py, button=button))


def click(x, y):
    ev("motion_notify_event", x, y)
    ev("button_press_event", x, y, 1)
    ev("button_release_event", x, y, 1)


def view():
    app.ax.set_xlim(-80, 180)
    app.ax.set_ylim(-80, 100)
    app.canvas.draw()
    app.update()


def mode(m):
    app.mode.set(m)
    app.on_mode()


def typ(t):
    app.cmd.set(t)
    app.on_input()


app.modified = False
app.load_file(tmp)
app.modified = False
view()
mode("sepjoin")
click(50, 40.0)
msp = app.doc.modelspace()
pl = [e for e in msp if e.dxftype() == "LWPOLYLINE" and dm.is_profile_entity(e)]
rest = [e for e in msp if e.dxftype() in ("LINE", "ARC") and dm.is_profile_entity(e)]
chk("Inchidere profil fara Separare: o singura polilinie INCHISA", len(pl) == 1 and pl[0].closed and not rest,
    (len(pl), [e.dxftype() for e in rest]))
chk("Inchidere profil: fara varf dublat (7 segmente), stratul poliliniei", pl and len(pl[0]) == 7
    and pl[0].dxf.layer == "1", (len(pl[0]) if pl else None))
pp = dm.profile_props(pl)
chk("Inchidere profil: aria pastrata", abs(pp["area_net"] - (4000 + 3.141592653589793 * 450)) < 1e-6,
    pp["area_net"])
app.undo_dim()
chk("Ctrl+Z reface bucatile", len([e for e in app.doc.modelspace() if e.dxftype() in ("LINE", "ARC")]) == 3)

# ---- offset fata de axe
app.new_drawing()
app.modified = False
if not app.show_axes.get():
    app.show_axes.set(True)
    app.toggle_axes()
view()
ax = app.axes_ents()
chk("desen nou cu axe", len(ax) == 2, len(ax))
mode("offset")
typ("5")
click(30, 0.2)
L = [e for e in app.doc.modelspace() if e.dxftype() == "LINE" and dm.is_profile_entity(e)]
ys = sorted(round(e.dxf.start.y, 9) for e in L)
chk("Offset 5 pe axa X: o linie la Y = 5, pe stratul 0", ys == [5.0] and L[0].dxf.layer == "0", ys)
typ("s12")
click(0.2, 30)
L = [e for e in app.doc.modelspace() if e.dxftype() == "LINE" and dm.is_profile_entity(e)
     and abs(e.dxf.start.x - e.dxf.end.x) < 1e-9]
xs = sorted(round(e.dxf.start.x, 9) for e in L)
chk("Offset s12 pe axa Y: doua linii la X = -12 si X = 12", xs == [-12.0, 12.0], xs)
chk("axele raman pe stratul AXE (neschimbate)", len(app.axes_ents()) == 2)


# ---- cote fata de axe / linii (click-ul cade langa axa, nu pe un punct agatat)
def dim_setup():
    app.modified = False
    app.new_drawing()
    app.modified = False
    if not app.show_axes.get():
        app.show_axes.set(True)
    mode("rect")
    typ("30;20")
    typ("@40;30")
    app.remove_axes()
    app.add_axes()
    app.ax.set_xlim(-40, 120)
    app.ax.set_ylim(-30, 90)
    app.canvas.draw()
    app.update()
    app.collect_geometry()


def dim_case(m, clicks):
    dim_setup()
    mode(m)
    for c in clicks:
        click(*c)
        app.update()
    D = list(app.doc.modelspace().query("DIMENSION"))
    return [round(dm.dim_geom(d)["value"], 6) for d in D], D


app.snap.set(True)
for ortho in (False, True):
    app.ortho.set(ortho)
    o_ = " (orto)" if ortho else ""
    for m, cl, exp, txt in (("horiz", [(-0.4, 45), (30, 20), (15, -15)], 30, "click langa axa Y, apoi coltul"),
                            ("horiz", [(30, 20), (0.4, 45), (15, -15)], 30, "coltul, apoi click langa axa Y"),
                            ("vert", [(55, -0.4), (30, 20), (80, 10)], 20, "click langa axa X, apoi coltul"),
                            ("vert", [(30, 20), (55, 0.4), (80, 10)], 20, "coltul, apoi click langa axa X"),
                            ("aligned", [(30, 20), (0.4, 45), (15, -15)], 30, "aliniata: perpendiculara pe axa Y"),
                            ("horiz", [(30, 20), (70, 35.3), (50, -10)], 40, "coltul, apoi click pe latura dreapta")):
        v, _D = dim_case(m, cl)
        chk(f"cota {m} {txt}{o_} = {exp}", v == [exp], v)
app.ortho.set(False)
v, D = dim_case("horiz", [(-0.4, 45), (30, 20), (15, -15)])
app.edit_dimension(D[0], 35, "sym")
pl = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE"][0]
xs = sorted({round(p[0], 6) for p in pl.get_points()})
ax_ = [(round(e.dxf.start.x, 9), round(e.dxf.end.x, 9)) for e in app.axes_ents() if abs(e.dxf.start.x - e.dxf.end.x) < 1e-9]
chk("editare simetrica 30 -> 35 fata de axa Y: piesa se muta (X 35..75), axa ramane la X = 0",
    xs == [35.0, 75.0] and ax_ == [(0.0, 0.0)], (xs, ax_))
v, D = dim_case("horiz", [(-0.4, 45), (30, 20), (15, -15)])
v2, _ = dim_case("horiz", [(30, 20), (70, 50), (50, 70)])
chk("cota intre doua colturi (fara axe) neschimbata = 40", v2 == [40.0], v2)

app.destroy()
ok = sum(r[0] for r in res)
for r in res:
    print(("OK  " if r[0] else "GRESIT ") + r[1] + ("" if r[0] else f"   -> {r[2]}"))
print(f"\nverificari_profil: {ok}/{len(res)} corecte")
sys.exit(0 if ok == len(res) else 1)
