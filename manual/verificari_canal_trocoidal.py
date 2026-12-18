"""Verificari fara ecran: Canal trocoidal (postprocesor Fidia) - detectia canalului, regimul, programul G01 si
programul cu bucle FOR / ENDFOR (ISOGRAPH) interpretat aici si comparat punct cu punct cu varianta G01.
Rulare: python manual/verificari_canal_trocoidal.py  (fereastra programului e transparenta)."""
import math
import os
import re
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


def interp(lines):
    """Interpretor minimal: G00 / G01 X Y Z (numere sau %n), %n=expresie, FOR / ENDFOR, COS / SIN (grade)."""
    L = []
    for t in lines:
        t = re.sub(r"^N\d+\s+", "", t.strip())
        if t and not t.startswith("("):
            L.append(t)
    V, pos, pts = {}, {"X": 0.0, "Y": 0.0, "Z": 0.0}, []

    def ev(e):
        e = re.sub(r"%(\d+)", lambda m: f"V[{m.group(1)}]", e)
        e = e.replace("COS(", "cd(").replace("SIN(", "sd(")
        return eval(e, {"V": V, "cd": lambda a: math.cos(math.radians(a)), "sd": lambda a: math.sin(math.radians(a))})

    def run(a, b):
        i = a
        while i < b:
            t = L[i]
            m = re.match(r"FOR %(\d+)=(\S+) TO (\S+) STEP (\S+)$", t)
            if m:
                d, j = 1, i + 1
                while d:
                    d += 1 if L[j].startswith("FOR ") else -1 if L[j] == "ENDFOR" else 0
                    j += 1
                k = ev(m.group(2))
                while k <= ev(m.group(3)) + 1e-9:
                    V[int(m.group(1))] = k
                    run(i + 1, j - 1)
                    k += ev(m.group(4))
                i = j
                continue
            m = re.match(r"%(\d+)=(.*)$", t)
            if m:
                V[int(m.group(1))] = ev(m.group(2))
            elif t.startswith(("G00", "G01")):
                for ax, val in re.findall(r"([XYZ])(%\d+|-?[\d.]+)", t):
                    pos[ax] = ev(val)
                pts.append((pos["X"], pos["Y"], pos["Z"], t[:3]))
            elif t.startswith(("G02", "G03")):
                for ax, val in re.findall(r"([XY])(-?[\d.]+)", t):
                    pos[ax] = float(val)
                pts.append((pos["X"], pos["Y"], pos["Z"], t[:3]))
            i += 1

    run(0, len(L))
    return pts


app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
_init = dm.TslotDialog.__init__


def _hidden(self, app_):
    _init(self, app_)
    self.attributes("-alpha", 0.0)


dm.TslotDialog.__init__ = _hidden
app.update()
app.modified = False
app.new_drawing()
app.modified = False

# canal 35,1 rotit la 30°, capetele la 0;0 si @150<30 (centrele), plus o placa (dreptunghi) care nu e canal
W, ang = 35.1, math.radians(30)
C1, C2 = (10.0, 20.0), (10.0 + 150 * math.cos(ang), 20.0 + 150 * math.sin(ang))
msp = app.doc.modelspace()
msp.add_lwpolyline(dm.slot_straight(C1, C2, W), format="xyb", close=True)
msp.add_lwpolyline([(-50, -50), (250, -50), (250, 150), (-50, 150)], close=True)
app.render()
app.update()

conts = dm.exact_contours([o for o in msp if o.dxftype() == "LWPOLYLINE"])
sl = [dm.slot_from_segs(c[1]) for c in conts]
ok = [s for s in sl if isinstance(s, dict)]
chk("detectia canalului: un singur canal din doua contururi", len(ok) == 1 and isinstance([s for s in sl if not isinstance(s, dict)][0], str))
if ok:
    s = ok[0]
    cs = sorted([s["C1"], s["C2"]])
    chk("latimea si centrele capetelor", abs(s["W"] - W) < 1e-6 and math.dist(cs[0], C1) < 1e-6
        and math.dist(cs[1], C2) < 1e-6, f"W={s['W']:.6f}")
