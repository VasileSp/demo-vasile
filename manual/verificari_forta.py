"""Verificari fara ecran: Forta de stantare (butonul din antet) pe contururi cu lungimi cunoscute.
Rulare: python manual/verificari_forta.py  (fereastra programului e transparenta, nu ocupa ecranul)."""
import math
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
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()


def click(x, y, key=None):
    px, py = app.ax.transData.transform((x, y))
    for kind in ("motion_notify_event", "button_press_event", "button_release_event"):
        b = None if kind == "motion_notify_event" else 1
        app.canvas.callbacks.process(kind, MouseEvent(kind, app.canvas, px, py, button=b, key=key))
    app.update()


def typ(t):
    app.cmd.set(t)
    app.on_input()


app.modified = False
app.new_drawing()
app.modified = False
app.ax.set_xlim(-20, 140)
app.ax.set_ylim(-40, 90)
app.canvas.draw()
app.update()
# placa 100 x 50 (L = 300), gaura Ø20 (L = 20 pi), canal: polilinie inchisa 30 x 10 cu capete R5
app.mode.set("rect")
app.on_mode()
typ("0;0")
typ("@100;50")
app.mode.set("circle")
app.on_mode()
typ("30;25")
typ("d20")
msp = app.doc.modelspace()
msp.add_lwpolyline([(60, 20, 0), (80, 20, 1), (80, 30, 0), (60, 30, 1)], format="xyb", close=True)
app.mode.set("")
app.on_mode()
app.canvas.draw()
app.update()
app.collect_geometry()

app.open_force()
d = app.force_dialog
chk("butonul Forta stantare deschide fereastra", d is not None and d.winfo_exists())
chk("fara selectie: mesaj, fara rezultat", d.result is None)
chk("materialele: tabla electrotehnica, otel moale, tabla decapata",
    list(d.cb["values"]) == ["Tabla electrotehnica", "Otel moale", "Tabla decapata"], d.cb["values"])

click(50, 0.0)                                   # placa
L1 = 300.0
chk("click pe placa: L = 300 mm", d.result and abs(d.result["L"] - L1) < 1e-9, d.result and d.result["L"])
click(40, 25.0, key="control")                   # gaura (Ctrl+click = un element)
click(70, 20.0, key="control")                   # canalul
Lc = 2 * 20 + 10 * math.pi                       # 2 laturi de 20 + 2 semicercuri R5
L = L1 + 20 * math.pi + Lc
chk(f"Ctrl+click gaura + canal: L = 300 + 20 pi + (40 + 10 pi) = {L:.4f}",
    d.result and abs(d.result["L"] - L) < 1e-9, d.result and d.result["L"])
chk("3 contururi in tabel", len(d.tree.get_children()) == 3, len(d.tree.get_children()))

d.v["mat"].set("Otel moale")
d.v["s"].set("2")
F = L * 2 * 300.0
chk(f"otel moale s = 2: F = L x 2 x 300 = {F / 1000:.3f} kN", abs(d.result["F"] - F) < 1e-6, d.result["F"])
chk("forta presei = 1,3 F", abs(d.result["Fpresa"] - 1.3 * F) < 1e-6, d.result["Fpresa"])
d.v["mat"].set("Tabla electrotehnica")
d.v["s"].set("0,5")
chk("tabla electrotehnica s = 0,5 (virgula): tau 360", abs(d.result["F"] - L * 0.5 * 360) < 1e-6, d.result["F"])
d.v["mat"].set("Tabla decapata")
d.v["s"].set("3")
chk("tabla decapata s = 3: tau 320", abs(d.result["F"] - L * 3 * 320) < 1e-6, d.result["F"])
txt = d.text()
chk("textul copiat contine kN si materialul", "kN" in txt and "Tabla decapata" in txt, txt)
d.v["s"].set("abc")
chk("grosime gresita: fara rezultat", d.result is None)
d.v["s"].set("3")
click(70, 20.0, key="control")                   # scoate canalul
chk("selectia schimbata (canal scos): rezultatul se reface", abs(d.result["L"] - (L1 + 20 * math.pi)) < 1e-9,
    d.result["L"])
d.close()
chk("Inchide", getattr(app, "force_dialog", None) is None)

app.destroy()
ok = sum(r[0] for r in res)
for r in res:
    print(("OK  " if r[0] else "GRESIT ") + r[1] + ("" if r[0] else f"   -> {r[2]}"))
print(f"\nverificari_forta: {ok}/{len(res)} corecte")
sys.exit(0 if ok == len(res) else 1)
