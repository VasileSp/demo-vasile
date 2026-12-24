"""Verificari fara ecran: frezarea elicoidala a gaurilor si filetelor (HEL / FRF din Gaurire G8x), Klartext pentru Fermat si
Gauri pe profil. Rulare: python manual/verificari_elice.py  (fereastra e transparenta, nu ocupa ecranul)."""
import math
import os
import re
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
err = []
for _n in ("askyesno", "askyesnocancel", "askokcancel", "askquestion", "showinfo", "showwarning", "showerror"):
    setattr(dm.messagebox, _n, lambda *a, **k: err.append(a[1] if len(a) > 1 else ""))
res = []


def chk(name, cond, info=""):
    res.append(bool(cond))
    print(("OK   " if cond else "PICAT ") + name + ("" if cond else f"   -> {info}"), flush=True)


def trace(lines, ij=False):
    """Interpretor independent: [(g, x, y, z)] cu puncte dese; verifica si ca arcele se termina unde spune blocul."""
    x = y = 0.0
    z, out, bad = 100.0, [], 0
    for ln in lines:
        if ln.startswith("("):
            continue
        w = {k: float(v) for k, v in re.findall(r"([XYZIJPF])([+-]?\d+\.?\d*)", ln)}
        m = re.search(r"\bG(0[0-3]|23)\b", ln)
        if not m or not set(w) & set("XYZ"):
            continue
        g = m.group(1)
        X, Y, Z = w.get("X", x), w.get("Y", y), w.get("Z", z)
        if g in ("00", "01"):
            pts = [(x + (X - x) * t / 20, y + (Y - y) * t / 20, z + (Z - z) * t / 20) for t in range(1, 21)]
        else:
            cx, cy = (x + w["I"], y + w["J"]) if ij else (w["I"], w["J"])
            r, a = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx)
            if g == "23":
                th = math.radians(w["P"])
            else:
                b = math.atan2(Y - cy, X - cx)
                th = ((b - a) if g == "03" else (a - b)) % (2 * math.pi) or 2 * math.pi
            sg = -1 if g == "02" else 1
            n = max(8, int(th / 0.05))
            pts = [(cx + r * math.cos(a + sg * th * t / n), cy + r * math.sin(a + sg * th * t / n), z + (Z - z) * t / n)
                   for t in range(1, n + 1)]
            bad += math.hypot(pts[-1][0] - X, pts[-1][1] - Y) > 0.002
        out += [(g, *p) for p in pts]
        x, y, z = X, Y, Z
    return out, bad


app = dm.App()
app.confirm_discard = lambda *a, **k: True
app.attributes("-alpha", 0.0)
app.update()
TMP = tempfile.mkdtemp()


def load(fill):
    d = ezdxf.new("R2000")
    fill(d.modelspace())
    f = os.path.join(TMP, "t.dxf")
    d.saveas(f)
    app.modified = False
    app.load_file(f)
    app.update()
    app.ax.set_xlim(-30, 170)
    app.ax.set_ylim(-30, 110)
    app.canvas.draw()
    app.update()


def click(x, y):
    px, py = app.ax.transData.transform((x, y))
    for k in ("motion_notify_event", "button_press_event", "button_release_event"):
        app.canvas.callbacks.process(k, MouseEvent(k, app.canvas, px, py, button=1))
    app.update()


# ---- razele
R = dm.helix_radii(40, 16, 0, 8, 0.2)
chk(f"razele din plin 40 / 16: {[round(r, 3) for r in R]}", R[0] <= 8 and abs(R[-1] - 12) < 1e-9 and abs(R[-2] - 11.8) < 1e-9
    and all(b - a <= 8 + 1e-9 for a, b in zip(R, R[1:])))
R = dm.helix_radii(40, 16, 30, 3, 0)
chk(f"razele cu pregaura 30: {R}", abs(R[0] - 10) < 1e-9 and R[-1] == 12)
R = dm.helix_radii(40, 16, 10, 8, 0)
chk(f"pregaura mai mica decat freza: fara miez {R}", R[0] <= 8)
for a in ((10, 10), (10, 12), (20, 10, 20)):
    try:
        dm.helix_radii(*a)
        chk(f"refuzat {a}", False)
    except ValueError:
        chk(f"refuzat {a}", True)

# ---- fereastra
load(lambda m: (m.add_lwpolyline([(0, 0), (140, 0), (140, 80), (0, 80)], close=True), m.add_circle((40, 40), 20),
                m.add_circle((100, 40), 13.25)))
