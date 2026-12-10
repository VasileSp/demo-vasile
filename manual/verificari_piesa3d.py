"""Verificari Piesa 3D: nucleul (piesa3d.verificari) + legatura cu DXF Manager (butonul, schita din desen /
din selectie, editarea schitei in DXF Manager, varianta fara 3D) + capturile pentru manual.
Rulare: python manual/verificari_piesa3d.py [--imagini]   (fara --imagini ferestrele sunt transparente)."""
import os
import sys
import math
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import dxf_manager as dm
import piesa3d as P

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
IMAGINI = "--imagini" in sys.argv
IMG = os.path.join(HERE, "img")
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: False)
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


def grab(win, path, widget=None):
    """Captura ferestrei win (sau doar a widget-ului) adusa deasupra tuturor ferestrelor."""
    import time
    from PIL import ImageGrab
    win.deiconify()
    win.attributes("-topmost", True)
    win.lift()
    win.focus_force()
    for _ in range(8):
        win.update()
        time.sleep(0.08)
    t = widget or win
    x, y = t.winfo_rootx(), t.winfo_rooty()
    ImageGrab.grab((x, y, x + t.winfo_width(), y + t.winfo_height()), all_screens=True).save(path)
    win.attributes("-topmost", False)


n, t = P.verificari(log=lambda s: None)
chk(f"nucleu 3D: {n}/{t} verificari numerice", n == t)

os.environ["DXF_FARA_3D"] = "1"
chk("DXF_FARA_3D=1 -> fara modul", dm.load_piesa3d() is None)
del os.environ["DXF_FARA_3D"]

app = dm.App()
app.confirm_discard = lambda *a, **k: True
if not IMAGINI:
    app.attributes("-alpha", 0.0)
app.geometry("1500x900+0+0")
app.update()
chk("butonul Piesa 3D exista", app.piesa3d_mod is not None)
app.load_file(os.path.join(dm.BASE, "exemplu_flansa.dxf"))
app.update()
app.open_piesa3d()
w = app.piesa3d_win
if not IMAGINI:
    w.win.attributes("-alpha", 0.0)
w.win.geometry("1300x820+40+20")
for _ in range(200):
    app.update()
    if w.scene is not None:
        break
chk("fereastra Piesa 3D pornita", w.scene is not None)
w.mb = dm.messagebox

# operatie noua din desenul curent (dialogul real, fara grab)
w._editing = None
d = P.FeatureDialog(w, P.new_feature("Extrudare"), "Operatie noua - Extrudare")
d.from_app()
d.v["dist"].set("12")
app.update()
regs = P.sketch_regions(d.f["schita"])
A = 0.0
for outer, holes in regs:
    A += abs(dm.chain_area(outer)) - sum(abs(dm.chain_area(h)) for h in holes)
chk("schita din DXF Manager: regiuni gasite", len(regs) >= 1, (len(regs), [len(h) for _o, h in regs]))
if IMAGINI:
    d.apply_preview()
    app.update()
    grab(d.top, os.path.join(IMG, "p3d_dialog.png"))
d.ok()
w.features.append(d.result)
w.rebuild(keep=0, fit=True)
V = P.volume_mm3(w.solid)
chk("extrudare 12 a schitei din desen: volum = aria neta x 12", abs(V - A * 12) < 1e-4 * A * 12, (V, A * 12))
chk("arborele are 1 operatie, fara erori", w.lst.size() == 1 and not w.errs, w.errs)

# selectie: doar un cerc din desen
circ = [e for e in app.doc.modelspace() if e.dxftype() == "CIRCLE" and dm.is_profile_entity(e)]
if circ:
    app.sel = [circ[0]]
    d = P.FeatureDialog(w, P.new_feature("Extrudare"), "x")
    d.from_app()
    rg = P.sketch_regions(d.f["schita"])
    chk("schita din selectie: un singur contur (cercul)", len(rg) == 1 and not rg[0][1], len(rg))
    d.cancel()
    app.sel = []

# editarea schitei in DXF Manager si preluarea ei inapoi
w.lst.selection_clear(0, "end")
w.lst.selection_set(0)
w._editing = 0
d = P.FeatureDialog(w, w.features[0], "Operatia 1")
d.edit_in_app()
chk("Editeaza in DXF Manager: schita deschisa in program", app.doc_path and "schite3d" in app.doc_path, app.doc_path)
msp = app.doc.modelspace()
msp.add_circle((0, 0), 1.0)                      # o gaura noua mica in mijloc (daca e in material)
d.from_app()
d.ok()
w.features[0] = d.result
w._editing = None
w.rebuild(keep=0)
chk("schita modificata preluata (piesa refacuta)", w.solid is not None and not w.errs, w.errs)

# a doua operatie: decupare revolutie / suprimare / proiect
w.features.append(P.new_feature("Decupare", plan="XY", decalaj=12, sens="invers", dist=3,
                                schita=P.demo_sketch([("CIRCLE", (100, 60), 400.0)])))
