"""Verificari fara ecran: Directive 3D (Extrudare piesa, Buzunar, Gauri), operatiile automate, piesa tinta si datele
simulatoarelor. Rulare: python manual/verificari_directive.py  (ferestrele sunt transparente, nu ocupa ecranul)."""
import json
import math
import os
import sys
import tempfile
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dxf_manager as dm
from matplotlib.backend_bases import MouseEvent
from ezdxf import bbox

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: False)
res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


for _cls in (dm.FeatureDialog, dm.FeatOpsDialog, dm.SectionDialog):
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
# ---- sectiune pe traseu: linie la Y50 prin buzunar (Z-8), insula Ø16 (sus), filetul M10 (Z-12, burghiu Z-18)
app.mode.set("line")
app.on_mode()
typ("-10;50")
typ("@180;0")
app.mode.set("")
app.on_mode()
click(165, 50)
app.open_section()
sd_ = app.sec_dialog
app.sec_apply()
geo = dm.sec_entities(app.doc, "A", "geo")
path = dm.sec_entities(app.doc, "A", "path")
chk("Sectiune A-A pusa pe traseul selectat (traseu pe stratul SECTIUNE, linie-punct)",
    geo and len(path) == 1 and path[0].dxf.layer == dm.SEC_LAYER and path[0].dxf.linetype == "SECTIUNE_LP",
    f"{len(geo)} elemente")
chk("titlul A-A si literele pe plan", sum(1 for e in geo if e.dxftype() == "TEXT" and e.dxf.text in ("A-A", "A")) == 3)
pr = dm.section_profile(app.doc, dm.sec_orient(dm.sec_path_pts(path[0])))
pts_ = {p for r in pr["runs"] for p in r}
chk("profil exact: adancimi 8 / 12 / 18, pereti buzunar X20 / X80, insula X42-58, filet X135-145, varf burghiu strapuns",
    pr["levels"] == [-8.0, -12.0, -18.0] and {(30.0, 0.0), (30.0, -8.0), (52.0, -8.0), (52.0, 0.0), (68.0, 0.0),
                                                (90.0, -8.0), (145.0, -12.0), (155.0, -12.0)} <= pts_
    and len(pr["runs"]) == 2, str(pr["levels"]))   # varful burghiului (18 + 2,55) iese prin fundul de 20
pl_ = [e for e in geo if e.dxftype() == "LWPOLYLINE"]
ys = [p[1] for e in pl_ for p in e.get_points("xy")]
chk("conturul sectiunii sub piesa, inalt 20 (scara 1:1)", pl_ and abs(max(ys) - min(ys) - 20) < 1e-6 and max(ys) < 0,
    f"Y {min(ys):.3f} .. {max(ys):.3f}")
F2 = dm.feat_collect(app.doc)
chk("sectiunea nu e profil (directivele raman: 1 buzunar, 3 gauri)", len(F2["pock"]) == 1 and len(F2["holes"]) == 3)
app.undo_dim()
chk("Ctrl+Z: sectiunea dispare, linia ramane linie obisnuita", not dm.sec_entities(app.doc)
    and any(e.dxftype() == "LINE" and e.dxf.layer == "0" and abs(e.dxf.start.y - 50) < 1e-9 for e in app.doc.modelspace()))
click(165, 50)
app.sec_apply()
pe = [e for e, d in dm.feat_entities(app.doc) if d["t"] == "pock"]
for e in pe:
    d_ = dm.feat_get(e); d_["d"] = 10.0; dm.feat_set(app.doc, e, d_)
o1 = dm.sec_info(dm.sec_entities(app.doc, "A", "path")[0])[3]
sd_.rebuild_all()
p2 = dm.sec_entities(app.doc, "A", "path")
pr2 = dm.section_profile(app.doc, dm.sec_orient(dm.sec_path_pts(p2[0])))
chk("Reface toate: buzunarul adus la 10 -> sectiunea noua, pe acelasi loc",
    pr2["levels"][0] == -10.0 and dm.sec_info(p2[0])[3] == o1 and len(dm.sec_entities(app.doc, "A")) > 1,
    str(pr2["levels"]))
tmpp = os.path.join(tempfile.gettempdir(), "dxfmgr_sectiune.pdf")
dm.sheet_to_pdf(app.doc, dict(cod="T1", denumire="Placa", material="", cantitate=1, um="buc", destinatie="",
                              descriere=""), tmpp, "A3", True)
chk("PDF (plansa) cu sectiunea: fisier scris", os.path.getsize(tmpp) > 5000, f"{os.path.getsize(tmpp)} octeti")
sd_.v["letter"].set("A")
sd_.remove()
chk("Sterge sectiunea: dispar sectiunea si linia de sectiune", not dm.sec_entities(app.doc))
sd_.close()
# ---- bride: plasare cu click, brida pe un dreptunghi desenat, ocolire in program, simulatoare
fd.place_clamp()
fd.v["L"].set("60"); fd.v["W"].set("24"); fd.v["H"].set("30")
fd.place_clamp()
click(70, 5)
cl_ = dm.feat_clamps(app.doc)
chk("Plaseaza brida (click): dreptunghi 60 x 24 pe stratul BRIDE, centrul in X70 Y5, varful Z30",
    len(cl_) == 1 and (cl_[0]["x0"], cl_[0]["y0"], cl_[0]["x1"], cl_[0]["y1"], cl_[0]["top"]) == (40, -7, 100, 17, 30)
    and cl_[0]["e"].dxf.layer == dm.BRIDE_LAYER, str([(c["x0"], c["y0"], c["x1"], c["y1"]) for c in cl_]))