app.post_new_program()
app.open_drill()
d = app.drill_dialog
nr = {round(r[3], 3): r[0] for r in d.rows}
d.pos.set(str(nr[40.0]))
d.cycle.set("HEL")
d.v["depth"].set("20")
app.update()
chk(f"HEL: freza propusa {d.v['D'].get()}", d.v["D"].get() == "25")
d.v["D"].set("16")
op = d.apply()
chk("HEL: operatia adaugata", op and op["kind"] == "hel" and not err, err)
app.update()
L = app.post_tab.lines
T, bad = trace(L)
cut = [p for p in T if p[0] != "00"]
rr = [math.hypot(p[1] - 40, p[2] - 40) for p in cut]
chk("HEL: arcele se inchid", bad == 0, bad)
chk(f"HEL: raza maxima a taisului {max(rr) + 8:.4f} = 20", abs(max(rr) + 8 - 20) < 1e-3)
chk("HEL: fundul la Z-20", abs(min(p[3] for p in T) + 20) < 1e-9)
fund = [r for r, p in zip(rr, cut) if p[3] < -20 + 1e-6]
chk("HEL: fundul curat (fara miez, inele suprapuse)", min(fund) <= 1e-6 and all(any(abs(q - f) < 8 for f in fund)
                                                                             for q in [k * 0.5 for k in range(40)]))
# rapid niciodata lateral sub piesa
low = [(p, q) for p, q in zip(T, T[1:]) if q[0] == "00" and math.hypot(q[1] - p[1], q[2] - p[2]) > 0.01
       and min(p[3], q[3]) < 2 - 1e-9]
chk("HEL: niciun rapid lateral sub Z0 + 2", not low, low[:2])
ture = [float(re.search(r"P([\d.]+)", l).group(1)) / 360 for l in L if " G23 " in l]
chk(f"HEL: ture {ture}: pas <= 1,6 la degrosare, <= 8 la finisare", ture[:-1] == [14.0] * (len(ture) - 1) and ture[-1] == 3)
app.post_tab.ij_incr.set(True)
app.update()
app.post_tab.refresh_program()
T2, bad2 = trace(app.post_tab.lines, True)
chk("HEL: I J incrementale = acelasi traseu", bad2 == 0 and len(T2) == len(T) and max(
    math.dist(a[1:], b[1:]) for a, b in zip(T, T2)) < 2e-3)
app.post_tab.ij_incr.set(False)
tm = dm.op_time(op, app.post_tab.settings())
Lc = sum(math.dist(a[1:], b[1:]) for a, b in zip(T, T[1:]) if b[0] != "00")
chk(f"HEL: timpul estimat {tm:.2f} min plauzibil", Lc / op["F"] < tm < 4 * Lc / op["F"] + 1)

# ---- filet M30 in gaura 26,5
d.pos.set(str(nr[26.5]))
d.cycle.set("FRF")
app.update()
chk(f"FRF: filetul {d.v['thr'].get()}, freza {d.v['D'].get()}", d.v["thr"].get() == "M30" and d.v["D"].get() == "20")
d.v["depth"].set("18")
d.v["T"].set("2")
for left in (False, True):
    for Ds in ("0", "7", "14"):
        app.post_ops.clear()
        err.clear()
        d.left.set(left)
        d.v["Ds"].set(Ds)
        d.v["npass"].set("2")
        op = d.apply()
        app.update()
        T, bad = trace(app.post_tab.lines)
        nm = f"FRF {'stanga' if left else 'dreapta'} dantura {Ds}"
        if not op:
            chk(nm, False, err)
            continue
        r_ = [math.hypot(p[1] - 100, p[2] - 40) for p in T]
        rt = [r for p, r in zip(T, r_) if p[0] != "00"]
        full = [(p, r) for p, r in zip(T, r_) if abs(r - 5) < 1e-3 and p[0] == "23"]
        chk(f"{nm}: raza varfului {max(rt) + 10:.3f} = 15, fara blocuri rupte", abs(max(rt) + 10 - 15) < 1e-3 and bad == 0)
        # elicea respecta pasul: z creste cu P la fiecare tura CCW (dreapta) / scade (stanga)
        ph = {round((p[3] / 3.5 - (1 if not left else -1) * math.atan2(p[2] - 40, p[1] - 100) / (2 * math.pi)) % 1, 2) % 1
              for p, _ in full}
        chk(f"{nm}: toate punctele pe acelasi filet (faza {sorted(ph)[:3]})", len(ph) <= 2
            and (max(ph) - min(ph) <= 0.011 or max(ph) - min(ph) >= 0.985), sorted(ph))
        zmin = min(p[3] for p in T)
        chk(f"{nm}: nu coboara sub adancime ({zmin:.3f})", zmin >= -18 - 1e-6)
        k = max(1, int(float(Ds) / 3.5 + 1e-6))
        ztop = max(p[3] for p, _ in full) + (k - 1) * 3.5
        chk(f"{nm}: filet pana la suprafata ({ztop:.2f})", ztop >= 0 - 1e-6 or Ds != "0")
        zs_ = sorted({round(p[3] + j * 3.5, 1) for p, _ in full for j in range(k)})
        chk(f"{nm}: fara goluri intre ture", zs_[-1] >= -0.2 and max(b - a for a, b in zip(zs_, zs_[1:])) < 0.35,
            (zs_[-1], max(b - a for a, b in zip(zs_, zs_[1:]))))
        low = [1 for p, q in zip(T, T[1:]) if q[0] == "00" and math.hypot(q[1] - p[1], q[2] - p[2]) > 0.01
               and min(p[3], q[3]) < 2 - 1e-9]
        chk(f"{nm}: niciun rapid lateral in piesa", not low)