chk("niveluri 25 / 2 = 1, 3, ... 25", dm.tslot_levels(25, 2) == [1, 3, 5, 7, 9, 11, 13, 15, 17, 19, 21, 23, 25])
chk("niveluri 4 / 2 = 2, 4", dm.tslot_levels(4, 2) == [2, 4])

app.post_tab.set_machine("fidia")
app.open_tslot()
d = app.tslot_dialog
app.update()
chk("fereastra alege singura canalul din desen", d is not None and d.slot is not None)
for k, v in (("D", "25"), ("z", "4"), ("depth", "5"), ("vs", "2"), ("stock", "0,2"), ("pitch", "10"), ("T", "3")):
    d.v[k].set(v)
d.tool.set("Carbura")
d.on_cut()
d.entry.set("A")
d.through.set(False)
d.refresh()
cd = dm.mill_cut_data("Carbura", d.mat.get(), 25, 4, 8000)
r = W / 2 - 0.2 - 12.5
chk("regim din Ø, dinti, material: S si F pe centru = F x r / (r + R)",
    int(d.v["S"].get()) == cd["S"] and int(d.v["F"].get()) == max(int(round(cd["F"] * r / (r + 12.5))), 1),
    f"S {d.v['S'].get()} F {d.v['F'].get()} (tais {cd['F']})")
chk("planul calculat", d.plan is not None and abs(d.plan["r"] - r) < 1e-9, d.info.cget("text")[:120])

app.post_ops.clear()
d.fmt.set("g01")
op1 = d.apply()
d.fmt.set("for")
op2 = d.apply()
chk("doua operatii adaugate in program", op1 and op2 and len(app.post_ops) == 2)
s = app.post_tab.settings()
p_g = dm.fidia_program([op1], s)
p_f = dm.fidia_program([op2], s)
chk("varianta FOR are bucle si e scurta", any("FOR %1=1 TO 3" in t for t in p_f) and len(p_f) < 120,
    f"{len(p_f)} linii FOR, {len(p_g)} linii G01")
def dedup(P):
    out = []
    for q in P:
        if not out or max(abs(q[i] - out[-1][i]) for i in range(3)) > 1e-9:
            out.append(q)
    return out


A, B = dedup(interp(p_g)), dedup(interp(p_f))
chk("FOR interpretat = G01 (acelasi numar de miscari)", len(A) == len(B), f"{len(A)} / {len(B)}")
if len(A) == len(B):
    dev = max(max(abs(a[i] - b[i]) for i in range(3)) for a, b in zip(A, B))
    chk("FOR interpretat = G01 punct cu punct (<= 0,002 mm)", dev <= 0.002, f"abatere max {dev:.5f}")

o = op1["o"]
C1 = op1["plan"]["C"]                            # capatul de intrare A (ordinea data de detectie)
u = op1["plan"]["u"]
loc = [((x + o[0] - C1[0]) * u[0] + (y + o[1] - C1[1]) * u[1],
        -(x + o[0] - C1[0]) * u[1] + (y + o[1] - C1[1]) * u[0], z, g) for x, y, z, g in A]
cut = [q for q in loc if q[2] < -1e-6]
R = 12.5
chk("freza nu iese din latimea canalului (|n| + R <= W/2)", max(abs(q[1]) for q in cut) + R <= W / 2 + 0.002,
    f"max {max(abs(q[1]) for q in cut) + R:.4f}")
chk("capatul inchis B nu e depasit (s + R <= L + W/2)", max(q[0] for q in cut) + R <= 150 + W / 2 + 0.002,
    f"max {max(q[0] for q in cut) + R:.4f}")
first_cut = next(q for q in loc if q[2] < -1e-6)
chk("coborarea se face in afara capatului de intrare A", first_cut[0] + R < -W / 2, f"s = {first_cut[0]:.3f}")
zs, prev = [], None
for q in loc:
    z = round(q[2], 3)
    if z < -1e-6 and z != prev:
        zs.append(z)
    prev = z