app.mode.set("rect"); app.on_mode(); typ("130;42"); typ("@20;30"); app.mode.set(""); app.on_mode()
rc = [e for e in app.doc.modelspace() if e.dxftype() == "LWPOLYLINE" and e.dxf.layer == "0"
      and abs(bbox.extents([e]).extmin.x - 130) < 1e-9]
app.sel = rc
fd.v["kind"].set("brida"); fd.v["H"].set("25")
app.feat_apply()
cl_ = dm.feat_clamps(app.doc)
chk("Brida pe un dreptunghi desenat: trece pe stratul BRIDE (nu mai e profil), 20 x 30, H 25",
    len(cl_) == 2 and rc[0].dxf.layer == dm.BRIDE_LAYER and dm.feat_get(rc[0])["W"] == 30.0
    and len(dm.feat_collect(app.doc)["holes"]) == 3)
chk("lista ferestrei: randul Brida", any("Brida" in str(fd.tree.item(i)["values"]) for i in fd.tree.get_children()))
st_ = app.post_tab.settings(); st_["zs"] = 25.0
ops_b, notes_b = dm.feat_ops(app.doc, st_, app.post_tab.mat.get())
chk("operatii cu bride: Z siguranta 35 (varf 30 + 5), gaura M10 de sub brida scoasa",
    all(op["zs"] == 35.0 for op in ops_b) and any("Gaura X140 Y50: sub brida" in n for n in notes_b)
    and not any(op.get("cycle") == "G84" for op in ops_b), " | ".join(notes_b))
Lb = dm.fidia_program(ops_b, dict(st_, blank3d=dm.feat_blank(app.doc)))
ext_ = next(op for op in ops_b if op.get("kind") == "ext")


def coll(lines, ops):
    """Verificare independenta: miscari liniare (arcele pe 64 de bucati) - scula in zona unei bride sub varful ei."""
    import re as _re
    x = y = z = None
    Dt, bad, g = None, 0, None
    for l in lines:
        if l.startswith("("):
            continue
        m = _re.search(r"M06 T(\d+)", l)
        if m:
            Dt = next(op["D"] for op in ops if op["T"] == int(m.group(1)))
        w = dict(_re.findall(r"([GXYZIJ])([+-]?\d+\.?\d*)", l))
        if "G" in w:
            g = int(float(w["G"]))
        if not any(k in w for k in "XYZ") or g not in (0, 1, 2, 3, 23, 82, 83, 84, 85):
            continue
        nx = float(w.get("X", x or 0)); ny = float(w.get("Y", y or 0)); nz = float(w.get("Z", z if z is not None else 100))
        if x is not None and Dt:
            pts = []
            if g in (2, 3) and "I" in w:
                cx, cy = float(w["I"]), float(w["J"])
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                sw = (a1 - a0) % (2 * math.pi) if g == 3 else -((a0 - a1) % (2 * math.pi))
                R = math.hypot(x - cx, y - cy)
                pts = [(cx + R * math.cos(a0 + sw * k / 64), cy + R * math.sin(a0 + sw * k / 64), nz) for k in range(65)]
            else:
                pts = [(x + (nx - x) * k / 40, y + (ny - y) * k / 40, z + (nz - z) * k / 40) for k in range(41)]
            for px, py, pz in pts:
                for c in dm.feat_clamps(app.doc):
                    dx = max(c["x0"] - px, 0, px - c["x1"]); dy = max(c["y0"] - py, 0, py - c["y1"])
                    if math.hypot(dx, dy) < Dt / 2 - 1e-6 and pz < c["top"] - 1e-6:
                        bad += 1
        x, y, z = nx, ny, nz
    return bad


chk("program Fidia cu bride: nicio miscare a sculei prin bride (verificare independenta, si arce)",
    coll(Lb, ops_b) == 0 and any("BRIDE: SCULA LE OCOLESTE" in l for l in Lb), f"{len(Lb)} linii")
ops_n = [dict(op, clamps=None, zs=25.0, zr=25.0) for op in ops_b]
chk("acelasi program FARA ocolire (test): verificarea gaseste coliziuni", coll(dm.fidia_program(ops_n, st_), ops_n) > 0)
Hb = dm.heidenhain_program(ops_b, dict(st_, blank3d=dm.feat_blank(app.doc)))
chk("Fermat: blocurile de frezare trec prin acelasi filtru (ocolire pe sus la Z+35)",
    any("Z+35" in l and "FMAX" in l for l in Hb), f"{len(Hb)} linii")