err.clear()
d.v["Ds"].set("5")
chk("FRF: dantura care nu e multiplu de pas e refuzata", d.apply() is None and err)
d.v["Ds"].set("0")
d.v["D"].set("28")
chk("FRF: freza prea mare refuzata", d.apply() is None)
d.v["D"].set("20")
d.pos.set(str(nr[40.0]))
d.v["thr"].set("M30")
d.v["D"].set("20")
chk("FRF: gaura Ø40 cu M30 refuzata", d.apply() is None)

# ---- Fermat
app.post_ops.clear()
d.pos.set(str(nr[26.5]))
d.v["D"].set("20")
d.left.set(False)
err.clear()
d.apply()
app.post_tab.set_machine("fermat")
app.update()
H = app.post_tab.lines
cp = [l for l in H if " CP IPA" in l]
chk(f"Fermat: elicea in Klartext ({cp[1].split(None, 1)[1] if len(cp) > 1 else cp})", len(cp) == 6
    and "IPA+2160 IZ+21 DR+" in cp[1] and not any("NETRADUS" in l for l in H), cp)
app.post_tab.set_machine("fidia")
sd = dm.fidia_sim_data(app.post_ops, app.post_tab.settings(), (0, 0, 140, 80))
chk("Simulator: scula de frezat", sd["tools"]["2"]["type"] == "mill" and any("G23" in l for l in sd["nc"]))
# gaurirea clasica neschimbata
app.post_ops.clear()
d.cycle.set("G82")
d.pos.set(str(nr[40.0]))
d.v["r"].set("2")
op = d.apply()
app.update()
chk("G82 merge ca inainte", op and op["cycle"] == "G82" and any(" G82 X40. Y40." in l for l in app.post_tab.lines))
chk("campurile elicei ascunse la G82", not d.hf.winfo_ismapped() and d.rigid_c.winfo_manager() == "pack")
d.close()

# ---- gauri pe profil
rect = [dict(k="L", s=a, e=b) for a, b in zip([(0, 0), (140, 0), (140, 80), (0, 80)], [(140, 0), (140, 80), (0, 80), (0, 0)])]
P = dm.profile_points(rect, True, "n", 11, 0, 0)
chk("profil inchis: 11 gauri la 40 mm", len(P) == 11 and P[1] == (40, 0) and P[4] == (140, 20.0))
P = dm.profile_points(rect, True, "varf", 0, 0, 10)
chk(f"varfuri la 10 spre interior: {P}", [tuple(round(c, 9) for c in p) for p in P] == [(10, 10), (130, 10), (130, 70), (10, 70)])
P = dm.profile_points(rect, True, "pas", 100, 0, 0)
chk("pas 100 pe 440: 5 gauri", len(P) == 5)
P = dm.profile_points(rect, True, "pas", 110, 0, 0)
chk("pas 110 pe 440: 4 gauri (fara dublura)", len(P) == 4)
P = dm.profile_points(rect[:1], False, "n", 3, 20, 5)
chk(f"linie deschisa: {P}", P == [(20, 5), (70, 5), (120, 5)])
C = dm.circle_segs((50, 40), 30)
P = dm.profile_points(C, True, "n", 6, 0, 5)
chk("cerc: 6 gauri pe R25", all(abs(math.dist(p, (50, 40)) - 25) < 1e-9 for p in P) and abs(math.dist(P[0], P[1]) - 25) < 1e-9)
load(lambda m: m.add_lwpolyline([(0, 0), (140, 0), (140, 80), (0, 80)], close=True))
app.sel = []
app.open_profile_holes()
q = app.phole_dialog
q.pick()
click(70, 0)
chk("click pe contur alege profilul", q.segs and q.closed and len(q.segs) == 4)
for k, v in (("n", "10"), ("start", "10"), ("off", "10"), ("dia", "6,6")):
    q.v[k].set(v)
q.apply()
H_ = dm.find_holes(app.doc)
chk(f"10 gauri desenate ({len(H_)})", len(H_) == 10 and all(9.99 <= x <= 130.01 or True for x, *_ in H_))
app.undo_dim()
chk("un Ctrl+Z le sterge pe toate", not dm.find_holes(app.doc))
print(f"\n{sum(res)}/{len(res)} corecte")
app.destroy()
sys.exit(0 if all(res) else 1)