chk("adancimile in ordine -1, -3, -5, apoi finisarea -5", zs == [-1, -3, -5, -5], str(zs))
fin = [q for q in loc if abs(q[2] + 5) < 1e-6 and abs(abs(q[1]) - (W / 2 - R)) < 0.002]
chk("finisarea peretilor la W/2 - R de axa", len(fin) >= 3, f"{len(fin)} puncte")
# sensul buclelor: CCW (arie cu semn pozitiva pe o bucla) = concordant cu M03
N = op1["plan"]["N"]
lp = [q for q in A if abs(q[2] + 1) < 1e-6][2:2 + N]
area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(lp, lp[1:] + lp[:1])) / 2
chk("buclele in sens trigonometric (frezare concordanta)", area > 0, f"arie {area:.2f}")
chk("arcul de finisare G03 (CCW) la capatul inchis", any(t.split()[-1] and "G03" in t for t in p_g))

# strapuns: freza iese prin capatul B
d.through.set(True)
d.refresh()
d.fmt.set("g01")
op3 = d.apply()
A3 = interp(dm.fidia_program([op3], s))
loc3 = [((x + o[0] - C1[0]) * u[0] + (y + o[1] - C1[1]) * u[1], z) for x, y, z, g in A3]
chk("strapuns: bucla trece de capatul B", max(q[0] for q in loc3 if q[1] < -1e-6) - R >= 150, "")

# Fermat si simulatorul primesc G01 (fara FOR)
hd = dm.heidenhain_program([op2], dict(s, machine="fermat"))
chk("Fermat: fara FOR in program", not any("FOR %" in t for t in hd) and any(t.split(" ", 1)[-1].startswith("L ") for t in hd))
t1, t2 = dm.op_time(op1, s), dm.op_time(op2, s)
tr = dm.tslot_time(op1)
chk("timp estimat: G01 = FOR, cel putin degrosarea", abs(t1 - t2) < 1e-9 and t1 > tr, f"{t1:.3f} / {t2:.3f} / degrosare {tr:.3f} min")
chk("timpul in program (Fidia FOR si Fermat)", any("TIMP ESTIMAT TOTAL" in t for t in p_f) and any("TIMP ESTIMAT" in t for t in hd))
# gaurire: 2 gauri G82, adancime 10, F100, rapid 15000: 2 x 10/100 + rapid + schimbarea sculei
opd = dict(cycle="G82", pts=[(1, 0.0, 0.0), (2, 100.0, 0.0)], zs=5.0, r=2.0, depth=10.0, D=8.0, tip=False, F=100,
           S=1000, T=1, tool="HSS", H=0)
sd_ = dict(s, z0=0.0, zend=100.0)
td = dm.op_time(opd, sd_)
exp = 2 * 12 / 100 + (95 + 100 + 2 * (3 + 15)) / 15000 + 15 / 60
chk("timp gaurire G82 = avans + rapid + schimbare scula", abs(td - exp) < 1e-9, f"{td:.4f} / {exp:.4f}")
opt = dict(opd, cycle="G84", F=125)
chk("tarodare G84: intrare si iesire cu avans", dm.op_time(opt, sd_) > 2 * 2 * 12 / 125, dm.op_time(opt, sd_))
chk("format timp", dm.fmt_time(0.5) == "30 s" and dm.fmt_time(12.5) == "12 min" and dm.fmt_time(3.25) == "3 min 15 s"
    and dm.fmt_time(75) == "1 h 15 min", [dm.fmt_time(v) for v in (0.5, 12.5, 3.25, 75)])
sd = dm.fidia_sim_data([op2], s)
chk("simulatorul primeste varianta G01", not any("FOR %" in t for t in sd["nc"]))
app.post_tab.refresh()
chk("operatia apare in lista Postprocesorului", any(app.post_tab.ops.item(i, "values")[1] == "Troc.canal"
                                                     for i in app.post_tab.ops.get_children()))
chk("lista arata timpul estimat", all(app.post_tab.ops.item(i, "values")[6] for i in app.post_tab.ops.get_children()),
    [app.post_tab.ops.item(i, "values")[6] for i in app.post_tab.ops.get_children()])
d.close()
app.destroy()

nok = sum(1 for r_ in res if r_[0])
for ok_, name, info in res:
    print(("OK   " if ok_ else "GRESIT ") + name + (f"  [{info}]" if info else ""))
print(f"\n{nok}/{len(res)} corecte")
sys.exit(0 if nok == len(res) else 1)
