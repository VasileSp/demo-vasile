"""Verificari fara ecran: Directive 3D (Extrudare piesa, Buzunar, Gauri), operatiile automate, piesa tinta si datele
simulatoarelor. Rulare: python manual/verificari_directive.py  (ferestrele sunt transparente, nu ocupa ecranul)."""
import json
import os
import sys
import tempfile
import urllib.request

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


for _cls in (dm.FeatureDialog, dm.FeatOpsDialog):
    def _hidden(self, app_, _i=_cls.__init__):
        _i(self, app_)
        self.attributes("-alpha", 0.0)
    _cls.__init__ = _hidden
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
app.ax.set_xlim(-20, 180)
app.ax.set_ylim(-40, 140)
app.canvas.draw()
app.update()
for tool, pts in (("rect", ("0;0", "@160;100")), ("rect", ("20;30", "@60;40")), ("circle", ("50;50", "d16")),
                  ("circle", ("120;30", "d8.5")), ("circle", ("120;70", "d8.5")), ("circle", ("140;50", "d8.5"))):
    app.mode.set(tool)
    app.on_mode()
    for p in pts:
        typ(p)
app.mode.set("")
app.on_mode()
app.update()
app.open_feat()
fd = app.feat_dialog
chk("fereastra Directive 3D se deschide", fd is not None and fd.winfo_exists())
# extrudare
click(80, 0)
fd.v["kind"].set("extr")
fd.v["th"].set("20")
fd.v["m"].set("5")
fd.v["zf"].set("1")
app.feat_apply()
ex = [(e, d) for e, d in dm.feat_entities(app.doc) if d["t"] == "extr"]
chk("Extrudare piesa pe tot conturul placii (XDATA)", len(ex) >= 1 and ex[0][1]["th"] == 20.0, f"{len(ex)} elemente")
# buzunar
click(50, 30)
fd.v["kind"].set("pock")
fd.v["d_pock"].set("8")
app.feat_apply()
pk = [d for _e, d in dm.feat_entities(app.doc) if d["t"] == "pock"]
chk("Buzunar adancime 8", pk and pk[0]["d"] == 8.0)
# gauri strapunse + filet infundat
click(124.25, 30)
click(124.25, 70, "control")
fd.v["kind"].set("gaura")
fd.v["tip"].set("strapunsa")
fd.v["tes"].set("0.5")
app.feat_apply()
click(144.25, 50)
fd.v["tip"].set("infundata")
fd.v["d"].set("18")
fd.v["fil"].set("M10")
fd.v["fd"].set("12")
fd.v["tes"].set("0")
app.feat_apply()
F = dm.feat_collect(app.doc)
chk("feat_collect: piesa, 1 buzunar cu 1 insula (cercul Ø16 fara directiva), 3 gauri",
    F["extr"] is not None and len(F["pock"]) == 1 and len(F["pock"][0][3]) == 1 and len(F["holes"]) == 3,
    f"buzunare {len(F['pock'])}, gauri {len(F['holes'])}")
chk("lista ferestrei: 4 randuri (piesa, buzunar, 2 tipuri de gauri)", len(fd.tree.get_children()) == 4,
    str(len(fd.tree.get_children())))
# salvare / citire: directivele raman in DXF
tmp = os.path.join(tempfile.gettempdir(), "dxfmgr_dir3d.dxf")
app.doc.saveas(tmp)
import ezdxf
d2 = ezdxf.readfile(tmp)
chk("directivele raman in fisierul DXF (XDATA)", len(dm.feat_entities(d2)) == len(dm.feat_entities(app.doc)),
    f"{len(dm.feat_entities(d2))} elemente")
bl = dm.feat_blank(app.doc)
chk("semifabricat: gabarit + 5 mm, grosime 20, adaos fata 1",
    bl == dict(x0=-5.0, y0=-5.0, x1=165.0, y1=105.0, th=20.0, zt=1.0), str(bl))