sdd = dm.fidia_sim_data(ops_b, st_)
chk("simulatorul primeste bridele (program.json clamps)", len(sdd["clamps"]) == 2 and sdd["clamps"][0]["top"] == 30.0)
app.sel = dm.sec_entities(app.doc) and [] or [e for e, d in dm.feat_entities(app.doc) if d["t"] == "brida"]
fd.remove()
chk("Sterge directiva pe bride: bridele dispar (anulabil)", not dm.feat_clamps(app.doc))
app.undo_dim()
chk("Ctrl+Z: bridele revin", len(dm.feat_clamps(app.doc)) == 2)
# stergerea directivei
app.sel = [e for e, d in dm.feat_entities(app.doc) if d["t"] == "pock"]
fd.remove()
chk("Sterge directiva de pe selectie", not any(d["t"] == "pock" for _e, d in dm.feat_entities(app.doc)))
# ---- vizualizarea 3D din fereastra
fd.view3d(); app.update()
chk("Vizualizare 3D in fereastra: piesa tinta desenata (poligoane), textul cu grosimea",
    len(fd.vax.collections) >= 1 and "Grosime 20" in fd.vinfo.cget("text"), fd.vinfo.cget("text"))
# ---- buzunar DESCHIS (latura pe conturul piesei): freza iese din piesa, nu taie materialul ramas
from shapely.geometry import Polygon, Point
d2 = ezdxf.new("R2000"); m2 = d2.modelspace()
dm.feat_set(d2, m2.add_lwpolyline([(0, 0), (100, 0), (100, 60), (0, 60)], close=True), dict(t="extr", th=20.0, m=5.0, zf=0.0))
dm.feat_set(d2, m2.add_lwpolyline([(30, 40), (60, 40), (60, 60), (30, 60)], close=True), dict(t="pock", d=8.0))
dm.feat_set(d2, m2.add_lwpolyline([(85, 20), (100, 20), (100, 30), (85, 30)], close=True), dict(t="pock", d=5.0))
s2 = dict(z0=0.0, zend=100.0, smax=8000, zs=25)
o2, n2 = dm.feat_ops(d2, s2, dm.PIECE_MATERIALS[0])
pk2 = [o for o in o2 if o["kind"] == "pocket"]
chk("Buzunare deschise: recunoscute (nota), fanta de 10 deschisa cu Ø8, buzunarul 30 x 20 cu Ø20",
    sum("DESCHIS" in n for n in n2) == 2 and sorted(o["D"] for o in pk2) == [8.0, 20.0], " | ".join(n2))
L2 = dm.fidia_program(o2, s2)
M2 = Polygon([(0, 0), (100, 0), (100, 60), (0, 60)]).difference(Polygon([(30, 40), (60, 40), (60, 60), (30, 60)])) \
    .difference(Polygon([(85, 20), (100, 20), (100, 30), (85, 30)]))


def pocket_moves(lines, ops):
    import re as _re
    x = y = z = None
    Dt = kind = g = None
    for l in lines:
        if l.startswith("("):
            continue
        m = _re.search(r"M06 T(\d+)", l)
        if m:
            o = next(o for o in ops if o["T"] == int(m.group(1)))
            Dt, kind = o["D"], o["kind"]
        w = dict(_re.findall(r"([GXYZIJ])([+-]?\d+\.?\d*)", l))
        if "G" in w:
            g = int(float(w["G"]))
        if not any(k in w for k in "XYZ"):
            continue
        nx = float(w.get("X", x or 0)); ny = float(w.get("Y", y or 0)); nz = float(w.get("Z", z if z is not None else 100))
        if x is not None and kind == "pocket" and g in (0, 1, 2, 3):
            if g in (2, 3) and "I" in w:
                cx, cy = float(w["I"]), float(w["J"])
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                sw = (a1 - a0) % (2 * math.pi) if g == 3 else -((a0 - a1) % (2 * math.pi))
                R = math.hypot(x - cx, y - cy)
                yield from ((cx + R * math.cos(a0 + sw * k / 64), cy + R * math.sin(a0 + sw * k / 64), nz, Dt) for k in range(65))
            else:
                yield from ((x + (nx - x) * k / 40, y + (ny - y) * k / 40, z + (nz - z) * k / 40, Dt) for k in range(41))
        x, y, z = nx, ny, nz


pm = [(px, py, pz, D_) for px, py, pz, D_ in pocket_moves(L2, o2) if pz < -0.01]
worst = min(M2.distance(Point(px, py)) - D_ / 2 for px, py, pz, D_ in pm)
outs = sum(1 for px, py, pz, D_ in pm if py > 60 + 1e-6 or px > 100 + 1e-6)
chk("Buzunar deschis: freza nu intra in materialul ramas (verificare independenta) si iese pe latura libera",
    worst > -1e-3 and outs > 0, f"rezerva minima {worst:.4f} mm, {outs} puncte in afara piesei")
ok = sum(r[0] for r in res)
for r in res:
    print(("OK   " if r[0] else "GRESIT ") + r[1] + (f"  [{r[2]}]" if r[2] else ""))
print(f"Verificari directive 3D: {ok}/{len(res)} corecte")
app.modified = False
app.destroy()
sys.exit(0 if ok == len(res) else 1)
