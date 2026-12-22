"""Verificari fara ecran: partea offsetului la profile deschise (mouse, caseta, -5) si inchiderea profilului dupa
Racordare / Tesire (o singura polilinie inchisa, si cu varf dublat in colt).
Rulare: python manual/verificari_colturi_offset.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DXF_NO_SYNC"] = "1"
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
    res.append(bool(cond))
    print(("OK   " if cond else "PICAT ") + name + ("" if cond else f"   -> {info}"), flush=True)


app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()
TMP = tempfile.mkdtemp()


def load(fill, ver="R2000"):
    d = ezdxf.new(ver)
    fill(d.modelspace())
    f = os.path.join(TMP, "t.dxf")
    d.saveas(f)
    app.modified = False
    app.load_file(f)
    app.update()
    app.ax.set_xlim(-60, 160)
    app.ax.set_ylim(-60, 110)
    app.canvas.draw()
    app.update()


def ev(kind, x, y, button=None):
    px, py = app.ax.transData.transform((x, y))
    app.canvas.callbacks.process(kind, MouseEvent(kind, app.canvas, px, py, button=button))


def click(x, y):
    ev("motion_notify_event", x, y)
    ev("button_press_event", x, y, 1)
    ev("button_release_event", x, y, 1)
    app.update()


def mode(m):
    app.mode.set(m)
    app.on_mode()


def typ(t):
    app.cmd.set(t)
    app.on_input()


def ents():
    return [e for e in app.doc.modelspace() if dm.is_profile_entity(e)]


def bbox_new(old):
    P = [q for e in ents() if id(e) not in old for q in dm.ent_prims(e)]
    return tuple(round(v, 6) for v in dm.prims_bbox(P)) if P else None


R = [(0, 0), (100, 0), (100, 60), (0, 60)]
open_l = lambda m: m.add_lwpolyline([(0, 0), (100, 0), (100, 60)])
lines_l = lambda m: (m.add_line((0, 0), (100, 0)), m.add_line((100, 0), (100, 60)))
OUT, IN = (0, -5, 105, 60), (0, 5, 95, 60)

# ------------------------------------------------ offset
for nm, fill in (("polilinie", open_l), ("linii", lines_l)):
    for y, want, part in ((1.5, IN, "interior"), (-1.5, OUT, "exterior")):
        load(fill); mode("offset"); old = {id(e) for e in ents()}
        typ("5"); click(50, y)
        chk(f"L deschis ({nm}), 5 + click pe partea {part}", bbox_new(old) == want, bbox_new(old))
        load(fill); mode("offset"); old = {id(e) for e in ents()}
        click(50, y); app.off_box.dist.set("5"); app.off_box.apply(); app.update()
        chk(f"L deschis ({nm}), caseta: click pe partea {part}", bbox_new(old) == want, bbox_new(old))
load(open_l); mode("offset"); old = {id(e) for e in ents()}
typ("-5"); click(50, -1.5)
chk("L deschis: -5 ramane spre interior indiferent de mouse", bbox_new(old) == IN, bbox_new(old))
load(open_l); mode("offset"); old = {id(e) for e in ents()}
click(50, 0); app.off_box.dist.set("5"); click(50, 30)
chk("caseta deschisa: click in partea cealalta schimba partea, caseta ramane", app.off_box.visible
    and app.off_box.side() == "-" and not bbox_new(old))
app.off_box.apply()
chk("... si copia iese pe partea aleasa", bbox_new(old) == IN, bbox_new(old))
load(open_l); mode("offset"); old = {id(e) for e in ents()}
click(50, 0); app.off_box.set_side("+"); app.off_box.dist.set("-5"); app.off_box.apply()
chk("caseta: distanta -5 = partea opusa", bbox_new(old) == IN, bbox_new(old))
load(open_l); mode("offset"); old = {id(e) for e in ents()}
click(50, 1.5); app.off_box.set_side("+"); app.off_box.dist.set("5"); app.off_box.apply()
chk("caseta: butonul are prioritate fata de mouse", bbox_new(old) == OUT, bbox_new(old))
load(lambda m: m.add_lwpolyline(R, close=True)); mode("offset"); app.off_side = "+"; old = {id(e) for e in ents()}
typ("5"); click(50, 1.5)
chk("contur inchis: 5 = tot exterior", bbox_new(old) == (-5, -5, 105, 65), bbox_new(old))
load(lambda m: (m.add_lwpolyline([(0, 0), (100, 0), (100, 60)]), m.add_lwpolyline(
    [(20, 70), (60, 70), (60, 100), (20, 100)], close=True))); mode("offset"); app.off_side = "+"
click(50, 1.5); app.off_box.dist.set("5"); app.off_box.apply(); old = {id(e) for e in ents()}
click(40, 71.5); app.off_box.dist.set("5"); app.off_box.apply()
chk("dupa un profil deschis, conturul inchis porneste tot pe Exterior", bbox_new(old) == (15, 65, 65, 105), bbox_new(old))
load(lambda m: m.add_arc((50, 0), 40, 0, 180)); mode("offset"); old = {id(e) for e in ents()}
typ("5"); click(50, 38.5)
chk("arc, 5 + click spre centru -> R35", any(abs(e.dxf.radius - 35) < 1e-9 for e in ents() if id(e) not in old))
S = [(0, 0), (40, 0), (40, 30), (100, 30)]
for y, want in ((1.5, (0, 5, 100, 35)), (-1.5, (0, -5, 100, 25))):
    load(lambda m: m.add_lwpolyline(S)); mode("offset"); old = {id(e) for e in ents()}
    typ("5"); click(20, y)
    chk(f"profil in Z, click la y = {y:g}", bbox_new(old) == want, bbox_new(old))


# ------------------------------------------------ racordare / tesire
def lines(n, at=lambda i: {}):
    return lambda m: [m.add_line(R[i], R[(i + 1) % 4], dxfattribs=at(i)) for i in range(n)]


CORN = [((50, 0), (100, 30)), ((100, 30), (50, 60)), ((50, 60), (0, 30)), ((0, 30), (50, 0))]
kinds = {"linii": (lines(4), "R2000"), "LWPOLYLINE": (lambda m: m.add_lwpolyline(R, close=True), "R2000"),
         "LWPOLYLINE inchisa prin varf": (lambda m: m.add_lwpolyline(R + [R[0]]), "R2000"),
         "varf dublat in colt": (lambda m: m.add_lwpolyline(R[:2] + [R[1]] + R[2:], close=True), "R2000"),
         "POLYLINE R12": (lambda m: m.add_polyline2d(R, close=True), "R12")}


def closed_one():
    E = ents()
    ok = len(E) == 1 and E[0].dxftype() in ("LWPOLYLINE", "POLYLINE") and (
        E[0].closed if E[0].dxftype() == "LWPOLYLINE" else E[0].is_closed)
    p = dm.profile_props(E)
    return ok and p["closed"] and p["free"] == 0, p["area_net"]


for nm, (fill, ver) in kinds.items():
    load(fill, ver); mode("fillet")
    good = []
    for k, V in enumerate(R):
        click(*V); typ("5")
        ok, A = closed_one()
        good.append(ok and abs(A - (6000 - (k + 1) * 25 * (1 - math.pi / 4))) < 1e-6)
    chk(f"Racordare 4 colturi ({nm}): o polilinie inchisa, aria exacta", all(good), good)
    app.undo_dim()
    chk(f"... Ctrl+Z scoate ultima racordare ({nm})", abs(dm.profile_props(ents())["area_net"]
                                                          - (6000 - 75 * (1 - math.pi / 4))) < 1e-6)
    load(fill, ver); mode("chamfer"); typ("5")
    good = []
    for k, (a, b) in enumerate(CORN):
        click(*a); click(*b)
        ok, A = closed_one()
        good.append(ok and abs(A - (6000 - (k + 1) * 12.5)) < 1e-6)
    chk(f"Tesire 4 colturi ({nm}): o polilinie inchisa, aria exacta", all(good), good)

load(lambda m: m.add_lwpolyline(R)); mode("chamfer"); typ("5"); click(*CORN[0][0]); click(*CORN[0][1])
E = ents()
chk("Tesire pe polilinie deschisa: ramane O polilinie deschisa", len(E) == 1 and not E[0].closed and len(E[0]) == 5, E)
load(lines(3)); mode("chamfer"); typ("5"); click(*CORN[0][0]); click(*CORN[0][1])
chk("Tesire pe linii deschise: raman linii separate", [e.dxftype() for e in ents()] == ["LINE"] * 4)
load(lines(4, lambda i: {"color": 1 + i % 2})); mode("chamfer"); typ("5"); click(*CORN[0][0]); click(*CORN[0][1])
chk("Linii de culori diferite: nu se contopesc, conturul e inchis", len(ents()) == 5
    and dm.profile_props(ents())["closed"] and {e.dxf.color for e in ents()} == {1, 2})
load(lambda m: (lines(4)(m), m.add_circle((50, 30), 10), m.add_line((100, 60), (100, 60)))); mode("fillet")
click(100, 60); typ("5")
chk("Linie de lungime zero in colt: dispare; gaura ramane", sorted(e.dxftype() for e in ents()) == ["CIRCLE", "LWPOLYLINE"]
    and dm.profile_props(ents())["closed"], ents())
app.modified = False
app.destroy()
print(f"\n{sum(res)}/{len(res)} corecte")
sys.exit(0 if all(res) else 1)