w.rebuild(keep=1)
bb = w.solid.bounding_box()
chk("decupare pe plan decalat: piesa ramane 9 mm grosime", abs(bb.size.Z - 9) < 1e-6, bb.size.Z)
w.lst.selection_set(1)
w.toggle()
chk("suprima: grosimea revine la 12", abs(w.solid.bounding_box().size.Z - 12) < 1e-6)
p = os.path.join(tempfile.mkdtemp(), "t.p3d")
w.path = p
w.save()
w.load(p)
chk("proiect salvat si redeschis", len(w.features) == 2 and not w.features[1]["activ"])

# placa 100 x 60 x 10 cu 3 cercuri -> placa plina + 3 cilindri de inaltimi diferite de la Z = 10 (dialogul real)
skp = P.demo_sketch([("LWPOLYLINE", [(0, 0, 0), (100, 0, 0), (100, 60, 0), (0, 60, 0)]),
                     ("CIRCLE", (20, 30), 8.0), ("CIRCLE", (50, 30), 6.0), ("CIRCLE", (80, 30), 4.0)])
pp = os.path.join(tempfile.mkdtemp(), "placa_3_cercuri.dxf")
with open(pp, "w", encoding="utf-8") as fh:
    fh.write(skp)
app.load_file(pp)
w.features = []
w.rebuild()


class Ev:
    def __init__(self, x, y):
        self.xdata, self.ydata = x, y


d = P.FeatureDialog(w, P.new_feature("Extrudare"), "placa")
d.from_app()
d.v["dist"].set("10")
d.on_click(Ev(5, 5))                                   # click in placa (in afara cercurilor) -> placa scoasa
chk("click in placa: conturul exterior scos", 0 not in d.sel and len(d.sel) == 3, sorted(d.sel))
d.sel_outer()
chk("Doar exteriorul: numai placa", list(d.sel) == [0], sorted(d.sel))
d.ok()
w.features.append(d.result)
d = P.FeatureDialog(w, P.new_feature("Extrudare"), "cilindri")
d.from_app()
d.sel_none()
for x_, h_ in ((20, "5"), (50, "12"), (80, "20")):
    d.on_click(Ev(x_, 30))                             # click in cerc -> cercul ales
    i_ = int(d.tree.selection()[0])
    d.v_own.set(h_)
    d.set_own()
d.v["decalaj"].set("10")
app.update()
if IMAGINI:
    grab(d.top, os.path.join(IMG, "p3d_contururi.png"))
d.ok()
w.features.append(d.result)
w.rebuild(keep=1, fit=True)
Vc = math.pi * (64 * 5 + 36 * 12 + 16 * 20)
chk("dialog: placa plina + 3 cilindri 5 / 12 / 20 de la Z = 10",
    abs(P.volume_mm3(w.solid) - (60000 + Vc)) < 1e-3 and abs(w.solid.bounding_box().max.Z - 30) < 1e-9,
    (P.volume_mm3(w.solid), 60000 + Vc))
chk("arborele arata contururile alese", "3 contururi (distante proprii)" in w.lst.get(1), w.lst.get(1))
w._editing = 1
d = P.FeatureDialog(w, w.features[1], "editare")
chk("editare: alegerea si distantele pastrate", sorted(v for v in d.sel.values()) == [5, 12, 20], d.sel)
d.cancel()
w._editing = None
if IMAGINI:
    w.lst.selection_clear(0, "end")
    w.lst.selection_set(1)
    w.on_select()
    w.view("iso")
    grab(w.win, os.path.join(IMG, "p3d_cilindri.png"))

if IMAGINI:
    w.features = P.demo_features()
    w.rebuild(keep=0, fit=True)
    w.lst.selection_clear(0, "end")
    w.lst.selection_set(0)
    w.on_select()
    grab(w.win, os.path.join(IMG, "p3d_fereastra.png"))
    # capturi ale vederii (fara fereastra): flansa in doua vederi
    from PIL import Image
    sc = P.Scene(700, 520)
    sc.set_solid(w.solid)
    sc.view("iso")
    Image.fromarray(sc.image()).save(os.path.join(IMG, "p3d_iso.png"))
    sc.view("fata")
    Image.fromarray(sc.image()).save(os.path.join(IMG, "p3d_fata.png"))
    sc.set_sketch(w.features[0])
    sc.view("iso")
    sc.rotate(40, 10)
    Image.fromarray(sc.image()).save(os.path.join(IMG, "p3d_schita.png"))
    # bara de deasupra desenului din DXF Manager
    w.win.withdraw()
    grab(app, os.path.join(IMG, "p3d_buton.png"), app.info.master)

w.modified = False
w.close()
app.destroy()
ok = sum(r[0] for r in res)
for r in res:
    print(("OK    " if r[0] else "GRESIT") + " " + r[1] + ("" if r[0] else f"   {r[2]}"))
print(f"{ok} / {len(res)} verificari corecte")
sys.exit(0 if ok == len(res) else 1)
