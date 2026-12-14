"""Verificarile Atelier 3D (calc3d.py + atelier3d.py), fara interventie: modelul fetelor, solidul, operatiile automate,
buzunarul deschis, bridele, programele Fidia / Fermat, simulatorul, fereastra (adaugare operatii, schita DXF, proiect).
Rulare: python manual/verificari_atelier3d.py   (fereastra e transparenta)."""
import json
import math
import os
import re
import sys
import tempfile
import urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
os.environ["DXF_NO_SYNC"] = "1"
import calc3d as C          # noqa: E402
import dxf_manager as dm    # noqa: E402
from shapely.geometry import Polygon, Point   # noqa: E402

res = []


def chk(name, cond, info=""):
    res.append((bool(cond), name, info))


def moves(lines, ops, kinds=None):
    """Miscarile sculei din program (liniile; arcele pe 64 de bucati): (x, y, z, D)."""
    x = y = z = None
    Dt = kind = g = None
    for l in lines:
        if l.startswith("("):
            continue
        m = re.search(r"M06 T(\d+)", l)
        if m:
            o = next(o for o in ops if o["T"] == int(m.group(1)))
            Dt, kind = o["D"], o.get("kind")
        w = dict(re.findall(r"([GXYZIJ])([+-]?\d+\.?\d*)", l))
        if "G" in w:
            g = int(float(w["G"]))
        if not any(k in w for k in "XYZ"):
            continue
        nx = float(w.get("X", x or 0)); ny = float(w.get("Y", y or 0)); nz = float(w.get("Z", z if z is not None else 100))
        if x is not None and Dt and g in (0, 1, 2, 3) and (kinds is None or kind in kinds):
            if g in (2, 3) and "I" in w:
                cx, cy = float(w["I"]), float(w["J"])
                a0, a1 = math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
                sw = (a1 - a0) % (2 * math.pi) if g == 3 else -((a0 - a1) % (2 * math.pi))
                R = math.hypot(x - cx, y - cy)
                yield from ((cx + R * math.cos(a0 + sw * k / 64), cy + R * math.sin(a0 + sw * k / 64), nz, Dt)
                            for k in range(65))
            else:
                yield from ((x + (nx - x) * k / 40, y + (ny - y) * k / 40, z + (nz - z) * k / 40, Dt) for k in range(41))
        x, y, z = nx, ny, nz


S0 = dict(z0=0.0, zend=100.0, smax=8000, zs=25.0, name="T")
# ---- 1. fetele
P = C.new_project(200, 120, 60, "fidia")
P["ops"].append(dict(tip="planare", fata="sus", a=1.5))
fr = C.face_frame(P, "sus")
chk("Fata Sus dupa planare 1,5: 200 x 120, grosime 58,5, originea la Z-1,5",
    (fr["w"], fr["h"], fr["depth"]) == (200, 120, 58.5) and tuple(fr["o"]) == (0, 0, -1.5))
F = C.new_project(200, 120, 60, "fermat")
ok = True
for f in ("fata", "dreapta", "spate", "stanga"):
    q = C.face_frame(F, f)
    c = C.to_world(q, q["w"] / 2, q["h"] / 2, 0)
    ok &= abs(float(abs(c - (100, 60, -30)) @ abs(q["n"])) - [60, 100, 60, 100][["fata", "dreapta", "spate",
                                                                                    "stanga"].index(f)]) < 1e-9
    ok &= abs(float(c[2]) + 30) < 1e-9
chk("Fetele laterale: centrul fiecarei fete pe peretele blocului, normala spre afara, sistem drept", ok)
# ---- 2. solidul
P["ops"].append(dict(tip="buzunar", fata="sus", forma="dreptunghi", x=20, y=20, L=50, W=30, R=0, adancime=10))
P["ops"].append(dict(tip="gauri", fata="sus", sursa="lista", puncte="150;60", D=10, strapunsa=True, tesitura=0))
part, err = C.build_solid(P)
V = 200 * 120 * 58.5 - 50 * 30 * 10 - math.pi * 25 * 58.5
chk("Solid: bloc planat - buzunar 50 x 30 x 10 - gaura Ø10 strapunsa (volum exact)", not err and abs(part.volume - V) < 1,
    f"{part.volume:.1f} / {V:.1f}")