tg = dm.feat_target(app.doc, 0.0)
h_thr = next(h for h in tg["holes"] if h["x"] == 140.0)
chk("piesa tinta: contur, buzunar Z-8 cu insula, gaura M10 (filet Z-12, burghiu Z-18 + varf)",
    tg["outline"] and tg["pockets"][0]["z"] == -8.0 and len(tg["pockets"][0]["holes"]) == 1
    and (5.0, -12.0, 0.0) in h_thr["e"] and (4.25, -18.0, 0.0) in h_thr["e"], str(h_thr["e"]))
# operatii automate
app.post_new_program() if hasattr(app, "post_new_program") else None
app.feat_ops_open()
od = app.feat_ops_dialog
labels = [op["label"] for op in od.ops_]
kinds = [op.get("kind") or op.get("cycle") for op in od.ops_]
chk("operatii: planare, buzunar, centruire, gaurire, tarodare, contur exterior",
    kinds[0] == "face" and "pocket" in kinds and "G82" in kinds and "G84" in kinds and kinds[-1] == "ext",
    " | ".join(labels))
cen = next(op for op in od.ops_ if op.get("simtype") == "center")
chk("centruire cu tesitura 0,5 la gaurile Ø8,5: adancime 4,75 (centruitor 90°)",
    any(abs(op["depth"] - 4.75) < 1e-6 for op in od.ops_ if op.get("simtype") == "center"), str(cen["depth"]))
tap = next(op for op in od.ops_ if op.get("cycle") == "G84")
chk("tarodare M10 rigida pana la 12 mm, F = S x 1,5", tap["depth"] == 12 and tap["rigid"] and tap["F"] == tap["S"] * 1.5,
    f"S{tap['S']} F{tap['F']}")
od.add()
n = len(app.post_ops)
chk("Adauga in program: operatiile trec in Postprocesor", n == len(od.ops_), f"{n} operatii")
L = app.post_tab.lines
chk("program Fidia generat (planare cu G01 pe X, M30)", L and L[-1].endswith("M30")
    and any("PLANARE NIVEL 1" in l for l in L), f"{len(L)} linii")
app.post_tab.set_machine("fermat")
app.update()
H = app.post_tab.lines
chk("Fermat: BLK FORM cu adaosul fetei (Z max = Z0 + 1)", H[2].endswith("Z+1") and H[1].endswith("Z-20"), H[2])
url = app.post_tab.sim3d(open_browser=False)
sd = json.loads(urllib.request.urlopen(url.split("/simulator_fermat/")[0] + "/program.json", timeout=5).read())
chk("Simulator Fermat: programul + piesa tinta", sd["nc"] == H and sd["target"] and sd["target"]["pockets"],
    f"{len(sd['nc'])} linii")
app.post_tab.set_machine("fidia")
app.update()
url = app.post_tab.sim3d(open_browser=False)
sd = json.loads(urllib.request.urlopen(url.split("/simulator_fidia/")[0] + "/program.json", timeout=5).read())
chk("Simulator Fidia: semifabricat cu zt = 1 si piesa tinta", sd["stock"].get("zt") == 1.0 and sd["target"]["holes"],
    str(sd["stock"]))
url = app.post_tab.preview3d(open_browser=False)
chk("Previzualizare 3D: adresa cu ?tinta=1", url and "tinta=1" in url, url)
# stergerea directivei
app.sel = [e for e, d in dm.feat_entities(app.doc) if d["t"] == "pock"]
fd.remove()
chk("Sterge directiva de pe selectie", not any(d["t"] == "pock" for _e, d in dm.feat_entities(app.doc)))
ok = sum(r[0] for r in res)
for r in res:
    print(("OK   " if r[0] else "GRESIT ") + r[1] + (f"  [{r[2]}]" if r[2] else ""))
print(f"Verificari directive 3D: {ok}/{len(res)} corecte")
app.modified = False
app.destroy()
sys.exit(0 if ok == len(res) else 1)
