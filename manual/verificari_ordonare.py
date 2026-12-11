"""Verificari fara ecran: Ordonare cote (butonul din antet) si inaltimea implicita a textului cotelor.
Rulare: python manual/verificari_ordonare.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: False)
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()

# ---- randurile (functia de modul)
chk("dim_tiers: cote care nu se ating -> acelasi rand", dm.dim_tiers([(0, 10), (20, 30)], 1) == [0, 0])
chk("dim_tiers: cota lunga peste cele scurte -> randul 2", dm.dim_tiers([(0, 100), (0, 30), (40, 60)], 1) == [1, 0, 0])
chk("dim_tiers: suprapuse -> randuri diferite, cea scurta langa piesa",
    dm.dim_tiers([(0, 50), (10, 30)], 1) == [1, 0])

# ---- textul cotelor
app.modified = False
app.new_drawing()
chk("desen nou: text cote 5 mm", app.txt_h.get() == "5", app.txt_h.get())

# ---- ordonarea pe placa demonstrativa
app.demo_dim_arrange()
msp = app.doc.modelspace()
dims = list(msp.query("DIMENSION"))
chk("demo: 5 cote", len(dims) == 5, len(dims))
vals0 = sorted(round(d.get_measurement(), 6) for d in dims)
h = float(dims[0].override().get("dimtxt"))
chk("cotele noi au textul 5 mm", abs(h - 5) < 1e-9, h)
n = app.arrange_dims()
chk("ordonare: 5 cote mutate", n == 5, n)
dims = list(msp.query("DIMENSION"))
vals1 = sorted(round(d.get_measurement(), 6) for d in dims)
chk("valorile cotelor neschimbate", vals0 == vals1, (vals0, vals1))


def by(m, ang):
    for d in dims:
        if abs(round(d.get_measurement(), 6) - m) < 1e-6 and abs((d.dxf.get("angle", 0) or 0) - ang) < 1e-6:
            return d
    return None


top100 = by(100, 0)
top30 = [d for d in dims if abs(d.get_measurement() - 30) < 1e-6 and d.dxf.defpoint.y > 25]
bot30 = [d for d in dims if abs(d.get_measurement() - 30) < 1e-6 and d.dxf.defpoint.y < 25]
v50 = by(50, 90)
v25 = by(25, 90)
F, S = dm.DIM_ARR_FIRST * h, dm.DIM_ARR_STEP * h
chk("cota 30 de sus: primul rand (Y = 50 + 15)", top30 and abs(top30[0].dxf.defpoint.y - (50 + F)) < 1e-6,
    top30 and top30[0].dxf.defpoint.y)
chk("cota 100 de sus: al doilea rand (Y = 50 + 15 + 15)", top100 and abs(top100.dxf.defpoint.y - (50 + F + S)) < 1e-6,
    top100 and top100.dxf.defpoint.y)
chk("cota 30 de jos: sub piesa (Y = -15)", bot30 and abs(bot30[0].dxf.defpoint.y + F) < 1e-6,
    bot30 and bot30[0].dxf.defpoint.y)
chk("cota 50 verticala: in dreapta (X = 115)", v50 and abs(v50.dxf.defpoint.x - (100 + F)) < 1e-6,
    v50 and v50.dxf.defpoint.x)
chk("cota 25 verticala: in stanga (X = -15)", v25 and abs(v25.dxf.defpoint.x + F) < 1e-6, v25 and v25.dxf.defpoint.x)
chk("a doua ordonare: nimic de mutat", app.arrange_dims() == 0)
app.undo_dim()
dims = list(msp.query("DIMENSION"))
chk("Ctrl+Z: cotele revin (cota 100 la Y = 53)", any(abs(d.get_measurement() - 100) < 1e-6
                                                     and abs(d.dxf.defpoint.y - 53) < 1e-6 for d in dims))

# ---- doar cotele selectate
d100 = [d for d in dims if abs(d.get_measurement() - 100) < 1e-6][0]
app.sel = [d100]
n = app.arrange_dims()
dims = list(msp.query("DIMENSION"))
chk("cu selectie: doar cota selectata mutata", n == 1, n)
chk("cota 100 singura pe randul 1 (Y = 65)", any(abs(d.get_measurement() - 100) < 1e-6
                                                 and abs(d.dxf.defpoint.y - (50 + F)) < 1e-6 for d in dims))
chk("cota 30 de sus a ramas pe loc (Y = 56)", any(abs(d.get_measurement() - 30) < 1e-6
                                                  and abs(d.dxf.defpoint.y - 56) < 1e-6 for d in dims))
app.sel = []

# ---- cota aliniata pe latura inclinata
app.new_drawing()
msp = app.doc.modelspace()
for a, b in (((0, 0), (60, 0)), ((60, 0), (30, 40)), ((30, 40), (0, 0))):
    msp.add_line(a, b)
app.create_linear("aligned", (60, 0), (30, 40), (44, 19))     # in interiorul triunghiului
d = list(msp.query("DIMENSION"))[0]
app.arrange_dims()
d = list(msp.query("DIMENSION"))[0]
p = d.dxf.defpoint
dist = (p.x * 4 + p.y * 3 - 240) / 5                           # distanta (cu semn) fata de latura 4x + 3y = 240
from shapely.geometry import Polygon, Point
tri = Polygon([(0, 0), (60, 0), (30, 40)])
chk("cota aliniata: valoarea 50 neschimbata", abs(round(d.get_measurement(), 6) - 50) < 1e-6, d.get_measurement())
chk("cota aliniata: linia de cota in afara piesei, la 3 x textul de ea",
    abs(tri.distance(Point(p.x, p.y)) - 3 * 5) < 1e-6, (p.x, p.y, tri.distance(Point(p.x, p.y))))

app.destroy()
ok = sum(r[0] for r in res)
for r in res:
    print(("OK  " if r[0] else "GRESIT ") + r[1] + ("" if r[0] else f"   -> {r[2]}"))
print(f"\nverificari_ordonare: {ok}/{len(res)} corecte")
sys.exit(0 if ok == len(res) else 1)