v, t = C.solid_mesh(part)
chk("Solid: triangulat pentru afisare", len(v) > 50 and len(t) > 50, f"{len(v)} varfuri")
# ---- 3. operatii automate Fidia + buzunar deschis
P2 = C.new_project(100, 60, 20, "fidia")
P2["ops"] += [dict(tip="buzunar", fata="sus", forma="dreptunghi", x=30, y=40, L=30, W=20, R=0, adancime=8),
              dict(tip="buzunar", fata="sus", forma="dreptunghi", x=85, y=20, L=15, W=10, R=0, adancime=5)]
ops, notes, doc = C.face_ops(P2, "sus")
pk = [o for o in ops if o["kind"] == "pocket"]
chk("Buzunare deschise spre margine: nota DESCHIS, fanta de 10 cu Ø8, buzunarul 30 x 20 cu Ø20",
    sum("DESCHIS" in n for n in notes) == 2 and sorted(o["D"] for o in pk) == [8.0, 20.0], " | ".join(notes))
L = dm.fidia_program(ops, dict(S0, blank3d=C.feat_blank(doc)))
M = Polygon([(0, 0), (100, 0), (100, 60), (0, 60)]).difference(Polygon([(30, 40), (60, 40), (60, 60), (30, 60)])) \
    .difference(Polygon([(85, 20), (100, 20), (100, 30), (85, 30)]))
pm = [q for q in moves(L, ops, ("pocket",)) if q[2] < -0.01]
worst = min(M.distance(Point(px, py)) - D / 2 for px, py, pz, D in pm)
chk("Buzunar deschis: freza nu intra in materialul ramas si iese pe latura libera (verificare independenta)",
    worst > -1e-3 and any(py > 60 for px, py, pz, D in pm), f"rezerva {worst:.4f} mm")
# ---- 4. bride
P3 = C.new_project(160, 100, 20, "fidia")
P3["ops"] += [dict(tip="planare", fata="sus", a=1.0),
              dict(tip="buzunar", fata="sus", forma="dreptunghi", x=20, y=30, L=60, W=40, R=6, adancime=8),
              dict(tip="gauri", fata="sus", sursa="lista", puncte="140;50\n120;30", D=8.5, strapunsa=True),
              dict(tip="brida", fata="sus", x=70, y=5, L=60, W=24, H=30),
              dict(tip="brida", fata="sus", x=140, y=50, L=24, W=40, H=25)]
ops, notes, doc = C.face_ops(P3, "sus")
chk("Bride: Z siguranta 35 pe toate operatiile, gaura de sub brida scoasa",
    all(o["zs"] == 35.0 for o in ops) and any("Gaura X140 Y50: sub brida" in n for n in notes), " | ".join(notes))
L = dm.fidia_program(ops, dict(S0, blank3d=C.feat_blank(doc)))
cl = C.feat_clamps(doc)
bad = sum(1 for px, py, pz, D in moves(L, ops) for c in cl
          if math.hypot(max(c["x0"] - px, 0, px - c["x1"]), max(c["y0"] - py, 0, py - c["y1"])) < D / 2 - 1e-6
          and pz < c["top"] - 1e-6)
chk("Program Fidia cu bride: nicio miscare a sculei prin bride", bad == 0 and any("BRIDE" in l for l in L), f"{bad}")
# ---- 5. Fermat: un program pe fata, cu B
F["ops"] += [dict(tip="buzunar", fata="fata", forma="dreptunghi", x=50, y=20, L=100, W=20, R=5, adancime=15),
             dict(tip="gauri", fata="dreapta", sursa="lista", puncte="60;30", D=12, strapunsa=False, adancime=30, h7=True)]
o1, n1, d1 = C.face_ops(F, "dreapta")
H = dm.heidenhain_program(o1, dict(S0, smax=3400, B=F["B"]["dreapta"], head="ax", blank3d=C.feat_blank(d1)))
chk("Fermat fata Dreapta: centruire + burghiu + alezor H7, masa B+90, BLK FORM",
    [o.get("cycle") for o in o1] == ["G82", "G82", "G85"] and any(l.endswith("L B+90 R0 FMAX") for l in H)
    and "BLK FORM 0.1" in H[1], f"{[o['label'] for o in o1]}")
# ---- 6. simulatorul
s = dict(S0, blank3d=C.feat_blank(doc), target3d=C.feat_target(doc, 0.0))
data = dm.fidia_sim_data(ops, s, None)
chk("Date simulator: programul, piesa ceruta, bridele", data["nc"] == L and data["target"] and len(data["clamps"]) == 2)

# ---- 7. fereastra
from PySide6 import QtWidgets   # noqa: E402
import atelier3d as A           # noqa: E402
app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv)
w = A.MainWindow()
w.setWindowOpacity(0.0)
w.show()
for t in ("planare", "buzunar", "canal", "gauri", "brida"):
    w.add_op(t)
chk("Fereastra: Planare, Buzunar, Canal, Gauri, Brida adaugate pe fata Sus, solidul fara erori",
    [o["tip"] for o in w.proj["ops"]] == ["planare", "buzunar", "canal", "gauri", "brida"] and w.part is not None
    and "Fara erori" in w.notes.toPlainText(), w.notes.toPlainText()[:200])
w.cur = 1
w.set_val(w.proj["ops"][1], "adancime", 15.0)
w.rebuild()
chk("Fereastra: adancimea buzunarului schimbata -> piesa refacuta", w.part.volume < 200 * 120 * 59 - 1)
ops_ = w.cam_generate()
chk("Fereastra: operatii automate + program Fidia in panoul din dreapta",
    ops_ and w.prog.toPlainText().strip().endswith("M30"), f"{len(ops_ or [])} operatii")
url = w.cam_simulate(open_browser=False)
sd = json.loads(urllib.request.urlopen(url.split("/simulator_fidia/")[0] + "/program.json", timeout=5).read())
chk("Fereastra: Simulator -> program.json = programul + piesa ceruta + bride",
    sd["nc"] == w.cam_ops["sus"][3] and sd["target"] and sd["clamps"])
sk = C.sketch_from_dxf(os.path.join(BASE, "exemplu_stanta.dxf"), 40, 30, 0)
sk["fata"] = "sus"
w.proj["schite"].append(sk)
w.add_op("contur")
w.add_op("gauri")
g = w.proj["ops"][-1]
w.set_val(g, "sursa", "schita")
w.set_val(g, "D", round(2 * sk["cercuri"][0][1], 4))
w.rebuild()
chk("Schita DXF pe fata Sus: contur exterior + gauri din cercurile schitei", w.proj["ops"][-2]["tip"] == "contur"
    and len(C.op_holes(w.proj, g)) >= 1 and "Fara erori" in w.notes.toPlainText(), w.notes.toPlainText()[:200])
tmp = os.path.join(tempfile.mkdtemp(), "t.a3d")
w.path = tmp
w.save()
w2 = A.MainWindow(tmp)
w2.setWindowOpacity(0.0)
chk("Proiect salvat si redeschis: aceleasi operatii si acelasi volum", w2.proj == json.loads(json.dumps(w.proj))
    and abs(w2.part.volume - w.part.volume) < 1e-6)
w.proj["masina"] = "fermat"
w.fill_tree()
red = [w.tree.topLevelItem(0).child(i).text(0) for i in range(w.tree.topLevelItem(0).childCount())]
chk("Masina Fermat: fata Sus apare cu rosu (nu se poate prelucra orizontal)",
    any("NU se poate" in r for r in red), str(red))
w.dirty = w2.dirty = False
w.close()
w2.close()

ok = sum(r[0] for r in res)
for r in res:
    print(("OK   " if r[0] else "GRESIT ") + r[1] + (f"  [{r[2]}]" if r[2] else ""))
print(f"Verificari Atelier 3D: {ok}/{len(res)} corecte")
sys.exit(0 if ok == len(res) else 1)
